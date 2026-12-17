"""Fulgoran glyph atlas for the round-3 creatures (plain Python + PIL).
    python3 fl3_glyphs.py <out.png>
4 x 4 cells of 512 px; each cell decorates one painted panel (UV 0..1 of the
panel maps to one cell). Channels: R = gold glyph leaf, G = inset trim
stripe, B = rivet dots along the trim. Glyphs follow vanilla Fulgora scrap:
curling scroll hooks, ringed dots, S-scrolls, ladder bars."""
import math, random, sys
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else "glyphs.png"
CELL, N, SS = 512, 4, 4
W = CELL * N * SS
rng = random.Random(31)


def arc_pts(cx, cy, r0, r1, a0, a1, steps=64):
    """Spiral from radius r0 at angle a0 to r1 at a1."""
    return [(cx + (r0 + (r1 - r0) * t) * math.cos(a0 + (a1 - a0) * t),
             cy + (r0 + (r1 - r0) * t) * math.sin(a0 + (a1 - a0) * t)) for t in (i / steps for i in range(steps + 1))]


def stroke(d, pts, w):
    """Brush stroke: wobbly path, width swelling in the middle like paint."""
    ph = rng.uniform(0, 6.28)
    n = len(pts)
    out = []
    for i, (x, y) in enumerate(pts):
        t = i / max(1, n - 1)
        j = w * 0.12
        out.append((x + j * math.sin(t * 5.0 + ph), y + j * math.cos(t * 3.7 + ph)))
    for i in range(n - 1):
        t = i / max(1, n - 2)
        ww = w * (0.75 + 0.45 * math.sin(math.pi * t))
        d.line([out[i], out[i + 1]], fill=255, width=int(ww))
        x, y = out[i + 1]
        d.ellipse((x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2), fill=255)
    for p in (out[0], out[-1]):
        d.ellipse((p[0] - w * 0.4, p[1] - w * 0.4, p[0] + w * 0.4, p[1] + w * 0.4), fill=255)


def glyph(d, cx, cy, s, kind, w):
    w = s * 0.085
    if kind == "hook":       # spiral curl with a tail
        pts = arc_pts(cx, cy, s * 0.12, s * 0.42, math.pi * 3.2, 0.2)
        pts += [(cx + s * 0.42 + s * 0.3 * t, cy + s * 0.05 + s * 0.35 * t) for t in (0.3, 0.7, 1.0)]
        stroke(d, pts, w)
    elif kind == "scroll":   # S-scroll: two opposite curls joined
        a = arc_pts(cx - s * 0.2, cy - s * 0.18, s * 0.08, s * 0.26, math.pi * 2.6, math.pi * 0.5)
        b = arc_pts(cx + s * 0.2, cy + s * 0.18, s * 0.26, s * 0.08, math.pi * 1.5, math.pi * -0.6)
        stroke(d, a + b, w)
    elif kind == "ring":     # ringed dot with a stem
        r = s * 0.24
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=int(w))
        r2 = s * 0.08
        d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=255)
        stroke(d, [(cx, cy + r), (cx, cy + s * 0.5), (cx + s * 0.18, cy + s * 0.62)], w)
    elif kind == "crescent":  # C with a dot
        stroke(d, arc_pts(cx, cy, s * 0.32, s * 0.32, math.pi * 0.35, math.pi * 1.65), w)
        r2 = s * 0.07
        d.ellipse((cx + s * 0.05 - r2, cy - r2, cx + s * 0.05 + r2, cy + r2), fill=255)
    elif kind == "ladder":   # bars between two curls
        stroke(d, arc_pts(cx - s * 0.3, cy - s * 0.3, s * 0.1, s * 0.0, 0, math.pi * 1.6), w)
        stroke(d, [(cx - s * 0.3, cy - s * 0.2), (cx - s * 0.3, cy + s * 0.35)], w)
        stroke(d, [(cx + s * 0.25, cy - s * 0.35), (cx + s * 0.25, cy + s * 0.3)], w)
        for k in range(3):
            y = cy - s * 0.12 + k * s * 0.17
            stroke(d, [(cx - s * 0.3, y), (cx + s * 0.25, y)], w * 0.8)
    elif kind == "twin":     # two curls back to back on a stem
        stroke(d, arc_pts(cx - s * 0.17, cy - s * 0.1, s * 0.05, s * 0.2, math.pi * 2.4, 0.0), w)
        stroke(d, arc_pts(cx + s * 0.17, cy - s * 0.1, s * 0.05, s * 0.2, math.pi * 0.6, math.pi * 3.0), w)
        stroke(d, [(cx, cy - s * 0.1), (cx - s * 0.04, cy + s * 0.2), (cx + s * 0.06, cy + s * 0.42)], w)
    elif kind == "eye":      # almond with pupil curl
        top = arc_pts(cx, cy + s * 0.25, s * 0.45, s * 0.45, math.pi * 1.2, math.pi * 1.8)
        bot = arc_pts(cx, cy - s * 0.25, s * 0.45, s * 0.45, math.pi * 0.2, math.pi * 0.8)
        stroke(d, top, w); stroke(d, bot, w)
        stroke(d, [(cx - s * 0.12, cy), (cx + s * 0.12, cy)], w * 0.9)


