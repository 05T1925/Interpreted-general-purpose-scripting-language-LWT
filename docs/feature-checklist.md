# LWT 功能清单与逐项打勾（课程第 8 章任务 2）

> 课程任务 2 的原文要求是：「测试脚本使用 ZS 语言编写——用 ZS 测试 ZS」「覆盖 ZS 语言的所有功能——包括任务 1 的五项基本功能与自己追加的特色功能」「一个命令执行所有测试，自动输出每一项的结果与总数」，并强调「**测试名与功能清单一一对应——逐项打勾，缺一项就不算完整覆盖**」。
>
> 表一、表二按输出顺序列出 22 项基本功能和 16 项扩展功能，38 个原生自测名与实跑结果逐字对应。错误字段与调度次序另列为两项补充核查，不复用原生自测名。表三、表四按内置函数和语法分类索引黑盒用例。节号对应[正式规范](language-spec.md)。

## 一条命令复算

```bash
python tools/onsite_demo.py --all-tests   # 先原生自测，再跑全部黑盒，各自逐项输出并汇总
```

- 自测脚本：[`tests/selftest/lwt_selftest.lwt`](../tests/selftest/lwt_selftest.lwt)（LWT 编写，断言函数 `expect` 由 LWT 的 `fn`/`when`/`emit` 实现）
- S55 的自测历史快照（不代表最新源码哈希）：[`reports/s55-selftest/selftest.json`](../reports/s55-selftest/selftest.json)、[`selftest.md`](../reports/s55-selftest/selftest.md)
- 黑盒用例根目录：[`tests/cases/`](../tests/cases/)；规范小节映射见[覆盖矩阵](test-matrix.md)

两层验证的分工要讲清楚，避免重复计数的误解：**LWT 原生自测**证明「每个功能项在语言层面确实可用、名字与清单一一对应」；**404 项黑盒**证明「同一功能的边界、类型错误、错误恢复、CLI 行为正确」。前者是功能清单，后者是它的判别力来源（变异探针 19/19 见 [`reports/s54-closeout/mutation-report.json`](../reports/s54-closeout/mutation-report.json)）。

## 一、任务 1 的五项基本功能

| 功能项 | 打勾 | LWT 原生自测项 | 代表黑盒用例 | 规范节 |
|---|:--:|---|---|---|
| 整数与算术优先级 | ✅ | 基本类型：整数算术与优先级 | `arithmetic-precedence`、`left-associativity` | §2、§4 |
| 整除、取余与负数语义 | ✅ | 基本类型：整除与取余 | `negative-floor-division-modulo`、`division-requires-integers`、`modulo-by-zero` | §4.2 |
| 任意精度整数 | ✅ | 基本类型：任意精度整数 | `arbitrary-precision-integer`、`to-int-large-decimal` | §2.1 |
| 字符串拼接、长度与 Unicode | ✅ | 基本类型：字符串拼接与 Unicode 长度 | `integer-and-string-plus`、`len-unicode-codepoints`、`string-codepoint-comparison` | §2.1、§4.2、§6 |
| 布尔与严格条件（无隐式转换） | ✅ | 基本类型：布尔不是整数且无隐式转换 | `boolean-left-is-strict`、`when-condition-strict`、`while-condition-strict` | §4.2、§5 |
| 值的显示与 `str` | ✅ | 基本类型：str 与 emit 的值显示 | `emit-and-str-match`、`display-control-characters` | §6 |
| 数组字面量、下标与长度 | ✅ | 数组：字面量、索引与长度 | `array-zero-index-and-nesting`、`array-upper-bound`、`array-noninteger-index` | §3、§4.3、§6 |
| 数组 `push` 与引用语义 | ✅ | 数组：push 追加元素 | `push-mutates-and-returns-null`、`array-alias-and-assignment-value` | §3、§4.3、§6 |
| 数组别名可见性 | ✅ | 数组：按引用传递，别名修改可见 | `array-alias-and-assignment-value`、`each-snapshot-keeps-object-reference` | §4.3 |
| 嵌套数组下标 | ✅ | 数组：嵌套下标 | `array-zero-index-and-nesting` | §4.3 |
| `record` 声明、构造与字段访问 | ✅ | 结构：record 声明、构造与字段访问 | `record-fields-accept-any-values`、`missing-record-field`、`unknown-record-type` | §3、§4.3 |
| 字段运行时写入与别名 | ✅ | 结构：字段可运行时写入 | `record-field-mutation-and-alias`、`record-instance-identity` | §4.3 |
| 结构显示按声明字段顺序 | ✅ | 结构：显示按声明字段顺序 | `record-field-declaration-order`、`record-self-cycle-display` | §4.3、§6 |
| 基本输入 `input()` | ✅ | 基本输入：input() 读取一行标准输入 | `input-empty-line-and-eof`、`input-lf-and-crlf`、`input-final-line-without-lf` | §6 |
| 基本输出 `emit` | ✅ | 基本输出：字符串拼接构成结果行 | `emit-and-str-match`、`nonselected-branch-has-no-side-effect` | §5、§6 |
| 分支 `when / otherwise` | ✅ | 分支：when / otherwise | `when-otherwise`、`when-without-otherwise` | §5 |
| 循环 `while` | ✅ | 循环：while 重复求值条件 | `while-rechecks-condition`、`while-condition-strict` | §5 |
| 循环 `each` 遍历数组 | ✅ | 循环：each 遍历数组 | `each-snapshot-append`、`each-snapshot-replacement`、`empty-each` | §5 |
| `break` 与 `continue` | ✅ | 循环：break 与 continue | `while-break`、`while-continue`、`nested-loop-break`、`nested-loop-continue` | §5 |
| 函数定义与调用 | ✅ | 函数：定义与调用 | `function-forward-call`、`function-arity`、`builtin-name-is-not-keyword` | §5 |
| 函数递归 | ✅ | 函数：递归 | `recursive-factorial`、`mutual-recursion` | §5 |
| 作用域与外层绑定 | ✅ | 作用域：函数内更新外层绑定 | `assignment-updates-nearest-binding`、`block-shadow-and-lifetime`、`function-local-lifetime` | §5 |

