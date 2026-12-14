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


def glass_icon(name="glass", fill=(170, 220, 240, 150), edge=(225, 245, 255, 255)):
    img = canvas(64)
    d = ImageDraw.Draw(img)
    pane = [(12, 20), (44, 10), (54, 44), (22, 54)]
    d.polygon([(x * SS, y * SS) for x, y in pane], fill=fill)
    d.line([(x * SS, y * SS) for x, y in pane + pane[:1]], fill=edge, width=3 * SS, joint="curve")
    for off in (0, 9):
        d.line([((20 + off) * SS, (30 + off * 0.2) * SS), ((34 + off) * SS, (18 + off * 0.2) * SS)],
               fill=(255, 255, 255, 220), width=2 * SS)
    return save_icon(drop_shadow(img), name)


def casing_icon(name="machine-casing", base=(150, 155, 165)):
    img = canvas(64)
    d = ImageDraw.Draw(img)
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
    return save_icon(drop_shadow(img), name)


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


def droplet_icon(name, colors):
    """A fluid droplet shaded from the outer colour to the inner one."""
    img = canvas(64)
    d = ImageDraw.Draw(img)
    cx, cy = 32, 38
    for k, col in enumerate(colors):
        s = 1 - k * (0.68 / max(1, len(colors) - 1))
        r = 18 * s
        tip = cy - 30 * s
        d.polygon([((cx - r * 0.92) * SS, (cy - r * 0.35) * SS), (cx * SS, tip * SS),
                   ((cx + r * 0.92) * SS, (cy - r * 0.35) * SS)], fill=col + (255,))
        d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=col + (255,))
    return save_icon(drop_shadow(img), name)


def ingot_icon(name, color, glow=False, flecks=None, bolt=None):
    img = canvas(64)
    d = ImageDraw.Draw(img)

    def P(pts):
        return [(x * SS, y * SS) for x, y in pts]
    top = [(14, 26), (44, 18), (54, 28), (24, 37)]
    front = [(24, 37), (54, 28), (51, 42), (20, 52)]
    side = [(14, 26), (24, 37), (20, 52), (10, 40)]
    d.polygon(P(front), fill=shade(color, 0.72))
    d.polygon(P(side), fill=shade(color, 0.5))
    d.polygon(P(top), fill=shade(color, 1.12))
    d.line(P(top + top[:1]), fill=shade(color, 0.4), width=SS)
    d.line(P([(24, 37), (20, 52), (51, 42), (54, 28)]), fill=shade(color, 0.4), width=SS)
    d.line(P([(14, 26), (10, 40), (20, 52)]), fill=shade(color, 0.4), width=SS)
    d.line(P([(20, 27), (42, 21)]), fill=shade(color, 1.5), width=2 * SS)
    if flecks:
        # crystal chips set into the metal
        for x, y, r in ((22, 30, 2.2), (33, 26, 1.8), (43, 25, 2.4), (38, 31, 1.6), (29, 33, 1.5),
                        (30, 43, 2.0), (41, 39, 2.2), (47, 34, 1.5), (16, 37, 1.8), (17, 45, 1.4)):
            d.polygon(P([(x, y - r), (x + r, y), (x, y + r), (x - r, y)]), fill=flecks, outline=shade(color, 0.45))
    if bolt:
        # a lightning bolt across the front face
        zig = [(40, 30), (33, 39), (38, 39), (31, 49), (44, 37), (39, 37), (45, 29)]
        d.polygon(P(zig), fill=bolt, outline=shade(color, 0.35))
    out = drop_shadow(img)
    if glow:
        out = add_glow(out, color)
    return save_icon(out, name)


def add_glow(img, color):
    a = img.split()[3]
    halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
    halo.paste(shade(color, 1.4)[:3] + (150,), (0, 0), a)
    halo = halo.filter(ImageFilter.GaussianBlur(4 * SS))
    return Image.alpha_composite(halo, img)


