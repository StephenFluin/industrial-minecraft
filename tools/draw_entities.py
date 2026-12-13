#!/usr/bin/env python3
"""Original entity art: energizing orb, essence farm, storage drives and flux blocks.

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
# Storage drive: a grey cabinet with disk bays and status LEDs (Refined Storage)
# --------------------------------------------------------------------------
def storage_drive(tiers):
    w, h = 80, 96
    body, mask = new(w, h), new(w, h)
    d, m = ImageDraw.Draw(body), ImageDraw.Draw(mask)
    x, y, bw, th, fh = 10, 8, 60, 40, 40
    block(d, x, y, bw, th, fh, (74, 78, 88), r=4)
    d.rectangle(S(x + 8, y + 8, x + bw - 8, y + th - 8), fill=(52, 55, 64, 255), outline=(110, 115, 128, 255), width=SS)
    white = (255, 255, 255, 255)
    for k in range(4):                    # vent slits on top
        d.line(S(x + 14, y + 13 + k * 5, x + bw - 14, y + 13 + k * 5), fill=(30, 32, 38, 255), width=SS)
    for k in range(4):                    # disk bays on the front
        by = y + th + 5 + k * 8
        d.rectangle(S(x + 6, by, x + bw - 14, by + 5), fill=(24, 26, 32, 255), outline=(100, 104, 116, 255), width=SS)
        m.ellipse(S(x + bw - 11, by, x + bw - 6, by + 5), fill=white)
    m.rectangle(S(x + 8, y + 3, x + bw - 8, y + 5), fill=white)   # light bar along the top edge
    save_pair("storage-drive", body, mask)
    for tier, tint in tiers.items():
        bake_icon(f"storage-drive-{tier}", body, mask, tint)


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
# Essence farm: a raised wooden planter of glowing crops (Mystical Agriculture)
# --------------------------------------------------------------------------
def essence_farm():
    rng = random.Random(4)
    w, h = 224, 224
    body, mask = new(w, h), new(w, h)
    d, m = ImageDraw.Draw(body), ImageDraw.Draw(mask)
    wood = (150, 108, 66)
    x, y, bw, th, fh = 16, 20, 192, 148, 40
    block(d, x, y, bw, th, fh, wood, r=5)
    for k in range(1, 8):                                  # planks on the front
        px = x + k * bw / 8
        d.line(S(px, y + th + 2, px, y + th + fh - 2), fill=shade(wood, 0.36), width=SS)
    d.line(S(x + 3, y + th + fh / 2, x + bw - 3, y + th + fh / 2), fill=shade(wood, 0.4), width=SS)
    # soil
    sx0, sy0, sx1, sy1 = x + 14, y + 12, x + bw - 14, y + th - 12
    d.rectangle(S(sx0, sy0, sx1, sy1), fill=(62, 42, 30, 255), outline=shade(wood, 0.5), width=2 * SS)
    for _ in range(500):
        px, py = rng.uniform(sx0 + 2, sx1 - 2), rng.uniform(sy0 + 2, sy1 - 2)
        c = rng.choice([(78, 54, 38), (50, 34, 24), (90, 64, 44)])
        d.ellipse(S(px - 1.5, py - 1, px + 1.5, py + 1), fill=c + (255,))
    rows, cols = 4, 6
    for r_ in range(rows):
        ry = sy0 + 20 + r_ * (sy1 - sy0 - 26) / (rows - 1)
        d.line(S(sx0 + 4, ry + 5, sx1 - 4, ry + 5), fill=(40, 26, 18, 255), width=2 * SS)   # furrow
        for c_ in range(cols):
            px = sx0 + 16 + c_ * (sx1 - sx0 - 32) / (cols - 1) + rng.uniform(-2, 2)
            height = rng.uniform(15, 21)
            green = rng.choice([(70, 150, 60), (90, 170, 70), (60, 135, 55)])
            d.line(S(px, ry + 4, px, ry + 4 - height), fill=shade(green, 0.7), width=2 * SS)
            for side in (-1, 1):
                ly = ry + 4 - height * rng.uniform(0.35, 0.7)
                d.polygon(S(px, ly, px + side * 9, ly - 5, px + side * 5, ly + 3), fill=shade(green, 1.0 + 0.15 * side))
            # essence bud at the tip (tinted and glowing)
            ty = ry + 4 - height
            d.ellipse(S(px - 4, ty - 4, px + 4, ty + 4), fill=shade(green, 0.5))
            m.ellipse(S(px - 3.2, ty - 3.2, px + 3.2, ty + 3.2), fill=(255, 255, 255, 255))
    save_pair("essence-farm", body, mask)
    shadow("essence-farm", 288, 224, (16, 60, 208, 208))

    frames, colsn = 16, 8
    sheet = Image.new("RGBA", (w * colsn, h * 2), (0, 0, 0, 0))
    motes = [(rng.uniform(sx0 + 8, sx1 - 8), rng.uniform(sy0 + 10, sy1 - 4), rng.uniform(0, 1), rng.uniform(1.5, 3))
             for _ in range(26)]
    for f in range(frames):
        img = new(w, h)
        e = ImageDraw.Draw(img)
        for px, py, phase, size in motes:
            t = (f / frames + phase) % 1.0
            a = int(255 * math.sin(math.pi * t))
            yy = py - 34 * t
            e.ellipse(S(px - size, yy - size, px + size, yy + size), fill=(255, 255, 255, a))
        img = Image.alpha_composite(img.filter(ImageFilter.GaussianBlur(1.5 * SS)), img)
        sheet.paste(down(img), ((f % colsn) * w, (f // colsn) * h))
    sheet.save(ENTITY / "essence-farm-working.png")
    bake_icon("essence-farm", body, mask, (190, 255, 120))


# --------------------------------------------------------------------------
# Storage disks (items) and the importer / exporter (four directions each)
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


def storage_port(name, outward, tint):
    """Top-down block with a nozzle on the facing side; the arrow shows which way items move."""
    w = 80
    body, mask = new(w, w), new(w, w)
    d, m = ImageDraw.Draw(body), ImageDraw.Draw(mask)
    metal = (60, 64, 76)
    d.rectangle(S(30, 2, 50, 16), fill=shade(metal, 0.7), outline=shade(metal, 1.4), width=SS)      # nozzle (north)
    d.rectangle(S(26, 0, 54, 5), fill=shade(metal, 1.2), outline=shade(metal, 1.7), width=SS)
    d.rounded_rectangle(S(10, 14, 70, 72), radius=6 * SS, fill=shade(metal, 1.0), outline=shade(metal, 1.6), width=SS)
    d.rounded_rectangle(S(18, 22, 62, 64), radius=4 * SS, fill=(20, 22, 28, 255), outline=shade(metal, 0.6), width=SS)
    white = (255, 255, 255, 255)
    for k in range(2):
        y = 34 + k * 14
        if outward:
            m.line(S(28, y + 8, 40, y - 2, 52, y + 8), fill=white, width=4 * SS, joint="curve")
        else:
            m.line(S(28, y - 2, 40, y + 8, 52, y - 2), fill=white, width=4 * SS, joint="curve")
    m.rectangle(S(34, 7, 46, 11), fill=white)
    body4, mask4 = Image.new("RGBA", (w * 4, w)), Image.new("RGBA", (w * 4, w))
    for index, angle in enumerate((180, 90, 0, -90)):      # inserter platform order: the nozzle is on the side the entity faces
        body4.paste(down(body.rotate(angle)), (index * w, 0))
        mask4.paste(down(mask.rotate(angle)), (index * w, 0))
    body4.save(ENTITY / f"{name}.png")
    mask4.save(ENTITY / f"{name}-mask.png")
    bake_icon(name, body, mask, tint)


def main():
    ENTITY.mkdir(parents=True, exist_ok=True)
    flux_block("flux-plug", "plug", (255, 110, 110))
    flux_block("flux-point", "point", (110, 255, 140))
    flux_block("flux-storage", "storage", (190, 110, 255))
    shadow("flux-block", 224, 176, (18, 60, 142, 162))
    storage_drive({"1k": (215, 225, 245), "4k": (110, 230, 140), "16k": (100, 180, 255), "64k": (205, 130, 255)})
    shadow("storage-drive", 128, 96, (10, 34, 70, 88))
    bake_icon("disk-drive", *[Image.open(ENTITY / f).resize((80 * SS, 96 * SS)) for f in ("storage-drive.png", "storage-drive-mask.png")],
              (77, 217, 255))
    for tier, tint in {"1k": (215, 225, 245), "4k": (110, 230, 140), "16k": (100, 180, 255), "64k": (205, 130, 255)}.items():
        storage_disk(tier, tint)
    storage_port("storage-importer", False, (90, 170, 255))
    storage_port("storage-exporter", True, (255, 160, 60))
    energizing_orb()
    essence_farm()


if __name__ == "__main__":
    main()
