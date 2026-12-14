# LWT 0.3.0 黑盒覆盖矩阵（S8 主窗口审查通过；当前基数 404 项）

> 覆盖基线为冻结的 [`language-spec.md`](language-spec.md)，课程范围来自 [`大作业内容.md`](../大作业内容.md)。矩阵从 S8 建立并在后续阶段扩充；S8、S23、S24、S25 和 S26 的实测快照分列于 §4。S8 当时尚无远端 GitHub Actions 结果；S32 精确 SHA 的四格结果见 [主窗口复核](s32-main-review.md)。被测主体是 `.lwt` 文件；Python runner 只作为外部 CLI 驱动。**“用 LWT 测试 LWT”（第 8 章任务 2 口径）**：原生断言由 [`tests/selftest/lwt_selftest.lwt`](../tests/selftest/lwt_selftest.lwt) 编写并计数。另有 `tests/cases/` 下 430 个 LWT 源文件（含辅助模块），对应 404 个黑盒用例；`tools/run_tests.py` 调用公开 CLI（`python -m lwt`），按事先写好的 JSON 预期比较标准输出、错误输出和退出码，不导入解释器、不生成 expected。

## 1. 课程要求对应关系

| 课程要求 | LWT 特性与用例证据 | 规范位置 | 性质与 S8 说明 |
|---|---|---|---|
| 解释型通用脚本语言，体现个人特色且不与现有语言完全相同 | [`integrated-control-and-record`](../tests/cases/integrated/integrated-control-and-record.lwt) 展示 `record`、`when/otherwise`、`each`、`emit` 的组合；[`integrated-input-text-and-args`](../tests/cases/integrated/integrated-input-text-and-args.lwt) 展示 CLI 输入 | §1、§3–§6 | 课程硬要求；这些组合是方案新增的语言设计。未声称证明 LWT 在全球范围内独一无二。 |
| 整数、字符串等基本类型 | [`arithmetic-precedence`](../tests/cases/values-operators/arithmetic-precedence.lwt)、[`unicode-string-content`](../tests/cases/lexer-parser/unicode-string-content.lwt)、[`boolean-null-and-equality`](../tests/cases/values-operators/boolean-null-and-equality.lwt) | §2、§4 | 整数和字符串是硬要求；布尔与 `null` 是方案补充。 |
| 数组和结构类型 | [`array-zero-index-and-nesting`](../tests/cases/arrays-records-each/array-zero-index-and-nesting.lwt)、[`record-field-declaration-order`](../tests/cases/arrays-records-each/record-field-declaration-order.lwt) | §3–§4 | 课程硬要求；命名 `record` 和具体可变/相等规则是方案选择。 |
| 基本输入输出 | [`input-lf-and-crlf`](../tests/cases/builtins-text-io/input-lf-and-crlf.lwt)、[`emit-and-str-match`](../tests/cases/builtins-text-io/emit-and-str-match.lwt) | §6 | `input()`/`emit` 是课程硬要求；文件、参数和文本函数是面向应用的扩展。 |
| 分支循环 | [`when-otherwise`](../tests/cases/control-functions/when-otherwise.lwt)、[`while-break`](../tests/cases/control-functions/while-break.lwt)、[`each-continue-snapshot`](../tests/cases/control-functions/each-continue-snapshot.lwt) | §3、§5 | 分支循环是课程硬要求；`break`/`continue` 是本方案增加的循环控制扩展。 |
| 函数定义和调用 | [`function-forward-call`](../tests/cases/control-functions/function-forward-call.lwt)、[`recursive-factorial`](../tests/cases/control-functions/recursive-factorial.lwt) | §3、§5 | 课程硬要求；前向调用、递归和具体作用域是规范规则。 |
| 静态跨文件函数库 | §9 的 `import`、别名限定调用、相对路径和模块错误规则 | §3、§5、§9 | 方案扩展，不是课程硬性最低要求；用于 Agent 维护较大的多文件程序。 |
| 完整黑盒测试集及一条命令 | S26 当时 287 对 `.lwt`/JSON 测试用例，由 `python tools/run_tests.py` 运行；282 项执行配对 LWT 源程序，5 项仅测试 CLI argv 契约 | §2–§10 | 课程交付要求；模块和错误恢复是可选扩展，不改变课程硬性功能边界。 |
| 性能报告、开发指南、Agent 应用、Git 历史、PPT 和线下答辩 | 未作为 LWT 语言语义覆盖 | 不适用 | 属项目后续交付，不伪装为 S8 测试；性能、指南、应用和答辩资料留待后续阶段。 |

## 2. 用例格式、发现和比较规则

### 2.1 JSON 元数据格式

每个普通语义用例有一对同名文件，例如 [`input-lf-and-crlf.lwt`](../tests/cases/builtins-text-io/input-lf-and-crlf.lwt) 和 [`input-lf-and-crlf.json`](../tests/cases/builtins-text-io/input-lf-and-crlf.json)。以下是完整、可运行的 metadata 示例：

```json
{
  "id": "one-line-input",
  "spec_refs": ["6"],
  "tags": ["normal"],
  "args": [],
  "stdin": {"text": "hello\n"},
  "timeout_seconds": 5,
  "expected": {
    "exit_code": 0,
    "stdout": "hello\n",
    "stderr": ""
  }
}
```

字段规则：

- `id`：全库唯一的 ASCII 小写短横线标识符，模式为 `[a-z0-9]+(?:-[a-z0-9]+)*`。
- `spec_refs`：非空且不重复的规范章节编号数组，例如 `2.1`、`4.3`、`9`、`11.4`；值只能引用规范 §1–§11（含 S43 确定性并发第 11 节及其 11.1–11.9 小节；由 `tools/run_tests.py` 的 `VALID_SPEC_REFS` 注册，未知引用如 `12` 仍为配置错误）。
- `tags`：可选的字符串数组，缺省为空数组；标签不重复。
- `args`：字符串数组，作为 LWT 程序参数，缺省不允许省略（空数组表示无参数）。空字符串、空格、Unicode 和字面量 `--` 均保留。
- `stdin`：必须恰有一个键。`{"text":"..."}` 将 JSON 字符串以 UTF-8 编码；`{"base64":"..."}` 使用严格 Base64 解码，适合非法 UTF-8 等任意字节输入。
- `expected`：字段必须且仅能是 `exit_code`（0–255 的整数）、`stdout` 与 `stderr`（UTF-8 字符串）。三者逐字节比较；JSON 换行转义会解码为实际 LF。
- `timeout_seconds`：可选有限正数，缺省 5 秒；最大 30 秒。布尔值、零、负数、NaN/Infinity 和超上限值均为配置错误。
- `cli_args_override`：可选字符串数组，表示 `python -m lwt` 后面的完整 argv，仅供 CLI 契约测试。设置后 `args` 必须为空；同名 `.lwt` 仍配对，但不会执行，矩阵中此类用例只算 CLI 覆盖、不算程序语义覆盖。
- 所有对象均严格校验：缺失/未知字段、类型不符、重复 JSON 键、无效 JSON/Base64、重复 ID 或无效超时都会使整次运行以非零码失败，且不运行部分用例。

### 2.2 发现与运行

runner 以自身文件定位仓库根目录；递归发现顺序按 POSIX 相对路径排序。名为 `fixtures` 的目录在任意测试类别内均不参与用例发现；其余每个 `.lwt` 必须恰有一个同路径 `.json`，反之亦然。类别目录中的其他文件、符号链接、孤立文件、空用例集和配置错误均使整次执行失败。

普通语义用例执行的进程参数为 `[sys.executable, "-m", "lwt", <仓库相对 POSIX 源路径>]`；只有 `args` 非空时才追加 `--` 与参数列表。`cwd` 固定为仓库根目录，stdin 直接传字节，stdout/stderr 捕获为字节，`shell=False`，每项有有限超时。CLI override 用其提供的完整参数数组替换源路径构造，只覆盖 CLI 行为。

stdout、stderr 和退出码都精确比较。跨平台时只将 `CRLF` 规范为 `LF`；孤立 CR、空白、尾随换行、诊断正文和输出顺序均不忽略。失败会列出稳定 ID、失败类别、expected/actual 字节表示及文本 unified diff；超时显示期望结果和已经捕获的部分输出。所有用例运行完后汇总通过/失败/总数、类别计数和耗时。配置错误则不执行任何案例并退出非零。

## 3. 逐条规范规则覆盖矩阵

本表中链接文字是稳定用例 ID；`N` 为正常，`B` 为边界，`E` 为错误。每个链接同时对应同路径 JSON 期望文件。`—` 表示该测试类型对规则没有独立语义结果，或不适用于项目级交付；规则间共享的错误路径可在相关行重复引用。每条规则最后一列说明适用性和理由。**S8 当时列出的用例**于 2026-10-07 在 Windows Python 3.11.16 和 3.13.7 均通过；该历史运行详见 §4.1。S23、S24 历史快照分别为 195 项和 217 项（§4.2–§4.3），不得据此推断其它版本也运行过更新后的用例。主窗口较早另在 Python 3.13.7 验证 runner 空用例保护、174 项 unittest 和从临时目录启动；远端 CI 尚无运行结果。

### §1–§3 范围、词法和语法

