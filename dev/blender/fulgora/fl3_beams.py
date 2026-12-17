"""Arc Wraith strike, drain and impact sprites (additive glow unless noted).
    python3 fl3_beams.py <mod_root>
- v3-beam-bolt-body.png    8 f, 128x64: a thick jagged white-blue bolt with a
                           violet halo; ends on the centre line so segments join.
- v3-beam-bolt-end.png     8 f, 64x64: the flare where a bolt starts or lands.
- v3-beam-tether-body.png 16 f, 64x32: a thin violet thread with two energy
                           motes moving +x (from the drained machine to the
                           wraith) 4 px a frame, so it loops seamlessly.
- v3-beam-tether-end.png   8 f, 48x48: a soft pulsing glow at either end.
- v3-fx-impact.png        10 f, 96x96: flash and flying sparks at a struck entity.
- v3-fx-scorch.png        10 f, 96x96: NOT additive: a dark scorch blot that
                           fades (drawn under the flash).
- v3-fx-discharge.png     10 f, 128x128: the burst at the wraith's heart as
                           it strikes (short bolts radiating, a flash, a ring)."""
import math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

mod = sys.argv[1]
gdir = os.path.join(mod, "graphics/fulgora")
SS = 3
WB = np.array([0.85, 0.92, 1.0])
VI = np.array([0.5, 0.28, 1.0])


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


def compose(w, h, draw, halo_blur=6.0, halo_k=1.2, core_col=WB, halo_col=VI):
    W, H = w * SS, h * SS
    core = Image.new("L", (W, H), 0)
    halo = Image.new("L", (W, H), 0)
    draw(ImageDraw.Draw(core), ImageDraw.Draw(halo), W, H)
    core = core.filter(ImageFilter.GaussianBlur(SS * 0.5)).resize((w, h), Image.LANCZOS)
    halo = halo.filter(ImageFilter.GaussianBlur(SS * halo_blur)).resize((w, h), Image.LANCZOS)
    c = np.asarray(core, np.float32) / 255
    hh = np.asarray(halo, np.float32) / 255
    rgb = c[..., None] * core_col + hh[..., None] * halo_col * halo_k
    a = np.clip(rgb.max(axis=2), 0, 1)
    col = np.clip(rgb / np.maximum(a, 1e-3)[..., None], 0, 1)
    return Image.fromarray(np.dstack([col * 255, a * 255]).astype(np.uint8), "RGBA")


def sheet(name, frames):
    w, h = frames[0].size
    sh = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sh.paste(f, (i * w, 0))
    sh.save(os.path.join(gdir, name), optimize=True)
    print(name, w, h, len(frames), "bytes", sh.size[0] * sh.size[1] * 4)


os.makedirs(gdir, exist_ok=True)
rng = random.Random(9)

# Bolt body: thick core, branches, halo.
fr = []
for f in range(8):
    def draw(dc, dh, W, H):
        pts = bolt(rng, (0, H / 2), (W, H / 2), 0.16, 6)
        pts = [(x, max(H * 0.15, min(H * 0.85, y))) for x, y in pts]
        pts[0], pts[-1] = (0, H / 2), (W, H / 2)
        dh.line(pts, fill=255, width=SS * 10)
        dc.line(pts, fill=255, width=SS * 3)
        for _ in range(2):
            k = rng.randrange(8, len(pts) - 8)
            q = (pts[k][0] + rng.uniform(10, 30) * SS, pts[k][1] + rng.uniform(-14, 14) * SS)
            br = bolt(rng, pts[k], q, 0.3, 4)
            dc.line(br, fill=220, width=SS * 2)
            dh.line(br, fill=160, width=SS * 6)
    fr.append(compose(128, 64, draw, 5.0, 1.3))
sheet("v3-beam-bolt-body.png", fr)

# Bolt ends: a spiky flare.
fr = []
for f in range(8):
    def draw(dc, dh, W, H):
        cx, cy = W / 2, H / 2
        r = W * (0.14 + 0.04 * math.sin(f))
        dh.ellipse((cx - r * 1.8, cy - r * 1.8, cx + r * 1.8, cy + r * 1.8), fill=230)
        dc.ellipse((cx - r * 0.6, cy - r * 0.6, cx + r * 0.6, cy + r * 0.6), fill=255)
        for _ in range(5):
            a = rng.uniform(0, 2 * math.pi)
            q = (cx + math.cos(a) * W * 0.42, cy + math.sin(a) * H * 0.42)
            dc.line(bolt(rng, (cx, cy), q, 0.3, 3), fill=230, width=SS * 2)
    fr.append(compose(64, 64, draw, 4.0, 1.2))
sheet("v3-beam-bolt-end.png", fr)

