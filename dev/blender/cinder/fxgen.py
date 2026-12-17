"""Effect sprites of the Vulcanus fauna (procedural, deterministic).
    python3 fxgen.py <mod_root> [contact_dir]
graphics/cinder/fx-*.png:
  slag-color / slag-glow  cooling slag puddle, 8 frames (hot -> cold), 128 px
  pop                     magma pop: flash, ring of lava droplets, 10 frames, 128 px (additive glow)
  halo                    calm mite's breathing floor glow, 16 frames, 64 px (additive)
  fissure                 the wall glowing where mites break out, 8 frames, 128 px (additive)
  gob                     the emberwing's magma spit, 4 frames, 32 px
  vent                    the ceiling vent's glow and ash fall where emberwings drop, 8 frames, 128 px
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageFilter

MOD = sys.argv[1]
OUT = os.path.join(MOD, "graphics", "v2", "cinder")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

DEEP = np.array([0.45, 0.035, 0.0])
EMBER = np.array([1.0, 0.26, 0.035])
HOT = np.array([1.0, 0.62, 0.16])
WHITE = np.array([1.0, 0.88, 0.55])


def heat_col(h):
    """0..1 heat -> colour (linear-ish, then gamma for sRGB)."""
    h = np.clip(h, 0, 1)[..., None]
    c = np.where(h < 0.4, DEEP + (EMBER - DEEP) * (h / 0.4),
                 np.where(h < 0.75, EMBER + (HOT - EMBER) * ((h - 0.4) / 0.35), HOT + (WHITE - HOT) * ((h - 0.75) / 0.25)))
    return np.clip(c, 0, 1) ** (1 / 2.2)


def value_noise(n, cells, seed):
    r = np.random.default_rng(seed)
    g = r.random((cells + 1, cells + 1))
    x = np.linspace(0, cells, n, endpoint=False)
    xi = x.astype(int)
    xf = x - xi
    xf = xf * xf * (3 - 2 * xf)
    a = g[np.ix_(xi, xi)]
    b = g[np.ix_(xi + 1, xi)]
    c = g[np.ix_(xi, xi + 1)]
    d = g[np.ix_(xi + 1, xi + 1)]
    u = xf[:, None]
    v = xf[None, :]
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v


def fbm(n, seed, base=4, oct=4):
    s = np.zeros((n, n))
    amp = 1.0
    tot = 0
    for o in range(oct):
        s += amp * value_noise(n, base * 2 ** o, seed + o)
        tot += amp
        amp *= 0.5
    return s / tot


def voronoi_edge(n, pts):
    yy, xx = np.mgrid[0:n, 0:n] / n
    d = np.sqrt((xx[..., None] - pts[:, 0]) ** 2 + (yy[..., None] - pts[:, 1]) ** 2)
    d.sort(axis=2)
    return d[..., 1] - d[..., 0]


def rgba(rgb, a):
    im = np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)[..., None] if a.ndim == 2 else a])
    return Image.fromarray((im * 255).astype(np.uint8), "RGBA")


def strip(frames, path, line=None):
    w, h = frames[0].size
    line = line or len(frames)
    rows = (len(frames) + line - 1) // line
    sheet = Image.new("RGBA", (w * line, h * rows), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, ((i % line) * w, (i // line) * h))
    sheet.save(path, optimize=True)
    print(path, sheet.size)
    return sheet


N = 128
yy, xx = np.mgrid[0:N, 0:N]
cx = cy = N / 2
ang = np.arctan2(yy - cy, xx - cx)
rad = np.hypot(xx - cx, yy - cy) / (N / 2)

# ── slag puddle: lobed outline, crust plates, cracks that cool ─────────────
lobes = 1 + 0.16 * np.sin(5 * ang + 1.1) + 0.09 * np.sin(9 * ang + 0.3) + 0.12 * (fbm(N, 3, 3) - 0.5)
inside = np.clip((0.78 * lobes - rad) / 0.06, 0, 1)
pts = rng.random((26, 2)) * 0.8 + 0.1
edge = voronoi_edge(N, pts)
crack = np.clip(1 - edge / 0.03, 0, 1) * inside
grain = fbm(N, 11, 8, 3)
cols, glows = [], []
for f in range(8):
    k = 1 - f / 7.0                                  # 1 hot .. 0 cold
    base = np.dstack([0.05 + 0.04 * grain, 0.042 + 0.03 * grain, 0.04 + 0.03 * grain])
    rim = np.clip((rad - 0.55 * lobes) / 0.2, 0, 1) * inside
    hot = np.clip(crack * (0.4 + 0.6 * k) + (1 - rad) * 0.5 * k * k, 0, 1) * k
    col = base * (1 - hot[..., None]) + heat_col(hot * 0.8) * hot[..., None]
    col = col * (1 - 0.3 * rim[..., None])
    a = inside * (0.92 - 0.1 * rim)
    cols.append(rgba(col, a))
    g = np.clip(hot * 1.3, 0, 1) * inside
    gim = rgba(heat_col(0.35 + 0.6 * hot), g).filter(ImageFilter.GaussianBlur(1.2))
    glows.append(gim)
strip(cols, os.path.join(OUT, "fx-slag-color.png"))
strip(glows, os.path.join(OUT, "fx-slag-glow.png"))

# ── magma pop: flash, an expanding ring of droplets, embers ────────────────
drops = rng.random((40, 4))   # angle, speed, size, lift
frames = []
for f in range(10):
    t = f / 9.0
    img = np.zeros((N, N, 4))
    flash = math.exp(-(t / 0.18) ** 2)
    core = np.clip(1 - rad / (0.25 + 0.4 * t), 0, 1) ** 2 * flash
    ring_r = 0.15 + 0.75 * t ** 0.6
    ring = np.exp(-((rad - ring_r) / (0.05 + 0.05 * t)) ** 2) * (1 - t) ** 1.5 * 0.6
    heat = np.maximum(core, ring)
    for a_, sp, sz, lift in drops:
        a = a_ * 2 * math.pi
        r = (0.2 + 0.75 * sp) * t ** 0.7
        px = cx + math.cos(a) * r * N / 2
        py = cy + math.sin(a) * r * N / 2 * 0.7 - (lift * 40 * t - 30 * t * t)   # thrown up and back down
        s = (1.5 + 3 * sz) * (1 - 0.6 * t)
        dd = np.hypot(xx - px, yy - py)
        heat = np.maximum(heat, np.clip(1 - dd / s, 0, 1) * (1 - 0.7 * t))
    col = heat_col(0.3 + 0.7 * heat)
    frames.append(rgba(col, np.clip(heat * 1.4, 0, 1)).filter(ImageFilter.GaussianBlur(0.6)))
strip(frames, os.path.join(OUT, "fx-pop.png"), 5)

# ── calm halo: a slow breath, 16 frames ────────────────────────────────────
M = 64
my, mx = np.mgrid[0:M, 0:M]
mr = np.hypot(mx - M / 2, (my - M / 2) * 1.15) / (M / 2)
frames = []
for f in range(16):
    b = 0.5 + 0.5 * math.sin(2 * math.pi * f / 16 - math.pi / 2)
    a = np.clip(1 - mr, 0, 1) ** 1.8 * (0.25 + 0.6 * b)
    frames.append(rgba(heat_col(np.full((M, M), 0.32 + 0.12 * b)), a))
strip(frames, os.path.join(OUT, "fx-halo.png"), 8)

# ── fissure: cracks in the wall glow wider and brighter, then burst ────────
frames = []
cr_pts = rng.random((14, 2)) * 0.7 + 0.15
cedge = voronoi_edge(N, cr_pts)
mask = np.clip(1 - rad / 0.85, 0, 1)
fn = fbm(N, 21, 4, 3)
for f in range(8):
    t = f / 7.0
    w = 0.006 + 0.03 * t
    line = np.clip(1 - cedge / w, 0, 1) * mask * np.clip((fn - (0.55 - 0.45 * t)) / 0.1, 0, 1)
    glow = np.clip(1 - rad / (0.3 + 0.5 * t), 0, 1) ** 2 * 0.5 * t
    heat = np.maximum(line, glow)
    frames.append(rgba(heat_col(0.25 + 0.7 * heat), np.clip(heat * 1.3, 0, 1)).filter(ImageFilter.GaussianBlur(0.8)))
strip(frames, os.path.join(OUT, "fx-fissure.png"), 8)

# ── magma gob: a glowing blob with a crust, tumbling ───────────────────────
G = 32
gy, gx = np.mgrid[0:G, 0:G]
frames = []
for f in range(4):
    a = f / 4 * 2 * math.pi
    r = np.hypot(gx - G / 2, gy - G / 2) / (G / 2)
    th = np.arctan2(gy - G / 2, gx - G / 2)
    shape = 0.55 + 0.08 * np.sin(3 * th + a) + 0.05 * np.sin(5 * th - a)
    inside = np.clip((shape - r) / 0.1, 0, 1)
    heat = np.clip(1 - r / shape, 0, 1) ** 0.7
    frames.append(rgba(heat_col(0.4 + 0.6 * heat), inside))
strip(frames, os.path.join(OUT, "fx-gob.png"), 4)

# ── vent: an ember-lit pool of light with falling ash specks ──────────────
frames = []
ash = rng.random((30, 3))
for f in range(8):
    t = f / 8.0
    heat = np.clip(1 - rad / 0.9, 0, 1) ** 2 * (0.5 + 0.15 * math.sin(2 * math.pi * t))
    a = heat * 0.8
    rgb = heat_col(0.3 + 0.3 * heat)
    img = np.dstack([rgb, a])
    for x0, y0, sp in ash:
        py = ((y0 + t * (0.6 + sp)) % 1.0) * N
        px = x0 * N * 0.7 + N * 0.15
        d = np.hypot(xx - px, yy - py)
        speck = np.clip(1 - d / 1.6, 0, 1)
        img[..., 3] = np.maximum(img[..., 3], speck * 0.9)
        img[..., :3] = img[..., :3] * (1 - speck[..., None]) + heat_col(np.full((N, N), 0.7)) * speck[..., None]
    frames.append(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGBA"))
strip(frames, os.path.join(OUT, "fx-vent.png"), 8)
# ── emberwing spit: a molten stream (head, spine, shadow) and ember specks ─
# head: a molten gob (about 0.8 tile) with crust flecks and a short comet
# tail upward (the particle is oriented along its flight)
HN = 96
hy, hx = np.mgrid[0:HN, 0:HN]
frames, shadows = [], []
for f in range(8):
    ph = f / 8 * 2 * math.pi
    cy0 = HN * 0.58
    dx, dy = hx - HN / 2, hy - cy0
    r = np.hypot(dx, dy * 1.05)
    th = np.arctan2(dy, dx)
    rad0 = 25 * (1 + 0.07 * np.sin(3 * th + ph) + 0.05 * np.sin(5 * th - 2 * ph))
    blob = np.clip((rad0 - r) / 3.0, 0, 1)
    tail_w = np.clip(1 - np.abs(dx) / (14 * np.clip((cy0 - hy) / 40.0, 0.05, 1) ** 0.5 + 1e-3), 0, 1)
    tail = tail_w * np.clip((cy0 - hy) / 40.0, 0, 1) * np.clip(1 - (cy0 - hy) / 44.0, 0, 1)
    heat = np.clip(1 - r / rad0, 0, 1) ** 0.6
    grain = value_noise(HN, 12, 300 + f)
    crust = (grain > 0.62) * np.clip((r / rad0 - 0.45) / 0.4, 0, 1)
    col = heat_col(0.28 + 0.62 * heat)
    col = col * (1 - 0.75 * crust[..., None]) + np.array([0.08, 0.03, 0.02]) * 0.75 * crust[..., None]
    a = np.maximum(blob, tail * 0.85)
    tcol = heat_col(np.full((HN, HN), 0.55))
    rgb = np.where(blob[..., None] > 0.01, col, tcol)
    frames.append(rgba(rgb, a).filter(ImageFilter.GaussianBlur(0.7)))
    sh = np.clip((22 - np.hypot(dx, dy * 1.6)) / 8.0, 0, 1) * 0.7
    shadows.append(rgba(np.zeros((HN, HN, 3)), sh).filter(ImageFilter.GaussianBlur(3)))
strip(frames, os.path.join(OUT, "fx-stream-head.png"), 8)
strip(shadows, os.path.join(OUT, "fx-stream-shadow.png"), 8)
# spine: the glowing ribbon between the stream's particles
TW, TH = 128, 32
ty, tx = np.mgrid[0:TH, 0:TW]
frames = []
for f in range(8):
    n = value_noise(TW, 16, 400 + f)[:TH, :]
    core = np.clip(1 - np.abs(ty - TH / 2) / (TH * 0.28), 0, 1) ** 1.5
    a = np.clip(core * (0.75 + 0.5 * n), 0, 1)
    frames.append(rgba(heat_col(0.3 + 0.5 * core * n), a).filter(ImageFilter.GaussianBlur(0.8)))
strip(frames, os.path.join(OUT, "fx-stream-tail.png"), 8)
# ember speck for the trail
E = 32
ey, ex = np.mgrid[0:E, 0:E]
er = np.hypot(ex - E / 2, ey - E / 2) / (E / 2)
a = np.clip(1 - er, 0, 1) ** 2
rgba(heat_col(0.5 + 0.5 * np.clip(1 - er * 1.5, 0, 1)), a).save(os.path.join(OUT, "fx-ember.png"))
# ── round 7: heat haze for the mad (aggressive) twins ──────────────────────
# A faint warm shimmer ring with wavy heat lines and rising ember specks,
# pulsing twice per run cycle. Same frames for every direction (a layer of
# the 16-direction run animation): fx-haze-<frames>.png, 16 rows x frames.
def haze_sheet(nf, path, seed):
    Z = 48
    zy, zx = np.mgrid[0:Z, 0:Z]
    zr = np.hypot(zx - Z / 2, (zy - Z / 2) * 1.2) / (Z / 2)
    za = np.arctan2(zy - Z / 2, zx - Z / 2)
    r = np.random.default_rng(seed)
    specks = r.random((9, 3))
    frames = []
    for f in range(nf):
        t = f / nf
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 2 * t)        # two pulses per cycle
        wav = 0.5 + 0.5 * np.sin(9 * za + 2 * math.pi * 2 * t + 6 * zr)
        ring = np.exp(-((zr - (0.55 + 0.08 * pulse)) / 0.18) ** 2) * (0.25 + 0.35 * wav)
        a = ring * (0.35 + 0.35 * pulse) + np.clip(1 - zr, 0, 1) ** 2 * 0.12 * pulse
        img = np.dstack([heat_col(np.full((Z, Z), 0.45 + 0.2 * pulse)), np.clip(a, 0, 1)])
        for x0, y0, sp in specks:
            life = (t * (1 + sp) + y0) % 1.0
            px = Z * (0.25 + 0.5 * x0) + 2 * math.sin(2 * math.pi * (life + x0))
            py = Z * (0.75 - 0.6 * life)
            d = np.hypot(zx - px, zy - py)
            sk = np.clip(1 - d / 1.4, 0, 1) * (1 - life)
            img[..., 3] = np.maximum(img[..., 3], sk)
            img[..., :3] = img[..., :3] * (1 - sk[..., None]) + heat_col(np.full((Z, Z), 0.8)) * sk[..., None]
        frames.append(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(0.4)))
    sheet = Image.new("RGBA", (Z * nf, Z * 16), (0, 0, 0, 0))
    for d in range(16):
        for f, im in enumerate(frames):
            sheet.paste(im, (f * Z, d * Z))
    sheet.save(path, optimize=True)
    print(path, sheet.size)


haze_sheet(6, os.path.join(OUT, "fx-haze-6.png"), 51)
haze_sheet(8, os.path.join(OUT, "fx-haze-8.png"), 52)
print("FX_DONE")
