# S10 Agent 开发记录

> 本文件从 S10 起按阶段追加，现记录到 S61。快速检索请看 [S0–S61 总索引](s61-acceptance-recap.md)；这里是应用与工具开发记录，不是逐条聊天存档。S10–S39 与 S40–S56 由 Codex 执行窗口实施；S57–S60 由 WorkBuddy 规划复核窗口在同一对话中直接实施（平台未暴露精确模型标签，不作推断）。各节只记可观察的需求、产出、复核修正与证据，不含隐藏思维链；“复核”除特别注明外都是 AI 复核，不是人工逐行审查（分工见[人机分工证据表](human-agent-collaboration.md)）。

日期：2026-10-07。本文只记录可观察的指令、文件、提交、命令结果和审查状态，不包含隐藏思维链。

## 身份、基线与方法

- **阶段分支：** `stage/s10-agent-log-analyzer`。
- **基线：** 已审查并合入本地 `main` 的 S9 状态 `a4bb0116ff44b91496d265b4eb3dc2d5e27cadae`；开工时工作区干净，远端 `origin/main` 为 `de608f7fbf50946715d370df014657169eb8f26d`，仍处 S4。
- **执行环境：** Windows 11 `10.0.26200`，Python `3.13.7`，64 位；本阶段不安装第三方依赖。
- **Agent/模型：** Codex 执行窗口。平台没有向本记录暴露精确模型标签或本任务内部 session ID；不推断模型路由。没有把自动 `lwt-app` Skill 触发记作已观察事实。
- **Skill 使用方式：** 按 S10 提示显式读取并遵循 `.agents/skills/lwt-app/SKILL.md`，并查阅其链接的开发指南、正式语言规范和测试覆盖矩阵。当前界面不能验证 Skill 是否被自动选中。
- **实际任务：** 用户派发的“S10 执行任务：Agent 编写完整 LWT 日志分析器与并发读取验证”。任务要求只用 LWT 实现只读日志分析，应用逻辑不进入 Python 驱动；冻结输入/CLI/报告契约；通过公开 CLI 测试；用固定文件对 1/2/4 个独立进程各做 5 次并发读取；记录原始输出、退出码、SHA、时间和环境；不改语言语义、不做 S11 性能比较、不合并或推送。

## 设计与实现决定

1. `app/log_report.lwt` 先完整解析并验证应用参数，再读文件或输出报告。参数错误通过 LWT `fail()` 产生单行 usage 运行时诊断，stdout 为空。输入文件读取失败沿用 `read_text()` 的运行时错误行为，不捕获或伪装解释器错误。
2. 有效记录只按 `|` 分割后的字段数恰为 4 判断；空字段合法，坏行继续计数并继续处理。逻辑行拆分只从非空文本最后移除一个由终止 LF 产生的空分割项；此前的空行保留并计作坏行。
3. `--level` 精确匹配 level；`--keyword` 用规范已有的 `split(message, keyword)` 判断 message 子串，不检查其他字段。两个筛选条件是 AND。级别按名字升序，模块按 count 降序、名字升序；`--top` 不影响级别统计和前三条示例。
4. LWT 没有字符串索引。`--top` 的 ASCII 数字校验在 LWT 中依次用每个数字字符串调用 `split` 并移除出现项，再确认没有剩余字符，然后调用 `to_int()`；负号、加号、空白、空串和非数字会得到 usage 错误。单独记录 `has_top`，因此显式重复 `--top 5` 也会被拒绝。
5. 聚合只用 LWT 数组与 record 线性查找，不添加字典、类、解释器 API 或其他内置函数。若有 `R` 条匹配记录、`M` 个不同模块和 `L` 个不同级别，聚合为 `O(R×(M+L))`；级别选择排序 `O(L²)`；输出 `K=min(M, top)` 个模块的选择排序 `O(M×K)`。应用一次性读取整个文件并保留逻辑行。
6. 并发驱动的线程池/barrier 只负责同时启动外部子进程。被测应用始终是 `python -m lwt`；用参数列表、`shell=False`、显式仓库 `cwd`、有限 timeout 和 `communicate()` 收集输出。每轮比较字节、返回码和 stderr，并在试验后复核固定输入哈希。

## 可观察工作记录

| 顺序 | 提交/节点 | 实际工作和结果 |
|---:|---|---|
| 1 | 基线 `a4bb0116ff44b91496d265b4eb3dc2d5e27cadae` | 核对当前分支、工作区、远端和 S9 审查状态；确认预期基线一致；从本地 `main` 创建 S10 阶段分支。 |
| 2 | `f7bde96f95861c6090d343b0a181061b93b3d601` | 添加 LWT 应用、固定样例和异常 fixture、`app/README.md`、`tools/count_lwt_lines.py` 及初始公开 CLI 集成测试。样例 CLI 实际输出与规范样例一致。 |
| 3 | `476084d7ddee26b14c8170585343b1cbcd37c7c1` | 添加 120 行并发 fixture 和独立进程测试工具。首次并发运行对 1/2/4 进程各 5 轮均观察到输出一致、成功退出且 stderr 为空。 |
| 4 | `da8210f7d9b6786fe4f5efedfa10bec4f685ea32` | 自查后增强驱动：记录并检查输入文件试验前后 SHA-256，输入有变化时整体失败；再次运行完整并发试验。 |
| 5 | `4e010043cde9239128ec13d61ec15e0ca2a44117` | 增加 6000 位十进制 `--top` 集成测试，确认 CLI 输入经 LWT `to_int()` 处理，不触发宿主 Python 的十进制位数限制。 |
| 6 | 本提交前的收尾 | 更新根 README、`project.md`、总体方案、详细规划和阶段路线图；准备本开发记录。当前主窗口审查尚未发生，不能记录审查通过或人工审查修复。 |

### 自查修改、命令失败与修复

- 编写参数解析时，自查发现默认 `top=5` 不能用来判断用户是否已显式提供 `--top`，因此在 `Options` record 增加 `has_top`，确保第二个 `--top 5` 也按重复参数拒绝；在自动化测试前完成修正。
- 自查发现空字符串不能被 `begins_with_option()` 误判成以 `--` 开头，否则空 keyword 会被报告成缺少值。函数增加空串特例，并由参数集成测试覆盖。
- 早期先调用 `python tools/count_lwt_lines.py app/log_report.lwt` 时，计数工具尚未创建，命令返回文件不存在；随后新增工具并重跑成功，结果为 246。该次顺序失误不是 LWT 应用或测试失败。
- 本阶段未发生应用 CLI、S10 集成测试或并发验收失败；首次正式定向测试即通过。主窗口人工审查仍待进行。

## 实际验证

| 命令 | 实际结果 |
|---|---|
| `python tools/run_tests.py` | S8 语言黑盒仍为 194 项，194 通过、0 失败；应用测试没有并入 S8 用例矩阵。 |
| `python -m unittest discover -s tests -q` | 199 项通过（S9 的 174 项基线 + 25 项 S10 应用测试）。 |
| `python -m unittest discover -s tests -p "test_app.py" -v` | S10 定向集 25 项通过。 |
| `python -m compileall -q lwt tests tools` | 退出码 0。 |
| `python tools/count_lwt_lines.py app/log_report.lwt` | `Effective LWT lines: 246`；排除空行、纯注释行和仅花括号/分号的行。 |
| `python -m lwt app/log_report.lwt -- app/fixtures/sample.log` | 退出码 0、stderr 空；stdout 与 `app/fixtures/sample.expected.txt` 逐字匹配。6 条有效、1 条坏记录。 |
| `python -m lwt app/log_report.lwt -- app/fixtures/sample.log --level WARN --keyword retry --top 2` | 退出码 0、stderr 空；1 条匹配，level 为 `WARN|1`，module 为 `cache|1`，示例为规范指定的 WARN retry 行。 |
| `python tools/run_app_concurrency.py` | warm-up 成功；在提交 `4e010043cde9239128ec13d61ec15e0ca2a44117` 上对 1、2、4 个进程各完成 5 个试次，共 35 个进程；每个 stdout 与 warm-up 字节相同，所有 return code 为 0、stderr 为空，输入前后哈希一致。 |
| 本地干净克隆复现 | 使用 `git clone --local --no-hardlinks --branch stage/s10-agent-log-analyzer <repo> <temp>/checkout` 创建临时克隆，克隆 HEAD 为 `99acb37af431b1ba40f9266c1d67ee0e393d9f9f`；在克隆根目录运行 README 默认命令 `python -m lwt app/log_report.lwt -- app/fixtures/sample.log`，退出码 0、stderr 为空，stdout 与克隆内 expected 文件逐字匹配。临时克隆在测试结束时删除。 |

并发固定文件为 `app/fixtures/concurrency.log`，120 条记录、7846 bytes，SHA-256 `512fa16f3d0ea7911709dbf4ee5a3ba13a05f926be01c071106973aa9909a118`。应用源文件来自提交 `f7bde96f95861c6090d343b0a181061b93b3d601`，其 SHA-256 为 `39807dd117813578896bc68165f161c48c106a99603a22406c7e4e637aa8acc1`。最后一次试验每组 5 个批次墙钟时间（毫秒）为：1 进程 `[114.724, 117.517, 119.408, 116.536, 119.902]`；2 进程 `[128.779, 133.330, 131.858, 133.494, 132.105]`；4 进程 `[141.669, 141.270, 139.623, 142.419, 139.272]`。每个子进程的返回码、完整 stdout/stderr Base64 原字节、长度和 SHA-256，以及命令、OS、Python、日期和计时数据均在 [`reports/app-concurrency.json`](../reports/app-concurrency.json)；方法、结果表和限制见 [`docs/app-concurrency.md`](app-concurrency.md)。