| 规则编号与可观察规则 | N 正常用例 | B 边界用例 | E 错误用例 | 适用性与实测 |
|---|---|---|---|---|
| §1 名称与特色组合展示 | [integrated-control-and-record](../tests/cases/integrated/integrated-control-and-record.lwt)；[integrated-input-text-and-args](../tests/cases/integrated/integrated-input-text-and-args.lwt) | — | — | 可适用；展示所选特色组合，不证明全球唯一；通过。 |
| §1 课程硬性基本类型、数组、记录、I/O、控制流与函数 | [arithmetic-precedence](../tests/cases/values-operators/arithmetic-precedence.lwt)；[array-zero-index-and-nesting](../tests/cases/arrays-records-each/array-zero-index-and-nesting.lwt)；[input-lf-and-crlf](../tests/cases/builtins-text-io/input-lf-and-crlf.lwt)；[when-otherwise](../tests/cases/control-functions/when-otherwise.lwt)；[function-forward-call](../tests/cases/control-functions/function-forward-call.lwt) | [empty-program](../tests/cases/lexer-parser/empty-program.lwt)；[empty-each](../tests/cases/arrays-records-each/empty-each.lwt) | [when-condition-strict](../tests/cases/control-functions/when-condition-strict.lwt) | 课程核心均有端到端 LWT 案例；通过。 |
| §1 后续课程交付（性能、指南、Agent 应用、PPT/答辩） | — | — | — | 本阶段不适用：是项目交付件而非已冻结语言语义；不声称已完成。 |
| §2.1 UTF-8 源文件、只剥除一个文件首 BOM，其他位置按上下文处理 | [leading-bom](../tests/cases/lexer-parser/leading-bom.lwt)；[bom-is-ordinary-inside-string](../tests/cases/lexer-parser/bom-is-ordinary-inside-string.lwt)；[comment-bom-ignored](../tests/cases/lexer-parser/comment-bom-ignored.lwt) | [only-one-initial-bom-is-removed](../tests/cases/lexer-parser/only-one-initial-bom-is-removed.lwt) | [lone-bom-outside-string](../tests/cases/lexer-parser/lone-bom-outside-string.lwt) | 可适用；首 BOM、重复 BOM、注释/字符串/其他位置均有覆盖；通过。 |
| §2.1 CRLF 与单独 CR 归一为 LF，位置从 1 起按 Unicode 码点 | [normalized-cr-lines](../tests/cases/lexer-parser/normalized-cr-lines.lwt)；[unicode-codepoint-error-column](../tests/cases/lexer-parser/unicode-codepoint-error-column.lwt) | [syntax-eof-location](../tests/cases/cli-errors/syntax-eof-location.lwt) | [lex-location-invalid-character](../tests/cases/cli-errors/lex-location-invalid-character.lwt) | 可适用；CR/LF 和 Unicode 列号有验证；通过。 |
| §2.1 空白、注释终止、`#` 在字符串中普通 | [whitespace-and-comments](../tests/cases/lexer-parser/whitespace-and-comments.lwt)；[hash-in-string](../tests/cases/lexer-parser/hash-in-string.lwt) | [comment-bom-ignored](../tests/cases/lexer-parser/comment-bom-ignored.lwt)；[otherwise-comment-binding](../tests/cases/lexer-parser/otherwise-comment-binding.lwt) | — | 可适用；空白/行尾注释不插入分号；通过。 |
| §2.1 ASCII 标识符、大小写/关键字与预置函数名分类 | [ascii-identifiers](../tests/cases/lexer-parser/ascii-identifiers.lwt)；[keyword-prefix-is-name](../tests/cases/lexer-parser/keyword-prefix-is-name.lwt)；[builtin-name-is-not-keyword](../tests/cases/control-functions/builtin-name-is-not-keyword.lwt) | — | [keyword-not-identifier](../tests/cases/lexer-parser/keyword-not-identifier.lwt)；[non-ascii-identifier-rejected](../tests/cases/lexer-parser/non-ascii-identifier-rejected.lwt) | 可适用；标识符边界与保留字通过。 |
| §2.1 整数 `[0-9]+`、前导零、任意精度，负号作为一元运算 | [leading-zero-decimal](../tests/cases/lexer-parser/leading-zero-decimal.lwt)；[negative-floor-division-modulo](../tests/cases/values-operators/negative-floor-division-modulo.lwt) | [arbitrary-precision-integer](../tests/cases/values-operators/arbitrary-precision-integer.lwt) | — | 可适用；6000 位十进制输入输出通过。 |
| §2.1 字符串 Unicode 内容和唯一支持的四种转义 | [all-string-escapes](../tests/cases/lexer-parser/all-string-escapes.lwt)；[unicode-string-content](../tests/cases/lexer-parser/unicode-string-content.lwt) | [bom-is-ordinary-inside-string](../tests/cases/lexer-parser/bom-is-ordinary-inside-string.lwt) | [unknown-string-escape](../tests/cases/lexer-parser/unknown-string-escape.lwt)；[incomplete-string-escape](../tests/cases/lexer-parser/incomplete-string-escape.lwt)；[raw-newline-in-string](../tests/cases/lexer-parser/raw-newline-in-string.lwt)；[unterminated-string](../tests/cases/lexer-parser/unterminated-string.lwt) | 可适用；未知转义、原始换行、EOF 三种失败均覆盖；通过。 |
| §2.1 界定符、双字符 token、简单语句必须显式分号且无空语句 | [empty-array-call-record](../tests/cases/lexer-parser/empty-array-call-record.lwt) | — | [missing-semicolon](../tests/cases/lexer-parser/missing-semicolon.lwt)；[isolated-semicolon](../tests/cases/lexer-parser/isolated-semicolon.lwt) | 可适用；通过。 |
| §2.2 非法 UTF-8 是源文件错误；源码非法字符/转义/未闭合字符串是词法错误 | [all-string-escapes](../tests/cases/lexer-parser/all-string-escapes.lwt) | — | [invalid-utf8-source](../tests/cases/cli-errors/invalid-utf8-source.lwt)；[unknown-string-escape](../tests/cases/lexer-parser/unknown-string-escape.lwt)；[unterminated-string](../tests/cases/lexer-parser/unterminated-string.lwt) | 可适用；确认区分 FileError/4 与 LexError/2；通过。 |
| §2.2 只报告首错；扫描全源后，词法错优先于语法错 | — | [lex-error-before-parse-error](../tests/cases/lexer-parser/lex-error-before-parse-error.lwt) | [syntax-error-prevents-execution](../tests/cases/lexer-parser/syntax-error-prevents-execution.lwt) | 可适用；前者验证阶段优先级，后者验证有语法错时前置 `emit` 不执行；通过。 |
| §3 空程序、顶层项、函数/record 仅能顶层声明、空块 | [empty-program](../tests/cases/lexer-parser/empty-program.lwt)；[empty-block](../tests/cases/lexer-parser/empty-block.lwt)；[empty-array-call-record](../tests/cases/lexer-parser/empty-array-call-record.lwt) | — | [nested-function-declaration](../tests/cases/lexer-parser/nested-function-declaration.lwt)；[record-needs-semicolon](../tests/cases/lexer-parser/record-needs-semicolon.lwt) | 可适用；空记录/空参数函数/空数组及 record 声明分号要求均覆盖；通过。 |
| §3 record 声明字段与函数参数列表，重复名称语法错误 | [record-zero-fields](../tests/cases/arrays-records-each/record-zero-fields.lwt) | — | [duplicate-record-decl-field](../tests/cases/lexer-parser/duplicate-record-decl-field.lwt)；[duplicate-function-parameter](../tests/cases/lexer-parser/duplicate-function-parameter.lwt) | 可适用；重复字段/形参指向第二个名字；通过。 |
| §3 let、return、emit、break、continue、表达式语句和块的完整语句形式 | [outer-visible-during-initializer](../tests/cases/control-functions/outer-visible-during-initializer.lwt)；[explicit-empty-return-null](../tests/cases/control-functions/explicit-empty-return-null.lwt)；[emit-and-str-match](../tests/cases/builtins-text-io/emit-and-str-match.lwt) | — | [return-outside-function](../tests/cases/lexer-parser/return-outside-function.lwt)；[break-missing-semicolon](../tests/cases/lexer-parser/break-missing-semicolon.lwt)；[continue-missing-semicolon](../tests/cases/lexer-parser/continue-missing-semicolon.lwt)；[break-label-rejected](../tests/cases/lexer-parser/break-label-rejected.lwt)；[continue-label-rejected](../tests/cases/lexer-parser/continue-label-rejected.lwt)；[break-extra-token](../tests/cases/lexer-parser/break-extra-token.lwt)；[continue-extra-token](../tests/cases/lexer-parser/continue-extra-token.lwt) | 可适用；两种简单语句都要求分号且不允许标签或关键字后的多余 token；通过。 |
| §3 列表可空但无尾随逗号，record 字段构造也遵守列表文法 | [empty-array-call-record](../tests/cases/lexer-parser/empty-array-call-record.lwt) | — | [array-trailing-comma](../tests/cases/lexer-parser/array-trailing-comma.lwt)；[call-trailing-comma](../tests/cases/lexer-parser/call-trailing-comma.lwt)；[record-decl-trailing-comma](../tests/cases/lexer-parser/record-decl-trailing-comma.lwt) | 可适用；record 构造器字段列表由字段构造正例与运行时字段校验案例覆盖，尾逗号不另设重复失败样例；通过。 |
| §3 when/otherwise 必须紧邻前项、注释可隔开、无悬空 else/else-if 形式 | [when-otherwise](../tests/cases/control-functions/when-otherwise.lwt)；[otherwise-comment-binding](../tests/cases/lexer-parser/otherwise-comment-binding.lwt) | [when-without-otherwise](../tests/cases/control-functions/when-without-otherwise.lwt) | [otherwise-alone](../tests/cases/lexer-parser/otherwise-alone.lwt)；[otherwise-when-form](../tests/cases/lexer-parser/otherwise-when-form.lwt) | 可适用；通过。 |
| §3 while、each、函数声明和记录声明完整形状 | [while-rechecks-condition](../tests/cases/control-functions/while-rechecks-condition.lwt)；[each-snapshot-append](../tests/cases/arrays-records-each/each-snapshot-append.lwt)；[function-forward-call](../tests/cases/control-functions/function-forward-call.lwt) | [empty-each](../tests/cases/arrays-records-each/empty-each.lwt) | [each-requires-array](../tests/cases/arrays-records-each/each-requires-array.lwt) | 可适用；声明和循环语法通过。 |
| §3 优先级、括号、左/右结合与比较链语义 | [arithmetic-precedence](../tests/cases/values-operators/arithmetic-precedence.lwt)；[left-associativity](../tests/cases/values-operators/left-associativity.lwt)；[right-associative-assignment](../tests/cases/values-operators/right-associative-assignment.lwt) | [chained-comparison](../tests/cases/values-operators/chained-comparison.lwt) | — | 可适用；比较链为运行时类型错误，不被当成数学链；通过。 |
| §3 原子表达式、数组/record 构造、命名调用、索引、字段和分组 | [array-zero-index-and-nesting](../tests/cases/arrays-records-each/array-zero-index-and-nesting.lwt)；[record-fields-accept-any-values](../tests/cases/arrays-records-each/record-fields-accept-any-values.lwt)；[function-and-record-name-spaces](../tests/cases/control-functions/function-and-record-name-spaces.lwt) | [empty-array-call-record](../tests/cases/lexer-parser/empty-array-call-record.lwt) | [result-not-callable](../tests/cases/lexer-parser/result-not-callable.lwt) | 可适用；调用结果不能继续直接调用；索引和字段可链式访问；通过。 |
| §3 赋值左值只可为变量、索引、字段 | [array-alias-and-assignment-value](../tests/cases/arrays-records-each/array-alias-and-assignment-value.lwt)；[record-field-mutation-and-alias](../tests/cases/arrays-records-each/record-field-mutation-and-alias.lwt) | — | [invalid-assignment-target](../tests/cases/lexer-parser/invalid-assignment-target.lwt) | 可适用；通过。 |

### §4 值、求值、运算、数组、record 与显示

