#!/usr/bin/env python3
"""
Generate stand-in artwork for every image the SUHAIL pages reference.

The real assets were never part of the HTML we pulled down, so this draws a
replacement for each one at the exact dimensions and aspect ratio the markup and
CSS expect. Everything is procedural: teal-toned gradients, multi-octave noise,
a faceted gem, and labels taken from the page's own aria-labels, so the
placeholders read as deliberate rather than as broken images.

The artwork is drawn in the original green and rotated into the Teal Ocean
palette on the way out (see tealify); client logos keep their own brand colours.

Run:  python -I tools/make-mockups.py
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Palette the artwork is drawn in. Hues are rotated to teal by tealify() at
# save time, which lands them on the stylesheet's Teal Ocean values:
#   INK -> #031417   DEEP -> #062C30   EMERALD -> #0FA3A8
#   BRIGHT -> #2ED4C7   MINT -> #D9FAF6
INK = (1, 14, 6)
DEEP = (3, 21, 13)
EMERALD = (31, 181, 122)
BRIGHT = (79, 224, 164)
MINT = (232, 245, 238)

# Green sits at hue ~156 degrees, Teal Ocean at ~182. 26 degrees on PIL's
# 0-255 hue wheel.
TEAL_SHIFT = 18

FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"
FONT_REG = "C:/Windows/Fonts/arial.ttf"


def font(size, bold=True):
    try:
        return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)
    except OSError:
        return ImageFont.load_default()


def out(rel):
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def tealify(img):
    """Rotate green artwork into the Teal Ocean palette, alpha untouched."""
    alpha = img.getchannel("A") if img.mode == "RGBA" else None
    h, sat, val = img.convert("RGB").convert("HSV").split()
    h = h.point(lambda v: (v + TEAL_SHIFT) % 256)
    res = Image.merge("HSV", (h, sat, val)).convert("RGB")
    if alpha is not None:
        res = res.convert("RGBA")
        res.putalpha(alpha)
    return res


def save(img, rel, quality=88, teal=True):
    if teal:
        img = tealify(img)
    p = out(rel)
    ext = os.path.splitext(rel)[1].lower()
    if ext in (".jpg", ".jpeg"):
        img.convert("RGB").save(p, "JPEG", quality=quality, optimize=True)
    elif ext == ".webp":
        img.save(p, "WEBP", quality=quality, method=5)
    elif ext == ".avif":
        try:
            img.convert("RGB").save(p, "AVIF", quality=quality)
        except Exception:
            img.convert("RGB").save(p[:-5] + ".png", "PNG")
            print("   ! AVIF unsupported, wrote PNG beside it")
    else:
        img.save(p, "PNG", optimize=True)
    print(f"   {rel}  {img.size[0]}x{img.size[1]}")


# ---------------------------------------------------------------- texture ----

def value_noise(w, h, seed=0, octaves=5):
    """Cheap fractal noise: stacked random grids, each resized up and blended."""
    rnd = random.Random(seed)
    acc = None
    for i in range(octaves):
        n = 2 ** (i + 2)
        bw, bh = max(2, n), max(2, int(n * h / w))
        small = Image.new("L", (bw, bh))
        small.putdata([rnd.randrange(256) for _ in range(bw * bh)])
        layer = small.resize((w, h), Image.BICUBIC)
        acc = layer if acc is None else Image.blend(acc, layer, 1 / (2 ** i + 1))
    return acc


def fine_grain(w, h, seed=1):
    """True per-pixel noise. fBm alone is blobby; this is what gives the hero
    the high-frequency detail the fluid distortion needs in order to show."""
    rnd = random.Random(seed)
    n = Image.new("L", (w, h))
    n.putdata([rnd.randrange(256) for _ in range(w * h)])
    return n


def grain(img, amount=14, seed=1):
    w, h = img.size
    n = fine_grain(w, h, seed)
    return Image.blend(img, Image.merge("RGB", (n, n, n)), amount / 100)


def ramp(w, h, stops, horizontal=False):
    """Vertical (or horizontal) gradient from a list of (pos 0-1, rgb) stops."""
    n = 256
    strip = Image.new("RGB", (1, n))
    px = strip.load()
    for y in range(n):
        t = y / (n - 1)
        lo = max([s for s in stops if s[0] <= t], key=lambda s: s[0])
        hi = min([s for s in stops if s[0] >= t], key=lambda s: s[0])
        f = 0 if hi[0] == lo[0] else (t - lo[0]) / (hi[0] - lo[0])
        px[0, y] = tuple(round(lo[1][i] + (hi[1][i] - lo[1][i]) * f) for i in range(3))
    if horizontal:
        return strip.rotate(90, expand=True).resize((w, h), Image.BICUBIC)
    return strip.resize((w, h), Image.BICUBIC)


def glow(img, cx, cy, rx, ry, colour, strength=0.5):
    """Soft radial light, added over the image."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(rx, ry) * 0.45))
    mask = mask.point(lambda v: int(v * strength))
    return Image.composite(Image.new("RGB", (w, h), colour), img, mask)


