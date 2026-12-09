"""File the shots from `lineups/_inbox/` into map / agent folders, fast.

One key per image:

    p   post-plant      a   attack
    d   defence         r   retake
    x   reject          s   skip for now
    q   quit

The map and agent are asked once (or passed on the command line) and reused for
the whole sitting. Each press moves the file and shows the next shot. The tag
becomes a prefix, so `Ctrl+Alt+P` in the overlay finds it.

    python sort.py --map Ascent --agent Sova
    python sort.py
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageTk

from capture import INBOX, list_inbox
from library import ROOT

BASE = Path(__file__).parent
CONFIG_PATH = BASE / "config.json"

TAGS = {
    "p": "post_plant",
    "a": "attack",
    "d": "defence",
    "r": "retake",
}

INK = "#e6edf3"
MUTED = "#8b949e"
PANEL = "#0d1117"
ACCENT = "#4c8dff"
GOOD = "#3fb950"


def destination(
    lineup_root: Path, map_name: str, agent: str, tag: str, source: Path
) -> Path:
    """Where a tagged shot belongs. Raises ValueError on an unknown tag."""
    if tag not in TAGS.values():
        raise ValueError(f"unknown tag {tag!r}")
    if not map_name.strip() or not agent.strip():
        raise ValueError("map and agent must not be empty")
    folder = Path(lineup_root) / map_name.strip() / agent.strip()
    return folder / f"{tag}_{source.stem}.png"


def unique(path: Path) -> Path:
    """Never overwrite an existing lineup."""
    if not path.exists():
        return path
    n = 2
    while True:
        candidate = path.with_name(f"{path.stem}_{n}{path.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def load_saved() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("sort", {})
    except json.JSONDecodeError:
        return {}


def save_saved(map_name: str, agent: str) -> None:
    config = {}
    if CONFIG_PATH.exists():
        try:
            config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            config = {}
    config["sort"] = {"map": map_name, "agent": agent}
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


class Sorter:
    def __init__(self, root: tk.Tk, queue: list[Path], map_name: str, agent: str) -> None:
        self.root = root
        self.queue = queue
        self.position = 0
        self.map_name = map_name
        self.agent = agent
        self.counts = {"filed": 0, "skipped": 0, "rejected": 0}
        self._photo: ImageTk.PhotoImage | None = None

        root.title("Sort lineups")
        root.configure(bg=PANEL)
        root.attributes("-topmost", True)

        self.header = tk.Label(
            root, bg=PANEL, fg=INK, font=("Segoe UI", 12, "bold"), anchor="w", padx=14, pady=10
        )
        self.header.pack(fill="x")

        self.image_label = tk.Label(root, bg=PANEL, bd=0)
        self.image_label.pack(padx=12)

        self.hint = tk.Label(
            root,
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
            padx=14,
            pady=8,
        )
        self.hint.pack(fill="x")

        self.keys = tk.Label(
            root,
            bg=PANEL,
            fg=ACCENT,
            font=("Consolas", 10, "bold"),
            anchor="w",
            padx=14,
            pady=6,
        )
        self.keys.pack(fill="x")
        self.keys.config(text="p post-plant   a attack   d defence   r retake   x reject   s skip   q quit")

        root.bind("<Key>", self.on_key)
        root.focus_force()
        self.render()

    def current(self) -> Path | None:
        if self.position >= len(self.queue):
            return None
        return self.queue[self.position]

    def render(self) -> None:
        source = self.current()
        if source is None:
            self.header.config(text=f"done · {self.map_name} / {self.agent}")
            self.hint.config(
                text=(
                    f"filed {self.counts['filed']} · skipped {self.counts['skipped']}"
                    f" · rejected {self.counts['rejected']}   (q to close)"
                )
            )
            self.keys.config(text="")
            self.image_label.configure(image="", text="All done.", fg=GOOD, font=("Segoe UI", 20, "bold"))
            return

        self.header.config(
            text=f"{self.position + 1} / {len(self.queue)}   ·   {self.map_name} / {self.agent}"
        )
        self.hint.config(text=source.name)

        try:
            with Image.open(source) as opened:
                image = opened.convert("RGB")
        except OSError as error:
            self.image_label.configure(image="", text=f"cannot open {source.name}: {error}", fg=MUTED)
            return

        image.thumbnail((1100, 620), Image.LANCZOS)
        self._photo = ImageTk.PhotoImage(image)
        self.image_label.configure(image=self._photo, text="")

    def advance(self) -> None:
        self.position += 1
        self.render()

    def file(self, tag: str) -> None:
        source = self.current()
        if source is None:
            return
        target = unique(destination(ROOT, self.map_name, self.agent, tag, source))
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(target))
        self.counts["filed"] += 1
        self.advance()

    def reject(self) -> None:
        source = self.current()
        if source is None:
            return
        folder = INBOX / "rejected"
        folder.mkdir(parents=True, exist_ok=True)
        target = unique(folder / source.name)
        shutil.move(str(source), str(target))
        self.counts["rejected"] += 1
        self.advance()

    def on_key(self, event) -> None:
        key = event.keysym.lower()
        if key in TAGS:
            self.file(TAGS[key])
        elif key == "x":
            self.reject()
        elif key == "s":
            self.counts["skipped"] += 1
            self.advance()
        elif key in ("q", "escape"):
            self.finish()

    def finish(self) -> None:
        save_saved(self.map_name, self.agent)
        print(
            f"filed {self.counts['filed']}, skipped {self.counts['skipped']}, "
            f"rejected {self.counts['rejected']} into {ROOT / self.map_name / self.agent}"
        )
        self.root.destroy()


def ask(prompt: str, initial: str) -> str:
    from tkinter import simpledialog

    root = tk.Tk()
    root.withdraw()
    answer = simpledialog.askstring("Sort lineups", prompt, initialvalue=initial, parent=root)
    root.destroy()
    return (answer or initial).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", dest="map_name", default=None)
    parser.add_argument("--agent", default=None)
    args = parser.parse_args()

    shots = list_inbox()
    if not shots:
        print(f"nothing in {INBOX}")
        print("start capture.py first, or move some screenshots there yourself.")
        return 1

    saved = load_saved()
    map_name = args.map_name or saved.get("map") or ""
    agent = args.agent or saved.get("agent") or "Sova"

    if not map_name:
        map_name = ask("Map name (matches the lineups/<Map> folder):", "Ascent")
    if not agent:
        agent = ask("Agent name (matches the lineups/<Agent> folder):", "Sova")

    if not map_name or not agent:
        print("map and agent are required", file=sys.stderr)
        return 1

    root = tk.Tk()
    Sorter(root, shots, map_name, agent)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
