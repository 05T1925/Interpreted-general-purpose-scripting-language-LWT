# S57 执行报告：LWT 金矿争夺——语言内并发的多机器人游戏

> 分支 `feature/s57-gold-rush`（基于 `75eb80c`），**本地提交，未推送、未合入 `main`、未发版**；合入与发版由本人决定。
> **当前计数：401 黑盒 / 794 unittest / 21 页 PPT**（以 [`delivery-manifest.json`](delivery-manifest.json) 为准；v0.3.0 发布当时为 758，新增 36 项见 §7）。
> **性能勘误（§6）**：S44 报告的纯执行提速 1.454× / 1.552× / **2.992×** 是在 CPython 3.13.7 的单一栈对齐位置上测得的；控制栈对齐后为 **1.29× / 1.32× / 1.37×**。S44 “≥15%” 的达标结论不变，幅度被高估，2.992× 不能复现。PPT 第 17 页仍写旧数字。

## 1. 为什么做这个游戏

课程任务 5 要求应用“关注多线程，读取并发性能等其他应用程序需要关注的需求点”。复核现有三个 LWT 应用（日志分析 243 行、并发日志分析、贪吃蛇规则引擎）发现：

| 应用 | 用了语言内并发（`spawn`/通道） | 用了模块 `import` | 用了 `throw`/`finally` |
|---|---|---|---|
| `app/log_report.lwt` | 否 | 否 | 否 |
| `app/concurrent_log_report.lwt` | 是（按文件并发读取） | 否 | 否 |
| `app/lwt_snake/game.lwt` | 否（并发在 Python 进程层） | 否 | 否 |
| **`app/lwt_gold/`（本阶段）** | **是：每个机器人一个任务** | **是：规则库、机器人库** | **是** |

所以本阶段的目标不是“再加几百行”，而是写一个**必须靠 LWT 自己的并发语义才能讲清楚**的应用，并用它反过来检验语言工具链。

## 2. 游戏与架构

**规则**：最多 4 个玩家在网格地图上抢金块，每块 +1，背包容量 3，回到自家基地才入账；每 4 帧在随机空地补一块金。帧数打满后得分最高者胜。移动是**同时结算**：两个玩家抢同一格则都不动；正面互换位置不允许；跟随前车、三车以上轮转允许（`rules.resolve`，迭代到不动点）。

**架构**（全部在 LWT 里）：

```text
gold.lwt (裁判, 主任务) ──send(tick)──▶ inbox[i] ──▶ bots.run (任务 i, spawn bots.run)
        ▲                                                │ 读共享 World，绝不写
        └──────────── receive(outbox[i]) ◀── [id, move] ─┘
```

三种结算方式共用同一条结算路径（`resolve_all`），只在“怎样拿到每个玩家的这一步”上不同：

- **barrier（默认）**：裁判把帧号发给每个活着的机器人，**按 id 顺序**从各自的 outbox 收齐全部回复，然后一次性结算。没有机器人会读到“改了一半”的棋盘，所以输出与调度无关。
- **inline（顺序参照）**：不创建任何任务，裁判按 id 顺序直接调用 `bots.think`。除 `GOLD` 头里的模式名外，它的 stdout 必须与 barrier 逐字节相同——这证明任务、通道这套机制**没有给游戏加任何自己的行为**。
- **eager（故意保留的竞态）**：所有机器人共用一个 outbox，裁判收到一个就立刻结算。后到的机器人读的是已被改过的棋盘，结果随调度变化。它是对照组，用来证明 barrier 的确定性来自设计而不是运气。

**玩家**：`bfs`（绕墙绕车的最短路，背 2 块以上且离家更近就回家）、`greedy`（曼哈顿距离贪心，不立即掉头）、`wander`（自带伪随机数游走）、`faulty`（第 13 帧起读越界——**故意注入的缺陷**，用于演示崩溃隔离），以及 **`human`**：主任务（规范只允许主任务调用 `input()`）每帧从 stdin 读一行 `U/R/D/L/S`（大小写均可）；读不懂的词或空行记为停留并在当帧事件里写 `bad-input`，输入结束则一直停留，人类玩家永不退赛。每局至多一个 `human`。

