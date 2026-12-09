"""Draw placeholder cards so the overlay has something to show on a fresh clone.

These are not real lineups and contain no game assets. Replace them with your
own screenshots; the folder layout is what matters.

    python make_demo_cards.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent / "lineups"

CARDS = [
    ("Ascent", "Sova", "attack recon from A main", "A"),
    ("Ascent", "Sova", "defence recon retake", "B"),
    ("Ascent", "Sova", "post plant recon B default from B main", "B"),
    ("Ascent", "Viper", "post plant venom wall", "A"),
    ("Haven", "Sova", "attack recon over garage", "C"),
    ("Haven", "Sova", "defence retake recon A", "A"),
    ("Haven", "Omen", "one way smoke window", "A"),
    ("Haven", "Omen", "retake tp short", "B"),
]

WIDTH, HEIGHT = 1280, 720


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "arialbd.ttf" if bold else "arial.ttf"
    for candidate in (name, "segoeui.ttf", "segoeuib.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def card(map_name: str, agent: str, title: str, site: str) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), "#11161f")
    draw = ImageDraw.Draw(image)

    # Schematic, not a map.
    draw.rectangle((30, 30, WIDTH - 30, HEIGHT - 30), outline="#2c3644", width=3)
    for i in range(4):
        x = 90 + i * 260
        draw.rectangle((x, 170, x + 190, 330), outline="#394454", width=2)
        draw.rectangle((x + 40, 380, x + 150, 520), outline="#394454", width=2)

    draw.text((70, 70), f"{map_name}  ·  {site} site", font=font(44, bold=True), fill="#e6edf3")
    draw.text((70, 130), f"{agent}  —  {title}", font=font(28), fill="#8b949e")

    draw.line((170, 250, 640, 450), fill="#4c8dff", width=4)
    draw.ellipse((640 - 12, 450 - 12, 640 + 12, 450 + 12), outline="#4c8dff", width=4)
    draw.line((640 - 26, 450, 640 + 26, 450), fill="#4c8dff", width=2)
    draw.line((640, 450 - 26, 640, 450 + 26), fill="#4c8dff", width=2)

    draw.text((70, HEIGHT - 110), "PLACEHOLDER", font=font(46, bold=True), fill="#37404d")
    draw.text(
        (70, HEIGHT - 60),
        "replace with your own screenshot — this is a layout demo, not a lineup",
        font=font(20),
        fill="#4a5666",
    )

    watermark = Image.new("RGBA", image.size, (0, 0, 0, 0))
    wm = ImageDraw.Draw(watermark)
    wm.text((WIDTH - 520, 300), "DEMO", font=font(140, bold=True), fill=(255, 255, 255, 14))
    return Image.alpha_composite(image.convert("RGBA"), watermark).convert("RGB")


def main() -> None:
    for map_name, agent, title, site in CARDS:
        folder = ROOT / map_name / agent
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{site.lower()}_{title.replace(' ', '_')}.png"
        path = folder / name
        card(map_name, agent, title, site).save(path)
        print(f"wrote {path.relative_to(ROOT.parent)}")


if __name__ == "__main__":
    main()
