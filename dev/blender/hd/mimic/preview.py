"""Quick contact sheet of raw mimic frames at sheet density (128 px/tile),
on a Fulgora-like floor, with the shadow pass composited under the colour.
    python3 preview.py <raw_dir> <prefix> <out.png> [scale] [glow_key]
prefix e.g. mimic_look; scale 1 = 128 px per tile (zoom 4), 0.5 = zoom 2,
0.25 = zoom 1. Raw frames are scaled uniformly (no vertical stretch)."""
import glob, json, os, re, sys
import numpy as np
from PIL import Image

raw, prefix, out = sys.argv[1], sys.argv[2], sys.argv[3]
k = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
gk = sys.argv[5] if len(sys.argv) > 5 else None
FLOOR = (112, 66, 52)
cam = json.load(open(os.path.join(raw, "mimic_camera.json")))
ss = cam.get("ss", 2.0)
frames = sorted(glob.glob(os.path.join(raw, prefix + "_color_*.png")))
cells = []
for f in frames:
    im = Image.open(f).convert("RGBA")
    W, H = round(im.size[0] / ss * k), round(im.size[1] / ss * k)
    bg = Image.new("RGBA", im.size, FLOOR + (255,))
    sp = f.replace("_color_", "_shadow_")
    if os.path.exists(sp):
        a = np.asarray(Image.open(sp).convert("RGBA"))[..., 3].astype(np.float32) * 0.6
        sh = np.zeros(a.shape + (4,), np.uint8)
        sh[..., 3] = a.astype(np.uint8)
        bg.alpha_composite(Image.fromarray(sh, "RGBA"))
    bg.alpha_composite(im)
    if gk:
        gp = f.replace("_color_", "_%s_" % gk)
        if os.path.exists(gp):
            g = np.asarray(Image.open(gp).convert("RGB")).astype(np.float32)
            b = np.asarray(bg).astype(np.float32)
            b[..., :3] = np.clip(b[..., :3] + g * 0.8, 0, 255)
            bg = Image.fromarray(b.astype(np.uint8), "RGBA")
    cells.append(bg.resize((W, H), Image.LANCZOS))
# crop all to the union of non-floor content
arr = [np.asarray(c.convert("RGB")).astype(int) for c in cells]
box = None
for a in arr:
    m = np.abs(a - np.array(FLOOR)).sum(axis=2) > 12
    ys, xs = np.nonzero(m)
    if len(xs):
        b = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
pad = 6
box = (max(0, box[0] - pad), max(0, box[1] - pad), min(cells[0].size[0], box[2] + pad), min(cells[0].size[1], box[3] + pad))
cells = [c.crop(box) for c in cells]
n = len(cells)
cols = min(n, int(os.environ.get("COLS", "5")))
rows = (n + cols - 1) // cols
cw, ch = cells[0].size
sheet = Image.new("RGB", (cw * cols, ch * rows), FLOOR)
for i, c in enumerate(cells):
    sheet.paste(c.convert("RGB"), ((i % cols) * cw, (i // cols) * ch))
sheet.save(out)
print(out, sheet.size, "cell", cw, ch)