## 二、LWT 追加的特色功能

| 功能项 | 打勾 | LWT 原生自测项 | 代表黑盒用例 | 规范节 |
|---|:--:|---|---|---|
| `dict` 字面量与插入序显示 | ✅ | 特色：dict 显示与遍历按插入顺序 | `dict-display-insertion-order`、`dict-literal-display-order`、`dict-put-update-keeps-position` | §3、§4.4 |
| `dict` 键存在判定 | ✅ | 特色：dict has 判断键存在 | `dict-has-true`、`dict-has-false`、`dict-has-non-dict` | §6 |
| `dict` 缺键默认值 | ✅ | 特色：dict get 缺键返回默认值 | `dict-get-missing-default`、`dict-get-default-expression`、`dict-get-present` | §6 |
| `dict` 增删与长度 | ✅ | 特色：dict put / delete | `dict-put-new-append`、`dict-delete-present`、`dict-delete-missing`、`dict-len` | §4.4、§6 |
| `dict` 身份相等 | ✅ | 特色：dict 身份相等 | `dict-identity-equal`、`dict-identity-not-equal`、`dict-neq-identity` | §4.2、§4.4 |
| `throw` 与 `attempt/recover` | ✅ | 特色：throw 与 attempt / recover | `throw-string-recovered`、`recover-type-error`、`recover-nearest-handler` | §10.1、§10.6 |
| `finally` 异常路径必执行 | ✅ | 特色：finally 在异常路径执行 | `finally-handler-emits-then-fin`、`finally-overrides-body-return` | §10.6 |
| `finally` 正常路径也执行 | ✅ | 特色：finally 在正常路径也执行 | `finally-on-normal-flow`、`attempt-normal-flow` | §10.6 |
| 模块 `import` | ✅ | 特色：模块导入 import | `module-simple-alias-call`、`module-same-name-namespaces`、`module-missing-dependency-no-partial-output` | §9 |
| 跨模块函数调用 | ✅ | 特色：模块内函数调用 | `module-call-result-not-callable`、`module-multi-level-relative-import` | §9 |
| 协作式并发 `spawn` / `join` | ✅ | 特色：并发 spawn 与 join 返回值 | `spawn-join-return`、`spawn-multi-args`、`join-reraises-location` | §11.2、§11.3 |
| 通道 `send` / `receive` | ✅ | 特色：通道 send / receive | `channel-fifo`、`channel-multi-producer`、`channel-block-receive` | §11.5 |
| 通道 `close` 与排空 | ✅ | 特色：通道关闭后 receive 返回 null | `channel-close-drain`、`channel-close-idempotent`、`channel-send-closed-error` | §11.5、§11.6 |
| 字符串 `split` | ✅ | 特色：字符串 split | `split-preserves-empty-fields`、`split-overlap-is-nonoverlapping` | §6 |
| 字符串 `trim` | ✅ | 特色：字符串 trim | `trim-only-ascii-whitespace`、`trim-arity` | §6 |
| 字符串转整数 `to_int` | ✅ | 特色：字符串转整数 | `to-int-sign-and-leading-zero`、`to-int-whitespace-rejected`、`to-int-plus-rejected` | §6 |

