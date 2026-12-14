# LWT：解释型通用脚本语言大作业

本仓库实现 LWT 语言、解释器、黑盒测试、性能对比、开发指南和 Agent 编写的应用。S31–S41 已由主窗口复核并进入本地 `main`；S12 最终交付候选也已通过复核并集成。S42（语言核心 0.2）、S43（确定性并发 §11）、S44（引擎可验证加速）、S45（最终交付加固）、S46（并发有界系统探索）、S47（提交可达性与首次盲测）、S48（证据自洽与指南消融）、S49（答辩彩排与一致性收敛）、S50（单命令 unittest 红线清零）、S51（教师第一屏与现场预案）、S52（第 8 章覆盖与性能维度）、S53（变异探针与 MCP 接口）、S54（PPT 真渲染与键序盲区闭环）、S55（用 LWT 测试 LWT 的原生自测与功能清单）与 S56（v0.3.0 正式发布、PPT 校准与人机分工证据）**已执行完成并合入 `main`**；S57（[LWT 金矿争夺](docs/s57-gold-rush.md)：每个机器人一个 LWT 任务的并发游戏，并修复 `--check`/LSP 遇模块限定 `spawn` 崩溃等两处缺陷）、S58（[鲁棒性复检](docs/s58-robustness.md)：修复同时存活任务超过 8 个即永久挂起、源码嵌套约 58 层即泄露 Python traceback 两处解释器缺陷）与 S59（[架构守卫与可复现模糊测试](docs/s59-architecture-fuzz.md)：新增[系统架构文档](docs/architecture.md)及受测试约束的 10 条分层规则、固定种子全链路模糊测试）与 S60（[宿主条件](docs/s60-host-conditions.md)：Ctrl+C 中断不再泄露 traceback 或挂起，输出端与标准流被关闭时给出规范诊断，模糊测试新增宿主阶段）在本地功能分支 `feature/s57-gold-rush` 完成，**现场验收使用该功能分支，不将其视为 `main` 或新发布标签**；当前版本 **0.3.0**（附注标签 `v0.3.0`，变更见 [CHANGELOG.md](CHANGELOG.md)），本分支 **404 黑盒 / 854 unittest / 21 页 PPT**（v0.3.0 发布当时为 758 unittest），`main` 已推送；测试集由 **430 个黑盒 `*.lwt` 文件（含模块等辅助文件） + 38 项 LWT 原生自测**组成，Python runner 只驱动公开 CLI（`python -m lwt`），断言函数 `expect` 本身用 LWT 编写，符合第 8 章任务 2“用 LWT 测试 LWT”口径，逐项打勾见[功能清单](docs/feature-checklist.md)。现场人工 GUI A–E 仍由本人验收（`REGISTERED 0/5`、`NOT_RUN`）；当前状态见 [project.md](project.md) 和[交付清单](docs/delivery-manifest.json)。

**现场请用 [七页短稿](slides/LWT现场验收.pptx) 和 [验收流程与逐页讲法](docs/onsite-runbook.md)**。仓库根目录执行 `py -3.13 tools/onsite_demo.py`，按页号查看源码、实跑测试和日志筛选对照；加 `--all-tests` 一次运行原生自测与完整黑盒。原 21 页为历史发布长稿。

开发留痕：[**S0–S61 记录总索引**](docs/s61-acceptance-recap.md) · [Agent 开发记录](docs/agent-dev-log.md) · [人机分工与复核实例](docs/human-agent-collaboration.md)。