计时采用 `time.perf_counter_ns()` 测整批端到端墙钟时间，包含子进程启动、Python 导入、LWT 词法/语法分析、应用执行、输出和文件读取；不将其解释为纯磁盘吞吐、LWT/Python 性能对比或“更多进程更快”。Python 标准库接口依据官方 [subprocess 文档](https://docs.python.org/3/library/subprocess.html)和 [time.perf_counter_ns 文档](https://docs.python.org/3/library/time.html#time.perf_counter_ns)，访问日期为 2026-10-07。

## 审查状态与限制

- 自查已核对语言规范约束、CLI 边界、报告布局、空字段、末尾 LF、连续换行、坏行后继续处理、Unicode 子串、大小写、并列排序、0/默认/top 1、参数失败诊断和文件读取失败。
- 没有变更 `lwt/`、语言规范、S8 的 `tests/cases/` 或覆盖矩阵；没有 Python 日志解析/聚合实现。
- 当前仅在 Windows 11 / Python 3.13.7 运行；没有在 Linux 或 Python 3.10 运行本应用。S8 既有远端 Actions 未触发状态不因本阶段而改变。
- 并发数据对固定提交、固定输入和本机环境有效；OS 文件缓存、后台负载及应用一次性读全文件限制仍适用。输入没有被应用修改；不测试其他写进程同时改写文件。
- S10 实现和测试完成，**等待主窗口审查**；本记录不预写审查通过。阶段分支未推送、未合入 `main`，S11 未开始。

## S15｜日志侦探 GUI 与 CLI 集成（2026-10-07）

### 接收任务和范围判断

- **实际任务：** 用户派发 S15，要求在保留 S10 LWT 日志分析器和既有证据的情况下，增加可实际交互的 Python/Tkinter 桌面小游戏；题目统计必须来自公开 LWT CLI。另要求无头自动测试、Tk 可用时手动验收、同步阶段文档并按代码/测试/文档分次提交。
- **阶段基线：** 本地 `main` `f6ef8c62737c91a18b793c12658804cba7fca810`，工作区初始干净；从该基线创建 `stage/s15-log-detective-gui`。开工时远端跟踪值和实时 `git ls-remote origin refs/heads/main` 为 `de608f7fbf50946715d370df014657169eb8f26d`，不作为分支基线。
- **保留的契约：** `app/log_report.lwt` 246 行有效 LWT；既有 CLI 默认和 AND 过滤输出；25 项 `tests/test_app.py`；固定并发输入及其历史 raw/Markdown；不改运行时、正式语言规范、黑盒矩阵和 S11 性能 raw。课程要求的 ≥200 行 LWT 应用仍是应用主体，GUI 是宿主端体验增强。
- **环境事实：** Windows CPython 3.13.7；`tkinter` 可导入，Tk 8.6。`python -m tkinter` 诊断窗实际显示 Tcl/Tk 8.6.15 并通过 Quit 关闭。Tkinter 可为可选模块，不能推断所有 Python 安装都提供 GUI。

### 设计选择和实际迭代

1. 将模块分成无 Tk 的 `app/log_detective_core.py`、Tk 视图 `app/log_detective_ui.py` 和启动入口 `app/log_detective.py`。根路径由 `__file__` 定位；入口路径可以从仓库外以绝对路径启动。
2. 五道默认题覆盖 INFO、WARN、`retry` 关键词、ERROR 和 `WARN AND retry`。每题调用 `sys.executable -m lwt ...`，使用 argv 列表、`shell=False`、仓库根 `cwd`、UTF-8 和 20 秒 timeout。Python 只从完整 LWT 报告严格读取且只接受唯一一行 `Matched records: N`；不读/拆分日志、不计算答案。
3. GUI 查询放入后台线程，通过 `queue.Queue` 返回结果，窗口控件只在 Tk 主线程更新；入口导入不创建根窗口。答案支持 Enter；题号、进度、分数、正误文字、正确答案、最终得分和重开均有明确状态。
4. 报告解析拒绝缺失、重复、负数、非十进制字段；捕获 Python 十进制整数位数限制并转成可读分析器错误。进程超时、启动失败、无效参数、CLI 非零退出和意外报告格式也转成 `AnalyzerError`。界面捕获可读错误，仍可重开或另选日志。
5. 早期集成测试曾错误假设报告会回显过滤命令；实际固定 stdout 只含统计内容，没有参数回显。我依据 S10 CLI 契约把断言改为核对 `WARN|1` 和真实示例记录后重跑通过，没有修改 LWT 程序。
6. 自查时发现报告子进程结束后未重渲染答题按钮状态，且失败查询时提交按钮可能提前启用。修正为查询结果成功后才允许提交，并在完整报告窗口打开后恢复当前游戏控件；修复单独提交，避免把此状态问题留给主窗口。
7. 桌面窗口启动并显示。另从临时目录以绝对入口路径启动了第二个窗口，窗口成功创建；其他窗口遮挡了默认路径完整内容。开始时观察到默认样例与 0/5 起始画面；后续观察到第 4/5 题、答错文字、正确值 2、当前输入 6、得分 0、下一题按钮，以及“挑战完成”结果页。操作期间计算机使用工具报告桌面用户输入，无法把后续点击/输入归因于本执行窗口；因此不将正确作答、报告窗口、重开、自选文件、错误恢复、键盘和缩放的完整人工流程记作已通过。该限制在 [`s15-app-gui.md`](s15-app-gui.md) 中保留，供主窗口复核。
8. 没有实施独立 Agent 盲测或把自动路由说成触发；也没有独立主窗口代码审查。本记录只含执行窗口自查和实际命令证据。

### 提交

| 顺序 | 提交 | 内容 |
|---:|---|---|
| 1 | `b8cb5604ba5e8968b099b9b42e52f90fc74ac573` | 桌面启动入口、纯查询/报告/游戏状态逻辑和 Tkinter UI。 |
| 2 | `2c49b356bfc34c3f56ff6b2a22705127dddafa2b` | 11 项无头单元及真实公开 CLI 集成测试。 |
| 3 | `5fd6f399814577b5d180905007fb7059ac73cd62` | 复核后修复完整报告完成时控件状态恢复和查询前答案按钮状态。 |
| 4 | 文档提交 | 本开发记录、S15 报告以及 README、project、总体方案、详细规划和路线图更新；文档提交的最终 SHA 由执行报告给出。 |

### 实际命令和结果

| 命令/检查 | 结果 |
|---|---|
| `python --version` | Python 3.13.7，退出码 0。 |
| `python tools/check_project_integrity.py` | 退出码 0；194 cases、287 matrix links、194 referenced cases。 |
| `python tools/run_tests.py` | 退出码 0；语言黑盒 194/194 通过。 |
| `python -m unittest discover -s tests -q` | 退出码 0；230 项通过。 |
| `python -m unittest discover -s tests -p "test_app.py" -v` | 退出码 0；原 S10 应用测试 25 项通过。 |
| `python -m unittest discover -s tests -p "test_log_detective.py" -v` | 退出码 0；11 项通过，含默认/AND/Unicode 路径真实 CLI 集成、状态机及错误处理。 |
| `python -m compileall -q lwt tests tools bench app` | 退出码 0。 |
| `python tools/count_lwt_lines.py app/log_report.lwt` | 退出码 0；有效 LWT 行数 246。 |
| `git diff --check` / `git diff --check main...HEAD` | 退出码均为 0；没有空白错误。 |
| Markdown 本地链接与代码围栏 | 19 个 Markdown 文件、426 个本地链接；代码围栏平衡，检查通过。 |
| 默认 CLI 示例 | 退出码 0，stderr 空；6 条匹配、6 条有效记录、1 条坏记录，与已提交期望输出契约一致。 |
| `--level WARN --keyword retry --top 2` CLI 示例 | 退出码 0，stderr 空；1 条匹配，`WARN|1`、`cache|1` 和 `retry scheduled` 样例。 |
| `python tools/run_app_concurrency.py` | 在临时一次性 worktree 的最终代码提交 `5fd6f399814577b5d180905007fb7059ac73cd62` 中执行以避免覆盖 S10 已提交 raw；退出码 0。Warm-up 成功，1/2/4 进程各 5 轮、共 35 个子进程；每个 stdout 与 warm-up 字节相同，所有 return code 为 0、stderr 为空，输入 SHA-256 前后未变（`9db070518d4bfa375e62eca0000e84835432e03e4156778b6c204a7a50321214`）。批次毫秒：1 `[187.911, 172.352, 180.338, 168.139, 195.441]`，2 `[192.580, 200.891, 183.362, 181.600, 181.868]`，4 `[190.779, 206.275, 192.049, 192.046, 199.309]`。临时 worktree 中生成的 raw 已随目录删除，原始 S10 报告文件未改；不据此作性能结论。 |

正式 S11 `bench/results.json` 未重新运行或改写。Python 3.10、远端 Actions 和完整可归因的人工 GUI 操作轨迹尚未验证；Python 3.10、远端 CI、新克隆、PPT 和最终演示交由 S12。S15 没有合并或推送，当前结论为**实施完成，等待主窗口审查**。

## S16｜应用复检与独立贪吃蛇（2026-10-07）

- **分支与基线：** `stage/s16-app-review-snake`；基线为已审查本地 `main` 的 `09cf5f5eb4d1dded17fd43b84d3e5b48e0dd62b6`。开工时工作区干净，S15 最终提交 `390d484e2f21a044fcd8c9e8121712c215e1b309` 为基线祖先。实时 `origin/main` 为 `de608f7fbf50946715d370df014657169eb8f26d`，本地比远端领先 44 个提交；未推送。
- **工作范围：** 完成 S15 GUI 遗留的桌面可用性检查；定向审计 S10/S15 应用及相关测试/fixture/并发文档；新增独立 Python/Tkinter 贪吃蛇、无头核心、界面、规则测试和文档。课程要求的 246 行有效 LWT 日志分析器仍是 LWT 应用主体。
- **审计结论：** S10/S15 自动测试和代码复核没有发现可稳定复现的缺陷。子进程继续使用参数数组、`sys.executable -m lwt`、仓库根 `cwd`、`shell=False`、UTF-8 与 timeout；工作线程只等待 CLI，Tk 更新由主线程队列轮询处理。未改日志分析器、CLI 契约或现有应用实现。
- **贪吃蛇提交：** `930c6d13d8f7cbffb9cb98a91e81b64ff846d2ef` 添加启动入口、纯状态核心、Tkinter Canvas UI 和 11 项无头测试。实现固定 tick、碰撞、增分/增长、反向输入拒绝、即将离开的尾格规则、自动失焦暂停、随机空格投食与满盘胜利。
- **人工 GUI 验收限制：** `python -c "import tkinter; print(tkinter.TkVersion)"` 实际输出 Tk 8.6，但本会话桌面工具返回 `apps: []`，`cua.listApps()` / `cua.listWindows()` 不可用，无法实际点击、键入或归因窗口操作。因此 S15 游戏的计分/报告/重开/文件选择/错误恢复/Enter/缩放均未验证，Snake 的窗口/按键/缩放/焦点实测也未验证。完整逐项记录在[`docs/s16-app-review-snake.md`](s16-app-review-snake.md)。
- **最终自动验证：** `python -m unittest discover -s tests -p "test_snake_game.py" -v` 11 项通过；S15 `test_log_detective.py` 11 项通过；S10 `test_app.py` 25 项通过；全量 unittest 241 项通过；黑盒测试 194/194；完整性检查 194 cases / 287 matrix links / 194 referenced cases；compileall 通过；LWT 行数 246；默认和组合过滤 CLI 均退出码 0。
- **历史证据：** 未运行 `python tools/run_app_concurrency.py`，因为没有发现影响既有并发结论的缺陷且该命令会覆盖受保护 raw；未运行正式性能基准。S10 并发记录和 S11 性能 JSON/报告未更改。S12 未开始。
- **阶段状态：** 实施完成，等待主窗口审查；没有合并或推送。完整命令表和风险列于[`S16 执行报告`](s16-app-review-snake.md)。

## S17｜应用复检与 GUI 视觉/交互打磨（2026-10-07）

- **基线与分支：** 开工在干净 `main`，HEAD `ffc276f941c591f804ad7b78d976c36ee87bf59a`，与提示规划基线相同。`git status -sb` 显示本地 `main` 比 `origin/main` 跟踪值 ahead 48；本阶段未查询实时远端，未同步或推送。由该基线创建 `stage/s17-app-polish`。
- **桌面接口与启动尝试：** `cua.getState()` 返回 `apps: []`，只列浏览器表面且浏览器状态请求失败；没有截图、点击或键盘输入操作。Windows CPython 3.13.7、Tk 8.6。代码修改后分别启动 `app/log_detective.py` 与 `app/snake_game.py`；系统主窗口标题为 `LWT 日志侦探` 和 `LWT 贪吃蛇`，两者窗口句柄非零，WM_CLOSE 后进程均以退出码 0 结束。没有人工执行窗口中的任何玩法流程。
- **审查与改进：** 核对 S10 LWT CLI 边界、S15 worker/queue/Tk 主线程交互与关闭轮询、Snake 单挂起 `after` 定时器和焦点暂停。新建共享 `app/ui_theme.py`，使用 Tk `TkDefaultFont` 回退；日志侦探更新卡片、动态换行、正误/忙闲状态显示、Enter 事件收尾和关闭轮询取消；Snake 更新 HUD/控制说明/动态遮罩与小格网格细节。
- **缺陷复现与修复：** GAME_OVER/WON 的旧主按钮分支只调用 `restart()`，无头复现得到 `ready` 且 tick 不会安排，与“再来一局”文案不符。`SnakeGame.activate_primary_action()` 现在对终态重置后立即开始；应用主按钮共用该状态动作。添加终态输局、满盘胜利各一项回归，断言新局状态 RUNNING、得分归零、蛇身重置。此结果是可控状态测试，不是 GUI 点击实测。
- **代码/测试提交：** `7412e83` 整理两款 UI 与共享主题；`8e5d26c` 加入 Snake 终态动作回归测试。完整 SHA 与最终文档提交见阶段执行报告和 Git 日志。
- **实际自动验证：** Snake 定向 13 项、Log Detective 11 项、S10 应用 CLI 25 项、全量 unittest 243 项通过；黑盒 194/194；完整性检查 194 cases / 287 matrix links / 194 referenced cases；compileall 通过；有效 LWT 行数 246；默认与组合过滤 CLI 退出码 0。`git diff --check` 通过。完整命令摘要、人工验收矩阵和保护文件 Git blob ID 对比见 [`docs/s17-app-polish.md`](s17-app-polish.md)。
- **保护范围：** 六个保护文件 `app/log_report.lwt`、`tests/test_app.py`、S10 并发 JSON/报告和 S11 性能 JSON/报告的工作区 blob ID 均与基线一致。没有改动 `lwt/`、规范或 S8 黑盒；未运行 `tools/run_app_concurrency.py` 或 `tools/benchmark.py`。
- **阶段状态：** 实施完成，等待主窗口审查。两款 GUI 的具体交互、缩放、焦点切换和状态提示需在具有窗口输入/截图能力的环境逐项确认；S12 未开始，阶段未合并或推送。

## S18｜LWT 驱动交互分析工作台与应用证据强化（2026-10-27）

- **实际接收的 Agent 提示：** 用户要求在已审查本地 `main` `8be88474316238532294f6bb7e83b0cdb8ebfdb5` 上建立 `stage/s18-lwt-analysis-workbench`，按“纯报告解析与测试 → GUI 工作台与测试 → 数据/文档与阶段状态”实施；新增可过滤、查看图表和同一次 LWT 原始报告的分析工作台，保留五题挑战与独立 Snake，保护 S10/S11 原始证据，不执行 S12。
- **Agent 生成内容：** 纯报告模型 `app/log_report_view.py`、13 项报告/状态测试、Tk 工作台 `app/log_workbench_ui.py`、原日志侦探集成、确定性 UTF-8 演示日志、应用展示说明和本阶段报告。没有生成第二套 Python 日志解析/聚合代码；没有改写 `app/log_report.lwt`。
- **人工/执行窗口复核与修正：** 先读取课程要求、S17 主窗口复核、S18 规划和现有 CLI/GUI/测试；实跑开工基线。检查解析器时发现原先用 `startswith("Total lines: ")` 判定重复字段，会误拒绝一条合法示例记录，其时间戳恰以该文本开头；改为只匹配完整的“字段名: 数字”行，并补专门回归。检查大窗口布局，发现挑战视图把反馈行设置为扩展行，改为答题区下方扩展。审查异步状态时加入请求版本，条件变化或切走选项卡后不接受旧结果。解析器只消费已有 LWT 报告；Top 排行截断不要求模块计数之和等于匹配数。
- **可归因实测：** 基线黑盒 194/194、unittest 243；实施后黑盒 194/194、unittest 256、新增 13、S10 25、旧挑战 11、Snake 13、完整性 194/287/194、compileall 和 246 行统计均通过。公开 CLI 的默认、组合过滤、零匹配、Top 0、丰富 fixture、错误退出均实跑。桌面实际启动并点击工作台默认查询，截图显示 7/6/1/6、级别各 2 和实际 argv；随后工具在继续输入条件时检测到其他用户输入并中断，故不把第五题、文件选择、错误恢复、Snake 键盘等列为本轮手工通过。完整记录见 [S18 工作报告](s18-workbench.md)。
- **责任与状态：** 这是 Agent 辅助开发且经执行窗口复核和实际测试的阶段成果，尚无主窗口独立审查结论；未合并/推送，S12 未开始。Snake 是 Python/Tkinter 附加演示而非 LWT 应用。课程的 Agent 应用证据主体仍为 246 行 LWT 日志分析器与公开 CLI。

## S19｜LWT 语义实验室、报告边界修复与展示增强（2026-10-27）

- **实际接收的任务提示：** 用户要求从已审查本地 `main` `c966f97096fd590a77176c9b18f8f45fee5fed31` 创建 `stage/s19-language-lab-robustness`；先用公开 CLI 复现报告 `splitlines()` 对合法 U+2028 的误拆，再严格按 LF 修复；实现固定白名单、只读、后台运行的 Python/Tkinter 语义实验室，展示源码、规范章节、观察点、真实 CLI 命令及输出；为 GUI 相关功能补无头和 CLI 证据；更新全部状态文档并分层提交。明确禁止修改 LWT 运行时/语言规范、日志统计实现、保护的 S10/S11 数据、合并/推送或开始 S12。
- **Agent 生成内容：** `app/language_lab.py` 启动入口、`app/language_lab_core.py` 固定六例清单/只读源码加载/受限子进程/结果预期与状态机、`app/language_lab_ui.py` Tk 前端；新增 `examples/language_lab/division_by_zero.lwt` 和 `tests/test_language_lab.py` 十一项测试。六类示例实际复用分支循环、递归、数组/record/each 浅快照、文本函数与 CLI 参数、stdin，以及运行时错误定位。
- **复核补强：** 代码提交后继续检查启动失败路径，发现系统没有 Tkinter 时顶层导入会先产生回溯。将 Tk 导入移入 `launch()` 并转换为可读 `RuntimeError`，增加缺失 Tkinter 和 Tcl 无显示环境两项测试；`test_language_lab.py` 从 9 项增至 11 项。
- **人工代码复核与修正：** 先构造 UTF-8 日志 `t|INFO|app|alpha<U+2028>beta` 并调用 `python -m lwt app/log_report.lwt -- <临时日志>`；CLI 退出码 0、stderr 空且报告原文保留 U+2028，但旧视图解析器误报“匹配示例数量与匹配数不符”。改为只移除协议末尾一个 LF 并按 `"\n"` 拆分；未放宽标题、字段顺序、重复项、计数关系、Top 截断或示例数校验。回归覆盖 U+0085/U+2028/U+2029/VT/FF，并保留额外末尾 LF、缺字段、重复字段与错误计数的拒绝例。复核语义实验室没有任意源文件入口、不调用 `eval/exec`，子进程使用 argv、UTF-8、仓库根 cwd、`shell=False` 与 12 秒 timeout；工作线程只向队列写结果，Tk 只由主线程更新。布局令源码/输出面板占据扩展行。
- **真实 CLI 结果：** 六个例子都经 `sys.executable -m lwt` 实跑，均与白名单中的 stdout/退出码预期一致。控制流为 `0\n-1\n2\n-3\n`；递归为 `120\n`；集合输出 `draft`、`review`、观察数组和最终 `Task` 数组；文本/参数为 `2`、`[12, "apple", 5]`、`[7, "pear", 4]`；stdin 输入中文并按预期回显；错误例退出码 3，stderr 定位到 `:2:8: RuntimeError: division by zero`，没有 Python traceback。
- **桌面验收边界：** 启动自身窗口后发现其他应用占据/遮挡桌面，未继续向日志侦探、语义实验室或 Snake 发送点击/键盘输入；关闭了本轮启动的进程。故工作台组合查询/旧结果清除/原始报告/零匹配/文件恢复/Unicode 路径/缩放、第五题结束页及重开、Snake 按键/失焦/终态重开均没有本轮人工点击证据。详见 [S19 执行报告](s19-language-lab.md)，不把无头状态测试或窗口几何信息冒充人工验收。
- **实际验证：** `python tools/run_tests.py` 为 194/194；项目完整性 194 cases/287 links/194 IDs；全量 unittest 268 项；S10 应用 25、报告视图 14、语义实验室 11、日志侦探 11、Snake 13 项定向测试均通过；compileall、246 行 LWT 统计、28 个 Markdown 文件/520 个本地链接/围栏检查与最终 `git diff --check main...HEAD` 均通过。默认及 WARN/retry 示例用公开 CLI 实跑。保护文件差异为空。
- **责任与状态：** 课程 LWT 应用 `app/log_report.lwt` 保持 246 行，S10 CLI 测试保持 25 项；语言黑盒仍为 194/194。没有修改运行时、正式语言规范或语言黑盒矩阵。保护的 S10 并发和 S11 性能文件未改，且没有运行证据生成器。阶段提交与完整检查结果以 [S19 执行报告](s19-language-lab.md)为准；实施完成，等待主窗口审查。S12 未开始。

## S20｜课程演示交互与 GUI 验收收口（2026-10-27）

- **实际接收的任务提示：** 用户要求从已审查的本地 `main` 基线 `44f85e9b2b3a1c3c12e57f66d0adb286588ffbf6` 创建 `stage/s20-teaching-demo-acceptance`；修正 Tkinter/Tcl 启动失败退出码；将现有六个 LWT CLI 教学示例改成先预测、再运行、最后解释；尝试桌面验收并区分实操、无头测试和未验证；更新阶段文档、分层提交。明确保留 S10/S11 证据，不改 LWT 语义/运行时，不合并、推送或开始 S12。
- **计划基线差异：** `docs/s20-optimization-plan.md` 初稿写的是 `3057df6...`，用户当前指令明确指定 `44f85e9...`；执行窗口核验后使用指定的 `main` HEAD，未用落后的 `origin/main` 覆盖。`origin/main` 实际 ref 为 `de608f7fbf50946715d370df014657169eb8f26d`，相对基线落后 69 个提交，未 fetch 或推送。
- **Agent 实施内容：** 将入口改为 `main() -> int`；只捕获 Tk/Tcl 预期启动错误并返回 1，正常 shim 主循环退出返回 0；未预期 UI 异常保留 traceback。六个 `LabExample` 增加题目、有限选项、固定答案和解释；`LabSession` 增加选择/提交/重置/关闭、过期 revision 拒绝和预测正确性状态；Tk 前端在提交前禁用运行、运行中锁定可能改变状态的控件，并通过主线程队列更新界面。
- **人工代码复核与修正：** 复核发现通用“符合记录预期”不足以让答辩人理解 exit 3 是正确的预期诊断；加入结果摘要，使成功例标注成功、预期错误例明确写“按预期报告 RuntimeError”，并测试该摘要。核对六例固定答案与 stdout/退出契约一致，预测正确性与实际 CLI 契约不共用一项状态。未增加任意源码、Python 解释、`eval/exec`、第三方依赖或 LWT 语法。
- **入口证据：** 四项真实子进程测试覆盖 Tkinter 导入失败、Tcl 初始化失败、隔离成功 shim 和未预期 UI RuntimeError。前两项 stdout 为空、stderr 有诊断、非零退出且无 traceback；成功 shim 返回 0；未预期 RuntimeError 返回非零并保留 traceback。
- **六例 CLI 结果：** 六个示例均用实际 `sys.executable -m lwt` 子进程复跑并与固定预期吻合。控制流 stdout `0/-1/2/-3`；前向递归 `120`；集合快照访问 `draft/review`，并显示更新后的 record 数组；文本/参数首行 `2`，随后两行列表；stdin 接收 `LWT 输入演示` 并按例输出；除零返回 exit 3、`:2:8: RuntimeError: division by zero`、无 Python traceback。使用 `--` 的文本例参数是 `examples/fixtures/text_tools.txt` 与 `preview`。
- **桌面验收：** 启动了语义实验室目标窗口并取得目标窗口截图；截图显示另一应用窗口覆盖目标窗口，无法确保输入可归因。本窗口遵守任务要求，在第一次观察后没有激活、点击、键入或向其他应用切换；本轮所有 GUI 人工操作（语义实验室、分析工作台、日志侦探、Snake）均未验证。窗口启动/句柄不作为 GUI 交互通过。无头和 CLI 证据分别列在 [S20 实施报告](s20-teaching-demo.md)。
- **可归因回归：** `python tools/run_tests.py` 194/194；完整性 194/287/194；全量 unittest 276（较 S19 的 268 增加 8）；语义实验室 15、入口 4、报告视图 14、日志侦探 11、Snake 13、S10 应用 25 均通过；compileall 通过，LWT 行数 246。每条命令及 GUI 未验证项见 [S20 实施报告](s20-teaching-demo.md)。保护的六个 S10/S11 文件相对基线无差异，没有运行会改写原始证据的生成器。
- **分层提交：** `236c54dbe37e59e4fbc1b6e87c9302edbd125a17`（入口和入口测试）、`fea8aff2d4eab3bff61e5c607478d4f3b327c65a`（预测数据/状态与测试）、`5104a8f89b8efe4739bd6e9bb439563a6d716c2d`（Tk 交互）。阶段报告和规划/说明文档作为最后提交；最终阶段 HEAD 见本窗口交接。
- **责任与状态：** S20 在独立阶段分支实施完成，等待主窗口审查；不声称人工 GUI 验收通过。课程 Agent 编写的完整应用仍是 `app/log_report.lwt`；语义实验室是 Python 教学前端。S12 仍未开始。

## S21｜答辩应用桌面验收与可复现缺陷闭环（2026-10-27）

- **实际接收的任务提示：** 用户要求从已审查本地 `main` `fa370f7b7f927b120aee9373c8b4d1e77f5a4917` 创建 `stage/s21-gui-acceptance`，只对语义实验室、LWT 日志侦探工作台/五题挑战及独立 Snake 做真实桌面验收；仅修复可重复的现场缺陷；不得新增功能、合并、推送或开始 S12。要求对照 S10/S11 保护范围，更新完整验收报告和项目状态。
- **基线与环境：** 开工时本地 `main`、HEAD 均符合指定 SHA，`git status -sb` 干净，ahead `origin/main` 76 个提交。同名阶段分支原先不存在，按要求从本地已审查 `main` 创建。只读 `git ls-remote` 得到远端 `main` `de608f7fbf50946715d370df014657169eb8f26d`，没有 fetch/覆盖。Windows 11 Home 中文版 build 26200、Python 3.13.7、Tk 8.6/Tcl 8.6。适配器信息报告 2560×1600，但无法可靠取得桌面缩放比例。
- **真实桌面停止记录：** 启动本阶段自己的 `python -m app.language_lab` 后首次观察目标窗口，看到文件资源管理器覆盖其可操作区域。无法确认鼠标/键盘会落在目标窗口，遂立即停止所有输入，没有激活、切换、连续点击或发送键盘操作，并关闭本阶段启动的目标进程。窗口标题和截图只作为识别遮挡的辅助事实，不计 GUI 通过；未保存含桌面信息的截图。
- **A/B/C 验收状态：** 语义实验室六主题、预测/运行/解释、stdin、RuntimeError、忙碌、重置、关闭、键盘均未验证；工作台 WARN/retry/top=2、过期结果清除、零匹配、文件错误恢复、Unicode 路径、原始报告、缩放以及五题挑战终态/重开均未验证；Snake 按键、反向、暂停、失焦、终态重开和缩放均未验证。相关的无头测试/CLI 契约和只读代码审阅单独列在 [S21 报告](s21-gui-acceptance.md)，不冒充人工 GUI 证据。
- **缺陷与改动：** 因没有执行交互步骤，本轮没有可复现缺陷，也未修改应用/测试代码。准确结论为“未发现可复现缺陷（受遮挡限制，无法执行复现）”。S10 的 `app/log_report.lwt` 实测仍为 246 行有效 LWT；`test_app.py` 定向实跑 25 项通过。相对基线对 `lwt/`、语言规范及六个 S10/S11 保护文件的 `git diff --quiet` 退出码 0；没有运行并发或正式性能生成器。
- **实际检查：** 运行 Python/Tk 版本查询、Windows 版本/适配器查询、`python tools/count_lwt_lines.py app/log_report.lwt`（246）、`python -m unittest discover -s tests -p 'test_app.py' -q`（25 项 OK）和保护路径差异检查（退出码 0）。由于无代码修改，没有运行完整套件、黑盒 runner、完整性工具或 compileall。文档链接/围栏和 `git diff --check` 结果以 S21 报告的最终记录为准。
- **交接与责任：** 新增 [S21 桌面验收报告](s21-gui-acceptance.md)，项目状态、README、路线图、详细规划与总体方案均标为“S21 已完成实施，等待主窗口审查”，并明确桌面验收未能完整完成。`app/README.md` 未修改，因为启动方式和应用行为未变。未合并、未推送；S12 仍未开始。最终阶段提交 SHA 见执行交接。

## S22｜Tk 图形界面交互回归与交付前可靠性提升（2026-10-28）

- **实际接收的任务：** 用户要求在本地 S22 规划基线 `1919861652266edd75ce278736d71958eb90cd62` 上完成三款 Tk 应用的控件级回归。必须使用真实 Tk/Ttk 控件、真实层级和事件循环，涵盖语义实验室、日志工作台/五题挑战及贪吃蛇；保留至少一条真实 LWT CLI 路径，只有不稳定外部依赖边界可注入。不能将合成事件说成人工桌面验收，不改 LWT/语言规范/黑盒矩阵/S10-S11 raw，不合并、推送或开始 S12。
- **基线与分支：** 开工时工作区干净；当前分支为 `stage/s22-gui-regression`，本地 `main`、阶段分支均从指定规划提交继续。S21 最终提交 `d7ca188168cd449027de546b61f78670c29e08ca` 是基线祖先。只读 `git ls-remote origin refs/heads/main` 因 TLS/Schannel 握手失败，远端 tip 和 Actions run 未验证；没有 fetch/pull/push。
- **生成与人工复核：** 新增三款界面的最小 runner/timer 注入点、真实控件/事件测试和 GUI 计数 runner。人工复核重点包括真实 widget 与事件调用、线程仅向 queue 返回结果、关闭后的 poll/after 清理、workbench 条件 revision 丢弃旧结果、Snake 只保留一个活动 tick、CI Linux 条件与矩阵不变。开发过程中修正了对状态文案的测试预期、Notebook 键盘合成前的焦点/选项卡条件及计数脚本仓库导入路径；这些是测试夹具问题，不是产品缺陷。没有降低既有断言，没有发现可复现产品 GUI 缺陷或实施产品逻辑修复。
- **验证状态：** S22 新增 10 项真实 Tk 控件/事件集成测试；语义实验室、日志工作台、五题挑战通过按钮发起真实 `python -m lwt` 子进程，Snake 通过实际按钮/按键事件和受控 timer 驱动。具体逐项映射、全量命令输出/退出码、工作区保护差异和人工 GUI 未验证事项见 [S22 执行报告](s22-gui-regression.md)。Linux CI 新增显示服务探测：若 `xvfb-run` 缺失才安装 `xvfb`/`xauth`；真实远端 workflow 尚未执行。
- **提交与状态：** 代码/测试、CI、报告与状态文档按可审查单元提交；精确提交 SHA 和最终状态以本报告提交后的交接为准。状态为“实施完成，等待主窗口审查”；S21 的人工 A/B/C 检查和 Python 3.10/远端 CI 仍留给 S12。S12 未开始。

## S24｜while/each 的 break 与 continue（2026-10-29）

- **实际接收的任务：** 从已报告的 S23 tip 接续，实现 `while`/`each` 的无标签 `break;` 与 `continue;`；更新语言规范、AST/parser/runtime、公开 CLI 黑盒测试、矩阵、指南和阶段状态。要求循环外及函数自身循环外使用在解析期报错，函数不得继承调用方循环上下文；return/runtime error 保持原传播行为，不改应用、性能证据或 CLI 契约，不合并、不推送、不开始 S12。
- **基线和阶段分支：** S23 tip `999cc7844065336d095b1efe4875313d2ee45da2`，S23 工作区干净；本地 `main` 为 `aadb8f7a2348dad3205c523d4ab1cb4ad5bda063` 且不包含 S23。只读远端 tip `de608f7fbf50946715d370df014657169eb8f26d` 是本地 main 祖先（main ahead 84/behind 0）。S24 在 `stage/s24-loop-control` 执行。第一项独立提交 `aaef11e9df262c5aa3fa5be708da2095f67589a0` 专用于修正 S23 数量文档；后续 AST/parser、runtime、黑盒测试分层提交 SHA 见 S24 阶段报告。
- **实现与人工复核：** 新增带源码位置的 AST 节点，parser 在块/分支传递 loop depth、每个函数体重置该上下文；runtime 使用独立 break/continue 内部信号，由最近 loop 捕获。逐项审阅了嵌套 loop、条件分支、函数边界、each 快照推进、return 穿越 loop、RuntimeError 传播和旧 unsupported 用例替换；lexer 未修改。
- **验证：** Windows CPython 3.13.7、3.11.16 均通过黑盒 217/217、完整性 217 cases/314 links/217 referenced IDs、全量 unittest 297 项和 compileall。Parser 定向 24 项、runtime 定向 7 项通过。S23 固定 seed 性质工具复验 156/156、7 个 CLI 程序，hash 与 S23 相同；隔离变异审计为 9 killed/1 survived，存活项仍是旧的对称参数顺序案例。示例 `python -m lwt examples/loop_control.lwt` 退出码 0，stdout 为 `1\n3\n2\n[1, 2, 3, 4]\n`，stderr 为空。细节与剩余检查见 [S24 执行报告](s24-loop-control.md)。
- **证据边界与状态：** Python 3.10 未安装；Linux、远端 Actions 和人工 GUI 未在本阶段验证。S10/S11 原始数据生成器和正式性能基准未运行；应用 LWT 保持 246 行。S23 未合入本地 main，S24 也不合并或推送；S24 为“实施完成，等待主窗口审查”，S12 仍未开始。

## S25｜可验证的多文件函数模块（2026-10-29）

- **实际接收的任务：** 用户要求在 S24 已审查阶段 tip 上实现声明式静态函数库模块：入口与库文件开头可导入相对路径，采用 alias-qualified 调用；模块禁止顶层可执行语句和 record 声明；路径按 importer 目录解析并 canonical 去重；循环导入拒绝；每文件独立命名空间；模块内编译/运行错误保留真实来源路径。必须同步规范、解释器、公开 CLI 黑盒、矩阵、指南、示例和阶段报告。禁止 Python `eval`/`exec` 执行 LWT，保护 S10/S11 证据，不合并/推送、不开始 S12。
- **基线与分支：** S24 tip `5f899d952bacc91e22e1db99dba6e369153bdbc6`，`stage/s24-loop-control` 工作区干净；从其建立 `stage/s25-modules`。本地 `main` `aadb8f7a2348dad3205c523d4ab1cb4ad5bda063` 不含 S24；只读远端 `origin/main` 为 `de608f7fbf50946715d370df014657169eb8f26d`，是本地 main 祖先。未 fetch/pull/push。
- **实现与人工复核：** 手写 lexer/parser 增加 import token、库文件受限模式和限定调用 AST；限定调用识别不会抢占既有 `record.field`；loader 预构造静态依赖图、严格 UTF-8、canonical 去重和路径链环检测；runtime 为每个文件建立独立函数表/根环境并预链接 alias/member。SourceLocation 的可选 source path 沿 Token/AST 到诊断格式，入口原有路径格式保持。没有改日志分析器、正式性能逻辑或现有 S24 黑盒案例。
- **覆盖和示例：** 增加模块类 30 项配对黑盒，覆盖别名、两层路径、同名命名空间、递归、数组/record 别名、CLI I/O、错误、循环及模块调用结果不可继续调用。另有 9 项 parser/loader/runtime/子进程定向 unittest。新增三文件示例 `examples/modules/`，实际 stdout 为 `demo:2\n`，退出码 0。运行器支持在任意深度忽略 `fixtures/`。新增 `import` 保留字黑盒反例和指南兼容性说明。
- **审计工具调整：** 首次执行 `python tools/audit_semantic_mutants.py` 时两个实参顺序探针因 `CallExpression` 与新 `ModuleCallExpression` 两处出现同一文本而报告 invalid。仅将探针源码锚定到普通调用专属注释，并在隔离副本复跑；结果 9 killed、1 survived、0 invalid。runtime 未为审计工具修改。
- **验证与交接：** Windows CPython 3.13.7 下黑盒最终 247/247、完整性 247 cases/344 links/247 referenced、全量 unittest 308 项、parser/runtime/modules 定向 40 项（其中模块类 9 项）、S10 定向 25 项、compileall 通过。固定 seed 性质检查 156 项通过、7 个 CLI 程序。分层提交：实现/定向测试 `0e769e07e3cc5aa32fddcd48be3dc016fc0c99e5`，黑盒/runner/变异探针 `dab34bfd8c12305fad2b8542407f23a75f196e1e`，阶段报告与状态为最终文档提交（SHA 见执行交接）。有效 LWT 应用仍为 246 行；保护文件差异、完整命令、输出和未验证范围见 [S25 执行报告](s25-modules.md)。Python 3.10、Linux、远端 Actions 未验证；未运行 S10 并发原始数据生成器或 S11 正式性能基准。S25 实施完成，等待主窗口审查；未合并/推送，S12 未开始。

## S26｜可观察、可恢复的运行时错误处理（2026-10-30）

- **实际收到的提示：** 用户要求接续 S25 tip `5e694a22512346d845434824c0785ccecc7c8628`，新增受控 `attempt`/`recover`，只捕获 RuntimeError/3，提供只读不可变 Error 值及稳定显示；更新正式规范、解释器、40 项以上公开 CLI 黑盒、单元测试、矩阵、指南、模块示例、阶段规划和报告。明确要求语法/模块预检错误不可捕获、控制流信号穿过 handler、错误前副作用保留；保护 S10/S11 文件，不推送/合并，不开始 S12。
- **产出：** 在独立 `stage/s26-runtime-recovery` 上修改 lexer、AST、parser、runtime 和 CLI；新增 40 组黑盒配对、parser/runtime/runner 定向测试，以及展示模块函数错误传播和继续处理的 `examples/error_recovery/`。规范第 10 节固定捕获边界、字段和 Error 显示格式。
- **人工复核与修正：** 对照提示逐项审查 LwtError 过滤、return/break/continue 的独立信号、handler 置于自身 try 外、模块 SourceLocation、入口路径回退、Error 字段写入和类型约束。初次定向测试暴露两项既有 composite mutation 测试因测试类插入边界而缺少 helper，补 helper 后定向/全量通过。首次 S23 变异审计发现旧 structural-equality 探针源码锚点被 Error 组合分支扩展影响，更新探针以只变异数组/record 比较、保留 Error 身份规则；复跑 9 killed、1 survived、0 invalid。修订的是隔离审计工具，不是 LWT 行为。
- **真实验证：** Windows 11 build 26200、CPython 3.13.7。黑盒 287/287，完整性 287/384/287，全量 unittest 318 项，parser/runtime/runner 定向 60 项，compileall 通过；固定种子性质检查 156 项通过，变异探针 9 killed/1 survived。错误恢复示例真实 CLI 退出码 0，stderr 空，输出见 [S26 执行报告](s26-runtime-recovery.md)。Python 3.10、Linux、远端 Actions 未验证。未运行并发 raw 或正式性能基准；S10 应用仍为 246 行。最终提交及全部命令、保护路径差异、环境限制见 [S26 执行报告](s26-runtime-recovery.md)。

## S27｜模块感知静态语义检查与机器可读诊断（2026-10-30）

- **实际收到的提示：** 用户要求接续 S26 实际 tip `451f55a4c60dbb50a21f30788a3b79463d9c0b4d`，先将该 SHA 写回 S26 自身提交记录并单独提交，再在 `stage/s27-static-checker` 增加不执行程序的静态检查器与 JSON CLI。要求保持 287 项语言黑盒、正常执行语义和 S10/S11 原始证据不变；更新工具文档、语言规范 CLI 说明及阶段状态；不合并、推送或开始 S12。
- **产出：** S26 报告自包含性修正独立提交 `9006119fc6c98f151244ef06608d72730da1071e`。S27 新增 `lwt/analyzer.py`、`lwt/builtin_signatures.py`、稳定错误夹具 `tests/fixtures/static-checker/undefined-function.lwt` 和 `--check [--format=json]`；复用静态模块图，扫描未调用函数和所有分支。诊断覆盖重复/冲突声明、未知函数/变量/record、调用参数数目、record 字段集合、模块 alias/member 和同作用域重复 let。代码及文档未增加源语言语法。
- **人工复核与修正：** 对照 runtime 环境核对函数局部不能捕获调用者、函数外层 body 与参数共用作用域、each/recover 父作用域、record 仅入口可见、初始化器先于新绑定可见等规则。明确采用保守名字存在检查，不做路径敏感 definite-assignment 或类型推断。共享内置签名避免 checker/runtime arity 名单分叉；静态限定调用与 runtime 预链接复用同一模块解析 helper。JSON 诊断只写 stdout、成功完整加载后才填文件数，读/词法/语法/模块错误沿用原分类和退出码。
- **真实验证：** Windows 11 build 26200、CPython 3.13.7（版本、系统与各命令结果见 [S27 执行报告](s27-static-checker.md)）。新增 checker/CLI 子进程测试 20 项，全量 unittest 和既有语言黑盒的最终实测数见阶段报告；语言黑盒保持 287 项且未添加/修改案例。`test_cli.py` 定向测试实跑 108 项。另复跑固定 seed 20261028 的 156 项性质检查，以及原隔离变异审计 9 killed、1 survived、0 invalid。S27 阶段没有运行 S10 并发数据生成器或正式性能基准。
- **责任与状态：** `examples/modules/main.lwt` 是成功的多模块检查/执行示例；程序输出仍只来自正常执行 CLI，检查器不运行 `emit`、`input()`、`read_text()` 或 `fail()`。`docs/test-matrix.md` 将开发工具测试单列，不计入语言黑盒。S27 实施完成、等待主窗口审查；未合并/推送，S12 未开始。逐条命令、保护文件差异、提交 SHA 和环境限制见 [S27 执行报告](s27-static-checker.md)。

## S28｜LWT 源码级执行追踪、覆盖率统计与可视化（2026-10-30）

- **实际收到的提示：** 用户要求从自包含修正后的 S27 tip `e9fa8f4eaf2289215a53bb6b9e990efd638a23a5` 继续，在 `stage/s28-execution-observability` 增加公开 CLI 可选 profile、基于完整模块 AST 的语句/函数/decision 覆盖率、严格版本化 JSON、离线 HTML 与固定应用证据。明确不增加 LWT 源语言语法、不改变运行结果、不改日志应用/287 项语言黑盒/S10 并发和 S11 性能 raw，不合并/推送，不开始 S12。
- **产出：** 新增显式 observer/profile collector、schema validator、`--profile` CLI、模块 SHA-256、profile merge 与 HTML renderer、两个固定日志场景 runner 和 `test_execution_profile.py`；形成日志应用两场景合并 JSON/HTML 及 `examples/error_recovery` 档案。使用文档把开发工具与语言语义、应用 Python 前端、正式性能实验分开。
- **人工复核与修正：** 人工逐段检查 statement 与 decision hook 只在原有求值/控制分支旁记录，不重复求值、不读取用户值；`attempt` 的 normal edge 放在 finally 以让 return/break/continue 信号按原路径传播；`fail(input())` 的 profile 消息脱敏；模块哈希只在 profile 加载模式计算。renderer 不显示源码，只在本地可定位时验证 hash；所有动态 HTML 文本转义。静态定义 ID 以路径、类别和源码位置生成，不依赖对象地址；复核 normal/app CLI 输出对照测试不触碰并发/性能原始生成器。
- **真实验证：** 本轮 profile 定向测试增至 19 项通过，module 测试 9 项、runtime 测试 11 项；S28 observer hook 插入后，语义变异工具原短路探针因文本锚点不再唯一而初次报告 2 项 invalid。只更新 `tools/audit_semantic_mutants.py` 的隔离探针锚点，让其仍专门改变 AND/OR 短路判断；复跑 9 killed、1 survived、0 invalid。完整测试清单、287 项黑盒、性质/变异、schema 复算、hash、HTML 确定性、Markdown 链接、保护文件和最终 SHA 见 [S28 执行报告](s28-execution-observability.md)。日志默认 stdout 336 bytes（语句 112/173、函数 13/20、decision outcome 55/102），组合筛选 stdout 204 bytes（143/173、18/20、58/102）；输出 stderr 为空、exit 0，merged 档案 297,052 bytes，事件保留为两组独立序列。错误恢复示例 26 events、8/8 语句、1/1 函数、3/4 outcomes。
- **责任与状态：** 执行档案只表明特定输入场景到达的节点，不证明程序正确。记录/渲染会有额外开销，禁止用于 S11 性能对照；S10 并发证据保持既有版本。Python 3.10、Linux 和远端 Actions 只有在实际可用时才报告为通过；本阶段不做 GUI 人工验收、PPT 或最终交付。S28 实施完成、等待主窗口审查；未合并、未推送，S12 未开始。

## S29｜LWT Language Server 与编辑器级静态辅助（2026-10-31）

- **实际收到的任务：** 用户要求接续 S28，并先把 S28 报告补成自包含最终 SHA。随后从 S28 修正 tip 建 `stage/s29-language-server`，实现仅 stdio 的 LSP 子集：文档 open/change/close、静态 diagnostics、document symbols、hover、definition、模块 overlay 和 UTF-16；禁止执行 LWT、禁止扩充语法、禁止第三方依赖和完整 VS Code 扩展。要求 framing/codec、language service、真实子进程测试、smoke 工具及证据，并同步项目文档；保留 S28/S10/S11/287 项黑盒。
- **基线与提交：** S28 原 HEAD `658e37e6c86f0ccb8424055f213f068b482f6826`。先只改 S28 报告，提交自包含性修正 `6aa198a402aaaec1f95806af78548a82abdfd854`；从其建立 S29 分支。S29 实现分层提交：protocol codec `5de21e811de344caa86b032c10fe1409a06a4b33`、overlay language service `68ac07985ff487d08cab94a9eee6bdea764b034d`、LSP lifecycle `7af411b4dfcf8ddcff99ed62b82115c880ac7db7`、real-process smoke/artifact `781c66b96924829eda92fc3fc642f2a483311c6e`、源快照一致性修复 `b4f8338c3e9ac6d92853204a1f96f12e6bb76dd2`、局部绑定定义索引修复 `f829ee5567c69a8ede53db9503cda8cdc67435d7`。
- **实现与人工复核：** 通过可选 `source_overlays` 扩展静态 module loader，普通调用仍省略该参数；服务不导入 runtime。Codec 限制 header/body 大小、拒绝重复 JSON key 和非法 UTF-8；生命周期 capabilities 严格只声明实现项。符号索引复用 AST/module graph/analyzer；变量定义遍历区分参数、显式 block、each 和 recover 作用域。file URI 只接收本地 .lwt；打开文件以内存文本为真、关闭后恢复磁盘版本；UTF-16 位置换算按非 BMP 字符双 code units 计。诊断归属实际模块 URI且去重；parser 首错时清空旧索引。
- **当前验证与交接：** codec/service/server 定向测试分别为 15/16/5 项，共 36 项通过；全量 unittest 为 393 项，语言黑盒 287/287，完整性检查为 287 cases/384 matrix links/287 referenced cases。`python tools/run_lsp_smoke.py` 实际启动 `python -m lwt.lsp_server`，验证 initialize、didOpen、diagnostics、symbols、hover、definition、STC010 错误后修复、didClose、shutdown/exit，进程退出码 0；固定报告的 response ids 为 1–5，诊断序列为无错误、STC010、清空、关闭清空，stderr 无 traceback。其余兼容回归、示例输出、独立 framing 复算、保护路径与文档检查见 [S29 阶段报告](s29-language-server.md)。真实 VS Code/Neovim 等编辑器连接、Python 3.10/Linux/远端 Actions 未在本机验证；S29 等待主窗口审查，不合并/推送，S12 未开始。

## S31｜VS Code 扩展与统一开发工作流（2026-10-31）

- **实际收到的任务：** 用户要求在 S30 之后提供可本地安装、可复现、范围明确的 VS Code 扩展，接入现有 `.lwt` 编辑、S29 静态 Language Server、S27 非执行检查、普通 CLI Run 与 S30 CLI Debug。保留 LWT 语法/runtime、LSP、CLI 契约和课程应用不变；使用参数数组、单一 workspace cwd 和独立程序 stdin；不做 DAP、Marketplace 发布或 S12。
- **基线与分支：** S30 原提交为 `4a19905094b8824f9a29ee0f372839bfd691ff77`。先在 `stage/s30-source-debugger` 单独提交仅修复 S30 报告最终 SHA/分支/工作区自包含性的文档更正 `5cc109a4302212a772a4fe6589cd15d36a55b055`，再从该 tip 建立 `stage/s31-vscode-extension`。本阶段所有改动和验证均在该阶段分支；未合并、未推送。
- **实现与人工复核：** 新增 `editors/vscode-lwt/` 本地 VS Code 扩展，TextMate grammar 与 lexer 关键词对照、语言配置、有效 LWT snippets、单根 workspace 限制、LSP lifecycle、Run/Check/Debug 三个 `ProcessExecution` 任务、Python/cwd/program args/program stdin 设置、任务退出码和 argv/cwd output log。复核确认没有 shell 命令拼接、LSP stdout 协议隔离、Check 不执行 LWT，Debug 明确是 CLI 集成终端而非原生 DAP。发现 record snippet 字段与结尾不符合正式语法、扩展 README 的指南相对链接错误，分别修正并加入 snippet 展开后由公开 `--check` 解析的回归测试。
- **证据边界：** Node 单测、真实 Python CLI 子进程、隔离 VS Code Extension Host、本地 VSIX 包是不同证据层；Extension Host 验证真实 LSP diagnostics/修复清除/hover/definition 和 Run/Check 任务，但不是人工编辑器交互。无头终端记录 PTY 不存在的 VS Code 日志；Debug 的真实终端键盘会话未在自动 Host 中执行。人工编辑器界面验收按最终实际操作结果记录，不把 Host 断言当作人工证据。
- **依赖与复现：** Node 工具和 lockfile 仅放在扩展目录，VSIX 为本地生成且不提交。执行窗口检查过扩展入口、命令参数与 S27/S29/S30 现有契约；完成后的命令退出码、VSIX 文件内容/大小、依赖审计联网限制、保护路径差异及最终 SHA 见 [S31 执行报告](s31-vscode-extension.md)。S31 是最后功能集成阶段，等待主窗口审查；S12 未开始。

## S32｜LWT 原生 VS Code DAP（2026-10-31）

- **实际收到的任务：** 用户要求先安全集成已审查的 S31，再在 `feature/editor-integration` 实现 `python -m lwt.dap_server` 原生 DAP。目标是 VS Code F5/gutter 断点、Continue/Step、Call Stack、Variables、stdout/stderr/退出事件、Unicode/多模块路径、程序参数/cwd/独立 stdin；要求标准库实现、单 writer、运行时检查点取消、真实协议子进程和 Extension Host 验证。明确不增加 LWT 语法，不改日志应用/S10/S11/S28/S29 固定证据，不合入未审查的 S32，不进入 S12。
- **基线和提交：** 从 S31/main 合流 tip `ddf1759fa4239eabc15488730917daec990da390` 开始。S31 三个原提交 `938d029`、`21506b1`、`d257154` 与 review-side 文档提交 `007c774` 均保留在祖先图；正常 merge 为 `ddf1759...`。S32 分层提交为 DAP 实现 `33eca1d`、DAP 测试 `4ad6422`；文档/报告和最终完整 SHA 见 [S32 执行报告](s32-native-dap.md)。
- **实现和复核：** 新增 Content-Length UTF-8 DAP codec 与 `lwt.dap_server`；server reader 线程解析请求，主线程作为唯一 writer 处理请求/写帧，LWT 在独立执行线程运行，队列传递输出/停止事件。调试控制层新增 event-driven pause/resume/frame/scope/variable API，CLI 文本调试入口保留。VS Code manifest 注册 `lwt` debugger 和当前文件配置，provider/factory 用 executable + argv 启动 adapter。长程序输出按 UTF-8 字节分片；大长度 header、协议错误、EOF、launch 语法/文件错误、循环取消均有明确终止路径。复核将控制层 `next`/`finish` 暂停原因统一映射为标准 DAP `step`，不暴露非标准 reason。无 Evaluate、SetVariable、条件/函数断点、TCP、交互式 Debug Console stdin。
- **测试证据：** 21 项 DAP 定向 unittest（codec 7、控制层 5、真实子进程 9）全通过；子进程覆盖断点/模块与空格 Unicode 路径、递归栈与遮蔽变量、continue/stepIn/next/stepOut、复合 Error/record/array/cycle、args/stdin、运行错误 exit 3、语法预检 exit 2、缺源文件 exit 4、协议畸形、512 KiB 分片输出及无界循环 terminate。Node 单测 11 项、真实 Extension Host 4 项均通过且 skip 0；Host 实际启动 adapter、命中 gutter `SourceBreakpoint`、读取 stack/scopes/variables、continue 并核对输出/退出事件。人工 VSIX 安装和真实桌面视觉/键鼠操作未执行，不能由 Host 代替。
- **结果和未验证项：** Python 黑盒 287/287、全量 unittest 442 项、完整性、compileall、S30 调试器 28 项和固定脚本 CLI 通过；`app/log_report.lwt` 仍 246 行。VSIX 本地打包 391 文件、约 686 KiB，未包含 tests；打包有 LICENSE 缺失和未 bundle 性能提示。远端 S31 合流 commit 的 feature Actions 四格成功；S32 远端 push/Actions 和人工 VSIX 安装未验证（远端访问错误、具体记录见报告）。S12 未开始。

## S34｜Agent 编写 LWT 游戏规则引擎（2026-10-31）

- **实际需求：** 用户要求从 `9d562b717ba82fc322ff152e6e1b7d5ff4b5c36c` 实现第二款真实 LWT 应用；蛇身、方向、食物、种子、计分、暂停/复位、碰撞、胜利全部在 LWT，Python 仅做长期 CLI 进程桥接和 Tk 绘图。先冻结协议；覆盖真实 CLI、规则对照、故障、Tk 事件与 100 TICK 时延；保留原 Python Snake、日志应用与全部历史证据，不推送/合并或开始 S12。
- **生成内容：** Codex 执行窗口先提交协议/规则，再编写 `app/lwt_snake/game.lwt`，实测 313 行有效 LWT；生成严格字节协议 parser、单进程 bridge、串行 worker、Tk 独立入口、固定获胜命令/预期输出及测试。没有要求或使用其他 Agent 并行生成。
- **复核与修正：** 执行窗口逐项核对 LWT 规则、EOF、错误不消费/消费序号边界、尾格、种子、协议大小/队列及线程清理；移除未使用的格式辅助函数，将内部不变量失败保留为真实 RuntimeError。首个测量脚本在终局误发 PAUSE 得到约定 BAD_STATE，修正测量轨迹保持活动。真实 Tk 测试复现“焦点移到同窗按钮误暂停”，改为 idle 后检查焦点所属顶层窗口；回归验证按钮焦点方向键、WASD/Space/R、外部失焦、复位和请求中关闭。这里的复核是 Agent 执行窗口代码/自动验证，不冒称人类已完成桌面验收。
- **证据与状态：** 临时 echo 程序在 Python 3.13.7 与 3.11.16 通过无缓冲逐行往返/EOF；3.10 未安装。命令、完整 SHA、独立规则适配边界、13 项新增回归、活动 100 TICK 数据与未验证项见 [S34 实施报告](s34-lwt-snake.md)。实施完成，等待主窗口审查；S12 未开始。

## S35｜稳定时钟与真实 LWT 回放/接管（2026-11-01）

- **收到需求：** 完整读取 S34 审查与 S35 派发，先修连续 TURN 延迟 TICK、解释外部焦点整组/单跑差异，门槛独立提交后再完成保存→关闭原引擎→新 LWT 验证→复盘→前缀接管→子局保存验证。不以 Python 重建规则，不遗漏已执行但未显示响应，不改 S34/S10/S11/S28/S29 原始证据，不合并/推送或开始 S12。
- **生成与复核：** 新建单调截止时间模型，先在旧实现复现蛇头不动，再验证 busy 到期仅保留一个意图、慢响应丢弃积压；焦点诊断发现映射前 focus_force 未转移，测试补映射和实际归属前置断言。独立 fix 提交后冻结 JSON/帧/摘要/上限/原子写契约和有效/无效样例，编写 recorder/codec/真实验证服务、bridge 事务钩子、worker 一致性边界、Tk 复盘/接管控件。
- **修正证据：** CLI LF/CRLF 断言首次失败后固定成功输出 LF；录制中断提示曾覆盖引擎错误前缀，保留旧断言并修复。全量首次发生 Tk 对象在错误线程析构，随后调查并收紧主线程 Tk 测试清理；实际失败和后续结果均见报告。增加 KeyboardInterrupt 和总截止时间清理，验证原子保存失败、真实故障/取消进程回收及旧显示响应仍被记录。没有把 Agent 静态复核说成人工桌面验收。
- **闭环与边界：** 生成经真实 CLI 验证的父局 10 笔/接管子局 12 笔，以及第 3 笔分数被篡改的拒绝样例。真实 Tk 控件/合成事件与真实进程测试和人工键鼠区分记录；后者未执行。最终命令、SHA、保护差异与未验证项见 [S35 实施报告](s35-replay.md)。

## S36｜LWT 策略助手、提示与串行自动驾驶（2026-11-02）

- **实际提示：** 用户要求接续已审查推送的 main，完整执行 [S36 派发](s36-strategy-handoff.md)，先单独冻结协议，再由长驻 LWT 策略解析校验快照、判合法步、确定性 BFS/可达空间选择；Python 仅桥接、生命周期、调度和绘图。自动真实 TURN/TICK 必须进入 S35 recorder，可保存后新进程验证、前缀接管；不得修改 game.lwt、S35 固定样例及 S10/S11 原始证据，不推送/合并/开始 S12。
- **Agent 生成：** 本执行窗口编写 LWA1 协议、strategy.lwt、无 Tk 策略 bridge/worker、Tk 提示/自动控件和单串行链、真实 CLI/故障/GUI 回归、独立时延工具与演示输入输出。未启用其他 Agent 并行编写。策略数组队列至多访问棋盘每格一次；本步身体占用、尾格/增长、候选合法性和选择完全在 LWT。
- **执行窗口复核与修正：** 测试先在缺策略源码时得到真实 FileError / exit 4。尾格样例初始误写 FOOD，画出预测身体后发现食物不可达，修正为冻结语义对应的 SPACE。UI 首次接入取消逻辑重置了连续 TURN 的手动 deadline，原 S35 测试失败；仅在策略活动时切换时钟，并保留手动逆向 TURN 的原错误处理节奏，旧断言未降低。另一次测试方法插入位置错误混入保存断言，修正测试归属后复跑。UTF-8 无效字节在正式 input 层报告 RuntimeError / exit 3，文档明确区分有效 Unicode 协议错误。
- **验证与责任：** 真实 LWT 自动局、保存—全新 CLI 验证—前缀重建子局和真实 Tk 控件/事件均自动执行；启动失败注入后可通过同一真实控件恢复策略，过期结果、取消和回收均有回归。人工物理键鼠/视觉/输入法、Linux/Python 3.10 和 S36 精确 SHA 远端 Actions 未验证。完整命令、计数、SHA、实测时延和保护差异见 [S36 实施报告](s36-strategy.md)。状态为实施完成，等待主窗口审查；S12 未开始。

## S37｜双 LWT 策略擂台（2026-11-02）

- **实际需求：** 用户要求在已复核的 S36 后完成最后一个有界应用创新阶段：固定白名单内两种 LWT 策略、独立长期游戏/策略进程、相同 seed 的受控批量对局、S35 回放和全新进程验证、1/2/4 worker 一致性、篡改与故障拒绝、离线演示材料；不改游戏、BFS 或历史证据，不开始 S12。
- **Agent 产出：** 先单独提交[擂台契约](s37-arena-contract.md)，随后编写独立的 `strategy_baseline.lwt`（维持当前合法方向，否则 U/R/D/L）、固定策略清单和 `arena.py`，复用 LWA1 bridge 与 S35 recorder/reconstruct；建立六局固定结果及真实回放。Python 只负责白名单、生命周期、记录和汇总统计。
- **复核修正：** 篡改 seed 的测试初次发现诊断只称“identity mismatch”，细化为 `seed mismatch` 并复跑。检查固定 JSON 的 SHA-256 时发现 Windows checkout 可能改换行，给 S37 固定样例设置 `-text`；首次属性提交误覆盖原 fixture 属性，紧接独立提交恢复原四条并验证最终 `.gitattributes` 相对 main 只新增一行。故障测试检查完整事务前缀仍可独立验证，错误局不被记作正常零分。
- **证据边界：** 命令、全量/定向测试、种子结果、进程与保护差异见[阶段报告](s37-arena.md)。自动 Tk 回归不代表人工桌面体验；S37 不推送、不合并、不声明远端 CI 通过，S12 未开始。

## S38｜策略决策链验真（2026-11-02）

- **实际提示：** 主窗口以 [S37 审查反例](s37-main-review.md)要求在同一功能分支先锁定错标策略与空 inventory，再冻结 v2、实现全新 LWT 策略逐步重算及无 GUI 解释命令；不修改原游戏或 LWT 语义。
- **Agent 产出：** 首先提交两条预期失败的审查回归；随后单独提交 [v2 证据契约](s38-policy-proof-contract.md)；在 `arena.py` 记录每次查询前事务数、规范 LWA1 请求与响应，保存独立决策文件并绑定摘要。`--verify` 用新游戏和新策略进程逐笔核对，`--explain` 只呈现已通过双层验真的一步。新固定六局存于 `reports/s38-demo/`；旧 v1 文件原样保留。
- **人工复核修正：** 旧版回归分别 exit 1，指出错标和空 inventory 曾得到 exit 0；新增 v2 后调整原单一 `verified` 断言为 `game_verified`/`policy_verified`。攻击测试同步重算普通 SHA 后篡改方向、原因、序号、事务索引及策略归属，仍由新进程或结构链拒绝。扩充 workers 文件字节比对时发现偶数局 median `5.0` 被过严 JSON 解析误拒绝，增加有限小数与真实两种子回归；首次放置测试的缩进错误导致 `NameError`，已定向修复。清点临时文件路径、分支状态、保护差异和无 GUI 降级口径；运行结果见[阶段报告](s38-policy-proof.md)。
- **责任边界：** 此处证明当前白名单 LWT 源码对记录查询的确定性一致性，不是历史执行者签名。S37/S38 仍待主窗口复审、远端 CI 未验证；S12 未开始。

## S39｜可信本地策略编程工作坊（2026-11-02）

- **需求与冻结：** 用户要求第三方 Agent 只凭公开规范、模板和 CLI 编写可注册 LWT 策略，并通过 S38 双层验真；先独立提交 [SDK 契约](s39-strategy-sdk-contract.md)及[指南](strategy-sdk.md)。路径检查/超时不是安全沙箱，运行须显式信任本地 catalog。
- **独立 Agent 产出：** 使用不继承执行窗口上下文的 Agent，隔离工作树与分支提交 `mobility-lookahead.lwt` 和 manifest；原始派发、工具限制、首次静态/协议输出、两次原提交及执行窗口反馈见[完整 Agent 记录](s39-agent-record.md)。自动 Skill 选择与逐事件时间线不可观察，未宣称实测。
- **人工复核修正：** 执行窗口第一次 `--check-strategy` 发现错误版本帧中可辨认序号未回显，未放宽检查器，反馈给独立 Agent 修正并更新 digest。目录/v3 接入首次真实三策略运行因路径映射变量被覆盖而出现 traceback，执行窗口作独立最小修复并保留回归。严格 catalog、源码运行时变化、伪造策略归属和 workers 1/2/4 全字节一致性由真实 CLI 测试验证；具体命令及计数见[阶段报告](s39-strategy-workshop.md)。
- **责任边界：** 新 LWT 策略负责方向与合法性；Python 只管理可信目录、进程、协议和证据。固定种子分数不证明策略普遍更强。S39 仅实施完成待主窗口审查，S12 未开始。

## S40–S56｜执行窗口阶段索引（2026-11-02 至 11-17）

这些阶段的需求、产出和实测都在各自报告里，这里只做索引，不复述报告以外的内容。

| 阶段 | Agent 产出 | 复核中抓到并修正的问题（摘自报告） | 报告 |
|---|---|---|---|
| S40 | LWT 策略反事实实验台：同一观察轨迹上多策略单步分支比较 | — | [S40](s40-counterfactual-lab.md) |
| S41 | 有界搜索自动发现策略差异，含无见证与篡改拒绝样例 | — | [S41](s41-witness-discovery.md) |
| S42 | dict、throw/finally、REPL；日志应用改用 dict 计数且输出字节不变 | — | [S42](s42-execution-report.md) |
| S43 | 确定性并发 §11 与 233 行并发日志应用 | FIFO 饥饿与 lost-wakeup 在实现期修正 | [S43](s42-deterministic-concurrency.md)、[应用记录](s42-app-dev-log.md) |
| S44 | 启动惰性化、精确类型分派等引擎加速 | 倍率在 S57 被勘误（见下） | [S44](s44-performance.md) |
| S45 | `--help/--version`、文档一致性门禁、Agent 评测题 | 发现并修复 `send` 向阻塞接收者重复投递 | [S45](s45-final-hardening.md) |
| S46 | 有界调度模型检查器 | 变异体复现 S45 缺陷，证明检查器有效 | [S46](s46-concurrency-verification.md) |
| S47–S49 | 提交包、60 会话指南消融、答辩彩排工具 | `724dc7c` 四格 CI 因过期分支状态失败后修正 | [S48](s48-defense-readiness.md)、[S49](s49-defense-rehearsal.md) |
| S50–S54 | 单命令 unittest 根因（解释器选择）、第 8 章对齐、变异探针、MCP、PPT 真渲染 | 1 条变异探针锚点因 S42 改动失效后修复 | [S50](s50-closeout.md)–[S54](s54-closeout.md) |
| S55–S56 | 用 LWT 测试 LWT 的原生自测、v0.3.0 发布 | 标签提交四格 CI 失败（打包守卫假设有本地 `main`），S57 修复 | [S55](s55-selftest.md)、[S56](s56-release.md) |

## S57｜Agent 编写并发游戏“金矿争夺”（2026-11-19）

- **实际需求：** 用户在 v0.3.0 发布后问“能否编码出一个更有工程难度、提供工作量的小游戏”。随后两次只说“继续工作”“进一步复检构思、优化完善”，没有给出玩法或技术指定；推送、合入、发版保留给本人。
- **先测可行性再选架构：** 动手前在系统临时目录写了两个原型——4 个任务锁步通信 300 帧、网格洪泛搜索——测出随机调度下同一原型耗时可从约 3.7 s 波动到 80 s 以上，据此选择“每帧一次屏障”而不是高频消息往返，并按洪泛原型的实测耗时控制棋盘规模（原型脚本未入库，数字不作为证据引用）。
- **Agent 产出：** `app/lwt_gold/` 的规则库 `rules.lwt`、机器人库 `bots.lwt`、裁判 `gold.lwt`（有效行 178 / 172 / 314），四种机器人各是一个 `spawn bots.run(...)` 任务；barrier、eager、inline 三种结算；人类玩家；LWT 原生规则自测 27 项；Python 侧只有协议解析、文本渲染、Tk 观战器与证据工具。第二轮加入有界模型检查（barrier 穷举 485 种调度 0 违反）与存档复盘 `verify`。
- **过程中抓到并修正的问题：**
  1. 第一次对 `gold.lwt` 跑 `--check` 就打出 `AttributeError` traceback：检查器与 LSP 把 `SpawnExpression` 当成模块限定调用处理。这是第一个派生模块函数的应用，此前测试从未覆盖。先写 4 条回归、在撤掉修复的代码上确认为红，再修；顺带发现 LSP 对 14 个内置没有悬停文本，分析任何调用它们的程序都会 `KeyError`。
  2. 两个机器人对撞后永远互相等待（活锁）：加入各自随机数驱动的退避，结果仍可复现。
  3. 贪心机器人在死胡同里原地不动、整局 0 分：禁止立即掉头后该机器人得 9 分，三个种子下胜负各不相同。
  4. 观战器在 900 px 宽时参数栏需要 962 px，按钮被挤掉一半：收窄输入框、最小窗口改为 980×640，两种尺寸下控件几何检查无裁切。自动截图曾截到用户的其他窗口，已立即删除，之后只用控件几何检查。
  5. 观战器测试跳到第 13 帧却显示别的帧：播放计时器仍在推进，测试改为先停止播放。
  6. 全量测试在功能分支上暴露打包守卫只认 `refs/heads/main`——这正是 v0.3.0 标签 CI 全红的根因，改为核对 bundle 的 `HEAD` 并补回归。
  7. 第二轮测“任务机制的成本”时，不建任务的 inline 反而比 barrier 慢 0.85 s。逐项排除调用次数、线程、GC、异常后，用垫栈实验定位到 CPython 3.13.7 帧数据栈的 16 KiB 分块问题（上游 gh-142183），新增 `tools/align_sweep.py`，并据此把 S44 报告的 1.454×/1.552×/2.992× 勘误为 1.29×/1.32×/1.37×。
- **证据与边界：** [S57 报告](s57-gold-rush.md)、`reports/s57-gold-rush/`、`reports/s57-align/`。观战器人眼未看；PPT 未改；分支未推送。

## S58｜解释器鲁棒性复检（2026-11-30）

- **实际需求：** 用户要求“以从业 50 年的架构师和产品经理的角度进一步复检、优化、探索”，未指定方向。
- **Agent 做法：** 没有再加功能，而是模拟“老师现场随手写一段代码”：对 555 个 `.lwt` 跑检查器、89,981 个位置的 LSP 查询、约 1,600 例全链路变异模糊测试（均无崩溃），再手写病态输入（深嵌套、长运算链、深递归、任务链、大量阻塞任务）。
- **抓到的两个缺陷：** ① 同时存活超过 8 个任务即永久挂起——任务跑在 8 线程的线程池上，等令牌时不归还线程；② 约 58 层括号起，所有入口打出 Python traceback、退出 1，违反规范 §7。两者在 v0.3.0 里同样存在。
- **修正过程中的弯路：** 改为每任务专用线程后，又发现已结束任务的线程要等整个程序结束才退出（串行派生 5000 个任务后仍挂着 4967 个线程），一并修复。嵌套诊断第一版取“溢出时正在读的 token”为位置，在 Python 3.10 与 3.13 上差 1 列，会让 CI 的 3.10 格变红；改为取仍未闭合的最外层括号后三个解释器版本逐字节一致。修复前新增的 3 个黑盒与 8 项单元测试在旧代码上实测为红。
- **证据与边界：** [S58 报告](s58-robustness.md)。模糊测试脚本当时放在临时目录，S59 把它固化为仓库工具。

## S59｜架构守卫、可复现模糊测试与文档体系同步（2026-11-30）

- **实际需求：** 用户要求“进一步复检构思、优化完善、探索创新，并同步更新相关说明、架构、README 等各种文档”。
- **Agent 产出：** `tools/check_architecture.py` 把 5 条散落在文档里的说法（“`--check`/LSP 不执行程序”“非 spawn 程序不加载并发模块”“MCP 只经 CLI”“应用只经 CLI 运行 LWT”“解释器不依赖应用”）变成 import 图上的 10 条规则，并生成 [架构文档](architecture.md) 的模块表；`tools/fuzz_lwt.py` 把 S58 的临时模糊测试变成固定种子、可复现、可做新旧版本 A/B 的工具。README、`project.md`、开发指南、Skill、并发契约卡与本记录同步。
- **过程中抓到并修正的问题：** 架构守卫第一版误把 `from . import __version__` 当成不存在的模块、把 `app/lwt_gold` 内部的相对导入当成 `lwt` 导入，修正后才在真实仓库上 10/10 通过；每条规则都在仓库副本里注入违规并确认变红。模糊测试工具在 v0.3.0 对照中暴露了自身 4 个缺陷：一个阶段的崩溃遮住后续阶段（第一版 120 例只报出 LSP 的 `KeyError`）；随机抽样某次恰好没抽到超长运算链和模块限定 `spawn`，只报 4 个签名，于是加了确定性的 `--sweep` 全扫描；挂起用例被删行“最小化”成无关的死循环；`git ls-files` 转义中文文件名导致语料漏了 2 个文件。全部修正后，同一批 410 例（110 个病态程序全扫描 + 300 例随机变异）在 v0.3.0 上找出 8 个崩溃签名，覆盖 S57/S58 修过的全部 5 个缺陷，在当前分支上 0 崩溃。证据详情里曾带半截本机路径，改为先脱敏再截取。
- **证据与边界：** [S59 报告](s59-architecture-fuzz.md)、`reports/s59-fuzz/`。分支仍只在本地。

## S60｜宿主条件：Ctrl+C、输出端关闭与标准流关闭（2026-12-01）

- **实际需求：** 用户再次要求“以架构师和产品经理的角度进一步复检、优化、探索创新，并同步更新说明、架构、README 等文档”，未指定方向；推送、合入、发版仍保留给本人。
- **Agent 做法：** 先回查上一轮遗留的问题——S11 正式性能报告是 S44 优化前的旧代码、端到端口径、自带环境限定，不是当前风险。然后把复检从 S58 的“源码对解释器做什么”推进到另一半“运行环境对程序做什么”：先用 29 个运行期边界场景排除值这一层（全部规范诊断），再模拟 Ctrl+C、`| head -1` 截断输出、启动前关闭标准流。
- **抓到的缺陷（v0.3.0 与 S59 同样存在）：** Ctrl+C 中断单线程程序打印 traceback；主任务 `join` 忙任务或 20 个任务互相让步时 Ctrl+C 后永久挂起（`Scheduler.close()` 无限期等待到不了调度点的线程）；输出端关闭时主任务打印 `OSError` traceback、任务内报含糊的 `internal task failure`；标准输入被关闭时任何程序都 `AttributeError`。修复为调度器中断路径、CLI 入口 `console_main`、`emit` 写失败诊断与标准流替换；14 项回归在修复前全部为红。
- **把它变成工具能力：** S59 的模糊测试从不中断或关闭输出，是盲区。新增 `fuzz_lwt.py --host` 阶段（51 次运行），同一组运行在当前分支 0 个签名、S59 上 3 个、v0.3.0 上 4 个。
- **过程中抓到并修正的自身问题：** 第一次探针用了非守护计时器、又关掉了 stdin，造成两条假的“traceback”；宿主阶段第一版把永不结束的程序判为“关闭输出后挂起”，又因先等进程再读 stderr 把 v0.3.0 的长 traceback 判为挂起（用只写 300 KB stderr 的子进程复现，修正后测试先红后绿）；本机 Agent 终端把 heredoc 里的 `e:\n` 改写成 `e:/n`，一次补丁因此没有写入，之后改用文件写脚本并核对历史提交未受影响。在旧版本副本上重跑宿主阶段的命令被 Agent 沙箱安全策略拦截，因此旧版本证据保留第一版工具的结果，假象在 `reports/s60-host/NOTE.md` 中逐项标注、不计入结论。为验证一项测试在旧代码上为红而用 `git checkout HEAD -- lwt/` 还原时，抹掉了尚未提交的 `--help` 文本修改，第一次全量因此 1 项失败；重新应用、单独提交后重跑全量。
- **证据与边界：** [S60 报告](s60-host-conditions.md)、`reports/s60-host/`。真实控制台里的 Ctrl+C 没有自动化验证（测试用 `_thread.interrupt_main()` 模拟同一段信号处理）；Linux 由 CI 覆盖，新 CI 步骤尚未在远端运行；分支仍只在本地。

## S61｜课程验收材料与交付复核（2026-12-14）

基线 `b33ad66bab8f64d0d1f49cd1902d97e17579afe3`，工作分支 `feature/s57-gold-rush`。用户先要求结合往届现场反馈整理材料，再指定按第 8 章复核，最后明确要求修正两项文档问题、统一版本、重新打包、推送及整理历次记录。

| 环节 | 实际动作与核查结果 | 入口 |
|---|---|---|
| 缩短现场流程 | 保留历史长稿，另做七页短稿。演示菜单按页调用公开命令，分开原生自测、黑盒、性能输出核对、指南、日志及并发对照。 | [短稿](../slides/LWT现场验收.pptx) · [流程](onsite-runbook.md) · [菜单](../tools/onsite_demo.py) |
| 重新核对性能 | 从正式记录中复算 60 对样本的中位数；两类程序的三个规模重新运行，六组结果逐字节一致。没有用当前单次运行替换历史计时。 | [实验报告](../reports/performance.md) · [原始记录](../bench/results.json) |
| 清单复核 | 曾复现 `simple-alias-call` 返回未知用例。修正为 JSON 中的 `module-simple-alias-call` 等 5 个 ID；拆出 2 项补充核查，38 个自测名逐字对应。新增按列验证用例 ID 与节号的逻辑；首次将下方命令汇总表也算入，之后限定到核查表并重测。 | [清单](feature-checklist.md) · [回归检查](../tests/test_lwt_selftest.py) |
| 修正说明 | 更正 `len(dict)`、错误传播与中断说明，补足 24 个内置函数。复现 `--schedule-log 路径` 退出 4，改用 `--schedule-log=路径` 后记录与重放逐字节一致。统一短稿、教师索引和 Git 历史查询方法。 | [开发指南](developer-guide.md) · [教师入口](../SUBMISSION.md) |
| 责任边界 | 用户决定验收方向和提交范围，Agent 负责核对、实施与自动验证。提交不等于合入；教师验收、本人目视、平台上传均须另有记录。 | [分工表](human-agent-collaboration.md) · [阶段总索引](s61-acceptance-recap.md) |

本条随提交归档。精确提交可在仓库运行 `git log -1 --format=%H -- docs/s61-acceptance-recap.md` 查询，离线包则核对 `git bundle list-heads lwt-history.bundle HEAD`。

