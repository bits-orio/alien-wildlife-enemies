"""Effect textures for the Aquilo fauna (white, tinted by the prototypes).
    python3 fxgen.py <out_dir> [preview.png]
ring.png       frost shockwave: a ring with ice needles bristling outward (256)
rime.png       4 frost-patch variants (256 each, one row): dendritic hoarfrost
glitter.png    8 frames of twinkling four-point sparkles (64 each)
snow.png       16-frame loop of snowflakes circling (256 each, 4x4)
mist.png       16-frame loop of swirling frost mist (256 each, 4x4)
pulse.png      8 frames of a breathing radial glow (128 each)
cracks.png     glowing cracks branching out of a point (256), the hulk's warning
frostlock.png  a crust of rime and needles to lay over a frozen machine (128)
shadow.png     a soft round shadow (128), the harrier's descent
column.png     8 frames of glitter falling in a column (128 x 256 each)"""
import sys, os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(7)
R = random.Random(7)


def save(a, name):
    a = np.clip(a, 0, 1)
    im = np.dstack([np.full_like(a, 255)] * 3 + [a * 255]).astype(np.uint8)
    Image.fromarray(im, "RGBA").save(os.path.join(out, name), optimize=True)
    return a


def polar(N):
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    c = (N - 1) / 2
    return np.hypot(x - c, y - c) / (N / 2), np.arctan2(y - c, x - c)


def angnoise(ang, k, amp, seed):
    g = np.random.default_rng(seed)
    s = np.zeros_like(ang)
    for f in range(2, k):
        s += np.sin(ang * f + g.uniform(0, 6.28)) / f
    return s * amp


def blur(a, r):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(r))
    return np.asarray(im).astype(np.float32) / 255


def lines_layer(N, segs, width=1.0, ss=4):
    """Antialiased line drawing: segs = [((x0, y0), (x1, y1), w, v)] in pixel units."""
    im = Image.new("L", (N * ss, N * ss), 0)
    d = ImageDraw.Draw(im)
    for (x0, y0), (x1, y1), w, v in segs:
        d.line([(x0 * ss, y0 * ss), (x1 * ss, y1 * ss)], fill=int(255 * v), width=max(1, int(w * ss * width)))
    return np.asarray(im.resize((N, N), Image.LANCZOS)).astype(np.float32) / 255


# ── ring ───────────────────────────────────────────────────────────────────
N = 256
r, ang = polar(N)
edge = 0.78 + angnoise(ang, 12, 0.03, 1)
ring = np.exp(-((r - edge) / 0.035) ** 2) + 0.4 * np.exp(-((r - edge + 0.07) / 0.08) ** 2) * (r < edge)
segs = []
for k in range(90):
    a = R.uniform(0, 2 * math.pi)
    r0 = 0.74 + R.uniform(-0.02, 0.03)
    ln = R.uniform(0.06, 0.2)
    c = (N - 1) / 2
    segs.append(((c + math.cos(a) * r0 * N / 2, c + math.sin(a) * r0 * N / 2),
                 (c + math.cos(a) * (r0 + ln) * N / 2, c + math.sin(a) * (r0 + ln) * N / 2), R.uniform(1.0, 2.2), R.uniform(0.5, 1.0)))
needles = lines_layer(N, segs)
a = np.clip(ring * (0.8 + 0.2 * np.sin(ang * 31)) + needles * 0.9, 0, 1) * (r < 0.99)
save(a, "ring.png")


# ── rime: dendritic hoarfrost patches ──────────────────────────────────────
def frost_patch(seed):
    g = random.Random(seed)
    N = 256
    segs = []
    c = (N - 1) / 2

    def branch(x, y, a, ln, w, depth):
        if depth == 0 or ln < 3:
            return
        x1, y1 = x + math.cos(a) * ln, y + math.sin(a) * ln * 0.72   # ground-projected
        segs.append(((x, y), (x1, y1), w, 0.55 + 0.45 * (depth / 5)))
        n = 3
        for k in range(1, n + 1):
            t = k / (n + 1)
            bx, by = x + (x1 - x) * t, y + (y1 - y) * t
            for s in (-1, 1):
                if g.random() < 0.8:
                    branch(bx, by, a + s * g.uniform(0.6, 1.0), ln * g.uniform(0.25, 0.45), w * 0.6, depth - 1)
        branch(x1, y1, a + g.uniform(-0.3, 0.3), ln * 0.55, w * 0.75, depth - 1)

    for k in range(g.randint(6, 9)):
        a = k / 7 * 2 * math.pi + g.uniform(-0.3, 0.3)
        branch(c + g.uniform(-8, 8), c + g.uniform(-6, 6), a, g.uniform(40, 62), 2.6, 4)
    feather = lines_layer(N, segs)
    r, ang = polar(N)
    ry = np.hypot((np.mgrid[0:N, 0:N][1] - c) / (N / 2), (np.mgrid[0:N, 0:N][0] - c) / (N / 2) / 0.72)
    blot = np.exp(-(ry / (0.5 + angnoise(np.arctan2(*np.mgrid[0:N, 0:N] - c), 9, 0.1, seed))) ** 4)
    speck = (np.asarray(np.random.default_rng(seed).random((N, N))) > 0.985).astype(np.float32)
    a = 0.32 * blot + 0.85 * feather + 0.5 * blur(speck, 0.6) * blot
    return np.clip(a * np.clip(1.4 - ry, 0, 1), 0, 1)


