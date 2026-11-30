# S59：架构守卫、可复现模糊测试与文档体系同步

状态：**规划复核窗口直接实现，本地功能分支 `feature/s57-gold-rush`**（2026-11-30）。基线为同分支 S58 提交 `ce11937`；`main` 与远端 `main` 仍为 `75eb80c`。推送、合入与发版待本人决定。本阶段不改 LWT 语言语义，404 项黑盒期望一字未改。

当前计数（以 [`delivery-manifest.json`](delivery-manifest.json) 为准）：**404 黑盒 / 834 unittest / 21 页 PPT**；S58 时为 802，新增 32 项见 §5。

## 1. 为什么做这一轮

S57、S58 修掉的 5 个缺陷有一个共同点：**都违反了某份文档里白纸黑字写着的说法**，却没有任何测试盯着那句话。

- “`--check` 和 LSP 不执行程序、遇 `spawn` 不崩溃”——S57 第一次派生模块函数就让两者打出 traceback；
- “实现不得泄露 Python traceback”（规范 §7）——S58 发现 58 层括号就破功；
- “任务数没有限制”——实现里藏着一个 8 线程池。

而 S58 用来发现缺陷的模糊测试脚本放在系统临时目录里，跑完就删，下一轮无法复现。这一轮的目标是把“说法”变成“被机器检查的事实”，并把发现缺陷的手段留在仓库里。

## 2. 架构守卫 `tools/check_architecture.py`

用标准库 `ast` 解析 `lwt/*.py` 与 `app/**/*.py` 的 import，区分模块加载时导入、函数内懒导入和 `if TYPE_CHECKING:` 类型导入。`lwt/` 的每个模块都要在工具里登记层级（base → frontend → engines → services → entries）和一句职责；新增模块不登记即失败。

| 规则 | 对应的文档说法 | 真实仓库 |
|---|---|---|
| `classified`、`resolvable` | 每个模块有归属，导入都能解析 | PASS |
| `layering`、`acyclic` | 依赖只向下、无环（[架构 §1](architecture.md)） | PASS |
| `never-executes` | `analyzer`、`language_service`、`lsp_*` 的传递依赖到不了 `runtime`/`concurrency`/`debugger_core`/`observability` | PASS |
| `frontend-pure` | 词法/语法/模块图只依赖 base | PASS |
| `lazy-concurrency` | 没有模块在加载时导入 `concurrency`；调度器不依赖求值器 | PASS |
| `mcp-via-cli` | MCP 服务不导入解释器，只调 `python -m lwt` | PASS |
| `core-independent` | `lwt/` 不导入 `app/`、`tools/`、`tests/` | PASS |
| `apps-via-cli` | `app/` 只导入 `errors`/`lexer`/`ast_nodes`/`parser` 做静态校验，不导入求值器 | PASS（仅 `app/lwt_snake/catalog.py` 导入前端 3 个模块） |

[架构文档](architecture.md) 第 2 节的模块表由 `--write-doc` 生成，`--check-doc` 在表与代码不一致时退出 1。

**守卫本身也要被证明有效。** `tests/test_architecture.py` 把 `lwt/` 与 `app/` 复制到系统临时目录，逐类注入违规：检查器导入求值器、语言服务导入调试器、词法器向上导入、加载时导入调度器、调度器反向依赖求值器、`cli` 与 `debugger` 成环、MCP 绕过 CLI、未登记的新模块、解释器导入应用、应用导入求值器、导入不存在的模块——每一种都让预期的规则变红，而应用包内部的相对导入与类型导入不误报。

**第一版的两处误判**（真实仓库上首次运行就暴露）：把 `from . import __version__` 当成导入不存在的模块；把 `app/lwt_gold` 内部的 `from .protocol import ...` 当成导入 `lwt.protocol`。修正后才 10/10 通过。另一处是同一个违规被两条规则重复报告（导入不存在的模块同时触发 `frontend-pure`），改为由 `resolvable` 单独负责。

## 3. 可复现的模糊测试 `tools/fuzz_lwt.py`

