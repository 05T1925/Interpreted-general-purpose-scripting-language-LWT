# LWT 确定性并发契约卡（S43，S57–S60 补充）

> 一页速查。权威语义见[正式规范第 11 节](language-spec.md)；人用说明见[开发指南](developer-guide.md)。设计目标：**每一次交错都可复现、可断言、可探索**，不是加速 CPU 计算。

## 语法（7 个能力）

```lwt
let t = spawn f(a, b);        # 当前源文件函数；也可 spawn m.f(...) 模块限定
let r = join(t);              # 等待任务、返回值或原位置重抛错误
yield();                      # 显式让步调度点
let ch = channel();           # 无界 FIFO 通道
send(ch, value);              # 追加到队尾，返回 null
let v = receive(ch);          # 队列空且未关闭时阻塞；空且已关闭返回 null
close(ch);                    # 幂等关闭；关闭后 send 报错
```

`spawn` 是唯一新保留字（前缀表达式，必须带括号）；其余六个是预置函数名，不是关键字。`yield` 仍可作变量名，但不能声明同名用户函数。

## 五个调度点

`yield()`、阻塞的 `receive`、阻塞的 `join`、任务结束、`read_text` 的 I/O 点。两个调度点之间所有 LWT 操作原子完成：`emit` 不半行、`x = x + 1` 不中途被切。任务共享模块全局变量根作用域、数组/record 引用、stdout、文件系统、`args()`；任务局部作用域独立。任务内 `input()` 是 `RuntimeError`。

## 调度与轨迹

> **验收提示**：以下描述的是调度契约。S61 复核中并发读取两个文件时曾出现一次轨迹就绪集合不匹配，后续三次未再出现，根因尚未确认。具体输入与诊断见 [复盘 §8](s61-acceptance-recap.md)。需要独立验证调度时可运行[人用指南](developer-guide.md)中的固定让步示例。

- 默认策略 `fifo`：真 FIFO 队列，`spawn`/`yield` 入队尾、队首出队（不是"每次选最小编号"——那会让低编号任务饥饿其它任务，见规范 §11.4）。
- `random:SEED`：自带 splitmix64 PRNG，对排序后的就绪快照等概率选择；每个调度点消耗一次随机数；跨 Python 3.10/3.13、Windows/Linux 逐位复现。测试向量见规范 §11.4。
- `--schedule-log=FILE` 记录轨迹；`--schedule-replay=FILE` 强制重放。轨迹绑定 `source` + `source_sha256`、`program_args`、`policy`、`expected_exit_code`、`expected_stdout_sha256`、`expected_stderr_sha256`、每条 `decisions[i].{index,ready,chosen}`。任何不符 → `CliError`/4（消息指出第几个决策点或哪个绑定字段）。
- `--schedule-log` 与 `--schedule-replay` 互斥；对 `--repl`/`--check`/`--profile` 传调度开关是 `CliError`/4。

## 错误与收尾

任务内未捕获 `RuntimeError` 不打印、不终止进程，保存在结果中；`join` 以**原始 category/message/source/line/column** 重抛（可被 `attempt/recover` 捕获）。无人 `join` 的失败任务在程序收尾按编号抛出。就绪集为空、无 `io_pending`、仍有未完成任务 → `RuntimeError: deadlock detected`（退出 3），不挂死、不留后台线程。收尾按任务编号 join 所有未完成任务，含任务内再 `spawn` 的后代。

## 宿主实现与规模（S58）

