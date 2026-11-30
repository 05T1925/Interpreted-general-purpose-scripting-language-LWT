# S60 执行报告：宿主条件——Ctrl+C、输出端关闭与标准流关闭

> 规划复核窗口直接实现，本地功能分支 `feature/s57-gold-rush`，2026-12-01。未推送、未合入 `main`、未发版。
> 当前计数（以 [`delivery-manifest.json`](delivery-manifest.json) 为准）：**404 黑盒 / 854 unittest / 21 页 PPT**；S59 时为 834，新增 20 项见 §5。

## 1. 为什么查这一层

S58 查的是“源码能对解释器做什么”（深嵌套、大量存活任务），S59 把它固化成模糊测试。还没人查过另一半：**运行环境对正在运行的程序做了什么**。答辩现场最常见的三件事恰好都在这一半：程序跑进死循环时按 Ctrl+C；把输出接到 `| head`、`| more` 或 `Select-Object -First` 上只看前几行；在被关掉标准输入的环境（计划任务、守护进程、某些 IDE 的运行按钮）里启动程序。规范 §7 对它们的要求只有一句：不得泄露 Python traceback。

先排除了运行期的值这一层：29 个边界场景（6000 位大整数的输出与 `to_int`、自引用数组/映射/record 的显示与比较、2 万层运行时嵌套数组的显示与比较、超大正负下标、空分隔符 `split`、除零取模、不可哈希的映射键、非 UTF-8/NUL/CRLF 的标准输入、非 UTF-8/BOM/NUL/孤立 CR/UTF-16 的源文件、目录/缺失/二进制文件的 `read_text`、`throw` 非法值、修改 `args()` 的返回值、自引用 record）全部给出规范诊断或正确结果，没有一处 traceback。其中“两个结构相同的数组 `==` 得 `false`”是规范第 3 节规定的身份相等，不是缺陷。

## 2. 发现的缺陷（v0.3.0 与 S59 同样存在）

| 情形 | 修复前 | 修复后 |
|---|---|---|
| Ctrl+C 中断单线程死循环 | 打印 `KeyboardInterrupt` traceback，退出码 0xC000013A | `lwt: interrupted`，退出 130 |
| Ctrl+C，主任务在 `join` 一个不经过调度点的忙任务 | **永久挂起**，Ctrl+C 停不下来 | 2.4 s 内 `lwt: interrupted`，退出 130 |
| Ctrl+C，20 个互相 `yield` 的任务 | **永久挂起** | 1.8 s 内同上 |
| `--schedule*`、`--profile` 运行中 Ctrl+C | 打印 traceback | 同上；`--schedule-log` 不写轨迹 |
| `--repl` 中 Ctrl+C 中断正在执行的语句 | 打印 traceback，整个会话退出 | 丢弃该语句，提示 `(interrupted)`，会话与已有变量保留 |
| 输出端关闭（`| head -1`），主任务在输出 | `OSError: [Errno 22]` traceback，退出 1 | `路径:3:5: RuntimeError: could not write standard output`，退出 3 |
| 同上，输出发生在 `spawn` 出的任务里 | 退出 3，但报的是含糊的 `internal task failure` | 同上，位置指向任务里的那条 `emit` |
| 输出很少、读端在程序结束前关闭（最后一次写出失败） | `Exception ignored on flushing sys.stdout` + `OSError` | `lwt: RuntimeError: could not write standard output`，退出 3 |
| 标准输入在启动前被关闭（`0<&-`） | **任何程序**（即使不读输入）都 `AttributeError` traceback，退出 1 | 按输入结束处理：`input()` 得 `null` |
| 标准输出/错误流在启动前被关闭 | traceback | 输出同上；错误流关闭时诊断丢失但退出码不变 |

挂起的根因：`Scheduler.close()` 对每个任务线程无限期 `join()`。中断在主线程抛出后，正在忙循环的任务永远到不了调度点，`join` 永远等不到；而规范 I2 不允许在热路径上加钩子。死锁和重放失败这两条停机路径都有设计，用户中断这一条没有。

## 3. 修复