| 设计点 | 做法 |
|---|---|
| 语料 | `git ls-files -z '*.lwt'`（无 git 时回退为目录扫描），558 个文件，含中文与带空格的文件名 |
| 病态程序全扫描 `--sweep` | 11 类 × 10 个深度（1、2、10、57、58、60、100、300、1000、3000）共 110 个确定性程序：深括号、深数组、深块、长一元负号链、长 `not` 链、深嵌套调用、超长运算链、深递归、任务链、千任务扇出、模块限定 `spawn` |
| 随机变异 | 行级（复制/删除/改字面量/翻转比较/插入实参）与 token 级（删除/复制/插入片段/交换）；约 12% 的随机用例也是病态程序 |
| 进程内阶段 | `scan` → `parse` → `load_module_graph` → `analyze_module_graph`；**无论前端结果如何**再跑语言服务（诊断、符号、抽样位置的悬停与跳转） |
| 公开 CLI | `python -m lwt 用例 -- a b`，空 stdin，默认 3 s 超时 |
| 判据 | 进程内不得逃出 `LwtError` 以外的异常；CLI 退出码只能是 0/2/3/4、不得出现 traceback、非零退出必须以一行规范诊断结尾；随机变异体超时只计数（可能本来就是死循环），**病态程序超时判为挂起** |
| 可复现 | 用例序列只由种子、语料与是否扫描决定，`mutant_digest` 相同即同一批用例；`--corpus-root` 让另一份检出的解释器跑同一批用例 |
| 证据卫生 | 用例写在系统临时目录、跑完删除；崩溃详情先脱敏再截取，不含本机路径；挂起类不做删行最小化 |

### 3.1 新旧解释器对照（同一批 410 例）

`python tools/fuzz_lwt.py --sweep --seed 1 --cases 300`，Python 3.13.7。v0.3.0 一侧是 `git archive 75eb80c` 导出到系统临时目录、放入同一个工具，用 `--corpus-root` 指向当前仓库；两边 `mutant_digest` 都是 `a57bf4c0e852f284…`，即逐例相同。

| | 当前分支 | v0.3.0（`75eb80c`） |
|---|---:|---:|
| 崩溃签名 | **0** | **8** |
| 进程内全部通过（`ok`） | 208 | 118 |
| 进程内有阶段崩溃的用例 | 0 | 123（语言服务 70、解析 + 语言服务 33、检查器 + 语言服务 20） |
| CLI 泄露 traceback 的用例 | 0 | 33 |
| 病态程序挂起的用例 | 0 | 33 |
| 用时 | 149.9 s | 271.1 s |

v0.3.0 更慢是因为挂起用例要等满超时、崩溃要做最小化。8 个签名逐一对应 S57/S58 修过的缺陷：

| 签名（最小复现） | 对应缺陷 | 修复阶段 |
|---|---|---|
| `check:AttributeError`、`lsp:AttributeError`（4 行：导入模块 + `spawn m.twice(i)`） | `--check` 与 LSP 遇模块限定 `spawn` 崩溃 | S57 |
| `lsp:KeyError`（`'join'`，5 行） | 14 个内置没有悬停文本，分析即崩溃 | S57 |
| `parse:RecursionError`、`run:traceback`（1 行：58 层括号） | 深嵌套耗尽宿主栈，所有入口打 traceback、退出 1 | S58 |
| `lsp:RecursionError`（1 行：57 层括号） | 语言服务在深嵌套源码上崩溃（比 CLI 早 1 层触发） | S58 |
| `check:RecursionError`（1 行：2100 项加法链） | 检查器在超长运算链上崩溃 | S58 |
| `run:hang`（任务链 10 层，原样保留 8 行） | 同时存活超过 8 个任务即挂起 | S58 |

也就是说，如果 v0.3.0 发布前有这个工具，一次 `--sweep` 运行、本机约 4.5 分钟就能把 S57/S58 修掉的 5 个缺陷全部找出来；其中 7 个签名来自全扫描的确定性病态程序，不靠随机运气。证据在 [`reports/s59-fuzz/`](../reports/s59-fuzz/)（`summary.json`/`.md` 与每个崩溃的最小化程序、原始用例）。

### 3.2 工具自身的四个缺陷（都在 v0.3.0 对照里暴露）

