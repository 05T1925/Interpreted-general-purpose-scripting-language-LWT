# LWT 全链路模糊测试

`python tools/fuzz_lwt.py --seed 1 --cases 0`，Python 3.13.7，语料 558 个 `.lwt`，实际执行 0 例，用时 14.7 s，变异摘要 `e3b0c44298fc1c14…`（同种子同例数必然相同）。

判据：no non-LwtError escape in scan/parse/modules/check/LSP; CLI exit in {0,2,3,4}, no traceback, non-zero exit ends with one diagnostic line; a mutant's timeout is counted, a generated pathological program's timeout is a hang; host stage: interrupted (simulated Ctrl+C) and closed-output runs must end without a traceback or 'Exception ignored', with exit 130 and 'lwt: interrupted' or a code in {0,2,3,4} ending in one diagnostic line。

| 维度 | 分布 |
|---|---|
| 变异方式 |  |
| 进程内阶段 |  |
| 公开 CLI |  |
| 宿主条件（27 个程序、51 次运行：中断/关闭输出） | closed exit:2 3，closed exit:3 21，interrupt exit:0 18，interrupt exit:130 3，interrupt exit:2 3，interrupt exit:3 3 |

**崩溃：0**
