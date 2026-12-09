"""A lineup overlay you drive with hotkeys.

It never reads the game. It shows a picture you already had, on demand, and
that is the whole feature.

    python overlay.py            # start in the tray-less background, hotkeys active
    python overlay.py --show     # open the overlay immediately
    python overlay.py --list     # print what is indexed

Hotkeys (change them in config.json):

    Ctrl+Alt+L      show / hide
    Ctrl+Alt+P      toggle "post-plant only" and show the card
    Ctrl+Alt+0      clear the phase filter
    Ctrl+Alt+Right  next lineup
    Ctrl+Alt+Left   previous lineup
    Ctrl+Alt+Down   next map
    Ctrl+Alt+Up     previous map
    Esc             hide
"""

from __future__ import annotations

import argparse
import ctypes
import json
import queue
import sys
from pathlib import Path

import tkinter as tk
from PIL import Image, ImageDraw, ImageFont, ImageTk

from hotkeys import HotkeyListener
from library import ROOT as LINEUP_ROOT
from library import Lineup, by_map, filter_entries, scan

BASE = Path(__file__).parent
CONFIG_PATH = BASE / "config.json"

DEFAULTS = {
    "hotkeys": {
        "toggle": "ctrl+alt+l",
        "next": "ctrl+alt+right",
        "previous": "ctrl+alt+left",
        "map_next": "ctrl+alt+down",
        "map_previous": "ctrl+alt+up",
        "post_plant": "ctrl+alt+p",
        "phase_clear": "ctrl+alt+0",
    },
    "size": {"width": 680, "height": 460},
    "opacity": 1.0,
    "position": {"x": None, "y": None},
}

INK = "#e6edf3"
MUTED = "#8b949e"
PANEL = "#0d1117"
ACCENT = "#4c8dff"


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            saved = {}
    else:
        saved = {}

    config = json.loads(json.dumps(DEFAULTS))
    for key, value in saved.items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    return config