def gem_icon(name, color, glow=True, sides=6):
    img = canvas(64)
    d = ImageDraw.Draw(img)
    cx, cy, r = 32, 33, 21
    outer = [(cx + math.cos(math.pi / 2 + 2 * math.pi * k / sides) * r * 0.82,
              cy + math.sin(math.pi / 2 + 2 * math.pi * k / sides) * r) for k in range(sides)]
    inner = [(cx + (x - cx) * 0.5, cy + (y - cy) * 0.5) for x, y in outer]
    for k in range(sides):
        a, b = outer[k], outer[(k + 1) % sides]
        ia, ib = inner[k], inner[(k + 1) % sides]
        mid_x = (a[0] + b[0]) / 2 - cx
        mid_y = (a[1] + b[1]) / 2 - cy
        light = 0.85 - 0.45 * (mid_x / r) * 0.6 - 0.5 * (mid_y / r) * -0.0 - 0.45 * (mid_y / r)
        d.polygon([(a[0] * SS, a[1] * SS), (b[0] * SS, b[1] * SS), (ib[0] * SS, ib[1] * SS), (ia[0] * SS, ia[1] * SS)],
                  fill=shade(color, light), outline=shade(color, 0.45), width=SS)
    d.polygon([(x * SS, y * SS) for x, y in inner], fill=shade(color, 1.35), outline=shade(color, 0.6), width=SS)
    d.line([((cx - 5) * SS, (cy - 2) * SS), ((cx + 2) * SS, (cy - 7) * SS)], fill=(255, 255, 255, 230), width=2 * SS)
    out = drop_shadow(img)
    if glow:
        out = add_glow(out, color)
    return save_icon(out, name)


def shard_icon(name, color, seed):
    rng = random.Random(seed)
    img = canvas(64)
    d = ImageDraw.Draw(img)
    for cx, cy, ang, ln in [(20, 40, -1.2, 22), (34, 34, -1.75, 30), (46, 42, -2.2, 20), (28, 50, -0.6, 14)]:
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux
        w = ln * 0.24
        tip = (cx + ux * ln * 0.6, cy + uy * ln * 0.6)
        tail = (cx - ux * ln * 0.4, cy - uy * ln * 0.4)
        left = (cx + nx * w, cy + ny * w)
        right = (cx - nx * w, cy - ny * w)
        d.polygon([(p[0] * SS, p[1] * SS) for p in (tip, left, tail)], fill=shade(color, 1.2))
        d.polygon([(p[0] * SS, p[1] * SS) for p in (tip, right, tail)], fill=shade(color, 0.7))
        d.line([(p[0] * SS, p[1] * SS) for p in (tip, left, tail, right, tip)], fill=shade(color, 0.4), width=SS)
    return save_icon(drop_shadow(img), name)


def block_icon(name, color):
    img = canvas(64)
    d = ImageDraw.Draw(img)

    def P(pts):
        return [(x * SS, y * SS) for x, y in pts]
    top = [(32, 10), (54, 21), (32, 32), (10, 21)]
    left = [(10, 21), (32, 32), (32, 56), (10, 44)]
    right = [(54, 21), (32, 32), (32, 56), (54, 44)]
    d.polygon(P(left), fill=shade(color, 0.75))
    d.polygon(P(right), fill=shade(color, 0.5))
    d.polygon(P(top), fill=shade(color, 1.25))
    for poly in (top, left, right):
        d.line(P(poly + poly[:1]), fill=shade(color, 0.3), width=SS)
    d.line(P([(18, 20), (30, 14)]), fill=(200, 170, 255, 220), width=2 * SS)
    d.line(P([(15, 30), (26, 36)]), fill=(150, 120, 210, 200), width=SS)
    return save_icon(drop_shadow(img), name)


POWAH = {
    "starter": (170, 175, 185), "hardened": (215, 225, 240), "blazing": (245, 160, 40),
    "niotic": (70, 200, 235), "spirited": (95, 215, 95), "nitro": (230, 60, 70),
}
MEK = {"basic": (95, 255, 184), "advanced": (255, 128, 106), "elite": (75, 248, 255), "ultimate": (247, 135, 255)}


def circuit_icon(name, color):
    img = canvas(64)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8 * SS, 14 * SS, 56 * SS, 50 * SS], radius=4 * SS, fill=shade(color, 0.55),
                        outline=shade(color, 0.3), width=2 * SS)
    for y in (22, 32, 42):
        d.line([(12 * SS, y * SS), (52 * SS, y * SS)], fill=shade(color, 0.95), width=2 * SS)
    for x in (18, 46):
        d.line([(x * SS, 18 * SS), (x * SS, 46 * SS)], fill=shade(color, 0.95), width=2 * SS)
    d.rectangle([24 * SS, 24 * SS, 40 * SS, 40 * SS], fill=(40, 42, 48, 255), outline=shade(color, 1.1), width=2 * SS)
    d.ellipse([29 * SS, 29 * SS, 35 * SS, 35 * SS], fill=shade(color, 1.1))
    for x, y in [(12, 18), (52, 18), (12, 46), (52, 46)]:
        d.ellipse([(x - 2) * SS, (y - 2) * SS, (x + 2) * SS, (y + 2) * SS], fill=(235, 200, 90, 255))
    return save_icon(drop_shadow(img), name)