| 规则编号与可观察规则 | N 正常用例 | B 边界用例 | E 错误用例 | 适用性与实测 |
|---|---|---|---|---|
| §4.1 六类值、布尔不属整数、字符串不变且不作 Unicode 规范化 | [boolean-null-and-equality](../tests/cases/values-operators/boolean-null-and-equality.lwt)；[unicode-string-content](../tests/cases/lexer-parser/unicode-string-content.lwt) | [arbitrary-precision-integer](../tests/cases/values-operators/arbitrary-precision-integer.lwt) | [unary-minus-requires-integer](../tests/cases/values-operators/unary-minus-requires-integer.lwt) | 可适用；通过。 |
| §4.1 数组元素、实参、record 字段按源码顺序求值 | [argument-evaluation-order](../tests/cases/control-functions/argument-evaluation-order.lwt)；[argument-evaluation-order-distinct-effects](../tests/cases/control-functions/argument-evaluation-order-distinct-effects.lwt)；[record-fields-evaluate-in-source-order](../tests/cases/arrays-records-each/record-fields-evaluate-in-source-order.lwt) | — | [call-arguments-left-to-right-before-arity](../tests/cases/control-functions/call-arguments-left-to-right-before-arity.lwt) | 可适用；新增案例让两个实参产生不同值并记录顺序，避免相同副作用表达式反向求值仍呈相同结果；通过。 |
| §4.1 let 先查重名、初始化完成后绑定；外层同名初始化可见 | [outer-visible-during-initializer](../tests/cases/control-functions/outer-visible-during-initializer.lwt) | — | [duplicate-let-before-initializer](../tests/cases/control-functions/duplicate-let-before-initializer.lwt)；[unbound-self-initializer](../tests/cases/control-functions/unbound-self-initializer.lwt) | 可适用；重复绑定时初始化的 `fail` 不执行；通过。 |
| §4.1 赋值目标先求值/验证、接收者与索引只求一次，再求 RHS | [assignment-evaluates-receiver-once](../tests/cases/values-operators/assignment-evaluates-receiver-once.lwt) | — | [assignment-validates-target-before-rhs](../tests/cases/values-operators/assignment-validates-target-before-rhs.lwt) | 可适用；无效目标优先于 RHS `fail`；通过。 |
| §4.1 数组/record 按引用传递和赋值结果为写入值 | [array-alias-and-assignment-value](../tests/cases/arrays-records-each/array-alias-and-assignment-value.lwt)；[record-field-mutation-and-alias](../tests/cases/arrays-records-each/record-field-mutation-and-alias.lwt)；[function-array-arguments-are-references](../tests/cases/control-functions/function-array-arguments-are-references.lwt) | — | — | 可适用；别名、函数传参修改可观察；通过。 |
| §4.2 `+` 只接受整数相加或字符串拼接 | [integer-and-string-plus](../tests/cases/values-operators/integer-and-string-plus.lwt) | — | [mixed-plus-types](../tests/cases/values-operators/mixed-plus-types.lwt) | 可适用；通过。 |
| §4.2 一元负号及 `- * / %` 整数要求 | [negative-floor-division-modulo](../tests/cases/values-operators/negative-floor-division-modulo.lwt) | — | [unary-minus-requires-integer](../tests/cases/values-operators/unary-minus-requires-integer.lwt)；[minus-requires-integers](../tests/cases/values-operators/minus-requires-integers.lwt)；[multiply-requires-integers](../tests/cases/values-operators/multiply-requires-integers.lwt)；[division-requires-integers](../tests/cases/values-operators/division-requires-integers.lwt)；[modulo-requires-integers](../tests/cases/values-operators/modulo-requires-integers.lwt) | 可适用；四则整数类型失败逐运算符覆盖；通过。 |
| §4.2 负数除法向负无穷取整、余数与除数同号/为零，除零错误 | [negative-floor-division-modulo](../tests/cases/values-operators/negative-floor-division-modulo.lwt) | — | [division-by-zero](../tests/cases/values-operators/division-by-zero.lwt)；[modulo-by-zero](../tests/cases/values-operators/modulo-by-zero.lwt) | 可适用；正负除数结果均验证；通过。 |
| §4.2 比较仅支持整数/字符串、字符串按码点、前缀短者较小 | [comparison-operator-family](../tests/cases/values-operators/comparison-operator-family.lwt)；[string-codepoint-comparison](../tests/cases/values-operators/string-codepoint-comparison.lwt) | — | [comparison-types](../tests/cases/values-operators/comparison-types.lwt)；[chained-comparison](../tests/cases/values-operators/chained-comparison.lwt) | 可适用；`< <= > >=` 都有正常路径；通过。 |
| §4.2 相等对标量按值、跨类型不等、数组/record 按身份 | [boolean-null-and-equality](../tests/cases/values-operators/boolean-null-and-equality.lwt)；[arrays-identity-equality](../tests/cases/values-operators/arrays-identity-equality.lwt)；[record-instance-identity](../tests/cases/arrays-records-each/record-instance-identity.lwt)；[different-record-types-not-equal](../tests/cases/arrays-records-each/different-record-types-not-equal.lwt) | [shared-child-not-cycle](../tests/cases/values-operators/shared-child-not-cycle.lwt) | — | 可适用；`==`/`!=` 正反例均有；通过。 |
| §4.2 `not`/`and`/`or` 严格布尔、短路及右侧求值 | [short-circuit-and](../tests/cases/values-operators/short-circuit-and.lwt)；[short-circuit-or](../tests/cases/values-operators/short-circuit-or.lwt)；[boolean-and-right-evaluated](../tests/cases/values-operators/boolean-and-right-evaluated.lwt)；[or-right-evaluated](../tests/cases/values-operators/or-right-evaluated.lwt) | — | [not-requires-boolean](../tests/cases/values-operators/not-requires-boolean.lwt)；[boolean-left-is-strict](../tests/cases/values-operators/boolean-left-is-strict.lwt)；[boolean-right-is-strict](../tests/cases/values-operators/boolean-right-is-strict.lwt)；[boolean-or-right-is-strict](../tests/cases/values-operators/boolean-or-right-is-strict.lwt) | 可适用；短路侧使用 `fail` 防止隐藏求值；通过。 |
| §4.3 数组零起始、类型/整数/范围检查、负索引与越界 | [array-zero-index-and-nesting](../tests/cases/arrays-records-each/array-zero-index-and-nesting.lwt) | [empty-each](../tests/cases/arrays-records-each/empty-each.lwt) | [array-negative-index](../tests/cases/arrays-records-each/array-negative-index.lwt)；[array-upper-bound](../tests/cases/arrays-records-each/array-upper-bound.lwt)；[array-noninteger-index](../tests/cases/arrays-records-each/array-noninteger-index.lwt)；[index-nonarray](../tests/cases/arrays-records-each/index-nonarray.lwt) | 可适用；访问符位置经 CLI 诊断核对；通过。 |
| §4.3 `push` 原地追加、别名可见、返回 null，参数错误 | [push-mutates-and-returns-null](../tests/cases/arrays-records-each/push-mutates-and-returns-null.lwt) | [array-alias-and-assignment-value](../tests/cases/arrays-records-each/array-alias-and-assignment-value.lwt) | [push-first-argument-type](../tests/cases/arrays-records-each/push-first-argument-type.lwt)；[push-arity](../tests/cases/builtins-text-io/push-arity.lwt) | 可适用；通过。 |
| §4.3 record 命名、空类型、字段集合精确匹配/顺序无关/声明序显示 | [record-field-declaration-order](../tests/cases/arrays-records-each/record-field-declaration-order.lwt)；[record-zero-fields](../tests/cases/arrays-records-each/record-zero-fields.lwt)；[record-fields-accept-any-values](../tests/cases/arrays-records-each/record-fields-accept-any-values.lwt) | — | [unknown-record-type](../tests/cases/arrays-records-each/unknown-record-type.lwt)；[record-construction-missing-field](../tests/cases/arrays-records-each/record-construction-missing-field.lwt)；[record-construction-extra-field](../tests/cases/arrays-records-each/record-construction-extra-field.lwt)；[record-construction-duplicate-field](../tests/cases/arrays-records-each/record-construction-duplicate-field.lwt) | 可适用；构造字段检查在求字段表达式前；[`record-validation-before-field-evaluation`](../tests/cases/arrays-records-each/record-validation-before-field-evaluation.lwt) 验证副作用未发生；通过。 |
| §4.3 字段读写、缺失字段、非 record 接收者 | [record-field-mutation-and-alias](../tests/cases/arrays-records-each/record-field-mutation-and-alias.lwt) | — | [missing-record-field](../tests/cases/arrays-records-each/missing-record-field.lwt)；[field-on-nonrecord](../tests/cases/arrays-records-each/field-on-nonrecord.lwt) | 可适用；字段可存任意 LWT 值；通过。 |
| §4.3 标量/字符串/复合值显示、转义、`emit` 与 `str` 一致 | [emit-and-str-match](../tests/cases/builtins-text-io/emit-and-str-match.lwt)；[display-control-characters](../tests/cases/builtins-text-io/display-control-characters.lwt)；[record-fields-accept-any-values](../tests/cases/arrays-records-each/record-fields-accept-any-values.lwt) | [record-zero-fields](../tests/cases/arrays-records-each/record-zero-fields.lwt) | — | 可适用；空数组、零字段 record、嵌套字符串控制字符格式均覆盖；通过。 |
| §4.3 当前递归路径检测环，非环共享对象重复展开 | [array-self-cycle-display](../tests/cases/arrays-records-each/array-self-cycle-display.lwt)；[record-self-cycle-display](../tests/cases/arrays-records-each/record-self-cycle-display.lwt)；[shared-child-not-cycle](../tests/cases/values-operators/shared-child-not-cycle.lwt) | — | — | 可适用；跨数组/record 自引用和共享引用通过。 |

### §5–§7 作用域、函数、控制流、内置函数、CLI 和错误