rime = np.concatenate([frost_patch(s) for s in (11, 12, 13, 14)], axis=1)
save(rime, "rime.png")


# ── glitter ────────────────────────────────────────────────────────────────
def star(N, cx, cy, size, k):
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    dx, dy = np.abs(x - cx), np.abs(y - cy)
    core = np.exp(-(dx ** 2 + dy ** 2) / (2 * (size * 0.25) ** 2))
    rays = np.exp(-dx / (size * 0.08 + 0.4)) * np.exp(-dy / (size * 0.9)) + np.exp(-dy / (size * 0.08 + 0.4)) * np.exp(-dx / (size * 0.9))
    return k * np.clip(core + 0.7 * rays, 0, 1)


M = 64
stars = [(R.uniform(10, 54), R.uniform(10, 54), R.uniform(5, 12), R.uniform(0, 1)) for _ in range(5)]
frames = []
for f in range(8):
    a = np.zeros((M, M), np.float32)
    for cx, cy, s, ph in stars:
        k = max(0.0, math.sin(2 * math.pi * (f / 8 + ph))) ** 2
        a += star(M, cx, cy, s * (0.6 + 0.4 * k), k)
    frames.append(np.clip(a, 0, 1))
save(np.concatenate(frames, axis=1), "glitter.png")


# ── snow and mist loops (4 x 4 sheets of 256) ──────────────────────────────
def sheet(frames, cols=4):
    rows = [np.concatenate(frames[i:i + cols], axis=1) for i in range(0, len(frames), cols)]
    return np.concatenate(rows, axis=0)


N = 256
flakes = [(R.uniform(0.25, 0.95), R.uniform(0, 2 * math.pi), R.choice((1, 1, 2)) * R.choice((-1, 1)) if False else 1,
           R.uniform(0.0, 1.4), R.uniform(0.8, 2.6), R.uniform(0, 1)) for _ in range(70)]
snow = []
for f in range(16):
    t = f / 16
    im = Image.new("L", (N * 2, N * 2), 0)
    d = ImageDraw.Draw(im)
    for rad, a0, k, h, size, ph in flakes:
        a = a0 + 2 * math.pi * t * k
        x = N + math.cos(a) * rad * N * 0.92
        z = h + 0.25 * math.sin(2 * math.pi * (t + ph))              # height above the floor
        y = N + math.sin(a) * rad * N * 0.92 * 0.72 - z * N * 0.45
        depth = 0.55 + 0.45 * (math.sin(a) + 1) / 2                  # nearer flakes brighter
        tw = 0.6 + 0.4 * math.sin(2 * math.pi * (2 * t + ph)) ** 2
        s = size * 2
        d.ellipse([x - s, y - s, x + s, y + s], fill=int(255 * depth * tw))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.6)).resize((N, N), Image.LANCZOS)).astype(np.float32) / 255
    snow.append(np.clip(a * 1.6, 0, 1))
save(sheet(snow), "snow.png")


def fbm2(N, seed, scale):
    g = np.random.default_rng(seed)
    acc = np.zeros((N, N), np.float32)
    amp = 1.0
    for o in range(5):
        n = max(2, int(scale * 2 ** o))
        base = g.random((n, n)).astype(np.float32)
        im = Image.fromarray((base * 255).astype(np.uint8), "L").resize((N, N), Image.BICUBIC)
        acc += amp * (np.asarray(im).astype(np.float32) / 255)
        amp *= 0.5
    return acc / 1.94


base = fbm2(512, 5, 3)
mist = []
r, ang = polar(N)
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
c = (N - 1) / 2
for f in range(16):
    t = f / 16
    out_a = np.zeros((N, N), np.float32)
    for w, tt in ((1 - t, t), (t, t - 1)):
        th = 2.6 * tt
        # swirl: rotate faster near the centre; ground-projected ellipse
        rr = np.hypot(xx - c, (yy - c) / 0.72) / (N / 2)
        aa = np.arctan2((yy - c) / 0.72, xx - c) + th * (1.2 - rr)
        sx = (128 + np.cos(aa) * rr * 200).astype(np.int32) % 512
        sy = (128 + np.sin(aa) * rr * 200).astype(np.int32) % 512
        out_a += w * base[sy, sx]
    ring_m = np.exp(-((r - 0.5) / 0.32) ** 2)
    a = np.clip((out_a - 0.38) * 2.2, 0, 1) * ring_m * np.clip(1.0 - r, 0, 1) * 1.4
    mist.append(np.clip(blur(a, 2.0), 0, 1))
