# LWT 现场验收｜12 月 15 日

**用 [LWT现场验收.pptx](../slides/LWT现场验收.pptx) 的 7 页短稿。** 仓库和解压后的验收包都从 `slides/LWT现场验收.pptx` 打开。`slides/LWT介绍.pptx` 是发布时的 21 页长稿，页码和测试数不同，不用它开场。

## 上场前先做三件事

1. 打开短稿播放，检查中文、代码和第 4 页图表。关掉通知，准备好切换到编辑器和终端。只需本地 Python，不需要现场登录模型或拉仓库。
2. 用编辑器打开 **`大作业` 根目录**（离线包请完整解压，进入含 `lwt`、`app`、`tools` 的文件夹）。按顺序固定这些标签：
   - [原生测试第 21 行](../tests/selftest/lwt_selftest.lwt#L21) · [功能清单](feature-checklist.md) · [黑盒源码](../tests/cases/dict-maps/dict-display-insertion-order.lwt) · [预期 JSON](../tests/cases/dict-maps/dict-display-insertion-order.json)
   - [语言规范 §1](language-spec.md) · [人用指南 §2](developer-guide.md#2-从小程序开始) · [完整阶段索引](s61-acceptance-recap.md) · [AI 指南第 10 行](../.agents/skills/lwt-app/SKILL.md#L10) · [Agent 开发记录第 13 行](agent-dev-log.md#L13)
   - [性能报告第 42 行](../reports/performance.md#L42) · [原始输入](../app/fixtures/sample.log) · [日志程序第 229 行](../app/log_report.lwt#L229)
3. 在上述项目根目录开 **PowerShell**，字体放大。运行：

```powershell
py -3.13 tools/onsite_demo.py
```

**回车顺着走，输入页码再回车直接跳转，Q 退出。** 菜单用本机解释器执行真实脚本，会打印调用命令，不播放预录结果。想改筛选条件，在另一个 PowerShell 运行下方原始命令。没有 `py` 时可用已安装的 `python`（3.10+）；窗口演示要求 tkinter。若在上一级 `程序设计实践` 目录，直接用 `py -3.13 大作业/tools/onsite_demo.py`，菜单会自行定位项目。遇到 `No module named lwt` 先检查当前目录；PowerShell 管道显示中文乱码时，先执行 `[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); $OutputEncoding = [Console]::OutputEncoding`，再跑菜单。

## 助教赶时间：约 90 秒

| 时间 | 动作 | 可以直接说的话 |
|---|---|---|
| 0–15 秒 | 封面，按 `2` | “老师好，我是刘文涛。LWT 取自我的姓名首字母。解释器用 Python 实现，先做词法分析和语法分析，再遍历语法树执行。这个文件输出 hello, LWT 和 42。” |
| 15–35 秒 | **先指给他看 `fn expect`，再按 `3`** | “这是用 LWT 写的测试，断言、计数和输出都在这里。例如乘法优先，所以第一题应该是 7。末尾显示 38 项通过。另有 404 项黑盒比较输入输出和退出码。” |
| 35–45 秒 | 第 4 页，指图或按 `4` | “两边做同一件事。先核对结果，再按同机每组 10 对取中位数。图里是优化前的端到端时间，包含启动和解析。” |
| 45–60 秒 | **切到人用指南和 AI 指南**，或按 `5` | “人看例子学写法；Agent 还要按流程先静态检查再实跑，检查输出和退出码。这条开发记录写了它如何读取指南。” |
| 60–90 秒 | **按 `6`，指原始第 4、5 行和两次输出** | “这个应用有 243 行有效 LWT。7 行里有 1 行格式不对，另外 6 行有效。限制 WARN 且消息含 retry，结果只剩 cache 的这条告警。” |

如果对方直接要看程序，**按 `6` 先演示**，然后 `3` 看测试、`5` 展示两份文档，最后补性能结果。时间是彩排建议，不是课程规定。

## 老师给足时间：3–5 分钟逐页讲法

| 页 | 讲法与操作 |
|---|---|
| 1｜开场 | “我想验证这门语言能不能独立写出应用。所以除了解释器，我还做了用 LWT 写的测试、日志分析器和并发游戏。” |
| 2｜解释器 | `2` 显示 4 行源码并执行。指 `6 * 7`：词法单元保留行列 → 递归下降构造乘法节点 → 运行时求值，绑定 answer → emit 输出。需要讲错误时按 `E`，故意除零，定位 **2:8**，退出 **3**。实现看 [lexer](../lwt/lexer.py)、[parser](../lwt/parser.py)、[runtime](../lwt/runtime.py)。 |
| 3｜测试 | `3` 自动给标准输入传入 42。指 [第 35 行](../tests/selftest/lwt_selftest.lwt#L35) 的优先级断言。按 `B` 单跑字典测试：键按 b、a、c 插入，必须按原顺序打印。JSON 中写死期望，若按字母排序就会报错。全量来不及跑时，展示[12 月 14 日实跑记录](../reports/onsite-1214-blackbox.txt)最后一行，说明是课前记录。 |
| 4｜性能 | `4` 运行 [LWT](../bench/arithmetic.lwt) 和 [Python](../bench/arithmetic.py)，两边输出 `5000\|12502500`。这只证明本次输出相同。另指报告正式表：两类负载 × 三档规模；求和 5000 的中位数 129.590 / 38.389 ms。LWT 还要加载解释器、解析、遍历 AST。 |
| 5｜开发指南 | `5` 展示源文件摘录并运行静态检查。翻到人用指南「分支、循环和函数」示例，再指 AI 指南「工作流程」中的验证顺序。打开开发记录第 13–14 行：按任务显式读取，不能说已验证自动加载。本人定目标、选择方案与验收取舍，Agent 承担主要编码、测试和记录；[人机分工](human-agent-collaboration.md) 区分 AI 复核与手工审查。 |
| 6｜日志分析 | `6` 输出源数据、有效行数和两次实跑报告。`parse_log_line` 第 180 行检查四字段，`record_matches` 第 194 行同时检查级别和消息，`build_report` 第 229 行分开统计有效、坏行和命中数。`--top 2` 限制模块排名的条数，不负责筛选消息。 |
| 7｜金矿争夺 | “四个机器人抢金块，带回各自基地才计分。每个机器人是独立任务。为什么我让裁判等到全部回复？” 按 `7` 看两种调度各两局：统一结算都是 **6,6,3,6**，即时结算从 **6,6,3,6** 变为 **6,9,3,9**。先动的人改变了棋盘，后面的人会读到新局面。指 [收齐回复](../app/lwt_gold/gold.lwt#L274)、[即时结算](../app/lwt_gold/gold.lwt#L322) 和 [8 种历史调度](../reports/s57-gold-rush/determinism.md)。 |

**收尾：**“这两个应用检验了两件不同的事：日志工具能正确处理坏输入，游戏能把调度顺序的影响用同一局比赛复现出来。老师想看哪一段代码，我可以直接打开。”

## 不用菜单时，直接复制到 PowerShell

```powershell
# 先演示原生测试；管道给 input() 提供 42，避免卡在等待输入
'42' | py -3.13 -m lwt tests/selftest/lwt_selftest.lwt
py -3.13 tools/run_tests.py --case dict-display-insertion-order
py -3.13 tools/check_project_integrity.py

# 性能：核对结果，不把现场单次运行当基准数据
py -3.13 -m lwt bench/arithmetic.lwt -- 5000
py -3.13 bench/arithmetic.py 5000

# 应用：对照两次运行，老师要改参数时可把第二行筛选改为 --level ERROR
py -3.13 -m lwt app/log_report.lwt -- app/fixtures/sample.log
py -3.13 -m lwt app/log_report.lwt -- app/fixtures/sample.log --level WARN --keyword retry --top 2
py -3.13 tools/count_lwt_lines.py app/log_report.lwt

# 另开终端启动图形界面；图形界面失败时，在原菜单按 7
py -3.13 -m app.lwt_gold view

# 仅在要求全量时运行：第一条跑全部黑盒；第二条跑原生自测和全部黑盒，二选一
py -3.13 tools/run_tests.py
py -3.13 tools/onsite_demo.py --all-tests

# 展示代码版本与一次真实的补测决定（在原 Git 仓库内）
git log -5 --oneline
git show --stat ce5be00
```

图形演示：保留默认配置，点 **开始对局**；如停在首帧，点 **播放**。指右侧记分牌和本帧事件。只演 15 秒即可。要亲自操控时选一名 `human`，方向键或 WASD 移动，空格停下。程序的裁判、规则、机器人分别是 314、178、172 行有效 LWT，合计 664 行；不含 Python 界面和自测。

## 老师追问时怎么答

- **测试为什么有好几个数字？** 38 是 LWT 原生断言；404 是公开 CLI 黑盒用例，包含 48 个并发用例；430 是算上辅助模块的黑盒 `.lwt` 文件数。854 是此前版本记录的 Python 单元测试数。它们不相加。覆盖矩阵有 501 条引用，涉及全部 404 例，不等于证明没有缺陷。
- **黑盒为什么用 Python？** 程序和原生断言用 LWT 写。故意写错语法的文件不能自己给自己打分，所以外部运行器对照预先写好的输出和退出码，不读解释器内部状态。
- **有什么自己的设计？** `record` 先声明字段，`dict` 可动态加键。`each` 对数组做浅快照：循环中追加的元素不进入这一轮，但嵌套对象仍共享引用。`when/otherwise` 分支和 `emit` 输出可在测试函数里直接看到。
- **怎么和 AI 分工？** 如实讲 [分工表](human-agent-collaboration.md) 的实例：测试曾漏掉字典显示顺序，我选择补测，Agent 增加独立用例。不要把另一个 AI 窗口复核说成人工逐行审查。若问指南效果，[60 次对照](s48-agent-eval.md) 是 30/30 对 29/30，区间含 0，不能据此声称显著提升。
- **并发就快吗？** 同一时刻只有一个任务执行 LWT 代码，等待型 I/O 可以重叠；金矿的目标是让交错可复现。当前按键演示只跑两种调度，8 种结论来自另存的实验，不是对所有调度的证明。
- **性能到底是快还是慢？** 相对 Python，旧基线端到端耗时约 2.7–5.0 倍。相对优化前的 LWT 自己，控制栈对齐后，三组纯执行加速约 1.29、1.32、1.37 倍。两个分母不同。[复测与勘误](s57-gold-rush.md) 只适合追问，不引用旧稿的 2.992 倍。

## 最后检查

- 演示前实际开一次 PPT 和游戏。菜单运行成功不等于本人已经检查过窗口显示、焦点和键盘。无网络可照常运行。没有图形窗口就展示第 7 页和终端结果。
- 现场版本是 `feature/s57-gold-rush`，不是旧发布标签。源码、短稿、菜单和文档以同一提交归档。在解压目录执行 `git bundle list-heads lwt-history.bundle HEAD` 查看截止提交；解压目录本身没有 `.git`。`docs/platform-submission.json` 与 `reports/s48-defense/package-index.json` 保存的是旧批次信息，不能当本次上传回执。
- 课程要求出处：[大作业内容](../大作业内容.md)；第 8 章 PDF 第 25–27 页为提交项目、验收和评分。现场顺序以老师或助教要求为准。[教师索引](../SUBMISSION.md) 对应 8 项提交材料。
