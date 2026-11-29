"""S58: deeply nested source never leaks a Python traceback.

Spec section 7: an implementation must not leak a Python traceback, and when
the host call stack limit is reached it must become an LWT error; no fixed
language-level depth is promised. Up to S57 the recursive-descent parser hit
CPython's default limit at about 58 nested parentheses (and ~100 nested array
literals or calls, ~500 nested blocks, ~1000 unary operators), and the static
checker and language server on a long operator chain: every CLI path printed
a RecursionError traceback and exited 1.

Every case runs through the public CLI (subprocess) except the language
server, which is exercised through its Python API like its other tests.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lwt.language_service import LanguageService

REPO_ROOT = Path(__file__).resolve().parents[1]

SOURCES = {
    "parentheses": "emit " + "(" * 300 + "1" + ")" * 300 + ";\n",
    "array_literals": "emit len(" + "[" * 300 + "]" * 300 + ");\n",
    "calls": "fn f(x) {\n    return x;\n}\nemit " + "f(" * 300 + "1" + ")" * 300 + ";\n",
    "blocks": "".join("when (true) {\n" for _ in range(1500)) + "emit 1;\n" + "}\n" * 1500,
    "unary": "emit " + "-" * 3000 + "1;\n",
}
LONG_CHAIN = "emit " + " + ".join(["1"] * 3000) + ";\n"
MODES = ((), ("--check",), ("--check", "--format=json"))


def _run(source: str, *flags: str) -> subprocess.CompletedProcess[bytes]:
    with tempfile.TemporaryDirectory(prefix="lwt-deep-") as folder:
        path = Path(folder) / "deep.lwt"
        path.write_text(source, encoding="utf-8", newline="\n")
        return subprocess.run(
            [sys.executable, "-m", "lwt", *flags, str(path)],
            cwd=REPO_ROOT, capture_output=True, timeout=120, check=False,
        )


class DeepNestingCliTests(unittest.TestCase):
    def test_deep_nesting_is_a_located_syntax_error_everywhere(self) -> None:
        for name, source in SOURCES.items():
            for flags in MODES:
                with self.subTest(case=name, flags=flags):
                    result = _run(source, *flags)
                    self.assertNotIn(b"Traceback", result.stderr)
                    self.assertNotIn(b"RecursionError", result.stderr + result.stdout)
                    self.assertEqual(result.returncode, 2, result.stderr[-400:])
                    text = (result.stdout if "--format=json" in flags else result.stderr).decode("utf-8")
                    self.assertIn("SyntaxError", text)
                    self.assertIn("source nesting too deep for this interpreter", text)

    def test_long_operator_chain_runs_or_fails_cleanly(self) -> None:
        checked = _run(LONG_CHAIN, "--check")
        self.assertEqual(checked.returncode, 2, checked.stderr[-400:])
        self.assertIn(b"StaticError[STC050]", checked.stderr)
        self.assertIn(b"deep.lwt:1:1:", checked.stderr)
        ran = _run(LONG_CHAIN)
        self.assertEqual(ran.returncode, 3)
        self.assertTrue(ran.stderr.endswith(b"RuntimeError: host recursion limit reached\n"), ran.stderr)
        with tempfile.TemporaryDirectory(prefix="lwt-deep-profile-") as folder:
            profiled = _run(LONG_CHAIN, "--profile", str(Path(folder) / "profile.json"))
        self.assertEqual(profiled.returncode, 4)
        self.assertIn(b"CliError: program nested too deeply to profile", profiled.stderr)
        for result in (checked, ran, profiled):
            self.assertNotIn(b"Traceback", result.stderr)

    def test_moderate_nesting_still_works(self) -> None:
        result = _run("emit " + "(" * 40 + "6 * 7" + ")" * 40 + ";\n")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"42\n", b""))
        blocks = _run("".join("when (true) {\n" for _ in range(200)) + "emit 7;\n" + "}\n" * 200)
        self.assertEqual((blocks.returncode, blocks.stdout), (0, b"7\n"))


class DeepNestingLanguageServerTests(unittest.TestCase):
    def test_language_server_reports_instead_of_crashing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lwt-deep-ls-") as folder:
            for name, source in (("parentheses", SOURCES["parentheses"]), ("chain", LONG_CHAIN)):
                with self.subTest(case=name):
                    path = Path(folder) / f"{name}.lwt"
                    path.write_text(source, encoding="utf-8", newline="\n")
                    service = LanguageService()
                    service.open_document(path.as_uri(), "lwt", 1, source)
                    published = service.analyze_open_documents()
                    messages = [item["message"] for items in published.values() for item in items]
                    self.assertTrue(any("nesting too deep" in message for message in messages), messages)
                    service.hover(path.as_uri(), 0, 1)
                    service.definition(path.as_uri(), 0, 1)
                    service.symbols(path.as_uri())


if __name__ == "__main__":
    unittest.main()
