"""Launch the LWT Gold Rush referee through the public ``python -m lwt`` CLI.

Python builds argv, runs the process and hands stdout to the protocol reader.
Every rule decision stays inside ``gold.lwt`` / ``rules.lwt`` / ``bots.lwt``.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = "app/lwt_gold/gold.lwt"
MAPS = {"arena": "app/lwt_gold/maps/arena.map", "duel": "app/lwt_gold/maps/duel.map"}
STRATEGIES = ("greedy", "bfs", "wander", "faulty")
DEFAULT_BOTS = ("bfs", "greedy", "wander", "greedy")


@dataclass(frozen=True)
class Setup:
    map_name: str = "arena"
    bots: tuple[str, ...] = DEFAULT_BOTS
    ticks: int = 80
    seed: int = 1
    mode: str = "barrier"
    schedule: str | None = None  # None = interpreter default (fifo)

    def program_args(self) -> list[str]:
        if self.map_name not in MAPS:
            raise ValueError(f"unknown map {self.map_name!r}; choose from {sorted(MAPS)}")
        return [
            MAPS[self.map_name],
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


def run(setup: Setup, *, timeout: float = 300, **trace: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        setup.argv(**trace),
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
        shell=False,
    )


def stream(setup: Setup) -> tuple[subprocess.Popen[str], Iterator[str]]:
    """Start the referee and yield its stdout lines as they are produced."""

    process = subprocess.Popen(
        setup.argv(),
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        shell=False,
    )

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
    return names


def policies(text: str) -> Sequence[str]:
    return [item.strip() for item in text.split(",") if item.strip()]