## 3. 语言特性的真实使用

| 特性 | 用在哪里 |
|---|---|
| `spawn m.f(...)` / `join` | 每个机器人是 `spawn bots.run(...)`；终局 `join` 得到每个任务的决策数（`TASKS` 行） |
| `channel` / `send` / `receive` / `close` | 每帧锁步；`finally` 里关闭全部 inbox，任何路径都不留阻塞任务 |
| `attempt` / `recover` / `finally` / `throw` / `error()` | 机器人的错误边界 `bots.think`（崩溃上报为 `X`，inline 与任务两种调用共用）；裁判故障时先输出 `FAULT` 再 `throw problem;` 重抛 |
| `input()` | 人类玩家；只在主任务里调用（任务里调用是运行时错误，规范 §11） |
| `import` 模块 | `rules.lwt`、`bots.lwt` 是只含函数的库；`bots.lwt` 再导入 `rules.lwt` |
| `dict` | 冲突消解的格子认领计数、机器人私有记忆（随机数状态、上一步位置）、人类输入的大小写映射 |
| `record` | 入口声明 `World`、`Options`；模块只读写传入记录的字段（模块不能构造记录，规范 §9.3） |
| 无字符串下标下的解析 | 地图行按每种字形 `split`，用片段长度还原位置（`rules.decode_row`） |

## 4. 证据

**确定性**（`python -m app.lwt_gold prove --ticks 60 --out reports/s57-gold-rush`，[JSON](../reports/s57-gold-rush/determinism.json) / [表格](../reports/s57-gold-rush/determinism.md)）：

| 模式 | 调度策略 | 不同的交错（调度轨迹） | 不同的 stdout | 不同的终局比分 |
|---|---:|---:|---:|---:|
| barrier | 8（fifo + 7 个随机种子） | **8** | **1** | 1 |
| eager | 8 | 8 | **8** | **3** |
| inline | 不调度（0 个调度决策） | — | 与 barrier 相同（除模式名） | — |

记录 `--schedule-log` 是为了证明这 8 种策略**真的调度得不一样**（barrier 的调度决策数 305–344 各不相同），而 barrier 的输出仍逐字节一致。eager 见证：`random:1` 终局 `[6, 9, 3, 9]`，`fifo` 是 `[6, 6, 3, 6]`；按轨迹重放逐字节一致（退出 0）；改动轨迹里一个决策后重放被拒（退出 4）。

**有界模型检查**（S46 的 `tools/model_check_concurrency.py`，本阶段让它能给程序传参：模型文件新增 `program_args` 字段，命令行新增 `--model`）：在 duel 地图、`bfs,greedy`、4 帧的配置下穷举调度空间（深度上限 60，实际最大深度 20）：

| 模式 | 状态 | 运行次数 | 不同结果 | 违反期望的调度 | 证据 |
|---|---|---:|---:|---:|---|
| barrier | **COMPLETE**（穷举完毕，不是预算耗尽） | 485 | **1** | **0** | [`model-check-barrier`](../reports/s57-gold-rush/model-check-barrier/summary.md) |
| eager | COMPLETE | 1535 | 44 | 1473 | [`model-check-eager`](../reports/s57-gold-rush/model-check-eager/summary.md)，3 个最小化见证均可重放 |

也就是说，在这个有界配置里，**不存在**任何一种调度能让 barrier 的输出偏离；而 eager 的竞态被工具自动找到并缩成最短反例。模型文件在 [`app/lwt_gold/model/`](../app/lwt_gold/model/)。顺带修正了该工具写证据时记录解释器与轨迹绝对路径的问题（改为 `python` 与仓库相对路径，实际执行的命令不变）。

**崩溃隔离**：`--bots bfs,faulty,wander,greedy` 时，`faulty` 在第 13 帧报 `RuntimeError: array index is out of range (bots.lwt:…)`，被自己的错误边界接住后退赛，留在原格做障碍物；比赛打满 30 帧，退出 0，stderr 为空，`TASKS|30,12,30,30`。inline 模式下同一局逐字节相同。