# Tether body: a thread with motes flowing +x.
fr = []
for f in range(16):
    def draw(dc, dh, W, H):
        cy = H / 2
        dh.line([(0, cy), (W, cy)], fill=110, width=SS * 4)
        dc.line([(0, cy), (W, cy)], fill=70, width=SS * 1)
        for k in range(2):
            x = ((f * 4 + k * 32) % 64) * SS
            for tail in range(5):
                xx = (x - tail * 3 * SS) % W
                r = SS * (3.2 - tail * 0.5)
                v = int(255 * (1 - tail * 0.18))
                dc.ellipse((xx - r, cy - r, xx + r, cy + r), fill=v)
                dh.ellipse((xx - r * 2.4, cy - r * 2.4, xx + r * 2.4, cy + r * 2.4), fill=v)
    fr.append(compose(64, 32, draw, 2.5, 1.4, core_col=np.array([0.9, 0.85, 1.0]), halo_col=np.array([0.55, 0.3, 1.0])))
sheet("v3-beam-tether-body.png", fr)

# Tether ends: a soft pulsing glow.
fr = []
for f in range(8):
    def draw(dc, dh, W, H):
        cx, cy = W / 2, H / 2
        r = W * (0.18 + 0.06 * math.sin(2 * math.pi * f / 8))
        dh.ellipse((cx - r * 1.6, cy - r * 1.6, cx + r * 1.6, cy + r * 1.6), fill=200)
        dc.ellipse((cx - r * 0.4, cy - r * 0.4, cx + r * 0.4, cy + r * 0.4), fill=220)
    fr.append(compose(48, 48, draw, 3.0, 1.2, core_col=np.array([0.9, 0.85, 1.0]), halo_col=np.array([0.55, 0.3, 1.0])))
sheet("v3-beam-tether-end.png", fr)

# Impact: flash and sparks flying out and falling.
sparks = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.5, 1.0)) for _ in range(12)]
fr = []
for f in range(10):
    t = f / 9

    def draw(dc, dh, W, H):
        cx, cy = W / 2, H * 0.55
        fl = max(0.0, 1 - t * 2.2)
        if fl > 0:
            r = W * 0.22 * (0.6 + fl)
            dh.ellipse((cx - r, cy - r * 0.75, cx + r, cy + r * 0.75), fill=int(255 * fl))
            dc.ellipse((cx - r * 0.4, cy - r * 0.3, cx + r * 0.4, cy + r * 0.3), fill=int(255 * fl))
        for a, sp in sparks:
            d = W * 0.45 * sp * (t ** 0.6)
            x = cx + math.cos(a) * d
            y = cy + math.sin(a) * d * 0.7 + H * 0.25 * t * t
            x0 = cx + math.cos(a) * d * 0.7
            y0 = cy + math.sin(a) * d * 0.7 * 0.7 + H * 0.25 * (t * 0.85) ** 2
            v = int(255 * max(0.0, 1 - t))
            dc.line([(x0, y0), (x, y)], fill=v, width=SS * 2)
            dh.line([(x0, y0), (x, y)], fill=v // 2, width=SS * 5)
    fr.append(compose(96, 96, draw, 3.0, 1.0, core_col=np.array([1.0, 0.95, 0.85]), halo_col=np.array([0.7, 0.5, 1.0])))
sheet("v3-fx-impact.png", fr)

# Scorch: a dark blot (normal blend), strongest just after the flash.
fr = []
for f in range(10):
    t = f / 9
    W = 96
    y, x = np.mgrid[0:W, 0:W]
    d = np.hypot((x - W / 2) / (W * 0.3), (y - W * 0.55) / (W * 0.21))
    nz = np.asarray(Image.effect_noise((W, W), 64).filter(ImageFilter.GaussianBlur(2)), np.float32) / 255
    a = np.clip(1 - d, 0, 1) ** 0.8 * (0.6 + 0.6 * nz) * min(1.0, t * 4) * max(0.0, 1 - t) * 0.75
    arr = np.zeros((W, W, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = 26, 18, 16
    arr[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    fr.append(Image.fromarray(arr, "RGBA"))
sheet("v3-fx-scorch.png", fr)

# Discharge at the heart: short radiating bolts, flash, ring.
fr = []
for f in range(10):
    t = f / 9

    def draw(dc, dh, W, H):
        cx, cy = W / 2, H / 2
        fl = max(0.0, 1 - t * 2.5)
        if fl > 0:
            r = W * 0.18 * (0.5 + fl)
            dh.ellipse((cx - r * 1.5, cy - r * 1.5, cx + r * 1.5, cy + r * 1.5), fill=int(255 * fl))
            dc.ellipse((cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5), fill=int(255 * fl))
        rr = W * (0.12 + 0.36 * t)
        v = int(255 * max(0.0, 1 - t))
        dh.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=v, width=SS * 3)
        n = int(8 * (1 - t)) + 1
        for _ in range(n):
            a = rng.uniform(0, 2 * math.pi)
            q = (cx + math.cos(a) * W * (0.2 + 0.25 * t), cy + math.sin(a) * H * (0.2 + 0.25 * t))
            p = (cx + math.cos(a) * W * 0.06, cy + math.sin(a) * H * 0.06)
            b = bolt(rng, p, q, 0.3, 3)
            dc.line(b, fill=v, width=SS * 2)
            dh.line(b, fill=v // 2, width=SS * 6)
    fr.append(compose(128, 128, draw, 4.0, 1.2))
sheet("v3-fx-discharge.png", fr)
