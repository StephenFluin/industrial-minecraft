#!/usr/bin/env python3
"""Builds reworked machine sprites from the base game's sprite sheets.

Each source sheet becomes two files with the same layout:
  <name>.png       the body in neutral grey, tinted in Lua (iron, dark Powah metal, Mekanism white, ...)
  <name>-mask.png  the parts that carry the tier colour, in greyscale, to be tinted in Lua

The mask is taken from the painted (saturated) parts of the original, so it follows every
animation frame without hand-placing anything. graphics/manifest.lua tells the Lua side
which files exist.

Usage: FACTORIO_DATA=/path/to/Factorio/data python3 tools/reskin.py
"""
import os
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "graphics" / "entity"
DATA = Path(os.environ.get("FACTORIO_DATA", Path.home() / ".steam/debian-installation/steamapps/common/Factorio/data"))
BASE = DATA / "base" / "graphics" / "entity"

SKIP = re.compile(r"shadow|reflection|remnants|light|smoke|status|radius|integration|fluid|window|foam|liquid|"
                  r"charge|heated|door|recharging|patch|frozen|fire|propeller|heater")

# set -> (source folder, mask mode, (saturation lo, hi), optional filename regex)
# Bodies come out neutral grey and are tinted in Lua (iron, dark Powah metal, Mekanism white, wood...),
# so one body sheet and one mask sheet serve every machine built on the same source.
SETS = {
    "engine": ("steam-engine", "paint", (0.16, 0.36), None),
    "cell": ("accumulator", "paint", (0.16, 0.36), r"^accumulator\.png$"),
    "solar": ("solar-panel", "frame", (0.18, 0.35), r"^solar-panel\.png$"),
    "am1": ("assembling-machine-1", "paint", (0.50, 0.66), r"-(anim|base)\.png$"),
    "am2": ("assembling-machine-2", "paint", (0.50, 0.66), r"-(anim|base)\.png$"),
    "am3": ("assembling-machine-3", "paint", (0.50, 0.66), r"-(anim|base)\.png$"),
    "furnace": ("electric-furnace", "paint", (0.16, 0.36), r"^electric-furnace\.png$"),
    "chem": ("chemical-plant", "paint", (0.32, 0.52), r"-(base|anim-1|anim-2)\.png$"),
    "drill": ("electric-mining-drill", "paint", (0.16, 0.36),
              r"^electric-mining-drill(-[NESW](-front|-output|-wet|-wet-front)?|-horizontal(-front)?)?\.png$"),
    "pumpjack": ("pumpjack", "paint", (0.16, 0.36), None),
    "reactor": ("nuclear-reactor", "paint", (0.16, 0.36), r"^reactor(-pipes)?\.png$"),
    "roboport": ("roboport", "paint", (0.16, 0.36), r"^roboport-base(-animation)?\.png$"),
    "linked-chest": ("linked-chest", "all", (0, 0), r"^linked-chest\.png$"),
    "lava-vent": ("crude-oil", "lava", (0, 0), r"^crude-oil(-animation)?\.png$"),
}

# set -> base icon file, reworked the same way so item icons match the machines
ICON_SETS = {
    "engine": "steam-engine", "cell": "accumulator", "solar": "solar-panel", "am1": "assembling-machine-1",
    "am2": "assembling-machine-2", "am3": "assembling-machine-3", "furnace": "electric-furnace", "chem": "chemical-plant",
    "drill": "electric-mining-drill", "pumpjack": "pumpjack", "reactor": "nuclear-reactor", "roboport": "roboport",
    "linked-chest": "linked-chest-icon", "lava-vent": "crude-oil-resource",
}

LAVA_RAMP = [(0.0, (20, 4, 2)), (0.25, (110, 18, 6)), (0.5, (225, 70, 12)), (0.75, (255, 160, 40)), (1.0, (255, 240, 170))]


