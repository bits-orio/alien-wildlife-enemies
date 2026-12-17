"""Round 7 anger cue: sparks crackling over the plates (additive glow).
    python3 fl3_crackle.py <mod_root>
- v3-fx-crackle.png  8 frames, 96x96, one row: short jagged sparks and pops
  scattered over an elliptical body area, a different set each frame. The mad
  twins draw it as an extra layer over their run and attack animations (the
  same row for every direction: the sparks are not directional)."""
import math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

mod = sys.argv[1]
gdir = os.path.join(mod, "graphics/fulgora")
SS = 3
WB = np.array([0.86, 0.92, 1.0])
VI = np.array([0.55, 0.3, 1.0])
rng = random.Random(21)


def bolt(a, b, jag, depth=4):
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


W = 96
frames = []
for f in range(8):
    S = W * SS
    core = Image.new("L", (S, S), 0)
    halo = Image.new("L", (S, S), 0)
    dc, dh = ImageDraw.Draw(core), ImageDraw.Draw(halo)
    for _ in range(rng.randint(3, 5)):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.15, 0.42)
        cx, cy = S / 2 + math.cos(a) * r * S, S / 2 + math.sin(a) * r * S * 0.75
        ang = rng.uniform(0, 2 * math.pi)
        ln = rng.uniform(0.06, 0.14) * S
        pts = bolt((cx, cy), (cx + math.cos(ang) * ln, cy + math.sin(ang) * ln), 0.35)
        dc.line(pts, fill=255, width=SS * 2)
        dh.line(pts, fill=200, width=SS * 6)
        if rng.random() < 0.6:
            rr = SS * 2.5
            dc.ellipse((pts[-1][0] - rr, pts[-1][1] - rr, pts[-1][0] + rr, pts[-1][1] + rr), fill=255)
    core = core.filter(ImageFilter.GaussianBlur(SS * 0.5)).resize((W, W), Image.LANCZOS)
    halo = halo.filter(ImageFilter.GaussianBlur(SS * 3)).resize((W, W), Image.LANCZOS)
    c = np.asarray(core, np.float32) / 255
    h = np.asarray(halo, np.float32) / 255
    rgb = c[..., None] * WB + h[..., None] * VI * 1.2
    al = np.clip(rgb.max(axis=2), 0, 1)
    col = np.clip(rgb / np.maximum(al, 1e-3)[..., None], 0, 1)
    frames.append(Image.fromarray(np.dstack([col * 255, al * 255]).astype(np.uint8), "RGBA"))
sheet = Image.new("RGBA", (W * 8, W), (0, 0, 0, 0))
for i, fr in enumerate(frames):
    sheet.paste(fr, (i * W, 0))
sheet.save(os.path.join(gdir, "v3-fx-crackle.png"), optimize=True)
print("v3-fx-crackle.png", W, "x8 bytes", sheet.size[0] * sheet.size[1] * 4)
