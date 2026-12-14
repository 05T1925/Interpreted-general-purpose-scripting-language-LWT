# LWT 开发历程与验收证据索引｜S0–S61

**结论：S1–S60 每个阶段都能定位到项目材料，但没有证据表明每轮聊天都逐字存档。** 在 S60 基线 `b33ad66` 可达的 453 个提交中，按阶段编号核查：47 个阶段有 `docs/s编号-*.md` 形式的文档，另外 13 个阶段由早期审查提交或旧名文件定位。编号表示工作阶段，不是会话数、提交数或验收次数。下文单列准备阶段 S0、热修 S56.1 和本次收尾 S61。

[七页现场稿](../slides/LWT现场验收.pptx) · [按页演示与备答](onsite-runbook.md) · [八项交付](../SUBMISSION.md) · [开发记录](agent-dev-log.md) · [人机分工](human-agent-collaboration.md)

## 1. 问题背景

课程要求自定义解释型脚本语言、用它测试自己、做同功能性能对照、编写供人和 Agent 使用的指南，并用 Agent 辅助完成至少 200 行的应用。旧材料分散在计划、源码、应用日志和不同版本的实验报告中。要回答老师的追问，需要能从具体主张回到程序、输入、输出和提交。

## 2. 方案决策

- 用树遍历解释器保留语义和出错位置。`--check` 做执行前诊断，程序行为用公开命令行验证。
- 让正常运行的 LWT 程序自己计分；解析失败等无法自报成绩的情况交给外部运行器核对预置输出和退出码。测试层次分别计数。
- 以日志分析器展示 Agent 读取指南、编写应用和验证输出；以金矿争夺对照两种结算顺序。保留历史长稿和原始实验，不用新数字倒改旧记录。

## 3. 个人动作与协作方式

