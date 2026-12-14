# LWT 开发指南

本指南面向第一次使用 LWT 的人和编程 Agent，介绍如何启动解释器、编写小程序、核对运行结果和查找语义。**语言规则以 [LWT 0.3.0 正式语言规范](language-spec.md) 为准**；本指南只做操作性摘要。

## 1. 先运行

本项目解释器使用 Python 3.10+ 标准库，不需要安装第三方依赖。从仓库根目录打开终端：

```powershell
python --version
python -m lwt examples/guide/hello.lwt
```

成功时 stdout 为：

```text
hello, LWT
42
```

`examples/guide/hello.lwt` 是完整可运行程序。运行 `.lwt` 文件应始终使用公开入口 `python -m lwt`，而不是把 LWT 内容当作 Python 执行。

### CLI、参数和输入

命令形式：

```text
python -m lwt SOURCE [-- ARGS...]
python -m lwt --help          # 或 -h：打印用法后退出 0
python -m lwt --version      # 打印 lwt <版本> 后退出 0
```

- `SOURCE` 是源文件路径；相对路径以进程当前工作目录为基准。
- `--help`/`-h`/`--version` 只在**单独出现**时生效，不会执行任何 LWT 源码；它们也不影响 `SOURCE [-- ARGS...]`，`--` 之后的 `--help` 仍原样属于程序实参。
- `--` 之前是解释器 CLI 参数，之后的原样参数属于 LWT 程序。没有 `--` 时不能在源文件后添加参数。`--` 不会传给程序，源文件名也不包含在程序参数中。
- 在 LWT 中用 `args()` 读取参数；它返回一个新的字符串数组。例子见 [text_tools.lwt](../examples/text_tools.lwt) 的运行命令。
- `input()` 从标准输入读取一行；去掉 LF 以及紧邻它之前的一个 CR，末行没有 LF 时保留原文，空行返回空字符串，EOF 返回 `null`。读取失败是运行时错误。
- `read_text(path)` 读取整个 UTF-8 文本文件。相对路径也以**进程当前工作目录**为基准，不以 `.lwt` 文件所在目录为基准。文件开头一个 BOM 会去除，CRLF/CR 会规范成 LF。

从仓库根目录运行文本示例：

```powershell
python -m lwt examples/text_tools.lwt -- examples/fixtures/text_tools.txt preview
```

当前示例 stdout：

```text
2
[12, "apple", 5]
[7, "pear", 4]
```

### 退出码和诊断

| 退出码 | 含义 | 常见例子 |
|---:|---|---|
| 0 | 程序成功完成；空程序也成功 | `emit 42;` |
| 2 | 词法、语法或 `--check` 的静态诊断 | 非法字符、缺分号、非法左值、静态检查发现未定义名称 |
| 3 | 未捕获的运行时错误 | 类型错误、越界、除零、`fail()`、`throw`、向已关闭的输出流写入 |
| 4 | CLI、入口文件、模块加载或调度轨迹错误 | 参数错误、入口路径不存在、循环依赖、重放轨迹与源码不匹配 |
| 130 | 脚本运行期间收到用户中断 | 普通执行时按 Ctrl+C；交互会话中断当前语句时保留会话 |

源码错误写入 stderr，格式为 `<源路径>:<行>:<列>: <错误类别>: <消息>`；CLI/源文件错误写入 stderr，格式为 `lwt: <错误类别>: <消息>`。入口诊断保留 CLI 路径；模块诊断使用相对入口目录的规范化 POSIX 路径。导入失败定位到发出 import 的文件，模块内词法、语法和运行时错误定位到实际模块文件。行和列从 1 开始。stdout 只放 `emit` 的结果；错误不应产生 Python traceback。可用下面的既有坏例查看一条实际词法诊断：

```powershell
python -m lwt tests/cases/cli-errors/lex-location-invalid-character.lwt
```

它应以退出码 2 结束，诊断形如：

```text
tests/cases/cli-errors/lex-location-invalid-character.lwt:1:6: LexError: unexpected character U+0040
```

实际错误消息和触发位置由输入决定；完整规则见规范第 7 节。

### 运行前静态检查

可先让 LWT 检查源文件及其静态导入的模块，不运行程序：