### 补充核查：不另计原生断言

| 补充行为 | 打勾 | 代表黑盒用例 | 规范节 |
|---|:--:|---|---|
| 错误字段、显示与重抛 | ✅ | `uncaught-throw-error-category`、`recover-error-fields-display`、`throw-error-rethrow` | §10.3、§10.6 |
| 默认调度与让步次序 | ✅ | `fifo-order`、`yield-three-tasks`、`lost-update-fifo` | §11.3、§11.4 |

`throw` 的原生断言同时核对 `category` 和 `message`。上表补查错误对象的显示与传播。`join` 返回值正确不证明轨迹可以重放。**轨迹记录、重放和篡改拒绝**由 [TraceReplayTests](../tests/test_concurrency.py#L244) 调用公开 CLI 验证，独立于 38 项原生断言和 404 项黑盒。单独执行 `python -m unittest tests.test_concurrency.TraceReplayTests -v`；历史结果见[调度实验](../reports/s42-schedules/summary.md)。

## 三、内置函数清单（24 项，逐项打勾）

规范 §6 定义的全部内置函数。每个函数都至少有一个直接针对它的黑盒用例；「代表用例」列给出可传给 `--case` 的真实标识。

| 内置函数 | 打勾 | 代表黑盒用例 | 规范节 |
|---|:--:|---|---|
| `args()` | ✅ | `args-arity`、`args-boundaries`、`args-empty`、`args-returns-fresh-array` | §6 |
| `channel()` | ✅ | `channel-fifo`、`channel-multi-producer`、`channel-value-any` | §6、§11.5 |
| `close(ch)` | ✅ | `channel-close-drain`、`channel-close-idempotent`、`channel-send-closed-error` | §6、§11.5、§11.6 |
| `delete(d, k)` | ✅ | `dict-delete-present`、`dict-delete-missing` | §6 |
| `error(cat, msg)` | ✅ | `throw-error-builtin-source-fields`、`throw-error-rethrow` | §6、§10.3 |
| `fail(msg)` | ✅ | `fail-arity`、`fail-requires-string`、`fail-escapes-lines-and-keeps-prior-output` | §6 |
| `get(d, k, default)` | ✅ | `dict-get-present`、`dict-get-missing-default`、`dict-get-default-expression` | §6 |
| `has(d, k)` | ✅ | `dict-has-true`、`dict-has-false`、`dict-has-non-dict` | §6 |
| `input()` | ✅ | `input-lf-and-crlf`、`input-empty-line-and-eof`、`input-final-line-without-lf`、`input-invalid-utf8` | §6 |
| `items(d)` | ✅ | `dict-items-order` | §6 |
| `join(task)` | ✅ | `spawn-join-return`、`join-non-task-error`、`join-reraises-location`、`join-preserves-output` | §6、§11.3 |
| `keys(d)` | ✅ | `dict-keys-order`、`dict-keys-empty`、`dict-keys-non-dict` | §6 |
| `len(x)` | ✅ | `dict-len`、`len-unicode-codepoints`、`len-rejects-null` | §6 |
| `push(arr, v)` | ✅ | `push-mutates-and-returns-null`、`push-arity`、`push-first-argument-type` | §6 |
| `put(d, k, v)` | ✅ | `dict-put-new-append`、`dict-put-update-keeps-position`、`dict-put-returns-null` | §6 |
| `read_text(path)` | ✅ | `read-text-missing-file`、`read-text-normalizes-bom-and-newlines`、`read-text-directory`、`read-text-type` | §6 |
| `receive(ch)` | ✅ | `channel-fifo`、`channel-block-receive`、`channel-closed-empty-null` | §6、§11.5 |
| `send(ch, v)` | ✅ | `channel-fifo`、`channel-multi-producer`、`channel-send-closed-error` | §6、§11.5 |
| `split(s, sep)` | ✅ | `split-preserves-empty-fields`、`split-empty-separator`、`split-type` | §6 |
| `str(v)` | ✅ | `emit-and-str-match`、`str-arity`、`display-control-characters` | §6 |
| `to_int(s)` | ✅ | `to-int-sign-and-leading-zero`、`to-int-large-decimal`、`to-int-type` | §6 |
| `trim(s)` | ✅ | `trim-only-ascii-whitespace`、`trim-arity` | §6 |
| `values(d)` | ✅ | `dict-values-order`、`dict-values-non-dict` | §6 |
| `yield()` | ✅ | `yield-single-noop`、`yield-two-alternate`、`yield-three-tasks`、`yield-in-function` | §6、§11.4 |

## 四、语法构造清单（逐项打勾）

任务 1 要求的控制结构，以及 LWT 自己追加的结构。每一项都有直接用例，不靠"间接覆盖"。

| 语法构造 | 打勾 | 代表黑盒用例 | 规范节 |
|---|:--:|---|---|
| `let` 与作用域/遮蔽 | ✅ | `block-shadow-and-lifetime`、`assignment-updates-nearest-binding`、`outer-visible-during-initializer` | §5 |
| `when` / `otherwise` | ✅ | `when-otherwise`、`when-without-otherwise`、`when-condition-strict` | §5 |
| `while` + `break` / `continue` | ✅ | `while-rechecks-condition`、`while-break`、`while-continue`、`nested-loop-break` | §5 |
| `each` 浅快照遍历 | ✅ | `each-snapshot-append`、`each-snapshot-replacement`、`each-snapshot-keeps-object-reference`、`each-break` | §5 |
| `fn` 定义、调用与递归 | ✅ | `function-forward-call`、`function-arity`、`recursive-factorial`、`mutual-recursion` | §5 |
| `return`（含空返回与嵌套块） | ✅ | `explicit-empty-return-null`、`return-from-nested-block`、`return-through-each` | §5 |
| `record` 声明、构造与字段 | ✅ | `record-fields-accept-any-values`、`record-field-declaration-order`、`record-field-mutation-and-alias`、`duplicate-record-declaration` | §3、§4.3 |
| `dict` 字面量与下标读写 | ✅ | `dict-display-insertion-order`、`dict-index-assign-new`、`dict-missing-key-read`、`dict-bad-key-null` | §3、§4.4 |
| `import ... as ...` | ✅ | `module-simple-alias-call`、`module-multi-level-relative-import`、`module-missing-dependency-no-partial-output`、`module-import-after-top-level-item` | §9 |
| `attempt` / `recover` / `finally` | ✅ | `throw-string-recovered`、`finally-on-normal-flow`、`recover-nearest-handler`、`finally-overrides-body-return` | §10.1、§10.2、§10.6 |
| `throw`（字符串与 Error 值） | ✅ | `throw-string-recovered`、`throw-in-function-propagates`、`throw-null-is-error` | §10.6 |
| `spawn`（并发任务） | ✅ | `spawn-join-return`、`spawn-no-args`、`spawn-nested`、`check-spawn-undefined` | §11.2 |
| `--` 后的程序实参 | ✅ | `args-arity`、`args-boundaries`、`cli-args-require-separator`、`cli-double-separator-data` | §6 |

## 五、课程任务 2 三点要求 → 证据

| 课程要求 | 仓库证据 | 复算命令 |
|---|---|---|
| 用 LWT 测试 LWT | `fn expect(cond, name)` 和统计逻辑都由 LWT 实现。另有 430 个黑盒 `.lwt` 文件，含辅助模块。 | `python tools/onsite_demo.py 3` |
| 五项基本功能与扩展 | 共 **77 行**：38 行原生自测 + 2 行补充核查 + 24 行内置函数 + 13 行语法。代表用例列使用 JSON 的 `id`，不一定等于文件名。 | `python -m unittest tests.test_lwt_selftest.LwtSelfTestSuiteTests -v` |
| 一个命令逐项输出并汇总 | 38 项原生自测和 404 项公开 CLI 黑盒分别计数；轨迹专项和 Python 单测另跑。 | `python tools/onsite_demo.py --all-tests` |

从项目根目录抽查跨模块用例：`python tools/run_tests.py --case module-simple-alias-call --case module-multi-level-relative-import`。检查矩阵：`python tools/check_project_integrity.py --require-all-referenced`。Windows 本机可将 `python` 换成 `py -3.13`。

## 六、没有做的事（如实）

- 本清单**不是**形式化证明：它证明「清单里的每一项都有可执行证据」，不证明「语言没有其它缺陷」。缺陷发现依赖黑盒边界用例与 19 条语义变异探针（[`reports/s54-closeout/mutation-report.json`](../reports/s54-closeout/mutation-report.json)）。
- 自测的「基本输入」项需要一行标准输入；直接运行 `.lwt` 而不提供输入时该项会打印 `[FAIL]`，这是**有意的降级**（不会中断整套测试），一键命令 `python tools/run_selftest.py` 会自动提供 `42\n`。
- 并发在自测里只做最小形态（`spawn`/`join`/通道收发），完整交错语义由 48 项并发黑盒与有界模型检查负责，见[并发契约卡](concurrency.md)。
