"""Architecture guard for the LWT repository (S59).

Several documents make claims about how the interpreter is put together:
"--check does not execute the program", "the language server never runs the
analysed source", "a program without spawn never loads lwt.concurrency",
"the Python front-ends run LWT only through ``python -m lwt``", "the MCP
server is a thin wrapper around the public CLI". Each of those is a fact
about the import graph, so this tool checks them there instead of trusting
prose.

It parses every ``lwt/*.py`` (and the Python files under ``app/``) with the
standard ``ast`` module and classifies each internal import edge:

* ``eager``  - executed when the importing module is loaded;
* ``lazy``   - inside a function body, executed only when that code runs;
* ``typing`` - inside ``if TYPE_CHECKING:``, never executed.

Every module of the ``lwt`` package must be listed in ``MODULES`` with a
layer and a one-line role; an unlisted module is a violation, so adding a
module forces a decision about where it belongs.

Usage::

    python tools/check_architecture.py                  # check rules, exit 0/1
    python tools/check_architecture.py --format json    # machine-readable report
    python tools/check_architecture.py --table          # print the module table
    python tools/check_architecture.py --check-doc docs/architecture.md
    python tools/check_architecture.py --write-doc docs/architecture.md

Exit codes: 0 all rules hold (and the document block is current); 1 a rule is
violated or the document block is stale; 2 usage or I/O error.
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass, field
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "lwt"

# Layers from the bottom up. A module may import modules of its own layer or
# of lower layers; never upward.
LAYERS: tuple[tuple[str, str], ...] = (
    ("base", "错误类型、数值与签名表等无依赖的叶子模块"),
    ("frontend", "源码 → token → AST → 模块图；只读源码，不执行"),
    ("engines", "在 AST 上工作的三台引擎：静态检查、求值与调度、执行档案"),
    ("services", "面向编辑器/调试器的服务层，不直接面对进程 I/O"),
    ("entries", "进程入口：命令行、LSP、DAP、调试器与 MCP"),
)
LAYER_RANK = {name: rank for rank, (name, _) in enumerate(LAYERS)}

MODULES: dict[str, tuple[str, str]] = {
    "errors": ("base", "LwtError、SourceLocation 与诊断格式"),
    "_decimal": ("base", "整数字面量的十进制解码"),
    "builtin_signatures": ("base", "内置函数名与参数个数的唯一来源"),
    "_sched_support": ("base", "调度策略解析与 splitmix64，供 CLI 与调度器共用"),
    "lexer": ("frontend", "词法分析"),
    "ast_nodes": ("frontend", "AST 节点定义"),
    "parser": ("frontend", "递归下降语法分析；嵌套过深转为 SyntaxError"),
    "modules": ("frontend", "静态模块图：import 解析、命名空间、限定调用解析"),
    "analyzer": ("engines", "--check 静态检查器（STC/E-SPAWN 诊断）"),
    "runtime": ("engines", "树遍历求值器与 REPL 会话"),
    "concurrency": ("engines", "单令牌协作调度器、通道、轨迹记录与重放"),
    "observability": ("engines", "--profile 执行档案收集"),
    "profile_schema": ("engines", "执行档案 JSON 的校验与合并"),
    "language_service": ("services", "LSP 的诊断、悬停、跳转与符号"),
    "lsp_documents": ("services", "LSP 文档与 UTF-16 位置换算"),
    "lsp_protocol": ("services", "LSP Content-Length 帧"),
    "debugger_core": ("services", "断点、单步与调用栈控制（CLI 调试器与 DAP 共用）"),
    "dap_protocol": ("services", "DAP 帧"),
    "cli": ("entries", "python -m lwt：运行、--check、--profile、--repl 与调度开关"),
    "__main__": ("entries", "python -m lwt 的入口转发"),
    "__init__": ("entries", "包元数据（__version__）"),
    "debugger": ("entries", "python -m lwt.debugger 终端调试器"),
    "dap_server": ("entries", "python -m lwt.dap_server，VS Code 原生调试"),
    "lsp_server": ("entries", "python -m lwt.lsp_server，stdio 语言服务"),
    "mcp_server": ("entries", "python -m lwt.mcp_server，给 Agent 的 MCP 接口"),
}

# Rules that are claims made elsewhere in the repository.
NEVER_EXECUTES = ("analyzer", "language_service", "lsp_documents", "lsp_protocol", "lsp_server")
EXECUTION = ("runtime", "concurrency", "debugger_core", "observability")
FRONTEND = ("lexer", "ast_nodes", "parser", "modules")
APP_ALLOWED = ("errors", "lexer", "ast_nodes", "parser")  # static use only


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    kind: str  # eager | lazy | typing
    line: int


@dataclass
class Report:
    edges: list[Edge] = field(default_factory=list)
    app_imports: list[tuple[str, str, int]] = field(default_factory=list)  # (file, module, line)
    violations: list[dict] = field(default_factory=list)
    checks: dict[str, bool] = field(default_factory=dict)

    def fail(self, rule: str, message: str) -> None:
        self.violations.append({"rule": rule, "message": message})


def _is_type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _internal_targets(node: ast.Import | ast.ImportFrom, *, inside_package: bool, modules: set[str]) -> list[str]:
    """Names of ``lwt`` submodules an import statement refers to.

    Relative imports count only for files inside the ``lwt`` package
    (``inside_package``); in ``app/`` they name the application's own modules.
    ``from . import name`` where ``name`` is not a module file (for example
    ``__version__``) is an attribute of the package, i.e. of ``__init__``.
    """

    found: list[str] = []
    if isinstance(node, ast.ImportFrom):
        if node.level == 1 and inside_package:
            if node.module:
                found.append(node.module.split(".")[0])
            else:  # from . import x
                found.extend(alias.name if alias.name in modules else "__init__" for alias in node.names)
        elif node.level == 0 and node.module:
            parts = node.module.split(".")
            if parts[0] == PACKAGE:
                if len(parts) > 1:
                    found.append(parts[1])
                else:  # from lwt import x
                    found.extend(alias.name if alias.name in modules else "__init__" for alias in node.names)
    else:
        for alias in node.names:
            parts = alias.name.split(".")
            if parts[0] == PACKAGE and len(parts) > 1:
                found.append(parts[1])
    return found


def collect_imports(path: Path, modules: set[str], *, inside_package: bool = True) -> list[tuple[str, str, int]]:
    """(target, kind, line) for each internal import in one file."""

    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    result: list[tuple[str, str, int]] = []

    def visit(node: ast.AST, kind: str) -> None:
        for child in ast.iter_child_nodes(node):
            child_kind = kind
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                child_kind = "lazy" if kind == "eager" else kind
            if isinstance(child, ast.If) and _is_type_checking(child.test):
                for item in child.body:
                    visit_statement(item, "typing")
                for item in child.orelse:
                    visit_statement(item, kind)
                continue
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                for target in _internal_targets(child, inside_package=inside_package, modules=modules):
                    result.append((target, kind, child.lineno))
                continue
            visit(child, child_kind)

    def visit_statement(statement: ast.stmt, kind: str) -> None:
        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            for target in _internal_targets(statement, inside_package=inside_package, modules=modules):
                result.append((target, kind, statement.lineno))
        else:
            wrapper = ast.Module(body=[statement], type_ignores=[])
            visit(wrapper, kind)

    visit(tree, "eager")
    return result


def _closure(start: str, graph: dict[str, set[str]]) -> set[str]:
    seen: set[str] = set()
    stack = [start]
    while stack:
        node = stack.pop()
        for nxt in graph.get(node, ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _find_cycle(graph: dict[str, set[str]]) -> list[str] | None:
    colour: dict[str, int] = {}
    path: list[str] = []

    def dfs(node: str) -> list[str] | None:
        colour[node] = 1
        path.append(node)
        for nxt in sorted(graph.get(node, ())):
            if colour.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt]
            if colour.get(nxt) is None:
                found = dfs(nxt)
                if found:
                    return found
        path.pop()
        colour[node] = 2
        return None

    for node in sorted(graph):
        if colour.get(node) is None:
            found = dfs(node)
            if found:
                return found
    return None


def analyse(root: Path = ROOT) -> Report:
    report = Report()
    package_dir = root / PACKAGE
    present = sorted(p.stem for p in package_dir.glob("*.py"))

    unlisted = [name for name in present if name not in MODULES]
    stale = [name for name in MODULES if name not in present]
    for name in unlisted:
        report.fail("classified", f"lwt/{name}.py has no layer in tools/check_architecture.py MODULES")
    for name in stale:
        report.fail("classified", f"MODULES lists {name} but lwt/{name}.py does not exist")
    report.checks["classified"] = not unlisted and not stale

    resolvable = True
    for name in present:
        for target, kind, line in collect_imports(package_dir / f"{name}.py", set(present)):
            if target == name:
                continue
            report.edges.append(Edge(name, target, kind, line))
            if target not in present:
                resolvable = False
                report.fail("resolvable", f"lwt/{name}.py:{line} imports lwt.{target}, which does not exist")
    report.checks["resolvable"] = resolvable

    # 1. Layering: never import upward.
    ok = True
    for edge in report.edges:
        if edge.source not in MODULES or edge.target not in MODULES:
            continue
        src_layer, dst_layer = MODULES[edge.source][0], MODULES[edge.target][0]
        if LAYER_RANK[dst_layer] > LAYER_RANK[src_layer]:
            ok = False
            report.fail("layering", f"lwt/{edge.source}.py:{edge.line} ({src_layer}) imports {edge.target} ({dst_layer}), a higher layer")
    report.checks["layering"] = ok

    runtime_graph: dict[str, set[str]] = {}
    for edge in report.edges:
        if edge.kind != "typing":
            runtime_graph.setdefault(edge.source, set()).add(edge.target)

    # 2. No import cycles among imports that can actually execute.
    cycle = _find_cycle(runtime_graph)
    if cycle:
        report.fail("acyclic", "import cycle: " + " -> ".join(cycle))
    report.checks["acyclic"] = cycle is None

    # 3. The static checker and the language server can never reach the evaluator.
    ok = True
    for name in NEVER_EXECUTES:
        reach = _closure(name, runtime_graph) & set(EXECUTION)
        if reach:
            ok = False
            report.fail("never-executes", f"{name} can reach {sorted(reach)}; --check / LSP must not execute source")
    report.checks["never-executes"] = ok

    # 4. The front-end is pure: it reaches neither execution nor any tool.
    ok = True
    allowed = {n for n, (layer, _) in MODULES.items() if layer in ("base", "frontend")}
    for name in FRONTEND:
        reach = (_closure(name, runtime_graph) & set(MODULES)) - allowed  # unknown targets: see resolvable
        if reach:
            ok = False
            report.fail("frontend-pure", f"{name} reaches {sorted(reach)} outside base/frontend")
    report.checks["frontend-pure"] = ok

    # 5. lwt.concurrency is loaded lazily only (S44: a program without spawn
    #    never imports it), and the scheduler does not know the evaluator.
    eager_into = [e for e in report.edges if e.target == "concurrency" and e.kind == "eager"]
    for edge in eager_into:
        report.fail("lazy-concurrency", f"lwt/{edge.source}.py:{edge.line} imports concurrency at module load")
    scheduler_reach = _closure("concurrency", runtime_graph) & {"runtime", "analyzer", "cli"}
    if scheduler_reach:
        report.fail("lazy-concurrency", f"concurrency reaches {sorted(scheduler_reach)}; the scheduler must not depend on the evaluator")
    report.checks["lazy-concurrency"] = not eager_into and not scheduler_reach

    # 6. The MCP server is a thin wrapper around the public CLI.
    mcp = sorted({e.target for e in report.edges if e.source == "mcp_server" and e.kind != "typing"})
    if mcp:
        report.fail("mcp-via-cli", f"mcp_server imports {mcp}; it must call python -m lwt instead")
    report.checks["mcp-via-cli"] = not mcp

    # 7. The core does not depend on applications, tools or tests.
    ok = True
    for name in present:
        tree = ast.parse((package_dir / f"{name}.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
                for module in names:
                    if module.split(".")[0] in ("app", "tools", "tests"):
                        ok = False
                        report.fail("core-independent", f"lwt/{name}.py:{node.lineno} imports {module}")
    report.checks["core-independent"] = ok

    # 8. Python front-ends run LWT only through the public CLI: they may use
    #    the front-end for static inspection, never the evaluator.
    ok = True
    for path in sorted((root / "app").rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        for target, kind, line in collect_imports(path, set(present), inside_package=False):
            report.app_imports.append((rel, target, line))
            if target not in APP_ALLOWED:
                ok = False
                report.fail("apps-via-cli", f"{rel}:{line} imports lwt.{target}; applications run LWT through python -m lwt")
    report.checks["apps-via-cli"] = ok
    return report


# ---------------------------------------------------------------------------
# The module table that docs/architecture.md embeds.
# ---------------------------------------------------------------------------
DOC_BEGIN = "<!-- check_architecture:table:begin (generated by tools/check_architecture.py --write-doc; do not edit) -->"
DOC_END = "<!-- check_architecture:table:end -->"


def table(report: Report) -> str:
    by_source: dict[str, dict[str, set[str]]] = {}
    for edge in report.edges:
        by_source.setdefault(edge.source, {}).setdefault(edge.kind, set()).add(edge.target)
    lines = [
        "| 层 | 模块 | 职责 | 模块加载时导入 | 函数内懒导入 |",
        "|---|---|---|---|---|",
    ]
    for layer, _ in LAYERS:
        for name, (module_layer, role) in MODULES.items():
            if module_layer != layer:
                continue
            kinds = by_source.get(name, {})
            eager = ", ".join(f"`{t}`" for t in sorted(kinds.get("eager", ()))) or "—"
            lazy = ", ".join(f"`{t}`" for t in sorted(kinds.get("lazy", set()) - kinds.get("eager", set()))) or "—"
            lines.append(f"| {layer} | `{name}` | {role} | {eager} | {lazy} |")
    rules = ", ".join(f"`{name}`" for name in report.checks)
    lines += ["", f"规则（{len(report.checks)} 条，全部由工具检查）：{rules}。"]
    return "\n".join(lines)


def _doc_parts(text: str) -> tuple[str, str, str] | None:
    start = text.find(DOC_BEGIN)
    end = text.find(DOC_END)
    if start < 0 or end < start:
        return None
    return text[: start + len(DOC_BEGIN)], text[start + len(DOC_BEGIN): end], text[end:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the LWT layering rules against the import graph.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--table", action="store_true", help="print the generated module table and exit")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check-doc", metavar="MD", help="fail if the generated block in MD is stale")
    group.add_argument("--write-doc", metavar="MD", help="rewrite the generated block in MD")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2

    try:
        report = analyse()
    except (OSError, SyntaxError) as exc:
        print(f"check_architecture: {exc}", file=sys.stderr)
        return 2

    if args.table:
        print(table(report))
        return 0 if not report.violations else 1

    doc_ok = True
    doc_note = ""
    target = args.check_doc or args.write_doc
    if target:
        path = Path(target)
        if not path.is_absolute():
            path = ROOT / path
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"check_architecture: {exc}", file=sys.stderr)
            return 2
        parts = _doc_parts(text)
        if parts is None:
            print(f"check_architecture: {target} has no generated block markers", file=sys.stderr)
            return 2
        fresh = "\n" + table(report) + "\n"
        if args.write_doc:
            if parts[1] != fresh:
                path.write_text(parts[0] + fresh + parts[2], encoding="utf-8", newline="\n")
                doc_note = f"rewrote the module table in {target}"
            else:
                doc_note = f"module table in {target} already current"
        else:
            doc_ok = parts[1] == fresh
            doc_note = f"module table in {target} is {'current' if doc_ok else 'STALE: run --write-doc'}"

    edges = {kind: sum(1 for e in report.edges if e.kind == kind) for kind in ("eager", "lazy", "typing")}
    if args.format == "json":
        print(json.dumps({
            "schema": "lwt-architecture/1",
            "modules": len(MODULES),
            "edges": edges,
            "app_imports": [{"file": f, "module": m, "line": n} for f, m, n in report.app_imports],
            "checks": report.checks,
            "violations": report.violations,
            "doc": doc_note or None,
            "doc_current": doc_ok,
        }, ensure_ascii=False, indent=2))
    else:
        for name, passed in report.checks.items():
            print(f"[{'PASS' if passed else 'FAIL'}] {name}")
        for violation in report.violations:
            print(f"  {violation['rule']}: {violation['message']}")
        print(f"modules={len(MODULES)} eager={edges['eager']} lazy={edges['lazy']} typing={edges['typing']} "
              f"app_imports={len(report.app_imports)} violations={len(report.violations)}")
        if doc_note:
            print(doc_note)
    return 0 if not report.violations and doc_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