学生给出作业要求、语言名称和应用方向，选择扩展和测试取舍，要求重新按第 8 章审查，决定归档与推送范围。规划和执行 Agent 承担了大部分任务拆解、编码、复核、测试和整理。日志分析阶段有明确的[读取指南记录](agent-dev-log.md#L13)；另一个窗口的审查属于 AI 复核。可展示的实例是字典显示顺序：仅验证键值没有发现排序差异，选择增加独立输出用例后，可以直接检验 `b, a, c` 的插入顺序，见 `ce5be00` 与[测试程序](../tests/cases/dict-maps/dict-display-insertion-order.lwt)。

## 4. 交付状态

这是**课程项目的本地技术验证与验收准备**。历史标签 `v0.1.0` 指向 `5027860`，`v0.3.0` 指向 `b551f7e`。主干热修基线为 `75eb80c`；现场版在 `feature/s57-gold-rush`，含未进入旧标签的应用与修复。分支提交、远端推送、CI、合入、课堂验收和平台提交是不同事件。

## 5. 落地范围与阶段查找

按编号索引，不按时间推断。例如 S12 是交付节点，不能认定早于所有后续编号。表中短哈希可在原仓库 `git show --stat 短哈希` 核对；离线包没有 `.git`，用包根目录的 `lwt-history.bundle` 恢复 Git 历史。阶段报告按当时环境阅读。

| 阶段 | 做了什么 | 首选记录与交叉证据 |
|---|---|---|
| S0 | 规划、仓库和执行规则 | `33c8931`、`34cc57b`；[阶段路线图](../阶段执行与审查路线图.md) |
| S1–S4 | 规范、词法、语法树、运行时 | S1 `f44fcaf`，S2 `c0cebaf`，S3 `6ad3ec1`，S4 `de608f7`；[规范](language-spec.md)、[实现](../lwt/) |
| S5–S8 | 函数与控制流、复合类型、内置函数、黑盒 | S5 `9f3bcc2`，S6 `de499a2`，S7 `479a16a`，S8 `6f6d26f`；[矩阵](test-matrix.md) |
| S9–S11 | 指南、日志分析器、配对基准 | S9 `165451a` [盲测](agent-blind-test.md)；S10 `50ed7a9` [开发记录](agent-dev-log.md)；S11 `72527c2` [实验报告](../reports/performance.md) |
| S12–S14 | 交付候选、全面复检、改进 | [S12 交付](s12-final-delivery.md)、[S13 综合复检](comprehensive-review.md) `7e22837`、[S14 改进](s14-improvements.md) |
| S15–S18 | 日志界面、早期游戏和工作台 | [S15](s15-app-gui.md) · [S16](s16-app-review-snake.md) · [S17](s17-app-polish.md) · [S18](s18-workbench.md) |
| S19–S23 | 语义实验室、课堂展示、GUI 和测试充分性 | [S19](s19-language-lab.md) · [S20](s20-teaching-demo.md) · [S21](s21-gui-acceptance.md) · [S22](s22-gui-regression.md) · [S23](s23-test-adequacy.md) |
| S24–S28 | 循环跳转、模块、恢复机制、静态检查、执行追踪 | [S24](s24-loop-control.md) · [S25](s25-modules.md) `5e694a2` · [S26](s26-runtime-recovery.md) · [S27](s27-static-checker.md) · [S28](s28-execution-observability.md) |
| S29–S33 | 语言服务、调试器、编辑器集成、DAP、测试工作台 | [S29](s29-language-server.md) · [S30](s30-debugger.md) · [S31](s31-vscode-extension.md) · [S32](s32-native-dap.md) · [S33](s33-testing-workbench.md) |
| S34–S37 | LWT 贪吃蛇规则、回放与策略对局 | [S34](s34-lwt-snake.md) · [S35](s35-replay.md) · [S36](s36-strategy.md) · [S37](s37-arena.md)；区别于 S16 的 Python 界面演示 |
| S38–S41 | 策略验证、工作坊、反事实对照和分歧搜索 | [S38](s38-policy-proof.md) · [S39](s39-strategy-workshop.md) · [S40](s40-counterfactual-lab.md) · [S41](s41-witness-discovery.md) |
| S42–S46 | 映射、结构化错误、确定性并发、性能和有界检查 | [S42](s42-execution-report.md) · [S43：旧文件名沿用 S42](s42-deterministic-concurrency.md) `344c255` · [S44](s44-performance.md) · [S45](s45-final-hardening.md) · [S46](s46-concurrency-verification.md) |
| S47–S51 | 打包、指南对照、答辩彩排、解释器环境与教师入口 | [S47](s47-final-submission.md) · [S48](s48-agent-eval.md) `11184e2` · [S49](s49-defense-rehearsal.md) · [S50](s50-closeout.md) · [S51](s51-first-screen.md) |
| S52–S56.1 | 课程对照、语义变异、键序补测、原生测试、发布与热修 | [S52](s52-course-alignment.md) · [S53](s53-mutation-interface.md) · [S54](s54-closeout.md) · [S55](s55-selftest.md) · [S56](s56-release.md)；S56.1 `75eb80c` 修正旧黑盒计数断言 |
| S57 | 并发金矿游戏、模块限定 spawn 与性能勘误 | [报告](s57-gold-rush.md) · [调度记录](../reports/s57-gold-rush/determinism.md)；`a26455b`、`921aee6`、`f947cae`、`a85d29e` |
| S58 | 修复线程池等待与深嵌套诊断 | [鲁棒性记录](s58-robustness.md)；`51dff7e`、`bb0c935` |
| S59 | 分层约束、固定种子测试与文档同步 | [架构](architecture.md) · [验证](s59-architecture-fuzz.md)；`4b4145d`、`681314d`、`3364bb2` |
| S60 | 中断、标准流关闭和宿主条件 | [报告](s60-host-conditions.md) · [旧对照限制](../reports/s60-host/NOTE.md)；`1093f87`、`2afd333`、`b33ad66` |
| S61 | 按第 8 章复检，修正映射和人用指南，归档短稿、菜单与记录 | [功能清单](feature-checklist.md) · [开发指南](developer-guide.md) · [演示程序](../tools/onsite_demo.py) · [开发日志末节](agent-dev-log.md) |

**如何核查以上结论：** 在 `b33ad66` 的 `docs/` 顶层按 `s数字-*.md` 去重计阶段，范围为 1–60。未按这个名称存档的是 S1–S11、S13、S43；表中分别提供审查提交、综合复检和沿用旧编号的文件。S25 有单独报告，但提交标题未写编号，按文件历史可找到。一个阶段有文档不代表有独立原始实验、独立人审或完整聊天记录。

## 6. 效果证据与可复算入口

| 结论 | 证据性质与边界 | 在项目根目录执行（Windows） |
|---|---|---|
| 38 项原生自测、404 项黑盒 | 两层独立统计。38 个名称逐字映射；另外 2 项补充核查、24 个内置和 13 项语法构成 77 行索引。 | `py -3.13 tools/onsite_demo.py --all-tests` |
| 覆盖矩阵 | 501 个引用覆盖 404 个用例，不证明无缺陷。[课前运行记录](../reports/onsite-1214-blackbox.txt) | `py -3.13 tools/check_project_integrity.py --require-all-referenced` |
| 性能对比 | 历史 60 对正式样本：新进程耗时比 2.722–4.983。此次核对原始数据和六组输出，不是重新计时。S57 校正的三个纯执行加速比仅比较 LWT 自身前后版本。 | `py -3.13 tools/onsite_demo.py 4` 只核对求和结果 |
| 指南对照 | S48 共 60 个会话，30/30 对 29/30，差值区间包含 0；没有证明因果增益。 | `py -3.13 tools/onsite_demo.py 5` 展示指南和静态检查 |
| 日志分析 | 243 行有效 LWT。样本 7 行，6 条有效，筛选后留下 1 条。早期开发记录中的 246 行是重构前的统计。 | `py -3.13 tools/onsite_demo.py 6` |
| 并发游戏 | 裁判、规则、策略合计 664 行。历史 8 种调度下统一结算 1 种比分，即时结算 3 种。菜单复现其中两种调度。 | `py -3.13 tools/onsite_demo.py 7` |

## 7. 责任边界

只把能从材料确认的选择写作本人的决定。AI 编写的执行报告、另一个 AI 窗口的复核、自动测试和学生亲自验证分开记录。不能根据 Git 提交作者推断代码全为本人手写，也不能把一个阶段编号当作一次人工审查。

## 8. 仍需独立确认的部分

**本轮留存的失败记录**：对 `app/concurrent_log_report.lwt` 传入 `sample.log` 和 `showcase.log`，用 `random:7` 先记录再重放，一次返回 `CliError: decision 2: chosen 1 not in ready [2]`（退出 4），随后三次独立复测均通过。尚未确认原因，不能推断为已修复。现场重放选用不读文件的 `yield-three-tasks.lwt`，连续三组记录与重放逐字节一致。日志筛选与金矿结算演示不依赖该轨迹。

仓库保留的是项目材料，不是每轮对话或全部临时原型。S57 早期原型未入库；S60 旧对照有工具误判说明。最终 PPT 目视、真机键盘操作、教师问答、教学平台回执不由本索引代签。远端 CI 请按最终提交查询，不套用旧主干的结果。

## 9. 现场追问

- **为什么不用一套测试包办？** 故意缺分号的文件不能执行自身的断言。原生测试观察可运行行为，黑盒检查错误输出和退出码。
- **为什么两个程序输出相同，耗时却不同？** 先逐字节核对结果，再看同机成对样本。新进程计时还包括包导入、解析和解释执行。
- **游戏怎样体现并发？** 机器人独立决策，裁判收齐动作再统一写棋盘。拿先到先结算的反例比较同一输入下的比分。
- **本人具体做了什么？** 从自己实际参与的一个需求取舍、一次结果核查讲起，随后打开对应提交或测试，不补写未发生的人工动作。

### 附：从事实讲到验证

“做了一个并发游戏”可以具体说成：“固定地图和策略，只改变任务调度，用两种结算方式比较比分。统一结算让机器人基于同一帧做决定，在记录的八组调度中输出一致。”这句话交代了控制变量、机制、观测结果和适用范围。