"""S57 LWT Gold Rush: a concurrent multi-bot game written in LWT.

Every match here runs through the public ``python -m lwt`` CLI. The Python
side only checks bytes, exit codes and invariants of the emitted protocol;
it never recomputes a move, a collision or a score.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path

from app.lwt_gold.protocol import ProtocolError, parse
from app.lwt_gold.render import board_lines, summary
from app.lwt_gold.runner import Setup, run

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "app" / "lwt_gold"
POLICIES = ("fifo", "random:1", "random:7", "random:42")


def lwt(*arguments: str, timeout: float = 120) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-m", "lwt", *arguments], cwd=ROOT, capture_output=True, timeout=timeout, check=False
    )


def chosen(trace: Path) -> list[int]:
    return [d["chosen"] for d in json.loads(trace.read_text(encoding="utf-8"))["decisions"]]


class GoldRushMatches(unittest.TestCase):
    """One set of real matches, shared by the checks below."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.folder = tempfile.TemporaryDirectory(prefix="lwt gold 雪 ")
        work = Path(cls.folder.name)
        base = Setup(ticks=30)
        cls.barrier = {}
        cls.barrier_traces = {}
        for policy in POLICIES:
            trace = work / f"barrier-{policy.replace(':', '_')}.json"
            cls.barrier[policy] = run(replace(base, schedule=policy), schedule_log=str(trace))
            cls.barrier_traces[policy] = trace
        eager = Setup(ticks=60, mode="eager")
        cls.eager_trace = work / "eager-random_1.json"
        cls.eager_fifo = run(replace(eager, schedule="fifo"))
        cls.eager_random = run(replace(eager, schedule="random:1"), schedule_log=str(cls.eager_trace))
        cls.eager_setup = replace(eager, schedule="random:1")
        cls.faulty = run(Setup(ticks=30, bots=("bfs", "faulty", "wander", "greedy")))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.folder.cleanup()

    def test_barrier_stdout_is_byte_identical_across_different_interleavings(self) -> None:
        outputs = {policy: result.stdout for policy, result in self.barrier.items()}
        for policy, result in self.barrier.items():
            self.assertEqual(result.returncode, 0, (policy, result.stderr))
            self.assertEqual(result.stderr, b"")
        self.assertEqual(len(set(outputs.values())), 1, "barrier mode must not depend on the schedule")
        interleavings = {tuple(chosen(trace)) for trace in self.barrier_traces.values()}
        self.assertGreater(len(interleavings), 1, "the policies must really schedule differently")
        match = parse(outputs["fifo"].decode("utf-8"))
        self.assertEqual(len(match.frames), 31)
        self.assertEqual(match.decisions, (30, 30, 30, 30))

    def test_eager_mode_is_a_real_race_that_changes_the_result(self) -> None:
        self.assertEqual(self.eager_fifo.returncode, 0, self.eager_fifo.stderr)
        self.assertEqual(self.eager_random.returncode, 0, self.eager_random.stderr)
        fifo = parse(self.eager_fifo.stdout.decode("utf-8"))
        other = parse(self.eager_random.stdout.decode("utf-8"))
        self.assertNotEqual(fifo.end.score, other.end.score)
        orders = {frame.order for frame in other.frames[1:]}
        self.assertGreater(len(orders), 1, "eager frames record the arrival order")

    def test_eager_witness_replays_exactly_and_a_tampered_trace_is_refused(self) -> None:
        replayed = run(self.eager_setup, schedule_replay=str(self.eager_trace))
        self.assertEqual(replayed.returncode, 0, replayed.stderr)
        self.assertEqual(replayed.stdout, self.eager_random.stdout)
        document = json.loads(self.eager_trace.read_text(encoding="utf-8"))
        decision = next(d for d in document["decisions"] if len(d["ready"]) >= 2)
        decision["chosen"] = next(task for task in decision["ready"] if task != decision["chosen"])
        tampered = Path(self.folder.name) / "tampered.json"
        tampered.write_text(json.dumps(document), encoding="utf-8")
        refused = run(self.eager_setup, schedule_replay=str(tampered))
        self.assertEqual(refused.returncode, 4)
        self.assertIn(b"CliError", refused.stderr)
        self.assertNotIn(b"Traceback", refused.stderr)

    def test_faulty_bot_is_retired_and_the_match_goes_on(self) -> None:
        self.assertEqual(self.faulty.returncode, 0, self.faulty.stderr)
        self.assertEqual(self.faulty.stderr, b"")
        match = parse(self.faulty.stdout.decode("utf-8"))
        self.assertEqual(len(match.crashes), 1)
        crash = match.crashes[0]
        self.assertEqual((crash.tick, crash.bot), (13, 1))
        self.assertIn("RuntimeError: array index is out of range (bots.lwt:", crash.message)
        frozen = match.frames[13].cells[1]
        for frame in match.frames[13:]:
            self.assertEqual(frame.moves[1], "-")
            self.assertEqual(frame.cells[1], frozen)
        self.assertEqual(match.decisions, (30, 12, 30, 30))
        self.assertEqual(match.end.tick, 30)
        self.assertGreater(sum(match.end.score), 0)

    def test_emitted_frames_respect_the_game_invariants(self) -> None:
        match = parse(self.barrier["fifo"].stdout.decode("utf-8"))
        width = match.header.width
        for before, after in zip(match.frames, match.frames[1:]):
            for bot in range(match.header.bots):
                a, b = before.cells[bot], after.cells[bot]
                self.assertLessEqual(abs(a % width - b % width) + abs(a // width - b // width), 1)
                self.assertLessEqual(after.carry[bot], 3)
                banked = sum(int(e.split(":")[2]) for e in after.events if e.startswith(f"bank:{bot}:"))
                self.assertEqual(after.score[bot] - before.score[bot], banked)
                if after.cells[bot] != a:
                    self.assertNotEqual(after.moves[bot], "S")
            picks = sum(1 for e in after.events if e.startswith("pick:"))
            spawned = sum(1 for e in after.events if e.startswith("gold:"))
            self.assertEqual(len(after.gold), len(before.gold) - picks + spawned)

    def test_protocol_reader_rejects_corrupted_streams(self) -> None:
        good = self.barrier["fifo"].stdout.decode("utf-8").splitlines()
        tick2 = next(i for i, line in enumerate(good) if line.startswith("TICK|2|"))
        tick3 = tick2 + 1
        cases = {
            "frames out of order": good[:tick2] + [good[tick3], good[tick2]] + good[tick3 + 1:],
            "missing header": good[1:],
            "data after TASKS": good + ["TICK|99|-|-|-|-|-|-|-"],
            "END disagrees": [l if not l.startswith("END|") else "END|ticks|30|99,0,0,0|0" for l in good],
            "unknown record": good[:5] + ["HELLO|1"] + good[5:],
        }
        fields = good[tick2].split("|")
        cells = fields[3].split(",")
        cells[1] = cells[0]
        fields[3] = ",".join(cells)
        cases["two bots in one cell"] = good[:tick2] + ["|".join(fields)] + good[tick2 + 1:]
        for name, lines in cases.items():
            with self.subTest(name):
                with self.assertRaises(ProtocolError):
                    parse("\n".join(lines))

    def test_text_render_shows_board_and_summary(self) -> None:
        match = parse(self.faulty.stdout.decode("utf-8"))
        lines = board_lines(match, match.frames[-1])
        self.assertEqual(len(lines), match.header.height)
        self.assertTrue(all(len(line) == match.header.width for line in lines))
        board = "".join(lines)
        self.assertIn("x", board)  # the retired bot
        for letter in "ACD":
            self.assertIn(letter, board)
        text = summary(match)
        self.assertIn("winner(s):", text)
        self.assertIn("crash: bot B at tick 13", text)

    def test_tk_viewer_plays_a_recorded_match(self) -> None:
        try:
            import tkinter as tk

            root = tk.Tk()
        except Exception as exc:  # no Tk or no display
            self.skipTest(f"Tk unavailable: {exc}")
        from app.lwt_gold.ui import GoldViewer

        lines = self.faulty.stdout.decode("utf-8").splitlines()
        viewer = GoldViewer(root, launcher=lambda setup: (None, iter(lines)), poll_ms=5)
        try:
            viewer.speed.set(40)
            viewer.bots_var.set("bfs,faulty,wander,greedy")
            viewer.start()
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and (not viewer.finished or viewer.playing):
                root.update()
                time.sleep(0.005)
            self.assertTrue(viewer.finished)
            self.assertFalse(viewer.playing, "playback stops on the last frame")
            self.assertIsNone(viewer.error)
            self.assertEqual(len(viewer.match.frames), 31)
            self.assertEqual(viewer.cursor, 30)
            viewer.show(13)
            root.update()
            self.assertIn("B 崩溃", viewer.events_label.cget("text"))
            self.assertIn("已退赛", viewer.score_labels[1].cget("text"))
            self.assertEqual(len(viewer.canvas.find_withtag("bot")), 4)
            viewer.step(-1)
            self.assertEqual(viewer.cursor, 12)
            self.assertIn("胜者 A", viewer.status.cget("text"))
        finally:
            viewer.close()


class GoldRushSourcesAndCli(unittest.TestCase):
    def test_lwt_sources_pass_the_static_checker(self) -> None:
        for name in ("gold.lwt", "rules_selftest.lwt"):
            with self.subTest(name):
                result = lwt("--check", f"app/lwt_gold/{name}")
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_rules_are_tested_in_lwt_itself(self) -> None:
        result = lwt("app/lwt_gold/rules_selftest.lwt")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertEqual(lines[-1], "27/27 all passed")
        self.assertEqual(sum(line.startswith("[PASS] ") for line in lines), 27)
        self.assertFalse(any(line.startswith("[FAIL] ") for line in lines))

    def test_bad_arguments_are_usage_errors_without_stdout(self) -> None:
        arena = "app/lwt_gold/maps/arena.map"
        cases = (
            [],
            [arena, "--bots", "bfs,nope"],
            [arena, "--bots", "a,b,c,d,e"],
            [arena, "--ticks", "x"],
            [arena, "--ticks", "0"],
            [arena, "--mode", "fast"],
            [arena, "--seed", "1", "--seed", "2"],
            [arena, "--ticks"],
            [arena, "--colour", "red"],
        )
        for arguments in cases:
            with self.subTest(arguments=arguments):
                result = lwt("app/lwt_gold/gold.lwt", "--", *arguments)
                self.assertEqual(result.returncode, 3)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"RuntimeError: usage:", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)

    def test_python_cli_play_and_usage(self) -> None:
        def cli(*arguments: str) -> subprocess.CompletedProcess[bytes]:
            return subprocess.run(
                [sys.executable, "-m", "app.lwt_gold", *arguments], cwd=ROOT, capture_output=True, timeout=120
            )

        played = cli("play", "--map", "duel", "--ticks", "6")
        self.assertEqual(played.returncode, 0, played.stderr)
        self.assertIn("winner(s):", played.stdout.decode("utf-8"))
        bad = cli("play", "--bots", "nope")
        self.assertEqual(bad.returncode, 2)
        self.assertIn(b"unknown bot", bad.stderr)

    def test_committed_determinism_evidence_holds(self) -> None:
        report = json.loads((ROOT / "reports" / "s57-gold-rush" / "determinism.json").read_text(encoding="utf-8"))
        self.assertEqual(report["schema"], "lwt-gold-determinism/1")
        self.assertTrue(report["all_pass"])
        self.assertEqual(report["barrier"]["distinct_stdout"], 1)
        self.assertEqual(report["barrier"]["distinct_interleavings"], len(report["policies"]))
        self.assertGreater(report["eager"]["distinct_final_scores"], 1)
        self.assertEqual(report["witness"]["tampered_exit_code"], 4)
        self.assertTrue(report["verdict"]["barrier_equals_inline_reference"])
        self.assertNotIn("AppData", json.dumps(report))


class GoldRushReferenceHumanAndModel(unittest.TestCase):
    """The task-free inline reference, the human slot and bounded model checking."""

    def test_inline_reference_prints_the_barrier_frames_byte_for_byte(self) -> None:
        for bots in (("bfs", "greedy", "wander", "greedy"), ("bfs", "faulty", "wander", "greedy")):
            with self.subTest(bots=bots):
                barrier = run(Setup(ticks=30, bots=bots))
                inline = run(Setup(ticks=30, bots=bots, mode="inline"))
                self.assertEqual((barrier.returncode, inline.returncode), (0, 0), inline.stderr)
                b = barrier.stdout.decode("utf-8").splitlines()
                i = inline.stdout.decode("utf-8").splitlines()
                self.assertTrue(b[0].startswith("GOLD|1|barrier|") and i[0].startswith("GOLD|1|inline|"))
                self.assertEqual(b[0].split("|")[3:], i[0].split("|")[3:])
                self.assertEqual(b[1:], i[1:], "tasks and channels must add no behaviour of their own")

    def test_inline_mode_never_schedules_a_task(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder) / "inline.json"
            result = run(Setup(map_name="duel", bots=("bfs", "greedy"), ticks=5, mode="inline"), schedule_log=str(trace))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(chosen(trace), [])

    def test_human_slot_reads_one_stdin_line_per_tick(self) -> None:
        moves = ["R", "r", "D", "fly", "", "L"]  # then end of input
        for mode in ("barrier", "inline", "eager"):
            with self.subTest(mode=mode):
                result = run(Setup(bots=("human", "bfs", "greedy"), ticks=8, mode=mode), moves=moves)
                self.assertEqual(result.returncode, 0, result.stderr)
                match = parse(result.stdout.decode("utf-8"))
                self.assertEqual([frame.moves[0] for frame in match.frames[1:]], list("RRDSSLSS"))
                bad = [frame.tick for frame in match.frames if "bad-input:0" in frame.events]
                self.assertEqual(bad, [4, 5], "an unknown word or an empty line is recorded, end of input is not")
                self.assertEqual(match.decisions[0], 8, "the human column of TASKS counts input() calls")
        two = run(Setup(bots=("human", "human"), ticks=3))
        self.assertEqual(two.returncode, 3)
        self.assertIn(b"at most one human", two.stderr)

    def test_saved_match_verifies_and_an_edited_score_does_not(self) -> None:
        from app.lwt_gold.runner import verify

        result = run(Setup(bots=("human", "bfs", "greedy"), ticks=8), moves=["R", "x", "D", "D", "L"])
        self.assertEqual(result.returncode, 0, result.stderr)
        text = result.stdout.decode("utf-8")
        self.assertEqual(verify(text), (True, "verified: 8 ticks reproduced byte for byte"))
        lines = text.splitlines()
        at = next(k for k, line in enumerate(lines) if line.startswith("TICK|3|"))
        fields = lines[at].split("|")
        scores = fields[5].split(",")
        scores[1] = str(int(scores[1]) + 5)
        fields[5] = ",".join(scores)
        edited = "\n".join(lines[:at] + ["|".join(fields)] + lines[at + 1:]) + "\n"
        ok, message = verify(edited)
        self.assertFalse(ok)
        self.assertEqual(message, f"differs at line {at + 1}")
        eager = run(Setup(bots=("bfs", "greedy"), ticks=3, mode="eager"))
        ok, message = verify(eager.stdout.decode("utf-8"))
        self.assertFalse(ok)
        self.assertIn("depend on the schedule", message)

    def test_cli_saves_verifies_and_rejects_unreadable_files(self) -> None:
        def cli(*arguments: str) -> subprocess.CompletedProcess[bytes]:
            return subprocess.run(
                [sys.executable, "-m", "app.lwt_gold", *arguments], cwd=ROOT, capture_output=True, timeout=120
            )

        with tempfile.TemporaryDirectory(prefix="lwt gold 存档 ") as folder:
            saved = Path(folder) / "match.gold"
            played = cli("play", "--bots", "human,bfs", "--ticks", "4", "--moves", "rdls", "--save", str(saved))
            self.assertEqual(played.returncode, 0, played.stderr)
            checked = cli("verify", str(saved))
            self.assertEqual(checked.returncode, 0, checked.stdout)
            self.assertIn(b"reproduced byte for byte", checked.stdout)
            saved.write_text(saved.read_text(encoding="utf-8").replace("END|ticks|4|", "END|ticks|3|"), encoding="utf-8")
            broken = cli("verify", str(saved))
            self.assertEqual(broken.returncode, 2)
            self.assertNotIn(b"Traceback", broken.stderr)
            missing = cli("verify", str(Path(folder) / "nope.gold"))
            self.assertEqual(missing.returncode, 2)
            self.assertNotIn(b"Traceback", missing.stderr)
        no_human = cli("play", "--moves", "RR", "--ticks", "3")
        self.assertEqual(no_human.returncode, 2)
        self.assertIn(b"human slot", no_human.stderr)

    def test_tk_viewer_plays_the_human_slot_against_a_live_referee(self) -> None:
        try:
            import tkinter as tk

            root = tk.Tk()
        except Exception as exc:  # no Tk or no display
            self.skipTest(f"Tk unavailable: {exc}")
        from types import SimpleNamespace

        from app.lwt_gold.runner import verify
        from app.lwt_gold.ui import GoldViewer

        viewer = GoldViewer(root, poll_ms=5)
        try:
            viewer.bots_var.set("human,bfs")
            viewer.ticks_var.set("12")
            viewer.speed.set(20)
            viewer.start()
            viewer.set_human_dir("R")
            switched = False
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline and not viewer.finished:
                if not switched and len(viewer.match.frames) >= 6:
                    viewer._on_key(SimpleNamespace(widget=root, keysym="Down"))
                    switched = True
                root.update()
                time.sleep(0.005)
            self.assertTrue(viewer.finished)
            self.assertIsNone(viewer.error)
            self.assertEqual(viewer.moves_sent, 12, "exactly one stdin line per tick")
            column = "".join(frame.moves[0] for frame in viewer.match.frames[1:])
            self.assertRegex(column, r"^R+D+$", "the key press changes every later move and no earlier one")
            with tempfile.TemporaryDirectory() as folder:
                saved = Path(folder) / "live.gold"
                viewer.save_to(saved)
                self.assertTrue(verify(saved.read_text(encoding="utf-8"))[0])
        finally:
            viewer.close()

    def test_bounded_model_check_finds_no_schedule_that_changes_barrier(self) -> None:
        args = ["app/lwt_gold/maps/duel.map", "--bots", "bfs,greedy", "--ticks", "2", "--mode", "barrier"]
        expected = lwt("app/lwt_gold/gold.lwt", "--", *args)
        self.assertEqual(expected.returncode, 0, expected.stderr)
        with tempfile.TemporaryDirectory(prefix="lwt gold mc ") as folder:
            model = Path(folder) / "barrier-2t.model.json"
            model.write_text(json.dumps({
                "id": "gold-barrier-2t", "spec_refs": ["§11.3"], "max_decisions": 60, "tags": ["s57"],
                "program_args": args, "expected": {"exit": 0, "stdout": expected.stdout.decode("utf-8")},
            }), encoding="utf-8")
            out = Path(folder) / "out"
            checked = subprocess.run(
                [sys.executable, "tools/model_check_concurrency.py", "--program", "app/lwt_gold/gold.lwt",
                 "--model", str(model), "--max-runs", "2000", "--max-decisions", "60", "--time-budget", "120",
                 "--require-clean", "--out", str(out)],
                cwd=ROOT, capture_output=True, timeout=300, check=False,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr.decode("utf-8", "replace")[-800:])
            program = json.loads((out / "summary.json").read_text(encoding="utf-8"))["programs"][0]
            self.assertEqual(program["status"], "COMPLETE")
            self.assertGreater(program["runs"], 1)
            self.assertEqual((len(program["outcomes"]), program["violation_count"]), (1, 0))

    def test_committed_model_check_evidence_holds(self) -> None:
        base = ROOT / "reports" / "s57-gold-rush"
        barrier = json.loads((base / "model-check-barrier" / "summary.json").read_text(encoding="utf-8"))
        eager = json.loads((base / "model-check-eager" / "summary.json").read_text(encoding="utf-8"))
        b, e = barrier["programs"][0], eager["programs"][0]
        self.assertEqual((b["status"], len(b["outcomes"]), b["violation_count"]), ("COMPLETE", 1, 0))
        self.assertEqual(e["status"], "COMPLETE")
        self.assertGreater(len(e["outcomes"]), 1)
        self.assertGreater(e["violation_count"], 0)
        self.assertTrue(e["violations"] and all(v["replay"]["matches"] for v in e["violations"]))
        for model in ("barrier-duel", "eager-duel"):
            self.assertTrue((GOLD / "model" / f"{model}.model.json").exists())
        for document in (barrier, eager):
            text = json.dumps(document, ensure_ascii=False)
            self.assertNotIn("AppData", text)
            self.assertNotIn(str(ROOT.as_posix()), text.replace("\\\\", "/"))


if __name__ == "__main__":
    unittest.main()
