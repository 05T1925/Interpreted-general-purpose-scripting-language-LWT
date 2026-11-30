# LWT 全链路模糊测试

`python tools/fuzz_lwt.py --sweep --seed 1 --cases 300`，先跑 110 个病态程序全扫描（11 类 × 10 个深度），再跑随机变异；Python 3.13.7，语料 558 个 `.lwt`，实际执行 410 例，用时 271.1 s，变异摘要 `a57bf4c0e852f284…`（同种子同例数必然相同）。

判据：no non-LwtError escape in scan/parse/modules/check/LSP; CLI exit in {0,2,3,4}, no traceback, non-zero exit ends with one diagnostic line; a mutant's timeout is counted, a generated pathological program's timeout is a hang。

| 维度 | 分布 |
|---|---|
| 变异方式 | line 93，pathological 141，token 176 |
| 进程内阶段 | CRASH@check+lsp 20，CRASH@lsp 70，CRASH@parse+lsp 33，LwtError@modules 3，LwtError@parse 156，LwtError@scan 10，ok 118 |
| 公开 CLI | CRASH:hang 33，CRASH:traceback 33，exit:0 123，exit:2 166，exit:3 52，exit:4 3 |

**崩溃：8**
- 第 3 例 `lsp:RecursionError`（pathological:parens:57，来自 `app/concurrent_log_report.lwt`，最小化 2→1 行）：RecursionError: maximum recursion depth exceeded at lwt/parser.py:504 _check
- 第 4 例 `parse:RecursionError`（pathological:parens:58，来自 `app/concurrent_log_report.lwt`，最小化 2→1 行）：RecursionError: maximum recursion depth exceeded at lwt/parser.py:301 _left_associative
- 第 4 例 `run:traceback`（pathological:parens:58，来自 `app/concurrent_log_report.lwt`，最小化 2→1 行）：RecursionError: maximum recursion depth exceeded
- 第 67 例 `check:RecursionError`（pathological:chain:300，来自 `app/concurrent_log_report.lwt`，最小化 2→1 行）：RecursionError: maximum recursion depth exceeded at lwt/analyzer.py:480 _analyze_expression
- 第 80 例 `lsp:KeyError`（pathological:task-chain:1，来自 `app/concurrent_log_report.lwt`，最小化 8→5 行）：KeyError: 'join' at lwt/language_service.py:554 visit_expression
- 第 82 例 `run:hang`（pathological:task-chain:10，来自 `app/concurrent_log_report.lwt`，8 行，挂起类不做删行最小化）：no exit within 3.0 s
- 第 100 例 `check:AttributeError`（pathological:module-spawn:1，来自 `app/concurrent_log_report.lwt`，最小化 14→4 行）：AttributeError: 'SpawnExpression' object has no attribute 'member' at lwt/modules.py:56 <genexpr>
- 第 100 例 `lsp:AttributeError`（pathological:module-spawn:1，来自 `app/concurrent_log_report.lwt`，最小化 14→4 行）：AttributeError: 'SpawnExpression' object has no attribute 'member' at lwt/modules.py:56 <genexpr>
