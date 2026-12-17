"""Effect textures for the Gleba fauna (white, tinted by the prototypes).
    python3 fxgen.py <out_dir>
ring.png    a shockwave ring with a broken, dusty edge (256 px)
ripple.png  three thin concentric bioluminescent ripples (256 px)
pulse.png   8 frames of a breathing radial glow (128 px each), for warnings"""
import sys, os, math, random
import numpy as np
from PIL import Image

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
N = 256
y, x = np.mgrid[0:N, 0:N].astype(np.float32)
cx = cy = (N - 1) / 2
r = np.hypot(x - cx, y - cy) / (N / 2)
ang = np.arctan2(y - cy, x - cx)
rng = np.random.default_rng(3)
# angular noise: sum of a few sines with random phases
def angnoise(k, amp):
    s = np.zeros_like(ang)
    for f in range(2, k):
        s += np.sin(ang * f + rng.uniform(0, 6.28)) / f
    return s * amp

edge = 0.86 + angnoise(14, 0.05)
ring = np.exp(-((r - edge) / 0.045) ** 2) + 0.35 * np.exp(-((r - edge + 0.08) / 0.09) ** 2) * (r < edge)
breakup = 0.75 + 0.25 * np.sin(ang * 23 + angnoise(9, 2.0))
a = np.clip(ring * breakup, 0, 1)
Image.fromarray(np.dstack([np.full_like(a, 255), np.full_like(a, 255), np.full_like(a, 255), a * 255]).astype(np.uint8), "RGBA").save(os.path.join(out, "ring.png"))

rip = np.zeros_like(r)
for k, (rad, w, s) in enumerate(((0.9, 0.018, 1.0), (0.7, 0.02, 0.7), (0.48, 0.024, 0.45))):
    rip += s * np.exp(-((r - rad - angnoise(8, 0.015)) / w) ** 2)
rip += 0.18 * np.exp(-(r / 0.5) ** 2)
a = np.clip(rip, 0, 1)
Image.fromarray(np.dstack([np.full_like(a, 255)] * 3 + [a * 255]).astype(np.uint8), "RGBA").save(os.path.join(out, "ripple.png"))

M = 128
y, x = np.mgrid[0:M, 0:M].astype(np.float32)
r = np.hypot(x - (M - 1) / 2, y - (M - 1) / 2) / (M / 2)
frames = []
for f in range(8):
    p = 0.5 - 0.5 * math.cos(2 * math.pi * f / 8)
    g = np.exp(-(r / (0.35 + 0.3 * p)) ** 2) * (0.45 + 0.55 * p)
    g += 0.25 * p * np.exp(-((r - 0.55 - 0.3 * p) / 0.06) ** 2)
    frames.append(np.clip(g, 0, 1))
sheet = np.concatenate(frames, axis=1)
Image.fromarray(np.dstack([np.full_like(sheet, 255)] * 3 + [sheet * 255]).astype(np.uint8), "RGBA").save(os.path.join(out, "pulse.png"))
print("fx ok")

# glob.png: 4 frames of a wobbling glowing spit glob (48 px each), white
G = 48
y, x = np.mgrid[0:G, 0:G].astype(np.float32)
frames = []
for f in range(4):
    ph = 2 * math.pi * f / 4
    cx = (G - 1) / 2 + 1.5 * math.cos(ph)
    cy = (G - 1) / 2 + 1.5 * math.sin(ph * 2)
    rx, ry = 9 + 1.5 * math.sin(ph), 9 - 1.5 * math.sin(ph)
    r = np.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
    g = np.clip(1.3 - r, 0, 1) ** 0.8 + 0.35 * np.exp(-(r / 1.8) ** 2)
    frames.append(np.clip(g, 0, 1))
sheet = np.concatenate(frames, axis=1)
Image.fromarray(np.dstack([np.full_like(sheet, 255)] * 3 + [sheet * 255]).astype(np.uint8), "RGBA").save(os.path.join(out, "glob.png"))
print("glob ok")
