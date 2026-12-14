#!/usr/bin/env python3
"""Hand-drawn entity art: energizing orb and flux blocks, plus storage disk icons.

Each entity gets a body sheet, a white "-mask" sheet for the parts that are tinted (and usually
glow) in Lua, a shadow, and icons baked from the same drawing.
Run from the mod root: python3 tools/draw_entities.py
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ENTITY = ROOT / "graphics" / "entity" / "custom"
ICONS = ROOT / "graphics" / "icons"
SS = 3


def new(w, h):
    return Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))


def down(img):
    return img.resize((img.width // SS, img.height // SS), Image.LANCZOS)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c[:3]) + (255,)


def S(*v):
    return [x * SS for x in v]


def block(d, x, y, w, top_h, front_h, color, r=6):
    """An oblique box: top face at (x, y, w, top_h) with the front face below it."""
    d.rounded_rectangle(S(x, y + top_h - r, x + w, y + top_h + front_h), radius=r * SS, fill=shade(color, 0.55))
    d.rectangle(S(x, y + top_h - 1, x + w, y + top_h + 3), fill=shade(color, 0.42))
    d.rounded_rectangle(S(x, y, x + w, y + top_h), radius=r * SS, fill=shade(color, 1.0), outline=shade(color, 1.45),
                        width=SS)
    d.line(S(x + r, y + top_h, x + w - r, y + top_h), fill=shade(color, 1.6), width=SS)


def shadow(name, w, h, box):
    """Soft shadow cast to the right of a box footprint (x0, y0, x1, y1)."""
    img = new(w, h)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    d.polygon(S(x0, y0, x1, y0, x1 + (y1 - y0) * 0.7, y0 + (y1 - y0) * 0.15, x1 + (y1 - y0) * 0.7, y1, x0, y1),
              fill=(0, 0, 0, 255))
    down(img.filter(ImageFilter.GaussianBlur(3 * SS))).save(ENTITY / f"{name}-shadow.png")


def save_pair(name, body, mask):
    down(body).save(ENTITY / f"{name}.png")
    down(mask).save(ENTITY / f"{name}-mask.png")


def bake_icon(name, body, mask, tint, glow=True):
    """64px icon from a body + tinted mask."""
    b, m = down(body), down(mask)
    col = Image.new("RGBA", m.size, tuple(tint) + (255,))
    tinted = ImageChops.multiply(m, col)
    if glow:
        halo = tinted.filter(ImageFilter.GaussianBlur(3))
        b = Image.alpha_composite(b, halo)
    full = Image.alpha_composite(b, tinted)
    bbox = full.getbbox()
    full = full.crop(bbox)
    full.thumbnail((60, 60), Image.LANCZOS)
    icon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    icon.paste(full, ((64 - full.width) // 2, (64 - full.height) // 2), full)
    icon.save(ICONS / f"{name}.png")


# --------------------------------------------------------------------------
# Flux blocks: black monoliths with a glowing plate (Flux Networks)
# --------------------------------------------------------------------------
def flux_block(name, kind, tint):
    w, h = 160, 176
    body, mask = new(w, h), new(w, h)
    d, m = ImageDraw.Draw(body), ImageDraw.Draw(mask)
    x, y, bw, th, fh = 18, 14, 124, 92, 56
    block(d, x, y, bw, th, fh, (38, 38, 46))
    # inset dark plate on top
    d.rounded_rectangle(S(x + 14, y + 12, x + bw - 14, y + th - 12), radius=4 * SS, fill=(18, 18, 24, 255),
                        outline=(70, 70, 82, 255), width=SS)
    cx, cy = x + bw / 2, y + th / 2
    white = (255, 255, 255, 255)
    # glowing frame
    m.rounded_rectangle(S(x + 20, y + 17, x + bw - 20, y + th - 17), radius=3 * SS, outline=white, width=3 * SS)
    if kind == "plug":      # chevrons pointing in
        for sx in (-1, 1):
            for k in (0, 1):
                ox = sx * (30 - k * 12)
                m.line(S(cx + ox + sx * 7, cy - 12, cx + ox, cy, cx + ox + sx * 7, cy + 12), fill=white, width=3 * SS,
                       joint="curve")
        m.ellipse(S(cx - 5, cy - 4, cx + 5, cy + 4), fill=white)
    elif kind == "point":   # chevrons pointing out
        for sx in (-1, 1):
            for k in (0, 1):
                ox = sx * (14 + k * 12)
                m.line(S(cx + ox - sx * 7, cy - 12, cx + ox, cy, cx + ox - sx * 7, cy + 12), fill=white, width=3 * SS,
                       joint="curve")
        m.ellipse(S(cx - 5, cy - 4, cx + 5, cy + 4), outline=white, width=2 * SS)
    else:                   # storage: charge bars
        for k in range(5):
            bx = cx - 30 + k * 13
            m.rectangle(S(bx, cy - 13, bx + 8, cy + 13), fill=white)
    # glowing strip and rivets on the front face
    fy = y + th + 18
    m.rectangle(S(x + 16, fy, x + bw - 16, fy + 5), fill=white)
    for rx in (x + 9, x + bw - 9):
        d.ellipse(S(rx - 3, fy + 14, rx + 3, fy + 20), fill=(80, 80, 92, 255))
        d.ellipse(S(rx - 3, y + th + 5, rx + 3, y + th + 11), fill=(80, 80, 92, 255))
    save_pair(name, body, mask)
    bake_icon(name, body, mask, tint)


# --------------------------------------------------------------------------
# Energizing orb: a glass sphere held over a dark pedestal (Powah)
# --------------------------------------------------------------------------
def energizing_orb():
    w, h = 224, 256
    cx, cy, r = 112, 100, 68
    body = new(w, h)
    d = ImageDraw.Draw(body)
    metal = (52, 50, 62)
    # pedestal dish
    d.ellipse(S(18, 150, 206, 246), fill=shade(metal, 0.5))
    d.ellipse(S(18, 138, 206, 234), fill=shade(metal, 1.0), outline=shade(metal, 1.5), width=SS)
    d.ellipse(S(44, 152, 180, 220), fill=shade(metal, 0.6), outline=shade(metal, 1.3), width=SS)
    d.ellipse(S(72, 166, 152, 206), fill=(20, 18, 28, 255))
    # four claws reaching up to the sphere
    for sx in (-1, 1):
        for back in (True, False):
            bx = cx + sx * (78 if not back else 62)
            by = 192 if not back else 158
            tx, ty = cx + sx * (r - 6), cy + (34 if not back else 6)
            d.line(S(bx, by, bx + sx * 10, (by + ty) / 2, tx, ty), fill=shade(metal, 0.7 if back else 1.25),
                   width=7 * SS, joint="curve")
            d.ellipse(S(tx - 6, ty - 6, tx + 6, ty + 6), fill=shade(metal, 1.6))
    # glass sphere: faint fill, bright rim, highlight
    glass = new(w, h)
    g = ImageDraw.Draw(glass)
    for k in range(24):
        t = k / 23
        rr = r * (1 - t * 0.9)
        a = int(70 * (1 - t) ** 2 + 18)
        g.ellipse(S(cx - rr, cy - rr, cx + rr, cy + rr), fill=(150, 165, 215, a))
    g.ellipse(S(cx - r, cy - r, cx + r, cy + r), outline=(215, 225, 255, 230), width=2 * SS)
    g.ellipse(S(cx - r + 3, cy - r + 3, cx + r - 3, cy + r - 3), outline=(120, 130, 190, 120), width=3 * SS)
    g.pieslice(S(cx - r + 10, cy - r + 10, cx + r - 10, cy + r - 10), 200, 250, fill=(255, 255, 255, 70))
    g.ellipse(S(cx - 34, cy - 44, cx - 16, cy - 30), fill=(255, 255, 255, 190))
    body = Image.alpha_composite(body, glass)
    down(body).save(ENTITY / "energizing-orb.png")

    # working animation: a pulsing core with orbiting arcs
    frames, cols = 16, 8
    sheet = Image.new("RGBA", (w * cols, h * (frames // cols)), (0, 0, 0, 0))
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        img = new(w, h)
        e = ImageDraw.Draw(img)
        core = 20 + 6 * math.sin(ph)
        for k in range(14):
            t = k / 13
            rr = core * (2.4 - 2.0 * t)
            e.ellipse(S(cx - rr, cy - rr, cx + rr, cy + rr), fill=(255, 255, 255, int(18 + 237 * t ** 2.2)))
        for k in range(3):
            a0 = math.degrees(ph) + k * 120
            rr = r - 14 - k * 6
            e.arc(S(cx - rr, cy - rr * 0.55, cx + rr, cy + rr * 0.55), a0, a0 + 70, fill=(255, 255, 255, 235),
                  width=3 * SS)
            e.arc(S(cx - rr * 0.55, cy - rr, cx + rr * 0.55, cy + rr), -a0, -a0 + 50, fill=(255, 255, 255, 170),
                  width=2 * SS)
        img = Image.alpha_composite(img.filter(ImageFilter.GaussianBlur(2 * SS)), img)
        sheet.paste(down(img), ((f % cols) * w, (f // cols) * h))
    sheet.save(ENTITY / "energizing-orb-working.png")
    shadow("energizing-orb", 288, 160, (40, 40, 200, 130))

    still = sheet.crop((0, 0, w, h))
    bake_icon("energizing-orb", body, still.resize((w * SS, h * SS)), (190, 150, 255))


# --------------------------------------------------------------------------
# Storage disks (items)
# --------------------------------------------------------------------------
def storage_disk(tier, tint):
    img = new(64, 64)
    d = ImageDraw.Draw(img)
    case = (70, 74, 86)
    d.rounded_rectangle(S(10, 8, 54, 56), radius=5 * SS, fill=shade(case, 1.0), outline=shade(case, 1.6), width=SS)
    d.rectangle(S(16, 8, 48, 24), fill=shade(case, 0.5))                 # shutter
    d.rectangle(S(36, 11, 43, 21), fill=shade(case, 1.5))
    d.rounded_rectangle(S(15, 30, 49, 52), radius=2 * SS, fill=tuple(tint) + (255,))   # label
    for k in range(3):
        d.line(S(19, 35 + k * 6, 45, 35 + k * 6), fill=shade(tint, 0.55), width=SS)
    d.polygon(S(54, 50, 54, 56, 48, 56), fill=(0, 0, 0, 0))
    down(img).save(ICONS / f"storage-disk-{tier}.png")


def main():
    ENTITY.mkdir(parents=True, exist_ok=True)
    flux_block("flux-plug", "plug", (255, 110, 110))
    flux_block("flux-point", "point", (110, 255, 140))
    flux_block("flux-storage", "storage", (190, 110, 255))
    shadow("flux-block", 224, 176, (18, 60, 142, 162))
    for tier, tint in {"1k": (215, 225, 245), "4k": (110, 230, 140), "16k": (100, 180, 255), "64k": (205, 130, 255),
                       "256k": (255, 170, 80), "1024k": (255, 95, 95), "4096k": (255, 215, 70), "16384k": (120, 240, 230)}.items():
        storage_disk(tier, tint)
    energizing_orb()


if __name__ == "__main__":
    main()
