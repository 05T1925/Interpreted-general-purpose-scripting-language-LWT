# LWT 全链路模糊测试

`python tools/fuzz_lwt.py --seed 1 --cases 0`，Python 3.13.7，语料 558 个 `.lwt`，实际执行 0 例，用时 128.8 s，变异摘要 `e3b0c44298fc1c14…`（同种子同例数必然相同）。

判据：no non-LwtError escape in scan/parse/modules/check/LSP; CLI exit in {0,2,3,4}, no traceback, non-zero exit ends with one diagnostic line; a mutant's timeout is counted, a generated pathological program's timeout is a hang; host stage: interrupted (simulated Ctrl+C) and closed-output runs must end without a traceback or 'Exception ignored', with exit 130 and 'lwt: interrupted' or a code in {0,2,3,4} ending in one diagnostic line。

| 维度 | 分布 |
|---|---|
| 变异方式 |  |
| 进程内阶段 |  |
| 公开 CLI |  |
| 宿主条件（27 个程序、51 次运行：中断/关闭输出） | closed CRASH:hang 9，closed CRASH:traceback 11，closed exit:3 4，interrupt CRASH:hang 2，interrupt CRASH:traceback 10，interrupt exit:0 12，interrupt exit:3 3 |

**崩溃：4**
- 第 host:interrupt 例 `host-interrupt:traceback`（host:busy-loop，来自 `(generated)`，5 行，挂起类不做删行最小化）：KeyboardInterrupt
- 第 host:interrupt 例 `host-interrupt:hang`（host:busy-task，来自 `(generated)`，10 行，挂起类不做删行最小化）：still running 10.0 s after the interrupt
- 第 host:closed 例 `host-closed:traceback`（host:many-lines，来自 `(generated)`，6 行，挂起类不做删行最小化）：OSError: [Errno 22] Invalid argument
- 第 host:closed 例 `host-closed:hang`（pathological:parens:300，来自 `(generated)`，2 行，挂起类不做删行最小化）：still running 10.0 s after its reader went away
