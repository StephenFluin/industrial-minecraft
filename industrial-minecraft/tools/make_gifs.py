#!/usr/bin/env python3
"""Animated GIFs of the rendered machines, for reviewing their motion outside the game.

Run from the mod root, after tools/render_machines.py has packed the sprite sheets:
  python3 tools/make_gifs.py [machine ...]

Each machine is drawn the way the game layers it while working: ground shadow, body, the accent
mask tinted, then the light sheet. Writes docs/animations/<machine>.gif at twice the in-game size
and docs/animations.gif with every animated machine side by side at in-game size.

The game plays one frame per tick (60 a second) at crafting speed 1. GIFs cannot go faster than
50 frames a second, so these run slightly slower than the game does.
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
# this mod's rendered machines and the storage machines of refined-storage-factorio, in the same repository
SHEET_DIRS = [ROOT / "graphics" / "entity" / "rendered",
              ROOT.parent / "refined-storage-factorio" / "graphics" / "entity" / "rendered"]
OUT = ROOT / "docs" / "animations"
PX_PER_TILE = 64
GROUND = (96, 78, 48)
FRAME_MS = 20
# accent colour used for the tinted parts; in game it depends on the machine's tier
TINTS = {"controller": (0.35, 0.75, 1.0), "farm": (0.45, 0.8, 0.35), "dissolver": (0.4, 0.75, 0.9)}
DEFAULT_TINT = (0.9, 0.55, 0.2)


def manifest():
    entries = {}
    lines = [(sheets, line) for sheets in SHEET_DIRS if (sheets / "manifest.lua").exists()
             for line in (sheets / "manifest.lua").read_text().splitlines()]
    for sheets, line in lines:
        found = re.match(r'\s*\["([\w-]+)"\] = \{(.*)\},?$', line)
        if not found:
            continue
        body = found.group(2)
        info = {key: float(value) for key, value in re.findall(r"(\w+) = (-?[\d.]+)", body)}
        for key in ("shift", "shadow_shift"):
            x, y = re.search(key + r" = \{(-?[\d.]+), (-?[\d.]+)\}", body).groups()
            info[key] = (float(x), float(y))
        info["sheets"] = sheets
        entries[found.group(1)] = info
    return entries


def cells(sheet, width, height, count, columns):
    return [sheet.crop(((i % columns) * width, (i // columns) * height, (i % columns + 1) * width, (i // columns + 1) * height))
            for i in range(count)]


def frames_of(name, info):
    """The machine's working animation as RGB frames on a ground-coloured canvas."""
    width, height, count = int(info["width"]), int(info["height"]), int(info["frame_count"])
    columns = int(info["line_length"])
    SHEETS = info["sheets"]
    body = cells(Image.open(SHEETS / f"{name}.png").convert("RGBA"), width, height, count, columns)
    mask = Image.open(SHEETS / f"{name}-mask.png").convert("RGBA").crop((0, 0, width, height))
    tint = Image.new("RGBA", mask.size, tuple(int(255 * c) for c in TINTS.get(name, DEFAULT_TINT)) + (255,))
    mask = ImageChops.multiply(mask, tint)
    glow_count = int(info["glow_frames"])
    glow = cells(Image.open(SHEETS / f"{name}-glow.png").convert("RGBA"), width, height, glow_count, columns)
    shadow = Image.open(SHEETS / f"{name}-shadow.png").convert("RGBA")
    shadow.putalpha(shadow.getchannel("A").point(lambda a: a // 2))

    # canvas in pixels around the entity's centre, big enough for the sprite and its shadow
    def corner(size, shift):
        return (shift[0] * PX_PER_TILE - size[0] / 2, shift[1] * PX_PER_TILE - size[1] / 2)

    body_at, shadow_at = corner((width, height), info["shift"]), corner(shadow.size, info["shadow_shift"])
    left = min(body_at[0], shadow_at[0]) - 12
    top = min(body_at[1], shadow_at[1]) - 12
    right = max(body_at[0] + width, shadow_at[0] + shadow.width) + 12
    bottom = max(body_at[1] + height, shadow_at[1] + shadow.height) + 12
    size = (int(right - left), int(bottom - top))
    out = []
    for index in range(count):
        canvas = Image.new("RGBA", size, GROUND + (255,))
        canvas.alpha_composite(shadow, (int(shadow_at[0] - left), int(shadow_at[1] - top)))
        at = (int(body_at[0] - left), int(body_at[1] - top))
        canvas.alpha_composite(body[index], at)
        canvas.alpha_composite(mask, at)
        canvas.alpha_composite(glow[index % glow_count], at)
        out.append(canvas.convert("RGB"))
    return out


def save_gif(frames, path):
    # one palette for the whole loop, so colours do not shimmer from frame to frame
    sample = Image.new("RGB", (frames[0].width * 4, frames[0].height))
    for k in range(4):
        sample.paste(frames[k * len(frames) // 4], (k * frames[0].width, 0))
    palette = sample.quantize(255, method=Image.Quantize.MEDIANCUT)
    images = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    images[0].save(path, save_all=True, append_images=images[1:], duration=FRAME_MS, loop=0, optimize=True)
    print(path.relative_to(ROOT), f"{path.stat().st_size / 1e6:.1f} MB")


def main():
    entries = manifest()
    names = sys.argv[1:] or [name for name, info in entries.items() if info["frame_count"] > 4]
    OUT.mkdir(parents=True, exist_ok=True)
    loops = {}
    for name in names:
        loops[name] = frames_of(name, entries[name])
        big = [frame.resize((frame.width * 2, frame.height * 2), Image.LANCZOS) for frame in loops[name]]
        save_gif(big, OUT / f"{name}.gif")
    if len(names) < 2:
        return
    # everything side by side, in rows about 1500 px wide
    rows, row = [], []
    for name in names:
        if row and sum(loops[n][0].width for n in row) + loops[name][0].width > 1500:
            rows.append(row)
            row = []
        row.append(name)
    rows.append(row)
    width = max(sum(loops[n][0].width for n in r) for r in rows)
    heights = [max(loops[n][0].height for n in r) for r in rows]
    count = max(len(loop) for loop in loops.values())
    sheet = []
    for index in range(count):
        canvas = Image.new("RGB", (width, sum(heights)), GROUND)
        y = 0
        for r, row_height in zip(rows, heights):
            x = 0
            for name in r:
                frame = loops[name][index % len(loops[name])]
                canvas.paste(frame, (x, y + row_height - frame.height))
                x += frame.width
            y += row_height
        sheet.append(canvas)
    save_gif(sheet, ROOT / "docs" / "animations.gif")


if __name__ == "__main__":
    main()
