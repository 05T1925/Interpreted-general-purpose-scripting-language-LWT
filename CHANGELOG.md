# 更新日志

本项目的所有重要变更都记录在此文件中。

格式基于 [Keep a Changelog 1.1.0](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循[语义化版本 2.0.0](https://semver.org/lang/zh-CN/)。每条写给人看，细节与复算命令见所链接的阶段报告；本文件不是 `git log` 的摘抄。

## [Unreleased]

### Added

- 模糊测试宿主阶段 `fuzz_lwt.py --host`：27 个固定程序在模拟 Ctrl+C 与启动即关闭标准输出两种条件下运行（51 次），判据另允许中断专用的退出码 130 并禁止 `Exception ignored`；同一组运行在当前分支 0 个签名、S59 上 3 个、v0.3.0 上 4 个（其中 1 个是该阶段第一版的假象，见 `reports/s60-host/NOTE.md`）。CI 的模糊测试步骤已加上 `--host`（S60，[报告](docs/s60-host-conditions.md)）。
- LWT 金矿争夺 `app/lwt_gold/`：最多 4 个机器人各自是一个 `spawn` 出来的 LWT 任务，裁判只通过通道与它们通信。默认的 barrier 结算先收齐每帧全部回复再同时结算，任何调度下 stdout 逐字节一致；eager 结算是故意保留的竞态对照组。机器人有各自的错误边界（崩溃退赛、比赛继续）和冲突后随机退避（不活锁）。规则另有 LWT 原生自测 27 项。无任务的 inline 顺序参照除模式名外与 barrier 逐字节相同；支持一名人类玩家（主任务读 stdin）与存档逐字节复盘 `verify`；有界模型检查在 4 帧配置下穷举 485 种调度，barrier 无违反。Python 只读协议并绘图：`python -m app.lwt_gold play|verify|prove|view`（S57，[报告](docs/s57-gold-rush.md)、[确定性证据](reports/s57-gold-rush/determinism.md)）。
- 栈对齐扫描 `tools/align_sweep.py`：在 CPython 帧数据栈的一个 16 KiB 块周期内按垫栈深度测 LWT 程序的纯执行，报告“最好对齐”耗时与最大/最小比，可用 `--rev` 测历史版本、`--python` 换解释器、`--compare` 对比（S57，[报告 §6](docs/s57-gold-rush.md)、[证据](reports/s57-align/)）。
- 架构守卫 `tools/check_architecture.py` 与[系统架构文档](docs/architecture.md)：用标准库 `ast` 解析 import 图，检查 10 条规则（模块已登记层级、导入可解析、不向上层依赖、无环、`--check`/LSP 到达不了求值器、前端纯净、并发模块只懒加载且调度器不依赖求值器、MCP 只经公开 CLI、解释器不依赖应用与工具、应用只经公开 CLI 运行 LWT）；架构文档的模块表由工具生成，`tests/test_architecture.py` 校验同步，并在仓库副本里逐条注入违规证明规则会变红（S59，[报告](docs/s59-architecture-fuzz.md)）。
- 全链路模糊测试 `tools/fuzz_lwt.py`：固定种子变异仓库 `.lwt` 语料并生成病态程序，经词法、语法、模块图、检查器、语言服务与公开 CLI，判据为不泄露 traceback、退出码只在 0/2/3/4、非零退出以一行规范诊断结尾、生成的病态程序不挂起；崩溃自动最小化，证据脱敏。`--sweep` 先确定性地跑 11 类 × 10 个深度的病态程序；`--corpus-root` 让旧版本解释器跑同一批用例：同一批 410 例（110 个病态程序全扫描 + 300 例随机变异）在 v0.3.0 上找出 8 个崩溃签名，覆盖 S57/S58 修过的全部 5 个缺陷，在当前分支上 0 崩溃（S59，[证据](reports/s59-fuzz/)）。

### Changed

- **S44 性能数字勘误**：0.3.0 记录的纯执行 1.45–2.99×（1.454× / 1.552× / 2.992×）是在 CPython 3.13.7 的单一栈对齐位置测得的；该版本跨 16 KiB 帧数据栈块的热调用每次都分配并释放整块（上游 [gh-142183](https://github.com/python/cpython/issues/142183)，3.13.13 修复），同一程序会因栈深差 4–7 倍。控制对齐后为 1.29× / 1.32× / 1.37×，“≥15%”门槛仍满足（S57，[报告 §6](docs/s57-gold-rush.md)）。
- 模型检查器 `tools/model_check_concurrency.py` 的模型文件可带 `program_args`，新增 `--model` 指定模型；证据里的重放命令改写为 `python` 与仓库相对路径，不再记录本机解释器与绝对路径（S57）。
- 答辩断言 `fresh-clone` 的期望黑盒数改为读取 manifest：原先写死 400，S54 黑盒增至 401 后它一直输出 MISS。自检的探针步骤与离线证据台改为优先读取 `reports/s56-hotfix/`，并显示记录路径与生成时间，旧记录不再冒充当天的通过。属于测试与工具问题，不是产品缺陷（S56.1，[发布报告 §8](docs/s56-release.md)）。
- 打包工具的守卫改用 bundle 自带的 `HEAD` 核对最终提交，不再写死 `refs/heads/main`。原写法在功能分支和标签检出下必然判“包落后”，正是 `v0.3.0` 标签那一次四格 CI 全红的根因（S57，[报告 §5](docs/s57-gold-rush.md)）。

### Fixed

- 运行中按 Ctrl+C：单线程程序打印 `KeyboardInterrupt` traceback；主任务 `join` 一个不经过调度点的任务、或多个任务互相让步时**永久挂起**（`Scheduler.close()` 无限期等待）。现在任何入口都输出 `lwt: interrupted` 并以 130 退出，全部任务先停止；`--repl` 中只丢弃当前语句（S60）。
- 输出端关闭（`| head -1`）时主任务打印 `OSError` traceback、任务内报含糊的 `internal task failure`、最后一次写出失败打印 `Exception ignored`；标准输入在启动前被关闭时任何程序都打印 `AttributeError` traceback。现在输出失败是带位置的 `RuntimeError: could not write standard output`（退出 3，可被 `attempt` 捕获），关闭的输入按输入结束处理，关闭的错误流不影响退出码（S60，[报告](docs/s60-host-conditions.md)）。
- **同时存活的任务超过 8 个时，程序永久挂起**，既不输出也不报 `deadlock detected`。任务原先跑在 8 线程的线程池上，等令牌时不归还线程；第 9 个任务在线程池里排队从未启动，调度器却把令牌交给了它。例如 9 个任务同时阻塞在 `receive`，或每层 `spawn` 再 `join` 下一层的 9 层任务链。现在每个任务一个专用线程，已结束的任务立即释放线程（此前要等整个程序结束，内存随累计任务数增长）。调度决策与轨迹格式不变（S58，[报告 §2](docs/s58-robustness.md)）。
- **嵌套稍深的源码打出 Python traceback**、退出码 1，违反规范 §7。约 58 层括号、100 层数组字面量或嵌套调用、500 层块即触发，影响运行、`--check`、`--profile`、调试器与 Language Server。现在报 `SyntaxError: source nesting too deep for this interpreter`（退出 2）；静态检查器遇超长运算链报新诊断码 `STC050`；`--profile` 报 `CliError`（退出 4）；Language Server 照常发布诊断、不崩溃（S58，[报告 §3](docs/s58-robustness.md)）。
- `python -m lwt --check` 与 Language Server 遇到模块限定的 `spawn m.f(...)` 时抛出 Python traceback，而不是规范 §11.8 承诺的 `E-SPAWN-001/002` 诊断；Language Server 对 24 个内置函数中的 14 个（S42 映射与 `error`、S43 并发函数）没有悬停文本，分析任何调用它们的程序都会 `KeyError`。两处都由金矿争夺首次用到模块函数 spawn 时发现，回归测试先红后绿（S57，[报告 §5](docs/s57-gold-rush.md)）。

## [0.3.0] - 2026-11-17

### Added

- 映射类型 `dict`、结构化错误传播 `throw` / `finally`、交互入口 `python -m lwt --repl`（S42，[执行报告](docs/s42-execution-report.md)）。
- 规范 §11 协作式确定性并发：`spawn` / `join` / `yield()` / 通道，配合 `--schedule` / `--schedule-log` / `--schedule-replay` 记录并重放调度轨迹（S43，[执行报告](docs/s42-deterministic-concurrency.md)）。
- `python -m lwt --help` 与 `--version` 两个只在单独出现时生效的早退开关（S45，[最终加固报告](docs/s45-final-hardening.md)）。
- 并发有界调度探索与反例最小化工具 `tools/explore_lwt_schedules.py`、`tools/model_check_concurrency.py`（S46，[验证报告](docs/s46-concurrency-verification.md)）。
- 协议级 MCP 服务 `lwt/mcp_server.py`，提供 `lwt_check` / `lwt_run` / `lwt_profile` 三个工具；只做了协议级测试，没有做真实 MCP 宿主的端到端演示（S53，[报告](docs/s53-mutation-interface.md)）。
- 用 LWT 测试 LWT：38 项原生自测（断言函数 `expect` 用 LWT 编写）与 77 行逐项打勾的功能清单（S55，[报告](docs/s55-selftest.md)、[功能清单](docs/feature-checklist.md)）。

### Changed

- 启动惰性化：`--help` 1.256×、`hello` 1.224×；热路径纯执行在 N=5000 三类负载上 1.45–2.99×（S57 勘误：控制栈对齐后 1.29–1.37×，见 Unreleased），任何负载无回归（S44，[性能报告](docs/s44-performance.md)、[优化台账](docs/s44-optimization-ledger.md)）。
- 黑盒用例 287 → 401；最后一项 `dict-display-insertion-order` 闭环了 S53 变异探针暴露的 dict 键序盲区（S54，[收口报告](docs/s54-closeout.md)）。
- 测试与工具链（不是产品缺陷，因此不列入 Fixed）：单命令 unittest 的失败运行另存，不再覆盖上一次成功证据（S53）；新克隆校验改为读取被克隆仓库 manifest 中的黑盒期望数（S54）。

### Fixed

- 通道重复投递（违反规范 §11.5）：接收者已阻塞时，`send` 先把值入队又直接交给接收者，导致下一次 `receive` 再次取到同一个值；改为有阻塞接收者时直接交接、不入队（S45，[最终加固报告 §6](docs/s45-final-hardening.md)）。

0.2 为 S42 内部里程碑（分支 `feature/lwt-core-0.2`），包内版本号当时仍为 0.1.0，未单独发布，内容并入 0.3.0。

## [0.1.0] - 2026-11-06

### Added

- S12 交付：解释器与核心语言（[语言规范](docs/language-spec.md)）、287 项黑盒（新克隆 287/287）、S11 正式性能报告（[reports/performance.md](reports/performance.md)）、给人和 Agent 用的[开发指南](docs/developer-guide.md)与 LWT 应用 [app/log_report.lwt](app/log_report.lwt)（[S12 交付报告](docs/s12-final-delivery.md)）。

[Unreleased]: https://github.com/05T1925/Interpreted-general-purpose-scripting-language-LWT/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/05T1925/Interpreted-general-purpose-scripting-language-LWT/compare/v0.1.0...v0.3.0
[0.1.0]: https://github.com/05T1925/Interpreted-general-purpose-scripting-language-LWT/releases/tag/v0.1.0
