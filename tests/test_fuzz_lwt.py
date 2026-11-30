"""S59: the seeded fuzzer is reproducible, its oracle catches crashes, and every
generated pathological program is handled by the current interpreter.

The full campaigns (current branch vs v0.3.0 on the same mutants) are evidence
in reports/s59-fuzz/; these tests keep the tool honest in a few seconds.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import fuzz_lwt  # noqa: E402


class MutantTests(unittest.TestCase):
    def test_same_seed_same_mutants(self) -> None:
        files = fuzz_lwt.corpus()
        self.assertGreater(len(files), 400)
        names = {path.name for path in files}
        self.assertIn("雪 helpers.lwt", names, "non-ASCII names with spaces belong to the corpus")
        self.assertIn("math helpers.lwt", names)
        first = fuzz_lwt.mutants(files, 5, 40)
        self.assertEqual(first, fuzz_lwt.mutants(files, 5, 40))
        self.assertNotEqual(first, fuzz_lwt.mutants(files, 6, 40))

    def test_sweep_covers_every_kind_at_every_depth(self) -> None:
        sweep = fuzz_lwt.sweep_cases(fuzz_lwt.corpus())
        labels = [op for _, op, _ in sweep]
        self.assertEqual(len(labels), len(fuzz_lwt.KINDS) * len(fuzz_lwt.DEPTHS))
        self.assertEqual({label.split(":")[1] for label in labels}, set(fuzz_lwt.KINDS))
        self.assertEqual(labels, [op for _, op, _ in fuzz_lwt.sweep_cases(fuzz_lwt.corpus())])

    def test_every_kind_has_a_generator(self) -> None:
        for kind in fuzz_lwt.KINDS:
            label, text = fuzz_lwt.generate(kind, 3)
            self.assertTrue(label.startswith(f"pathological:{kind}:"))
            self.assertTrue(text.endswith("\n"))
        with self.assertRaises(ValueError):
            fuzz_lwt.generate("nope", 1)


class OracleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory(prefix="lwt-fuzz-test-")  # outside the repository
        self.path = Path(self._folder.name) / "case.lwt"

    def tearDown(self) -> None:
        self._folder.cleanup()

    def test_ordinary_outcomes_are_not_crashes(self) -> None:
        for text, status in (('emit "ok";\n', "exit:0"), ("emit (1;\n", "exit:2"), ("emit 1 / 0;\n", "exit:3")):
            outcome = fuzz_lwt.check_case(self.path, text, run=True, timeout=30)
            self.assertEqual(outcome.crashes, {}, text)
            self.assertEqual(outcome.run, status, text)

    def test_every_pathological_kind_at_its_deepest_is_handled(self) -> None:
        # S58 regression through the fuzzer's own oracle: on v0.3.0 the deep
        # kinds leaked tracebacks and the task kinds hung (reports/s59-fuzz/).
        for kind in fuzz_lwt.KINDS:
            label, text = fuzz_lwt.generate(kind, max(fuzz_lwt.DEPTHS))
            outcome = fuzz_lwt.check_case(self.path, text, run=True, timeout=30, must_terminate=True)
            self.assertEqual(outcome.crashes, {}, label)
            self.assertIn(outcome.run, {"exit:0", "exit:2", "exit:3"}, label)

    def test_a_non_lwt_exception_in_process_is_a_crash(self) -> None:
        with mock.patch.object(fuzz_lwt, "parse", side_effect=RecursionError("deep")):
            outcome = fuzz_lwt.check_case(self.path, "emit 1;\n", run=False, timeout=5)
        self.assertEqual(list(outcome.crashes), ["parse:RecursionError"])
        self.assertEqual(outcome.static, "CRASH@parse")

    def test_a_front_end_crash_does_not_hide_a_language_service_crash(self) -> None:
        with mock.patch.object(fuzz_lwt, "parse", side_effect=RecursionError("deep")), \
                mock.patch.object(fuzz_lwt.LanguageService, "symbols", side_effect=KeyError("put")):
            outcome = fuzz_lwt.check_case(self.path, "emit 1;\n", run=False, timeout=5)
        self.assertEqual(sorted(outcome.crashes), ["lsp:KeyError", "parse:RecursionError"])
        self.assertEqual(outcome.static, "CRASH@parse+lsp")

    def test_a_language_service_exception_is_a_crash(self) -> None:
        with mock.patch.object(fuzz_lwt.LanguageService, "hover", side_effect=KeyError("join")):
            outcome = fuzz_lwt.check_case(self.path, "let x = 1;\nemit x;\n", run=False, timeout=5)
        self.assertEqual(list(outcome.crashes), ["lsp:KeyError"])

    def test_diagnostic_shape(self) -> None:
        self.assertTrue(fuzz_lwt.DIAGNOSTIC.match("a.lwt:1:6: SyntaxError: source nesting too deep for this interpreter"))
        self.assertTrue(fuzz_lwt.DIAGNOSTIC.match("lwt: CliError: missing source"))
        self.assertFalse(fuzz_lwt.DIAGNOSTIC.match("RecursionError: maximum recursion depth exceeded"))

    def test_minimise_keeps_only_the_line_that_matters(self) -> None:
        text = "\n".join(f"emit {i};" for i in range(9)) + "\nemit BOOM;\nemit 10;"

        original = fuzz_lwt.scan

        def scan(source: str, path: str | None = None):
            if "BOOM" in source:
                raise RuntimeError("boom")
            return original(source, path)

        with mock.patch.object(fuzz_lwt, "scan", new=scan):
            small = fuzz_lwt.minimise(self.path, text, "scan:RuntimeError", run=False, timeout=5)
        self.assertEqual(small, "emit BOOM;")

    def test_scrub_removes_local_paths(self) -> None:
        dirty = f"{fuzz_lwt.ROOT}\\lwt\\parser.py and {tempfile.gettempdir()}\\x.lwt and {Path.home()}"
        clean = fuzz_lwt._scrub(dirty)
        for private in (str(fuzz_lwt.ROOT), tempfile.gettempdir(), str(Path.home())):
            self.assertNotIn(private, clean)


class CampaignTests(unittest.TestCase):
    def test_short_campaign_is_clean_and_reproducible(self) -> None:
        with tempfile.TemporaryDirectory(prefix="lwt-fuzz-out-") as folder:
            summary = fuzz_lwt.campaign(3, 12, run=True, timeout=10, out=Path(folder))
            again = fuzz_lwt.campaign(3, 12, run=False)
            written = (Path(folder) / "summary.json").read_text(encoding="utf-8")
        self.assertEqual(summary["schema"], "lwt-fuzz/1")
        self.assertEqual(summary["executed_cases"], 12)
        self.assertEqual(summary["crash_count"], 0, summary["crashes"])
        self.assertEqual(summary["mutant_digest"], again["mutant_digest"])
        self.assertEqual(json.loads(written)["mutant_digest"], summary["mutant_digest"])
        for private in (str(ROOT), tempfile.gettempdir(), str(Path.home())):
            self.assertNotIn(private.replace("\\", "\\\\"), written)

    def test_committed_evidence_shows_the_contrast(self) -> None:
        current = json.loads((ROOT / "reports/s59-fuzz/current/summary.json").read_text(encoding="utf-8"))
        old = json.loads((ROOT / "reports/s59-fuzz/v0.3.0/summary.json").read_text(encoding="utf-8"))
        self.assertEqual(current["mutant_digest"], old["mutant_digest"], "same seed, same corpus, same mutants")
        # The committed campaign is reproducible from the committed tree.
        plan = fuzz_lwt.sweep_cases(fuzz_lwt.corpus()) + fuzz_lwt.mutants(fuzz_lwt.corpus(), current["seed"],
                                                                            current["planned_cases"] - current["sweep_cases"])
        self.assertEqual(fuzz_lwt.plan_digest(plan), current["mutant_digest"])
        self.assertEqual(current["crash_count"], 0)
        self.assertTrue(current["sweep"] and old["sweep"], "the committed contrast includes the full sweep")
        found = {crash["signature"] for crash in old["crashes"]}
        # Every defect S57/S58 fixed, rediscovered by the same mutants on v0.3.0.
        for signature in ("lsp:KeyError", "check:AttributeError", "parse:RecursionError",
                          "check:RecursionError", "run:traceback", "run:hang"):
            self.assertIn(signature, found)
        for path in sorted((ROOT / "reports/s59-fuzz").rglob("*")):
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                for private in ("AppData", str(Path.home()), Path.home().as_posix(), Path.home().name):
                    self.assertNotIn(private, text, f"{path.relative_to(ROOT)} leaks a local path")

    def test_usage_errors(self) -> None:
        result = subprocess.run([sys.executable, "tools/fuzz_lwt.py", "--cases", "0"], cwd=ROOT,
                                capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)


class HostStageTests(unittest.TestCase):
    """S60: --host runs fixed programs interrupted and with output closed."""

    def test_program_list(self) -> None:
        programs = fuzz_lwt.host_programs()
        self.assertEqual(len(programs), len(fuzz_lwt.HOST_PROGRAMS) + len(fuzz_lwt.KINDS) * len(fuzz_lwt.HOST_DEPTHS))
        for label, _, conditions in programs:
            never_ends = label.split(":", 1)[1] in fuzz_lwt.NEVER_ENDS
            self.assertEqual(conditions, ("interrupt",) if never_ends else ("interrupt", "closed"), label)

    def test_judge(self) -> None:
        judge = fuzz_lwt._judge_host
        self.assertIsNone(judge("interrupt", 130, "lwt: interrupted\n")[1])
        self.assertIsNone(judge("closed", 3, "p.lwt:3:5: RuntimeError: could not write standard output\n")[1])
        self.assertIsNone(judge("interrupt", 0, "")[1], "a program may end before the interrupt")
        self.assertEqual(judge("interrupt", 130, "something else\n")[1], "host-interrupt:no-diagnostic")
        self.assertEqual(judge("closed", 130, "lwt: interrupted\n")[1], "host-closed:exit130")
        self.assertEqual(judge("interrupt", 3221225786, "KeyboardInterrupt\n")[1], "host-interrupt:exit3221225786")
        self.assertEqual(judge("closed", 0, "Exception ignored on flushing sys.stdout:\nOSError\n")[1],
                         "host-closed:traceback")
        self.assertEqual(judge("closed", 1, "Traceback (most recent call last):\nOSError\n")[1],
                         "host-closed:traceback")

    def test_a_long_stderr_is_not_mistaken_for_a_hang(self) -> None:
        # The first S60 draft waited for the child before reading stderr; a
        # child writing a few hundred KB blocked on the full pipe forever.
        real = subprocess.Popen
        child = "import sys; sys.stderr.write('x' * 300000 + '\\np.lwt:1:1: SyntaxError: deep\\n'); sys.exit(2)"

        def popen(args, **kwargs):  # noqa: ANN001, ANN003 - mirrors Popen
            return real([sys.executable, "-c", child], **kwargs)

        with tempfile.TemporaryDirectory(prefix="lwt-host-") as folder, \
                mock.patch.object(fuzz_lwt.subprocess, "Popen", side_effect=popen):
            status, signature, _ = fuzz_lwt.run_closed_output(Path(folder) / "x.lwt", timeout=20)
        self.assertEqual((status, signature), ("exit:2", None))

    def test_host_stage_on_this_tree_is_clean(self) -> None:
        summary = fuzz_lwt.campaign(1, 0, host=True, timeout=10)
        self.assertEqual(summary["host_runs"], 51)
        self.assertEqual(summary["crash_count"], 0, summary["crashes"])
        self.assertEqual(summary["host_outcomes"].get("interrupt exit:130"), len(fuzz_lwt.NEVER_ENDS))

    def test_committed_evidence(self) -> None:
        base = ROOT / "reports" / "s60-host"
        current = json.loads((base / "current" / "summary.json").read_text(encoding="utf-8"))
        s59 = json.loads((base / "s59" / "summary.json").read_text(encoding="utf-8"))
        old = json.loads((base / "v0.3.0" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(current["crash_count"], 0)
        expected = {"host-interrupt:traceback", "host-interrupt:hang", "host-closed:traceback"}
        self.assertEqual({crash["signature"] for crash in s59["crashes"]}, expected,
                         "the S59 fuzzer could not see these: it never interrupted or closed anything")
        self.assertLessEqual(expected, {crash["signature"] for crash in old["crashes"]})
        self.assertIn("host-closed:hang", (base / "NOTE.md").read_text(encoding="utf-8"),
                      "the v0.3.0 tool artefact is explained next to the evidence")
        for path in base.rglob("*"):
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                self.assertNotIn(str(Path.home()), text, path)
                self.assertNotIn("AppData", text, path)

    def test_zero_random_cases_only_next_to_a_fixed_stage(self) -> None:
        self.assertEqual(fuzz_lwt.main(["--cases", "0"]), 2)
        with mock.patch.object(fuzz_lwt, "campaign", return_value={
                "seed": 1, "executed_cases": 0, "planned_cases": 0, "crash_count": 0, "cli_outcomes": {},
                "elapsed_s": 0.0, "mutant_digest": "0" * 64, "crashes": []}) as run:
            self.assertEqual(fuzz_lwt.main(["--cases", "0", "--host"]), 0)
        self.assertTrue(run.call_args.kwargs["host"])


if __name__ == "__main__":
    unittest.main()