1. **一个崩溃遮住了其他崩溃。** 第一版在进程内阶段崩溃后就跳过 CLI 阶段，每例只记一个签名；在 v0.3.0 上 120 例只报出 LSP 的 `KeyError`。改为各阶段互不遮挡、一例可记多个签名后，traceback 与挂起才出现。第二处同类问题：前端崩溃后不再运行语言服务，于是“检查器 + 语言服务都崩”只记一半；改为语言服务总是运行。
2. **随机抽样会漏掉整类缺陷。** 修正语料后同一种子在 v0.3.0 上只报出 4 个签名：随机抽到的病态程序里恰好没有超长运算链和模块限定 `spawn`。于是加了 `--sweep` 全扫描，并新增“模块限定 `spawn`”一类，保证每次运行都覆盖每个宿主极限。
3. **挂起被“最小化”成了另一个死循环。** 按删行最小化挂起用例时，删掉了 `while` 循环里的增量语句，得到的 `while (i < 58) {}` 与“第 9 个任务挂起”毫无关系。挂起类签名现在保留原程序、不做删行最小化，并在证据中标注。
4. **语料读取漏了 2 个文件。** `git ls-files` 默认把中文文件名转义成带引号的八进制形式，再按空白切分，`雪 helpers.lwt` 与 `math helpers.lwt` 都丢了。改用 `-z` 后语料从 556 变为 558，测试断言这两个文件在语料里。

此外，脱敏最初在截取 stderr 末尾 400 字符之后进行，路径前半截被截掉就匹配不上，证据里残留了半截本机路径；改为先脱敏再截取，并加了“已提交证据不含本机路径”的测试。

### 3.3 进入 CI

CI 四格在完整性检查之后新增两步：`python tools/check_architecture.py --check-doc docs/architecture.md` 与 `python tools/fuzz_lwt.py --sweep --seed 1 --cases 50 --timeout 10`（110 例扫描 + 50 例变异；CI 机器可能更慢，超时放宽到 10 s）。本机实测这一步 160 例 0 崩溃、48 s。新增步骤在远端尚未运行。

## 4. 文档体系同步

| 文档 | 本轮改动 |
|---|---|
| [架构文档](architecture.md)（新） | 总览分层图、生成的模块表、10 条规则释义、运行/检查与 LSP/调试与档案/MCP 四条数据流、并发子系统结构、应用层架构、8 条关键设计决策、不变量与守卫对照、新增内置/语法/工具/模块时要改哪里、已知限制 |
| [README](../README.md) | 新增“一图看懂”“按评分项导航”“S57 金矿争夺”“S58–S59”四节；阅读入口补架构、CHANGELOG、人机分工、开发记录与 S57–S59 报告并重新编号；修正三处过期陈述（“当前集合为 401 项”“Python 3.10 与远端 workflow 尚未实际运行”“S42–S44 待复核/集成”） |
| [project.md](../project.md) | “当前结论”从 S12 改为现状；核对日期 11-11 → 11-30；补 S59 段；常用命令补原生自测、金矿争夺、架构守卫、模糊测试、栈对齐计时，并注明全量 unittest 须用带 Tk 的解释器 |
| [开发指南](developer-guide.md) | 新增“多任务程序的结构”“宿主限制”两节与解释器修改后的结构性检查；资料列表补架构文档与金矿争夺 |
| [Skill](../.agents/skills/lwt-app/SKILL.md) | 补锁步屏障与任务错误边界、模块限定 `spawn`、主任务读 stdin、嵌套深度上限、规则模块 + LWT 自测四条经验 |
| [并发契约卡](concurrency.md) | 新增“宿主实现与规模（S58）”“四个可复用模式（S57）”；工具边界表补限定 `spawn` 与悬停表修复；模型检查补 `program_args`/`--model`；完整示例补金矿争夺 |
| [Agent 开发记录](agent-dev-log.md) | 从 S39 补到 S59：S40–S56 按报告做索引，S57–S59 记录实际需求、产出、过程中抓到的问题与弯路 |

## 5. 测试与计数

unittest 802 → **834**（新增 32）：