| 位置 | 做法 |
|---|---|
| `lwt/_sched_support.py` | 新增内部信号 `TaskInterrupted(BaseException)`：只在任务线程上抛出，LWT 的 `attempt` 与宿主的 `except Exception` 都拦不住，程序和 CLI 都看不到 |
| `lwt/concurrency.py` | `Scheduler.interrupt()`：置 `interrupted`、`shutdown`，唤醒全部任务；`switch()` 入口与 `state_result_wait()` 在中断后抛 `TaskInterrupted`，被唤醒的任务不再恢复执行；`close()` 在中断路径上最多等 0.5 s，仍在忙循环的线程是守护线程，随进程结束 |
| `lwt/runtime.py` | `execute` 捕获主线程的 `KeyboardInterrupt`，先 `scheduler.interrupt()` 再原样抛出（I6：不吞中断）；`emit` 在中断后不再写，写失败转为带位置的 `RuntimeError: could not write standard output` |
| `lwt/cli.py`、`lwt/__main__.py` | `python -m lwt` 改走新入口 `console_main`：中断 → `lwt: interrupted`、130；结束时最后一次写出失败 → 无位置诊断、3，并按 Python 文档对 SIGPIPE 的建议把 stdout 指向空设备，免得解释器退出时再打印 `Exception ignored`；`_configure_standard_streams` 替换为 `None` 的标准流；REPL 循环捕获中断 |

退出码 130 不占用语言的 0/2/3/4：中断是宿主信号，不是语言错误类别，`attempt` 捕获不到它。帮助文本、规范 §7 退出码表与 §11 I6 已同步。

**不修的一处。** Windows 上 stdin 是匿名管道、写端一直不关时，阻塞中的读取不能被 Ctrl+C 打断，这是操作系统的限制（POSIX 上读取会被信号打断，Windows 控制台读取也可以）。现实中按下 Ctrl+C 时上游进程同样收到信号并退出，管道随之关闭；实测写端一关，程序在 0.01 s 内以 130 结束。这一情形也写成了测试。

## 4. 把它变成工具能力：`fuzz_lwt.py --host`

S59 的模糊测试只问“这段程序会不会让解释器出事”，从来不中断运行、不关闭输出，因此对本轮缺陷是盲区。新增的 `--host` 阶段是确定性的：27 个固定程序（死循环、忙任务、20 个互相让步的任务、主任务/任务各输出 10 万行，以及 11 类病态程序各取 10 与 300 两个深度），每个程序在“模拟 Ctrl+C”（0.8 s 后 `_thread.interrupt_main()`，与控制台 Ctrl+C 走同一段信号处理）与“启动即关闭标准输出”两种条件下各跑一次；3 个永不自行结束的程序只跑中断条件，共 51 次运行，本机约 15 s。判据在原有基础上允许中断专用的 130（必须配 `lwt: interrupted`），并禁止 `Exception ignored`。

同一组 51 次运行，三个解释器：

| | 当前分支 | S59（`3364bb2`） | v0.3.0（`75eb80c`） |
|---|---:|---:|---:|
| 崩溃签名 | **0** | 3 | 4（1 个为工具假象） |
| 关闭输出后打印 traceback | 0 | 17 次 | 11 次 |
| 中断后打印 traceback | 0 | 1 次 | 10 次 |
| 中断后挂起 | 0 | 2 次 | 2 次 |

S59 的 3 个签名（`host-interrupt:traceback`、`host-interrupt:hang`、`host-closed:traceback`）正好是本轮修的三类问题；v0.3.0 中断后打印 traceback 次数更多，是因为 S58 修复前深嵌套本身就会打印 traceback。证据与说明在 [`reports/s60-host/`](../reports/s60-host/)，阅读方法见其中的 [`NOTE.md`](../reports/s60-host/NOTE.md)。CI 的模糊测试步骤已加上 `--host`（全扫描 + 宿主阶段 + 50 例变异，本机 57 s）。

## 5. 测试与计数

| 文件 | 新增 | 内容 |
|---|---:|---|
| `tests/test_host_conditions.py` | 14 | 中断：单线程死循环、忙任务、20 个让步任务、`--schedule`/`--schedule-log`/`--profile` 三种入口（且不写轨迹）、管道上的 `input()`、REPL 保留会话；输出端关闭：主任务、任务、最后一次写出；进程内：`emit` 写失败的类别/消息/位置、可被 `attempt` 捕获；标准流关闭：输入、输出（含 `--check`）、错误流 |
| `tests/test_fuzz_lwt.py` | 6 | 宿主程序清单与条件、判据分类、长 stderr 不被误判为挂起、本分支宿主阶段 0 崩溃、已提交证据的结论与无本机路径、`--cases 0` 只在有固定阶段时允许 |
| `tests/test_cli.py` | 0 | 已有的帮助文本测试多断言一个 `130 interrupted` |

所有新测试都走真实 CLI 子进程并带超时，修复前以失败而不是卡住测试进程的方式暴露：`test_host_conditions` 的 14 项在修复前全部为红：先写的 10 项在未修改的代码上运行（含子测试共 12 处失败，其中两项以 25 s 超时暴露挂起），标准流 3 项用 `git stash` 撤掉 `lwt/cli.py` 后运行，后加的“管道上的 `input()`”一项把 `lwt/` 临时换回 S59 版本后运行；工具的长 stderr 测试在第一版写法上为红。unittest 834 → **854**；黑盒 404 项不变，原有期望一字未改。

