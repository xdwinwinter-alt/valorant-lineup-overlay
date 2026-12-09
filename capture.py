"""One key saves the screen. Nothing else happens until after the match.

During a round you press Ctrl+Shift+S and a PNG lands in `lineups/_inbox/`. No
window opens, no typing, no focus change. Then `python sort.py` files them into
map / agent folders in a few seconds per image.

This is just a screenshot, the same as pressing Print Screen. It does not read
the game, the memory, or the network.

    python capture.py                 # listen until Ctrl+C
    python capture.py --hotkey ctrl+shift+s
    python capture.py --once          # take one shot and exit (test)
    python capture.py --quiet         # no confirmation beep
"""

from __future__ import annotations

import argparse
import queue
import sys
import time
from datetime import datetime
from pathlib import Path

from PIL import ImageGrab

from hotkeys import HotkeyListener
from library import ROOT

INBOX = ROOT / "_inbox"
DEFAULT_HOTKEY = "ctrl+shift+s"


def grab_screen():
    """Capture every monitor at native resolution."""
    return ImageGrab.grab(all_screens=True)


def new_path(folder, when: datetime | None = None) -> Path:
    """A unique, sortable file name. Milliseconds avoid mid-round collisions."""
    when = when or datetime.now()
    stamp = when.strftime("%Y%m%d_%H%M%S_%f")[:-3]
    return Path(folder) / f"{stamp}.png"


def save_shot(folder, when: datetime | None = None, grab=grab_screen) -> Path:
    """Grab the screen and write it to `folder`. Returns the path written."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    image = grab()
    path = new_path(folder, when)
    image.save(path)
    return path


def list_inbox(folder=INBOX) -> list[Path]:
    folder = Path(folder)
    if not folder.exists():
        return []
    return sorted(
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    )


def beep() -> None:
    try:
        import winsound

        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except Exception:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hotkey", default=DEFAULT_HOTKEY, help="global hotkey combo")
    parser.add_argument("--folder", default=str(INBOX), help="where shots are saved")
    parser.add_argument("--once", action="store_true", help="take one shot and exit")
    parser.add_argument("--quiet", action="store_true", help="do not beep")
    args = parser.parse_args()

    if sys.platform != "win32":
        raise SystemExit("this uses Windows global hotkeys and ImageGrab")

    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    folder = Path(args.folder)

    if args.once:
        path = save_shot(folder)
        print(f"saved {path}")
        return 0

    events: queue.Queue[str] = queue.Queue()
    listener = HotkeyListener({"capture": args.hotkey}, events)
    listener.start()

    time.sleep(0.25)
    if listener.failures:
        for failure in listener.failures:
            print(f"hotkey error: {failure}", file=sys.stderr)
        print("pick another combo with --hotkey, e.g. ctrl+shift+x", file=sys.stderr)
        return 1

    print(f"ready. press {args.hotkey} to save a shot into {folder}")
    print("Ctrl+C to stop.")

    saved = 0
    try:
        while True:
            events.get()
            path = save_shot(folder)
            saved += 1
            print(f"[{saved}] saved {path.name}")
            if not args.quiet:
                beep()
    except KeyboardInterrupt:
        print(f"\nstopped after {saved} shot(s). next: python sort.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
