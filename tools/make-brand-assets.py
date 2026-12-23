#!/usr/bin/env python3
"""
Build the SUHAIL brand assets from the two source cutouts in assets/brand/.

  assets/brand/figure-source.png  ->  images/hero-figure.webp   (hero portrait)
  assets/brand/logo-source.png    ->  images/logo-suhail.png    (logo mark)
                                      images/favicon.png
                                      images/apple-touch-icon.png
                                      images/og-image.jpg

Both sources already carry an alpha channel, so "cropping out the subject" is a
trim to the alpha bounding box: everything transparent around the edges goes,
nothing of the subject is cut.

Run:  python -I tools/make-brand-assets.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Teal Ocean
INK = (3, 20, 23)
DEEP = (6, 44, 48)
TEAL = (15, 163, 168)
BRIGHT = (46, 212, 199)
MINT = (217, 250, 246)

FONT_BOLD = "C:/Windows/Fonts/ariblk.ttf"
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


def trim(img, threshold=8):
    """Crop to the subject: the box holding every pixel more opaque than
    `threshold`. Faint stray pixels in the halo don't widen the crop."""
    alpha = img.getchannel("A")
    box = alpha.point(lambda v: 255 if v > threshold else 0).getbbox()
    return img.crop(box)


def hero_figure():
    src = Image.open(out("assets/brand/figure-source.png")).convert("RGBA")
    fig = trim(src)
    # keep the native height, cap it so the page stays light
    h = min(fig.size[1], 1500)
    w = round(fig.size[0] * h / fig.size[1])
    fig = fig.resize((w, h), Image.LANCZOS)
    fig.save(out("images/hero-figure.webp"), "WEBP", quality=90, method=6)
    print(f"   images/hero-figure.webp  {w}x{h}")


def logo_and_icons():
    src = Image.open(out("assets/brand/logo-source.png")).convert("RGBA")
    mark = trim(src)
    # the source is a circular badge: square it off around the centre
    side = max(mark.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(mark, ((side - mark.size[0]) // 2,
                                  (side - mark.size[1]) // 2))

    logo = square.resize((512, 512), Image.LANCZOS)
    logo.save(out("images/logo-suhail.png"), "PNG", optimize=True)
    print("   images/logo-suhail.png  512x512")

    for rel, size in (("images/favicon.png", 48),
                      ("images/apple-touch-icon.png", 180)):
        icon = square.resize((size, size), Image.LANCZOS)
        icon.save(out(rel), "PNG", optimize=True)
        print(f"   {rel}  {size}x{size}")

    return square


def og_card(mark):
    w, h = 1200, 630
    img = Image.new("RGB", (w, h), INK)

    # deep teal wash, brighter towards the mark on the right
    grad = Image.new("RGB", (1, 256))
    px = grad.load()
    for y in range(256):
        t = y / 255
        px[0, y] = tuple(round(DEEP[i] + (INK[i] - DEEP[i]) * t) for i in range(3))
    img = grad.resize((w, h), Image.BICUBIC)

    halo = Image.new("L", (w, h), 0)
    ImageDraw.Draw(halo).ellipse([w * 0.52, -h * 0.25, w * 1.2, h * 1.25], fill=255)
    halo = halo.point(lambda v: int(v * 0.22))
    img = Image.composite(Image.new("RGB", (w, h), TEAL), img, halo)

    img = img.convert("RGBA")
    m = mark.resize((380, 380), Image.LANCZOS)
    img.alpha_composite(m, (int(w * 0.66), int(h * 0.5 - 190)))

    d = ImageDraw.Draw(img)
    d.text((80, 236), "SUHAIL", font=font(104, True), fill=MINT)
    d.rectangle([86, 392, 86 + 110, 396], fill=TEAL)
    d.text((84, 424), "Independent Creative Studio",
           font=font(34, False), fill=BRIGHT)
    img.convert("RGB").save(out("images/og-image.jpg"), "JPEG",
                            quality=88, optimize=True)
    print("   images/og-image.jpg  1200x630")


if __name__ == "__main__":
    print("hero figure")
    hero_figure()
    print("logo + icons")
    mark = logo_and_icons()
    print("share card")
    og_card(mark)
    print("\ndone")
