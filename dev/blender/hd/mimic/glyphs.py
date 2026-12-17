"""Bold Fulgoran glyph atlas for the HD Scrap Mimic (plain Python + PIL).
    python3 glyphs.py <out.png>
4 x 4 cells of 512 px; a painted panel's UV 0..1 maps to one cell.
Channels: R = gold glyph leaf, G = a painted border band (some cells),
B = paint-flake mask (where the paint has flaked off the leaf).

Matched to vanilla scrap.png: one or two thick gold strokes per panel, big
relative to the panel (stroke ~8 % of the width): a large curling hook or
spiral, a wave, a ring with a dot, a band along one edge. Small glyphs vanish
at sprite size, so nothing here is fine detail."""
import math, random, sys
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else "glyphs.png"
CELL, N, SS = 512, 4, 2
C = CELL * SS
rng = random.Random(7)


def poly(d, pts, w):
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=255, width=int(w))
    for p in pts:
        d.ellipse((p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill=255)


def spiral(cx, cy, r0, r1, a0, turns, n=120):
    return [(cx + (r0 + (r1 - r0) * t) * math.cos(a0 + turns * 2 * math.pi * t),
             cy + (r0 + (r1 - r0) * t) * math.sin(a0 + turns * 2 * math.pi * t)) for t in (i / n for i in range(n + 1))]


def hook(d, cx, cy, r, w, flip=1):
    # a curling hook: spiral out, then a straight tail (vanilla's commonest glyph)
    pts = spiral(cx, cy, r * 0.15, r, 0.0, 1.05 * flip)
    end = pts[-1]
    ang = math.atan2(end[1] - cy, end[0] - cx) + flip * math.pi / 2
    tail = [end, (end[0] + math.cos(ang) * r * 1.2, end[1] + math.sin(ang) * r * 1.2)]
    poly(d, pts, w)
    poly(d, tail, w)


def wave(d, x0, x1, y, amp, w, k=1.5):
    pts = [(x0 + (x1 - x0) * t, y + amp * math.sin(t * k * 2 * math.pi)) for t in (i / 80 for i in range(81))]
    poly(d, pts, w)


def ring(d, cx, cy, r, w):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=int(w))
    d.ellipse((cx - w * 0.75, cy - w * 0.75, cx + w * 0.75, cy + w * 0.75), fill=255)


def cell(k):
    g = Image.new("L", (C, C), 0)
    b = Image.new("L", (C, C), 0)
    dg, db = ImageDraw.Draw(g), ImageDraw.Draw(b)
    w = C * rng.uniform(0.07, 0.095)
    kind = k % 8
    if kind == 0:
        hook(dg, C * 0.42, C * 0.45, C * 0.22, w)
    elif kind == 1:
        wave(dg, C * 0.1, C * 0.9, C * 0.55, C * 0.12, w)
        poly(dg, [(C * 0.12, C * 0.2), (C * 0.88, C * 0.2)], w * 0.7)
    elif kind == 2:
        ring(dg, C * 0.5, C * 0.5, C * 0.22, w)
        poly(dg, [(C * 0.5, C * 0.72), (C * 0.5, C * 0.95)], w)
    elif kind == 3:
        hook(dg, C * 0.3, C * 0.35, C * 0.16, w, -1)
        hook(dg, C * 0.68, C * 0.66, C * 0.14, w, 1)
    elif kind == 4:
        poly(dg, spiral(C * 0.5, C * 0.5, C * 0.05, C * 0.32, 1.0, 1.6), w)
    elif kind == 5:
        wave(dg, C * 0.05, C * 0.95, C * 0.38, C * 0.1, w, 1.0)
        wave(dg, C * 0.05, C * 0.95, C * 0.7, C * 0.1, w, 1.0)
    elif kind == 6:
        poly(dg, [(C * 0.2, C * 0.85), (C * 0.2, C * 0.3)], w)
        hook(dg, C * 0.38, C * 0.3, C * 0.17, w, 1)
    else:
        ring(dg, C * 0.35, C * 0.4, C * 0.15, w)
        wave(dg, C * 0.15, C * 0.9, C * 0.78, C * 0.07, w * 0.85, 2.0)
    # painted border band on half the cells (vanilla panels often have one)
    if k % 2 == 1:
        m = C * 0.045
        bw = C * 0.05
        side = rng.randrange(4)
        boxes = [(m, m, C - m, m + bw), (C - m - bw, m, C - m, C - m), (m, C - m - bw, C - m, C - m), (m, m, m + bw, C - m)]
        db.rectangle(boxes[side], fill=255)
    g = g.filter(ImageFilter.GaussianBlur(SS * 1.2))
    b = b.filter(ImageFilter.GaussianBlur(SS * 1.2))
    # flakes: random blotches where the leaf has worn off
    fl = Image.new("L", (C, C), 0)
    df = ImageDraw.Draw(fl)
    for _ in range(140):
        x, y, r = rng.uniform(0, C), rng.uniform(0, C), rng.uniform(4, 22) * SS
        df.ellipse((x - r, y - r * rng.uniform(0.4, 1), x + r, y + r), fill=255)
    fl = fl.filter(ImageFilter.GaussianBlur(SS * 2))
    return g.resize((CELL, CELL), Image.LANCZOS), b.resize((CELL, CELL), Image.LANCZOS), fl.resize((CELL, CELL), Image.LANCZOS)


R = Image.new("L", (CELL * N, CELL * N), 0)
G = Image.new("L", (CELL * N, CELL * N), 0)
B = Image.new("L", (CELL * N, CELL * N), 0)
for k in range(N * N):
    g, band, fl = cell(k)
    x, y = (k % N) * CELL, (k // N) * CELL
    R.paste(g, (x, y))
    G.paste(band, (x, y))
    B.paste(fl, (x, y))
Image.merge("RGB", (R, G, B)).save(OUT)
print(OUT)