def smoothstep(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def process(src, dst, mode, sat_range):
    img = np.asarray(Image.open(src).convert("RGBA")).astype(np.float32) / 255.0
    rgb, alpha = img[..., :3], img[..., 3]
    lum = (rgb * (0.299, 0.587, 0.114)).sum(-1)
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)

    if mode == "lava":
        # Gradient map: the black oil becomes glowing lava.
        t = np.clip((lum - 0.02) * 2.6, 0, 1)
        out = np.zeros_like(rgb)
        for (t0, c0), (t1, c1) in zip(LAVA_RAMP, LAVA_RAMP[1:]):
            w = np.clip((t - t0) / (t1 - t0), 0, 1)[..., None]
            seg = ((t >= t0) & (t <= t1))[..., None]
            out = np.where(seg, (np.array(c0) * (1 - w) + np.array(c1) * w) / 255.0, out)
        dst.parent.mkdir(parents=True, exist_ok=True)
        rgba = np.concatenate([out, alpha[..., None]], -1)
        Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(dst, optimize=True)
        return False

    lo, hi = sat_range
    if mode == "paint":      # the coloured parts of the machine
        m = smoothstep(sat, lo, hi) * smoothstep(mx, 0.12, 0.3)
    elif mode == "frame":    # solar panels: the pale metal frame, not the blue cells
        m = (1 - smoothstep(sat, lo, hi)) * smoothstep(lum, 0.3, 0.55)
    else:                    # "all": every bright surface
        m = smoothstep(lum, 0.25, 0.6) * 0.9

    # Body: neutral and slightly lifted so a Lua tint decides the material. Under the mask it
    # is darkened so the tier colour drawn on top reads cleanly.
    body = np.clip(lum * 1.15 + 0.02, 0, 1)
    if mode == "frame":
        body = np.where(m > 0.5, body, np.clip(lum * 0.9, 0, 1))
    body = body * (1 - m) + np.clip(lum * 0.55, 0, 1) * m
    save(body, alpha, dst)

    if m.max() < 0.05:
        return False
    # Normalise brightness so every tier colour comes out vivid.
    save(np.clip(0.35 + mx * 0.95, 0, 1), alpha * m, dst.with_name(dst.stem + "-mask.png"))
    return True


def save(grey, alpha, path):
    """Writes a two-channel (grey + alpha) PNG."""
    path.parent.mkdir(parents=True, exist_ok=True)
    out = np.stack([grey, alpha], -1)
    Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "LA").save(path, optimize=True)


def main():
    if not BASE.is_dir():
        sys.exit(f"Factorio data not found at {DATA}; set FACTORIO_DATA")
    manifest = []
    for variant, (folder, mode, sat_range, pattern) in SETS.items():
        files = []
        for src in sorted((BASE / folder).rglob("*.png")):
            rel = src.relative_to(BASE / folder).as_posix()
            if pattern:
                if not re.search(pattern, src.name):
                    continue
            elif SKIP.search(rel):
                continue
            has_mask = process(src, OUT / variant / rel, mode, sat_range)
            files.append((rel, has_mask))
        manifest.append((variant, folder, files))
        icon = DATA / "base" / "graphics" / "icons" / (ICON_SETS[variant] + ".png")
        process(icon, ROOT / "graphics" / "icons" / "base" / (variant + ".png"), mode, sat_range)
        print(f"{variant}: {len(files)} sheets")
    lines = ["-- Generated by tools/reskin.py. Which reworked sprite sheets exist.", "return", "{"]
    for variant, folder, files in manifest:
        lines.append(f'  ["{variant}"] =')
        lines.append("  {")
        lines.append(f'    src = "__base__/graphics/entity/{folder}/",')
        lines.append("    files =")
        lines.append("    {")
        for rel, has_mask in files:
            lines.append(f'      ["{rel}"] = {{mask = {"true" if has_mask else "false"}}},')
        lines.append("    }")
        lines.append("  },")
    lines.append("}")
    (ROOT / "graphics" / "manifest.lua").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
