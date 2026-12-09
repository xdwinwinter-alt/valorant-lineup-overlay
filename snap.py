"""Dev helper: grab the overlay window to a PNG so the README can show it."""

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

from PIL import ImageGrab

OUT = Path(__file__).parent / "docs" / "screenshot.png"
TITLE = "Lineup overlay"


def main() -> int:
    user32 = ctypes.windll.user32
    hwnd = 0
    for _ in range(50):
        hwnd = user32.FindWindowW(None, TITLE)
        if hwnd:
            break
        time.sleep(0.1)
    if not hwnd:
        print(f"window {TITLE!r} not found", file=sys.stderr)
        return 1

    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    box = (rect.left, rect.top, rect.right, rect.bottom)
    print(f"window box: {box}")

    OUT.parent.mkdir(exist_ok=True)
    ImageGrab.grab(bbox=box, all_screens=True).save(OUT)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
