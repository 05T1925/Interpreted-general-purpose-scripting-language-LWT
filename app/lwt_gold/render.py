"""Plain-text drawing of one Gold Rush frame (no rules, just glyphs)."""

from __future__ import annotations

from .protocol import Frame, Match


def board_lines(match: Match, frame: Frame) -> list[str]:
    """Walls ``#``, floor ``.``, gold ``$``, empty bases ``a``-``d``,
    bots ``A``-``D`` (``x`` once a bot has been retired by a crash)."""

    header = match.header
    assert header is not None
    grid = [["#" if ch == "#" else "." for ch in row] for row in match.rows]
    for bot in match.bots:
        grid[bot.base // header.width][bot.base % header.width] = bot.letter.lower()
    for cell in frame.gold:
        grid[cell // header.width][cell % header.width] = "$"
    for bot in match.bots:
        cell = frame.cells[bot.id]
        retired = match.retired_at(bot.id)
        glyph = "x" if retired is not None and retired <= frame.tick else bot.letter
        grid[cell // header.width][cell % header.width] = glyph
    return ["".join(row) for row in grid]


def scoreboard(match: Match, frame: Frame) -> list[str]:
    lines = []
    for bot in match.bots:
        retired = match.retired_at(bot.id)
        status = f"retired at tick {retired}" if retired is not None and retired <= frame.tick else "running"
        lines.append(
            f"{bot.letter} {bot.strategy:<7} score {frame.score[bot.id]:>3}  "
            f"carry {frame.carry[bot.id]}  {status}"
        )
    return lines


def summary(match: Match) -> str:
    assert match.header is not None and match.end is not None and match.decisions is not None
    hdr, end = match.header, match.end
    names = ", ".join(f"{match.bots[i].letter}({match.bots[i].strategy})" for i in end.winners)
    lines = [
        f"LWT Gold Rush - mode {hdr.mode}, {hdr.width}x{hdr.height}, seed {hdr.seed}, {end.tick} ticks ({end.reason})",
        *board_lines(match, match.frames[-1]),
        *scoreboard(match, match.frames[-1]),
        f"winner(s): {names} with {max(end.score)}",
        "decisions per bot task: " + ", ".join(str(n) for n in match.decisions),
    ]
    for crash in match.crashes:
        lines.append(f"crash: bot {match.bots[crash.bot].letter} at tick {crash.tick}: {crash.message}")
    return "\n".join(lines)
