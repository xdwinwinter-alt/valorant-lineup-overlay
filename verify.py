"""Check the parts that can be checked without a game running.

    python verify.py

1. Every hotkey in config.json parses to a Windows modifier + key code.
2. Every indexed image exists and opens as an image.
3. The map and phase filters return the right subset.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

from hotkeys import parse_combo
from library import PHASE_KEYWORDS, ROOT, by_map, filter_entries, scan, tags_for

BASE = Path(__file__).parent


def main() -> int:
    failures: list[str] = []

    config = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    for name, combo in config["hotkeys"].items():
        try:
            modifiers, vk = parse_combo(combo)
        except ValueError as error:
            failures.append(f"hotkey {name}: {error}")
            continue
        print(f"hotkey {name:12s} {combo:18s} modifiers=0x{modifiers:02x} vk=0x{vk:02x}")

    for bad in ("ctrl+alt", "ctrl+alt+nope", "ctrl+alt+a+b"):
        try:
            parse_combo(bad)
        except ValueError:
            pass
        else:
            failures.append(f"{bad!r} should have been rejected")

    entries = scan()
    if not entries:
        print(f"\nno images in {ROOT}", file=sys.stderr)
        print("run: python make_demo_cards.py", file=sys.stderr)
        return 1

    maps = by_map(entries)
    print(f"\nindexed {len(entries)} images across {len(maps)} maps: {', '.join(maps)}")

    for entry in entries:
        if not entry.path.exists():
            failures.append(f"missing file {entry.path}")
            continue
        try:
            with Image.open(entry.path) as image:
                width, height = image.size
                image.verify()
        except OSError as error:
            failures.append(f"{entry.path.name}: {error}")
            continue
        tags = ",".join(sorted(entry.tags)) or "-"
        print(f"  {entry.map:10s} {entry.agent:10s} {entry.title:34s} {width}x{height} [{tags}]")

    # The map filter must never return another map's entries.
    for wanted in maps:
        subset = filter_entries(entries, map_name=wanted)
        if any(entry.map != wanted for entry in subset):
            failures.append(f"filter for {wanted} leaked another map")
        print(f"filter map {wanted:10s} -> {len(subset)} entries")

    # The phase filter must only return entries that carry that tag.
    for phase in PHASE_KEYWORDS:
        subset = filter_entries(entries, phase=phase)
        if any(phase not in entry.tags for entry in subset):
            failures.append(f"phase filter {phase} returned an untagged entry")
        print(f"filter phase {phase:12s} -> {len(subset)} entries")

    # Tagging itself must be sane: post-plant text gets the tag, "no" text does not.
    if "post_plant" not in tags_for("a_post_plant_venom_wall.png".removesuffix(".png")):
        failures.append("tags_for missed a post-plant file name")
    if tags_for("random_thing"):
        failures.append("tags_for invented a tag for an unlabelled file")

    if failures:
        print("\nFAIL")
        for failure in failures:
            print(f"  {failure}")
        return 1

    print("\nPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
