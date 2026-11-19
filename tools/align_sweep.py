"""Stack-alignment sweep: time LWT programs at every position of CPython's
frame data stack within one 16 KiB chunk (S57).

Why this tool exists
--------------------
CPython 3.11 to 3.13.12 keeps Python frames in 16 KiB chunks
(``DATA_STACK_CHUNK_SIZE`` in ``Python/pystate.c``) and frees a chunk as soon
as the first frame in it returns (``_PyThreadState_PopFrame`` calls
``_PyObject_VirtualFree``). When a hot call of the tree-walking interpreter
sits exactly on a chunk boundary, every call maps a fresh chunk and every
return unmaps it again, and the same LWT program runs several times slower.
Which call lands on the boundary depends only on how deep the Python stack
already is when ``execute()`` starts, so a single wall-clock number measures
that luck as much as the code. Upstream: python/cpython#142183, fixed by
caching one chunk per thread state (3.13.13 for the 3.13 line). CPython 3.10
has no frame data stack at all.

The sweep starts ``execute()`` under 0, STEP, 2*STEP, ... MAX_PAD extra Python
frames (the default spans more than one chunk) and keeps the best of several
passes at every depth; the passes run one after another over all depths, so a
burst of background load cannot inflate a single depth in every pass. The
minimum over all depths is the cost of the code at a good alignment, the
spread (max/min) is the size of the effect on this interpreter. stdout must be
identical at every depth: alignment may change speed, never behaviour.

    python tools/align_sweep.py --case NAME="PROGRAM [ARGS...]" [--case ...]
                                [--rev REV] [--python EXE] [--label LABEL]
                                [--max-pad 150] [--step 10] [--repeats 3]
                                [--out DIR]
    python tools/align_sweep.py --compare BASE.json NEW.json [--out DIR]

Programs are always read from the working tree (repository-relative paths).
``--rev`` exports ``lwt/`` of a Git revision with ``git archive`` into a
temporary folder and measures that runtime; ``--python`` measures under
another interpreter. Every measurement runs in a fresh worker process. The
evidence never records the interpreter path or any absolute path.

Exit codes: 0 ok; 2 usage, unknown revision or unreadable evidence; 3 a
program failed or its stdout changed with the alignment.
"""

from __future__ import annotations

import argparse
import io
import json
import platform
import re
import shlex
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "lwt-align-sweep/1"
COMPARE_SCHEMA = "lwt-align-compare/1"
SLOW_FACTOR = 1.6  # a depth this much slower than the best one is reported
UPSTREAM = "https://github.com/python/cpython/issues/142183"

Case = tuple[str, str, list[str]]


class UsageError(ValueError):
    """A problem with the command line or the inputs (exit 2)."""


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested directly)
# ---------------------------------------------------------------------------
def parse_case(spec: str) -> Case:
    """``NAME=PROGRAM ARGS...`` -> (name, program, args). Paths use ``/``."""

    name, separator, rest = spec.partition("=")
    name = name.strip()
    if not separator or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise UsageError(f'--case expects NAME="PROGRAM [ARGS...]", got {spec!r}')
    try:
        words = shlex.split(rest)
    except ValueError as exc:
        raise UsageError(f"--case {name}: {exc}") from None
    if not words:
        raise UsageError(f"--case {name}: no program given")
    return name, words[0], words[1:]


def depths(max_pad: int, step: int) -> list[int]:
    if step < 1 or max_pad < 0:
        raise UsageError("--step must be >= 1 and --max-pad >= 0")
    return list(range(0, max_pad + 1, step))


def summarize(per_depth: dict[int, float]) -> dict[str, Any]:
    """Statistics of one case over all depths (milliseconds)."""

    values = list(per_depth.values())
    low = min(values)
    return {
        "min_ms": round(low, 3),
        "median_ms": round(statistics.median(values), 3),
        "max_ms": round(max(values), 3),
        "spread": round(max(values) / low, 3) if low > 0 else None,
        "depth0_ms": round(per_depth[0], 3) if 0 in per_depth else None,
        "best_depth": min(per_depth, key=lambda depth: (per_depth[depth], depth)),
        "slow_depths": [depth for depth, value in sorted(per_depth.items()) if value > SLOW_FACTOR * low],
    }