每个任务在 `spawn` 时获得一个专用宿主守护线程，但任何时刻只有持令牌的那个在求值。同时存活的任务数**没有固定上限**；S58 之前任务跑在 8 线程的线程池上，第 9 个同时存活的任务（9 个任务同时阻塞在 `receive`，或 9 层“spawn 再 join”的链）会让程序静默挂起，已修复，回归见黑盒 `many-blocked-receivers`、`spawn-chain-depth`。任务结束后线程立即退出；实际上限受宿主内存约束（S58 实测 8000 个同时存活约 0.5 GB 工作集），这是实现限制，不是语言规定。实现结构见[架构文档 §4](architecture.md#4-并发子系统规范-11)。

**用户中断（S60）**：运行中按 Ctrl+C 时，主线程先调用 `Scheduler.interrupt()`：等待中的任务不再恢复执行，正在运行的任务在下一个调度点或下一条 `emit` 处停止，收尾最多再等 0.5 s，随后以 `lwt: interrupted`、退出码 130 结束，不写 `--schedule-log`。S60 之前没有这条停机路径：主任务 `join` 一个不经过调度点的任务时，`close()` 会无限期等待，Ctrl+C 停不下程序。回归见 `tests/test_host_conditions.py`。

## I/O 边界（重要）

`read_text` 在存在其它任务时把读取提交给内部线程池，任务转 `io_pending`、交还令牌；就绪集空但有 `io_pending` 时等待当前批 I/O 全部完成，再按任务编号放回就绪（批次屏障），确定性不依赖磁盘完成顺序。**只对普通文件保证重叠**；FIFO、设备文件、网络挂载的终止性不在契约内，测试只用普通文件。CPU 计算不因 `spawn` 变快（GIL + 单令牌），重叠只在等待型 I/O。

## 工具边界

| 工具 | 遇 spawn |
|---|---|
| `--check` | 诊断 `E-SPAWN-001`（目标不存在）/`E-SPAWN-002`（实参数量），文本与 JSON 均含；模块限定的 `spawn m.f(...)` 同样诊断（S57 修复前抛 traceback）；不执行、不检查并发正确性 |
| `--profile` | 执行前 `CliError`/4，不产生部分档案 |
| CLI debugger / DAP | 执行前 `CliError`/4，不产生半真断点 |
| LSP | 补 `SpawnExpression` 节点遍历，不崩溃；`spawn m.f` 可跳转到模块函数；24 个内置都有悬停文本（S57 前并发与 dict 内置缺失，分析即 `KeyError`） |

## 三条反模式

1. **把 `yield` 当锁**：`yield()` 只是让步点，不提供互斥；两个任务 `读—yield—写` 同一全局变量会稳定丢更新（规范 §11.3/§11.4 的 `lost-update` 见证）。需要共享计数请用单任务归并或通道。
2. **依赖任务完成顺序输出**：调度顺序由策略决定，不是墙钟；用输入顺序的专属通道或按编号 `join` 收集，别用"谁先完成谁先 emit"。
3. **在 `--profile`/调试器下期望并发**：这些工具明确拒绝 `spawn`（退出 4），不要为它们写"尽力而为"的并发断点路径——那会产生不可信证据。

## 四个可复用模式（S57 金矿争夺提炼）

1. **锁步屏障（barrier）**：每个任务一对专属 `inbox`/`outbox`；协调者每轮先给所有任务 `send`，再**按编号**逐个 `receive` 回复，收齐后一次性结算。任务只在屏障之间读共享状态、从不写，因此输出与调度无关——金矿争夺 8 种交错 1 种输出，有界模型检查穷举 485 种调度 0 违反。反例是“收到即结算”（eager）：后到的任务读到被先到者改过的局面，8 种调度出 3 种终局比分。
2. **每个任务自带错误边界**：任务循环体包在 `attempt/recover` 里，出错时经 `outbox` 回发一条“退赛”消息（金矿争夺用 `[id, "X", 原因]`），而不是等到 `join` 才暴露。协调者照常推进，其余任务不受影响；`problem.source`/`problem.line` 可原样带回。
3. **顺序参照（inline）**：同一份规则再写一条不建任务的路径（按编号直接调用），把它当差分测试的标准答案。金矿争夺的 inline 与 barrier 除模式名外逐字节相同，证明任务机制没有给游戏加任何行为。
4. **只让主任务读 stdin**：任务内 `input()` 是 `RuntimeError`，交互输入由主任务读取后直接结算或经通道转交（金矿争夺的 `human` 玩家）。

## 模型检查工具（S46）

`tools/model_check_concurrency.py` 对小型程序做**有界**系统化调度探索：枚举每个调度点的 `ready` 备选，强制前缀重跑，检查 corpus 的 `.model.json` 不变量（通道精确一次/FIFO/close 排空、join 错误重抛、死锁、后代收尾）。违反时贪心最小化前缀并写 `--schedule-replay` 轨迹。

- **不是形式化证明**：只覆盖 `--max-runs`/`--max-decisions`/`--time-budget` 内的路径；预算耗尽写 `BUDGET_EXHAUSTED`，不写 PASS。
- S57 起模型文件可带 `program_args`、命令行可用 `--model` 指定模型，可对带参数的应用做检查（金矿争夺见 `app/lwt_gold/model/`）。
- corpus 在 `tests/concurrency-model/`（**不在** `tests/cases/`，黑盒计数仍以 manifest 为准，S58 为 404）；`lost-update` 的两种结果是 `allowed_outcomes`，不是违规。
- `--mutant duplicate-delivery` 仅在工具进程内复现 S45 缺陷，用于证明检查器能抓到随机抽样漏掉的交接时序；产品路径不变。
- 算法、预算、witness 读法与限制见[模型检查说明](concurrency-model-check.md)；S46 实测见[S46 验证报告](s46-concurrency-verification.md)。

## 完整示例

- `app/lwt_gold/`（S57）：裁判 + 规则库 + 机器人库三个文件，用上述四个模式；说明见[应用说明](../app/README.md)，证据见[S57 报告](s57-gold-rush.md)。
- `app/concurrent_log_report.lwt`（233 行）：每文件 `spawn` 一个任务读取，专属通道按输入顺序收集，坏文件用 `attempt/recover` 降级为 unavailable；`docs/s42-app-dev-log.md` 有差分等价契约。三态证据见 `reports/s42-schedules/summary.md`。
