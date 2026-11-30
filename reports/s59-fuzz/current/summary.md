# LWT 全链路模糊测试

`python tools/fuzz_lwt.py --sweep --seed 1 --cases 300`，先跑 110 个病态程序全扫描（11 类 × 10 个深度），再跑随机变异；Python 3.13.7，语料 558 个 `.lwt`，实际执行 410 例，用时 149.9 s，变异摘要 `a57bf4c0e852f284…`（同种子同例数必然相同）。

判据：no non-LwtError escape in scan/parse/modules/check/LSP; CLI exit in {0,2,3,4}, no traceback, non-zero exit ends with one diagnostic line; a mutant's timeout is counted, a generated pathological program's timeout is a hang。

| 维度 | 分布 |
|---|---|
| 变异方式 | line 93，pathological 141，token 176 |
| 进程内阶段 | LwtError@modules 3，LwtError@parse 189，LwtError@scan 10，ok 208 |
| 公开 CLI | exit:0 156，exit:2 199，exit:3 52，exit:4 3 |

**崩溃：0**
