"""Colour round (HD-SPEC "Bright colour, never grey"): palette sheets.

    python3 palettes.py <work_dir> <review_dir>

Reads <work_dir>/pal-A, pal-B, pal-C (skitterer.py `look` renders, dirs 3
and 10, passes color / glow / glowmad / shadow) and writes
<review_dir>/skitterer-palette-{A,B,C}.png (game camera, 128 px per tile:
calm and mad in two directions beside the vanilla small and medium wriggler,
by day and at dusk) and skitterer-palettes.png (A | B | C side by side).
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare as C
import post_hd as P
import measure_sat as MS

NAMES = {"A": "A (recommended): emerald jewel, copper-rose legs",
         "B": "B: violet-magenta-copper-gold, teal legs",
         "C": "C: turquoise-sky-gold, violet-magenta legs"}
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)


def label(im, x, y, t):
    d = ImageDraw.Draw(im)
    d.text((x + 2, y + 2), t, fill=(0, 0, 0), font=FONT)
    d.text((x, y), t, fill=(255, 255, 255), font=FONT)


def sat(raw):
    vals = []
    for d in (3, 10):
        im, _, _ = P.load(raw, "color", "run", d, 0)
        a = np.asarray(im).astype(np.float32) / 255
        g, _, _ = P.load(raw, "glow", "run", d, 0, fpx=128)
        ga = np.asarray(g).astype(np.float32)[..., 3] / 255
        vals.append(MS.stats(a[..., :3], a[..., 3] > 0.9, ga > 0.08 if ga.shape == a.shape[:2] else None))
    return np.mean([v[0] for v in vals]), np.mean([v[1] for v in vals])


def cells(raw, d):
    return [P.layers(raw, "run", d, 0, "glow", C.CALM_GLOW), P.layers(raw, "run", d, 0, "glowmad", C.MAD_GLOW)]


def main():
    work, rev = sys.argv[1], sys.argv[2]
    strips = []
    for k in "ABC":
        raw = os.path.join(work, "pal-" + k)
        rows = []
        for dusk in (0.0, 0.8):
            row = cells(raw, 3) + cells(raw, 10) + [C.wriggler(3, 0, C.SMALL_WRIG), C.wriggler(3, 0, C.MED_WRIG)]
            rows.append(C.lineup(row, 4, dusk=dusk, spacing=2.3))
        W = rows[0].size[0]
        out = Image.new("RGB", (W, sum(r.size[1] for r in rows) + 40), (24, 24, 24))
        y = 40
        for r in rows:
            out.paste(r, (0, y))
            y += r.size[1]
        ms, mg = sat(raw)
        label(out, 10, 8, "%s   |   median saturation %.2f, near-grey %.1f %%" % (NAMES[k], ms, 100 * mg))
        label(out, 10, 48, "calm | mad (dir 3)   calm | mad (dir 10)   vanilla small and medium wriggler")
        out.save(os.path.join(rev, "skitterer-palette-%s.png" % k))
        print(k, "S %.3f grey %.1f%%" % (ms, 100 * mg), out.size)
        # strip cell: calm + mad, dir 3, day over dusk
        day = C.lineup(cells(raw, 3), 4, spacing=2.4)
        dk = C.lineup(cells(raw, 3), 4, dusk=0.8, spacing=2.4)
        cell = Image.new("RGB", (day.size[0], day.size[1] * 2 + 36), (24, 24, 24))
        cell.paste(day, (0, 36))
        cell.paste(dk, (0, 36 + day.size[1]))
        label(cell, 8, 6, "%s  S %.2f, grey %.0f%%" % (k, ms, 100 * mg))
        strips.append(cell)
    W = sum(c.size[0] for c in strips) + 8 * (len(strips) - 1)
    out = Image.new("RGB", (W, max(c.size[1] for c in strips)), (10, 10, 10))
    x = 0
    for c in strips:
        out.paste(c, (x, 0))
        x += c.size[0] + 8
    out.save(os.path.join(rev, "skitterer-palettes.png"))
    print("strip", out.size)


if __name__ == "__main__":
    main()