| 规则编号与可观察规则 | N 正常用例 | B 边界用例 | E 错误用例 | 适用性与实测 |
|---|---|---|---|---|
| §5 全局变量、函数名空间、record 名空间及变量遮蔽 | [function-and-record-name-spaces](../tests/cases/control-functions/function-and-record-name-spaces.lwt)；[builtin-name-is-not-keyword](../tests/cases/control-functions/builtin-name-is-not-keyword.lwt)；[block-shadow-and-lifetime](../tests/cases/control-functions/block-shadow-and-lifetime.lwt) | — | [function-name-cannot-replace-builtin](../tests/cases/control-functions/function-name-cannot-replace-builtin.lwt) | 可适用；名字解析按语法位置区分；通过。 |
| §5 顶层函数/record 预登记、前向使用、重复声明先于普通语句失败 | [function-forward-call](../tests/cases/control-functions/function-forward-call.lwt)；[function-and-record-name-spaces](../tests/cases/control-functions/function-and-record-name-spaces.lwt) | — | [duplicate-function-prepass-before-statements](../tests/cases/control-functions/duplicate-function-prepass-before-statements.lwt)；[duplicate-record-declaration](../tests/cases/arrays-records-each/duplicate-record-declaration.lwt)；[top-level-call-before-global-init](../tests/cases/control-functions/top-level-call-before-global-init.lwt) | 可适用；覆盖前向注册和函数在全局变量初始化前读取失败；重复声明用例前面的 `emit` 未执行；通过。 |
| §5 词法作用域、块生命周期、最近绑定赋值、变量初始化可见性 | [block-shadow-and-lifetime](../tests/cases/control-functions/block-shadow-and-lifetime.lwt)；[assignment-updates-nearest-binding](../tests/cases/control-functions/assignment-updates-nearest-binding.lwt)；[outer-visible-during-initializer](../tests/cases/control-functions/outer-visible-during-initializer.lwt) | — | [block-variable-expires](../tests/cases/control-functions/block-variable-expires.lwt)；[unbound-self-initializer](../tests/cases/control-functions/unbound-self-initializer.lwt)；[duplicate-let-before-initializer](../tests/cases/control-functions/duplicate-let-before-initializer.lwt) | 可适用；通过。 |
| §5 函数局部作用域固定父级为全局、参数绑定、无闭包 | [function-local-lifetime](../tests/cases/control-functions/function-local-lifetime.lwt) | — | [function-not-closure](../tests/cases/control-functions/function-not-closure.lwt)；[function-let-cannot-shadow-parameter-in-same-scope](../tests/cases/control-functions/function-let-cannot-shadow-parameter-in-same-scope.lwt) | 可适用；通过。 |
| §5 函数内循环控制和函数自然返回 | [function-loop-control](../tests/cases/control-functions/function-loop-control.lwt)；[return-through-while](../tests/cases/control-functions/return-through-while.lwt)；[return-through-each](../tests/cases/control-functions/return-through-each.lwt) | — | — | 可适用；函数拥有自己的循环上下文；return 穿过循环；通过。 |
| §5 正常循环结束后继续执行后继语句 | [loop-normal-completion-continues](../tests/cases/control-functions/loop-normal-completion-continues.lwt) | — | — | 可适用；通过。 |
| §5 前向调用、互递归、递归、实参数量和从左到右求值 | [function-forward-call](../tests/cases/control-functions/function-forward-call.lwt)；[mutual-recursion](../tests/cases/control-functions/mutual-recursion.lwt)；[recursive-factorial](../tests/cases/control-functions/recursive-factorial.lwt)；[argument-evaluation-order](../tests/cases/control-functions/argument-evaluation-order.lwt)；[argument-evaluation-order-distinct-effects](../tests/cases/control-functions/argument-evaluation-order-distinct-effects.lwt) | — | [function-arity](../tests/cases/control-functions/function-arity.lwt)；[function-too-many-arguments](../tests/cases/control-functions/function-too-many-arguments.lwt)；[call-arguments-left-to-right-before-arity](../tests/cases/control-functions/call-arguments-left-to-right-before-arity.lwt) | 可适用；过多/过少均验证；新案例对相反求值顺序有可区分结果；错误个数检查发生在所有实参求值之后；通过。 |
| §5 自然结束/`return;` 返回 null，表达式 return 穿过循环立即结束函数 | [implicit-return-null](../tests/cases/control-functions/implicit-return-null.lwt)；[explicit-empty-return-null](../tests/cases/control-functions/explicit-empty-return-null.lwt)；[return-from-nested-block](../tests/cases/control-functions/return-from-nested-block.lwt)；[return-through-while](../tests/cases/control-functions/return-through-while.lwt)；[return-through-each](../tests/cases/control-functions/return-through-each.lwt) | — | [return-outside-function](../tests/cases/lexer-parser/return-outside-function.lwt) | 可适用；break/continue 不拦截 return；通过。 |
| §5 when 条件严格布尔、只执行选中块，缺少 otherwise 为无操作 | [when-otherwise](../tests/cases/control-functions/when-otherwise.lwt)；[nonselected-branch-has-no-side-effect](../tests/cases/builtins-text-io/nonselected-branch-has-no-side-effect.lwt) | [when-without-otherwise](../tests/cases/control-functions/when-without-otherwise.lwt) | [when-condition-strict](../tests/cases/control-functions/when-condition-strict.lwt) | 可适用；未选分支以 `fail` 验证不求值；通过。 |
| §5 while 每轮重新求条件、块级局部、严格布尔、break 后续和 continue 条件重算 | [while-rechecks-condition](../tests/cases/control-functions/while-rechecks-condition.lwt)；[while-break](../tests/cases/control-functions/while-break.lwt)；[while-continue](../tests/cases/control-functions/while-continue.lwt)；[break-through-when-block](../tests/cases/control-functions/break-through-when-block.lwt)；[continue-through-otherwise-block](../tests/cases/control-functions/continue-through-otherwise-block.lwt)；[nested-loop-break](../tests/cases/control-functions/nested-loop-break.lwt) | — | [while-condition-strict](../tests/cases/control-functions/while-condition-strict.lwt) | 可适用；块/when 不捕获跳转，内层 while 只捕获自身控制信号；通过。 |
| §5 each 要求数组、零次数、浅快照、每轮变量/块作用域、break/continue 快照推进 | [each-snapshot-append](../tests/cases/arrays-records-each/each-snapshot-append.lwt)；[each-snapshot-replacement](../tests/cases/arrays-records-each/each-snapshot-replacement.lwt)；[each-snapshot-keeps-object-reference](../tests/cases/arrays-records-each/each-snapshot-keeps-object-reference.lwt)；[each-iteration-has-fresh-scope](../tests/cases/arrays-records-each/each-iteration-has-fresh-scope.lwt)；[each-variable-reassignment-does-not-replace-element](../tests/cases/arrays-records-each/each-variable-reassignment-does-not-replace-element.lwt)；[each-break](../tests/cases/control-functions/each-break.lwt)；[each-continue-snapshot](../tests/cases/control-functions/each-continue-snapshot.lwt)；[nested-loop-continue](../tests/cases/control-functions/nested-loop-continue.lwt) | [empty-each](../tests/cases/arrays-records-each/empty-each.lwt) | [each-requires-array](../tests/cases/arrays-records-each/each-requires-array.lwt) | 可适用；append/replacement 不改变浅快照；continue 前进到快照下一项；通过。 |
| §5 最近循环规则和函数边界：循环外或函数未进入自身循环时均为语法错误，且完整解析后才执行 | — | — | [break-outside-loop](../tests/cases/lexer-parser/break-outside-loop.lwt)；[continue-outside-loop](../tests/cases/lexer-parser/continue-outside-loop.lwt)；[break-outside-loop-in-function](../tests/cases/lexer-parser/break-outside-loop-in-function.lwt)；[continue-outside-loop-in-function](../tests/cases/lexer-parser/continue-outside-loop-in-function.lwt)；[break-no-partial-execution](../tests/cases/lexer-parser/break-no-partial-execution.lwt)；[continue-no-partial-execution](../tests/cases/lexer-parser/continue-no-partial-execution.lwt) | 可适用；位置指向关键字；函数不能借用调用者循环；前置 emit 不产生部分输出；通过。 |
| §6 调用先查函数名，再求所有实参，最后检查个数/类型；无隐式转换 | [argument-evaluation-order](../tests/cases/control-functions/argument-evaluation-order.lwt)；[argument-evaluation-order-distinct-effects](../tests/cases/control-functions/argument-evaluation-order-distinct-effects.lwt)；[unknown-function-does-not-evaluate-args](../tests/cases/builtins-text-io/unknown-function-does-not-evaluate-args.lwt) | — | [builtin-arity](../tests/cases/builtins-text-io/builtin-arity.lwt)；[builtin-type](../tests/cases/builtins-text-io/builtin-type.lwt) | 可适用；未知函数的 `fail` 实参不运行；两个不同副作用值明确区分实参顺序；通过。 |
| §6 `input()` 单行读取、LF/CRLF 剥除、末行、空行、EOF、UTF-8 与 arity | [input-lf-and-crlf](../tests/cases/builtins-text-io/input-lf-and-crlf.lwt)；[input-final-line-without-lf](../tests/cases/builtins-text-io/input-final-line-without-lf.lwt) | [input-empty-line-and-eof](../tests/cases/builtins-text-io/input-empty-line-and-eof.lwt)；[input-remaining-cr-is-preserved](../tests/cases/builtins-text-io/input-remaining-cr-is-preserved.lwt) | [input-invalid-utf8](../tests/cases/builtins-text-io/input-invalid-utf8.lwt)；[input-arity](../tests/cases/builtins-text-io/input-arity.lwt) | 可适用；OS 级 stdin read failure 不易从可移植子进程管道稳定构造，未单测；通过项见用例。 |
| §6 `args()` 返回新数组、只含 `--` 后原样参数及 arity | [args-empty](../tests/cases/builtins-text-io/args-empty.lwt)；[args-boundaries](../tests/cases/builtins-text-io/args-boundaries.lwt)；[args-returns-fresh-array](../tests/cases/builtins-text-io/args-returns-fresh-array.lwt) | [cli-double-separator-data](../tests/cases/cli-errors/cli-double-separator-data.lwt)；[cli-empty-argument-preserved](../tests/cases/cli-errors/cli-empty-argument-preserved.lwt) | [args-arity](../tests/cases/builtins-text-io/args-arity.lwt) | 可适用；覆盖空串、空格、Unicode、后续 `--` 和不含源路径；通过。 |
| §6 `read_text(path)` cwd 基准、UTF-8/BOM/换行和错误类型 | [read-text-normalizes-bom-and-newlines](../tests/cases/builtins-text-io/read-text-normalizes-bom-and-newlines.lwt) | — | [read-text-invalid-utf8](../tests/cases/builtins-text-io/read-text-invalid-utf8.lwt)；[read-text-missing-file](../tests/cases/builtins-text-io/read-text-missing-file.lwt)；[read-text-directory](../tests/cases/builtins-text-io/read-text-directory.lwt)；[read-text-type](../tests/cases/builtins-text-io/read-text-type.lwt)；[read-text-arity](../tests/cases/builtins-text-io/read-text-arity.lwt) | 可适用；权限拒绝依执行账号/OS 设置难以可移植构造，未单测；文件错误作为 RuntimeError/3 通过。 |
| §6 `len` 字符串码点/数组计数、类型和 arity | [len-unicode-codepoints](../tests/cases/builtins-text-io/len-unicode-codepoints.lwt) | — | [len-rejects-null](../tests/cases/builtins-text-io/len-rejects-null.lwt)；[builtin-arity](../tests/cases/builtins-text-io/builtin-arity.lwt) | 可适用；emoji 与组合符计数验证码点口径；通过。 |
| §6 `split` 空字段、空文本、非重叠匹配、非空 separator、类型/arity | [split-preserves-empty-fields](../tests/cases/builtins-text-io/split-preserves-empty-fields.lwt)；[split-overlap-is-nonoverlapping](../tests/cases/builtins-text-io/split-overlap-is-nonoverlapping.lwt) | — | [split-empty-separator](../tests/cases/builtins-text-io/split-empty-separator.lwt)；[split-type](../tests/cases/builtins-text-io/split-type.lwt)；[split-arity](../tests/cases/builtins-text-io/split-arity.lwt) | 可适用；首尾/连续空字段与空文本均覆盖；通过。 |
| §6 `trim` 只删除两端指定 ASCII 空白、保留内部与其他 Unicode 空白 | [trim-only-ascii-whitespace](../tests/cases/builtins-text-io/trim-only-ascii-whitespace.lwt) | — | [builtin-type](../tests/cases/builtins-text-io/builtin-type.lwt)；[trim-arity](../tests/cases/builtins-text-io/trim-arity.lwt) | 可适用；空格 TAB LF CR VT FF 和 NBSP 都覆盖；通过。 |
| §6 `to_int` 严格 `-?[0-9]+`、符号/前导零/大整数/错误 | [to-int-sign-and-leading-zero](../tests/cases/builtins-text-io/to-int-sign-and-leading-zero.lwt)；[to-int-large-decimal](../tests/cases/builtins-text-io/to-int-large-decimal.lwt) | — | [to-int-plus-rejected](../tests/cases/builtins-text-io/to-int-plus-rejected.lwt)；[to-int-whitespace-rejected](../tests/cases/builtins-text-io/to-int-whitespace-rejected.lwt)；[to-int-empty-rejected](../tests/cases/builtins-text-io/to-int-empty-rejected.lwt)；[to-int-type](../tests/cases/builtins-text-io/to-int-type.lwt)；[to-int-arity](../tests/cases/builtins-text-io/to-int-arity.lwt) | 可适用；6000 位输入验证宿主整数转换限制处理；通过。 |
| §6 `str(value)` 与 §4.3 显示完全一致、接受任意值 | [emit-and-str-match](../tests/cases/builtins-text-io/emit-and-str-match.lwt)；[display-control-characters](../tests/cases/builtins-text-io/display-control-characters.lwt) | [array-self-cycle-display](../tests/cases/arrays-records-each/array-self-cycle-display.lwt) | [str-arity](../tests/cases/builtins-text-io/str-arity.lwt) | 可适用；字符串输入原样规则与嵌套复合显示分别验证；通过。 |
| §6 `fail(message)` 运行时错误、参数约束与单行 CR/LF 诊断 | [fail-escapes-lines-and-keeps-prior-output](../tests/cases/builtins-text-io/fail-escapes-lines-and-keeps-prior-output.lwt) | — | [fail-requires-string](../tests/cases/builtins-text-io/fail-requires-string.lwt)；[fail-arity](../tests/cases/builtins-text-io/fail-arity.lwt) | 可适用；先前 stdout 保留；消息内 LF/CR 被转义；通过。 |
| §6 `emit` 恰好输出显示值和 LF；成功无状态文本、诊断不进 stdout | [emit-and-str-match](../tests/cases/builtins-text-io/emit-and-str-match.lwt)；[integrated-input-text-and-args](../tests/cases/integrated/integrated-input-text-and-args.lwt) | [empty-program](../tests/cases/lexer-parser/empty-program.lwt) | [integrated-runtime-failure-preserves-stdout](../tests/cases/integrated/integrated-runtime-failure-preserves-stdout.lwt) | 可适用；stdout/stderr 分流和运行时错误前的已输出内容均精确比较；通过。 |
| §6 CLI 参数分隔、源路径、缺失路径和程序参数边界 | [cli-empty-argument-preserved](../tests/cases/cli-errors/cli-empty-argument-preserved.lwt)；[cli-double-separator-data](../tests/cases/cli-errors/cli-double-separator-data.lwt) | [cli-bare-separator](../tests/cases/cli-errors/cli-bare-separator.lwt) | [cli-no-arguments](../tests/cases/cli-errors/cli-no-arguments.lwt)；[cli-args-require-separator](../tests/cases/cli-errors/cli-args-require-separator.lwt)；[cli-missing-source-file](../tests/cases/cli-errors/cli-missing-source-file.lwt)；[cli-source-is-directory](../tests/cases/cli-errors/cli-source-is-directory.lwt) | 可适用；CLI override 用例仅计 CLI 行为；通过。 |
| §7 成功/词法或语法/runtime/CLI 或源文件错误退出码 0/2/3/4 | [empty-program](../tests/cases/lexer-parser/empty-program.lwt) | [syntax-eof-location](../tests/cases/cli-errors/syntax-eof-location.lwt) | [lex-location-invalid-character](../tests/cases/cli-errors/lex-location-invalid-character.lwt)；[runtime-location-operator](../tests/cases/cli-errors/runtime-location-operator.lwt)；[invalid-utf8-source](../tests/cases/cli-errors/invalid-utf8-source.lwt)；[cli-no-arguments](../tests/cases/cli-errors/cli-no-arguments.lwt) | 可适用；四种退出码均由 CLI 端到端实测；通过。 |
| §7 诊断路径/行列、EOF、错误触发位置、首个未处理运行时错误、无 traceback | [diagnostic-path-keeps-cli-argument](../tests/cases/cli-errors/diagnostic-path-keeps-cli-argument.lwt)；[unicode-codepoint-error-column](../tests/cases/lexer-parser/unicode-codepoint-error-column.lwt)；[runtime-location-accessor](../tests/cases/cli-errors/runtime-location-accessor.lwt) | [syntax-eof-location](../tests/cases/cli-errors/syntax-eof-location.lwt)；[deep-nesting-is-syntax-error](../tests/cases/cli-errors/deep-nesting-is-syntax-error.lwt)（S58：300 层括号超出宿主栈时报位置化 SyntaxError、退出 2，不泄露 traceback） | [integrated-runtime-failure-preserves-stdout](../tests/cases/integrated/integrated-runtime-failure-preserves-stdout.lwt) | 可适用；S8 历史运行的 194 项完整 stderr 均无意外 traceback；S26 保留未捕获行为并增加第 10 节恢复覆盖，实测见 §4.5。 |
| §7 禁止 Python `eval`/`exec` 执行 LWT；实现约束而非语言语义 | — | — | — | 运行结果不可观察，矩阵不伪造黑盒覆盖；通过源码审查约束验证（runner 不导入 LWT 前端/运行时作为被测路径）。 |

