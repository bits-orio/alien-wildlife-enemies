#!/usr/bin/env python3
"""Generate thumbnail.png, the mod-portal card, in the MTS family style.

The family card is big DejaVu Sans Bold lettering in three colours (see
multi-team-support/thumbnail.png). AWE spells out its three words, one per
line, each in its own colour, so no subtitle is needed. The ground is
dark, lit by soft glows of the same three colours and a few faint diagonal
sheen bands, the shiny, angle-shifting look of the creatures; the frame is a
glowing band that runs through the colours. Each word has a thin dark
outline and a soft black halo.

Run from the repo root:  python3 tools/gen_thumbnail.py
"""

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SIZE = 512
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Word colours: an ember amber, a mire lime and an opal magenta, three
# stops of the creatures' sheen.
LETTERS = (("ALIEN", (255, 165, 61)), ("WILDLIFE", (168, 232, 74)), ("ENEMIES", (242, 90, 168)))
WORD_WIDTH = 410  # the longest word fills this; the others share its size
LINE_GAP = 14
OUTLINE = (12, 12, 18)

GROUND = (20, 20, 26)
# Glows: (colour index, centre x, centre y, radius, strength 0-255)
GLOWS = ((0, 60, 40, 300, 170), (1, 500, 220, 240, 120), (2, 80, 500, 300, 170))


def ground():
    """Dark ground, three soft colour glows, faint diagonal sheen bands."""
    card = Image.new("RGB", (SIZE, SIZE), GROUND)
    for i, cx, cy, r, k in GLOWS:
        mask = Image.new("L", card.size, 0)
        ImageDraw.Draw(mask).ellipse([cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2], fill=k)
        mask = mask.filter(ImageFilter.GaussianBlur(r // 3))
        light = Image.new("RGB", card.size, LETTERS[i][1])
        card = Image.composite(ImageChops.screen(card, light), card, mask)
    # thin-film sheen: soft bands across the diagonal, cycling the colours
    band = Image.new("RGB", card.size)
    alpha = Image.new("L", card.size, 0)
    bp, ap = band.load(), alpha.load()
    cols = [c for _, c in LETTERS]
    for y in range(SIZE):
        for x in range(SIZE):
            u = (x - y) / SIZE  # -1..1 across the diagonal
            t = (u * 2.2) % 3
            i = int(t); f = t - i
            a, b = cols[i % 3], cols[(i + 1) % 3]
            bp[x, y] = tuple(round(a[k] + (b[k] - a[k]) * f) for k in range(3))
            ap[x, y] = round(70 * max(0.0, math.sin(u * math.pi * 2.5)) ** 10)
    card = Image.composite(ImageChops.screen(card, band), card, alpha.filter(ImageFilter.GaussianBlur(3)))
    return card


def letter(ch, colour, font):
    """One glyph, trimmed, with a dark outline, on transparency."""
    pad = 20
    probe = font.getbbox(ch, stroke_width=9)
    img = Image.new("RGBA", (probe[2] + pad * 2, probe[3] + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((pad, pad), ch, font=font, fill=colour + (255,),
                             stroke_width=9, stroke_fill=OUTLINE + (255,))
    return img.crop(img.getbbox())


def word_lines():
    """One image per word, all at the size that lets the longest fill WORD_WIDTH."""
    probe = ImageFont.truetype(FONT, 100)
    longest = max(probe.getlength(word) for word, _ in LETTERS)
    font = ImageFont.truetype(FONT, int(100 * WORD_WIDTH / longest))
    return [letter(word, colour, font) for word, colour in LETTERS]


def with_halo(card, layer, pos, radius=8, strength=0.85):
    """Paste layer at pos over a soft black halo of its own shape."""
    shadow = Image.new("L", card.size, 0)
    shadow.paste(layer.getchannel("A"), pos)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: int(v * strength))
    card.paste((0, 0, 0), (0, 0), shadow)
    card.paste(layer, pos, layer)


def frame(card):
    """A glowing band through the letter colours, inset like the family frame."""
    band = Image.new("RGB", card.size)
    stops = [c for _, c in LETTERS] + [LETTERS[0][1]]
    px = band.load()
    for y in range(SIZE):
        for x in range(SIZE):
            t = ((x + y) / (2 * SIZE)) * (len(stops) - 1)
            i = min(int(t), len(stops) - 2)
            f = t - i
            a, b = stops[i], stops[i + 1]
            px[x, y] = tuple(round(a[k] + (b[k] - a[k]) * f) for k in range(3))
    line = Image.new("L", card.size, 0)
    ImageDraw.Draw(line).rounded_rectangle([24, 24, SIZE - 25, SIZE - 25], radius=10, outline=255, width=5)
    glow = line.filter(ImageFilter.GaussianBlur(7)).point(lambda v: min(255, v * 3))
    card.paste(ImageChops.screen(card, band), (0, 0), glow)
    crisp = Image.new("L", card.size, 0)
    ImageDraw.Draw(crisp).rounded_rectangle([24, 24, SIZE - 25, SIZE - 25], radius=10, outline=255, width=2)
    card.paste(band, (0, 0), crisp)


def main():
    root = Path(__file__).resolve().parent.parent
    card = ground()

    words = word_lines()
    total = sum(w.height for w in words) + LINE_GAP * (len(words) - 1)
    y = (SIZE - total) // 2
    for w in words:
        with_halo(card, w, ((SIZE - w.width) // 2, y))
        y += w.height + LINE_GAP
    frame(card)

    out = root / "thumbnail.png"
    card.save(out, optimize=True)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
