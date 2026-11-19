"""Determinism evidence for LWT Gold Rush (S57).

For each mode (barrier, eager) and each scheduling policy the referee is run
through the public CLI with ``--schedule-log``. Recording the trace matters:
it proves the policies really produced *different interleavings*, so "same
stdout" in barrier mode is a property of the program, not an accident of
every run being scheduled alike.

Then one eager run whose final score differs from fifo is replayed from its
trace (``--schedule-replay``: must be byte-identical, exit 0) and a tampered
copy of that trace is replayed (must be refused, exit 4).

Python compares bytes and digests only; every game decision is made in LWT.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from .protocol import parse
from .runner import Setup, run

SCHEMA = "lwt-gold-determinism/1"
DEFAULT_POLICIES = ("fifo", "random:1", "random:2", "random:3", "random:7", "random:42", "random:99", "random:2026")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _one(setup: Setup, policy: str, folder: Path) -> dict:
    trace = folder / f"{setup.mode}-{policy.replace(':', '_')}.json"
    started = time.perf_counter()
    result = run(replace(setup, schedule=policy), schedule_log=str(trace))
    seconds = round(time.perf_counter() - started, 3)
    row: dict = {
        "policy": policy,
        "exit_code": result.returncode,
        "seconds": seconds,
        "stdout_sha256": _sha(result.stdout),
        "stderr": result.stderr.decode("utf-8", "replace")[-400:],
    }
    if trace.exists():
        decisions = json.loads(trace.read_text(encoding="utf-8"))["decisions"]
        row["schedule_decisions"] = len(decisions)
        row["trace_choices_sha256"] = _sha(json.dumps([d["chosen"] for d in decisions]).encode())
        row["_trace_path"] = str(trace)
    if result.returncode == 0:
        match = parse(result.stdout.decode("utf-8"))
        assert match.end is not None
        row["end_scores"] = list(match.end.score)
        row["winners"] = list(match.end.winners)
    row["_stdout"] = result.stdout
    return row


def _tamper(trace_path: Path, out_path: Path) -> int | None:
    document = json.loads(trace_path.read_text(encoding="utf-8"))
    for decision in document["decisions"]:
        if len(decision["ready"]) >= 2:
            alternatives = [task for task in decision["ready"] if task != decision["chosen"]]
            decision["chosen"] = alternatives[0]
            out_path.write_text(json.dumps(document), encoding="utf-8")
            return decision["index"]
    return None


def prove(setup: Setup, policies: tuple[str, ...] = DEFAULT_POLICIES) -> dict:
    report: dict = {
        "schema": SCHEMA,
        "tool": "python -m app.lwt_gold prove",
        "setup": {"map": setup.map_name, "bots": list(setup.bots), "ticks": setup.ticks, "seed": setup.seed},
        "policies": list(policies),
    }
    with tempfile.TemporaryDirectory(prefix="lwt-gold-") as folder:
        work = Path(folder)
        for mode in ("barrier", "eager"):
            rows = [_one(replace(setup, mode=mode), policy, work) for policy in policies]
            report[mode] = {
                "runs": rows,
                "distinct_stdout": len({row["stdout_sha256"] for row in rows}),
                "distinct_interleavings": len({row.get("trace_choices_sha256") for row in rows}),
                "distinct_final_scores": len({tuple(row.get("end_scores", ())) for row in rows}),
                "all_exit_zero": all(row["exit_code"] == 0 for row in rows),
            }
        eager = report["eager"]["runs"]
        baseline = eager[0]
        witness = next((row for row in eager[1:] if row.get("end_scores") != baseline.get("end_scores")), None)
        if witness is not None:
            trace = Path(witness["_trace_path"])
            eager_setup = replace(setup, mode="eager", schedule=witness["policy"])
            replayed = run(eager_setup, schedule_replay=str(trace))
            tampered_path = work / "tampered.json"
            flipped = _tamper(trace, tampered_path)
            tampered = run(eager_setup, schedule_replay=str(tampered_path))
            report["witness"] = {
                "baseline_policy": baseline["policy"],
                "baseline_scores": baseline.get("end_scores"),
                "policy": witness["policy"],
                "scores": witness.get("end_scores"),
                "replay_exit_code": replayed.returncode,
                "replay_byte_identical": replayed.stdout == witness["_stdout"],
                "tampered_decision_index": flipped,
                "tampered_exit_code": tampered.returncode,
                "tampered_stderr": tampered.stderr.decode("utf-8", "replace").strip()[-300:],
            }
        else:
            report["witness"] = None
        # Sequential reference: no tasks at all. Only the GOLD header (which
        # names the mode) may differ from barrier's stdout.
        inline = run(replace(setup, mode="inline"))
        barrier_fifo = report["barrier"]["runs"][0]["_stdout"]
        report["inline_reference"] = {
            "exit_code": inline.returncode,
            "stdout_sha256": _sha(inline.stdout),
            "equal_to_barrier_except_header": inline.returncode == 0
            and inline.stdout.split(b"\n", 1)[1:] == barrier_fifo.split(b"\n", 1)[1:],
        }
    for mode in ("barrier", "eager"):
        for row in report[mode]["runs"]:
            row.pop("_stdout", None)
            row.pop("_trace_path", None)
    barrier, eager_summary, witness = report["barrier"], report["eager"], report["witness"]
    report["verdict"] = {
        "barrier_schedule_independent": barrier["all_exit_zero"] and barrier["distinct_stdout"] == 1,
        "barrier_equals_inline_reference": report["inline_reference"]["equal_to_barrier_except_header"],
        "interleavings_really_differed": barrier["distinct_interleavings"] > 1,
        "eager_schedule_dependent": eager_summary["distinct_final_scores"] > 1,
        "witness_replays_and_tamper_is_refused": bool(
            witness and witness["replay_exit_code"] == 0 and witness["replay_byte_identical"]
            and witness["tampered_exit_code"] == 4
        ),
    }
    report["all_pass"] = all(report["verdict"].values())
    return report


def markdown(report: dict) -> str:
    setup = report["setup"]
    lines = [
        "# LWT Gold Rush determinism evidence",
        "",
        f"Generated by `{report['tool']}`. Map `{setup['map']}`, bots `{','.join(setup['bots'])}`, "
        f"{setup['ticks']} ticks, seed {setup['seed']}. Every run went through `python -m lwt` "
        "with `--schedule=POLICY --schedule-log=...`.",
        "",
        "| mode | policy | exit | s | scheduling decisions | final scores | stdout sha256 |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for mode in ("barrier", "eager"):
        for row in report[mode]["runs"]:
            lines.append(
                f"| {mode} | `{row['policy']}` | {row['exit_code']} | {row['seconds']} | "
                f"{row.get('schedule_decisions', '-')} | {row.get('end_scores', '-')} | `{row['stdout_sha256'][:12]}` |"
            )
    lines += ["", "| mode | distinct stdout | distinct interleavings | distinct final scores |", "|---|---:|---:|---:|"]
    for mode in ("barrier", "eager"):
        s = report[mode]
        lines.append(f"| {mode} | {s['distinct_stdout']} | {s['distinct_interleavings']} | {s['distinct_final_scores']} |")
    witness = report["witness"]
    if witness:
        lines += [
            "",
            f"Eager witness: `{witness['policy']}` ends {witness['scores']} while `{witness['baseline_policy']}` ends "
            f"{witness['baseline_scores']}. Replaying its trace: exit {witness['replay_exit_code']}, "
            f"byte-identical {witness['replay_byte_identical']}. Flipping decision {witness['tampered_decision_index']} "
            f"of that trace: exit {witness['tampered_exit_code']}.",
        ]
    inline = report["inline_reference"]
    lines += [
        "",
        f"Inline reference (no tasks, bots called in id order): exit {inline['exit_code']}, stdout equal to "
        f"barrier/fifo except the GOLD header: **{inline['equal_to_barrier_except_header']}**.",
    ]
    lines += ["", "Verdict:", ""]
    lines += [f"- {key}: **{value}**" for key, value in report["verdict"].items()]
    return "\n".join(lines) + "\n"


def write(report: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "determinism.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (out_dir / "determinism.md").write_text(markdown(report), encoding="utf-8", newline="\n")