### §8 规范性示例与设计决策（S52 逐项打勾）

> 课程第 8 章任务 2 要求“测试名与功能清单一一对应——逐项打勾，缺一项就不算完整覆盖”。本节按 §8.1–§8.8 逐条给出规范示例、预期行为与真实用例；§8.6 是设计取舍，没有可执行语义，如实标为“间接支撑”，不伪造用例。

| 规范条款 | 规范示例要点 | 预期行为 | 真实用例（直接/间接） | CLI 实测 |
|---|---|---|---|---|
| §8.1 | 变量、分支、循环与函数 | 按 §5/§6 语义执行，退出 0 | `integrated-control-and-record`（直接） | 是（404 项内） |
| §8.2 | 结构、数组和浅快照 | 别名与快照语义；`9` / `[9]`，退出 0 | `array-alias-and-assignment-value`（直接） | 是 |
| §8.3 | 输入输出、参数和文件 | `input()`/`args()`/`read_text()` 的进程级语义，退出 0 | `integrated-input-text-and-args`（直接） | 是 |
| §8.4 | 错误类别 | 五类错误与退出码；Error 五字段 | `recover-error-fields-display`（直接） | 是 |
| §8.5 | 循环控制 | `break`/`continue` 跨块与快照 | `each-break`（直接） | 是 |
| §8.6 | 与既有草案的差异和取舍 | **设计决策，无可执行语义** | 间接：由 §8.7/§8.8 与 §4.4 的用例支撑 | 不适用 |
| §8.7 | 映射（S42） | 键类型、别名、重复键错误 | `dict-alias-mutation`（直接） | 是 |
| §8.8 | throw 与 finally（S42） | finally 分类、控制流与覆盖 | `finally-category-dispatch`（直接） | 是 |

### §9 静态函数库模块

| 规则与用例 | 覆盖目的 | 结果 |
|---|---|---|
| [module-simple-alias-call](../tests/cases/modules/simple-alias-call.lwt)；[module-multi-level-relative-import](../tests/cases/modules/multi-level-relative-import.lwt)；[module-dot-dot-module-path](../tests/cases/modules/dot-dot-module-path.lwt)；[module-unicode-space-module-path](../tests/cases/modules/unicode-space-module-path.lwt)；[module-directory-dependency](../tests/cases/modules/directory-dependency.lwt)；[module-missing-dependency-no-partial-output](../tests/cases/modules/missing-dependency-no-partial-output.lwt) | 单文件和多层限定调用；路径相对 importer、`..`/Unicode/空格；目录和缺失依赖；失败前不执行入口输出 | 6 项 CLI 黑盒；路径错误精确比较退出码/stdout/stderr。 |
| [module-direct-cycle](../tests/cases/modules/direct-cycle.lwt)；[module-indirect-cycle](../tests/cases/modules/indirect-cycle.lwt)；[module-entry-self-cycle](../tests/cases/modules/entry-self-cycle.lwt)；[module-duplicate-alias](../tests/cases/modules/duplicate-alias.lwt)；[module-import-after-top-level-item](../tests/cases/modules/import-after-top-level-item.lwt)；[module-import-in-function](../tests/cases/modules/import-in-function.lwt)；[module-import-reserved-identifier](../tests/cases/modules/import-reserved-identifier.lwt) | 循环路径、入口回边、别名重复、导入位置约束、仅顶层导入和新增保留字 | 7 项 CLI 黑盒；循环为 ImportError/4，其余语法错误为 SyntaxError/2。 |
| [module-top-level-let](../tests/cases/modules/module-top-level-let.lwt)；[module-top-level-record](../tests/cases/modules/module-top-level-record.lwt)；[module-top-level-emit](../tests/cases/modules/module-top-level-emit.lwt)；[module-module-lexer-source-location](../tests/cases/modules/module-lexer-source-location.lwt)；[module-module-parser-source-location](../tests/cases/modules/module-parser-source-location.lwt)；[module-runtime-source-location](../tests/cases/modules/module-runtime-source-location.lwt) | 模块只含 import/fn；词法、语法、运行时诊断保留实际模块来源路径 | 6 项 CLI 黑盒；错误位置与退出码精确匹配。 |
| [module-same-name-namespaces](../tests/cases/modules/same-name-namespaces.lwt)；[module-forward-recursion](../tests/cases/modules/forward-recursion.lwt)；[module-unqualified-import-is-not-visible](../tests/cases/modules/unqualified-import-is-not-visible.lwt)；[module-undefined-alias-link-error](../tests/cases/modules/undefined-alias-link-error.lwt)；[module-undefined-member-link-error](../tests/cases/modules/undefined-member-link-error.lwt)；[module-alias-is-not-value](../tests/cases/modules/module-alias-is-not-value.lwt)；[module-call-result-not-callable](../tests/cases/modules/module-call-result-not-callable.lwt)；[module-cannot-call-main-function](../tests/cases/modules/module-cannot-call-main-function.lwt)；[module-cannot-read-main-global](../tests/cases/modules/module-cannot-read-main-global.lwt) | 独立命名空间、前向调用/递归、别名/成员解析、调用结果不可继续调用和非闭包边界 | 9 项 CLI 黑盒；链接失败在入口执行前报告，运行时命名错误使用 RuntimeError/3。 |
| [module-array-record-aliasing](../tests/cases/modules/array-record-aliasing.lwt)；[module-process-io](../tests/cases/modules/module-process-io.lwt) | 数组和 record 引用参数；模块中的 `args()`/`input()`/`read_text()` 仍使用进程级语义 | 2 项 CLI 黑盒；`read_text` 仍以进程 cwd 为基准。另有定向临时目录测试覆盖绝对路径、非法 UTF-8、同一规范文件多 alias。 |

