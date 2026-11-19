"""S57 stack-alignment sweep (tools/align_sweep.py).

The tool exists because CPython 3.11-3.13.12 frees a 16 KiB frame data stack
chunk on every return across a chunk boundary (python/cpython#142183), so one
wall-clock number of a tree-walking interpreter partly measures how deep the
Python stack happened to be. These tests pin the arithmetic of the summary
and the comparison, the worker isolation (--rev really measures the exported
runtime) and the evidence hygiene (no absolute paths, no interpreter path).
Timing values themselves are never asserted.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import align_sweep  # noqa: E402


def tool(*arguments: str, timeout: float = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "tools/align_sweep.py", *arguments],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=timeout, check=False,
    )


class AlignSweepPureTests(unittest.TestCase):
    def test_case_specs_and_depths(self) -> None:
        self.assertEqual(align_sweep.parse_case("a=bench/x.lwt 5 --mode inline"),
                         ("a", "bench/x.lwt", ["5", "--mode", "inline"]))
        self.assertEqual(align_sweep.parse_case("hello=examples/guide/hello.lwt"),
                         ("hello", "examples/guide/hello.lwt", []))
        for bad in ("noequals", "=bench/x.lwt", "a b=bench/x.lwt", "a=", 'a="unterminated'):
            with self.subTest(bad=bad), self.assertRaises(align_sweep.UsageError):
                align_sweep.parse_case(bad)
        self.assertEqual(align_sweep.depths(30, 10), [0, 10, 20, 30])
        with self.assertRaises(align_sweep.UsageError):
            align_sweep.depths(30, 0)

    def test_summary_reports_best_alignment_spread_and_slow_depths(self) -> None:
        summary = align_sweep.summarize({0: 30.0, 10: 31.0, 20: 120.0, 30: 29.0, 40: 47.0})
        self.assertEqual(summary["min_ms"], 29.0)
        self.assertEqual(summary["median_ms"], 31.0)
        self.assertEqual(summary["max_ms"], 120.0)
        self.assertEqual(summary["spread"], round(120 / 29, 3))
        self.assertEqual(summary["depth0_ms"], 30.0)
        self.assertEqual(summary["best_depth"], 30)
        self.assertEqual(summary["slow_depths"], [20, 40], "120 and 47 exceed 1.6 x 29; 30 and 31 do not")

    def test_compare_quotes_each_side_at_its_own_best_alignment(self) -> None:
        def doc(label: str, version: str, best: float, median: float, depth0: float) -> dict:
            row = {"min_ms": best, "median_ms": median, "depth0_ms": depth0, "stdout_sha256": "same"}
            return {"label": label, "python": {"version": version}, "cases": {"w": row, f"only-{label}": row}}

        result = align_sweep.compare(doc("before", "3.13.7", 100.0, 110.0, 176.0), doc("after", "3.13.7", 75.0, 80.0, 59.0))
        self.assertEqual(result["schema"], "lwt-align-compare/1")
        self.assertTrue(result["same_python"])
        self.assertEqual(list(result["cases"]), ["w"], "only cases measured on both sides are compared")
        row = result["cases"]["w"]
        self.assertEqual(row["best_alignment"], round(100 / 75, 3))
        self.assertEqual(row["median_over_depths"], round(110 / 80, 3))
        self.assertEqual(row["single_depth0"], round(176 / 59, 3))
        self.assertTrue(row["same_stdout"])

    def test_python_notes_name_the_affected_versions(self) -> None:
        self.assertIn("not affected", align_sweep.python_note("3.10.21"))
        self.assertIn("gh-142183", align_sweep.python_note("3.13.7"))
        self.assertIn("fixed", align_sweep.python_note("3.13.13"))
        self.assertIn("fixed", align_sweep.python_note("3.13.15"))
        self.assertIn("without a chunk cache", align_sweep.python_note("3.11.16"))

    def test_committed_s57_evidence_supports_the_report(self) -> None:
        base = ROOT / "reports" / "s57-align"

        def load(name: str) -> dict:
            return json.loads((base / f"{name}.json").read_text(encoding="utf-8"))

        affected, fixed = load("s44-after-py3.13.7"), load("s44-after-py3.13.15")
        self.assertGreater(max(row["spread"] for row in affected["cases"].values()), 2.5,
                           "3.13.7 shows the chunk-boundary slowdown")
        self.assertLess(max(row["spread"] for row in fixed["cases"].values()), 1.6, "3.13.15 does not")
        for version in ("3.13.7", "3.13.15", "3.10.21"):
            compared = load(f"compare-s44-before-py{version}-vs-s44-after-py{version}")
            self.assertTrue(compared["same_python"])
            for name, row in compared["cases"].items():
                with self.subTest(version=version, case=name):
                    self.assertTrue(row["same_stdout"])
                    self.assertGreater(row["best_alignment"], 1.15, "S44 still clears its 15% gate")
                    if version.startswith("3.13"):
                        self.assertLess(row["best_alignment"], 1.5, "the reported 2.992x is not reproducible")
        modes = load("gold-modes-py3.13.15")["cases"]
        self.assertLess(modes["inline"]["min_ms"], modes["barrier"]["min_ms"],
                        "on a fixed interpreter the task machinery costs time, it does not save it")
        for document in map(load, ("s44-before-py3.13.7", "gold-modes-py3.13.7")):
            text = json.dumps(document, ensure_ascii=False)
            self.assertNotIn(str(ROOT), text)
            self.assertNotIn("AppData", text)

    def test_measure_keeps_stdout_identical_at_every_depth(self) -> None:
        result = align_sweep.measure([("arith", "bench/arithmetic.lwt", ["200"])], [0, 15, 30], repeats=1, warmups=1)
        row = result["arith"]
        self.assertEqual([item["depth"] for item in row["per_depth"]], [0, 15, 30])
        self.assertLessEqual(row["min_ms"], row["median_ms"])
        self.assertLessEqual(row["median_ms"], row["max_ms"])
        self.assertEqual(len(row["stdout_sha256"]), 64)


class AlignSweepCliTests(unittest.TestCase):
    def test_worktree_sweep_writes_portable_evidence(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lwt align 对齐 ") as folder:
            result = tool("--case", "arith=bench/arithmetic.lwt 200", "--max-pad", "20", "--step", "20",
                          "--repeats", "1", "--warmups", "1", "--label", "smoke", "--out", folder)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("| arith |", result.stdout)
            data = json.loads((Path(folder) / "smoke.json").read_text(encoding="utf-8"))
            self.assertTrue((Path(folder) / "smoke.md").is_file())
        self.assertEqual(data["schema"], "lwt-align-sweep/1")
        self.assertEqual(data["runtime"], {"rev": "worktree", "commit": None})
        self.assertEqual(data["settings"]["depths"], [0, 20])
        self.assertEqual(data["python"]["version"], ".".join(map(str, sys.version_info[:3])))
        text = json.dumps(data, ensure_ascii=False)
        for private in (str(ROOT), ROOT.as_posix(), sys.executable, str(Path(sys.executable).parent)):
            self.assertNotIn(private, text)

    def test_rev_measures_the_exported_runtime(self) -> None:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
        with tempfile.TemporaryDirectory() as folder:
            result = tool("--rev", "HEAD", "--case", "hello=examples/guide/hello.lwt", "--max-pad", "0",
                          "--repeats", "1", "--warmups", "1", "--label", "head", "--out", folder)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads((Path(folder) / "head.json").read_text(encoding="utf-8"))
        self.assertEqual(data["runtime"], {"rev": "HEAD", "commit": head.stdout.strip()})
        text = json.dumps(data, ensure_ascii=False)
        for private in (tempfile.gettempdir(), Path(tempfile.gettempdir()).as_posix()):
            self.assertNotIn(private, text, "the export folder is not part of the evidence")

    def test_usage_errors_and_failing_programs(self) -> None:
        cases = (
            ([], "at least one --case"),
            (["--case", "bad spec"], "--case expects"),
            (["--case", "x=nope/missing.lwt"], "program not found"),
            (["--case", "x=examples/guide/hello.lwt", "--case", "x=examples/guide/hello.lwt"], "unique"),
            (["--case", "x=examples/guide/hello.lwt", "--rev", "no-such-revision-s57"], "not a commit"),
            (["--compare", "nope-a.json", "nope-b.json"], "cannot read"),
        )
        for arguments, message in cases:
            with self.subTest(arguments=arguments):
                result = tool(*arguments)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        with tempfile.TemporaryDirectory(prefix="lwt align fail ") as folder:  # never inside the repository
            failing = Path(folder) / "fails.lwt"
            failing.write_text('emit "before";\nfail("on purpose");\n', encoding="utf-8")
            result = tool("--case", f"f='{failing.as_posix()}'", "--max-pad", "0", "--repeats", "1")
        self.assertEqual(result.returncode, 3)
        self.assertIn("on purpose", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_compare_cli_reads_two_sweeps(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            for label in ("a", "b"):
                result = tool("--case", "hello=examples/guide/hello.lwt", "--max-pad", "0", "--repeats", "1",
                              "--warmups", "1", "--label", label, "--out", folder)
                self.assertEqual(result.returncode, 0, result.stderr)
            compared = tool("--compare", str(Path(folder) / "a.json"), str(Path(folder) / "b.json"), "--out", folder)
            self.assertEqual(compared.returncode, 0, compared.stderr)
            data = json.loads((Path(folder) / "compare-a-vs-b.json").read_text(encoding="utf-8"))
        self.assertEqual((data["base"], data["new"]), ("a", "b"))
        self.assertTrue(data["cases"]["hello"]["same_stdout"])


if __name__ == "__main__":
    unittest.main()
