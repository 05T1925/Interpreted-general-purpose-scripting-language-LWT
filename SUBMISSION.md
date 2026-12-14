# LWT 提交入口（教师版）

> **先打开 [现场短稿（7 张）](slides/LWT现场验收.pptx)** ｜ [现场流程](docs/onsite-runbook.md) ｜ [阶段与证据总索引](docs/s61-acceptance-recap.md)
> 版本 **0.3.0** ｜ 黑盒 **404** ｜ unittest **854** ｜ 历史长稿 **21 页**
> 在项目根目录执行 `py -3.13 tools/onsite_demo.py`，按 2–7 选择环节。用 `git log -1 --oneline` 核对仓库提交，不将主干 CI 当作本分支结果。
> 本文件由 `tools/build_submission.py` 生成，数字取自 `docs/delivery-manifest.json`。

## 三分钟验收路径

从仓库根目录运行。Python 3.10+ 标准库即可，Windows 本机将 `python` 换成 `py -3.13`。先看 LWT 自己写的断言，再打开两份指南，最后改变筛选条件运行同一应用。

```bash
python -m lwt examples/guide/hello.lwt
python -m lwt tests/selftest/lwt_selftest.lwt    # 到输入处键入 42 回车，预期 38/38 全部通过
python -m lwt app/log_report.lwt -- app/fixtures/sample.log --level WARN --keyword retry --top 2
```

对照 [正式规范](docs/language-spec.md)、[人用指南](docs/developer-guide.md)、[Agent 指南](.agents/skills/lwt-app/SKILL.md) 和 [应用开发记录](docs/agent-dev-log.md)。扩展演示用 `python -m app.lwt_gold view` 打开金矿争夺。全量黑盒另开终端执行 `python tools/run_tests.py`（预期 `passed=404 failed=0`）。耗时自检 `python tools/run_acceptance_selfcheck.py` 不计入短演示。

`slides/LWT介绍.pptx`（21 页）为历史发布稿，不以其中的旧计数或早期纯执行倍率说明当前版本。

> **运行环境**：全量 unittest 与游戏窗口需要 tkinter。本机用 `py -3.13`（3.13.7 + Tk 8.6），不要误用缺少 tkinter 的内置 Python。既往环境排查见 `reports/s50-closeout/unittest-interpreter-root-cause.json`。

> 离线包解压后在本目录查看 `manifest.sha256` 与 `lwt-history.bundle`。历史记录以本包的 HEAD 为准，仓库中的早期平台清单不代表本次上传。预演黑盒输出见 [12 月 14 日记录](reports/onsite-1214-blackbox.txt)。

## 课程第 8 章口径对照（任务 1–5）

| 课件任务 | 仓库证据 | 一条复算命令 |
|---|---|---|
| 任务 1 解释器 | `lwt/`、`docs/language-spec.md` | `python -m lwt examples/guide/hello.lwt` |
| 任务 2 黑盒测试集（用 LWT 测试 LWT、逐项打勾） | `tests/selftest/lwt_selftest.lwt`（LWT 原生自测，38 项）、`docs/feature-checklist.md`（逐项打勾）、`tests/cases/`（430 个 `.lwt` 程序）、`docs/test-matrix.md` §8 表 | `python tools/onsite_demo.py --all-tests` |
| 任务 3 性能测试（基线 + 分位数 + 空间） | `reports/performance.md`、`reports/s44-performance/`、`reports/s52-course-align/performance-space.json` | `python tools/compare_perf.py` |
| 任务 4 Agent 开发指南 | `.agents/skills/lwt-app/SKILL.md`、`docs/developer-guide.md` | `python -m lwt --check examples/modules/main.lwt` |
| 任务 5 Agent 应用（≥200 行，重功能与协作） | `app/log_report.lwt`、`app/concurrent_log_report.lwt`、`app/lwt_snake/game.lwt`、`app/lwt_gold/gold.lwt`、`docs/agent-dev-log.md` | `python -m lwt app/log_report.lwt -- app/fixtures/sample.log` |

> **第 4 章口径对照**：CLI 的退出码合同、stdout/stderr 分流、结构化输出（`--check --format=json`、`--profile`、`--schedule-log`）与“只增不改”的兼容做法，逐条见 [docs/agent-friendly-interface.md](docs/agent-friendly-interface.md)。
> **第 5 章口径对照**：测试不是“永真断言”——19 条语义变异探针全部被判红，证据见 [reports/s53-mutation/mutation-report.json](reports/s53-mutation/mutation-report.json)；边界与本机解释器陷阱见 [docs/s53-mutation-interface.md](docs/s53-mutation-interface.md)。

## 提交内容 1–8（对应课程要求）