def python_note(version: str) -> str:
    """What is known about gh-142183 for this interpreter version."""

    parts = tuple(int(part) for part in re.findall(r"\d+", version)[:3])
    if parts < (3, 11):
        return "no frame data stack (CPython <= 3.10): not affected"
    if parts[:2] == (3, 13):
        if parts >= (3, 13, 13):
            return "3.13.13+: one chunk cached per thread (gh-142183 fixed)"
        return "3.13 before 3.13.13: chunk freed on every boundary return (gh-142183)"
    if parts[:2] in ((3, 11), (3, 12)):
        return "3.11/3.12: chunked frame data stack without a chunk cache (gh-142183)"
    return "check the CPython changelog for gh-142183"


def _at_depth(depth: int, action: Callable[[], Any]) -> Any:
    """Call ``action`` under ``depth`` extra Python frames."""

    if depth == 0:
        return action()
    return _at_depth(depth - 1, action)


def measure(cases: Sequence[Case], depth_list: Sequence[int], repeats: int, warmups: int = 2) -> dict[str, Any]:
    """Run every case at every depth; uses whatever ``lwt`` is importable.

    Returns per-depth best times plus the reference stdout hash per case.
    Raises RuntimeError if a program fails or its stdout changes.
    """

    import hashlib

    from lwt.modules import load_module_graph
    from lwt.runtime import execute

    loaded = []
    for name, program, args in cases:
        loaded.append((name, program, tuple(args), load_module_graph(program)))

    def once(entry: tuple) -> tuple[float, str]:
        _name, program, args, graph = entry
        sink = io.StringIO()
        started = time.perf_counter_ns()
        execute(graph.entry.program, io.BytesIO(b""), sink, args, module_graph=graph, source_path=program)
        return (time.perf_counter_ns() - started) / 1e6, sink.getvalue()

    reference: dict[str, str] = {}
    for entry in loaded:
        for _ in range(max(warmups, 1)):
            _ms, reference[entry[0]] = once(entry)
    best: dict[str, dict[int, float]] = {entry[0]: {} for entry in loaded}
    for _ in range(repeats):
        for depth in depth_list:
            for entry in loaded:
                ms, out = _at_depth(depth, lambda entry=entry: once(entry))
                if out != reference[entry[0]]:
                    raise RuntimeError(f"stdout of case {entry[0]!r} changed at depth {depth}")
                previous = best[entry[0]].get(depth)
                best[entry[0]][depth] = ms if previous is None else min(previous, ms)
    result = {}
    for name, program, args, _graph in loaded:
        per_depth = best[name]
        result[name] = {
            "program": program,
            "args": list(args),
            "stdout_sha256": hashlib.sha256(reference[name].encode("utf-8")).hexdigest(),
            "per_depth": [{"depth": depth, "ms": round(per_depth[depth], 3)} for depth in depth_list],
            **summarize(per_depth),
        }
    return result


