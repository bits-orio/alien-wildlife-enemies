"""Procedural effect sheets for the Fulgora fauna (additive, draw_as_glow).
    python3 fl3_fx.py <mod_root>
- v3-fx-slam.png   12 f: the crusher's discharge on the floor: a white-blue
                   shock ring, radial arcs, sparks.
- v3-fx-burst.png  16 f: mimic death: a violet-white flash, a ring and a nest
                   of arcs flickering out.
- v3-fx-zap.png     8 f: skitter bite / skitter death pop.
- v3-fx-ring.png   18 f: wraith death shock ring.
Frames are laid out in one row (or a grid if wide); sizes printed for Lua."""
import math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

mod = sys.argv[1]
gdir = os.path.join(mod, "graphics/fulgora")
SSA = 3  # supersampling


def bolt(rng, a, b, jag, depth=5):
    pts = [a, b]
    for _ in range(depth):
        out = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            dx, dy = q[0] - p[0], q[1] - p[1]
            L = math.hypot(dx, dy) or 1
            off = rng.uniform(-jag, jag) * L
            out += [(mx - dy / L * off, my + dx / L * off), q]
        pts = out
    return pts


def frame(size, draw_fn):
    S = size * SSA
    core = Image.new("L", (S, S), 0)
    halo = Image.new("L", (S, S), 0)
    draw_fn(ImageDraw.Draw(core), ImageDraw.Draw(halo), S)
    core = core.filter(ImageFilter.GaussianBlur(SSA * 0.6)).resize((size, size), Image.LANCZOS)
    halo = halo.filter(ImageFilter.GaussianBlur(SSA * 6)).resize((size, size), Image.LANCZOS)
    c = np.asarray(core, np.float32) / 255
    h = np.asarray(halo, np.float32) / 255
    WB = np.array([0.82, 0.9, 1.0])
    VI = np.array([0.55, 0.25, 1.0])
    rgb = c[..., None] * WB + h[..., None] * VI * 1.2
    a = np.clip(rgb.max(axis=2), 0, 1)
    col = np.clip(rgb / np.maximum(a, 1e-3)[..., None], 0, 1)
    out = np.dstack([col * 255, a * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def sheet(name, frames):
    n = len(frames)
    w, h = frames[0].size
    cols = min(n, 4096 // w)
    rows = math.ceil(n / cols)
    sh = Image.new("RGBA", (cols * w, rows * h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sh.paste(f, ((i % cols) * w, (i // cols) * h))
    sh.save(os.path.join(gdir, name), optimize=True)
    print(name, "size", w, "frames", n, "line_length", cols, "bytes", sh.size[0] * sh.size[1] * 4)


def ring_arcs(size, n, seed, ring_r, ring_w, arcs, arc_len, sparks, flash=0.0, yscale=0.72):
    rng = random.Random(seed)

    def draw(dc, dh, S):
        cx, cy = S / 2, S / 2
        if ring_r > 0:
            r = ring_r * S / 2
            for k, d in ((ring_w, dc), (ring_w * 3, dh)):
                w = max(1, int(k * S))
                d.ellipse((cx - r, cy - r * yscale, cx + r, cy + r * yscale), outline=255, width=w)
        if flash > 0:
            r = flash * S * 0.16
            dh.ellipse((cx - r * 2, cy - r * 2 * yscale, cx + r * 2, cy + r * 2 * yscale), fill=int(255 * min(1, flash)))
            dc.ellipse((cx - r, cy - r * yscale, cx + r, cy + r * yscale), fill=int(255 * min(1, flash)))
        for _ in range(arcs):
            a = rng.uniform(0, 2 * math.pi)
            r0 = rng.uniform(0.0, 0.25) * S / 2
            r1 = r0 + arc_len * S / 2 * rng.uniform(0.6, 1.0)
            p = (cx + math.cos(a) * r0, cy + math.sin(a) * r0 * yscale)
            q = (cx + math.cos(a) * r1, cy + math.sin(a) * r1 * yscale)
            pts = bolt(rng, p, q, 0.22)
            dc.line(pts, fill=255, width=max(1, SSA))
            dh.line(pts, fill=200, width=SSA * 4)
            if rng.random() < 0.4:
                k = rng.randrange(len(pts) // 2, len(pts))
                b = (pts[k][0] + rng.uniform(-1, 1) * S * 0.08, pts[k][1] + rng.uniform(-1, 1) * S * 0.06)
                fork = bolt(rng, pts[k], b, 0.25, 4)
                dc.line(fork, fill=220, width=max(1, SSA - 1))
        for _ in range(sparks):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(0.2, 0.95) * S / 2
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r * yscale
            s = SSA * rng.uniform(1, 2.2)
            dc.ellipse((x - s, y - s, x + s, y + s), fill=255)
    return frame(size, draw)


os.makedirs(gdir, exist_ok=True)
# Slam: 12 frames, 3.5 tiles.
fr = []
for f in range(12):
    t = f / 11
    fr.append(ring_arcs(224, 12, 100 + f, 0.15 + 0.8 * t, 0.012 * (1 - t) + 0.003, int(10 * (1 - t) ** 1.5) + (1 if f < 9 else 0),
                        0.35 + 0.4 * t, int(16 * (1 - t)), flash=max(0.0, 0.6 - t * 2.5)))
sheet("v3-fx-slam.png", fr)
# Burst: 16 frames, 5.5 tiles (half resolution, drawn at scale 1).
fr = []
for f in range(16):
    t = f / 15
    fr.append(ring_arcs(176, 16, 300 + f, 0.1 + 0.85 * t, 0.014 * (1 - t) + 0.002, int(18 * (1 - t) ** 1.2) + 1,
                        0.4 + 0.5 * t, int(30 * (1 - t)), flash=max(0.0, 0.9 - t * 3)))
sheet("v3-fx-burst.png", fr)
# Zap: 8 frames, 1.5 tiles.
fr = []
for f in range(8):
    t = f / 7
    fr.append(ring_arcs(96, 8, 500 + f, 0.0, 0.0, int(5 * (1 - t)) + 1, 0.6 + 0.3 * t, int(8 * (1 - t)), flash=max(0.0, 1 - t * 2.5)))
sheet("v3-fx-zap.png", fr)
# Wraith death ring: 18 frames (matches the rendered implosion), 6 tiles
# (half resolution, scale 1).
fr = []
for f in range(18):
    t = f / 17
    fr.append(ring_arcs(192, 12, 700 + f, 0.08 + 0.9 * t, 0.01 * (1 - t) + 0.002, int(12 * (1 - t)) + 1, 0.3 + 0.55 * t,
                        int(24 * (1 - t)), flash=0.0))
sheet("v3-fx-ring.png", fr)
