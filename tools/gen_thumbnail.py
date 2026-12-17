#!/usr/bin/env python3
"""Generate thumbnail.png, the mod-portal card, in the MTS family style.

The family card is big DejaVu Sans Bold lettering in three colours (see
multi-team-support/thumbnail.png). AWE spells out its three words, one per
line, each in its own colour, so no subtitle is needed. Like MTS
Dimension Warp's card, AWE puts the letters over the mod's own art instead of
flat charcoal: one creature per planet in a 2x2 grid (Vulcanus wyrm, Gleba
stalker, Fulgora mimic, Aquilo hulk), darkened so the letters lead. Each
letter gets a thin dark outline and a soft black halo so it reads on bright
and dark ground alike, and the frame is a glowing band that runs through the
letter colours, for the shiny, angle-shifting look of the creatures.

The art is tools/thumbnail-art.png (512x512, kept in the repo). To rebuild it
from the in-game stills, run with --art <folder holding the stills>.

Run from the repo root:  python3 tools/gen_thumbnail.py [--art DIR]
"""

import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SIZE = 512
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Word colours: an ember amber, a mire lime and an opal magenta, three
# stops of the creatures' sheen.
LETTERS = (("ALIEN", (255, 165, 61)), ("WILDLIFE", (168, 232, 74)), ("ENEMIES", (242, 90, 168)))
WORD_WIDTH = 410  # the longest word fills this; the others share its size
LINE_GAP = 14
OUTLINE = (12, 12, 18)

# One crop per planet from the in-game stills: (file, left, top, right, bottom).
CROPS = (
    ("w3_hunt_s.webp", 300, 0, 820, 520),    # Vulcanus: the Magma Wyrm hunting
    ("s_stalker.webp", 440, 40, 840, 440),   # Gleba: the Mire Stalker
    ("fulg_mimic_s.webp", 50, 50, 350, 350),  # Fulgora: the Scrap Mimic
    ("s_aq_mad.webp", 140, 170, 482, 512),   # Aquilo: the Glacier Hulk
)


def build_art(folder):
    art = Image.new("RGB", (SIZE, SIZE))
    half = SIZE // 2
    for i, (name, *box) in enumerate(CROPS):
        tile = Image.open(Path(folder) / name).convert("RGB").crop(box).resize((half, half), Image.LANCZOS)
        art.paste(tile, ((i % 2) * half, (i // 2) * half))
    return art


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
    art_path = root / "tools/thumbnail-art.png"
    if "--art" in sys.argv:
        build_art(sys.argv[sys.argv.index("--art") + 1]).save(art_path, optimize=True)
    art = Image.open(art_path).convert("RGB")

    # Darken the art so the mark leads, a little more toward the middle band.
    card = ImageEnhance.Brightness(art).enhance(0.62)
    card = ImageEnhance.Color(card).enhance(1.15)
    vignette = Image.new("L", card.size, 0)
    ImageDraw.Draw(vignette).rectangle([0, 120, SIZE, SIZE - 120], fill=90)
    card.paste((0, 0, 0), (0, 0), vignette.filter(ImageFilter.GaussianBlur(40)))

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