**人类玩家与存档复盘**：`python -m app.lwt_gold play --bots human,bfs --moves RRDL... --save FILE` 保存原始协议，`python -m app.lwt_gold verify FILE` 用存档里的地图、阵容、帧数、种子和人类那一列的输入重新跑 LWT 裁判，要求输出**逐字节**一致。改动任一帧的分数会报 `differs at line N`（退出 3）；eager 存档依赖调度，拒绝复盘并提示改用 `--schedule-log/--schedule-replay`。**语义边界（如实）**：`verify` 证明的是“这份记录与规则自洽”，不是“输入是真的”——实测把某一帧人类的 `D` 改成 `U` 仍然通过，因为那一格向下和向上都被挡住，两种输入产生完全相同的帧，改过的记录本身就是一局合法对局。观战器里含 `human` 时用方向键或 WASD 操作，每帧只在上一帧到达后写一行 stdin。

**LWT 原生规则自测**：`python -m lwt app/lwt_gold/rules_selftest.lwt` → **27/27 all passed**（`expect` 用 LWT 写，覆盖同格冲突、三车抢一格、互换、跟车、四车轮转、被静止者阻挡、连锁阻挡、退赛者是障碍、墙与边界、地图解码与三类坏地图、拾取/满包/入账、eager 下先到先得、LCG 测试向量、补金落点）。

**Python 门禁**：`tests/test_lwt_gold.py` 21 项——多调度逐字节一致且交错确实不同、eager 改变终局、见证重放与篡改拒绝、崩溃隔离、帧不变量（每帧至多走一格、背包 ≤3、得分增量等于入账事件、金块数守恒于拾取/补金）、协议读取器拒绝 6 类损坏、文本渲染、Tk 观战器播放录制对局；第二轮新增 inline 与 barrier 逐字节相同（含故障机器人）、inline 零调度决策、人类输入三种模式一致、存档复盘与改分拒绝、CLI 存取与坏文件不出 traceback、Tk 观战器驱动真实裁判进程完成一局人类对局并可复盘、2 帧有界模型检查现场穷举无违反、已提交模型检查证据自洽。Python 只核对字节与不变量，**不复算任何规则**。

## 5. 用新应用测出的工具链缺陷（已修复）

1. **`--check` 与 LSP 遇到 `spawn m.f(...)` 直接抛 Python traceback**。`analyzer.py` 和 `language_service.py` 把 `SpawnExpression` 传给只认 `ModuleCallExpression` 的 `resolve_module_call`，读 `.member` 时 `AttributeError`；原代码用 `# type: ignore[arg-type]` 压住了类型告警。规范 §11.8 承诺的 `E-SPAWN-001/002` 对模块限定 spawn 从未生效过（仓库此前只有 parser 层用例）。修复：抽出 `resolve_qualified_function(unit, alias, member)`，两处改用它。
2. **LSP 对 24 个内置函数中的 14 个没有悬停文本**（S42 的 `keys/values/items/has/get/put/delete/error` 与 S43 的 6 个并发函数），分析任何调用它们的程序都会 `KeyError`。修复：补齐表项、取值改为不抛异常的回退，并加断言两张表键集合必须相等；`to_int`（原写 `-> integer | null`，与规范“非法即运行时错误”矛盾）与 `len`（漏了 dict）的悬停文本一并改正。

两处都**先写回归测试、确认修复前为红**：撤掉 `lwt/` 改动后 4 条新测试全部失败（`AttributeError`、悬停表断言），恢复后通过；检查器、LSP、模块、MCP 相关 84 项回归全绿。