def capacitor_icon(name, color):
    img = canvas(64)
    d = ImageDraw.Draw(img)
    for x in (25, 39):
        d.line([(x * SS, 44 * SS), (x * SS, 58 * SS)], fill=(190, 190, 195, 255), width=3 * SS)
    d.rounded_rectangle([16 * SS, 10 * SS, 48 * SS, 46 * SS], radius=7 * SS, fill=shade(color, 0.8),
                        outline=shade(color, 0.4), width=2 * SS)
    d.rounded_rectangle([19 * SS, 12 * SS, 27 * SS, 44 * SS], radius=4 * SS, fill=shade(color, 1.25))
    d.rectangle([17 * SS, 30 * SS, 47 * SS, 36 * SS], fill=(40, 42, 48, 255))
    d.ellipse([16 * SS, 6 * SS, 48 * SS, 16 * SS], fill=shade(color, 1.1), outline=shade(color, 0.4), width=2 * SS)
    return save_icon(drop_shadow(img), name)


def rod_item_icon(name, color):
    img = canvas(64)
    d = ImageDraw.Draw(img)
    d.line([(16 * SS, 50 * SS), (48 * SS, 14 * SS)], fill=shade(color, 0.4), width=10 * SS)
    d.line([(16 * SS, 50 * SS), (48 * SS, 14 * SS)], fill=shade(color, 0.9), width=7 * SS)
    d.line([(15 * SS, 47 * SS), (45 * SS, 13 * SS)], fill=shade(color, 1.4), width=2 * SS)
    return save_icon(drop_shadow(img), name)


def plate_icon(name, color, accent):
    img = canvas(64)
    d = ImageDraw.Draw(img)

    def P(pts):
        return [(x * SS, y * SS) for x, y in pts]
    top = [(8, 30), (38, 14), (56, 26), (26, 44)]
    d.polygon(P([(8, 30), (26, 44), (26, 50), (8, 36)]), fill=shade(color, 0.5))
    d.polygon(P([(26, 44), (56, 26), (56, 32), (26, 50)]), fill=shade(color, 0.7))
    d.polygon(P(top), fill=shade(color, 1.0), outline=shade(color, 0.4), width=SS)
    for k in range(1, 4):
        t = k / 4
        a = (8 + (38 - 8) * t, 30 + (14 - 30) * t)
        b = (26 + (56 - 26) * t, 44 + (26 - 44) * t)
        d.line(P([a, b]), fill=accent + (255,), width=2 * SS)
    return save_icon(drop_shadow(img), name)


def energizing_rod(tier, color):
    """Entity sprite (64x128, drawn at scale 0.5) and item icon for one rod tier."""
    w, h = 64, 128
    img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w / 2
    metal = (120, 125, 135)
    d.ellipse([(cx - 22) * SS, 98 * SS, (cx + 22) * SS, 122 * SS], fill=(0, 0, 0, 90))
    d.ellipse([(cx - 18) * SS, 98 * SS, (cx + 18) * SS, 118 * SS], fill=shade(metal, 0.6), outline=shade(metal, 0.35), width=2 * SS)
    d.rectangle([(cx - 6) * SS, 44 * SS, (cx + 6) * SS, 108 * SS], fill=shade(metal, 0.9), outline=shade(metal, 0.4), width=SS)
    d.rectangle([(cx - 4) * SS, 46 * SS, (cx - 1) * SS, 106 * SS], fill=shade(metal, 1.4))
    for y in (60, 78, 94):
        d.rectangle([(cx - 9) * SS, y * SS, (cx + 9) * SS, (y + 5) * SS], fill=shade(color, 0.7), outline=shade(color, 0.35), width=SS)
    gem = [(cx, 6), (cx + 15, 28), (cx, 50), (cx - 15, 28)]
    d.polygon([(x * SS, y * SS) for x, y in gem], fill=shade(color, 1.0), outline=shade(color, 0.45), width=2 * SS)
    d.polygon([(cx * SS, 6 * SS), (cx * SS, 50 * SS), ((cx - 15) * SS, 28 * SS)], fill=shade(color, 1.3))
    d.line([((cx - 6) * SS, 24 * SS), ((cx - 1) * SS, 16 * SS)], fill=(255, 255, 255, 230), width=2 * SS)
    img = add_glow(img, color).resize((w, h), Image.LANCZOS)
    img.save(ENTITY / f"energizing-rod-{tier}.png")
    icon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    small = img.resize((32, 64), Image.LANCZOS)
    icon.paste(small, (16, 0), small)
    icon.save(ICONS / f"energizing-rod-{tier}.png")


