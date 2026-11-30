"""Seeded mutation fuzzer for the whole LWT tool chain (S59).

S58 found two interpreter defects with an ad-hoc fuzzing script kept in a
temporary folder. This tool makes that search repeatable: the same seed and
case count always produce the same mutants (``mutant_digest``), so a crash
can be reproduced from the summary alone.

Each case takes a tracked ``.lwt`` file, applies a few seeded mutations (or
replaces it with a generated pathological program: deep brackets, long
operator chains, deep recursion, task chains), then runs

1. in process: ``lexer.scan`` -> ``parser.parse`` -> ``modules.load_module_graph``
   -> ``analyzer.analyze_module_graph`` -> language service (diagnostics,
   symbols, hover and definition at sampled positions);
2. through the public CLI: ``python -m lwt MUTANT -- a b`` with empty stdin
   and a timeout.

Oracle (spec section 7). A case is a **crash** when any in-process stage
raises something other than ``LwtError``, or the CLI exits outside
0/2/3/4, prints a Python traceback, or exits non-zero without a one-line
diagnostic ``path:line:col: Category: message`` / ``lwt: Category: message``
as its last stderr line. A timeout of a mutant is counted but is not a
crash: mutants may legitimately loop forever. The generated pathological
programs are known to finish in well under a second, so for them a timeout
is a crash (``run:hang``). Crashes are minimised line by line and written
to ``--out``.

Usage::

    python tools/fuzz_lwt.py --seed 1 --cases 200 --out reports/s59-fuzz
    python tools/fuzz_lwt.py --sweep --seed 1 --cases 300 --out DIR

``--sweep`` first runs every pathological kind at every depth (11 x 10 = 110
programs, deterministic) and then the seeded random cases. Random sampling
alone may by chance draw no program of some kind; the sweep guarantees that
each host limit is exercised in every run.
    python tools/fuzz_lwt.py --seed 7 --time-budget 300 --no-run --out DIR
    python OLD_TREE/tools/fuzz_lwt.py --corpus-root . --seed 1 --cases 200 --out DIR

The last form runs an exported older interpreter (``git archive REV``) on the
current repository's corpus: same seed and corpus give the same mutants
(``mutant_digest``), so two interpreters can be compared case for case.

Exit codes: 0 no crash; 1 at least one crash (see DIR/crash-*.json); 2 usage.
Nothing is written inside the repository except ``--out``; mutants live in a
temporary folder that is removed afterwards.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lwt.analyzer import analyze_module_graph  # noqa: E402
from lwt.errors import LwtError  # noqa: E402
from lwt.language_service import LanguageService  # noqa: E402
from lwt.lexer import scan  # noqa: E402
from lwt.modules import load_module_graph  # noqa: E402
from lwt.parser import parse  # noqa: E402

SCHEMA = "lwt-fuzz/1"
EXIT_CODES = {0, 2, 3, 4}
DIAGNOSTIC = re.compile(r"^(?:.+:\d+:\d+|lwt): [A-Za-z]+: .+$")
SKIP_PARTS = {".git", "dist", "node_modules", "__pycache__", ".workbuddy"}
# The fuzzer's own committed evidence (crash-*.lwt) must not feed back into the
# corpus, otherwise committing a campaign changes the next campaign's cases.
EVIDENCE_PREFIXES = ("reports/s59-fuzz/",)


def _is_evidence(relative: str) -> bool:
    """Committed fuzz output: the S59 folder, and any ``reports/**/crash-*``
    file a later campaign writes (S60), so new evidence folders need no edit."""

    return relative.startswith(EVIDENCE_PREFIXES) or (
        relative.startswith("reports/") and relative.rsplit("/", 1)[-1].startswith("crash-"))

SNIPPETS = (
    "spawn", "join(", "receive(", "send(", "channel()", "yield()", "dict{", "}", "{", "(", ")", "[", "]",
    ";", ",", ".", "=", "==", "-", "not", "and", "or", "attempt", "recover (e)", "finally", "throw",
    "return", "break;", "continue;", "each (x in ", "while (", "when (", "otherwise", "fn f(", "let ",
    "record R { a };", "m.", "null", "true", '"s"', "0", "-1", "99999999999999999999", "emit ",
    'error("C", "m")', "input()", "args()", "#", "\n",
)
LITERALS = ("-1", "0", "100000", '"x"', "null", "[]", "dict{}", "true")


def corpus(root: Path = ROOT) -> list[Path]:
    """Tracked ``.lwt`` files (git), or every ``.lwt`` outside build folders."""

    try:
        # -z: no quoting of non-ASCII names and no splitting on spaces
        # ("雪 helpers.lwt", "math helpers.lwt" are part of the corpus).
        listed = subprocess.run(["git", "ls-files", "-z", "*.lwt"], cwd=root, capture_output=True,
                                text=True, encoding="utf-8", check=True, timeout=60).stdout.split("\0")
        listed = [name for name in listed if name]
        files = [root / name for name in listed
                 if (root / name).is_file() and not _is_evidence(name)]
    except (OSError, subprocess.SubprocessError):
        files = []
    if not files:
        files = [p for p in root.rglob("*.lwt") if not SKIP_PARTS & set(p.relative_to(root).parts)
                 and not _is_evidence(p.relative_to(root).as_posix())]
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


# ---------------------------------------------------------------------------
# Mutants
# ---------------------------------------------------------------------------
KINDS = ("parens", "arrays", "blocks", "unary", "not", "calls", "chain", "recursion", "task-chain", "fan-out",
         "module-spawn")
DEPTHS = (1, 2, 10, 57, 58, 60, 100, 300, 1000, 3000)


MODULE_SPAWN_MARK = "# fuzz: needs __fuzz_module__.lwt\n"
FUZZ_MODULE = "fn twice(x) {\n    return x * 2;\n}\n"


def pathological(rng: random.Random) -> tuple[str, str]:
    kind = rng.choice(KINDS)
    depth = rng.choice(DEPTHS)
    return generate(kind, depth)


def generate(kind: str, depth: int) -> tuple[str, str]:
    """A program that is known to finish quickly, stressing one host limit."""

    if kind == "parens":
        text = "emit " + "(" * depth + "1" + ")" * depth + ";\n"
    elif kind == "arrays":
        text = "emit len(" + "[" * depth + "]" * depth + ");\n"
    elif kind == "blocks":
        text = "".join("when (true) {\n" for _ in range(depth)) + "emit 1;\n" + "}\n" * depth
    elif kind == "unary":
        text = "emit " + "-" * depth + "1;\n"
    elif kind == "not":
        text = "emit " + "not " * depth + "true;\n"
    elif kind == "calls":
        text = "fn f(x) {\n    return x;\n}\nemit " + "f(" * depth + "1" + ")" * depth + ";\n"
    elif kind == "chain":
        text = "emit " + " + ".join(["1"] * (depth * 7)) + ";\n"
    elif kind == "recursion":
        text = ("fn f(n) {\n    when (n == 0) {\n        return 0;\n    }\n    return 1 + f(n - 1);\n}\n"
                f"emit f({depth * 40});\n")
    elif kind == "task-chain":
        depth = min(depth, 300)
        text = ("fn f(n) {\n    when (n == 0) {\n        return 0;\n    }\n    return join(spawn f(n - 1)) + 1;\n}\n"
                f"emit f({depth});\n")
    elif kind == "module-spawn":
        # A task spawned from a module function (S57): the program carries its
        # own module, written next to it by check_case.
        depth = min(depth, 300)
        text = (MODULE_SPAWN_MARK + 'import "__fuzz_module__.lwt" as m;\nlet ts = [];\nlet i = 0;\n'
                f"while (i < {depth}) {{\n    push(ts, spawn m.twice(i));\n    i = i + 1;\n}}\n"
                "let s = 0;\neach (t in ts) {\n    s = s + join(t);\n}\nemit s;\n")
    elif kind == "fan-out":
        depth = min(depth, 1000)
        text = ("fn w(c) {\n    return receive(c);\n}\nlet c = channel();\nlet ts = [];\nlet i = 0;\n"
                f"while (i < {depth}) {{\n    push(ts, spawn w(c));\n    i = i + 1;\n}}\n"
                "close(c);\neach (t in ts) {\n    join(t);\n}\nemit len(ts);\n")
    else:
        raise ValueError(f"unknown pathological kind {kind!r}")
    return f"pathological:{kind}:{depth}", text


def mutate(text: str, rng: random.Random) -> tuple[str, str]:
    lines = text.split("\n")
    if rng.random() < 0.65 and len(lines) > 2:
        ops = []
        for _ in range(rng.randint(1, 3)):
            op = rng.random()
            i = rng.randrange(len(lines))
            j = rng.randrange(len(lines))
            if op < 0.3:
                lines.insert(i, lines[j]); ops.append("dup-line")
            elif op < 0.5:
                lines[i] = re.sub(r"\b[0-9]+\b", rng.choice(LITERALS), lines[i], count=1); ops.append("literal")
            elif op < 0.65:
                lines[i] = lines[i].replace("==", "!=", 1).replace("<", ">", 1); ops.append("flip")
            elif op < 0.85:
                del lines[i]; ops.append("del-line")
            else:
                lines[i] = lines[i].replace("(", "(" + rng.choice(("null, ", "[], ", "0, ", "")), 1); ops.append("arg")
            if not lines:
                lines = [""]
        return "line:" + "+".join(ops), "\n".join(lines)
    tokens = text.replace("\n", " \n ").split(" ")
    ops = []
    for _ in range(rng.randint(1, 4)):
        if not tokens:
            break
        op = rng.random()
        i = rng.randrange(len(tokens))
        if op < 0.25:
            del tokens[i]; ops.append("del-tok")
        elif op < 0.5:
            tokens.insert(i, tokens[rng.randrange(len(tokens))]); ops.append("dup-tok")
        elif op < 0.75:
            tokens.insert(i, rng.choice(SNIPPETS)); ops.append("snippet")
        else:
            j = rng.randrange(len(tokens)); tokens[i], tokens[j] = tokens[j], tokens[i]; ops.append("swap")
    return "token:" + "+".join(ops), " ".join(tokens).replace(" \n ", "\n")


def _scrub(text: str) -> str:
    """Evidence must not carry local absolute paths."""

    for real, shown in ((str(ROOT), "<interpreter>"), (ROOT.as_posix(), "<interpreter>"),
                        (tempfile.gettempdir(), "<tmp>"), (Path(tempfile.gettempdir()).as_posix(), "<tmp>"),
                        (str(Path.home()), "~"), (Path.home().as_posix(), "~")):
        text = text.replace(real, shown)
    return text


def sweep_cases(files: list[Path]) -> list[tuple[Path, str, str]]:
    """Every pathological kind at every depth, in a fixed order."""

    anchor = files[0]  # only names a working folder; the program is generated
    return [(anchor, *generate(kind, depth)) for kind in KINDS for depth in DEPTHS]


def mutants(files: list[Path], seed: int, count: int) -> list[tuple[Path, str, str]]:
    """The deterministic case list: (source file, operator, mutated text)."""

    rng = random.Random(seed)
    cache: dict[Path, str] = {}
    cases = []
    for _ in range(count):
        source = files[rng.randrange(len(files))]
        if rng.random() < 0.12:
            op, text = pathological(rng)
        else:
            if source not in cache:
                cache[source] = source.read_text(encoding="utf-8", errors="replace")
            op, text = mutate(cache[source], rng)
        cases.append((source, op, text))
    return cases


# ---------------------------------------------------------------------------
# Oracle
# ---------------------------------------------------------------------------
@dataclass
class Outcome:
    static: str            # "ok" or "LwtError@stage" or "CRASH@stage"
    run: str               # "exit:N", "timeout", "skipped" or "CRASH:..."
    crashes: dict[str, str]  # signature -> detail; a static crash does not hide a CLI crash


def static_stages(path: Path, text: str, *, hover_limit: int = 240) -> tuple[str, dict[str, str]]:
    """Run the in-process stages; return (status, {signature: detail}).

    The front-end chain (scan -> parse -> modules -> check) stops at its first
    error, but the language service always runs afterwards: it has its own
    parser invocation and its own failure modes, and a front-end crash must
    not hide them.
    """

    crashes: dict[str, str] = {}
    stage = "scan"
    try:
        tokens = scan(text, str(path))
        stage = "parse"
        parse(tokens)
        stage = "modules"
        graph = load_module_graph(str(path))
        stage = "check"
        analyze_module_graph(graph, str(path))
    except LwtError:
        status = f"LwtError@{stage}"  # the documented outcome for bad source
    except BaseException as exc:  # noqa: BLE001 - the oracle wants every other escape
        status = f"CRASH@{stage}"
        crashes[f"{stage}:{type(exc).__name__}"] = _where(exc)
    else:
        status = "ok"
    try:
        service = LanguageService()
        document = service.open_document(path.as_uri(), "lwt", 1, text)
        uri = document.uri
        service.analyze_open_documents()
        service.symbols(uri)
        probes = 0
        for line_no, line in enumerate(text.split("\n")[:60]):
            for column in range(0, min(len(line), 120), 5):
                if probes >= hover_limit:
                    break
                if line[column].isalnum() or line[column] == "_":
                    probes += 1
                    service.hover(uri, line_no, column)
                    service.definition(uri, line_no, column)
    except BaseException as exc:  # noqa: BLE001
        crashes[f"lsp:{type(exc).__name__}"] = _where(exc)
        if status.startswith("CRASH"):
            status += "+lsp"
        else:
            status = "CRASH@lsp"
    return status, crashes


def _where(exc: BaseException) -> str:
    frames = [f for f in traceback.extract_tb(exc.__traceback__) if "lwt" in Path(f.filename).parts]
    top = frames[-1] if frames else None
    place = f" at lwt/{Path(top.filename).name}:{top.lineno} {top.name}" if top else ""
    return f"{type(exc).__name__}: {_scrub(str(exc))[:160]}{place}"


def run_cli(path: Path, timeout: float, *, must_terminate: bool = False) -> tuple[str, str | None, str]:
    try:
        result = subprocess.run([sys.executable, "-m", "lwt", str(path), "--", "a", "b"], cwd=path.parent,
                                input=b"", capture_output=True, timeout=timeout, check=False,
                                env=_child_env())
    except subprocess.TimeoutExpired:
        if must_terminate:
            return "CRASH:hang", "run:hang", f"no exit within {timeout} s"
        return "timeout", None, ""
    stderr = _scrub(result.stderr.decode("utf-8", "replace"))  # before any slicing cuts a path in half
    last = stderr.rstrip("\n").split("\n")[-1] if stderr.strip() else ""
    if "Traceback (most recent call last)" in stderr:
        return "CRASH:traceback", "run:traceback", stderr[-400:]
    if result.returncode not in EXIT_CODES:
        return f"CRASH:exit{result.returncode}", f"run:exit{result.returncode}", stderr[-400:]
    if result.returncode != 0 and not DIAGNOSTIC.match(last):
        return "CRASH:no-diagnostic", "run:no-diagnostic", stderr[-400:]
    return f"exit:{result.returncode}", None, ""


# ---------------------------------------------------------------------------
# Host conditions (S60): what the environment does to a running program.
# ---------------------------------------------------------------------------
INTERRUPT_EXIT = 130
# Programs that are still running when the interrupt arrives, and programs
# that write enough output to fill a pipe buffer. Together with the generated
# pathological programs below they exercise every way a run can be stopped.
HOST_PROGRAMS = {
    "busy-loop": "let i = 0;\nwhile (true) {\n    i = i + 1;\n}\n",
    "busy-task": ("fn spin() {\n    let i = 0;\n    while (true) {\n        i = i + 1;\n    }\n    return i;\n}\n"
                  "let t = spawn spin();\nemit join(t);\n"),
    "yielding-tasks": ("fn spin() {\n    let i = 0;\n    while (true) {\n        i = i + 1;\n        yield();\n    }\n"
                       "    return i;\n}\nlet ts = [];\nlet k = 0;\nwhile (k < 20) {\n    push(ts, spawn spin());\n"
                       "    k = k + 1;\n}\neach (t in ts) {\n    join(t);\n}\n"),
    "many-lines": "let i = 0;\nwhile (i < 100000) {\n    emit i;\n    i = i + 1;\n}\n",
    "many-lines-task": ("fn lines(n) {\n    let i = 0;\n    while (i < n) {\n        emit i;\n        i = i + 1;\n    }\n"
                        "    return 0;\n}\nlet t = spawn lines(100000);\nemit join(t);\n"),
}
# These three never end by themselves (nor write anything): only the
# interrupt condition applies to them, a closed output cannot stop them.
NEVER_ENDS = ("busy-loop", "busy-task", "yielding-tasks")
HOST_DEPTHS = (10, 300)
# Runs ``python -m lwt`` of the interpreter under test after arranging a
# simulated Ctrl+C (``_thread.interrupt_main`` runs the real SIGINT handling).
# The daemon timer is cancelled when the program ends by itself, so it cannot
# fire into interpreter shutdown.
INTERRUPT_WRAPPER = (
    "import runpy, sys, threading, _thread\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "timer = threading.Timer(float(sys.argv[2]), _thread.interrupt_main)\n"
    "timer.daemon = True\n"
    "timer.start()\n"
    "sys.argv = ['lwt'] + sys.argv[3:]\n"
    "try:\n"
    "    runpy.run_module('lwt', run_name='__main__', alter_sys=True)\n"
    "finally:\n"
    "    timer.cancel()\n"
)


def host_programs() -> list[tuple[str, str, tuple[str, ...]]]:
    """The fixed host-condition program list: (label, source, conditions)."""

    both = ("interrupt", "closed")
    programs = [(f"host:{name}", text, ("interrupt",) if name in NEVER_ENDS else both)
                for name, text in HOST_PROGRAMS.items()]
    programs += [(*generate(kind, depth), both) for kind in KINDS for depth in HOST_DEPTHS]
    return programs


def _judge_host(condition: str, code: int, stderr: str) -> tuple[str, str | None, str]:
    stderr = _scrub(stderr)
    last = stderr.rstrip("\n").split("\n")[-1] if stderr.strip() else ""
    prefix = f"host-{condition}"
    if "Traceback (most recent call last)" in stderr or "Exception ignored" in stderr:
        return "CRASH:traceback", f"{prefix}:traceback", stderr[-400:]
    allowed = EXIT_CODES | ({INTERRUPT_EXIT} if condition == "interrupt" else set())
    if code not in allowed:
        return f"CRASH:exit{code}", f"{prefix}:exit{code}", stderr[-400:]
    if code == INTERRUPT_EXIT and last != "lwt: interrupted":
        return "CRASH:no-diagnostic", f"{prefix}:no-diagnostic", stderr[-400:]
    if code not in (0, INTERRUPT_EXIT) and not DIAGNOSTIC.match(last):
        return "CRASH:no-diagnostic", f"{prefix}:no-diagnostic", stderr[-400:]
    return f"exit:{code}", None, ""


def run_interrupted(path: Path, timeout: float, after: float) -> tuple[str, str | None, str]:
    """Simulated Ctrl+C ``after`` seconds into the run; the run must then end."""

    try:
        result = subprocess.run([sys.executable, "-c", INTERRUPT_WRAPPER, str(ROOT), str(after), str(path),
                                 "--", "a", "b"], cwd=path.parent, input=b"", capture_output=True,
                                timeout=after + timeout, check=False, env=_child_env())
    except subprocess.TimeoutExpired:
        return "CRASH:hang", "host-interrupt:hang", f"still running {timeout} s after the interrupt"
    return _judge_host("interrupt", result.returncode, result.stderr.decode("utf-8", "replace"))


def run_closed_output(path: Path, timeout: float) -> tuple[str, str | None, str]:
    """Standard output is closed by the reader before the program writes."""

    process = subprocess.Popen([sys.executable, "-m", "lwt", str(path), "--", "a", "b"], cwd=path.parent,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env=_child_env())
    process.stdout.close()
    process.stdout = None  # communicate() now drains stderr only
    try:
        # Drain stderr while waiting: a child writing a long diagnostic (a
        # traceback of a few hundred KB) would otherwise block on a full pipe
        # and look like a hang. The first S60 draft waited before reading.
        _, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        return "CRASH:hang", "host-closed:hang", f"still running {timeout} s after its reader went away"
    return _judge_host("closed", process.returncode, stderr.decode("utf-8", "replace"))


def _child_env() -> dict[str, str]:
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _write_case(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")
    if text.startswith(MODULE_SPAWN_MARK):
        (path.parent / "__fuzz_module__.lwt").write_text(FUZZ_MODULE, encoding="utf-8", newline="\n")


def check_case(path: Path, text: str, *, run: bool, timeout: float, must_terminate: bool = False) -> Outcome:
    _write_case(path, text)
    static, crashes = static_stages(path, text)
    if not run:
        return Outcome(static, "skipped", crashes)
    status, crash, detail = run_cli(path, timeout, must_terminate=must_terminate)
    if crash:
        crashes[crash] = detail
    return Outcome(static, status, crashes)


def minimise(path: Path, text: str, signature: str, *, run: bool, timeout: float, must_terminate: bool = False,
             budget: int = 150) -> str:
    """Drop lines while the same crash signature persists (greedy, bounded)."""

    lines = text.split("\n")
    attempts = 0
    chunk = max(1, len(lines) // 2)
    while chunk >= 1 and attempts < budget:
        changed = False
        i = 0
        while i < len(lines) and attempts < budget:
            candidate = lines[:i] + lines[i + chunk:]
            attempts += 1
            same = bool(candidate) and signature in check_case(path, "\n".join(candidate), run=run, timeout=timeout,
                                                               must_terminate=must_terminate).crashes
            if same:
                lines = candidate
                changed = True
            else:
                i += chunk
        if not changed:
            chunk //= 2
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Campaign
# ---------------------------------------------------------------------------
def _workspace(work: Path, source: Path, made: dict[Path, Path]) -> Path:
    """A folder holding the source's sibling .lwt files, so imports resolve."""

    folder = made.get(source.parent)
    if folder is None:
        folder = work / f"d{len(made)}"
        folder.mkdir()
        for sibling in source.parent.glob("*.lwt"):
            shutil.copyfile(sibling, folder / sibling.name)
        made[source.parent] = folder
    return folder / "__fuzz_case__.lwt"