def compare(base: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Speed-up of ``new`` over ``base`` per common case (>1 means faster)."""

    def ratio(a: float | None, b: float | None) -> float | None:
        return round(a / b, 3) if a and b else None

    rows = {}
    for name in base["cases"]:
        if name not in new["cases"]:
            continue
        a, b = base["cases"][name], new["cases"][name]
        rows[name] = {
            "best_alignment": ratio(a["min_ms"], b["min_ms"]),
            "median_over_depths": ratio(a["median_ms"], b["median_ms"]),
            "single_depth0": ratio(a["depth0_ms"], b["depth0_ms"]),
            "same_stdout": a["stdout_sha256"] == b["stdout_sha256"],
        }
    return {
        "schema": COMPARE_SCHEMA,
        "base": base["label"],
        "new": new["label"],
        "same_python": base["python"]["version"] == new["python"]["version"],
        "cases": rows,
        "note": "best_alignment compares each side at its own best depth and is the figure to quote; "
                "single_depth0 is what one fixed-depth measurement would have reported",
    }


# ---------------------------------------------------------------------------
# Worker (runs in a fresh process, prints one JSON document)
# ---------------------------------------------------------------------------
def _worker(config_text: str) -> int:
    config = json.loads(config_text)
    lwt_root = config["lwt_root"]
    sys.path.insert(0, lwt_root)
    payload: dict[str, Any] = {"python": {"version": platform.python_version(),
                                          "implementation": platform.python_implementation()}}
    try:
        import lwt

        origin = Path(lwt.__file__).resolve()
        if Path(lwt_root).resolve() not in origin.parents:
            raise RuntimeError("imported lwt from an unexpected location")
        payload["lwt_version"] = getattr(lwt, "__version__", None)
        cases = [(name, program, list(args)) for name, program, args in config["cases"]]
        payload["cases"] = measure(cases, config["depths"], config["repeats"], config["warmups"])
        payload["ok"] = True
    except Exception as exc:  # reported, not raised: the parent decides the exit code
        payload["ok"] = False
        payload["error"] = f"{type(exc).__name__}: {exc}"
    sys.stdout.write(json.dumps(payload))
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------
def _export_runtime(rev: str, folder: Path) -> str:
    sha = subprocess.run(["git", "rev-parse", "--verify", f"{rev}^{{commit}}"], cwd=REPO_ROOT,
                         capture_output=True, text=True, check=False)
    if sha.returncode != 0:
        raise UsageError(f"--rev {rev}: not a commit in this repository")
    archive = subprocess.run(["git", "archive", "--format=tar", sha.stdout.strip(), "lwt"], cwd=REPO_ROOT,
                             capture_output=True, check=False)
    if archive.returncode != 0:
        raise UsageError(f"--rev {rev}: git archive failed: {archive.stderr.decode('utf-8', 'replace').strip()}")
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        try:
            tar.extractall(folder, filter="data")
        except TypeError:  # Python without extraction filters
            tar.extractall(folder)  # noqa: S202 - our own git archive
    return sha.stdout.strip()


def _label(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text).strip("_") or "sweep"


def _markdown(doc: dict[str, Any]) -> str:
    runtime = doc["runtime"]
    lines = [
        f"# Stack-alignment sweep: {doc['label']}",
        "",
        f"`{doc['tool']}`; runtime `{runtime['rev']}`"
        + (f" ({runtime['commit'][:7]})" if runtime.get("commit") else "")
        + f", lwt {doc.get('lwt_version')}; Python {doc['python']['version']} ({doc['python']['note']}); "
        f"depths {doc['settings']['depths'][0]}..{doc['settings']['depths'][-1]} step "
        f"{doc['settings']['step']}, best of {doc['settings']['repeats']} passes; {doc['generated_at_utc']}.",
        "",
        "| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for name, row in doc["cases"].items():
        slow = ", ".join(str(depth) for depth in row["slow_depths"]) or "none"
        lines.append(f"| {name} | {row['min_ms']} | {row['median_ms']} | {row['max_ms']} | {row['spread']} | "
                     f"{row['depth0_ms']} | {slow} |")
    lines += ["", "Per depth (ms):", "", "| depth | " + " | ".join(doc["cases"]) + " |",
              "|---:|" + "---:|" * len(doc["cases"])]
    for index, depth in enumerate(doc["settings"]["depths"]):
        cells = [str(row["per_depth"][index]["ms"]) for row in doc["cases"].values()]
        lines.append(f"| {depth} | " + " | ".join(cells) + " |")
    lines += ["", f"stdout was identical at every depth for every case. Background: {UPSTREAM}."]
    return "\n".join(lines) + "\n"


def _compare_markdown(doc: dict[str, Any]) -> str:
    lines = [
        f"# Speed-up {doc['new']} over {doc['base']}",
        "",
        f"Same interpreter on both sides: {doc['same_python']}. {doc['note']}.",
        "",
        "| case | at best alignment | median over depths | single depth 0 | same stdout |",
        "|---|---:|---:|---:|---|",
    ]
    for name, row in doc["cases"].items():
        lines.append(f"| {name} | {row['best_alignment']}x | {row['median_over_depths']}x | "
                     f"{row['single_depth0']}x | {row['same_stdout']} |")
    return "\n".join(lines) + "\n"


def _write(out: Path, stem: str, doc: dict[str, Any], markdown: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{stem}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8", newline="\n")
    (out / f"{stem}.md").write_text(markdown, encoding="utf-8", newline="\n")


def _sweep(ns: argparse.Namespace) -> int:
    if not ns.case:
        raise UsageError("give at least one --case NAME=\"PROGRAM [ARGS...]\" (or --compare)")
    cases = [parse_case(spec) for spec in ns.case]
    names = [name for name, _program, _args in cases]
    if len(set(names)) != len(names):
        raise UsageError("case names must be unique")
    for _name, program, _args in cases:
        if not (REPO_ROOT / program).is_file():
            raise UsageError(f"program not found in the working tree: {program}")
    if ns.repeats < 1:
        raise UsageError("--repeats must be >= 1")
    depth_list = depths(ns.max_pad, ns.step)
    python = ns.python or sys.executable
    with tempfile.TemporaryDirectory(prefix="lwt-align-") as folder:
        commit = None
        lwt_root = str(REPO_ROOT)
        if ns.rev:
            commit = _export_runtime(ns.rev, Path(folder))
            lwt_root = folder
        config = {"lwt_root": lwt_root, "cases": cases, "depths": depth_list,
                  "repeats": ns.repeats, "warmups": ns.warmups}
        try:
            worker = subprocess.run([python, str(Path(__file__).resolve()), "--worker", json.dumps(config)],
                                    cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8",
                                    timeout=ns.timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"align_sweep: worker did not run: {exc}", file=sys.stderr)
            return 3
    try:
        payload = json.loads(worker.stdout)
    except json.JSONDecodeError:
        print(f"align_sweep: worker exited {worker.returncode}: {worker.stderr.strip()[-600:]}", file=sys.stderr)
        return 3
    if not payload.get("ok"):
        print(f"align_sweep: {payload.get('error')}", file=sys.stderr)
        return 3
    version = payload["python"]["version"]
    label = _label(ns.label or f"{ns.rev or 'worktree'}-py{version}")
    doc = {
        "schema": SCHEMA,
        "tool": "python tools/align_sweep.py",
        "label": label,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime": {"rev": ns.rev or "worktree", "commit": commit},
        "lwt_version": payload.get("lwt_version"),
        "python": {**payload["python"], "note": python_note(version)},
        "platform": platform.system(),
        "settings": {"depths": depth_list, "step": ns.step, "repeats": ns.repeats, "warmups": ns.warmups,
                     "slow_factor": SLOW_FACTOR},
        "cases": payload["cases"],
        "upstream": UPSTREAM,
    }
    markdown = _markdown(doc)
    if ns.out:
        _write(Path(ns.out), label, doc, markdown)
    print(markdown, end="")
    return 0


def _compare(ns: argparse.Namespace) -> int:
    documents = []
    for path in ns.compare:
        try:
            document = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise UsageError(f"cannot read {path}: {exc}") from None
        if document.get("schema") != SCHEMA:
            raise UsageError(f"{path} is not an align_sweep result")
        documents.append(document)
    doc = compare(*documents)
    markdown = _compare_markdown(doc)
    if ns.out:
        _write(Path(ns.out), _label(f"compare-{doc['base']}-vs-{doc['new']}"), doc, markdown)
    print(markdown, end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--case", action="append", default=[], help='NAME="PROGRAM [ARGS...]" (repeatable)')
    parser.add_argument("--rev", default=None, help="measure lwt/ from this Git revision (default: working tree)")
    parser.add_argument("--python", default=None, help="interpreter for the worker (default: this one)")
    parser.add_argument("--label", default=None, help="file stem of the evidence (default: REV-pyVERSION)")
    parser.add_argument("--max-pad", type=int, default=150)
    parser.add_argument("--step", type=int, default=10)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--warmups", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=1800)
    parser.add_argument("--out", default=None, help="write LABEL.json and LABEL.md here")
    parser.add_argument("--compare", nargs=2, metavar=("BASE", "NEW"), help="compare two sweep results")
    parser.add_argument("--worker", default=None, help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    if ns.worker is not None:
        return _worker(ns.worker)
    try:
        return _compare(ns) if ns.compare else _sweep(ns)
    except UsageError as exc:
        print(f"align_sweep: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
