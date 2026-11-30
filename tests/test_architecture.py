"""S59: the architecture guard holds on the real tree and catches injected violations.

``tools/check_architecture.py`` turns claims such as "--check does not execute
the program" into import-graph rules. A guard that never fails proves nothing,
so each rule is also exercised on a throwaway copy of ``lwt/`` and ``app/``
(outside the repository) with one violation injected.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_architecture  # noqa: E402


def _tool(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "tools/check_architecture.py", *args],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120, check=False,
    )


class RealTreeTests(unittest.TestCase):
    def test_every_rule_holds_on_the_repository(self) -> None:
        report = check_architecture.analyse()
        self.assertEqual(report.violations, [])
        self.assertEqual(len(report.checks), 10)
        self.assertTrue(all(report.checks.values()), report.checks)

    def test_architecture_document_table_is_current(self) -> None:
        result = _tool("--check-doc", "docs/architecture.md")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("is current", result.stdout)

    def test_documented_claims_are_what_the_graph_says(self) -> None:
        report = check_architecture.analyse()
        eager = {(e.source, e.target) for e in report.edges if e.kind == "eager"}
        lazy = {(e.source, e.target) for e in report.edges if e.kind == "lazy"}
        self.assertIn(("runtime", "concurrency"), lazy, "runtime loads the scheduler only when a program spawns")
        self.assertNotIn(("runtime", "concurrency"), eager)
        self.assertFalse(any(src == "mcp_server" for src, _ in eager | lazy))
        self.assertEqual(sorted({m for _, m, _ in report.app_imports}), ["ast_nodes", "lexer", "parser"])

    def test_cli_reports_rules_and_usage_errors(self) -> None:
        ok = _tool()
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertEqual(ok.stdout.count("[PASS]"), 10)
        bad = _tool("--check-doc", "README.md")  # no generated block there
        self.assertEqual(bad.returncode, 2)
        self.assertNotIn("Traceback", bad.stderr)


class InjectedViolationTests(unittest.TestCase):
    """Each rule must turn red when its claim is broken."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory(prefix="lwt-arch-")  # outside the repository
        self.root = Path(self._folder.name)
        shutil.copytree(ROOT / "lwt", self.root / "lwt", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "app", self.root / "app",
                        ignore=lambda folder, names: [n for n in names if n == "__pycache__" or (
                            not n.endswith(".py") and not (Path(folder) / n).is_dir())])

    def tearDown(self) -> None:
        self._folder.cleanup()

    def _append(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.write_text(path.read_text(encoding="utf-8") + "\n" + text + "\n", encoding="utf-8")

    def _failed(self) -> set[str]:
        report = check_architecture.analyse(self.root)
        return {name for name, passed in report.checks.items() if not passed}

    def test_baseline_copy_is_clean(self) -> None:
        self.assertEqual(self._failed(), set())

    def test_checker_reaching_the_evaluator(self) -> None:
        self._append("lwt/analyzer.py", "from .runtime import execute")
        self.assertEqual(self._failed(), {"never-executes"})  # same layer, so layering itself still holds

    def test_language_service_reaching_the_debugger(self) -> None:
        self._append("lwt/language_service.py", "def _x():\n    from .debugger_core import DebugController")
        self.assertIn("never-executes", self._failed())

    def test_front_end_importing_upwards(self) -> None:
        self._append("lwt/lexer.py", "def _x():\n    from .analyzer import analyze_module_graph")
        # analyzer already imports lexer, so the back edge is also a cycle.
        self.assertEqual(self._failed(), {"layering", "frontend-pure", "acyclic"})

    def test_eager_scheduler_import(self) -> None:
        self._append("lwt/runtime.py", "from .concurrency import Scheduler")
        self.assertEqual(self._failed(), {"lazy-concurrency"})

    def test_scheduler_depending_on_the_evaluator(self) -> None:
        self._append("lwt/concurrency.py", "def _x():\n    from .runtime import execute")
        self.assertEqual(self._failed(), {"lazy-concurrency", "acyclic"})

    def test_import_cycle(self) -> None:
        self._append("lwt/cli.py", "def _x():\n    from .debugger import main")
        self.assertEqual(self._failed(), {"acyclic"})

    def test_mcp_bypassing_the_cli(self) -> None:
        self._append("lwt/mcp_server.py", "def _x():\n    from .runtime import execute")
        self.assertEqual(self._failed(), {"mcp-via-cli"})

    def test_unclassified_module(self) -> None:
        (self.root / "lwt" / "shortcut.py").write_text('"""new"""\n', encoding="utf-8")
        self.assertEqual(self._failed(), {"classified"})

    def test_core_importing_an_application(self) -> None:
        self._append("lwt/runtime.py", "def _x():\n    import app.lwt_gold")
        self.assertEqual(self._failed(), {"core-independent"})

    def test_application_calling_the_evaluator(self) -> None:
        self._append("app/lwt_gold/runner.py", "def _x():\n    from lwt.runtime import execute")
        self.assertEqual(self._failed(), {"apps-via-cli"})

    def test_application_relative_imports_are_its_own(self) -> None:
        self._append("app/lwt_gold/runner.py", "def _x():\n    from .protocol import parse")
        self.assertEqual(self._failed(), set())

    def test_type_only_import_is_not_a_load(self) -> None:
        self._append("lwt/runtime.py", "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from .concurrency import Channel")
        self.assertEqual(self._failed(), set())

    def test_missing_target(self) -> None:
        self._append("lwt/parser.py", "def _x():\n    from .nowhere import thing")
        self.assertEqual(self._failed(), {"resolvable"})


if __name__ == "__main__":
    unittest.main()
