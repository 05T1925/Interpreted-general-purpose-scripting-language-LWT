"""Tk viewer and controller for LWT Gold Rush (S57).

The viewer starts ``python -u -m lwt app/lwt_gold/gold.lwt`` in a worker
thread, feeds each stdout line to the strict protocol reader and draws the
frames as they arrive. With a ``human`` slot it also plays that slot: arrow
keys / WASD set a direction, Space stops, and after every frame the viewer
writes one move to the referee's stdin. It never decides a move, a collision
or a score: all of that is in the LWT referee. Tk widgets are touched only on
the main thread (workers hand lines over through a queue); stderr is drained
by its own thread so a chatty process can never block on a full pipe.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from collections.abc import Callable, Iterator
from pathlib import Path
from tkinter import filedialog, ttk

from app.ui_theme import COLORS, apply_theme, system_font

from .protocol import Match, MatchBuilder, ProtocolError
from .runner import MAPS, MODES, Setup, parse_bots, stream

BOT_COLORS = ("#1f6fb4", "#c0392b", "#2e8b57", "#8e44ad")
KEYS = {
    "Up": "U", "Down": "D", "Left": "L", "Right": "R",
    "w": "U", "s": "D", "a": "L", "d": "R", "W": "U", "S": "D", "A": "L", "D": "R",
    "space": "S",
}
Launcher = Callable[[Setup], tuple[object | None, Iterator[str]]]


def _launch(setup: Setup) -> tuple[object | None, Iterator[str]]:
    return stream(setup)


class GoldViewer:
    def __init__(self, root: tk.Tk, *, launcher: Launcher | None = None, poll_ms: int = 30) -> None:
        self.root = root
        self.launcher = launcher or _launch
        self.poll_ms = poll_ms
        self.lines: queue.Queue[tuple[str, object]] = queue.Queue()
        self.builder = MatchBuilder()
        self.raw: list[str] = []
        self.process: object | None = None
        self.running = False
        self.playing = False
        self.cursor = 0
        self.finished = False
        self.error: str | None = None
        self.human_slot: int | None = None
        self.human_dir = "S"
        self.moves_sent = 0
        self._send_pending = False
        root.title("LWT 金矿争夺 · 并发机器人")
        apply_theme(root)
        self._build()
        root.bind("<KeyPress>", self._on_key)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(self.poll_ms, self._poll)

    # -- layout --------------------------------------------------------------
    def _build(self) -> None:
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="LWT 金矿争夺", style="Title.TLabel").pack(side="left")
        ttk.Label(
            top, text="  规则、机器人与裁判都由 LWT 编写；本窗口只画 LWT 的输出",
            style="Subtitle.TLabel",
        ).pack(side="left")

        form = ttk.Frame(self.root, padding=(10, 0))
        form.pack(fill="x")
        self.map_var = tk.StringVar(value="arena")
        self.bots_var = tk.StringVar(value="bfs,greedy,wander,greedy")
        self.ticks_var = tk.StringVar(value="80")
        self.seed_var = tk.StringVar(value="1")
        self.mode_var = tk.StringVar(value="barrier")
        self.schedule_var = tk.StringVar(value="fifo")
        fields = (
            ("地图", ttk.Combobox(form, textvariable=self.map_var, values=sorted(MAPS), width=7, state="readonly")),
            ("玩家", ttk.Entry(form, textvariable=self.bots_var, width=22)),
            ("帧数", ttk.Spinbox(form, textvariable=self.ticks_var, from_=1, to=400, width=5)),
            ("种子", ttk.Spinbox(form, textvariable=self.seed_var, from_=0, to=9999, width=5)),
            ("结算", ttk.Combobox(form, textvariable=self.mode_var, values=MODES, width=8, state="readonly")),
            ("调度", ttk.Entry(form, textvariable=self.schedule_var, width=10)),
        )
        for label, widget in fields:
            ttk.Label(form, text=label).pack(side="left", padx=(0, 4))
            widget.pack(side="left", padx=(0, 10))
        self.start_button = ttk.Button(form, text="开始对局", style="Primary.TButton", command=self.start)
        self.start_button.pack(side="left")

        body = ttk.Frame(self.root, padding=10)
        body.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(body, width=600, height=440, background=COLORS["surface"], highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(body, padding=(12, 0))
        side.pack(side="left", fill="y")
        ttk.Label(side, text="记分牌", style="Status.TLabel").pack(anchor="w")
        self.score_labels = [ttk.Label(side, text="", font=system_font(self.root, 11)) for _ in range(4)]
        for label in self.score_labels:
            label.pack(anchor="w", pady=1)
        ttk.Label(side, text="本帧事件", style="Status.TLabel").pack(anchor="w", pady=(10, 0))
        self.events_label = ttk.Label(side, text="-", wraplength=260, justify="left")
        self.events_label.pack(anchor="w")
        ttk.Label(side, text="说明", style="Status.TLabel").pack(anchor="w", pady=(10, 0))
        self.note_label = ttk.Label(
            side, wraplength=260, justify="left",
            text="玩家可选 bfs、greedy、wander、faulty、human。含 human 时用方向键或 WASD 移动、空格停下。",
        )
        self.note_label.pack(anchor="w")

        controls = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        controls.pack(fill="x")
        self.play_button = ttk.Button(controls, text="播放", command=self.toggle_play)
        self.play_button.pack(side="left")
        ttk.Button(controls, text="◀ 上一帧", command=lambda: self.step(-1)).pack(side="left", padx=4)
        ttk.Button(controls, text="下一帧 ▶", command=lambda: self.step(1)).pack(side="left")
        ttk.Label(controls, text="节奏 ms").pack(side="left", padx=(12, 4))
        self.speed = tk.IntVar(value=160)
        ttk.Scale(controls, from_=40, to=600, variable=self.speed, orient="horizontal", length=110).pack(side="left")
        self.slider = ttk.Scale(controls, from_=0, to=0, orient="horizontal", command=self._on_slider)
        self.slider.pack(side="left", fill="x", expand=True, padx=12)
        self.tick_label = ttk.Label(controls, text="tick -")
        self.tick_label.pack(side="left")
        self.save_button = ttk.Button(controls, text="保存对局", command=self._ask_save)
        self.save_button.pack(side="left", padx=(10, 0))
        self.status = ttk.Label(self.root, text="选择参数后点击“开始对局”。", style="Status.TLabel", padding=(10, 0, 10, 8))
        self.status.pack(fill="x")

    # -- run -----------------------------------------------------------------
    def setup(self) -> Setup:
        schedule = self.schedule_var.get().strip() or None
        return Setup(
            map_name=self.map_var.get(),
            bots=parse_bots(self.bots_var.get()),
            ticks=int(self.ticks_var.get()),
            seed=int(self.seed_var.get()),
            mode=self.mode_var.get(),
            schedule=None if schedule == "fifo" else schedule,
        )

    def start(self) -> None:
        try:
            setup = self.setup()
        except ValueError as exc:
            self._set_status(f"参数错误：{exc}", error=True)
            return
        self._stop_process()
        self.lines = queue.Queue()
        self.builder = MatchBuilder()
        self.raw = []
        self.cursor = 0
        self.finished = False
        self.error = None
        self.human_slot = setup.bots.index("human") if setup.has_human else None
        self.human_dir = "S"
        self.moves_sent = 0
        self._send_pending = False
        self.running = True
        self.start_button.state(["disabled"])
        try:
            process, lines = self.launcher(setup)
        except OSError as exc:
            self.running = False
            self.start_button.state(["!disabled"])
            self._set_status(f"无法启动 LWT：{exc}", error=True)
            return
        self.process = process
        stderr_chunks: list[str] = []
        drain = None
        stderr = getattr(process, "stderr", None)
        if stderr is not None:
            drain = threading.Thread(target=self._drain, args=(stderr, stderr_chunks), daemon=True)
            drain.start()
        threading.Thread(target=self._pump, args=(process, lines, self.lines, drain, stderr_chunks), daemon=True).start()
        if self.human_slot is None:
            self._set_playing(True)
        else:
            self._set_playing(False)
            self.canvas.focus_set()
        notes = {
            "barrier": "barrier：先收齐全部机器人的回复再同时结算，任何调度下输出逐字节相同。",
            "inline": "inline：不开任务，裁判按编号直接调用机器人；它是参照实现，输出应与 barrier 只差首行模式名。",
            "eager": "eager：收到一个回复就立刻结算，后到的机器人看到被改过的棋盘——这是故意保留的竞态，换调度结果会变。",
        }
        note = notes[setup.mode]
        if self.human_slot is not None:
            note += f"\n你是 {'ABCD'[self.human_slot]}：方向键 / WASD 移动，空格停下；每帧把当前方向交给 LWT 裁判。"
        self.note_label.configure(text=note)
        self._set_status("LWT 裁判运行中……")

    @staticmethod
    def _drain(stream_obj: object, sink: list[str]) -> None:
        try:
            for chunk in stream_obj:  # type: ignore[attr-defined]
                sink.append(chunk)
        except (OSError, ValueError):  # pragma: no cover - closed underneath us
            pass

    @staticmethod
    def _pump(process: object | None, lines: Iterator[str], sink: queue.Queue,
              drain: threading.Thread | None, stderr_chunks: list[str]) -> None:
        try:
            for line in lines:
                sink.put(("line", line))
        except Exception as exc:  # pragma: no cover - reported in the UI
            sink.put(("error", str(exc)))
        code = 0
        if process is not None:
            code = process.wait()  # type: ignore[attr-defined]
        if drain is not None:
            drain.join(timeout=5)
        sink.put(("done", (code, "".join(stderr_chunks))))

    def _poll(self) -> None:
        fresh = False
        try:
            while True:
                kind, payload = self.lines.get_nowait()
                if kind == "line" and self.error is None:
                    self.raw.append(str(payload))
                    try:
                        before = len(self.match.frames)
                        self.builder.feed(str(payload))
                        fresh = fresh or len(self.match.frames) > before
                    except ProtocolError as exc:
                        self.error = str(exc)
                        self._set_status(f"协议错误：{exc}", error=True)
                elif kind == "error":
                    self.error = str(payload)
                    self._set_status(f"读取失败：{payload}", error=True)
                elif kind == "done":
                    self._finish(*payload)  # type: ignore[misc]
        except queue.Empty:
            pass
        frames = len(self.match.frames)
        if frames:
            self.slider.configure(to=max(frames - 1, 0))
            if self.human_slot is not None and fresh:
                self.show(frames - 1)  # a live game follows the newest frame
            elif self.cursor == 0 and not self.canvas.find_all():
                self.show(0)
        self._maybe_send_move()
        self.root.after(self.poll_ms, self._poll)

    # -- human player ----------------------------------------------------------
    def _on_key(self, event: tk.Event) -> None:
        if isinstance(event.widget, (ttk.Entry, ttk.Spinbox, ttk.Combobox, tk.Entry)):
            return  # typing into a form field, not playing
        move = KEYS.get(event.keysym)
        if move is not None:
            self.set_human_dir(move)

    def set_human_dir(self, move: str) -> None:
        self.human_dir = move

    def _maybe_send_move(self) -> None:
        """One stdin line per tick, sent only after the previous frame arrived."""

        if self.human_slot is None or not self.running or self._send_pending or self.error:
            return
        header = self.match.header
        frames = len(self.match.frames)
        if header is None or frames == 0 or frames - 1 >= header.ticks:
            return
        if self.moves_sent != frames - 1:
            return
        self._send_pending = True
        self.root.after(int(self.speed.get()), self._send_move)

    def _send_move(self) -> None:
        self._send_pending = False
        stdin = getattr(self.process, "stdin", None)
        if stdin is None or not self.running:
            return
        try:
            stdin.write(f"{self.human_dir}\n")
            stdin.flush()
            self.moves_sent += 1
        except (OSError, ValueError):
            pass  # the referee is gone; _finish reports why

    # -- finishing -------------------------------------------------------------
    def _finish(self, code: int, stderr: str) -> None:
        self.running = False
        self.finished = True
        self.process = None
        self.start_button.state(["!disabled"])
        if code != 0:
            self.error = stderr.strip() or f"exit {code}"
            self._set_status(f"LWT 退出码 {code}：{self.error[-200:]}", error=True)
        elif self.error is None:
            end = self.match.end
            winners = "、".join(self.match.bots[i].letter for i in end.winners) if end else "-"
            self._set_status(f"对局结束：胜者 {winners}；每个玩家的决策数 {self.match.decisions}")

    def save_to(self, path: str | Path) -> None:
        """Write the raw LWT protocol; `python -m app.lwt_gold verify` re-checks it."""

        Path(path).write_text("\n".join(self.raw) + "\n", encoding="utf-8", newline="\n")

    def _ask_save(self) -> None:
        if not self.finished or self.error is not None or not self.raw:
            self._set_status("对局完整结束后才能保存。", error=True)
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".gold", filetypes=[("Gold Rush 对局", "*.gold"), ("全部文件", "*.*")]
        )
        if path:
            self.save_to(path)
            self._set_status(f"已保存；可用 python -m app.lwt_gold verify {Path(path).name} 复盘核对")

    # -- playback ------------------------------------------------------------
    @property
    def match(self) -> Match:
        return self.builder.match

    def toggle_play(self) -> None:
        self._set_playing(not self.playing)

    def _set_playing(self, playing: bool) -> None:
        # Each start/resume gets a fresh token so an older timer chain stops
        # instead of doubling the playback speed.
        self.playing = playing
        self._play_token = getattr(self, "_play_token", 0) + 1
        self.play_button.configure(text="暂停" if playing else "播放")
        if playing:
            token = self._play_token
            self.root.after(int(self.speed.get()), lambda: self._advance(token))

    def _advance(self, token: int) -> None:
        if not self.playing or token != self._play_token:
            return
        if self.cursor + 1 < len(self.match.frames):
            self.show(self.cursor + 1)
        elif self.finished or not self.running:
            self._set_playing(False)
            return
        self.root.after(int(self.speed.get()), lambda: self._advance(token))

    def step(self, delta: int) -> None:
        if self.match.frames:
            self.show(min(max(self.cursor + delta, 0), len(self.match.frames) - 1))

    def _on_slider(self, value: str) -> None:
        index = int(float(value))
        if self.match.frames and index != self.cursor:
            self.show(min(index, len(self.match.frames) - 1))

    # -- drawing -------------------------------------------------------------
    def show(self, index: int) -> None:
        match = self.match
        if not match.frames or match.header is None:
            return
        self.cursor = index
        frame = match.frames[index]
        self.slider.set(index)
        self.tick_label.configure(text=f"tick {frame.tick}/{match.header.ticks}")
        self._draw_board(match, frame)
        for bot, label in zip(match.bots, self.score_labels):
            retired = match.retired_at(bot.id)
            state = f"  已退赛(第{retired}帧)" if retired is not None and retired <= frame.tick else ""
            who = "你" if bot.strategy == "human" else bot.strategy
            label.configure(
                text=f"{bot.letter} {who:<7} 得分 {frame.score[bot.id]:>2}  携带 {frame.carry[bot.id]}{state}",
                foreground=BOT_COLORS[bot.id],
            )
        for label in self.score_labels[len(match.bots):]:
            label.configure(text="")
        details = list(frame.events) or ["-"]
        if frame.order:
            details.append("到达顺序：" + " → ".join(match.bots[i].letter for i in frame.order))
        for crash in match.crashes:
            if crash.tick == frame.tick:
                details.append(f"{match.bots[crash.bot].letter} 崩溃：{crash.message}")
        self.events_label.configure(text="\n".join(details))

    def _draw_board(self, match: Match, frame) -> None:
        hdr = match.header
        assert hdr is not None
        self.canvas.delete("all")
        width = max(self.canvas.winfo_width(), 300)
        height = max(self.canvas.winfo_height(), 220)
        size = max(min(width // hdr.width, height // hdr.height), 8)
        bases = {bot.base: bot for bot in match.bots}
        for cell in range(hdr.width * hdr.height):
            x, y = (cell % hdr.width) * size, (cell // hdr.width) * size
            fill = COLORS["green_dark"] if match.wall(cell) else COLORS["surface_alt"]
            if cell in bases:
                fill = BOT_COLORS[bases[cell].id]
            self.canvas.create_rectangle(x, y, x + size, y + size, fill=fill, outline=COLORS["grid"])
            if cell in bases:
                self.canvas.create_rectangle(x + 3, y + 3, x + size - 3, y + size - 3, fill=COLORS["surface"], outline="")
        for cell in frame.gold:
            x, y = (cell % hdr.width) * size, (cell // hdr.width) * size
            pad = size // 4
            self.canvas.create_oval(x + pad, y + pad, x + size - pad, y + size - pad, fill="#e0a800", outline="#a87a00", tags=("gold",))
        for bot in match.bots:
            cell = frame.cells[bot.id]
            x, y = (cell % hdr.width) * size, (cell // hdr.width) * size
            retired = match.retired_at(bot.id)
            gone = retired is not None and retired <= frame.tick
            color = "#9aa49d" if gone else BOT_COLORS[bot.id]
            outline = "#111111" if bot.strategy == "human" else ""
            self.canvas.create_oval(x + 3, y + 3, x + size - 3, y + size - 3, fill=color, outline=outline, width=2, tags=("bot",))
            self.canvas.create_text(
                x + size / 2, y + size / 2, text="x" if gone else bot.letter,
                fill="#ffffff", font=system_font(self.root, max(size // 3, 8), "bold"),
            )

    def _set_status(self, text: str, *, error: bool = False) -> None:
        self.status.configure(text=text, style="StatusError.TLabel" if error else "Status.TLabel")

    # -- shutdown ------------------------------------------------------------
    def _stop_process(self) -> None:
        process, self.process = self.process, None
        if process is not None and getattr(process, "poll", lambda: 0)() is None:
            process.kill()  # type: ignore[attr-defined]

    def close(self) -> None:
        self.playing = False
        self.running = False
        self._play_token = getattr(self, "_play_token", 0) + 1
        self._stop_process()
        self.root.destroy()


def main() -> int:
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"lwt_gold: Tk is not available ({exc}); use `python -m app.lwt_gold play`.")
        return 3
    GoldViewer(root)
    root.minsize(1060, 640)
    root.mainloop()
    return 0