#### §9 小节级映射（S52）

| 规范条款 | 覆盖目标 | 真实用例（直接） |
|---|---|---|
| §9.1 | 声明与语法限制：模块只含 import/fn、导入仅顶层 | `module-import-after-top-level-item` |
| §9.2 | 路径与模块图：相对 importer、`..`、Unicode/空格、目录依赖 | `module-directory-dependency` |
| §9.3 | 独立命名空间与调用：别名、前向递归、不可见性 | `module-same-name-namespaces` |
| §9.4 | 来源路径与错误：词法/语法/运行时的模块来源 | `module-runtime-source-location` |
| §9.5 | 规范性示例与实现约束：失败前不产生入口输出 | `module-missing-dependency-no-partial-output` |

### §10 运行时错误恢复

| 规则与用例 | 覆盖目的 | 实测范围 |
|---|---|---|
| [attempt-comments-between-blocks](../tests/cases/error-recovery/attempt-comments-between-blocks.lwt)；[attempt-empty-blocks](../tests/cases/error-recovery/attempt-empty-blocks.lwt)；[attempt-missing-recover](../tests/cases/error-recovery/attempt-missing-recover.lwt)；[attempt-normal-flow](../tests/cases/error-recovery/attempt-normal-flow.lwt)；[attempt-requires-blocks](../tests/cases/error-recovery/attempt-requires-blocks.lwt)；[attempt-semicolon-rejected](../tests/cases/error-recovery/attempt-semicolon-rejected.lwt)；[recover-standalone-rejected](../tests/cases/error-recovery/recover-standalone-rejected.lwt)；[recover-parameter-required](../tests/cases/error-recovery/recover-parameter-required.lwt)；[recover-parameter-one-only](../tests/cases/error-recovery/recover-parameter-one-only.lwt)；[attempt-reserved-variable](../tests/cases/error-recovery/attempt-reserved-variable.lwt)；[attempt-reserved-module-alias](../tests/cases/error-recovery/attempt-reserved-module-alias.lwt)；[recover-reserved-function](../tests/cases/error-recovery/recover-reserved-function.lwt) | 关键字保留、注释、块、参数数目、分号边界、缺少/孤立 recover、无错路径 | 12 项 CLI 黑盒；语法错误位置和首错诊断精确比较。 |
| [recover-array-bounds](../tests/cases/error-recovery/recover-array-bounds.lwt)；[recover-division-by-zero](../tests/cases/error-recovery/recover-division-by-zero.lwt)；[recover-type-error](../tests/cases/error-recovery/recover-type-error.lwt)；[recover-undefined-variable](../tests/cases/error-recovery/recover-undefined-variable.lwt)；[recover-error-display-unicode](../tests/cases/error-recovery/recover-error-display-unicode.lwt)；[recover-error-fields-display](../tests/cases/error-recovery/recover-error-fields-display.lwt)；[recover-error-identity](../tests/cases/error-recovery/recover-error-identity.lwt)；[recover-error-index-type](../tests/cases/error-recovery/recover-error-index-type.lwt)；[recover-error-len-type](../tests/cases/error-recovery/recover-error-len-type.lwt)；[recover-error-not-record-type](../tests/cases/error-recovery/recover-error-not-record-type.lwt)；[recover-readonly-error-fields](../tests/cases/error-recovery/recover-readonly-error-fields.lwt)；[recover-unknown-error-field](../tests/cases/error-recovery/recover-unknown-error-field.lwt) | 代表性 RuntimeError、Error 五字段、稳定显示/Unicode 转义、身份相等、只读字段、未知字段与不匹配类型 | 12 项 CLI 黑盒；包括成功捕获和严格类型/字段错误结果。 |
| [recover-each-break](../tests/cases/error-recovery/recover-each-break.lwt)；[recover-each-continue](../tests/cases/error-recovery/recover-each-continue.lwt)；[recover-handler-error-not-self-caught](../tests/cases/error-recovery/recover-handler-error-not-self-caught.lwt)；[recover-handler-error-outer](../tests/cases/error-recovery/recover-handler-error-outer.lwt)；[recover-import-error-not-caught](../tests/cases/error-recovery/recover-import-error-not-caught.lwt)；[recover-lex-error-not-caught](../tests/cases/error-recovery/recover-lex-error-not-caught.lwt)；[recover-module-chain-source](../tests/cases/error-recovery/recover-module-chain-source.lwt)；[recover-nearest-handler](../tests/cases/error-recovery/recover-nearest-handler.lwt)；[recover-preserves-side-effects](../tests/cases/error-recovery/recover-preserves-side-effects.lwt)；[recover-return](../tests/cases/error-recovery/recover-return.lwt)；[recover-syntax-error-not-caught](../tests/cases/error-recovery/recover-syntax-error-not-caught.lwt)；[recover-unhandled-runtime-keeps-output](../tests/cases/error-recovery/recover-unhandled-runtime-keeps-output.lwt)；[recover-user-function](../tests/cases/error-recovery/recover-user-function.lwt)；[recover-variable-scope](../tests/cases/error-recovery/recover-variable-scope.lwt)；[recover-while-break](../tests/cases/error-recovery/recover-while-break.lwt)；[recover-while-continue](../tests/cases/error-recovery/recover-while-continue.lwt) | 最近动态 handler、嵌套处理、函数/模块传播、静态预检边界、return/break/continue、作用域、输出和修改副作用 | 16 项 CLI 黑盒；错误码、完整 stdout/stderr 和模块来源位置端到端比较。 |

#### §10 小节级映射（S52）

| 规范条款 | 覆盖目标 | 真实用例（直接） |
|---|---|---|
| §10.1 | 语法与捕获边界：attempt/recover 块、参数与保留字 | `attempt-normal-flow` |
| §10.2 | 控制流、作用域与副作用：return/break/continue、最近 handler | `recover-return` |
| §10.3 | Error 值：五字段、身份相等、只读字段 | `recover-error-identity` |
| §10.4 | 规范性示例：除零、越界、类型错误、未定义变量 | `recover-type-error` |
| §10.5 | 设计边界：语法/词法/导入错误不被捕获 | `recover-syntax-error-not-caught` |

### §11 确定性并发（S43）

> 本节为 S43 增量。`VALID_SPEC_REFS` 在 WP0 先行注册 `11` 与 `11.1`–`11.9`（未知引用如 `12` 仍报配置错误，见 `tests/test_runner.py` 的 `test_concurrency_spec_sections_11_and_11_x_are_valid_references` 与 `test_unknown_spec_section_12_is_rejected`）。下表 45 项为 WP3 落地的 `tests/cases/concurrency/` 真实用例；每条 `.lwt` 均配同名 `.json`，`spec_refs` 指向本节条款，`tags` 含 `concurrency`。所有用例在默认 `fifo` 策略下输出确定，expected 由公开 CLI 实测并逐条断言语义后记录。

| 规范条款 | 覆盖目标 | 用例（真实链接） |
|---|---|---|
| §11.2 语法 | `spawn` 前缀形式、无参/多参、嵌套 | [spawn-join-return](../tests/cases/concurrency/spawn-join-return.lwt)、[spawn-no-args](../tests/cases/concurrency/spawn-no-args.lwt)、[spawn-multi-args](../tests/cases/concurrency/spawn-multi-args.lwt)、[spawn-nested](../tests/cases/concurrency/spawn-nested.lwt)、[spawn-chain-depth](../tests/cases/concurrency/spawn-chain-depth.lwt)（S58：40 层任务链）、[spawn-no-switch](../tests/cases/concurrency/spawn-no-switch.lwt)、[join-self-error](../tests/cases/concurrency/join-self-error.lwt)、[join-non-task-error](../tests/cases/concurrency/join-non-task-error.lwt) |
| §11.3 任务与调度点 | Task 值、五个调度点、`input()` 拒绝、共享引用 | [spawn-join-null](../tests/cases/concurrency/spawn-join-null.lwt)、[yield-two-alternate](../tests/cases/concurrency/yield-two-alternate.lwt)、[yield-single-noop](../tests/cases/concurrency/yield-single-noop.lwt)、[yield-in-function](../tests/cases/concurrency/yield-in-function.lwt)、[shared-global](../tests/cases/concurrency/shared-global.lwt)、[shared-array-ref](../tests/cases/concurrency/shared-array-ref.lwt)、[shared-record-ref](../tests/cases/concurrency/shared-record-ref.lwt)、[each-snapshot](../tests/cases/concurrency/each-snapshot.lwt)、[task-input-rejected](../tests/cases/concurrency/task-input-rejected.lwt)、[task-display](../tests/cases/concurrency/task-display.lwt)、[task-identity-equality](../tests/cases/concurrency/task-identity-equality.lwt) |
| §11.4 策略与轨迹 | fifo 队列顺序、丢更新见证 | [fifo-order](../tests/cases/concurrency/fifo-order.lwt)、[yield-three-tasks](../tests/cases/concurrency/yield-three-tasks.lwt)、[lost-update-fifo](../tests/cases/concurrency/lost-update-fifo.lwt) |
| §11.5 通道 | 无界 FIFO、阻塞 receive、close 幂等、类型错误 | [channel-fifo](../tests/cases/concurrency/channel-fifo.lwt)、[channel-block-receive](../tests/cases/concurrency/channel-block-receive.lwt)、[channel-close-drain](../tests/cases/concurrency/channel-close-drain.lwt)、[channel-closed-empty-null](../tests/cases/concurrency/channel-closed-empty-null.lwt)、[channel-send-closed-error](../tests/cases/concurrency/channel-send-closed-error.lwt)、[channel-multi-producer](../tests/cases/concurrency/channel-multi-producer.lwt)、[many-blocked-receivers](../tests/cases/concurrency/many-blocked-receivers.lwt)（S58：24 个任务同时阻塞，存活任务数无固定上限）、[channel-receive-type-error](../tests/cases/concurrency/channel-receive-type-error.lwt)、[channel-close-idempotent](../tests/cases/concurrency/channel-close-idempotent.lwt)、[channel-value-any](../tests/cases/concurrency/channel-value-any.lwt)、[channel-task-display](../tests/cases/concurrency/channel-task-display.lwt) |
| §11.6 错误与死锁 | 原位置重抛、收尾抛出、三类死锁、attempt 捕获 | [join-reraises-location](../tests/cases/concurrency/join-reraises-location.lwt)、[attempt-catches-task-error](../tests/cases/concurrency/attempt-catches-task-error.lwt)、[unjoined-task-error](../tests/cases/concurrency/unjoined-task-error.lwt)、[join-twice](../tests/cases/concurrency/join-twice.lwt)、[throw-in-task](../tests/cases/concurrency/throw-in-task.lwt)、[task-error-preserves-identity](../tests/cases/concurrency/task-error-preserves-identity.lwt)、[deadlock-double-receive](../tests/cases/concurrency/deadlock-double-receive.lwt)、[deadlock-join-cycle](../tests/cases/concurrency/deadlock-join-cycle.lwt)、[deadlock-mixed](../tests/cases/concurrency/deadlock-mixed.lwt) |
| §11.7 收尾 | 按编号 drain、join 保留输出、后代覆盖 | [drain-order](../tests/cases/concurrency/drain-order.lwt)、[join-preserves-output](../tests/cases/concurrency/join-preserves-output.lwt) |
| §11.8 工具关系 | `--check` 诊断、`--profile` 执行前拒绝 | [profile-rejects-spawn](../tests/cases/concurrency/profile-rejects-spawn.lwt)、[check-spawn-undefined](../tests/cases/concurrency/check-spawn-undefined.lwt) |