def vignette(img, strength=0.55):
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse(
        [-w * 0.15, -h * 0.25, w * 1.15, h * 1.25], fill=255
    )
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) * 0.18))
    mask = mask.point(lambda v: 255 - int((255 - v) * strength))
    return Image.composite(img, Image.new("RGB", (w, h), (0, 0, 0)), mask)


# -------------------------------------------------------------------- gem ----

def gem(size, stretch=1.0, seed=3):
    """A faceted hexagonal gem on transparent pixels, supersampled 4x."""
    S = size * 4
    img = Image.new("RGBA", (S, int(S * stretch)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = S / 2, S * stretch / 2
    R = S * 0.44

    def hexagon(r, rot=0.0):
        return [
            (cx + r * math.cos(math.pi / 2 + rot + i * math.pi / 3),
             cy + r * stretch * math.sin(math.pi / 2 + rot + i * math.pi / 3))
            for i in range(6)
        ]

    outer = hexagon(R)
    table = hexagon(R * 0.5)
    rnd = random.Random(seed)

    # crown facets: a quad between each pair of outer and inner edges
    for i in range(6):
        j = (i + 1) % 6
        shade = 0.45 + 0.5 * abs(math.cos(i * 1.1 + 0.6))
        c = tuple(
            round(DEEP[k] + (EMERALD[k] - DEEP[k]) * shade) for k in range(3)
        )
        d.polygon([outer[i], outer[j], table[j], table[i]], fill=c + (255,))

    # star facets: a triangle sitting on each inner edge
    for i in range(6):
        j = (i + 1) % 6
        mid = ((table[i][0] + table[j][0]) / 2, (table[i][1] + table[j][1]) / 2)
        apex = (cx + (mid[0] - cx) * 0.18, cy + (mid[1] - cy) * 0.18)
        shade = 0.55 + 0.4 * abs(math.sin(i * 1.7))
        c = tuple(
            round(EMERALD[k] + (BRIGHT[k] - EMERALD[k]) * shade) for k in range(3)
        )
        d.polygon([table[i], table[j], apex], fill=c + (235,))

    # table
    d.polygon(table, fill=(24, 150, 104, 255))
    # facet lines
    for i in range(6):
        d.line([outer[i], table[i]], fill=(140, 255, 210, 90), width=max(2, S // 320))
    d.polygon(table, outline=(170, 255, 220, 120), width=max(2, S // 300))
    d.polygon(outer, outline=(190, 255, 225, 150), width=max(2, S // 260))

    # specular: a bright wedge in the upper left
    spec = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(spec).polygon(
        [outer[2], outer[3], table[3], table[2]], fill=(230, 255, 245, 120)
    )
    spec = spec.filter(ImageFilter.GaussianBlur(S * 0.02))
    img = Image.alpha_composite(img, spec)

    return img.resize((size, int(size * stretch)), Image.LANCZOS)


# ------------------------------------------------------------------- text ----

def fit_text(d, text, box, f_size, colour, align="left", bold=True, max_lines=4,
             line_gap=1.14):
    """Word-wrap text into box=(x, y, w) and draw it. Returns the height used."""
    x, y, w = box
    f = font(f_size, bold)
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    lines = lines[:max_lines]
    step = int(f_size * line_gap)
    for i, line in enumerate(lines):
        lx = x
        if align == "center":
            lx = x + (w - d.textlength(line, font=f)) / 2
        d.text((lx, y + i * step), line, font=f, fill=colour)
    return len(lines) * step


def badge(d, xy, text, f_size, fg=INK, bg=BRIGHT, pad=(14, 7)):
    f = font(f_size, True)
    tw = d.textlength(text, font=f)
    x, y = xy
    d.rounded_rectangle(
        [x, y, x + tw + pad[0] * 2, y + f_size + pad[1] * 2],
        radius=(f_size + pad[1] * 2) / 2, fill=bg,
    )
    d.text((x + pad[0], y + pad[1] - f_size * 0.08), text, font=f, fill=fg)
    return tw + pad[0] * 2


# ----------------------------------------------------------------- assets ----

def hero(w=1672, h=941):
    """The hero photo. The fluid sim samples this, so it needs real texture."""
    img = ramp(w, h, [(0.0, (3, 18, 12)), (0.55, (2, 12, 8)), (1.0, (1, 6, 4))])

    # rock face: fBm for the large forms, kept dark
    rock = value_noise(w, h, seed=7, octaves=7)
    tex = Image.merge("RGB", (
        rock.point(lambda v: int(v * 0.07)),
        rock.point(lambda v: int(v * 0.22)),
        rock.point(lambda v: int(v * 0.15)),
    ))
    img = Image.blend(img, tex, 0.55)

    # a few large shadowed planes, so it is not a flat noise field
    d = ImageDraw.Draw(img, "RGBA")
    rnd = random.Random(21)
    for _ in range(14):
        cx, cy = rnd.uniform(0, w), rnd.uniform(0, h)
        r = rnd.uniform(w * 0.08, w * 0.3)
        pts = [
            (cx + r * math.cos(a) * rnd.uniform(0.5, 1.3),
             cy + r * math.sin(a) * rnd.uniform(0.5, 1.3))
            for a in [i * math.pi / 2.5 for i in range(5)]
        ]
        dark = rnd.random() < 0.55
        d.polygon(pts, fill=(0, 0, 0, 52) if dark else (40, 180, 126, 16))

    # mineral speckle: fine, slightly clumped detail for the fluid sim to smear
    speck = fine_grain(w, h, seed=13).filter(ImageFilter.GaussianBlur(0.7))
    speck = speck.point(lambda v: 0 if v < 150 else min(255, (v - 150) * 3))
    img = Image.composite(
        Image.new("RGB", (w, h), (70, 210, 150)), img,
        speck.point(lambda v: int(v * 0.35)),
    )

    # The gem. The hero's left column (lede + CTA) sits over roughly the first
    # third of the frame, so keep the gem right of it and modest in size.
    g = gem(int(h * 0.46), stretch=1.05, seed=5)
    gx, gy = int(w * 0.52 - g.size[0] / 2), int(h * 0.50 - g.size[1] / 2)
    img = glow(img, gx + g.size[0] / 2, gy + g.size[1] / 2,
               g.size[0] * 1.05, g.size[1] * 1.05, (16, 110, 76), 0.34)
    img = img.convert("RGBA")
    img.alpha_composite(g, (gx, gy))
    img = img.convert("RGB")

    img = glow(img, w * 0.52, h * 0.48, w * 0.07, h * 0.07, (120, 255, 205), 0.22)
    img = glow(img, w * 0.95, h * 0.30, w * 0.22, h * 0.30, (14, 80, 56), 0.26)
    img = vignette(img, 0.62)
    img = grain(img, amount=9, seed=9)
    save(img, "images/hero-bg.webp", quality=86)


def logo_and_icons():
    g = gem(354, stretch=480 / 354, seed=5)
    save(g, "images/logo-gem.png")

    for name, size in (("images/favicon.png", 48), ("images/apple-touch-icon.png", 180)):
        bg = Image.new("RGBA", (size, size), INK + (255,))
        mark = gem(int(size * 0.78), stretch=1.0, seed=5)
        bg.alpha_composite(mark, ((size - mark.size[0]) // 2,
                                  (size - mark.size[1]) // 2))
        save(bg, name)

    # Open Graph card
    w, h = 1200, 630
    img = ramp(w, h, [(0.0, (4, 30, 20)), (1.0, (1, 10, 6))])
    img = glow(img, w * 0.78, h * 0.5, w * 0.3, h * 0.5, (20, 130, 90), 0.5)
    img = grain(img, 12, seed=4)
    img = img.convert("RGBA")
    mark = gem(230, stretch=1.3, seed=5)
    img.alpha_composite(mark, (int(w * 0.70), int(h * 0.5 - mark.size[1] / 2)))
    d = ImageDraw.Draw(img)
    d.text((80, 232), "SUHAIL", font=font(92, True), fill=MINT)
    d.text((84, 348), "Independent Creative Studio",
           font=font(34, False), fill=(150, 200, 175))
    badge(d, (84, 430), "PLACEHOLDER ARTWORK", 22)
    save(img, "images/og-image.jpg", quality=86)


def duotone_photo(rel, w, h, label, seed, hue_shift=0.0):
    """A stand-in 'photograph': duotone, soft shapes, grain."""
    # Brighter than the hero: these sit inside GlowCards and get a teal
    # feColorMatrix on top, which darkens them further.
    img = ramp(w, h, [
        (0.0, (34, 104, 78)),
        (0.45, (18, 70, 50)),
        (1.0, (6, 30, 20)),
    ])
    n = value_noise(w, h, seed=seed, octaves=6).filter(ImageFilter.GaussianBlur(2))
    img = Image.blend(img, Image.merge("RGB", (
        n.point(lambda v: int(v * (0.34 + hue_shift))),
        n.point(lambda v: int(v * 0.78)),
        n.point(lambda v: int(v * 0.58)),
    )), 0.42)

    # a head-and-shoulders mass with a rim light, so crops read as a portrait
    d = ImageDraw.Draw(img, "RGBA")
    cx, top = w * 0.5, h * 0.20
    r = min(w, h) * 0.19
    for off, col in ((r * 0.07, (150, 255, 210, 90)), (0, (7, 34, 24, 205))):
        d.ellipse([cx - r - off, top - off, cx + r + off, top + r * 2 + off], fill=col)
        d.rounded_rectangle(
            [cx - r * 2.1 - off, top + r * 1.95 - off, cx + r * 2.1 + off, h * 1.05],
            radius=r, fill=col,
        )
    img = img.filter(ImageFilter.GaussianBlur(min(w, h) * 0.010))

    img = glow(img, w * 0.36, h * 0.24, w * 0.40, h * 0.26, (90, 230, 170), 0.34)
    img = vignette(img, 0.38)
    img = grain(img, 12, seed=seed + 1)

    # No caption here on purpose: each GlowCard crops and zooms its photo
    # differently (--zoom / --lift / --pan), so any text lands half off-frame.
    # The silhouette already reads as a stand-in, and the card supplies the label.
    save(img, rel, quality=86)


def client_logos():
    square = [
        ("creator-1.jpg", 900, "AR", (255, 195, 113), (184, 64, 26)),
        ("creator-2.jpg", 1280, "JK", (255, 227, 107), (166, 124, 0)),
        ("creator-3.jpg", 1280, "MN", (242, 198, 160), (94, 52, 36)),
        ("creator-4.jpg", 1280, "SV", (196, 168, 255), (59, 28, 140)),
        ("creator-5.jpg", 1280, "DT", (255, 156, 122), (138, 42, 18)),
        ("creator-6.jpg", 1280, "LP", (243, 196, 240), (126, 58, 175)),
        ("first-sportz.jpg", 900, "FS", (255, 138, 138), (107, 10, 16)),
        ("first-curiosity.jpg", 900, "FC", (122, 140, 255), (11, 16, 48)),
        ("esports-decoded.jpg", 900, "ED", (107, 156, 255), (30, 58, 138)),
        ("nsn.jpg", 900, "NSN", (255, 122, 122), (92, 0, 0)),
        ("mbd.jpg", 900, "MBD", (255, 226, 122), (26, 26, 26)),
        ("feather.png", 554, "FTH", (232, 255, 122), (92, 115, 0)),
        ("polymarket.avif", 400, "PM", (154, 164, 255), (26, 42, 153)),
        ("solo-socials.png", 1080, "SS", (154, 154, 154), (0, 0, 0)),
    ]
    for name, size, mono, c_from, c_to in square:
        img = ramp(size, size, [(0.0, c_from), (1.0, c_to)])
        n = value_noise(size, size, seed=len(name), octaves=5)
        img = Image.blend(img, Image.merge("RGB", (n, n, n)), 0.10)
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([size * 0.1, size * 0.1, size * 0.9, size * 0.9],
                  fill=(255, 255, 255, 26))
        f = font(int(size * (0.3 if len(mono) < 3 else 0.22)), True)
        tw = d.textlength(mono, font=f)
        d.text(((size - tw) / 2, size * 0.5 - f.size * 0.62), mono,
               font=f, fill=(255, 255, 255, 235))
        save(img, f"images/clients/{name}", quality=86, teal=False)

    # wide wordmarks, drawn to sit on the tile's --bg
    wide = [
        ("cocoon.webp", 1224, 466, "CoCoon", (255, 255, 255), (28, 28, 30)),
        ("no-script-needed.webp", 1049, 115, "NO SCRIPT NEEDED",
         (58, 19, 11), (245, 230, 200)),
    ]
    for name, w, h, text, bg, fg in wide:
        img = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(img)
        f = font(int(h * 0.42), True)
        tw = d.textlength(text, font=f)
        while tw > w * 0.86 and f.size > 10:
            f = font(f.size - 2, True)
            tw = d.textlength(text, font=f)
        d.text(((w - tw) / 2, (h - f.size * 1.2) / 2), text, font=f, fill=fg)
        save(img, f"images/clients/{name}", quality=90, teal=False)


def poster(title, kind, w, h, index):
    img = ramp(w, h, [(0.0, (6, 36, 25)), (0.6, (3, 20, 13)), (1.0, (1, 10, 6))])
    n = value_noise(w, h, seed=index * 7 + 5, octaves=6)
    img = Image.blend(img, Image.merge("RGB", (
        n.point(lambda v: int(v * 0.18)),
        n.point(lambda v: int(v * 0.46)),
        n.point(lambda v: int(v * 0.33)),
    )), 0.42)
    img = glow(img, w * 0.5, h * 0.42, w * 0.4, h * 0.34, (24, 140, 98), 0.34)
    img = vignette(img, 0.5)

    d = ImageDraw.Draw(img, "RGBA")
    # keep the centre clear: the play button lands there
    pad = int(w * 0.06)
    fit_text(d, title, (pad, int(h * 0.74), int(w - pad * 2)),
             int(w * (0.062 if kind == "wide" else 0.085)), MINT, max_lines=2)
    badge(d, (pad, int(h * 0.74) - int(h * 0.075)), kind.upper() + " MOCKUP",
          int(w * (0.028 if kind == "wide" else 0.04)))
    return grain(img.convert("RGB"), 12, seed=index + 70)


def portfolio():
    longs = ["Launch Video", "Business ads", "Documentary", "Gaming"]
    for i, t in enumerate(longs):
        save(poster(t, "wide", 1280, 720, i),
             f"assets/portfolio/long-{i + 1:02d}.webp", quality=84)

    shorts = ["Talking head", "Business videos", "Instagram reel",
              "AI business ad", "Street interview", "YouTube Shorts"]
    for i, t in enumerate(shorts):
        save(poster(t, "tall", 720, 1280, i + 10),
             f"assets/portfolio/short-{i + 1:02d}.webp", quality=84)


def creator_steps():
    # named for the cards that use them: 1-2 on the creators page, 3-4 on the business page
    steps = ["Strategy", "Editing", "Ads and Video", "Strategy", "Community", "Reporting"]
    for i, name in enumerate(steps):
        w, h = 640, 940
        img = ramp(w, h, [(0.0, (8, 44, 30)), (1.0, (2, 13, 8))])
        n = value_noise(w, h, seed=i * 11 + 3, octaves=6)
        img = Image.blend(img, Image.merge("RGB", (
            n.point(lambda v: int(v * 0.2)),
            n.point(lambda v: int(v * 0.5)),
            n.point(lambda v: int(v * 0.36)),
        )), 0.44)
        img = glow(img, w * 0.5, h * 0.35, w * 0.45, h * 0.28, (26, 150, 105), 0.34)
        img = vignette(img, 0.42)
        d = ImageDraw.Draw(img, "RGBA")
        fit_text(d, name, (40, int(h * 0.78), w - 80), 54, MINT, max_lines=2)
        badge(d, (40, int(h * 0.72)), "MOCKUP", 20)
        save(grain(img.convert("RGB"), 12, seed=i + 90),
             f"assets/creators/step-{i + 1}.webp", quality=84)


if __name__ == "__main__":
    print("hero + gem")
    hero()
    logo_and_icons()
    print("photos")
    duotone_photo("images/creator.jpg", 928, 1232, "Creator", 31)
    duotone_photo("images/business.jpg", 735, 842, "Business", 44, hue_shift=0.05)
    print("client logos")
    client_logos()
    print("portfolio")
    portfolio()
    print("creator steps")
    creator_steps()
    print("\ndone")
