"""Strict reader for the LWT Gold Rush stdout protocol (S57).

The referee ``app/lwt_gold/gold.lwt`` decides everything: moves, collisions,
pick-ups, banking, gold spawns and crashes. This module only *reads* its
lines and checks that they are well formed and self-consistent, so a viewer
can draw them. It never recomputes a rule.

The builder is incremental (``feed`` one line at a time) so the Tk viewer can
draw frames while the LWT process is still running.
"""

from __future__ import annotations

from dataclasses import dataclass, field

LETTERS = "ABCD"


class ProtocolError(ValueError):
    """A line that does not match the frozen Gold Rush protocol."""


@dataclass(frozen=True)
class Header:
    mode: str
    width: int
    height: int
    bots: int
    ticks: int
    seed: int


@dataclass(frozen=True)
class Bot:
    id: int
    letter: str
    strategy: str
    base: int


@dataclass(frozen=True)
class Frame:
    tick: int
    moves: tuple[str, ...]
    cells: tuple[int, ...]
    carry: tuple[int, ...]
    score: tuple[int, ...]
    gold: tuple[int, ...]
    events: tuple[str, ...]
    order: tuple[int, ...]


@dataclass(frozen=True)
class Crash:
    tick: int
    bot: int
    message: str


@dataclass(frozen=True)
class End:
    reason: str
    tick: int
    score: tuple[int, ...]
    winners: tuple[int, ...]


