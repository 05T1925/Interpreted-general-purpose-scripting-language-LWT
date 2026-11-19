"""Command line for LWT Gold Rush.

    python -m app.lwt_gold play  [--map arena|duel] [--bots LIST] [--ticks N] [--seed N]
                                 [--mode barrier|eager] [--schedule POLICY] [--every K]
    python -m app.lwt_gold prove [--ticks N] [--policies fifo,random:1,...] [--out DIR]
    python -m app.lwt_gold view

Exit codes: 0 success; 2 usage; 3 the LWT referee failed or the evidence
verdict is false.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import evidence
from .protocol import ProtocolError, parse
from .render import board_lines, scoreboard, summary
from .runner import MAPS, Setup, parse_bots, policies, run


def _setup(ns: argparse.Namespace) -> Setup:
    return Setup(
        map_name=ns.map, bots=parse_bots(ns.bots), ticks=ns.ticks, seed=ns.seed,
        mode=ns.mode, schedule=ns.schedule,
    )


def _play(ns: argparse.Namespace) -> int:
    result = run(_setup(ns))
    if result.returncode != 0:
        sys.stderr.write(result.stderr.decode("utf-8", "replace"))
        return 3
    try:
        match = parse(result.stdout.decode("utf-8"))
    except ProtocolError as exc:
        print(f"lwt_gold: protocol error: {exc}", file=sys.stderr)
        return 3
    if ns.every:
        for frame in match.frames[:: ns.every]:
            print(f"-- tick {frame.tick} " + " ".join(frame.events))
            print("\n".join(board_lines(match, frame)))
            print("\n".join(scoreboard(match, frame)))
    print(summary(match))
    return 0


def _prove(ns: argparse.Namespace) -> int:
    setup = Setup(map_name=ns.map, bots=parse_bots(ns.bots), ticks=ns.ticks, seed=ns.seed)
    report = evidence.prove(setup, tuple(policies(ns.policies)))
    if ns.out:
        evidence.write(report, Path(ns.out))
    print(json.dumps({"verdict": report["verdict"], "all_pass": report["all_pass"]}, indent=2))
    return 0 if report["all_pass"] else 3


def _view(_: argparse.Namespace) -> int:
    from .ui import main as ui_main

    return ui_main()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.lwt_gold", description="LWT Gold Rush")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, ticks: int) -> None:
        p.add_argument("--map", choices=sorted(MAPS), default="arena")
        p.add_argument("--bots", default="bfs,greedy,wander,greedy")
        p.add_argument("--ticks", type=int, default=ticks)
        p.add_argument("--seed", type=int, default=1)

    play = sub.add_parser("play", help="run one match and print the result")
    common(play, 80)
    play.add_argument("--mode", choices=("barrier", "eager"), default="barrier")
    play.add_argument("--schedule", default=None, help="fifo or random:SEED")
    play.add_argument("--every", type=int, default=0, help="also print every K-th frame")
    play.set_defaults(handler=_play)

    prove = sub.add_parser("prove", help="barrier vs eager across schedules, with replay and tamper")
    common(prove, 60)
    prove.add_argument("--policies", default=",".join(evidence.DEFAULT_POLICIES))
    prove.add_argument("--out", default=None, help="write determinism.json/.md here")
    prove.set_defaults(handler=_prove)

    view = sub.add_parser("view", help="Tk viewer (draws LWT output only)")
    view.set_defaults(handler=_view)
    return parser


def main(argv: list[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    try:
        return ns.handler(ns)
    except ValueError as exc:
        print(f"lwt_gold: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
