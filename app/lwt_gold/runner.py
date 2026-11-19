"""Launch the LWT Gold Rush referee through the public ``python -m lwt`` CLI.

Python builds argv, runs the process, feeds a human player's moves on stdin
and hands stdout to the protocol reader. Every rule decision stays inside
``gold.lwt`` / ``rules.lwt`` / ``bots.lwt``.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from .protocol import Match

ROOT = Path(__file__).resolve().parents[2]
GAME = "app/lwt_gold/gold.lwt"
MAPS = {"arena": "app/lwt_gold/maps/arena.map", "duel": "app/lwt_gold/maps/duel.map"}
STRATEGIES = ("greedy", "bfs", "wander", "faulty", "human")
MODES = ("barrier", "eager", "inline")
DEFAULT_BOTS = ("bfs", "greedy", "wander", "greedy")


@dataclass(frozen=True)
class Setup:
    map_name: str = "arena"
    bots: tuple[str, ...] = DEFAULT_BOTS
    ticks: int = 80
    seed: int = 1
    mode: str = "barrier"
    schedule: str | None = None  # None = interpreter default (fifo)
    map_path: str | None = None  # overrides map_name (used by verify)

    @property
    def has_human(self) -> bool:
        return "human" in self.bots

    def program_args(self) -> list[str]:
        if self.map_path is None and self.map_name not in MAPS:
            raise ValueError(f"unknown map {self.map_name!r}; choose from {sorted(MAPS)}")
        return [
            self.map_path or MAPS[self.map_name],
            "--bots", ",".join(self.bots),
            "--ticks", str(self.ticks),
            "--seed", str(self.seed),
            "--mode", self.mode,
        ]

    def argv(self, *, schedule_log: str | None = None, schedule_replay: str | None = None) -> list[str]:
        command = [sys.executable, "-u", "-m", "lwt"]
        if self.schedule:
            command.append(f"--schedule={self.schedule}")
        if schedule_log:
            command.append(f"--schedule-log={schedule_log}")
        if schedule_replay:
            command.append(f"--schedule-replay={schedule_replay}")
        return command + [GAME, "--", *self.program_args()]


def run(
    setup: Setup, *, moves: Sequence[str] = (), timeout: float = 300, **trace: str
) -> subprocess.CompletedProcess[bytes]:
    """Run one match to the end. ``moves`` feeds the human slot, one per tick."""

    return subprocess.run(
        setup.argv(**trace),
        cwd=ROOT,
        input="".join(f"{move}\n" for move in moves).encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
        shell=False,
    )


def stream(setup: Setup) -> tuple[subprocess.Popen[str], Iterator[str]]:
    """Start the referee and yield its stdout lines as they are produced.

    With a human slot, stdin stays open: the caller writes one move per tick.
    Without one, stdin is closed at once so the referee never waits on it.
    """

    process = subprocess.Popen(
        setup.argv(),
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        shell=False,
    )
    if not setup.has_human and process.stdin is not None:
        process.stdin.close()

    def lines() -> Iterator[str]:
        assert process.stdout is not None
        for line in process.stdout:
            yield line.rstrip("\n")

    return process, lines()


def parse_bots(text: str) -> tuple[str, ...]:
    names = tuple(part.strip() for part in text.split(",") if part.strip())
    if not 1 <= len(names) <= 4:
        raise ValueError("choose 1 to 4 bots")
    unknown = [name for name in names if name not in STRATEGIES]
    if unknown:
        raise ValueError(f"unknown bot(s) {unknown}; choose from {list(STRATEGIES)}")
    if names.count("human") > 1:
        raise ValueError("at most one human player")
    return names


def policies(text: str) -> Sequence[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def human_moves(match: Match) -> list[str]:
    """Stdin lines that reproduce the human slot, one per tick.

    A tick whose events say ``bad-input:<slot>`` was an unreadable line that
    the referee turned into "S"; feeding "?" makes it record exactly that
    again, so a replay reproduces the event as well as the move.
    """

    slot = next((bot.id for bot in match.bots if bot.strategy == "human"), None)
    if slot is None:
        return []
    marker = f"bad-input:{slot}"
    return ["?" if marker in frame.events else frame.moves[slot] for frame in match.frames[1:]]


def verify(recorded: str) -> tuple[bool, str]:
    """Re-run a recorded barrier/inline match and compare stdout byte for byte.

    The map is written back from the ROW lines, the roster, ticks, seed and
    mode come from the header and BOT lines, and a human player's moves come
    from its column in the TICK lines. Python re-materialises inputs only; the
    LWT referee recomputes every frame. Eager matches depend on the schedule
    and are refused (record a --schedule-log trace for those instead).
    """

    from .protocol import parse

    match = parse(recorded)
    header = match.header
    assert header is not None
    if header.mode == "eager":
        return False, "eager matches depend on the schedule; verify them with --schedule-log/--schedule-replay"
    with tempfile.TemporaryDirectory(prefix="lwt-gold-verify-") as folder:
        map_file = Path(folder) / "recorded.map"
        map_file.write_text("\n".join(match.rows) + "\n", encoding="utf-8")
        setup = Setup(
            bots=tuple(bot.strategy for bot in match.bots), ticks=header.ticks, seed=header.seed,
            mode=header.mode, map_path=str(map_file),
        )
        result = run(setup, moves=human_moves(match))
    if result.returncode != 0:
        return False, f"referee exited {result.returncode}: {result.stderr.decode('utf-8', 'replace')[-300:]}"
    replayed = result.stdout.decode("utf-8").replace("\r\n", "\n")
    original = recorded.replace("\r\n", "\n")
    if replayed == original:
        return True, f"verified: {len(match.frames) - 1} ticks reproduced byte for byte"
    first = next(
        (i for i, (a, b) in enumerate(zip(original.splitlines(), replayed.splitlines())) if a != b),
        min(len(original.splitlines()), len(replayed.splitlines())),
    )
    return False, f"differs at line {first + 1}"
