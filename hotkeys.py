"""Global hotkeys through the Windows API.

`RegisterHotKey` needs a message loop in the thread that registered it, so the
listener runs its own thread and pushes names into a queue. The Tk app drains
that queue on its own timer, which keeps every UI call on the UI thread.
"""

from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes
from queue import Queue
from typing import Dict, Tuple

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008

WM_HOTKEY = 0x0312

MODIFIERS = {
    "alt": MOD_ALT,
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
}

KEYS = {
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "esc": 0x1B,
    "space": 0x20,
    "tab": 0x09,
    "enter": 0x0D,
}

user32 = ctypes.windll.user32


def parse_combo(combo: str) -> Tuple[int, int]:
    """Turn "ctrl+alt+right" into (modifier flags, virtual key code)."""
    parts = [part.strip().lower() for part in combo.split("+") if part.strip()]
    if not parts:
        raise ValueError(f"empty hotkey: {combo!r}")

    modifiers = 0
    key: str | None = None
    for part in parts:
        if part in MODIFIERS:
            modifiers |= MODIFIERS[part]
        else:
            if key is not None:
                raise ValueError(f"two keys in {combo!r}")
            key = part

    if key is None:
        raise ValueError(f"no key in {combo!r}")

    if key in KEYS:
        return modifiers, KEYS[key]
    if len(key) == 1 and key.isalnum():
        return modifiers, ord(key.upper())
    if key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        return modifiers, 0x70 + int(key[1:]) - 1
    if key == "insert":
        return modifiers, 0x2D
    if key == "delete":
        return modifiers, 0x2E
    if key == "home":
        return modifiers, 0x24
    if key == "end":
        return modifiers, 0x23

    raise ValueError(f"unknown key {key!r} in {combo!r}")


class HotkeyListener(threading.Thread):
    def __init__(self, bindings: Dict[str, str], sink: Queue) -> None:
        super().__init__(daemon=True)
        self.bindings = bindings
        self.sink = sink
        self.failures: list[str] = []

    def run(self) -> None:
        by_id: Dict[int, str] = {}
        for offset, (name, combo) in enumerate(sorted(self.bindings.items())):
            try:
                modifiers, vk = parse_combo(combo)
            except ValueError as error:
                self.failures.append(str(error))
                continue
            hotkey_id = 0x100 + offset
            if user32.RegisterHotKey(None, hotkey_id, modifiers, vk):
                by_id[hotkey_id] = name
            else:
                self.failures.append(f"{combo} is already taken by another app")

        try:
            message = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) != 0:
                if message.message == WM_HOTKEY:
                    name = by_id.get(int(message.wParam))
                    if name:
                        self.sink.put(name)
        finally:
            for hotkey_id in by_id:
                user32.UnregisterHotKey(None, hotkey_id)