教师/助教入口：[**SUBMISSION.md**](SUBMISSION.md)（8 项提交内容 → 路径/命令/证据/状态，含三分钟验收路径）。 课程第 8 章任务 1–5 的仓库证据与复算命令见 [SUBMISSION.md 的口径对照](SUBMISSION.md#课程第-8-章口径对照任务-15)。

## 快速开始

```powershell
python -m lwt --version                 # lwt 0.3.0
python -m lwt --help                    # 用法与全部入口摘要（-h 同义）
python -m lwt examples/guide/hello.lwt  # hello, LWT / 42
```

`--help`/`--version` 是 S45 新增的早退开关，不执行任何 LWT 源码、退出码 0；它们只在单独出现时生效，不影响 `SOURCE [-- ARGS...]`。版本号以 [delivery-manifest.json](docs/delivery-manifest.json) 为唯一来源。运行中按 Ctrl+C 会输出 `lwt: interrupted` 并以 130 退出；把输出接到 `| head` 等只读前几行的命令上时，读端关闭后程序以 `RuntimeError: could not write standard output`、退出码 3 结束，这是预期行为（S60）。

## 一图看懂

LWT 是手写词法/语法分析 + AST 树遍历求值的解释器；开发工具（`--check`、LSP、调试器、DAP、执行档案、MCP）共享同一前端；并发是单令牌协作式调度，每次交错都可记录和重放；应用一律由 LWT 计算、Python 只经 `python -m lwt` 启动并画图。

```text
entries   python -m lwt (cli) · lsp_server · dap_server · debugger · mcp_server ──(子进程)──► python -m lwt
services  language_service · lsp_documents/protocol · debugger_core · dap_protocol
engines   analyzer(--check)  ·  runtime(求值) ──懒加载──► concurrency(调度)  ·  observability(--profile)
frontend  lexer ──► parser ──► ast_nodes  ·  modules(静态模块图)
base      errors · _decimal · builtin_signatures · _sched_support
app/      Python 前端 ──subprocess──► python -m lwt app/*.lwt ──stdout 行协议──► 解析并绘图
```

依赖只向下。“`--check`/LSP 不执行被分析程序”“非 `spawn` 程序不加载并发模块”“MCP 与应用只经公开 CLI”这几条不是口头约定，而是 `python tools/check_architecture.py` 在 import 图上检查的 10 条规则之一。分层、数据流、设计决策、扩展步骤与已知限制见[系统架构](docs/architecture.md)。

## 按评分项导航

| 评分项（分值） | 先看 | 一条命令复现 |
|---|---|---|
| 解释器（20） | [正式规范](docs/language-spec.md)、[系统架构](docs/architecture.md)、[功能清单](docs/feature-checklist.md) | `python -m lwt examples/guide/hello.lwt` |
| 测试（20） | [覆盖矩阵](docs/test-matrix.md)、[LWT 原生自测](docs/s55-selftest.md)、[S58 鲁棒性](docs/s58-robustness.md)、[S59 模糊测试](docs/s59-architecture-fuzz.md) | `python tools/run_tests.py`；`python tools/run_selftest.py` |
| 性能（10） | [S11 性能报告](reports/performance.md)、[S57 计时勘误](docs/s57-gold-rush.md) | `python tools/benchmark.py` |
| 开发指南（20） | [开发指南](docs/developer-guide.md)、[Agent Skill](.agents/skills/lwt-app/SKILL.md)、[并发契约卡](docs/concurrency.md) | `python -m lwt --check examples/modules/main.lwt` |
| Agent 应用（30） | [应用说明](app/README.md)、[Agent 开发记录](docs/agent-dev-log.md)、[人机分工](docs/human-agent-collaboration.md) | `python -m lwt app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 40` |

## 阅读入口

1. [作业原文](大作业内容.md)：教师要求与评分项。
2. [总体方案与复检](LWT大作业总体方案与复检.md)：目标、取舍、阶段门槛。
3. [详细实施规划](详细实施规划.md)：语义草案、文件结构、任务和验收方法。
4. [阶段执行与审查路线图](阶段执行与审查路线图.md)：阶段接力与审查门槛；S12 已通过主窗口复核，现场验收项见清单。
5. [正式语言规范](docs/language-spec.md)：LWT 语法和语义；S24 循环控制和 S25 静态模块的规则以此为准。
6. [project.md](project.md)：当前状态、已定决策和下一步，供编程 Agent 复用。
7. [人类/Agent 开发指南](docs/developer-guide.md)：从运行 CLI 到语言语义和示例的操作说明。
8. [系统架构](docs/architecture.md)：分层图、四条数据流、并发子系统、设计决策、不变量由谁守住、扩展时要改哪里；模块表由工具生成并受测试约束。
9. [Agent Skill](.agents/skills/lwt-app/SKILL.md)：仓库内 LWT 应用编写/调试工作流；是否被其他 Agent 平台自动发现取决于该平台。
10. [S9 独立盲测记录](docs/agent-blind-test.md)：三道新上下文盲测、可复现命令、结果和路由评估限制。
11. [S10 日志分析器说明](app/README.md)：输入格式、CLI 契约、报告语义和实现限制。
12. [并发读取报告](docs/app-concurrency.md)：1/2/4 个独立 LWT 进程的一致性和计时记录。
13. [S13 全项目复检报告](docs/comprehensive-review.md)：课程要求追踪、规范/实现/测试映射、应用与性能原始证据审计、环境限制和 S12 交接。
14. [S14 改进报告](docs/s14-improvements.md)：完整性门禁、权限错误回归、平台实测和未验证事项。
15. [S15 GUI 与小游戏报告](docs/s15-app-gui.md)：GUI/LWT 架构边界、玩法、自动及桌面验证状态。
16. [S16 应用复检与贪吃蛇报告](docs/s16-app-review-snake.md)：S15 GUI 验收限制、应用审计、贪吃蛇规则与验证证据。
17. [S17 GUI 复检与打磨报告](docs/s17-app-polish.md)：共同主题、响应式排版、Snake 结束态重开修复和逐项验收状态。
18. [S17 主窗口复核](docs/s17-main-review.md)：独立回归、实际桌面交互与剩余边界。
19. [S18 优化规划](docs/s18-optimization-plan.md)：LWT 驱动分析工作台与评分证据增强方向。
20. [S18 主窗口复核](docs/s18-main-review.md)：独立检查、合法 Unicode 边界复现与遗留责任。
21. [S19 优化规划](docs/s19-optimization-plan.md)：阶段目标、范围边界、验收门槛和当前遗留项。
22. [S19 语言实验室工作报告](docs/s19-language-lab.md)：报告拆行修复、语义示例、测试与桌面验收边界。
23. [S19 主窗口复核](docs/s19-main-review.md)：独立测试结果、启动失败退出码遗留及 S20 交接。
24. [S20 优化规划](docs/s20-optimization-plan.md)：预测—运行—解释教学交互、启动契约修复与 GUI 验收收口。
25. [S20 教学演示说明与实施报告](docs/s20-teaching-demo.md)：六例预测流程、CLI 实测、GUI 验收边界、命令结果和分支提交。
26. [S20 主窗口复核](docs/s20-main-review.md)：独立回归、合并结论和未完成 GUI 实测项。
27. [S21 GUI 验收规划](docs/s21-gui-acceptance-plan.md)：现有应用的桌面手测、缺陷闭环与范围边界。
28. [S21 GUI 验收报告](docs/s21-gui-acceptance.md)：本轮桌面遮挡事实、A/B/C 未验证矩阵、只读复核和保护文件结果。
29. [S21 主窗口复核](docs/s21-main-review.md)：独立复核、合入状态、未验证项及 S12 交接。
30. [S22 GUI 集成回归计划](docs/s22-gui-regression-plan.md)：以真实 Tk 控件和隔离事件循环补齐交互回归，不把合成事件当作人工 GUI 验收。
31. [S22 GUI 集成回归执行报告](docs/s22-gui-regression.md)：三款应用控件/事件映射、真实 CLI 证据、CI 显示服务和未验证项。
32. [S22 主窗口复核](docs/s22-main-review.md)：独立复跑结果、合入状态和 S12 遗留。
33. [S23 黑盒测试充分性计划](docs/s23-test-adequacy-plan.md)：确定性语义性质验证与有限、可解释的故障探针；S23 执行报告见 [docs/s23-test-adequacy.md](docs/s23-test-adequacy.md)。
34. [S24 循环控制报告](docs/s24-loop-control.md)：break/continue 规范、实现、覆盖、复验和阶段状态。
35. [S25 多文件函数模块报告](docs/s25-modules.md)：模块路径、独立命名空间、加载/错误行为、黑盒覆盖和演示输出。
36. [S12 最终交付规划](docs/s12-final-delivery-plan.md)：评分项证据映射、新克隆/CI、GUI 预检、PPT 与答辩收尾。
37. [S12 主窗口复核](docs/s12-main-review.md)：候选 SHA、精确 CI、PPT 核查、集成状态与现场遗留。
38. [S27 静态检查器说明](docs/static-checker.md)：非执行型 `--check`、稳定诊断码、JSON schema 和局限。
39. [LWT Language Server 使用说明](docs/language-server.md)：stdlib stdio LSP 子集、overlay、UTF-16、diagnostics 和能力边界。
40. [S29 Language Server 执行报告](docs/s29-language-server.md)：协议/服务/真实子进程测试、smoke 证据、保护路径和限制。
41. [S30 调试器计划](docs/s30-debugger-plan.md)：源码级调试器的设计决策、范围和验收对应。
42. [S30 调试器说明](docs/debugger.md)：运行命令、断点/单步/变量查看、I/O 边界与限制。
43. [S30 调试器执行报告](docs/s30-debugger.md)：实现、测试证据、保护路径和阶段交接。
44. [S33 测试工作台执行报告](docs/s33-testing-workbench.md)：runner JSON/字节契约、Test Explorer 与真实 Extension Host/DAP 验收。
45. [CHANGELOG](CHANGELOG.md)：按版本记录的变更；未发布部分在 `[Unreleased]`。
46. [人机分工证据表](docs/human-agent-collaboration.md)：六个环节里本人、规划 AI、执行 AI 各做了什么，以及复核抓到 AI 错误的实例。
47. [Agent 开发记录](docs/agent-dev-log.md)：S10–S60 逐阶段的需求、产出、复核修正与证据；S34–S56 的阶段报告见 [project.md](project.md)。
48. [S57 金矿争夺报告](docs/s57-gold-rush.md)：并发游戏、有界模型检查、S44 计时勘误。
49. [S58 鲁棒性复检报告](docs/s58-robustness.md)：存活任务上限挂起与深嵌套 traceback 两处缺陷的根因、修复与反证。
50. [S59 架构守卫与模糊测试报告](docs/s59-architecture-fuzz.md)：10 条分层规则、固定种子模糊测试与 v0.3.0 对照。
51. [S60 宿主条件报告](docs/s60-host-conditions.md)：Ctrl+C、输出端关闭与标准流关闭的缺陷、修复，以及模糊测试宿主阶段在 S59/v0.3.0 上的对照。

### LWT 静态检查器（S27）

运行前可检查一个源文件及其所有静态导入模块，不执行 LWT 程序：

```powershell
python -m lwt --check examples/modules/main.lwt
python -m lwt --check --format=json examples/modules/main.lwt
```

该工具检查可确定的名字、调用参数数量和 record 字段集合，不做完整类型或控制流证明。它不是新的源语言语法，普通 `python -m lwt SOURCE [-- ARGS...]` 执行行为保持不变。诊断码、JSON schema 和边界见[静态检查器说明](docs/static-checker.md)。S27 已进入 main；历史阶段状态以报告时间为准。

运行仓库结构完整性检查：

```powershell
python tools/check_project_integrity.py
```

该命令复用黑盒 runner 的配对/metadata/ID 校验，并检查覆盖矩阵中的测试文件链接。它证明库存与链接结构完整，不替代黑盒执行和人工语义覆盖复核。

运行完整 LWT CLI 黑盒测试集：

```powershell
python tools/run_tests.py
```

语义用例以 `.lwt` 源程序经 `python -m lwt` 执行，同名 `.json` 精确记录退出码、stdout、stderr、参数、stdin 和超时；CLI argv 专项用例使用显式 override。格式、发现规则、逐条规范覆盖及实测状态见[覆盖矩阵](docs/test-matrix.md)。S26 当时集合为 287 项，其中 282 项执行配对 LWT 程序、5 项专测 CLI 参数契约；错误恢复类别 40 项（该段为 S26 历史快照；当前集合以 [manifest](docs/delivery-manifest.json) 为准，变化过程见 [S44](docs/s44-performance.md)、[S54](docs/s54-closeout.md)、[S58](docs/s58-robustness.md) 报告）。精确环境结果、完整性链接数和单元测试数以 [S26 报告](docs/s26-runtime-recovery.md)为准。S8/S23/S24/S25 历史快照原值保留；Python 3.10 和远端 Actions 未验证。

运行 lexer、parser、runtime、CLI 和黑盒 runner 的开发辅助 unittest：

```powershell
python -m unittest discover -s tests -v
```

可选地编译检查 Python 源码：

```powershell
python -m compileall -q lwt tests tools
```

项目目标支持 Python 3.10+ 标准库。`.github/workflows/tests.yml` 在 push、pull request 和手动触发时运行 Python 3.10/3.13 × Ubuntu/Windows 矩阵，先运行完整性检查，再执行黑盒、unittest 和 compileall。S14 当时只在 Windows 3.13.7 与 Ubuntu 3.12.3 上实测、远端 workflow 尚未运行；此后各阶段按精确 SHA 逐格记录四格结果（见 [project.md](project.md) 与各阶段报告），CI 结论只对所记录的那个 SHA 成立。S57 起本机另用 uv 安装 Python 3.10.21 与 3.13.15 做定向复测。

运行示例：

```powershell
python -m lwt examples/basic_io.lwt
```

输入一行后，基础示例会回显该行。控制流、函数和集合示例可分别运行：

```powershell
python -m lwt examples/control_flow.lwt
python -m lwt examples/functions.lwt
python -m lwt examples/collections.lwt
python -m lwt examples/text_tools.lwt -- examples/fixtures/text_tools.txt preview
python -m lwt examples/modules/main.lwt
python -m lwt examples/dicts.lwt
python -m lwt examples/throw_finally.lwt
```

模块示例从仓库根目录输出 `demo:2`，演示入口 → `stats_utils.lwt` → `text_utils.lwt` 两层依赖，以及数组和 record 参数。模块规则见[规范第 9 节](docs/language-spec.md#9-静态函数库模块s25)。

### S42 语言核心增量（LWT 0.2）

`examples/dicts.lwt` 演示新增的 **dict 映射**（插入序显示、`int`/`str` 键区分、`keys`/`values`/`items`/`has`/`get`/`put`/`delete` 内置、身份相等、`<cycle>` 显示）；`examples/throw_finally.lwt` 演示 **`throw`/`finally`** 结构化错误传播（含 finally 覆盖 return、Error 原样重抛）。语法与边界见[规范 §4.4/§10.6](docs/language-spec.md)。`python -m lwt --repl` 打开交互式会话（提示符走 stderr、`emit` 走 stdout，支持 `.help`/`.vars`/`.reset`/`.exit`），开发工具说明见[开发指南](docs/developer-guide.md)。S42 执行窗口报告与运行时画像见 [S42 执行报告](docs/s42-execution-report.md)、[画像报告](reports/runtime-profile.md)（独立证据，不改 S11 性能报告）。

### S43 确定性并发（LWT 0.2）

LWT 新增协作式、确定性可重放的并发子语言（规范第 11 节）：`spawn` 派生任务，预置 `join`/`yield()`/`channel()`/`send`/`receive`/`close`。设计目标是"每一次交错都可复现、可断言、可探索"，不是加速 CPU 计算。

```powershell
python -m lwt app/concurrent_log_report.lwt -- app/fixtures/sample.log app/fixtures/showcase.log
$trace = Join-Path $env:TEMP ("lwt-" + [guid]::NewGuid() + ".json")
python -m lwt --schedule=random:7 "--schedule-log=$trace" tests/cases/concurrency/yield-three-tasks.lwt
python -m lwt "--schedule-replay=$trace" tests/cases/concurrency/yield-three-tasks.lwt
```

第一条展示并发文件分析，后两条用不读文件的固定程序验证重放。多文件示例曾出现重放时就绪集合不匹配，详见 [S61 复盘](docs/s61-acceptance-recap.md)；不把一次复跑成功当作所有环境都能重放的证明。

一页速查见[并发契约卡](docs/concurrency.md)，完整语义见[规范 §11](docs/language-spec.md)，三态证据（found/absent/tampered）见[调度证据摘要](reports/s42-schedules/summary.md)，诚实 I/O 重叠实验见[性能报告](reports/concurrency-performance.md)，阶段报告见 [S43 执行报告](docs/s42-deterministic-concurrency.md)。这些是新证据，不修改 S11 正式性能原始数据。

`control_flow.lwt` 的实际输出是 `0\n-1\n2\n-3\n`；`functions.lwt` 的实际输出是 `120\n`。`collections.lwt` 在本阶段实测输出如下，展示 `each` 进入时保存浅快照：

```text
draft
review
["draft", "review"]
[Task{name: "draft", done: true}, Task{name: "replacement", done: false}, Task{name: "late", done: false}]
```

`text_tools.lwt` 从仓库根目录运行；`read_text` 的相对路径也以进程工作目录为基准。`args()` 收到数据文件路径和 `preview` 两个参数，stdout 为：

```text
2
[12, "apple", 5]
[7, "pear", 4]
```

## S10 日志分析器

从仓库根目录运行默认固定样例或过滤示例：

```powershell
python -m lwt app/log_report.lwt -- app/fixtures/sample.log
python -m lwt app/log_report.lwt -- app/fixtures/sample.log --level WARN --keyword retry --top 2
```

完整参数和坏行规则见[应用说明](app/README.md)，实际开发过程见[Agent 开发记录](docs/agent-dev-log.md)。运行应用 CLI 集成测试和有效 LWT 行数统计：

```powershell
python -m unittest discover -s tests -p "test_app.py" -v
python tools/count_lwt_lines.py app/log_report.lwt
python tools/run_app_concurrency.py
```

### S15/S18 日志侦探与交互分析工作台

在支持桌面窗口和 Tkinter 的 Python 环境，从仓库根目录运行：

```powershell
python app/log_detective.py
python -m unittest discover -s tests -p "test_log_detective.py" -v
```

S18 增加“分析工作台”选项卡：可选择日志、输入 Level/Keyword/Top，查看 LWT 生成的摘要、级别与模块图表、前三条示例和此次完整原始报告；五题挑战保留。工作台显示实际 CLI argv，图表只按报告已给计数缩放。Python GUI 负责窗口、构造参数和严格校验报告；日志读取、解析、过滤、统计与排序仍由 `app/log_report.lwt` 经公开 CLI 完成。无桌面环境仍可运行 [确定性演示日志](app/fixtures/showcase.log) 的 CLI 命令和无头测试。操作说明与约三分钟演示顺序见[应用说明](app/README.md)和[S18 展示说明](docs/s18-app-showcase.md)。

S15–S18 已通过主窗口审查并合入本地 `main`。S17 主窗口实际操作了两款 GUI 的主路径；S18 的新增操作和剩余边界按“实际点击/无头测试/未验证”分别记录在[阶段报告](docs/s18-workbench.md)，新发现的 Unicode 边界见[主窗口复核](docs/s18-main-review.md)。

### S19–S20 LWT 语义实验室

从仓库根运行 `python -m app.language_lab`。只读 Python/Tkinter 前端展示固定白名单 LWT 示例，并把程序交给 `python -m lwt` 真实执行。S20 加入先选答案并提交、再运行、最后对照预测反馈、实际 CLI 输出和解释的流程；预测正确性与 CLI 契约核对分开显示，预期运行时错误明确标注为诊断。Tkinter/Tcl 启动失败会写入 stderr 并返回非零退出码。它不是第二个 LWT 应用，课程 Agent 应用仍为 `app/log_report.lwt`。详见 [S20 教学演示说明与实施报告](docs/s20-teaching-demo.md)；无头定向测试分别为 `python -m unittest discover -s tests -p "test_language_lab.py" -v` 和 `python -m unittest discover -s tests -p "test_language_lab_entry.py" -v`。

### S16 独立图形化贪吃蛇

S16 已在 `app/snake_game.py` 提供独立启动入口。贪吃蛇是 **Python/Tkinter 附加演示，并非第二个 LWT 应用**；不会替代 `app/log_report.lwt`，也不计入课程要求的 LWT 有效代码行数。S17 为两个 GUI 提取共享主题并修复 Snake 结束态重开；S18 没有改变 Snake 规则。桌面复核状态见[S18 工作报告](docs/s18-workbench.md)。

应用测试经公开 CLI 运行，不纳入语言黑盒矩阵；S8 历史基线为 194 项，S23 阶段实测为 195 项，S24 阶段实测为 217 项，S26 阶段为 287 项，S42 增至 354 项，S43 增至 **400 项**（含 46 项 `concurrency`）。S10 并发工具使用固定输入分别同时启动 1、2、4 个独立操作系统进程，是**多进程输出一致性**的历史证据、不是性能基准；LWT 的语言级协作并发（单令牌、可重放）由 **S43** 另行提供，见[并发契约卡](docs/concurrency.md)。原始逐试次结果位于[`reports/app-concurrency.json`](reports/app-concurrency.json)。

## S11 性能实验

从仓库根目录运行正式 LWT/Python 成对实验：

```powershell
python tools/benchmark.py
```

默认对 `arithmetic` 和 `array_scan` 两组负载各用 N=100、1000、5000，每个语言/负载/规模进行 10 次独立新进程计时，共 120 个正式子进程，另有 12 个经输出验证但不计时的 warm-up。固定 seed 交错配对运行；计时是包含解释器启动和 LWT 词法/语法分析的端到端墙钟时间，不代表纯运行时速度。原始逐次记录和校验值追加到 [`bench/results.json`](bench/results.json)，可复算的报告在 [`reports/performance.md`](reports/performance.md)。

先做不进入正式统计的校准：

```powershell
python tools/benchmark.py --calibration
```

校准数据仍保存在 JSON 中并标注 `calibration`；不会纳入正式表格。更多协议、环境、源文件哈希和限制见[性能报告](reports/performance.md)。

> **当前状态（S60，2026-12-01，功能分支 `feature/s57-gold-rush`）**：语言黑盒 **404 项**、unittest **854 项**（须用 `py -3.13` + Tk 8.6；本机 `python` 是无 tkinter 的 WorkBuddy 3.13.14，有 2 个测试模块导入失败）、LWT 原生自测 **38 项全通过**（`python tools/run_selftest.py`）、金矿争夺规则自测 **27 项全通过**（`python -m lwt app/lwt_gold/rules_selftest.lwt`）、PPT **21 页**、46×10 确定性稳定；本分支只在本地，`main` 仍是已推送的 v0.3.0 之后热修提交。S44 的引擎加速数字（纯执行 N=5000 提升 1.45–2.99×、启动 `--help` 1.256×）保留为 **S44 历史结论**，不是当前基线；**S57 勘误**：纯执行倍率是在 CPython 3.13.7 的单一栈对齐位置测得的，控制对齐后为 1.29–1.37×（[S57 报告 §6](docs/s57-gold-rush.md)）。计时请用 Python 3.13.13 及以上或 `tools/align_sweep.py`，3.11–3.13.12 的单次墙钟会因栈深差数倍。见 [S44 执行报告](docs/s44-performance.md) 与 [S51 报告](docs/s51-first-screen.md)。

当前实现支持标量、变量/块、I/O、分支循环、函数、数组/record、dict 映射、throw/finally 错误恢复、协作式确定性并发（`spawn`/`join`/通道，见[并发契约卡](docs/concurrency.md)）与文本内置函数、静态函数模块。S27 `--check`、S28 `--profile`、S29 Language Server、S30 调试器和 S31–S33 VS Code 集成都属于开发工具，不属于 LWT 语言语义；LSP 不执行被分析源码，调试器会执行它。S33 阶段语言黑盒为 287 项（历史快照）；工具测试单列于 unittest。S33 在本机 Windows VS Code Extension Host 中实测 287 项发现、选择运行、失败差异、取消刷新和 DAP 断点；本阶段 SHA 的远端 CI、人工鼠标/键盘操作和 VSIX 安装未验证。S23–S30 独立审查记录不完整。S12 与 S42–S56 已合入 `main`，S57–S60 在本地功能分支。详见 [S33 执行报告](docs/s33-testing-workbench.md) 与[最终交付规划](docs/s12-final-delivery-plan.md)。

## S28 执行档案与覆盖率报告

S28 在公开 CLI 增加可选的 LWT 源码级执行档案，不增添源语言语法。它通过显式运行时观察钩子记录函数、语句、decision、recover 和运行错误事件；静态分母来自完整模块 AST。示例命令：

```powershell
python -m lwt --profile reports/run.json examples/modules/main.lwt
python tools/render_lwt_profile.py reports/run.json --output reports/run.html
```

日志应用的两个固定 profile 场景及合并报告可用 `python tools/run_app_profile_scenarios.py` 重新生成；已提交的 [JSON](reports/app-lwt-profile.json) 和[离线 HTML](reports/app-lwt-profile.html) 保留默认与 `WARN + retry + top=2` 两次运行的独立事件。覆盖率不证明正确性；profile 模式有额外运行开销，不得用于 S11 性能对照。该工具不修改 `app/log_report.lwt`，也不更新 S10 并发证据。实现/schema/限制见[执行档案说明](docs/execution-profile.md)，阶段实现、实测与保护文件检查见[S28 报告](docs/s28-execution-observability.md)。S28 已在 main 历史中；固定 profile 证据仍受保护。

## S29 LWT Language Server

`python -m lwt.lsp_server` 启动仅用 stdio 的静态语言服务，提供文档同步、诊断、document symbols、hover 和 definition。它复用 lexer/parser、模块 overlay loader 与 S27 analyzer；不调用 runtime、不执行 LWT 程序，不提供补全/格式化/重命名，也不是完整 VS Code 扩展。协议子集和通用 client 启动方式见[Language Server 使用说明](docs/language-server.md)；`python tools/run_lsp_smoke.py` 会启动真实 server 子进程并生成脱敏固定证据。协议 smoke 不等同真实编辑器集成。S29 已在 main 历史中；编辑器集成见 S31/S32 状态。

## S30 LWT 源码级交互调试器

`python -m lwt.debugger [--commands COMMAND_FILE] [--program-stdin INPUT_FILE] SOURCE [-- ARGS...]` 使用 AST/runtime 调试钩子逐条运行真实 LWT 程序，提供精确行断点、step/next/finish、LWT 调用栈和只读变量查看。调试命令 stdin 与程序 stdin 分离；调试信息写 stderr，LWT `emit` 保持 stdout。VS Code F5 则由 `python -m lwt.dap_server` 提供原生 DAP 断点、Continue/Step、Call Stack、只读 Variables 和输出事件。两者共享 S30 调试控制层，不增加 LWT 语法或改变普通 CLI/profile。见[调试器文档](docs/debugger.md)和[DAP 使用说明](docs/dap.md)。

## S31 VS Code 扩展

本地 VS Code 扩展源位于 `editors/vscode-lwt/`，关联 `.lwt` 文件，复用 S29 LSP、S27 Check、普通 CLI、S30 CLI debugger 和 S32 DAP adapter。Run/Check 使用参数数组，Check 不执行程序；终端 CLI Debug 仍可运行文本调试会话，F5 使用 VS Code 原生 DAP。S33 在 `feature/testing-workbench` 增加官方 Test Explorer API：runner 仍是唯一黑盒事实来源，测试结果 JSON 用 Base64 保留原始输出字节；Debug 仅面向能忠实复现的成功 case，debug session 不等于测试通过。该分支等待主窗口审查，自动 Extension Host 测试不替代人工编辑器验收。扩展限制见[说明](docs/vscode-extension.md)，阶段证据见[S33 报告](docs/s33-testing-workbench.md)，DAP 用法见[DAP 文档](docs/dap.md)。

## S34 LWT 驱动贪吃蛇

从仓库根运行 `python -m app.lwt_snake`。新游戏的移动、食物、随机、计分、碰撞、暂停和复位由 313 行有效 LWT 的 `app/lwt_snake/game.lwt` 计算；Python 只启动一个长期 LWT 进程、校验协议并绘图。原 `python -m app.snake_game` 仍是独立 Python 演示。使用方法见 [应用说明](app/README.md)，[协议](app/lwt_snake/protocol.md)和[阶段报告](docs/s34-lwt-snake.md)。

## S35 可验证对局

LWT Snake 新增“保存本局/载入记录”、真实 LWT 验证、按事务单步/播放以及指定前缀接管。记录包含 INIT、真实 STATE/ERR 和 RESET，接管从新进程重建隐藏状态；坐标缓存只用于已验证的复盘展示。运行 `python -m app.lwt_snake`；无 GUI 验证：`python -m app.lwt_snake.replay --verify app/lwt_snake/replays/demo-parent.json`。文件边界见[格式说明](docs/snake-replay-format.md)，修复与证据见[S35 报告](docs/s35-replay.md)。

## S40 LWT 策略反事实实验台

`python -m app.lwt_snake.counterfactual --explain reports/s40-divergence --catalog app/lwt_snake/strategies/strategy-catalog.json` 先重验 S39 v3 原局及三份 LWT 策略，再展示同一观察轨迹第 2 步的方向分歧与各自只推进一步的游戏分支。`python -m app.lwt_snake.counterfactual_ui` 是只读 Tk 展示；无 GUI 可使用 CLI。命令、固定证据与限制见[应用说明](app/README.md)及[S40 报告](docs/s40-counterfactual-lab.md)。

## S41 LWT 策略差异自动发现

`python -m app.lwt_snake.witness --verify reports/s41-found --catalog app/lwt_snake/strategies/strategy-catalog.json` 对固定搜索结果重新执行有界 LWT 策略咨询，并验证 S40 的一步分支。另有预算 1 的无见证样例与篡改拒绝样例；命令、反馈含义和 GUI 加载方式见[应用说明](app/README.md)与[S41 报告](docs/s41-witness-discovery.md)。

## S57 LWT 金矿争夺：语言内并发的多机器人游戏

最多 4 个机器人在网格上抢金块，每个机器人是一个 `spawn` 出来的 LWT 任务，裁判只经通道和它们通信；规则、四种机器人策略和裁判全部用 LWT 写成（`gold.lwt`/`rules.lwt`/`bots.lwt`），Python 只读行协议并绘图。

```powershell
python -m lwt --schedule=random:7 app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 40   # barrier：任何调度输出都相同
python -m lwt --schedule=random:7 app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 40 --mode eager   # 故意保留的竞态
python -m lwt app/lwt_gold/rules_selftest.lwt                     # 规则的 LWT 原生自测
python -m app.lwt_gold play --bots human,bfs --ticks 8 --moves RRDDLLSS --save match.gold
python -m app.lwt_gold verify match.gold                         # 按存档重跑裁判，逐字节比对
python -m app.lwt_gold view                                      # Tk 观战器，可方向键/WASD 操作人类玩家
```

barrier 结算在 8 种调度下 stdout 逐字节一致，有界模型检查在 4 帧配置下穷举 485 种调度 0 违反；eager 对照组 8 种调度出 3 种终局比分；不建任务的 inline 参照除模式名外与 barrier 逐字节相同。这个应用还反过来测出 `--check`/LSP 的两处崩溃和打包守卫缺陷。参数与协议见[应用说明](app/README.md)，证据与限制见 [S57 报告](docs/s57-gold-rush.md)。

## S58–S60 鲁棒性、架构守卫与模糊测试

S58 以“老师现场随手写一段代码”的角度给解释器做压力测试，修复了两处 v0.3.0 同样存在的缺陷：同时存活超过 8 个任务即永久挂起；约 58 层括号起泄露 Python traceback（现为位置化 `SyntaxError`，退出 2）。见 [S58 报告](docs/s58-robustness.md)。S59 把这类检查固化为两个仓库工具：

```powershell
python tools/check_architecture.py --check-doc docs/architecture.md   # 10 条分层规则 + 架构文档模块表同步
python tools/fuzz_lwt.py --sweep --host --seed 1 --cases 200 --out 新目录   # 病态程序全扫描 + 宿主条件 + 固定种子变异，0 崩溃退出 0
```

同一批 410 例（110 个病态程序全扫描 + 300 例随机变异）在 v0.3.0 上找出 8 个崩溃签名，覆盖 S57/S58 修过的全部 5 个缺陷，在当前分支上 0 崩溃（[证据](reports/s59-fuzz/)，[S59 报告](docs/s59-architecture-fuzz.md)）。

S60 查的是另一半：运行环境对程序做了什么。修复前，运行中按 Ctrl+C 会打印 Python traceback，主任务在 `join` 一个忙任务时 Ctrl+C 甚至停不下来；`| head -1` 截断输出、在被关闭标准输入的环境里启动，也都打印 traceback。现在中断统一输出 `lwt: interrupted` 并以 130 退出（宿主信号，不占语言的 0/2/3/4），输出端关闭报带位置的 `RuntimeError: could not write standard output`（退出 3），被关闭的标准输入按输入结束处理，REPL 中 Ctrl+C 只丢弃当前语句。模糊测试新增 `--host` 阶段：51 次中断/关闭输出运行，当前分支 0 个签名，S59 上 3 个（[证据](reports/s60-host/)，[S60 报告](docs/s60-host-conditions.md)）。

## S12 最终交付

课程八项提交物、仓库外新克隆实测和限制见[最终验收清单](docs/final-acceptance-checklist.md)与[S12 执行报告](docs/s12-final-delivery.md)。可编辑的[系统介绍 PPT](slides/LWT介绍.pptx)配套[演示脚本](docs/demo-script.md)和[答辩问答卡](docs/defense-qa-card.md)。S12 候选已通过主窗口复核、快进进入本地 `main`，候选精确 SHA 的远端 CI 四格成功；现场人工 GUI 验收仍未完成。无需 GUI 的策略证据链可按演示脚本运行公开 CLI。