#### §11 小节级映射（S52）

| 规范条款 | 覆盖目标 | 真实用例（直接/间接） |
|---|---|---|
| §11.1 | 范围与边界：Task 值、input() 拒绝、join 自身/非任务错误 | `spawn-no-args`（直接） |
| §11.9 | 兼容性与设计取舍：**设计决策，无可执行语义** | 间接：由 §11.2–§11.8 的 46 项并发用例支撑 |

## 4. 本次实测摘要、未覆盖边界和 CI

### 4.1 历史 S8 实测快照（2026-10-07）

| 类别目录 | 用例数 | 实测 |
|---|---:|---|
| `lexer-parser` | 42 | Python 3.11.16、3.13.7 各 42 通过 |
| `values-operators` | 31 | Python 3.11.16、3.13.7 各 31 通过 |
| `control-functions` | 30 | Python 3.11.16、3.13.7 各 30 通过 |
| `arrays-records-each` | 32 | Python 3.11.16、3.13.7 各 32 通过 |
| `builtins-text-io` | 43 | Python 3.11.16、3.13.7 各 43 通过 |
| `cli-errors` | 13 | Python 3.11.16、3.13.7 各 13 通过 |
| `integrated` | 3 | Python 3.11.16、3.13.7 各 3 通过 |
| **合计** | **194** | **每个版本均 194 通过，0 失败** |

本表和本段是 S8 在 2026-10-07 留存的历史结果：`python tools/run_tests.py` 在 Windows Python 3.11.16 和 3.13.7 各通过 194/194。彼时 194 项中 189 项经公开 CLI 执行配对 LWT 源文件，5 项使用 `cli_args_override` 专测 CLI 输入形式且不执行配对源码。不得将此历史结果改写为 S23 的 195 项结果。S8 的运行时错误回归 [`runtime-location-operator`](../tests/cases/cli-errors/runtime-location-operator.lwt) 和词法错误回归 [`lex-location-invalid-character`](../tests/cases/cli-errors/lex-location-invalid-character.lwt) 都比较完整退出码/stdout/stderr，而不是只匹配消息片段。

### 4.2 S23 阶段本地实测快照（2026-10-28）

本节单独保留 S23 阶段更新覆盖集后的实测结果，不覆盖或替代上面的 S8 历史快照，也不代表 S24 当前用例数。Windows 11 build 26200、CPython 3.13.7 下，`python tools/run_tests.py` 实际通过 195/195，0 失败；类别分别为 `lexer-parser` 42、`values-operators` 31、`control-functions` 31、`arrays-records-each` 32、`builtins-text-io` 43、`cli-errors` 13、`integrated` 3。总计 195 对同名 `.lwt`/JSON 文件，其中 190 个配对 LWT 源程序由公开 CLI 执行，5 个使用 `cli_args_override` 检查 CLI argv。`python tools/check_project_integrity.py` 实际输出 `cases=195; matrix_links=290; referenced_cases=195`。该结果只证明 S23 本次环境实测，不代表 Python 3.11.16、Python 3.10、Linux 或远端 Actions 也运行了 195 项。

### 4.3 S24 阶段本地实测快照

Windows 11 build 26200、CPython 3.13.7 下，S24 阶段集合为 217 项：`lexer-parser` 52、`values-operators` 31、`control-functions` 43、`arrays-records-each` 32、`builtins-text-io` 43、`cli-errors` 13、`integrated` 3。212 项由公开 CLI 执行配对 LWT 源程序，另 5 项为 CLI argv override。该值是 S24 的历史快照，不覆盖后续扩展；S23 的 195/195 仍保留在 §4.2。

### 4.4 S25 阶段实测快照

Windows CPython 3.13.7 的 S25 集合共 247 项：`arrays-records-each` 32、`builtins-text-io` 43、`cli-errors` 13、`control-functions` 43、`integrated` 3、`lexer-parser` 52、`modules` 30、`values-operators` 31。242 项执行配对 `.lwt` 程序，另 5 项为 CLI argv override。完整命令输出、实际完整性链接数与 unittest 数见 [S25 阶段报告](s25-modules.md)；该本地结果不代表 Python 3.10、Linux 或远端 Actions 已运行。

### 4.5 S26 当前本地实测

Windows CPython 3.13.7 的 S26 集合共 287 项：`arrays-records-each` 32、`builtins-text-io` 43、`cli-errors` 13、`control-functions` 43、`error-recovery` 40、`integrated` 3、`lexer-parser` 52、`modules` 30、`values-operators` 31。282 项执行配对 `.lwt` 程序，另 5 项为 CLI argv override。完整性链接数为 384；详细命令、测试结果、保护文件核对及环境限制见 [S26 阶段报告](s26-runtime-recovery.md)。该结果不代表 Python 3.10、Linux 或远端 Actions 已运行。S42 在本集合上新增 `dict-maps` 43 项、在 `error-recovery` 类别新增 24 项 throw/finally 用例（见 4.5.1），使语言黑盒总数为 354 项，其余类别零回归。

### 4.5.1 S42 新增覆盖（dict 映射 / throw / finally）

S42 新增 `dict-maps` 类别 43 项，覆盖映射字面量与插入序显示、整数/字符串键区分、内置 `keys`/`values`/`items`/`has`/`get`/`put`/`delete` 与 `len` 扩展、下标读写追加/更新、别名共享、身份相等、`<cycle>` 显示，以及重复键、非法键类型、缺键读取、非映射首参等错误路径。代表性正常用例见 [dict-literal-display-order](../tests/cases/dict-maps/dict-literal-display-order.lwt)、[dict-items-order](../tests/cases/dict-maps/dict-items-order.lwt)、[dict-put-update-keeps-position](../tests/cases/dict-maps/dict-put-update-keeps-position.lwt)、[dict-cycle-display](../tests/cases/dict-maps/dict-cycle-display.lwt)；边界用例见 [dict-key-int-str-distinct](../tests/cases/dict-maps/dict-key-int-str-distinct.lwt)、[dict-identity-not-equal](../tests/cases/dict-maps/dict-identity-not-equal.lwt)；错误用例见 [dict-duplicate-key-literal](../tests/cases/dict-maps/dict-duplicate-key-literal.lwt)、[dict-bad-key-bool](../tests/cases/dict-maps/dict-bad-key-bool.lwt)、[dict-missing-key-read](../tests/cases/dict-maps/dict-missing-key-read.lwt)、[dict-keys-non-dict](../tests/cases/dict-maps/dict-keys-non-dict.lwt)。

`throw`/`finally` 的 N/B/E 用例共 **24 项**已实际加入既有 `error-recovery` 类别（由原 40 项增至 64 项），与 S26 恢复用例同属一类；规则映射见规范 §10.6。覆盖子集：正常路径（throw 字符串被 recover、throw Error 原样重抛、函数内 throw 向上传播、单 handler 内按 category 分派、body 正常/空块/嵌套 attempt 的 finally、handler 输出后 finally、finally 覆盖 handler/body 的 `return`、`return` 穿透时 finally 先执行、`break`/`continue` 穿透、finally 内 `continue` 覆盖挂起 `break`、finally 抛错覆盖挂起错误、旧 attempt 无 finally 语义不变）；边界路径（`error()` 的 source/line/column 字段、嵌套 attempt 内层已处理）；错误路径（未捕获 throw 字符串/Error 类别诊断、`throw` 非字符串非 Error、finally 中不可见 `problem`、handler 抛错由外层捕获）。代表性用例见 [throw-string-recovered](../tests/cases/error-recovery/throw-string-recovered.lwt)、[finally-overrides-handler-return](../tests/cases/error-recovery/finally-overrides-handler-return.lwt)、[finally-break-passes](../tests/cases/error-recovery/finally-break-passes.lwt)、[finally-error-overrides-pending](../tests/cases/error-recovery/finally-error-overrides-pending.lwt)、[uncaught-throw-string](../tests/cases/error-recovery/uncaught-throw-string.lwt)、[finally-cannot-see-problem](../tests/cases/error-recovery/finally-cannot-see-problem.lwt)。每个 `.lwt` 均配同名 `.json`，expected 由公开 CLI 实测并逐条断言语义后记录，`spec_refs` 指向 `10.6`。静态诊断 `STC042`/`STC043` 的工具用例在 `tests/test_static_checker.py`，不计入语言黑盒基数。S42 收口另修正 `error(category, message)` 内置：当其 `SourceLocation` 未携带路径时回退到 `runtime.source_path`，使 Error 的 `source` 字段符合规范 §6/§10.6「取调用点」，见 [throw-error-builtin-source-fields](../tests/cases/error-recovery/throw-error-builtin-source-fields.lwt)。S42 未运行 Python 3.10、Linux 或远端 Actions，相关结论为未验证。

### 4.5.2 S43 新增覆盖（确定性并发）

S43（确定性并发）新增 **46 项** `concurrency` 黑盒（含任务书一键命令引用的 `race-lost-update`），使语言黑盒总数由 354 增至 **400 项**（S43 当时）（`error-recovery` 64、`dict-maps` 43 等既有类别零回归）。46 项按八组分布：spawn/join 基础、调度与 yield、共享状态、通道、错误、死锁、显示/相等、工具边界；每条 `spec_refs` 用 `11.1`–`11.9`，`tags` 含 `concurrency`。expected 由公开 CLI 在默认 `fifo` 策略下实测并逐条断言语义后记录，工具边界用例（profile 拒绝、`--check` 诊断）用 `cli_args_override`。`python tools/check_project_integrity.py` 实测 `cases=400; matrix_links=445; referenced_cases=348`；`python tools/run_concurrency_determinism.py --repeat 10` 对 46 项各重复 10 次并逐字节比对 stdout/stderr/退出码，结果见 `reports/s42-determinism.json`。全量黑盒 400 项实测结果见 S43 阶段报告（`docs/s42-deterministic-concurrency.md`，WP8 收口时交付）。该结果不代表 Python 3.10、Linux 或远端 Actions 已运行。