3. **顺带修复 S56 遗留：打包守卫只认 `refs/heads/main`**。在功能分支上跑全量时，`test_build_produces_verifiable_bundle_and_zip` 失败（`build_submission` 返回 2，`REF LAG`）：bundle 用 `--branches --tags HEAD` 打包，分支上的 `main` 是旧提交，守卫却拿它当“已打包的最终提交”。这与 S56 记录的 `v0.3.0` 标签 CI 全红是同一根因（标签检出没有任何本地分支，读到 `None`）。修复：守卫改用 bundle 自带的 `HEAD` 项核对，`bundle_main_sha` 保留为参考字段；新增回归 1 项，在临时仓库里分别构造“功能分支”和“删光分支的标签检出”两种情形。此修复让以后推送标签不再触发这条红，但 `v0.3.0` 那一次的红色记录不会消失。

## 6. 性能测量里的一个陷阱：CPython 帧数据栈的 16 KiB 分块

### 6.1 现象

第二轮先写了一个计时子命令，想测“任务机制要花多少钱”：同一局（arena、4 机器人、60 帧）分别用 inline（无任务）与 barrier（每个机器人一个任务）跑，交错 7 轮取 P50。结果 **inline 2.04 s、barrier 1.19 s**——不创建任何任务的版本反而慢了 0.85 s。这与“任务只会增加协调开销”矛盾，所以这个结果没有被采信，那个子命令也已删除。

### 6.2 排查（每一步都用数据排除）

| 假设 | 检验 | 结果 |
|---|---|---|
| 两种模式做的事不一样 | 给每个 LWT 函数计调用次数；统计变量查找的作用域跳数 | 调用 24,828 对 25,076 次、查找 592,987 对 597,801 次，几乎相同 |
| 主线程比任务线程慢 | 把整局放进一个普通 Python 线程里跑 | 仍然慢，排除 |
| 垃圾回收 / 内存 | 关闭 GC 重跑；`tracemalloc` 峰值 | 关 GC 耗时不变；两种模式峰值都只有约 1 MB，排除 |
| 有后台线程抢 GIL | 运行中采样所有线程 | inline 模式下除主线程外**没有任何线程** |
| 解释器用异常实现 `return` 太贵 | `sys.monitoring` 统计抛出的异常 | 两种模式都是约 6.6 万次 `_ReturnSignal`，相同 |
| ——定位—— | cProfile（3.13 下包含任务线程） | `_evaluate` 调用 1,249,950 对 1,260,112 次，**自身耗时 2.54 s 对 1.43 s**；同一个 `decide` 在主线程 1307 ms、在任务线程 682 ms |

同一个函数、同样的参数（计算完全确定）、同样的调用次数，只因为在哪里、在多深的 Python 栈上执行就慢一倍。于是做**垫栈实验**：先用 Python 递归垫高 k 层再启动同一局 inline。3.13.7 上耗时随 k 周期性跳变：0 层 0.77 s、30 层 0.37 s、140 层又回到 0.86 s，周期约 140 帧 ≈ 16 KiB；同样的实验在 **3.10.21 上没有周期**。

### 6.3 根因与上游