```powershell
python -m lwt --check examples/modules/main.lwt
python -m lwt --check --format=json examples/modules/main.lwt
```

成功时文本模式显示已检查文件数，JSON 模式输出稳定的机器可读结果。检查器汇总未定义名字、调用参数数量和 record 构造字段问题；它不执行 `emit`、`input()`、`read_text()` 或 `fail()`，也不推断值类型或证明所有路径都能成功运行。建议工作流是先 `--check`，再按程序所需提供 stdin/`--` 参数，以公开执行 CLI 和测试核对真实行为。诊断码和检查边界见[静态检查器说明](static-checker.md)。

### 恢复运行时错误

`attempt`/`recover` 可以捕获运行时错误，也能处理 `throw "消息";` 产生的 `User` 错误和 `throw error("类别", "消息");` 产生的自定义错误。未处理时报错并退出 3。词法、语法、命令行和模块加载错误不属于这一类。`recover` 变量绑定为字段只读的 Error 值；错误发生前的输出、修改和输入消费不会回滚。

```lwt
attempt {
    emit 10 / 0;
} recover (problem) {
    emit problem.category;
    emit problem.message;
}
emit "continued";
```

预期 stdout 为 `RuntimeError`、`division by zero`、`continued` 各一行，stderr 为空，退出码为 0。错误值还提供 `source`、`line`、`column`；显示格式和嵌套 handler 规则见[规范第 10 节](language-spec.md#10-运行时错误恢复s26)。

### 定位控制流和覆盖情况（S28 开发工具）

需要追踪固定场景经过哪些 LWT 语句、函数和分支时，可生成 profile 并离线渲染：

```powershell
python -m lwt --profile reports/modules-profile.json examples/modules/main.lwt
python tools/render_lwt_profile.py reports/modules-profile.json --output reports/modules-profile.html
```

profile 记录 LWT 控制流事件与 AST 覆盖摘要，不保存变量、参数、stdin 或数组/record 值。渲染器会严格验证 JSON，并在本地源码可解析时核验 SHA-256。该功能是解释器开发工具，不属于 LWT 语义；额外记录会增加运行开销，不能用于 S11 性能比较。覆盖率只反映给定场景到达的节点，不能作为正确性证明。详细 schema、事件字段、输出错误边界和合并用法见[执行档案说明](execution-profile.md)。

### 编辑器静态辅助（S29 开发工具）

本仓库还提供仅走 stdio 的 LWT Language Server：

```powershell
python -m lwt.lsp_server
python tools/run_lsp_smoke.py
```

它提供 push diagnostics、顶层符号、源码 hover 和 definition，复用 `--check` 的 parser/module/analyzer 路径并支持打开文档 overlay。服务只读源码和索引，不调用 runtime，不执行程序；lexer/parser 仍只报告首错。Smoke 会启动真实 server 子进程，但不等于连接真实编辑器。当前没有 Marketplace 插件，也不支持补全、格式化、重命名和引用查找。能力、UTF-16、错误边界和通用 client 示例见[Language Server 使用说明](language-server.md)。

### 黑盒测试工作台与 Test Explorer（S33 开发工具）

公开 CLI 黑盒的 `.lwt` 程序和 JSON metadata 仍是测试事实来源。无需 VS Code 也可列出经过完整验证的测试库存、选单项或类别并获取版本化 JSON：

```powershell
python tools/run_tests.py
python tools/run_tests.py --list-json
python tools/run_tests.py --case args-empty --format json
python tools/run_tests.py --category arrays-records-each --format json
```

`--list-json` 不运行 LWT；重复/未知用例、未知类别和空选择都会报配置错误。JSON 结果中的 stdout/stderr 是 Base64 原始字节，避免 Windows 编码或文本解码更改测试证据。旧无参数入口仍保留人读逐案输出。扩展在 VS Code Testing 视图中以“类别 → 用例”展示同一 inventory；Run 批量选中项时只调用一次 runner。

在单根 LWT 仓库 workspace 中选择 Run 或 Debug。Debug 只对标准源码入口、预期成功且 stdin 为严格 UTF-8 的 case 开放；预期错误、CLI 参数覆盖和二进制 stdin 不可忠实调试。DAP 调试启动不会被计作测试通过，仍须由 runner 的比较 oracle 标记。Test Explorer 自动化包含真实 VS Code Extension Host 和 LWT 子进程，但不等于用户桌面的鼠标/键盘验收。S33 的 JSON schema、选择规则、进程取消、宿主证据和限制见[阶段报告](s33-testing-workbench.md)及[扩展使用说明](vscode-extension.md)。

## 2. 从小程序开始

### 值、变量、表达式和注释

[`examples/guide/hello.lwt`](../examples/guide/hello.lwt) 是完整文件：

```lwt
# A complete first program: comments, values, variables, expressions, and output.
let name = "LWT";
let answer = 6 * 7;
emit "hello, " + name;
emit answer;
```

它展示整数、字符串、变量声明、整数乘法、字符串拼接、注释和 `emit`。变量用 `let name = expression;` 声明，后续用 `name = expression;` 赋值。分号必须写出。LWT 还支持布尔、`null`、数组、命名 `record` 和 `dict` 映射。

### 分支、循环和函数

下列都是从现有完整示例中摘出的**代码片段**；请运行链接中的完整文件查看上下文和输出。

分支和循环片段（完整程序：[control_flow.lwt](../examples/control_flow.lwt)）：

```lwt
while (i < 4) {
    when (i % 2 == 0) {
        emit i;
    } otherwise {
        emit -i;
    }
    i = i + 1;
}
```

函数调用和递归片段（完整程序：[functions.lwt](../examples/functions.lwt)）：

```lwt
emit factorial(5);

fn factorial(n) {
    when (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

函数只在顶层声明；声明会在顶层普通语句执行前登记，因此可前向调用和递归。函数正常走到末尾或执行 `return;` 都返回 `null`；`return expression;` 返回该表达式的值。

### 多文件函数库

需要跨文件复用函数时，在入口文件开头声明导入，并用别名限定调用：

```lwt
import "text_utils.lwt" as text;

let cleaned = text.clean("  hello  ");
emit cleaned;
```

导入路径相对于声明所在文件；库文件也可导入其他库，但只能包含开头的导入和顶层 `fn`，不能有顶层执行语句或 `record`。每个文件有独立函数/变量命名空间，模块函数不可读取入口全局变量，循环导入会在入口执行前报错。数组和 record 可作为参数传递并保留原有引用语义。可以从仓库根目录运行完整的两层示例：

```powershell
python -m lwt examples/modules/main.lwt
```

完整语法、路径诊断与边界见[规范第 9 节](language-spec.md#9-静态函数库模块s25)。

### 数组、record 和 `each`

下面是从 [collections.lwt](../examples/collections.lwt) 摘出的**片段**，完整文件还有浅快照修改演示：

```lwt
record Task { name, done };
let tasks = [Task{name: "draft", done: false}];
each (task in tasks) {
    emit task.name;
}
```

数组从索引 0 开始。数组和 record 是可变引用对象：赋值和函数传参不会复制它们。`each` 开始时保存数组元素引用序列的浅快照；本轮向原数组追加或替换元素不会改变这份快照，对快照内对象的修改仍可被观察到。`push(array, value)` 原地追加并返回 `null`。

### `while`/`each` 循环控制

`break;` 与 `continue;` 都必须带分号，只能出现在当前函数自身的 `while` 或 `each` 循环体里；普通 `{...}` 块和 `when/otherwise` 分支不会改变目标循环。控制语句作用于最近的循环：`break` 结束它，`continue` 在 `while` 中重新检查条件，在 `each` 中推进到进入循环时浅快照的下一个元素。函数不继承调用者的循环上下文；循环外使用会在解析阶段成为 `SyntaxError`，即使函数只会从循环中调用也一样。两者都不是表达式，不支持标签。

可直接运行完整示例：

```powershell
python -m lwt examples/loop_control.lwt
```

S24 实测结果（stdout）：

```text
1
3
2
[1, 2, 3, 4]
```

stderr 为空，退出码为 0。示例展示 while 跳过当前迭代并提前结束，以及 each 的原快照不纳入循环中追加的元素。

### 文本和参数

运行 [text_tools.lwt](../examples/text_tools.lwt) 的上文命令会从参数取得路径、读取 UTF-8 文件、切分文本、转换数字并逐行输出。CLI 参数、fixture 和处理顺序都在该文件中，指南不复制第二份完整程序，以免示例漂移。

## 3. 语义速查

### 值、运算和作用域

- 值包括任意精度整数、Unicode 字符串、布尔、`null`、数组、命名 `record`、`dict` 映射、`Error`、任务和通道。没有隐式类型转换。
- `+` 接受两个整数或两个字符串；`-`、`*`、`/`、`%` 接受整数。整数除法向负无穷取整；除零是运行时错误。
- 大小比较要求两个整数或两个字符串；相等对全部值有效。数组、记录、映射、错误、任务和通道按对象身份比较。两个独立构造的 `dict{}` 不相等。
- `not`、`and`、`or` 都要求布尔值；`and`/`or` 对满足短路条件的右侧不求值。条件不做真值转换。
- 块有词法作用域，块内 `let` 可遮蔽外层绑定；同一作用域不能重复 `let`。初始化表达式在新绑定可见之前求值。
- 所有顶层函数和 record 类型先登记。函数局部作用域的外层是全局作用域，不是调用者局部作用域；LWT 没有闭包。

完整优先级、值显示、比较、赋值求值顺序和错误位置见 [语言规范第 3–7 节](language-spec.md)。

### 内置函数与输出

| 能力 | 形式、结果和易错点 |
|---|---|
| `input()` | 无参数；读一行返回字符串，EOF 返回 `null`；只剥除行末 LF 及其前一个 CR。 |
| `args()` | 无参数；返回只含 CLI `--` 后参数的新字符串数组，不含源路径。 |
| `read_text(path)` | 一个字符串路径；返回全文，路径相对进程工作目录；UTF-8、剥除一个开头 BOM、CRLF/CR 规范为 LF。读取失败是运行时错误。 |
| `len(value)` | 字符串返回 Unicode 码点数，数组返回元素数，`dict` 返回键数；其他类型报运行时错误。 |
| `split(text, separator)` | 两个字符串；separator 不能为空；按最早的非重叠匹配切分并保留首尾/连续分隔产生的空字段。 |
| `trim(text)` | 一个字符串；只裁剪两端 ASCII 空格、TAB、LF、CR、VT、FF，不删内部字符或其他 Unicode 空白。 |
| `to_int(text)` | 一个字符串；只接受 `-?[0-9]+`，允许前导零，不接受 `+`、空白或空串。非法内容是运行时错误。 |
| `str(value)` | 一个任意值；返回与 `emit` 相同规则生成的显示字符串。顶层字符串不带引号，复合值内部字符串带引号。 |
| `fail(message)` | 一个字符串；在调用位置产生运行时错误。诊断中的 CR/LF 会转义，避免消息拆成多行。 |
| `push(array, value)` | 数组和任意值；修改原数组并返回 `null`；首参非数组是运行时错误。 |
| `keys(d)` | 返回按插入顺序排列的键数组。`each` 不直接遍历映射，请写 `each (k in keys(d)) { emit d[k]; }`。 |
| `values(d)` | 按键的插入顺序返回对应的值数组。 |
| `items(d)` | 按插入顺序返回 `[键, 值]` 二元数组组成的数组。 |
| `has(d, k)` | 键存在时返回 `true`，否则返回 `false`。 |
| `get(d, k, default)` | 缺键时返回默认值；与直接读 `d[k]` 不同。默认值表达式也会求值。 |
| `put(d, k, v)` | 写入或更新并返回 `null`。新键追加，更新不改变已有键的顺序。 |
| `delete(d, k)` | 删除存在的键返回 `true`；缺键返回 `false`。 |
| `error(category, message)` | 两个字符串构造一个带调用位置的 Error 值；要抛出它需使用 `throw`。 |
| `channel()` | 创建无界、先进先出的通道。 |
| `send(ch, value)` | 追加到队尾并返回 `null`；发送到已关闭的通道时报错。 |
| `receive(ch)` | 有数据时取队首；空且未关闭时等待；关闭后排空队列才返回 `null`。 |
| `close(ch)` | 关闭通道，重复关闭也返回 `null`。 |
| `join(task)` | 等待任务并返回其结果；失败时保留原始错误位置并重新抛出。 |
| `yield()` | 主动让出执行机会，返回 `null`；没有其他就绪任务时继续执行。 |
| `emit expression;` | 语句而非函数；把值的显示形式和一个 LF 写到 stdout。成功时 CLI 不额外打印状态文字。 |

以上 24 个函数对应[规范第 6 节](language-spec.md#6-预置能力与-cli)。`spawn` 是创建任务的前缀表达式，也不在函数计数内。映射只能用整数或字符串作键，布尔不是整数；重复字面量键和直接读取缺失的键都会报错。见[完整映射示例](../examples/dicts.lwt)和 [throw / finally 示例](../examples/throw_finally.lwt)。

```lwt
let d = dict{"b": 1, "a": 2};
put(d, "b", 3);
emit len(d);                # 2，更新旧键不增加长度
emit keys(d);               # ["b", "a"]
emit get(d, "missing", 0);  # 0
```

函数实参按从左到右求值，然后检查参数个数和类型；未知函数名不会先执行实参。参数个数或类型错误属于运行时错误，退出码 3。

### 不支持的能力

LWT 0.3.0 支持规范第 4.4 节的 dict 映射、第 10.6 节的 `throw`/`finally` 结构化错误传播、第 11 节的**确定性并发子语言**（`spawn`/`join`/`yield()`/通道），以及 `python -m lwt --repl` 交互会话（开发工具）。模块仍是第 9 节定义的静态函数库，不支持模块值、动态加载、`from`/通配符导入、循环依赖或模块顶层初始化。第 10 节的恢复机制捕获退出码为 3 的 LWT 错误（含 `throw` 产生的 `User`/自定义类别），但不支持类型过滤、多个 handler 或回滚。并发是**协作式、单令牌**的：不支持抢占、语句级抢占、真实并行 CPU 执行、任务取消/超时、有界通道/背压、`sleep`、条件变量、读写锁、原子变量、多进程共享状态、跨进程通道或网络。也不支持浮点、类、闭包、函数值或带标签的循环跳转。不要从 Python 的能力推断 LWT 也支持某个结构；遇到未列出的语义，先查规范、实现和黑盒证据。

## 4. 调试和验证

从仓库根目录运行：

```powershell
python -m unittest discover -s tests -q
python tools/run_tests.py
python -m compileall -q lwt tests tools
```

第一条运行解释器模块及测试工具的 unittest；第二条通过 `python -m lwt` 执行完整黑盒用例并精确比较退出码、stdout、stderr；第三条检查 Python 文件是否可编译。运行单个程序时直接执行 `python -m lwt path/to/file.lwt`。每次修改后都要运行与修改相关的 CLI 示例或测试；有条件时再运行完整套件。

遇到错误时，先确认命令是在仓库根目录运行，`SOURCE` 和 `read_text` 的路径均按当前工作目录解析；再核对 `--`、分号、保留字和严格类型规则。词法、语法与模块加载检查先于普通语句执行；`attempt` 在执行期捕获 LWT 错误（含 `throw`），并把字段只读的 `Error` 交给 `recover` 块。`finally` 在正常、异常和控制流退出时都会执行；其中新的错误或控制流可以覆盖原本等待处理的结果。未捕获的运行时错误仍终止程序，且此前已完成的 stdout 保留。规范示例是预期语义，是否实测通过要以实际命令为准。

### 交互 REPL（S42）

无需源文件即可打开一个持久会话，逐行执行 LWT 语句：

```powershell
python -m lwt --repl
```

提示符、诊断与元命令输出写 stderr，`emit` 写 stdout，因此可直接管道喂入并只取程序输出：

```powershell
@('let x = 1;', 'emit x + 2;', '.exit') | python -m lwt --repl
```

顶层变量、函数与 record 声明跨行持久；多行块（如函数体、带 `finally` 的 attempt）会读到括号与分号完整后再执行，遇到真实语法/运行时错误则打印诊断并回到提示符，进程不退出。元命令：`.help`（帮助）、`.vars`（列出当前绑定）、`.reset`（丢弃会话绑定、函数和 record）、`.exit`/`.quit`（退出）；输入流结束（EOF）也以退出码 0 结束。元命令只在顶层单独成行时生效，在程序源码位置出现（如 `.foo`）由解析器按 LWT 语法报错。REPL 是开发工具，不改变 `python -m lwt SOURCE` 的普通执行契约；它复用同一套 lexer/parser/runtime，不引入第二执行引擎。定向测试为 `python -m unittest discover -s tests -p "test_repl.py" -v`。

### 源码级交互调试（S30）

调试真实 LWT 程序可用：

```powershell
python -m lwt.debugger --commands examples/debugger/session.txt --program-stdin examples/debugger/program-input.txt examples/debugger/main.lwt
```

该入口使用 LWT AST/runtime 的专用语句钩子，支持精确行断点、`step`/`next`、`finish`、LWT 调用栈及只读局部/全局变量检查。`--commands` 文件和 `--program-stdin` 文件各司其职；未指定程序输入时 `input()` 读到 EOF。若省略 `--commands`，控制台 stdin 用于输入调试命令。LWT 的 `emit` 仍写 stdout，调试信息写 stderr；完整命令、断点映射、退出码和能力边界见[调试器说明](debugger.md)。普通错误排查仍可直接运行 CLI，调试器不会改变语言规则或普通 CLI/profile 行为。

### 确定性并发（S43）

LWT 0.3.0 提供协作式、确定性可重放的并发子语言（规范第 11 节）。它适合**并发读取多文件 / 重叠等待型 I/O**、把调度决策外化为可复现轨迹；**不**用于加速 CPU 计算（单令牌 + GIL）。

```lwt
fn fetch(path) { return read_text(path); }
let ch = channel();
let t = spawn fetch("app/fixtures/sample.log");  # 创建任务，暂不切换
send(ch, join(t));                       # 阻塞式 join 才是调度点，失败保留原始位置
emit str(len(receive(ch)));
```

七个能力：`spawn f(args)` / `spawn m.f(args)`（唯一新保留字，前缀表达式）、预置 `join(task)`、`yield()`、`channel()`、`send(ch, v)`、`receive(ch)`、`close(ch)`。五个调度点：`yield()`、阻塞 `receive`、阻塞 `join`、任务结束、`read_text` 的 I/O 点；其余语句在两个调度点之间原子完成，`emit` 不会被打断成半行。默认 `fifo`（先进先出队列）；`--schedule=random:SEED` 用自带 splitmix64 PRNG 换交错。

何时用 / 何时不用、五个调度点、原子性、反模式与轨迹调试见[并发契约卡](concurrency.md)。工具边界：`--profile`、CLI 调试器与 DAP 遇到 `spawn` 在执行前以退出码 4 拒绝，**不**产生半真档案或断点；`--check` 会诊断 `spawn` 目标不存在与实参数量不符（`E-SPAWN-001/002`），但不检查并发正确性。

轨迹可复现：

```powershell
$trace = Join-Path $env:TEMP ("lwt-" + [guid]::NewGuid() + ".json")
python -m lwt --schedule=random:7 "--schedule-log=$trace" tests/cases/concurrency/yield-three-tasks.lwt
python -m lwt "--schedule-replay=$trace" tests/cases/concurrency/yield-three-tasks.lwt
```

此例没有外部文件读取。并发日志应用曾出现一次重放就绪集合不匹配，见[复盘 §8](s61-acceptance-recap.md)。轨迹绑定源文件摘要、程序实参、策略、决策点与输出摘要。重放校验不一致时以 `CliError`/4 拒绝。它用于复现调度，不是文件签名，也不能证明输入来源。`reports/s42-schedules/summary.md` 含 found/absent/tampered 三态证据。

### 多任务程序的结构（S57）

需要“无论怎么调度输出都一样”时，用**锁步屏障**：每个任务一对专属通道，协调者每轮先给所有任务 `send`，再按任务编号逐个 `receive`，收齐后一次结算；每个任务的循环体包在 `attempt/recover` 里，出错时回发一条退赛消息。再写一条不建任务、按编号直接调用的**顺序参照**路径做差分测试。完整例子是金矿争夺（`app/lwt_gold/`，说明见[应用说明](../app/README.md)），四个模式的写法与反例见[并发契约卡](concurrency.md)。

```powershell
python -m lwt --schedule=random:7 app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 30   # 任何种子输出都相同
python -m lwt app/lwt_gold/gold.lwt -- app/lwt_gold/maps/arena.map --ticks 30 --mode inline         # 无任务参照
python -m lwt app/lwt_gold/rules_selftest.lwt                                                       # 规则的 LWT 原生自测
```

### 宿主限制（S58）

解释器是递归下降解析 + 树遍历求值，深度受 Python 栈限制：本机约 58 层括号、100 层数组字面量或嵌套调用、500 层块会报 `SyntaxError: source nesting too deep for this interpreter`（退出 2），超长运算链让 `--check` 报 `STC050`，运行期深递归报 `RuntimeError: host recursion limit reached`（退出 3）。遇到这些诊断就把表达式拆成多条 `let`、把递归改成循环。同时存活的任务数没有固定上限，但每个任务占一个宿主线程。

普通脚本（包括并发程序）运行时按 Ctrl+C 会输出 `lwt: interrupted` 并以 130 退出。REPL 中断正在执行的语句则回到提示符，已有绑定保留。输出管道提前关闭后，后续写入可能产生 `RuntimeError: could not write standard output`（退出 3）；输入端已经关闭时，`input()` 返回 `null`。

修改解释器本身之后，除单元测试与黑盒外再跑两项结构性检查：

```powershell
python tools/check_architecture.py                          # 分层、无环、静态工具不执行、并发懒加载、应用经 CLI
python tools/fuzz_lwt.py --sweep --host --seed 1 --cases 200 --out 新目录   # 病态程序全扫描 + 宿主条件 + 变异模糊测试，0 崩溃才算通过
```

计时不要用单次墙钟：CPython 3.11–3.13.12 上同一程序会因栈深差 4–7 倍，请用 Python 3.13.13+ 或 `python tools/align_sweep.py`（见[S57 报告 §6](s57-gold-rush.md)）。

## 5. 项目资料

- [LWT 语义实验室](../app/language_lab.py)：以 Python/Tkinter 显示固定白名单源码，并通过公开 `python -m lwt` 实际运行分支/循环、递归、集合快照、文本/参数、stdin 和错误定位示例。S20 加入先作答、再运行、最后对照实际 CLI 结果和语言解释的流程；预测正确性与 CLI 契约核对分开展示。它不执行任意源码，也不是 LWT 编写的应用。运行 `python -m app.language_lab`；无 GUI 时可运行 `python -m unittest discover -s tests -p "test_language_lab.py" -v` 和 `python -m unittest discover -s tests -p "test_language_lab_entry.py" -v`，或逐个直接运行示例 CLI。Tk/Tcl 无法启动时命令以非零码退出并报告原因。课堂演示和验证证据见 [S20 报告](s20-teaching-demo.md)。
- [完整语言规范](language-spec.md)：语法和可观察语义的权威来源。
- [系统架构](architecture.md)：分层、四条数据流、并发子系统、设计决策、扩展时要改哪里；模块表由 `tools/check_architecture.py` 生成并受测试约束。
- [金矿争夺](../app/README.md)：语言内并发的多机器人游戏，锁步屏障、错误边界、顺序参照与人类玩家的完整示例（S57）。
- [S30 调试器说明](debugger.md)：源码断点、步进、变量查看、I/O 分离和限制。

### VS Code 开发工作流（S31）

本仓库提供可本地打包的 VS Code 扩展，注册 `.lwt` 文件并复用现有 LSP、静态检查、普通 CLI 和 S30 调试器。新建/编辑时可用基础词法高亮、诊断、符号、hover 与定义跳转；扩展不实现补全、格式化、DAP 或新的语言功能。Run/Check/Debug 由进程型任务调用公开 Python CLI，参数按 argv 数组传递；Run/Debug 使用集成终端以保留 stdin，Check 只执行静态检查。设置说明、打包和限制见[VS Code 扩展指南](vscode-extension.md)。
- [黑盒覆盖矩阵](test-matrix.md)：规范条款、用例和已知未验证项。
- [仓库 README](../README.md)：常用运行和测试入口。
- [项目状态](../project.md)：阶段进度及证据。
- [现有完整示例](../examples/)：输入输出、控制流、函数、集合和文本处理。
- [课程作业要求](../大作业内容.md)：交付范围和验收要求。
- [策略 SDK](strategy-sdk.md)：把公开 LWA1 模板扩展为可信本地 LWT 策略，完成静态/协议检查、固定种子对局、v3 双层验真与逐步解释；仅执行明确选择的可信本地源码。