def save_config(config: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "arialbd.ttf" if bold else "arial.ttf"
    for candidate in (name, "segoeui.ttf", "segoeuib.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def empty_card(width: int, height: int) -> Image.Image:
    """Shown when no images are indexed yet."""
    card = Image.new("RGB", (width, height), "#111823")
    draw = ImageDraw.Draw(card)
    draw.rectangle((1, 1, width - 2, height - 2), outline="#2b3543", width=2)

    draw.text((36, 40), "No lineups indexed yet", font=font(34, bold=True), fill=INK)
    lines = [
        "Put images here:",
        "  lineups/<Map>/<Agent>/<name>.png",
        "",
        "Example:",
        "  lineups/Ascent/Sova/attack_recon_from_A.png",
        "",
        "Then press Ctrl+Alt+L.",
    ]
    y = 110
    for line in lines:
        draw.text((36, y), line, font=font(21), fill=MUTED if line.startswith(" ") else INK)
        y += 34
    return card


class Overlay:
    def __init__(self, config: dict, click_through: bool = False) -> None:
        self.config = config
        self.click_through = click_through
        self.entries: list[Lineup] = scan()
        self.maps = by_map(self.entries)
        self.map_index = -1  # -1 means all maps
        self.phase: str | None = None
        self.index = 0
        self.visible = False
        self._moved = False
        self._drag_offset = (0, 0)
        self._window_size = (int(config["size"]["width"]), int(config["size"]["height"]))
        self._photo: ImageTk.PhotoImage | None = None

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("lineup-overlay-host")

        self.window = tk.Toplevel(self.root)
        self.window.withdraw()
        self.window.title("Lineup overlay")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        try:
            self.window.attributes("-alpha", float(config["opacity"]))
        except tk.TclError:
            pass

        self.frame = tk.Frame(self.window, bg=PANEL, highlightthickness=1, highlightbackground="#2b3543")
        self.frame.pack(fill="both", expand=True)

        self.image_label = tk.Label(self.frame, bg=PANEL, bd=0)
        self.image_label.pack()

        self.caption = tk.Label(
            self.frame,
            bg=PANEL,
            fg=INK,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
            padx=12,
            pady=8,
        )
        self.caption.pack(fill="x")

        self.hint = tk.Label(
            self.frame,
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
            padx=12,
            pady=0,
        )
        self.hint.pack(fill="x", pady=(0, 8))

        for widget in (self.image_label, self.caption, self.hint, self.frame):
            widget.bind("<Button-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_move)

        self.window.bind("<Escape>", lambda _event: self.hide())

        self.events: queue.Queue[str] = queue.Queue()
        self.listener = HotkeyListener(config["hotkeys"], self.events)
        self.listener.start()

        self.root.after(40, self._drain_events)

    # ---------------------------------------------------------------- state

    def filtered(self) -> list[Lineup]:
        map_name = None if self.map_index < 0 or not self.maps else self.maps[self.map_index]
        return filter_entries(self.entries, map_name=map_name, phase=self.phase)

    def current_map_name(self) -> str:
        if self.map_index < 0 or not self.maps:
            return "all maps"
        return self.maps[self.map_index]

    def current_phase_name(self) -> str:
        return "all phases" if self.phase is None else self.phase.replace("_", " ")

    def toggle_phase(self, phase: str) -> None:
        """Set or clear a phase filter and show the card straight away."""
        self.phase = None if self.phase == phase else phase
        self.index = 0
        if not self.visible:
            self.show()
        else:
            self.render()

    def clear_phase(self) -> None:
        self.phase = None
        self.index = 0
        if self.visible:
            self.render()

    def step(self, delta: int) -> None:
        entries = self.filtered()
        if not entries:
            return
        self.index = (self.index + delta) % len(entries)
        self.render()

    def cycle_map(self, delta: int) -> None:
        if not self.maps:
            return
        # -1 is "all maps", then 0..len-1
        total = len(self.maps) + 1
        position = self.map_index + 1
        position = (position + delta) % total
        self.map_index = position - 1
        self.index = 0
        self.render()

    # ------------------------------------------------------------------ ui

    def render(self) -> None:
        width = int(self.config["size"]["width"])
        height = int(self.config["size"]["height"])
        entries = self.filtered()

        if not entries:
            card = empty_card(width, height)
            self.caption.config(text=f"no images · {self.current_map_name()} · {self.current_phase_name()}")
        else:
            self.index %= len(entries)
            entry = entries[self.index]
            try:
                with Image.open(entry.path) as source:
                    card = source.convert("RGB")
            except OSError:
                card = empty_card(width, height)
                self.caption.config(text=f"could not open {entry.path.name}")
                self._show_card(card)
                return
            card.thumbnail((width, height), Image.LANCZOS)
            self.caption.config(
                text=f"{entry.label}   ({self.index + 1}/{len(entries)})"
            )

        self.hint.config(
            text=(
                f"{self.current_map_name()} · {self.current_phase_name()}"
                "  ·  Ctrl+Alt+P post-plant  ·  ←/→ lineup  ·  ↑/↓ map"
            )
        )
        self._show_card(card)

    def _show_card(self, card: Image.Image) -> None:
        self._photo = ImageTk.PhotoImage(card)
        self.image_label.configure(image=self._photo)

        # Ask Tk for the frame's real height instead of adding up the parts: the
        # frame border and the hint's bottom padding were being left out, which
        # clipped the last line of the hint.
        self.window.update_idletasks()
        border = 2 * int(self.frame.cget("highlightthickness"))
        width = card.width + border
        total_height = self.frame.winfo_reqheight()
        self._window_size = (width, total_height)
        self.window.geometry(f"{width}x{total_height}")

    def _place(self) -> None:
        screen_w = self.window.winfo_screenwidth()
        screen_h = self.window.winfo_screenheight()
        width, height = self._window_size

        x = self.config["position"].get("x")
        y = self.config["position"].get("y")
        if x is None or y is None:
            # Bottom-right by default so the minimap in the top-left stays clear.
            x = screen_w - width - 28
            y = screen_h - height - 72
        else:
            # A saved position from another monitor or resolution must not land off screen.
            x = max(0, min(int(x), max(0, screen_w - width)))
            y = max(0, min(int(y), max(0, screen_h - height)))

        self.window.geometry(f"{width}x{height}+{int(x)}+{int(y)}")

    def show(self) -> None:
        self.render()

        # Showing the window must not pull keyboard focus away from the game.
        user32 = ctypes.windll.user32
        previous = user32.GetForegroundWindow()
        self.window.deiconify()
        self._place()
        self._raise_without_activating()
        self.visible = True
        if previous:
            user32.SetForegroundWindow(previous)
        if self.click_through:
            self._make_click_through()

    def _raise_without_activating(self) -> None:
        HWND_TOPMOST = -1
        SWP_NOSIZE = 0x0001
        SWP_NOMOVE = 0x0002
        SWP_NOACTIVATE = 0x0010
        self.window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(self.window.winfo_id())
        if not hwnd:
            hwnd = self.window.winfo_id()
        ctypes.windll.user32.SetWindowPos(
            hwnd,
            HWND_TOPMOST,
            0,
            0,
            0,
            0,
            SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE,
        )

    def hide(self) -> None:
        self._remember_position()
        self.window.withdraw()
        self.visible = False

    def toggle(self) -> None:
        if self.visible:
            self.hide()
        else:
            self.show()

    def _remember_position(self) -> None:
        # Only persist a position the user chose by dragging. A stray hide while
        # the window sits at 0,0 must not park it over the minimap forever.
        if not self.visible or not self._moved:
            return
        try:
            self.config["position"]["x"] = self.window.winfo_x()
            self.config["position"]["y"] = self.window.winfo_y()
            save_config(self.config)
        except tk.TclError:
            pass

    def _make_click_through(self) -> None:
        self.window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(self.window.winfo_id())
        if not hwnd:
            hwnd = self.window.winfo_id()
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
        )

    # --------------------------------------------------------------- events

    def _drag_start(self, event) -> None:
        self._drag_offset = (event.x_root - self.window.winfo_x(), event.y_root - self.window.winfo_y())

    def _drag_move(self, event) -> None:
        offset_x, offset_y = getattr(self, "_drag_offset", (0, 0))
        self._moved = True
        self.window.geometry(f"+{event.x_root - offset_x}+{event.y_root - offset_y}")

    def _drain_events(self) -> None:
        try:
            while True:
                name = self.events.get_nowait()
                self.dispatch(name)
        except queue.Empty:
            pass
        self.root.after(40, self._drain_events)

    def dispatch(self, name: str) -> None:
        actions = {
            "toggle": self.toggle,
            "next": lambda: self.step(1),
            "previous": lambda: self.step(-1),
            "map_next": lambda: self.cycle_map(1),
            "map_previous": lambda: self.cycle_map(-1),
            "post_plant": lambda: self.toggle_phase("post_plant"),
            "phase_clear": self.clear_phase,
        }
        action = actions.get(name)
        if action:
            action()

    def run(self, show: bool = False) -> None:
        for failure in self.listener.failures:
            print(f"hotkey warning: {failure}", file=sys.stderr)
        if show:
            self.root.after(100, self.show)
        self.root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", action="store_true", help="open the overlay on start")
    parser.add_argument("--list", action="store_true", help="print the indexed lineups")
    parser.add_argument(
        "--click-through",
        action="store_true",
        help="let clicks pass through the overlay (cannot drag while active)",
    )
    args = parser.parse_args()

    if sys.platform != "win32":
        raise SystemExit("this overlay uses Windows global hotkeys")

    if args.list:
        entries = scan()
        if not entries:
            print(f"nothing in {LINEUP_ROOT}")
            print("expected: lineups/<Map>/<Agent>/<name>.png")
            return
        for entry in entries:
            tags = ",".join(sorted(entry.tags)) or "-"
            print(f"{entry.map:12s} {entry.agent:12s} {entry.title:40s} [{tags}] {entry.path.name}")
        print(f"\n{len(entries)} images, {len(by_map(entries))} maps")
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    app = Overlay(load_config(), click_through=args.click_through)
    app.run(show=args.show)


if __name__ == "__main__":
    main()