@dataclass
class Match:
    header: Header | None = None
    rows: list[str] = field(default_factory=list)
    bots: list[Bot] = field(default_factory=list)
    frames: list[Frame] = field(default_factory=list)
    crashes: list[Crash] = field(default_factory=list)
    end: End | None = None
    decisions: tuple[int, ...] | None = None

    @property
    def complete(self) -> bool:
        return self.decisions is not None

    def wall(self, cell: int) -> bool:
        assert self.header is not None
        return self.rows[cell // self.header.width][cell % self.header.width] == "#"

    def retired_at(self, bot: int) -> int | None:
        for crash in self.crashes:
            if crash.bot == bot:
                return crash.tick
        return None


def _ints(text: str, what: str) -> tuple[int, ...]:
    if text == "-":
        return ()
    try:
        return tuple(int(part) for part in text.split(","))
    except ValueError as exc:
        raise ProtocolError(f"{what}: not a comma list of integers: {text!r}") from exc


def _words(text: str) -> tuple[str, ...]:
    return () if text == "-" else tuple(text.split(","))


class MatchBuilder:
    """Feed protocol lines in order; ``match`` is valid after every line."""

    def __init__(self) -> None:
        self.match = Match()
        self._line_number = 0

    def feed(self, line: str) -> None:
        self._line_number += 1
        line = line.rstrip("\r\n")
        try:
            self._feed(line)
        except ProtocolError as exc:
            raise ProtocolError(f"line {self._line_number}: {exc}") from None

    def feed_all(self, text: str) -> Match:
        for line in text.splitlines():
            self.feed(line)
        if not self.match.complete:
            raise ProtocolError("stream ended before the TASKS line")
        return self.match

    # -- one record --------------------------------------------------------
    def _feed(self, line: str) -> None:
        m = self.match
        kind, _, rest = line.partition("|")
        fields = rest.split("|") if rest else []
        if m.complete:
            raise ProtocolError("data after TASKS")
        if kind == "GOLD":
            if m.header is not None or len(fields) != 7 or fields[0] != "1":
                raise ProtocolError("GOLD header must come first, once, as GOLD|1|mode|w|h|bots|ticks|seed")
            mode = fields[1]
            if mode not in ("barrier", "eager", "inline"):
                raise ProtocolError(f"unknown mode {mode!r}")
            w, h, n, ticks, seed = (int(v) for v in fields[2:])
            if not (1 <= n <= 4):
                raise ProtocolError("bots must be 1..4")
            m.header = Header(mode, w, h, n, ticks, seed)
            return
        if m.header is None:
            raise ProtocolError("missing GOLD header")
        hdr = m.header
        if kind == "ROW":
            if m.bots or len(m.rows) >= hdr.height or len(rest) != hdr.width:
                raise ProtocolError(f"ROW out of place or not {hdr.width} wide")
            if set(rest) - set("#.$ABCD"):
                raise ProtocolError(f"unknown glyph in ROW {rest!r}")
            m.rows.append(rest)
            return
        if kind == "BOT":
            if len(m.rows) != hdr.height or m.frames or len(fields) != 4:
                raise ProtocolError("BOT out of place")
            bot = Bot(int(fields[0]), fields[1], fields[2], int(fields[3]))
            if bot.id != len(m.bots) or bot.letter != LETTERS[bot.id]:
                raise ProtocolError(f"BOT ids must be 0.. in order, got {bot.id}/{bot.letter}")
            m.bots.append(bot)
            return
        if kind == "CRASH":
            if len(fields) != 3:
                raise ProtocolError("CRASH|tick|bot|message")
            crash = Crash(int(fields[0]), int(fields[1]), fields[2])
            expected_tick = len(m.frames)
            if crash.tick != expected_tick or not 0 <= crash.bot < hdr.bots:
                raise ProtocolError(f"CRASH for tick {crash.tick} / bot {crash.bot} is out of place")
            if m.retired_at(crash.bot) is not None:
                raise ProtocolError(f"bot {crash.bot} crashed twice")
            m.crashes.append(crash)
            return
        if kind == "TICK":
            self._tick(fields)
            return
        if kind == "END":
            if m.end is not None or len(fields) != 4 or not m.frames:
                raise ProtocolError("END out of place")
            end = End(fields[0], int(fields[1]), _ints(fields[2], "END scores"), _ints(fields[3], "END winners"))
            last = m.frames[-1]
            if end.tick != last.tick or end.score != last.score:
                raise ProtocolError("END disagrees with the last frame")
            if end.reason not in ("ticks", "all-crashed"):
                raise ProtocolError(f"unknown END reason {end.reason!r}")
            m.end = end
            return
        if kind == "TASKS":
            if m.end is None:
                raise ProtocolError("TASKS before END")
            decisions = _ints(rest, "TASKS")
            if len(decisions) != hdr.bots:
                raise ProtocolError("TASKS must list one count per bot")
            m.decisions = decisions
            return
        if kind == "FAULT":
            raise ProtocolError(f"referee fault: {rest}")
        raise ProtocolError(f"unknown record {kind!r}")

    def _tick(self, fields: list[str]) -> None:
        m = self.match
        hdr = m.header
        assert hdr is not None
        if len(m.bots) != hdr.bots or len(fields) != 8 or m.end is not None:
            raise ProtocolError("TICK out of place")
        tick = int(fields[0])
        if tick != len(m.frames):
            raise ProtocolError(f"expected TICK {len(m.frames)}, got {tick}")
        frame = Frame(
            tick=tick,
            moves=_words(fields[1]),
            cells=_ints(fields[2], "cells"),
            carry=_ints(fields[3], "carry"),
            score=_ints(fields[4], "score"),
            gold=_ints(fields[5], "gold"),
            events=_words(fields[6]),
            order=_ints(fields[7], "order"),
        )
        n = hdr.bots
        if len(frame.cells) != n or len(frame.carry) != n or len(frame.score) != n:
            raise ProtocolError("cells/carry/score need one value per bot")
        if tick == 0:
            if frame.moves or frame.events or frame.order:
                raise ProtocolError("TICK 0 is the opening position")
        elif len(frame.moves) != n:
            raise ProtocolError("moves need one value per bot")
        size = hdr.width * hdr.height
        for cell in frame.cells + frame.gold:
            if not 0 <= cell < size or m.wall(cell):
                raise ProtocolError(f"cell {cell} is off the board or inside a wall")
        if len(set(frame.cells)) != n:
            raise ProtocolError("two bots share a cell")
        if hdr.mode != "eager" and frame.order:
            raise ProtocolError(f"{hdr.mode} frames carry no arrival order")
        m.frames.append(frame)


def parse(text: str) -> Match:
    return MatchBuilder().feed_all(text)