save(sheet(mist), "mist.png")

# ── pulse ──────────────────────────────────────────────────────────────────
M = 128
r, _ = polar(M)
frames = []
for f in range(8):
    p = 0.5 - 0.5 * math.cos(2 * math.pi * f / 8)
    g = np.exp(-(r / (0.35 + 0.3 * p)) ** 2) * (0.45 + 0.55 * p)
    g += 0.25 * p * np.exp(-((r - 0.55 - 0.3 * p) / 0.06) ** 2)
    frames.append(np.clip(g, 0, 1))
save(np.concatenate(frames, axis=1), "pulse.png")

# ── cracks ─────────────────────────────────────────────────────────────────
N = 256
segs = []
c = (N - 1) / 2


def crack(x, y, a, ln, w, depth):
    if depth == 0:
        return
    pts = [(x, y)]
    for k in range(6):
        a += R.uniform(-0.5, 0.5)
        x, y = x + math.cos(a) * ln / 6, y + math.sin(a) * ln / 6
        pts.append((x, y))
    for p0, p1 in zip(pts, pts[1:]):
        segs.append((p0, p1, w, 1.0))
    for k in range(2):
        if R.random() < 0.7:
            px, py = pts[R.randint(2, 5)]
            crack(px, py, a + R.choice((-1, 1)) * R.uniform(0.5, 1.1), ln * 0.55, w * 0.6, depth - 1)


for k in range(7):
    crack(c, c, k / 7 * 2 * math.pi + R.uniform(-0.3, 0.3), R.uniform(70, 110), 3.0, 3)
lines = lines_layer(N, segs)
r, _ = polar(N)
a = np.clip(lines + 0.6 * blur(lines, 3) + 0.5 * np.exp(-(r / 0.18) ** 2), 0, 1)
save(a, "cracks.png")

# ── frost lock overlay ─────────────────────────────────────────────────────
M = 128
r, ang = polar(M)
n = fbm2(M, 21, 4)
crust = np.clip((n - 0.42) * 3.0, 0, 1) * np.clip(1.1 - r ** 3, 0, 1)
segs = []
for k in range(26):
    a = R.uniform(0, 2 * math.pi)
    r0 = R.uniform(0.2, 0.85)
    x, y = M / 2 + math.cos(a) * r0 * M / 2, M / 2 + math.sin(a) * r0 * M / 2
    b = R.uniform(0, 2 * math.pi)
    ln = R.uniform(4, 12)
    segs.append(((x, y), (x + math.cos(b) * ln, y + math.sin(b) * ln), R.uniform(0.8, 1.6), 1.0))
a = np.clip(0.75 * crust + 0.9 * lines_layer(M, segs) * np.clip(1.1 - r, 0, 1), 0, 1)
save(a, "frostlock.png")

# ── shadow and glitter column ──────────────────────────────────────────────
r, _ = polar(128)
save(np.exp(-(r / 0.55) ** 4) * 0.85, "shadow.png")
W, H = 128, 256
cols = []
parts = [(R.uniform(20, 108), R.uniform(0, 1), R.uniform(1.0, 2.5), R.uniform(0.4, 1.0)) for _ in range(40)]
for f in range(8):
    t = f / 8
    im = Image.new("L", (W * 2, H * 2), 0)
    d = ImageDraw.Draw(im)
    for x, y0, s, v in parts:
        y = ((y0 + t) % 1.0) * H
        fade = math.sin(math.pi * y / H)
        tw = 0.5 + 0.5 * math.sin(2 * math.pi * (3 * t + y0)) ** 2
        d.ellipse([2 * x - 2 * s, 2 * y - 2 * s, 2 * x + 2 * s, 2 * y + 2 * s], fill=int(255 * v * fade * tw))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)).resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    cols.append(np.clip(a * 1.8, 0, 1))
save(np.concatenate(cols, axis=1), "column.png")

if len(sys.argv) > 2:
    # preview: every texture on a dark ground
    names = ["ring.png", "rime.png", "glitter.png", "snow.png", "mist.png", "pulse.png", "cracks.png", "frostlock.png", "shadow.png", "column.png"]
    ims = []
    for nm in names:
        im = Image.open(os.path.join(out, nm))
        if im.size[0] > 1024 or im.size[1] > 512:
            im = im.resize((im.size[0] // 2, im.size[1] // 2))
        bg = Image.new("RGBA", im.size, (40, 52, 70, 255))
        bg.alpha_composite(im)
        ims.append(bg)
    Wt = max(i.size[0] for i in ims)
    Ht = sum(i.size[1] for i in ims)
    sheet_im = Image.new("RGB", (Wt, Ht), (20, 20, 20))
    y = 0
    for i in ims:
        sheet_im.paste(i.convert("RGB"), (0, y))
        y += i.size[1]
    sheet_im.save(sys.argv[2])
print("fx ok")