| # | 提交内容 | 分值 | 仓库位置 | 一条验证命令 | 证据 | 状态 |
|---|---|---|---|---|---|---|
| 1 | LWT 语法规则文档 | — | `docs/language-spec.md` | `python -m lwt --version` | 规范 §1–§11；版本号由 manifest 统一 | 完成 |
| 2 | 解释器源程序 | 20 | `lwt/` | `python -m lwt examples/guide/hello.lwt` | `tests/cases/` 404 项 | 完成 |
| 3 | 完整黑盒测试集 | 20 | `tests/cases/、tests/selftest/` | `python tools/onsite_demo.py --all-tests` | LWT 原生自测 38/38（断言函数用 LWT 写）+ 黑盒 404/404；矩阵 `referenced_cases=404/404`；430 个黑盒 `*.lwt` 程序 | 完成 |
| 4 | 性能测试报告 | 10 | `reports/performance.md、bench/results.json` | `python tools/compare_perf.py` | S11 正式报告 + S44 分层对照 | 完成 |
| 5 | 开发指南（人 + AI） | 20 | `docs/developer-guide.md、.agents/skills/lwt-app/SKILL.md` | `python -m lwt --check examples/modules/main.lwt` | S42–S46 已按指南实现 | 完成 |
| 6 | Agent 应用与开发记录 | 30 | `app/log_report.lwt、app/concurrent_log_report.lwt、app/lwt_snake/game.lwt、app/lwt_gold/gold.lwt、docs/agent-dev-log.md` | `python -m lwt app/log_report.lwt -- app/fixtures/sample.log` | 有效行数：日志 243、并发日志 233、贪吃蛇 313；金矿裁判 314、规则 178、机器人 172（`tools/count_lwt_lines.py`） | 完成 |
| 7 | Git 历史 | — | `lwt-history.bundle（验收包根目录）` | `git bundle list-heads lwt-history.bundle HEAD` | 按 HEAD 核对截止提交；含本地 branches/tags、版本历史与 CHANGELOG.md | 完成 |
| 8 | 系统介绍 PPT | — | `slides/LWT现场验收.pptx` | 打开 [slides/LWT现场验收.pptx](slides/LWT现场验收.pptx) | 现场短稿共 7 张；历史长稿另存于 slides/LWT介绍.pptx | 完成 |

合计 100 分：解释器 20 + 自动测试 20 + 性能 10 + 语法/指南 20 + Agent 应用 30。

## 五段证据摘要

| 主题 | 可复算数字 | 源文件 |
|---|---|---|
| S11 性能 | 六组端到端中位数，LWT/Python 2.7–5.0×（明确未做解释器优化） | `reports/performance.md`、`bench/results.json` |
| S43 并发 | 46 项并发黑盒、46×10 逐字节确定、found/absent/tampered 三态 | `docs/s42-deterministic-concurrency.md`、`reports/s42-schedules/` |
| S44 加速 | 纯执行 N=5000：报告值 1.454× / 1.552× / 2.992×，S57 控制栈对齐后勘误为 1.29× / 1.32× / 1.37×；启动 1.256× / 1.224× | `docs/s44-performance.md`、`reports/s44-performance/`、`reports/s57-align/` |
| S46 模型检查 | clean 8 程序 / 32 runs / 0 violation；mutant 4 violation、最小前缀 `[]` | `reports/s46-concurrency-model/` |
| S48 Agent 盲测 | 60 会话（6 题 × T/C 两组 × 5 样本）：T **30/30**、C **29/30**；T−C=+0.033，95% 区间 [−0.031, +0.098] | `reports/s48-defense/ablation.json`、`docs/s48-agent-eval.md` |

## 未验证项（如实）

- 现场人工 GUI A–E 验收未执行（语义实验室、日志工作台、LWT Snake、S41 查看器、PPT 逐页播放、桌面无遮挡/输入归属）。
- 教师线下验收与评分未发生。
- Agent 盲测为 60 会话的观察性对照（6 题 × 2 组 × 5 样本）；T−C 区间含 0，不是因果证明。
- CI 结论按精确 SHA 记录；功能分支与 `main` 的 CI 分开写，不互相推断。

## 交付包

- `lwt-history.bundle` 保存构建时本地分支、标签及 HEAD。解压后执行 `git bundle list-heads lwt-history.bundle HEAD`。需要独立仓库时执行 `git clone -b feature/s57-gold-rush lwt-history.bundle LWT-check`，不要默认检出旧主干。
- `lwt-submission.zip` 包含 HEAD 跟踪树、教师入口、Git 历史和 `manifest.sha256`。解压后进入包含 `lwt`、`app`、`tools` 的目录执行演示。
- 在完整 Git 仓库重新生成：`python tools/build_submission.py`。输出在 `dist/`，构建记录见相应批次的 `build.json`。`reports/s48-defense/package-index.json` 为旧批次，不用于证明现场包的版本。
- S47 盲测派生说明：`reports/s47-submission/agent-eval.json` 的 `note` 是历史快照，与后续执行状态不一致；以 `reports/s48-defense/agent-eval-s47-derivation.json` 为准（记录原始 overall、失败题判定与澄清单列）。