## 6. 门禁结果

| 项 | 命令 | 结果 |
|---|---|---|
| 全量 unittest | `py -3.13 -m unittest discover -s tests`（3.13.7 + Tk 8.6） | **854 项 OK，退出码 0，657.0 s**（第一次为 853 OK / 1 FAIL，原因见 §7 第 6 条） |
| 黑盒 | `python tools/run_tests.py` | **404/404**，82 s；原有期望一字未改 |
| 并发确定性 | `tools/run_concurrency_determinism.py --repeat 10` | 48 项 × 10 次 `stable=True`，0 失败 |
| 模糊测试（CI 同参数） | `--sweep --host --seed 1 --cases 50 --timeout 10` | 160 例 + 51 次宿主运行，0 崩溃，57 s |
| 架构守卫 | `check_architecture.py --check-doc docs/architecture.md` | 10/10 PASS，模块表与代码一致 |
| 其他解释器 | 3.10.21：`test_host_conditions`、`test_concurrency`、`test_repl`、`test_cli` 164 项与 `HostStageTests`、`test_architecture` 38 项；3.13.15：`test_host_conditions` | 全部 OK |
| 文档门禁 | `test_doc_consistency`、`test_delivery_readiness`、`test_architecture` | 60 项 OK |
| 完整性 / 断链 / 编译 | `check_project_integrity.py`、`check_markdown_links.py`、`compileall` | 404 / 501 / 404；309 个文件 0 断链；通过 |

## 7. 过程中的弯路（都在本轮内纠正）

1. **探针自己的假象。** 第一次宿主探针用了非守护的计时器，程序早已正常结束后计时器才在解释器退出阶段触发中断，造成两条“traceback”；又用 `communicate()` 关掉了 stdin，让“等待输入”的程序立刻读到输入结束。改为守护计时器、保持 stdin 打开后才得到真实基线。
2. **判据写错。** 第一版宿主阶段对 3 个永不结束、也从不输出的忙循环程序施加“关闭输出”条件，把它们判为挂起。关闭输出对它们本来就没有作用，现在只对它们施加中断条件。
3. **工具误判挂起。** 第一版“关闭输出”条件先等进程结束再读 stderr；v0.3.0 对深嵌套打印几百 KB 的 traceback，写满管道后与工具互相等待，被误判为挂起。用一个只往 stderr 写 300 KB 的子进程即可复现，改为边等边读，并在第一版写法上确认新测试为红。
4. **终端改写了脚本。** 本机 Agent 终端会把 heredoc 里形如 `e:\n` 的片段当作 Windows 路径改写成 `e:/n`，导致一次补丁脚本找不到锚点（没有写入任何内容）。此后的补丁脚本都改用文件写入；已核对 S57–S60 所有新增行没有被这样改坏。
5. **安全策略拦截。** 在旧版本副本上重跑宿主阶段的命令两次被 Agent 沙箱的安全策略拦截（其中一次是用了后台 `&`）。拦截前的运行已写出完整摘要，但用的是第 3 条所述的第一版工具；因此没有用最终版工具重跑旧版本，v0.3.0 那份证据中的假象在 `NOTE.md` 里逐项标注，不计入结论。
6. **自己抹掉了一处修改。** 为验证“管道上的 `input()`”测试在旧代码上为红，用 `git checkout 3364bb2 -- lwt/` 换入 S59 解释器、再用 `git checkout HEAD -- lwt/` 还原；还原把当时尚未提交的 `--help` 退出码说明一并抹掉。第一次全量因此为 853 OK / 1 FAIL（帮助文本断言）。重新应用后单独提交（`5b35e69`），再在干净的代码上重跑全量（§6）。教训：用 `git checkout` 换入旧代码之前，先提交或暂存工作区里 `lwt/` 的改动。

## 8. 已知限制与未验证

- 真实控制台里按 Ctrl+C 没有自动化验证：测试用 `_thread.interrupt_main()` 模拟，它执行的是同一段 SIGINT 处理，但不经过控制台事件。请本人在终端里运行一个死循环程序按一次 Ctrl+C，应看到 `lwt: interrupted`。
- Linux 上的中断与管道关闭由 CI 覆盖，本机只有 Windows；新增的 CI 步骤尚未在远端运行。
- 被中断后，正在忙循环、且在 0.5 s 内既不经过调度点也不 `emit` 的任务线程会一直运行到进程退出；它不再产生任何输出。
- 调试器（`python -m lwt.debugger`）、LSP、DAP、MCP 服务有各自的入口，本轮没有改它们的中断处理。