ESSENCE = {
    "inferium": (140, 190, 40), "prudentium": (40, 170, 70), "tertium": (235, 140, 40),
    "imperium": (60, 130, 230), "supremium": (215, 50, 50),
    "stone": (150, 150, 150), "wood": (150, 105, 60), "coal": (60, 60, 66), "copper": (215, 125, 80),
    "iron": (170, 190, 210), "sulfur": (235, 215, 60), "uranium": (110, 235, 70),
}


def essence_icon(name, color):
    img = canvas(64)
    d = ImageDraw.Draw(img)
    cx, cy = 32, 33
    for k in range(10):
        t = k / 9
        r = 19 * (1 - t * 0.85)
        ox, oy = -5 * t, -6 * t
        d.ellipse([(cx + ox - r) * SS, (cy + oy - r) * SS, (cx + ox + r) * SS, (cy + oy + r) * SS],
                  fill=shade(color, 0.6 + 0.9 * t))
    d.ellipse([(cx - 19) * SS, (cy - 19) * SS, (cx + 19) * SS, (cy + 19) * SS], outline=shade(color, 0.4), width=SS)
    d.ellipse([(cx - 11) * SS, (cy - 13) * SS, (cx - 5) * SS, (cy - 8) * SS], fill=(255, 255, 255, 220))
    return save_icon(add_glow(drop_shadow(img), color), name)


def seeds_icon(name, color):
    img = canvas(64)
    d = ImageDraw.Draw(img)
    for cx, cy, ang in [(22, 26, -0.6), (42, 28, 0.5), (30, 44, 0.1), (46, 46, -0.9), (16, 44, 0.9)]:
        seed = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(seed)
        sd.ellipse([(cx - 6) * SS, (cy - 10) * SS, (cx + 6) * SS, (cy + 10) * SS], fill=shade(color, 0.85),
                   outline=shade(color, 0.4), width=SS)
        sd.ellipse([(cx - 4) * SS, (cy - 8) * SS, (cx - 1) * SS, (cy + 2) * SS], fill=shade(color, 1.35))
        seed = seed.rotate(math.degrees(ang), center=(cx * SS, cy * SS), resample=Image.BICUBIC)
        img = Image.alpha_composite(img, seed)
    return save_icon(drop_shadow(img), name)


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
    iron, copper = (120, 150, 185), (205, 110, 65)
    shard_icon("iron-shard", iron, 7)
    shard_icon("copper-shard", copper, 8)
    gem_icon("iron-crystal", iron, glow=False, sides=4)
    gem_icon("copper-crystal", copper, glow=False, sides=4)
    droplet_icon("iron-slurry", [(50, 70, 95), (90, 120, 150), (140, 170, 200), (200, 220, 235)])
    droplet_icon("copper-slurry", [(95, 40, 20), (160, 80, 45), (215, 125, 80), (245, 190, 150)])
    block_icon("obsidian", (70, 45, 110))
    ingot_icon("infused-alloy", MEK["advanced"])
    ingot_icon("reinforced-alloy", MEK["elite"])
    ingot_icon("atomic-alloy", MEK["ultimate"])
    for tier, color in MEK.items():
        circuit_icon(f"{tier}-control-circuit", color)
    for tier, color in POWAH.items():
        energizing_rod(tier, color)
        capacitor_icon("basic-capacitor" if tier == "starter" else f"{tier}-capacitor", color)
    for kind, color in ESSENCE.items():
        essence_icon(f"{kind}-essence", color)
        seeds_icon(f"{kind}-seeds", color)
    ingot_icon("quartz-enriched-iron", (128, 126, 124), flecks=(245, 248, 255))
    circuit_icon("basic-processor", (120, 170, 220))
    circuit_icon("advanced-processor", (90, 220, 240))
    dust_icon("flux-dust", (150, 60, 190), 10)
    gem_icon("flux-core", (150, 60, 190), sides=8)
    dust_icon("dielectric-paste", (70, 80, 110), 9, grain=3.2)
    rod_item_icon("dielectric-rod", (80, 92, 130))
    casing_icon("dielectric-casing", (95, 105, 140))
    glass_icon("photoelectric-pane", fill=(40, 70, 150, 220), edge=(120, 170, 255, 255))
    plate_icon("thermoelectric-plate", (190, 110, 60), (255, 200, 90))
    ingot_icon("energized-steel", (70, 150, 235), glow=True, bolt=(255, 240, 120))
    gem_icon("blazing-crystal", (245, 160, 40))
    gem_icon("niotic-crystal", (70, 200, 235))
    gem_icon("spirited-crystal", (95, 215, 95))
    gem_icon("nitro-crystal", (230, 60, 70))
    turbine_sheet()
    turbine_icon(64, ICONS / "wind-turbine.png")
    turbine_icon(256, TECH / "wind-power.png")
    thumbnail()


if __name__ == "__main__":
    main()