KINDS = ["hook", "scroll", "ring", "crescent", "ladder", "twin", "hook", "scroll", "twin", "hook"]

atlas = Image.new("RGB", (CELL * N, CELL * N), (0, 0, 0))
for cy in range(N):
    for cx in range(N):
        g = Image.new("L", (CELL * SS, CELL * SS), 0)
        t = Image.new("L", (CELL * SS, CELL * SS), 0)
        r = Image.new("L", (CELL * SS, CELL * SS), 0)
        dg, dt, dr = ImageDraw.Draw(g), ImageDraw.Draw(t), ImageDraw.Draw(r)
        S = CELL * SS
        idx = cy * N + cx
        # Trim: an inset stripe on most panels, sometimes only on two edges.
        inset = S * rng.uniform(0.07, 0.11)
        tw = S * rng.uniform(0.018, 0.03)
        if idx % 5 != 4:
            edges = [((inset, inset), (S - inset, inset)), ((S - inset, inset), (S - inset, S - inset)),
                     ((S - inset, S - inset), (inset, S - inset)), ((inset, S - inset), (inset, inset))]
            if idx % 3 == 1:
                edges = edges[:2]
            for a, b in edges:
                dt.line([a, b], fill=255, width=int(tw))
                n = 7
                for k in range(1, n):
                    x = a[0] + (b[0] - a[0]) * k / n
                    y = a[1] + (b[1] - a[1]) * k / n
                    rr = S * 0.012
                    # rivets sit just outside the stripe
                    ox = (inset * 0.45) * (-1 if x < S / 2 else 1) if a[0] == b[0] else 0
                    oy = (inset * 0.45) * (-1 if y < S / 2 else 1) if a[1] == b[1] else 0
                    dr.ellipse((x + ox - rr, y + oy - rr, x + ox + rr, y + oy + rr), fill=255)
        # Glyphs: small, like vanilla scrap: a row along one side, a corner
        # pair, a single mid-size one, or none (trim only).
        layout = idx % 5
        if layout == 0:
            n = rng.choice((3, 4))
            y = S * rng.choice((0.3, 0.7))
            for k in range(n):
                glyph(dg, S * (0.24 + (0.52 / max(1, n - 1)) * k), y, S * 0.17, rng.choice(KINDS), 0)
        elif layout == 1:
            glyph(dg, S * 0.33, S * 0.34, S * 0.24, rng.choice(KINDS), 0)
            glyph(dg, S * 0.6, S * 0.4, S * 0.18, rng.choice(KINDS), 0)
        elif layout == 2:
            glyph(dg, S * rng.uniform(0.4, 0.6), S * rng.uniform(0.4, 0.6), S * 0.32, rng.choice(KINDS), 0)
        elif layout == 3:
            x = S * rng.choice((0.3, 0.7))
            for k in range(3):
                glyph(dg, x, S * (0.27 + 0.23 * k), S * 0.16, rng.choice(KINDS), 0)
        cell = Image.merge("RGB", (g, t, r)).resize((CELL, CELL), Image.LANCZOS)
        atlas.paste(cell, (cx * CELL, cy * CELL))
atlas.filter(ImageFilter.GaussianBlur(0.6)).save(OUT)
print("wrote", OUT, atlas.size)
