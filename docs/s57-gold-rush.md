# S57 执行报告：LWT 金矿争夺——语言内并发的多机器人游戏

> 分支 `feature/s57-gold-rush`（基于 `75eb80c`），**本地提交，未推送、未合入 `main`、未发版**；合入与发版由本人决定。
> **当前计数：401 黑盒 / 776 unittest / 21 页 PPT**（以 [`delivery-manifest.json`](delivery-manifest.json) 为准；v0.3.0 发布当时为 758，新增 18 项见 §6）。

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

**规则**：最多 4 个机器人在网格地图上抢金块，每块 +1，背包容量 3，回到自家基地才入账；每 4 帧在随机空地补一块金。帧数打满后得分最高者胜。移动是**同时结算**：两个机器人抢同一格则都不动；正面互换位置不允许；跟随前车、三车以上轮转允许（`rules.resolve`，迭代到不动点）。

**架构**（全部在 LWT 里）：

```text
gold.lwt (裁判, 主任务) ──send(tick)──▶ inbox[i] ──▶ bots.run (任务 i, spawn bots.run)
        ▲                                                │ 读共享 World，绝不写
        └──────────── receive(outbox[i]) ◀── [id, move] ─┘
```

- **barrier（默认）**：裁判把帧号发给每个活着的机器人，**按 id 顺序**从各自的 outbox 收齐全部回复，然后一次性结算。没有机器人会读到“改了一半”的棋盘，所以输出与调度无关。
- **eager（故意保留的竞态）**：所有机器人共用一个 outbox，裁判收到一个就立刻结算。后到的机器人读的是已被改过的棋盘，结果随调度变化。它是对照组，用来证明 barrier 的确定性来自设计而不是运气。

**四种机器人**：`bfs`（绕墙绕车的最短路，背 2 块以上且离家更近就回家）、`greedy`（曼哈顿距离贪心，不立即掉头）、`wander`（自带伪随机数游走）、`faulty`（第 13 帧起读越界——**故意注入的缺陷**，用于演示崩溃隔离）。

## 3. 语言特性的真实使用

| 特性 | 用在哪里 |
|---|---|
| `spawn m.f(...)` / `join` | 每个机器人是 `spawn bots.run(...)`；终局 `join` 得到每个任务的决策数（`TASKS` 行） |
| `channel` / `send` / `receive` / `close` | 每帧锁步；`finally` 里关闭全部 inbox，任何路径都不留阻塞任务 |
| `attempt` / `recover` / `finally` / `throw` / `error()` | 机器人的错误边界（崩溃上报为 `X`）；裁判故障时先输出 `FAULT` 再 `throw problem;` 重抛 |
| `import` 模块 | `rules.lwt`、`bots.lwt` 是只含函数的库；`bots.lwt` 再导入 `rules.lwt` |
| `dict` | 冲突消解的格子认领计数、机器人私有记忆（随机数状态、上一步位置） |
| `record` | 入口声明 `World`、`Options`；模块只读写传入记录的字段（模块不能构造记录，规范 §9.3） |
| 无字符串下标下的解析 | 地图行按每种字形 `split`，用片段长度还原位置（`rules.decode_row`） |

## 4. 证据

**确定性**（`python -m app.lwt_gold prove --ticks 60 --out reports/s57-gold-rush`，[JSON](../reports/s57-gold-rush/determinism.json) / [表格](../reports/s57-gold-rush/determinism.md)）：

| 模式 | 调度策略 | 不同的交错（调度轨迹） | 不同的 stdout | 不同的终局比分 |
|---|---:|---:|---:|---:|
| barrier | 8（fifo + 7 个随机种子） | **8** | **1** | 1 |
| eager | 8 | 8 | **8** | **5** |

记录 `--schedule-log` 是为了证明这 8 种策略**真的调度得不一样**（调度决策数 305–344 各不相同），而 barrier 的输出仍逐字节一致。eager 见证：`random:1` 终局 `[8, 6, 4, 6]`，`fifo` 是 `[10, 7, 2, 6]`；按轨迹重放逐字节一致（退出 0）；改动轨迹里一个决策后重放被拒（退出 4，`decision 4: chosen 1 not in ready [0, 2]`）。

**崩溃隔离**：`--bots bfs,faulty,wander,greedy` 时，`faulty` 在第 13 帧报 `RuntimeError: array index is out of range (bots.lwt:253)`，被自己的错误边界接住后退赛，留在原格做障碍物；比赛打满 30 帧，退出 0，stderr 为空，`TASKS|30,12,30,30`。

**LWT 原生规则自测**：`python -m lwt app/lwt_gold/rules_selftest.lwt` → **27/27 all passed**（`expect` 用 LWT 写，覆盖同格冲突、三车抢一格、互换、跟车、四车轮转、被静止者阻挡、连锁阻挡、退赛者是障碍、墙与边界、地图解码与三类坏地图、拾取/满包/入账、eager 下先到先得、LCG 测试向量、补金落点）。

**Python 门禁**：`tests/test_lwt_gold.py` 13 项——多调度逐字节一致且交错确实不同、eager 改变终局、见证重放与篡改拒绝、崩溃隔离、帧不变量（每帧至多走一格、背包 ≤3、得分增量等于入账事件、金块数守恒于拾取/补金）、协议读取器拒绝 6 类损坏、文本渲染、Tk 观战器播放录制对局、9 类参数错误、`--check`、原生自测、Python CLI、已提交证据自洽。Python 只核对字节与不变量，**不复算任何规则**。

## 5. 用新应用测出的工具链缺陷（已修复）