def plan_digest(plan: list[tuple[Path, str, str]], corpus_root: Path = ROOT) -> str:
    """Identity of a case list: equal digests mean identical cases in order."""

    digest = hashlib.sha256()
    for source, op, text in plan:
        digest.update(source.relative_to(corpus_root).as_posix().encode() + b"\0" + op.encode() + b"\0"
                      + text.encode("utf-8") + b"\0")
    return digest.hexdigest()


def campaign(seed: int, cases: int, *, run: bool = True, timeout: float = 3.0,
             time_budget: float | None = None, out: Path | None = None, corpus_root: Path = ROOT,
             sweep: bool = False, host: bool = False, interrupt_after: float = 0.8) -> dict:
    files = corpus(corpus_root)
    plan = (sweep_cases(files) if sweep else []) + mutants(files, seed, cases)
    digest = plan_digest(plan, corpus_root)
    static_counts: Counter[str] = Counter()
    run_counts: Counter[str] = Counter()
    host_counts: Counter[str] = Counter()
    operators: Counter[str] = Counter()
    crashes: list[dict] = []
    seen: set[str] = set()
    started = time.perf_counter()
    executed = 0
    work = Path(tempfile.mkdtemp(prefix="lwt-fuzz-"))
    try:
        made: dict[Path, Path] = {}
        for index, (source, op, text) in enumerate(plan):
            if time_budget is not None and time.perf_counter() - started > time_budget:
                break
            path = _workspace(work, source, made)
            generated = op.startswith("pathological:")
            outcome = check_case(path, text, run=run, timeout=timeout, must_terminate=generated)
            executed += 1
            static_counts[outcome.static] += 1
            run_counts[outcome.run] += 1
            operators[op.split(":")[0]] += 1
            for signature, detail in outcome.crashes.items():
                if signature in seen:
                    continue
                seen.add(signature)
                # Deleting lines from a hanging program easily removes a loop
                # increment and yields an unrelated infinite loop, so a hang is
                # kept as generated instead of being "minimised" into nonsense.
                hang = signature.endswith(":hang")
                small = text if hang else minimise(path, text, signature, run=run, timeout=timeout,
                                                   must_terminate=generated)
                record = {"case": index, "signature": signature, "detail": _scrub(detail),
                          "source": source.relative_to(corpus_root).as_posix(), "operator": op,
                          "lines": len(text.split("\n")), "minimised_lines": len(small.split("\n")),
                          "minimised": not hang}
                crashes.append(record)
                if out is not None:
                    out.mkdir(parents=True, exist_ok=True)
                    stem = f"crash-{len(crashes)}"
                    (out / f"{stem}.lwt").write_text(small, encoding="utf-8", newline="\n")
                    (out / f"{stem}.original.lwt").write_text(text, encoding="utf-8", newline="\n")
                    (out / f"{stem}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8", newline="\n")
        if host:
            # S60: a deterministic stage, not subject to --time-budget. Each
            # program runs twice: interrupted, and with its output closed.
            folder = work / "host"
            folder.mkdir()
            path = folder / "__fuzz_case__.lwt"
            for label, text, conditions in host_programs():
                _write_case(path, text)
                for condition in conditions:
                    status, signature, detail = (run_interrupted(path, timeout, interrupt_after)
                                                 if condition == "interrupt" else run_closed_output(path, timeout))
                    host_counts[f"{condition} {status}"] += 1
                    if signature is None or signature in seen:
                        continue
                    seen.add(signature)
                    record = {"case": f"host:{condition}", "signature": signature, "detail": _scrub(detail),
                              "source": "(generated)", "operator": label, "lines": len(text.split("\n")),
                              "minimised_lines": len(text.split("\n")), "minimised": False}
                    crashes.append(record)
                    if out is not None:
                        out.mkdir(parents=True, exist_ok=True)
                        stem = f"crash-{len(crashes)}"
                        (out / f"{stem}.lwt").write_text(text, encoding="utf-8", newline="\n")
                        (out / f"{stem}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                                                          encoding="utf-8", newline="\n")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    elapsed = time.perf_counter() - started
    summary = {
        "schema": SCHEMA,
        "tool": "python tools/fuzz_lwt.py",
        "seed": seed,
        "sweep": sweep,
        "sweep_cases": len(KINDS) * len(DEPTHS) if sweep else 0,
        "planned_cases": len(plan),
        "executed_cases": executed,
        "corpus_files": len(files),
        "corpus": "this repository" if corpus_root.resolve() == ROOT else "--corpus-root (another checkout)",
        "mutant_digest": digest,
        "run_through_cli": run,
        "timeout_s": timeout,
        "python": sys.version.split()[0],
        "operators": dict(sorted(operators.items())),
        "static_outcomes": dict(sorted(static_counts.items())),
        "cli_outcomes": dict(sorted(run_counts.items())),
        "host": host,
        "host_programs": len(host_programs()) if host else 0,
        "host_runs": sum(len(item[2]) for item in host_programs()) if host else 0,
        "host_interrupt_after_s": interrupt_after if host else None,
        "host_outcomes": dict(sorted(host_counts.items())),
        "crash_count": len(crashes),
        "crashes": crashes,
        "elapsed_s": round(elapsed, 1),
        "oracle": "no non-LwtError escape in scan/parse/modules/check/LSP; CLI exit in {0,2,3,4}, "
                  "no traceback, non-zero exit ends with one diagnostic line; a mutant's timeout is counted, "
                  "a generated pathological program's timeout is a hang"
                  + ("; host stage: interrupted (simulated Ctrl+C) and closed-output runs must end without a "
                     "traceback or 'Exception ignored', with exit 130 and 'lwt: interrupted' or a code in "
                     "{0,2,3,4} ending in one diagnostic line" if host else ""),
    }
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8", newline="\n")
        (out / "summary.md").write_text(_markdown(summary), encoding="utf-8", newline="\n")
    return summary


def _markdown(summary: dict) -> str:
    lines = [
        "# LWT 全链路模糊测试",
        "",
        f"`{summary['tool']}{' --sweep' if summary['sweep'] else ''} --seed {summary['seed']} "
        f"--cases {summary['planned_cases'] - summary['sweep_cases']}`，"
        + (f"先跑 {summary['sweep_cases']} 个病态程序全扫描（{len(KINDS)} 类 × {len(DEPTHS)} 个深度），再跑随机变异；" if summary["sweep"] else "") +
        f"Python {summary['python']}，语料 {summary['corpus_files']} 个 `.lwt`，实际执行 {summary['executed_cases']} 例，"
        f"用时 {summary['elapsed_s']} s，变异摘要 `{summary['mutant_digest'][:16]}…`（同种子同例数必然相同）。",
        "",
        f"判据：{summary['oracle']}。",
        "",
        "| 维度 | 分布 |",
        "|---|---|",
        "| 变异方式 | " + "，".join(f"{k} {v}" for k, v in summary["operators"].items()) + " |",
        "| 进程内阶段 | " + "，".join(f"{k} {v}" for k, v in summary["static_outcomes"].items()) + " |",
        "| 公开 CLI | " + "，".join(f"{k} {v}" for k, v in summary["cli_outcomes"].items()) + " |",
    ]
    if summary.get("host"):
        lines.append(f"| 宿主条件（{summary['host_programs']} 个程序、{summary['host_runs']} 次运行：中断/关闭输出） | "
                     + "，".join(f"{k} {v}" for k, v in summary["host_outcomes"].items()) + " |")
    lines += [
        "",
        f"**崩溃：{summary['crash_count']}**",
    ]
    for crash in summary["crashes"]:
        last = [line.strip() for line in crash["detail"].splitlines() if line.strip()]
        shrink = (f"最小化 {crash['lines']}→{crash['minimised_lines']} 行" if crash.get("minimised", True)
                  else f"{crash['lines']} 行，挂起类不做删行最小化")
        lines.append(f"- 第 {crash['case']} 例 `{crash['signature']}`（{crash['operator']}，来自 `{crash['source']}`，"
                     f"{shrink}）：{(last[-1] if last else '')[:200]}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seeded mutation fuzzing of the LWT tool chain.")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--cases", type=int, default=200)
    parser.add_argument("--time-budget", type=float, default=None, help="stop after this many seconds")
    parser.add_argument("--timeout", type=float, default=3.0, help="per-case CLI timeout in seconds")
    parser.add_argument("--no-run", action="store_true", help="in-process stages only, no CLI execution")
    parser.add_argument("--sweep", action="store_true", help="first run every pathological kind at every depth")
    parser.add_argument("--host", action="store_true",
                        help="also run fixed programs under a simulated Ctrl+C and with standard output closed")
    parser.add_argument("--out", help="folder for summary.json/.md and crash-* files")
    parser.add_argument("--corpus-root", help="take the .lwt corpus from this checkout (default: this one)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    no_cases = args.cases == 0 and not (args.sweep or args.host)  # 0 random cases only next to a fixed stage
    if args.cases < 0 or no_cases or args.timeout <= 0 or (args.time_budget is not None and args.time_budget <= 0):
        print("fuzz_lwt: --cases must be positive (0 only with --sweep or --host); "
              "--timeout and --time-budget must be positive", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else None
    corpus_root = Path(args.corpus_root).resolve() if args.corpus_root else ROOT
    if not corpus(corpus_root):
        print(f"fuzz_lwt: no .lwt files under {args.corpus_root}", file=sys.stderr)
        return 2
    summary = campaign(args.seed, args.cases, run=not args.no_run, timeout=args.timeout,
                       time_budget=args.time_budget, out=out, corpus_root=corpus_root, sweep=args.sweep,
                       host=args.host)
    print(f"fuzz: seed={summary['seed']} cases={summary['executed_cases']}/{summary['planned_cases']} "
          f"crashes={summary['crash_count']} timeouts={summary['cli_outcomes'].get('timeout', 0)} "
          f"elapsed={summary['elapsed_s']}s digest={summary['mutant_digest'][:16]}")
    for crash in summary["crashes"]:
        print(f"  CRASH case {crash['case']} {crash['signature']}: {crash['detail'][:160]}")
    return 1 if summary["crash_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
