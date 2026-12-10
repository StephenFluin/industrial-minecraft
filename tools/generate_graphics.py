#!/usr/bin/env python3
"""Generates the mod's original graphics (icons, wind turbine, thumbnail).

Everything else in the mod reuses tinted base-game sprites.
Run from the mod root:  python3 tools/generate_graphics.py
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "graphics" / "icons"
ENTITY = ROOT / "graphics" / "entity"
TECH = ROOT / "graphics" / "technology"
SS = 4  # supersampling factor


def canvas(size):
    return Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))


def finish(img, size):
    return img.resize((size, size), Image.LANCZOS)


def shade(color, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in color[:3]) + (255,)


def drop_shadow(img, offset=(2, 3), blur=3, alpha=110):
    a = img.split()[3]
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, alpha), (offset[0] * SS, offset[1] * SS), a)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur * SS))
    return Image.alpha_composite(shadow, img)


def dust_icon(name, color, seed, grain=2.6):
    rng = random.Random(seed)
    img = canvas(64)
    d = ImageDraw.Draw(img)
    cx, base, w, h = 32, 52, 25, 30
    grains = []
    for _ in range(900):
        x = rng.uniform(-1, 1)
        # mound profile: tall in the middle, flat at the edges
        top = (1 - abs(x) ** 1.7) * h
        y = rng.uniform(0, top)
        grains.append((x, y, top))
    grains.sort(key=lambda g: -g[1])  # draw top first, bottom last overlaps
    for x, y, top in grains:
        px = (cx + x * w) * SS
        py = (base - y) * SS
        light = 0.62 + 0.55 * (y / h) - 0.18 * x + rng.uniform(-0.12, 0.12)
        r = rng.uniform(grain * 0.6, grain * 1.3) * SS
        d.ellipse([px - r, py - r, px + r, py + r], fill=shade(color, light))
    return save_icon(drop_shadow(img), name)


def clump_icon(name, color, seed):
    rng = random.Random(seed)
    img = canvas(64)
    d = ImageDraw.Draw(img)
    for cx, cy, r in [(22, 40, 13), (42, 42, 12), (32, 25, 13)]:
        pts = []
        n = 9
        for k in range(n):
            ang = 2 * math.pi * k / n + rng.uniform(-0.2, 0.2)
            rr = r * rng.uniform(0.78, 1.1)
            pts.append(((cx + math.cos(ang) * rr) * SS, (cy + math.sin(ang) * rr) * SS))
        d.polygon(pts, fill=shade(color, 0.8), outline=shade(color, 0.45), width=SS)
        # facets
        for _ in range(4):
            ang = rng.uniform(math.pi, 1.8 * math.pi)
            fx = cx + math.cos(ang) * r * 0.35
            fy = cy + math.sin(ang) * r * 0.35
            fr = r * rng.uniform(0.25, 0.42)
            fpts = [((fx + math.cos(a) * fr) * SS, (fy + math.sin(a) * fr) * SS)
                    for a in [rng.uniform(0, 6.28) for _ in range(4)]]
            d.polygon(fpts, fill=shade(color, rng.uniform(1.05, 1.35)))
        # water sheen
        d.ellipse([(cx - r * 0.5) * SS, (cy - r * 0.7) * SS, (cx - r * 0.1) * SS, (cy - r * 0.4) * SS],
                  fill=(210, 235, 255, 200))
    return save_icon(drop_shadow(img), name)


def glass_icon():
    img = canvas(64)
    d = ImageDraw.Draw(img)
    pane = [(12, 20), (44, 10), (54, 44), (22, 54)]
    d.polygon([(x * SS, y * SS) for x, y in pane], fill=(170, 220, 240, 150))
    d.line([(x * SS, y * SS) for x, y in pane + pane[:1]], fill=(225, 245, 255, 255), width=3 * SS, joint="curve")
    for off in (0, 9):
        d.line([((20 + off) * SS, (30 + off * 0.2) * SS), ((34 + off) * SS, (18 + off * 0.2) * SS)],
               fill=(255, 255, 255, 220), width=2 * SS)
    return save_icon(drop_shadow(img), "glass")


def casing_icon():
    img = canvas(64)
    d = ImageDraw.Draw(img)
    base = (150, 155, 165)
    d.rounded_rectangle([8 * SS, 8 * SS, 56 * SS, 56 * SS], radius=5 * SS, fill=shade(base, 1.0),
                        outline=shade(base, 0.5), width=2 * SS)
    # bevel
    d.polygon([(10 * SS, 10 * SS), (54 * SS, 10 * SS), (48 * SS, 16 * SS), (16 * SS, 16 * SS)], fill=shade(base, 1.3))
    d.polygon([(10 * SS, 10 * SS), (16 * SS, 16 * SS), (16 * SS, 48 * SS), (10 * SS, 54 * SS)], fill=shade(base, 1.15))
    d.polygon([(54 * SS, 10 * SS), (54 * SS, 54 * SS), (48 * SS, 48 * SS), (48 * SS, 16 * SS)], fill=shade(base, 0.75))
    d.polygon([(10 * SS, 54 * SS), (16 * SS, 48 * SS), (48 * SS, 48 * SS), (54 * SS, 54 * SS)], fill=shade(base, 0.6))
    # hollow centre
    d.rectangle([20 * SS, 20 * SS, 44 * SS, 44 * SS], fill=(45, 48, 55, 255), outline=shade(base, 0.45), width=SS)
    d.line([(20 * SS, 44 * SS), (44 * SS, 20 * SS)], fill=(70, 74, 82, 255), width=2 * SS)
    for x, y in [(13, 13), (51, 13), (13, 51), (51, 51)]:
        d.ellipse([(x - 2) * SS, (y - 2) * SS, (x + 2) * SS, (y + 2) * SS], fill=shade(base, 0.5))
    return save_icon(drop_shadow(img), "machine-casing")


def lava_icon():
    img = canvas(64)
    d = ImageDraw.Draw(img)
    cx, cy = 32, 38
    # droplet built from stacked ellipses, dark red outside to yellow inside
    for k, col in enumerate([(120, 20, 5), (200, 50, 10), (245, 110, 20), (255, 180, 50), (255, 235, 140)]):
        s = 1 - k * 0.17
        r = 18 * s
        tip = cy - 30 * s
        d.polygon([((cx - r * 0.92) * SS, (cy - r * 0.35) * SS), (cx * SS, tip * SS),
                   ((cx + r * 0.92) * SS, (cy - r * 0.35) * SS)], fill=col + (255,))
        d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=col + (255,))
    return save_icon(drop_shadow(img), "lava")


def save_icon(img, name):
    out = finish(img, 64)
    out.save(ICONS / f"{name}.png")
    return out


# --------------------------------------------------------------------------
# Wind turbine
# --------------------------------------------------------------------------

def draw_turbine(d, cx, base_y, height, rotor_r, angle, s=1.0):
    """Draws a turbine with its base centred on (cx, base_y). Units: pixels."""
    hub_y = base_y - height
    white = (232, 236, 240, 255)
    grey = (150, 158, 168, 255)
    dark = (95, 102, 112, 255)
    # concrete pad
    pw, ph = 80 * s, 26 * s
    d.ellipse([cx - pw, base_y - ph, cx + pw, base_y + ph], fill=(120, 120, 118, 255), outline=(80, 80, 80, 255),
              width=max(1, int(3 * s)))
    d.ellipse([cx - pw * 0.55, base_y - ph * 0.6, cx + pw * 0.55, base_y + ph * 0.5], fill=dark)
    # tapered tower with a shaded side
    bw, tw = 15 * s, 8 * s
    d.polygon([(cx - bw, base_y), (cx + bw, base_y), (cx + tw, hub_y), (cx - tw, hub_y)], fill=white)
    d.polygon([(cx + bw * 0.25, base_y), (cx + bw, base_y), (cx + tw, hub_y), (cx + tw * 0.25, hub_y)], fill=grey)
    for frac in (0.33, 0.66):
        y = base_y - height * frac
        w = bw + (tw - bw) * frac
        d.line([(cx - w, y), (cx + w, y)], fill=dark, width=max(1, int(2 * s)))
    # nacelle
    d.rounded_rectangle([cx - 15 * s, hub_y - 12 * s, cx + 15 * s, hub_y + 12 * s], radius=6 * s, fill=grey,
                        outline=dark, width=max(1, int(2 * s)))
    # blades
    for k in range(3):
        a = angle + k * 2 * math.pi / 3
        ux, uy = math.cos(a), math.sin(a)
        nx, ny = -uy, ux
        root, tip = 6 * s, rotor_r
        wide = 9 * s
        pts = [
            (cx + ux * root + nx * wide * 0.5, hub_y + uy * root + ny * wide * 0.5),
            (cx + ux * rotor_r * 0.3 + nx * wide, hub_y + uy * rotor_r * 0.3 + ny * wide),
            (cx + ux * tip + nx * 1.5 * s, hub_y + uy * tip + ny * 1.5 * s),
            (cx + ux * tip - nx * 1.5 * s, hub_y + uy * tip - ny * 1.5 * s),
            (cx + ux * root - nx * wide * 0.4, hub_y + uy * root - ny * wide * 0.4),
        ]
        d.polygon(pts, fill=white, outline=dark, width=max(1, int(2 * s)))
    # hub
    d.ellipse([cx - 10 * s, hub_y - 10 * s, cx + 10 * s, hub_y + 10 * s], fill=(210, 60, 50, 255), outline=dark,
              width=max(1, int(2 * s)))


def turbine_sheet():
    fw, fh, frames, cols = 224, 320, 24, 6
    rows = frames // cols
    sheet = Image.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for f in range(frames):
        img = Image.new("RGBA", (fw * SS, fh * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        angle = (2 * math.pi / 3) * f / frames - math.pi / 2
        draw_turbine(d, fw * SS / 2, (fh - 34) * SS, 178 * SS, 100 * SS, angle, s=SS)
        sheet.paste(img.resize((fw, fh), Image.LANCZOS), ((f % cols) * fw, (f // cols) * fh))
    sheet.save(ENTITY / "wind-turbine.png")

    # Shadow: the tower and rotor disc laid out along the ground to the right.
    sw, sh = 320, 160
    img = Image.new("RGBA", (sw * SS, sh * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([10 * SS, 55 * SS, 140 * SS, 105 * SS], fill=(0, 0, 0, 255))
    d.polygon([(70 * SS, 70 * SS), (70 * SS, 90 * SS), (250 * SS, 84 * SS), (250 * SS, 76 * SS)], fill=(0, 0, 0, 255))
    d.ellipse([205 * SS, 35 * SS, 305 * SS, 125 * SS], fill=(0, 0, 0, 150))
    img = img.filter(ImageFilter.GaussianBlur(4 * SS)).resize((sw, sh), Image.LANCZOS)
    img.save(ENTITY / "wind-turbine-shadow.png")


def turbine_icon(size, path, background=None):
    img = canvas(size)
    if background:
        ImageDraw.Draw(img).rectangle([0, 0, size * SS, size * SS], fill=background)
    d = ImageDraw.Draw(img)
    k = size / 64 * SS
    draw_turbine(d, 32 * k, 56 * k, 30 * k, 22 * k, -math.pi / 2 + 0.35, s=k * 0.22)
    finish(drop_shadow(img), size).save(path)


def thumbnail():
    size = 144
    img = Image.new("RGBA", (size * SS, size * SS), (34, 38, 46, 255))
    d = ImageDraw.Draw(img)
    # ground
    d.rectangle([0, 104 * SS, size * SS, size * SS], fill=(70, 58, 44, 255))
    # lava pool
    d.ellipse([84 * SS, 108 * SS, 138 * SS, 132 * SS], fill=(255, 120, 20, 255), outline=(120, 30, 5, 255), width=2 * SS)
    d.ellipse([96 * SS, 113 * SS, 126 * SS, 126 * SS], fill=(255, 215, 90, 255))
    # quarry frame
    d.rectangle([8 * SS, 96 * SS, 76 * SS, 136 * SS], outline=(255, 205, 40, 255), width=3 * SS)
    for x, y, c in [(20, 110, (140, 170, 200)), (40, 122, (210, 120, 70)), (58, 106, (140, 170, 200)),
                    (30, 126, (60, 60, 60)), (62, 124, (210, 120, 70))]:
        d.rectangle([x * SS, y * SS, (x + 8) * SS, (y + 8) * SS], fill=c + (255,))
    draw_turbine(d, 108 * SS, 100 * SS, 40 * SS, 24 * SS, -math.pi / 2 + 0.4, s=SS * 0.3)
    img = img.resize((size, size), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 17)
    except OSError:
        font = ImageFont.load_default()
    for line, y in (("INDUSTRIAL", 8), ("MINECRAFT", 28)):
        w = d.textlength(line, font=font)
        d.text(((size - w) / 2 + 1, y + 1), line, font=font, fill=(0, 0, 0, 255))
        d.text(((size - w) / 2, y), line, font=font, fill=(255, 205, 40, 255))
    img.save(ROOT / "thumbnail.png")


def main():
    for p in (ICONS, ENTITY, TECH):
        p.mkdir(parents=True, exist_ok=True)
    dust_icon("iron-dust", (150, 170, 190), 1)
    dust_icon("copper-dust", (215, 125, 80), 2)
    dust_icon("coal-dust", (58, 58, 62), 3)
    dust_icon("sand", (225, 205, 150), 4, grain=1.8)
    clump_icon("iron-clump", (120, 150, 185), 5)
    clump_icon("copper-clump", (205, 110, 65), 6)
    glass_icon()
    casing_icon()
    lava_icon()
    turbine_sheet()
    turbine_icon(64, ICONS / "wind-turbine.png")
    turbine_icon(256, TECH / "wind-power.png")
    thumbnail()


if __name__ == "__main__":
    main()
