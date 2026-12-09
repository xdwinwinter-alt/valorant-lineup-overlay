# Valorant lineup overlay

A hotkey overlay that shows a lineup card you already have. It does not read the
game, does not know your map or agent, and never tells you what to do.

[![verify](https://github.com/xdwinwinter-alt/valorant-lineup-overlay/actions/workflows/verify.yml/badge.svg)](https://github.com/xdwinwinter-alt/valorant-lineup-overlay/actions/workflows/verify.yml)

That is on purpose. Riot bans overlays that feed you live decisions during a
match. This one only puts a picture you could have opened on a second monitor in
front of you, when you ask for it.

![overlay](docs/screenshot.png)

## What it does

- `Ctrl+Alt+L` shows or hides the card.
- `Ctrl+Alt+P` sets the post-plant filter and shows the card in one press.
- `Ctrl+Alt+0` clears the filter.
- `←` / `→` page through the lineups for the selected map.
- `↑` / `↓` change the map filter.
- Drag it anywhere; the position is remembered.
- Stays above the game window without stealing keyboard focus.

## What it does not do

- It does not read your screen, the game's memory, or the network.
- It does not detect your agent or map. You pick the map with `↑`/`↓`. Reading
  the game to pick it automatically is exactly the step that turns a reference
  card into a banned assistant.
- It does not know where the spike is planted. You press `Ctrl+Alt+P` and it
  filters to the cards whose file name is tagged post-plant. Detecting the
  plant from the screen is live game state, which is the banned part.
- It ships no lineups. Every image is one you supplied.

## Why this is allowed

Riot's developer policy lists unapproved overlays as those that supply
"real-time data that would improve a player's performance immediately by
altering player behavior (i.e. 'go here now')". Their one concrete complaint
about static overlays is that they must not block parts of the map.

So: static content, opened by you, that does not cover the minimap. No live
information, no decisions, no hidden game state.

This is still not a formal approval, because Riot does not whitelist third-party
tools. Keep the panel clear of the minimap and out of exclusive fullscreen, and
you are doing the same thing as having a map open on your second screen.

## Fast capture, one key mid-round

`capture.py` is a background listener with no window. During a round:

```
Ctrl+Shift+S
```

writes a PNG into `lineups/_inbox/` and gives one quiet beep. No typing, no
dialog, no focus change. It is a screenshot, the same as pressing Print Screen.

```bash
python capture.py
```

Leave it running while you play. `--quiet` turns the beep off. `--once` takes
one shot and exits, which is handy for testing.

## Sort in seconds

After the match:

```bash
python sort.py --map Ascent --agent Sova
```

It shows each inbox shot full size and you press one key:

```
p  post-plant      a  attack
d  defence         r  retake
x  reject          s  skip
q  quit
```

Each press moves the file into `lineups/<Map>/<Agent>/` with the tag as a file
name prefix, so `Ctrl+Alt+P` finds it in the overlay. The map and agent are asked
once, or passed on the command line, and remembered for next time.

![sorter](docs/sorter.png)

## Setup

```bash
pip install -r requirements.txt
python overlay.py
```

First run, with no images, shows an instruction card. To see the layout working
with harmless placeholders:

```bash
python make_demo_cards.py   # draws fake cards, clearly marked PLACEHOLDER
python overlay.py --show
```

Replace the placeholders with your own screenshots.

## Image layout

```
lineups/
  Ascent/
    Sova/
      attack_recon_from_A.png
      defence_retake_B.png
    Viper/
      post_plant_wall.png
  Haven/
    Omen/
      one_way_window.png
```

The first folder is the map, the second is the agent, the file name is the title
shown in the caption. `png`, `jpg`, `jpeg`, `webp` and `bmp` all work. Images are
scaled to fit 680×460 without distorting the aspect ratio.

## Phase tags

Put one of these words in the file name and the card is tagged:

| Word in file name | Tag |
|---|---|
| `post_plant`, `postplant`, `after_plant` | `post_plant` |
| `retake` | `retake` |
| `attack` | `attack` |
| `defence`, `defense` | `defence` |

So `b_post_plant_recon_from_B_main.png` is tagged `post_plant`, and
`Ctrl+Alt+P` filters straight to it. A file can carry more than one tag:
`defence_retake_B.png` is both `defence` and `retake`. The tag comes only from
the file name you write — nothing is read from the game.

## Windowed fullscreen

Valorant hides every other window in **exclusive fullscreen**. Set
Settings → Video → Display Mode → **Windowed Fullscreen**, or the overlay will
simply not appear.

## Configuration

`config.json`:

| Key | Meaning |
|---|---|
| `hotkeys` | Any combination of `ctrl`, `alt`, `shift`, `win` plus a letter, arrow, `F1`–`F12`, `space`, `tab`, `enter`, `insert`, `delete`, `home`, `end` |
| `size` | Maximum card size in pixels |
| `opacity` | `1.0` is solid; lower makes the game show through |
| `position` | Written automatically after you drag the panel |

`--click-through` makes the panel ignore the mouse entirely, so clicks reach the
game underneath. Hotkeys still work; you cannot drag it in that mode.

Other flags: `--show` opens immediately, `--list` prints the index.

## Files

| File | Purpose |
|---|---|
| `overlay.py` | Window, rendering, hotkey dispatch |
| `hotkeys.py` | Windows `RegisterHotKey` wrapper and combo parser |
| `library.py` | Scans `lineups/` into map → agent → title, and derives phase tags from the file name |
| `capture.py` | One-key screenshot listener; saves into `lineups/_inbox/` |
| `sort.py` | Files inbox shots into map / agent folders by tag |
| `make_demo_cards.py` | Draws placeholder cards so the layout is visible |
| `verify.py` | Checks hotkey parsing, image files, and the map / phase filters |
| `verify_capture.py` | Checks the capture file naming and sort destinations |
| `snap.py` | Dev helper that captures the window for the screenshot above |

## Verify it

```bash
python verify.py
python verify_capture.py
```

`verify.py` checks every hotkey in `config.json` parses, every indexed image
opens, the map filter never returns another map's entries, and the phase filter
only returns cards that carry that tag.

`verify_capture.py` checks that `save_shot` writes a real PNG with a sortable
name, that `destination` builds the right map/agent/tag path, that bad tags and
empty names are rejected, and that filing never overwrites an existing card.

Both say `PASS` or list what broke.

## Limits

- Windows only: it uses `RegisterHotKey`.
- You choose the map and the phase yourself. There is no agent, position or
  spike detection, by design.
- `capture.py` grabs the whole screen. It does not read the game, memory or
  network; it is the same pixels Print Screen would save.
- Hotkeys are global. If another app already owns a combination, the listener
  prints a warning; change it in `config.json` or with `--hotkey`.
- Tested on a desktop: the window renders, positions itself bottom-right, the
  hotkey toggles it, and `Ctrl+Alt+P` filters to the one post-plant card. Not
  tested during a live match.