### 4.5.3 S44 覆盖矩阵闭环（补齐 52 个未链接用例）

> S44 优化不改变任何黑盒语义，但要求覆盖矩阵每个已发现用例都有明确归属：此前 §4.5.1/§4.5.2 以"代表性用例"列举 S42/S43 新增覆盖，留下 52 个未链接用例（`dict-maps` 33、`error-recovery` 17、`concurrency` 2）。这些都不是纯 CLI 契约用例，故**逐项补链接而非豁免**。`python tools/check_project_integrity.py --require-all-referenced` 现要求 `unreferenced=0`（或显式 `exempt=N`），本段使 `referenced_cases=400/400`。

#### dict-maps（33 项：S42 映射语义的逐项补全）

[dict-alias-mutation](../tests/cases/dict-maps/dict-alias-mutation.lwt)、[dict-bad-key-null](../tests/cases/dict-maps/dict-bad-key-null.lwt)、[dict-delete-missing](../tests/cases/dict-maps/dict-delete-missing.lwt)、[dict-delete-present](../tests/cases/dict-maps/dict-delete-present.lwt)
[dict-duplicate-int-key](../tests/cases/dict-maps/dict-duplicate-int-key.lwt)、[dict-each-keys](../tests/cases/dict-maps/dict-each-keys.lwt)、[dict-empty-display](../tests/cases/dict-maps/dict-empty-display.lwt)、[dict-get-default-expression](../tests/cases/dict-maps/dict-get-default-expression.lwt)
[dict-get-missing-default](../tests/cases/dict-maps/dict-get-missing-default.lwt)、[dict-get-present](../tests/cases/dict-maps/dict-get-present.lwt)、[dict-has-false](../tests/cases/dict-maps/dict-has-false.lwt)、[dict-has-non-dict](../tests/cases/dict-maps/dict-has-non-dict.lwt)
[dict-has-true](../tests/cases/dict-maps/dict-has-true.lwt)、[dict-identity-equal](../tests/cases/dict-maps/dict-identity-equal.lwt)、[dict-index-assign-new](../tests/cases/dict-maps/dict-index-assign-new.lwt)、[dict-index-assign-update](../tests/cases/dict-maps/dict-index-assign-update.lwt)
[dict-index-bad-key-type](../tests/cases/dict-maps/dict-index-bad-key-type.lwt)、[dict-int-key-index](../tests/cases/dict-maps/dict-int-key-index.lwt)、[dict-key-expression-order](../tests/cases/dict-maps/dict-key-expression-order.lwt)、[dict-keys-empty](../tests/cases/dict-maps/dict-keys-empty.lwt)
[dict-keys-order](../tests/cases/dict-maps/dict-keys-order.lwt)、[dict-len](../tests/cases/dict-maps/dict-len.lwt)、[dict-len-empty](../tests/cases/dict-maps/dict-len-empty.lwt)、[dict-len-non-dict-unchanged](../tests/cases/dict-maps/dict-len-non-dict-unchanged.lwt)
[dict-mixed-key-literals](../tests/cases/dict-maps/dict-mixed-key-literals.lwt)、[dict-neq-identity](../tests/cases/dict-maps/dict-neq-identity.lwt)、[dict-nested-display](../tests/cases/dict-maps/dict-nested-display.lwt)、[dict-put-new-append](../tests/cases/dict-maps/dict-put-new-append.lwt)
[dict-put-returns-null](../tests/cases/dict-maps/dict-put-returns-null.lwt)、[dict-string-key-index](../tests/cases/dict-maps/dict-string-key-index.lwt)、[dict-value-any-type](../tests/cases/dict-maps/dict-value-any-type.lwt)、[dict-values-non-dict](../tests/cases/dict-maps/dict-values-non-dict.lwt)
[dict-values-order](../tests/cases/dict-maps/dict-values-order.lwt)

#### error-recovery（17 项：S42 throw/finally 与 S26 恢复的逐项补全）

[finally-category-dispatch](../tests/cases/error-recovery/finally-category-dispatch.lwt)、[finally-continue-passes](../tests/cases/error-recovery/finally-continue-passes.lwt)、[finally-handler-emits-then-fin](../tests/cases/error-recovery/finally-handler-emits-then-fin.lwt)、[finally-nested-once](../tests/cases/error-recovery/finally-nested-once.lwt)
[finally-on-empty-blocks](../tests/cases/error-recovery/finally-on-empty-blocks.lwt)、[finally-on-normal-flow](../tests/cases/error-recovery/finally-on-normal-flow.lwt)、[finally-override-break](../tests/cases/error-recovery/finally-override-break.lwt)、[finally-overrides-body-return](../tests/cases/error-recovery/finally-overrides-body-return.lwt)
[finally-return-in-body-runs-first](../tests/cases/error-recovery/finally-return-in-body-runs-first.lwt)、[handler-error-caught-by-outer](../tests/cases/error-recovery/handler-error-caught-by-outer.lwt)、[legacy-attempt-unchanged](../tests/cases/error-recovery/legacy-attempt-unchanged.lwt)、[nested-attempt-inner-handled](../tests/cases/error-recovery/nested-attempt-inner-handled.lwt)
[throw-error-rethrow](../tests/cases/error-recovery/throw-error-rethrow.lwt)、[throw-in-function-propagates](../tests/cases/error-recovery/throw-in-function-propagates.lwt)、[throw-non-string-non-error](../tests/cases/error-recovery/throw-non-string-non-error.lwt)、[throw-null-is-error](../tests/cases/error-recovery/throw-null-is-error.lwt)
[uncaught-throw-error-category](../tests/cases/error-recovery/uncaught-throw-error-category.lwt)

#### concurrency（2 项：S43 通道显示与一键命令用例）

[channel-display-array](../tests/cases/concurrency/channel-display-array.lwt)、[race-lost-update](../tests/cases/concurrency/race-lost-update.lwt)

### 4.6 明确未覆盖或不属于本阶段

- `input()` 底层流读取失败：普通子进程管道难以跨 Windows/Linux 稳定触发该 OS 错误；非法 UTF-8、空输入 EOF、空行及 CRLF 已测。
- `read_text()` 权限拒绝：权限/管理员身份/Windows ACL 差异不适合作为可移植黑盒前置条件；缺失路径、目录路径、非法 UTF-8 均已测，三者都要求 RuntimeError/3。
- Python 3.10 与 Linux 的实际执行：本地 Windows Python 3.11.16、3.13.7 已验证；Python 3.10 不可用，Linux 不在当前执行环境。Python 3.12 的启动器登记路径在本机无法启动，也未实际运行。由 CI 矩阵覆盖的版本/平台在远端运行前均标记为未验证。
- Python `eval`/`exec` 禁令是宿主实现约束，无法通过用户可观察行为证明；人工源码检查是唯一合适的 S8 验证方式。
- 解释器递归耗尽、内存耗尽、外部强制终止不属于语言正常错误契约；不设置固定递归深度黑盒承诺。
- 项目性能脚本、Agent 指南/盲测、≥200 行应用、最终 PPT/新克隆验收属于后续阶段，不列为 S8 已覆盖功能。

### 4.7 CI 工作流

[`tests.yml`](../.github/workflows/tests.yml) 在 `push`、`pull_request` 和 `workflow_dispatch` 触发；Python 3.10/3.13 × `ubuntu-latest`/`windows-latest` 共四格，每格首先运行同一 `python tools/run_tests.py`，随后运行旧 unittest 和 compileall。工作流只授予 `contents: read`，无 secrets，job 超时为 15 分钟。动作引用为官方稳定发布 `actions/checkout@v7.0.1` 和 `actions/setup-python@v7.0.0`。

截至本文编写时没有触发远端 GitHub Actions。CI 的 Linux、Python 3.10 结果均未运行；工作流语法与关键字段由本地结构检查复核，最终是否可执行仍须实际 GitHub runner 确认。CI 通过也只表示当前用例通过，不代替主窗口语义审查。

### 4.8 键序盲区闭环（S54）

S53 的变异审计发现：所有 `emit <dict>` 显示用例的键恰好按字典序插入，于是“把显示改成按 key 排序”的变异无法被观察，属真实盲区。S54 新增 [dict-display-insertion-order](../tests/cases/dict-maps/dict-display-insertion-order.lwt)，用 `b, a, c` 的非字典序插入锁住“显示按插入序”（§4.4），期望值由公开 CLI 实测得到；该用例使黑盒总数由 400 增至 **401**（S58 再增至 404），并让 `dict-display-sorts-keys` 探针转为 killed。

## 5. 开发工具验证（S27，不计入语言黑盒）
静态检查 CLI 的目标是验证运行前工具行为，不是执行 LWT 语义用例。因此这些用例位于 unittest，而不加入 `tests/cases/`，也不改变上方 400 项语言黑盒契约。`tests/test_static_checker.py` 通过 `python -m lwt --check` 子进程覆盖模块图扫描、名称/调用/record 诊断、词法/语法/CLI/文件错误、JSON schema、作用域边界与不执行语义；无效 AST 夹具由测试临时目录创建。阶段报告记录 S27 本轮实际测试结果，不将工具用例数量并入语言黑盒总数。

## 6. 执行档案工具验证（S28，不计入语言黑盒）

`tests/test_execution_profile.py` 覆盖 profile CLI 边界、运行时控制事件、AST 覆盖分母、模块哈希、隐私边界、RuntimeError/recover、输出等价、严格 JSON/schema 校验、合并和离线 HTML 转义/确定性。真实 CLI 测试只在临时文件夹创建受控程序，应用场景通过独立 runner 对照公开 CLI 的有/无 profile 输出。此类测试检验开发工具实现，不加入 `tests/cases/`，不改变 S26 的 287 项语言黑盒基数，也不应计作新语言语义覆盖。定向命令为 `python -m unittest discover -s tests -p "test_execution_profile.py" -v`；详细模型和本轮实测见 [S28 报告](s28-execution-observability.md)。

## 7. Language Server 工具验证（S29，不计入语言黑盒）

S29 的协议 codec、文档 overlay/位置换算、language service 和真实 server 子进程测试分别位于 `tests/test_lsp_protocol.py`、`tests/test_language_service.py`、`tests/test_lsp_server.py`。测试覆盖 Content-Length/UTF-8/JSON-RPC 边界、UTF-16 非 BMP 列、作用域/模块定义、诊断清理、完整文档版本和真实 `python -m lwt.lsp_server` 生命周期。`python tools/run_lsp_smoke.py` 另外启动真实子进程并验证固定 transcript。全部均为开发工具 unittest，不加入 `tests/cases/`、不更改 S26 的 287 项语言黑盒，也不证明真实编辑器 UI/输入集成。命令结果和环境见 [S29 报告](s29-language-server.md)。
