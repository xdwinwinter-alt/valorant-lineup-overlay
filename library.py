"""Index the lineup images you drop into `lineups/`.

Layout:

    lineups/
      Ascent/
        Sova/
          attack_recon_from_A.png
          defence_recon_retake.png
        Viper/
          post_plant_B_default.png

The folder names become the map and agent, the file name becomes the title.
Nothing is downloaded: every image is one you supplied yourself.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import FrozenSet, List

ROOT = Path(__file__).parent / "lineups"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

# Filename keywords -> phase tag. A file can carry more than one tag, so
# "defence_retake_B" counts as both defence and retake. Purely a label you
# choose in the file name; nothing here is read from the game.
PHASE_KEYWORDS = {
    "post_plant": ("post plant", "postplant", "post-plant", "after plant"),
    "retake": ("retake",),
    "attack": ("attack", "attacking"),
    "defence": ("defence", "defense", "defending"),
}


def tags_for(text: str) -> FrozenSet[str]:
    lowered = text.lower().replace("_", " ").replace("-", " ")
    found = set()
    for tag, words in PHASE_KEYWORDS.items():
        if any(word in lowered for word in words):
            found.add(tag)
    return frozenset(found)


@dataclass(frozen=True)
class Lineup:
    map: str
    agent: str
    title: str
    path: Path

    @property
    def label(self) -> str:
        return f"{self.map} · {self.agent} · {self.title}"

    @property
    def tags(self) -> FrozenSet[str]:
        return tags_for(self.path.stem)


def scan(root: Path = ROOT) -> List[Lineup]:
    """Return every lineup image, sorted by map, agent, then title."""
    root = Path(root)
    if not root.exists():
        return []

    found: List[Lineup] = []
    for map_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for agent_dir in sorted(p for p in map_dir.iterdir() if p.is_dir()):
            for file in sorted(agent_dir.iterdir()):
                if file.is_file() and file.suffix.lower() in IMAGE_SUFFIXES:
                    found.append(
                        Lineup(
                            map=map_dir.name,
                            agent=agent_dir.name,
                            title=file.stem.replace("_", " "),
                            path=file,
                        )
                    )
    return found


def by_map(entries: List[Lineup]) -> List[str]:
    return sorted({entry.map for entry in entries})


def filter_entries(
    entries: List[Lineup],
    map_name: str | None = None,
    phase: str | None = None,
) -> List[Lineup]:
    """Return entries matching a map name and/or a phase tag."""
    chosen = entries
    if map_name is not None:
        chosen = [entry for entry in chosen if entry.map == map_name]
    if phase is not None:
        chosen = [entry for entry in chosen if phase in entry.tags]
    return chosen
