"""Check the capture/sort logic without touching the screen.

    python verify_capture.py

1. save_shot writes a real PNG to the folder, with a sortable name.
2. destination builds the right map/agent/tag path.
3. unknown tags and empty map/agent are rejected.
4. unique() never overwrites an existing lineup.
"""

from __future__ import annotations

import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from PIL import Image

from capture import save_shot
from sort import TAGS, destination, unique

NAME = re.compile(r"^\d{8}_\d{6}_\d{3}\.png$")


def main() -> int:
    failures: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 1. Fake screen grab -> real file on disk.
        stamp = datetime(2026, 12, 9, 14, 30, 22, 123000)
        path = save_shot(
            root / "inbox",
            when=stamp,
            grab=lambda: Image.new("RGB", (64, 48), (200, 10, 10)),
        )
        if not path.exists():
            failures.append("save_shot did not write a file")
        else:
            with Image.open(path) as image:
                if image.size != (64, 48):
                    failures.append(f"unexpected size {image.size}")
            if not NAME.match(path.name):
                failures.append(f"unexpected name {path.name}")
            print(f"save_shot -> {path.name} ({path.stat().st_size} bytes)")

        # 2. destination layout.
        source = root / "inbox" / "20261209_143022_123.png"
        target = destination(root / "lineups", "Ascent", "Sova", "post_plant", source)
        expected = root / "lineups" / "Ascent" / "Sova" / "post_plant_20261209_143022_123.png"
        if target != expected:
            failures.append(f"destination wrong: {target}")
        print(f"destination -> {target.relative_to(root)}")

        # 3. reject bad input.
        for bad_tag in ("nope", "", "attack;"):
            try:
                destination(root / "lineups", "Ascent", "Sova", bad_tag, source)
            except ValueError:
                pass
            else:
                failures.append(f"tag {bad_tag!r} should have been rejected")
        for bad_map, bad_agent in (("", "Sova"), ("Ascent", "")):
            try:
                destination(root / "lineups", bad_map, bad_agent, "attack", source)
            except ValueError:
                pass
            else:
                failures.append(f"empty map/agent should have been rejected")

        # 4. unique() must not clobber.
        clash = root / "lineups" / "Ascent" / "Sova" / "attack_x.png"
        clash.parent.mkdir(parents=True, exist_ok=True)
        clash.write_bytes(b"x")
        second = unique(clash)
        if second == clash or not second.name.startswith("attack_x_"):
            failures.append(f"unique did not rename: {second.name}")
        print(f"unique -> {second.name}")

        if set(TAGS) != {"p", "a", "d", "r"}:
            failures.append(f"unexpected tag keys {sorted(TAGS)}")

    if failures:
        print("\nFAIL")
        for failure in failures:
            print(f"  {failure}")
        return 1

    print("\nPASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