| 文件 | 项数 | 内容 |
|---|---:|---|
| `tests/test_architecture.py` | 18 | 真实仓库 10 条规则全过、文档表同步、关键依赖边与文档说法一致、CLI 退出码；13 种注入违规各自触发预期规则，相对导入与类型导入不误报 |
| `tests/test_fuzz_lwt.py` | 14 | 同种子同用例，语料含中文与带空格文件名；全扫描覆盖每类 × 每个深度且顺序固定；每类病态程序都有生成器；正常结果不算崩溃；**11 类病态程序在最大深度下都不崩溃、不挂起**；进程内非 `LwtError` 异常与语言服务异常判为崩溃；前端崩溃不遮挡语言服务崩溃；诊断格式；删行最小化；脱敏；短程战役 0 崩溃且可复现；已提交对照证据含全扫描、当前 0 崩溃、v0.3.0 覆盖全部 5 类缺陷的 6 个关键签名且无本机路径；用法错误退出 2 |

黑盒 404 项不变。

### 5.1 全量测试暴露的一处测试环境敏感性（已修，不是代码缺陷）

第一次全量运行 834 项中 1 项失败：`test_startup` 断言“非 spawn 程序不导入 `hashlib`”。本轮 `lwt/` 零改动，于是把 `ce11937`（S58）、`a85d29e`（S57）、`75eb80c`（v0.3.0）分别导出到临时目录单跑这一项——**三个版本全部失败**，而 v0.3.0 当时本地 758 项全过、CI 四格绿。说明变的是环境：本机 Agent 沙箱通过 `PYTHONPATH` 注入了一个 `sitecustomize.py`，空解释器启动时就已导入 `hashlib`；去掉 `PYTHONPATH` 后该项通过。

测试原本只看“进程结束时 `sys.modules` 里有没有某模块”，混淆了“宿主预先加载的”和“LWT 导入的”。现改为在导入 LWT 之前记录 `sys.modules` 基线，只把基线之后新出现的模块算作 LWT 导入；`lwt.concurrency` 另行断言不可能被预加载。改后在两种环境下实测：真实代码都通过；干净环境里给 `runtime` 注入 `import hashlib`、沙箱环境里注入 `from . import concurrency`，该项都会变红。注入用的改动已还原，`lwt/` 无差异。

## 6. 门禁结果

| 项 | 命令 | 结果 |
|---|---|---|
| 全量 unittest | `py -3.13 -m unittest discover -s tests`（3.13.7 + Tk 8.6） | **834 项 OK，退出码 0，780.4 s**（修 §5.1 之前的第一次运行为 833 OK / 1 FAIL） |
| 黑盒 | `python tools/run_tests.py` | **404/404**，104 s |
| 架构守卫 | `python tools/check_architecture.py --check-doc docs/architecture.md` | 10/10 PASS，模块表与代码一致 |
| 模糊测试 | `--sweep --seed 1 --cases 300` | 当前分支 410 例 0 崩溃；v0.3.0 同一批 8 个签名（§3.1） |
| CI 新增两步本地实测 | 架构守卫 + `--sweep --seed 1 --cases 50 --timeout 10` | 模糊测试 160 例 0 崩溃，48 s；架构守卫约 2 s |
| Python 3.10.21 | `test_architecture`、`test_fuzz_lwt`、`test_startup` | 42 项 OK |
| 文档门禁 | `test_doc_consistency`、`test_delivery_readiness` | 全绿 |
| 完整性 / 断链 / 编译 | `check_project_integrity.py`、`check_markdown_links.py`、`compileall` | 404 / 501 / 404；0 断链；通过 |
| 解释器代码 | `git diff ce11937 -- lwt` | 空（本阶段不改语言实现） |

## 7. 限制与未验证

- 架构守卫只看 Python import 图，看不到经子进程、`importlib` 或反射建立的依赖；它证明“到达不了”，不证明“不会以其他方式执行”。
- 模糊测试是抽样，不是证明：410 例 0 崩溃只说明这批用例没有触发判据。判据也不检查输出是否正确，正确性仍由 404 项黑盒与原生自测负责。
- v0.3.0 对照只在 Windows / Python 3.13.7 上跑过；工具测试另在 Python 3.10.21 上通过（见 §6）。
- PPT 未改，仍为 v0.3.0 的计数与第 17 页 S44 旧倍率；分支未推送，远端 CI 未运行；现场人工 GUI A–E、教师验收、平台上传仍未完成。