CPython 3.11 起把 Python 帧放在每个线程的“数据栈”里，按 `DATA_STACK_CHUNK_SIZE`（16 KiB）分块；帧放不下时 `push_chunk` 新分配一块，某块最底下的帧返回时 `_PyThreadState_PopFrame` **立即**用 `_PyObject_VirtualFree` 释放整块（以上均对照 `v3.13.7` 的 `Python/pystate.c` 原文）。树遍历解释器的一个热调用如果恰好落在块边界上，每次调用都要做一次操作系统级的整页分配、返回时再释放。这是 CPython 的已知问题 [python/cpython#142183](https://github.com/python/cpython/issues/142183)“Calls across stack chunks perform badly”，修复方式是每个线程缓存一块（3.13 线随 **3.13.13** 发布）。本机：`py -3.13` 是 **3.13.7（受影响）**；WorkBuddy 自带的 `python` 是 3.13.14（已修复）；CI 的 `setup-python 3.13` 取最新补丁版。

在本机用三个解释器对同一份代码做扫描（见下节工具），结论闭合：

| 解释器 | S44 后三负载最大/最小 | 结论 |
|---|---|---|
| 3.13.7 | **6.1 / 7.2 / 4.5**（尖峰固定在 100–110 层） | 受影响 |
| 3.13.15 | 1.11 / 1.08 / 1.15 | 已修复，只剩噪声 |
| 3.10.21 | 1.24 / 1.26 / 1.21 | 没有帧数据栈 |

### 6.4 工具：`tools/align_sweep.py`

在一个块周期内按 0、10、…、150 层垫栈运行 LWT 程序的纯执行（同进程 `execute`），每个深度取多轮最小值（多轮依次扫完所有深度，避免一次后台抖动污染同一深度），要求每个深度的 stdout 完全相同。“最好对齐”的最小值代表代码本身的成本，最大/最小代表本机解释器受这个问题影响的幅度。`--rev` 用 `git archive` 导出历史版本的 `lwt/` 来测（程序始终取工作树），`--python` 换解释器，`--compare` 对比两次结果；证据不记录解释器路径或任何绝对路径。证据目录 [`reports/s57-align/`](../reports/s57-align/)。

### 6.5 结果一：金矿争夺的任务机制成本

| 解释器 | inline 最好 / 最坏 | barrier 最好 / 最坏 |
|---|---|---|
| 3.13.7 | 358.6 / 813.2 ms（2.27 倍） | 339.9 / 508.4 ms |
| **3.13.15** | **297.2** / 312.8 ms | **310.0** / 324.1 ms |

（arena、4 机器人、30 帧。）在不受影响的解释器上，barrier 比 inline **慢 4.3%**：12.7 ms 摊到 30 帧 × 4 个机器人，**约 0.1 ms / 机器人 / 帧**，这才是 spawn、通道和线程交接的真实代价。6.1 节的“inline 慢 0.85 s”完全是对齐假象。

### 6.6 结果二：S44 提速倍率勘误

用同一工具复测 S44 的基线 `344c255` 与收尾 `f21f474`（负载 `bench/*.lwt`，N=5000，这三个程序早于 S44 基线、此后未改）：

| 负载 | S44 报告 | 3.13.7 最好对齐 | 3.13.15 最好对齐 | 3.10.21 最好对齐 |
|---|---:|---:|---:|---:|
| arithmetic | 1.454× | **1.29×** | 1.29× | 1.57× |
| array_scan | 1.552× | **1.32×** | 1.34× | 1.80× |
| dict_counts | **2.992×** | **1.37×** | 1.38× | 1.71× |

3.13 的两个补丁版本结果一致，说明 1.29–1.38× 是代码本身的提速。S44 当时 dict_counts 的“改前”测得 176 ms，而这个负载在良好对齐下约 100–107 ms，多出的约 75% 与块抖动的量级一致，2.992× 应视为测量假象。S44 的“≥15%”门槛依然满足；S44 的改动在 3.10 上收益更大（3.10 没有自适应特化，`isinstance` 链改 `type() is` 省得更多）。历史报告不改原文，只在 [S44 报告](s44-performance.md)与[优化台账](s44-optimization-ledger.md)顶部加勘误指针。

**以后怎么测**：计时一律用 3.13.13 及以上（或 3.10），或者用 `tools/align_sweep.py` 报告“最好对齐”的数；单次墙钟数字在 3.11–3.13.12 上不能用来比较两版代码。

## 7. 规模与计数

| 项 | 数值 |
|---|---|
| LWT 有效行（`tools/count_lwt_lines.py`） | `gold.lwt` 314、`rules.lwt` 178、`bots.lwt` 172，游戏本体 **664**；另 `rules_selftest.lwt` 82 |
| Python（只读协议与绘图） | `ui` 442、`protocol` 240、`evidence` 190、`runner` 174、`__main__` 131、`render` 52；测试 425 |
| 工具 | `tools/align_sweep.py` 420 行，测试 `tests/test_align_sweep.py` 10 项 |
| unittest | **758 → 794**：检查器/LSP 回归 4、打包守卫回归 1、金矿争夺 21、栈对齐工具 10 |

计数按 manifest 单一来源规则同步到 `docs/delivery-manifest.json`、`SUBMISSION.md`（生成器重生成，未改 `dist/latest.json`）、`README.md`、`docs/demo-script.md`、`docs/defense-qa-card.md`、`docs/defense-runbook.md`；“当前报告”指针从 S55 移到本报告，S55 报告冻结在 758。

**活锁及其处理**：同时结算 + 确定性策略会让两个想去同一格的机器人永远互相阻挡（duel 地图上实测：12 帧全部 `block`）。处理方式类似以太网冲突退避——机器人发现“要动却没动”时，用**自己的**伪随机数决定这一帧退让还是换方向。随机源是各机器人私有的（由 `--seed` 与机器人编号派生），所以整局仍可复现、仍与调度无关。

## 8. 未验证与限制（如实）

- **未推送、未合入 `main`、未发版**，远端 CI 未跑。
- **PPT 未改**：第 17 页仍写 S44 的 1.454×/1.552×/**2.992×**（应更正为控制对齐后的 1.29×/1.32×/1.37×，或注明“单一对齐位置测得、已勘误”）；第 18、21 页仍写 758；没有金矿争夺页。答辩前须本人决定改 PPT 并重渲染、目视，或口头更正。
- **观战器未经人眼目视**：自动截图截到了其他窗口，已当场删除；改为控件几何检查（980×640 与 1400×860 下无裁切、无出界，棋盘完整）、Tk 自动化测试和一局由测试驱动的真实人类对局。按键手感需本人试一次：`python -m app.lwt_gold view`，玩家填 `human,bfs`。
- **没有超时与抢占**：协作式调度不能打断一个死循环的机器人（规范 §11.1 的非目标）。机器人来源是仓库内可信代码，不是安全沙箱。
- **并发不加速**：单令牌 + GIL，机器人任务是逻辑并发；卖点是确定性与隔离，不是速度（§6.5：约 0.1 ms / 机器人 / 帧的协调成本）。
- 模型检查只覆盖有界配置（duel、2 个机器人、4 帧），不是对任意地图与帧数的证明。
- 栈对齐扫描的计时都在本机一台 Windows 机器上，每深度 3 轮取最小；Linux 上的幅度未测。
- **全量 unittest 与门禁结果见 §10**。

## 9. 复算命令

```bash
python -m lwt --check app/lwt_gold/gold.lwt
python -m lwt app/lwt_gold/rules_selftest.lwt
python -m lwt app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 30
python -m lwt app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 30 --mode inline
python -m lwt --schedule=random:7 app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 30 --mode eager
python -m app.lwt_gold play --bots human,bfs --ticks 8 --moves RRDDLLSS --save match.gold
python -m app.lwt_gold verify match.gold
python -m app.lwt_gold prove --ticks 60 --out <新目录>
python tools/model_check_concurrency.py --program app/lwt_gold/gold.lwt --model app/lwt_gold/model/barrier-duel.model.json --max-runs 3000 --max-decisions 60 --require-clean --out <新目录>
python tools/align_sweep.py --rev f21f474 --case "dict=bench/dict_counts.lwt 5000" --out <新目录>
python -m app.lwt_gold view
python -m unittest tests.test_lwt_gold tests.test_align_sweep -v
```

## 10. 门禁结果

| 门禁 | 结果 |
|---|---|
| 全量 unittest（本机 `py -3.13` = 3.13.7 + Tk 8.6，单命令 `discover -s tests`） | **794 项 OK，退出 0，809.1 s**（第一轮 776 项 OK、1276.9 s；两次耗时差异含机器负载，不作性能结论） |
| 黑盒 `tools/run_tests.py` | **401/401**，91.6 s |
| 金矿与对齐工具测试在 Python 3.10.21 上 | `test_lwt_gold` 21 项、`test_align_sweep` 9 项（当时）通过；全量 3.10 仍靠 CI |
| 文档一致性与交付就绪 | 42 项 OK |
| 完整性 / 断链 / 编译 | 401/498/401；287 个 Markdown 0 断链；`compileall` 通过 |
| 证据卫生 | 全量测试改写的 `reports/s55-selftest/` 已 `git checkout --` 还原；`reports/s57-align/` 与模型检查证据不含本机路径 |
| 远端 CI | 未跑（分支未推送） |