1. **`--check` 与 LSP 遇到 `spawn m.f(...)` 直接抛 Python traceback**。`analyzer.py` 和 `language_service.py` 把 `SpawnExpression` 传给只认 `ModuleCallExpression` 的 `resolve_module_call`，读 `.member` 时 `AttributeError`；原代码用 `# type: ignore[arg-type]` 压住了类型告警。规范 §11.8 承诺的 `E-SPAWN-001/002` 对模块限定 spawn 从未生效过（仓库此前只有 parser 层用例）。修复：抽出 `resolve_qualified_function(unit, alias, member)`，两处改用它。
2. **LSP 对 24 个内置函数中的 14 个没有悬停文本**（S42 的 `keys/values/items/has/get/put/delete/error` 与 S43 的 6 个并发函数），分析任何调用它们的程序都会 `KeyError`。修复：补齐表项、取值改为不抛异常的回退，并加断言两张表键集合必须相等；`to_int`（原写 `-> integer | null`，与规范“非法即运行时错误”矛盾）与 `len`（漏了 dict）的悬停文本一并改正。

两处都**先写回归测试、确认修复前为红**：撤掉 `lwt/` 改动后 4 条新测试全部失败（`AttributeError`、悬停表断言），恢复后通过；检查器、LSP、模块、MCP 相关 84 项回归全绿。

3. **顺带修复 S56 遗留：打包守卫只认 `refs/heads/main`**。在功能分支上跑全量时，`test_build_produces_verifiable_bundle_and_zip` 失败（`build_submission` 返回 2，`REF LAG`）：bundle 用 `--branches --tags HEAD` 打包，分支上的 `main` 是旧提交，守卫却拿它当“已打包的最终提交”。这与 S56 记录的 `v0.3.0` 标签 CI 全红是同一根因（标签检出没有任何本地分支，读到 `None`）。修复：守卫改用 bundle 自带的 `HEAD` 项核对，`bundle_main_sha` 保留为参考字段；新增回归 1 项，在临时仓库里分别构造“功能分支”和“删光分支的标签检出”两种情形。原失败用例修复后通过，打包相关 6 项全绿。此修复让以后推送标签不再触发这条红，但 `v0.3.0` 那一次的红色记录不会消失。

## 6. 规模、性能与计数

| 项 | 数值 |
|---|---|
| LWT 有效行（`tools/count_lwt_lines.py`） | `gold.lwt` 250、`rules.lwt` 178、`bots.lwt` 163，游戏本体 **591**；另 `rules_selftest.lwt` 82 |
| Python（只读协议与绘图） | `protocol` 240、`ui` 324、`evidence` 173、`__main__` 104、`runner` 97、`render` 52；测试 261 |
| 单局耗时（arena 15×11、4 机器人、60 帧，含约 1 s 解释器启动） | barrier 1.58–2.18 s，eager 1.45–2.41 s（本机，各 1 次） |
| unittest | **758 → 776**：检查器回归 2、LSP 回归 2、打包守卫回归 1、金矿争夺 13 |

计数按 manifest 单一来源规则同步到 `docs/delivery-manifest.json`、`SUBMISSION.md`（生成器重生成，未改 `dist/latest.json`）、`README.md`、`docs/demo-script.md`、`docs/defense-qa-card.md`、`docs/defense-runbook.md`；“当前报告”指针从 S55 移到本报告，S55 报告冻结在 758。

**活锁及其处理**：同时结算 + 确定性策略会让两个想去同一格的机器人永远互相阻挡（duel 地图上实测：12 帧全部 `block`）。处理方式类似以太网冲突退避——机器人发现“要动却没动”时，用**自己的**伪随机数决定这一帧退让还是换方向。随机源是各机器人私有的，所以整局仍可复现、仍与调度无关。

## 7. 未验证与限制（如实）

- **未推送、未合入 `main`、未发版**。PPT 第 18、21 页仍写 v0.3.0 的 758 unittest，且没有金矿争夺页；若合入后用于答辩，需要改 PPT 并重渲染。
- **观战器未经人眼目视**：自动截图被其他窗口遮挡、截到了无关内容，已当场删除；改为控件几何检查（980×640 与 1400×860 下无裁切、无出界，棋盘完整）和 Tk 自动化测试。按钮手感、配色观感需本人看一次：`python -m app.lwt_gold view`。
- **没有超时与抢占**：协作式调度不能打断一个死循环的机器人（规范 §11.1 的非目标），这样的机器人会让整局卡住。机器人来源是仓库内可信代码，不是安全沙箱。
- **并发不加速**：单令牌 + GIL，机器人任务是逻辑并发，不是并行计算；本阶段卖点是确定性与隔离，不是速度。
- 单局耗时只在本机各跑 1 次，未做 P95。
- **全量 unittest（本机 `py -3.13`，Tk 8.6）**：第一次在功能分支上跑 775 项，774 通过、1 失败，失败项即 §5 第 3 条的打包守卫；修复后第二次跑 **776 项 OK，退出 0，1276.9 s**。黑盒 **401/401**（163.5 s）；完整性 401/498/401、unreferenced=0；286 个 Markdown 文件 0 断链；compileall 通过。全量测试会改写 `reports/s55-selftest/`，两次都已 `git checkout --` 还原。远端 CI 未跑（分支未推送）。

## 8. 复算命令

```bash
python -m lwt --check app/lwt_gold/gold.lwt
python -m lwt app/lwt_gold/rules_selftest.lwt
python -m lwt app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 30
python -m lwt --schedule=random:7 app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 30
python -m app.lwt_gold play --ticks 40 --every 20
python -m app.lwt_gold prove --ticks 60 --out <新目录>
python -m app.lwt_gold view
python -m unittest tests.test_lwt_gold -v
```
