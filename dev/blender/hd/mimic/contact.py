"""16-direction contact sheet, old (v3) against new (HD), as drawn in game.
    python3 contact.py <raw_root_with_sheets.json> <out.png> [zoom]
Row 1: old mimic run frame 0 for every direction; row 2: new, calm glow.
Both at the same on-screen density (zoom 2 = 64 px per tile), on Fulgora
sand, shadows under, ALT-free (sprites only)."""
import json, os, re, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.abspath(os.path.join(HERE, "../../../.."))
raw, out = sys.argv[1], sys.argv[2]
zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
D = 32 * zoom
SH = json.load(open(os.path.join(raw, "sheets.json")))
SAND = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/terrain/fulgoran-sand.png")


def frame_new(kind, d, f=0):
    e = SH["run"][kind]
    idx = d * e["frame_count"] + f
    per = e["line_length"] * e["lines_per_file"]
    fi, r, c = idx // per, (idx % per) // e["line_length"], idx % e["line_length"]
    im = Image.open(os.path.join(MOD, "graphics/hd/mimic", e["files"][fi])).convert("RGBA")
    im = im.crop((c * e["width"], r * e["height"], (c + 1) * e["width"], (r + 1) * e["height"]))
    k = e["scale"] * zoom
    return im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS), [v * D for v in e["shift"]]


def frame_old(kind, d):
    t = open(os.path.join(MOD, "prototypes/fulgora_sprites.lua")).read()
    blk = t[t.index("mimic_run = {"):]
    blk = blk[blk.index(kind + " = {"):]
    g = lambda k: float(re.search(k + r"\s*=\s*([-\d.]+)", blk).group(1))
    w, h, sc = int(g("width")), int(g("height")), g("scale")
    sh = re.search(r"shift = \{ ([-\d.]+), ([-\d.]+) \}", blk)
    f = re.search(r'"(v3-[^"]+)"', blk).group(1)
    im = Image.open(os.path.join(MOD, "graphics/fulgora", f)).convert("RGBA").crop((0, d * h, w, d * h + h))
    k = sc * 1.25 * zoom
    return im.resize((round(w * k), round(h * k)), Image.LANCZOS), [float(sh.group(1)) * 1.25 * D, float(sh.group(2)) * 1.25 * D]


CW, CH = int(4.4 * D), int(4.6 * D)
sand = Image.open(SAND).convert("RGB").crop((0, 0, 512, 512)).resize((int(512 * zoom / 2), int(512 * zoom / 2)))
sheet = Image.new("RGB", (CW * 16, CH * 2))
for y in range(0, sheet.size[1], sand.size[1]):
    for x in range(0, sheet.size[0], sand.size[0]):
        sheet.paste(sand, (x, y))
base = np.asarray(sheet).astype(np.float32) / 255
for row, getter in ((0, frame_old), (1, frame_new)):
    for d in range(16):
        cx, cy = d * CW + CW / 2, row * CH + CH * 0.62
        for kind in ("shadow", "color"):
            im, sh = getter(kind, d)
            a = np.asarray(im).astype(np.float32) / 255
            x0, y0 = int(round(cx + sh[0] - im.size[0] / 2)), int(round(cy + sh[1] - im.size[1] / 2))
            xs, ys, xe, ye = max(0, x0), max(0, y0), min(base.shape[1], x0 + im.size[0]), min(base.shape[0], y0 + im.size[1])
            sub = a[ys - y0:ye - y0, xs - x0:xe - x0]
            if kind == "shadow":
                base[ys:ye, xs:xe] *= 1 - sub[..., 3:4] * 0.55
            else:
                base[ys:ye, xs:xe] = base[ys:ye, xs:xe] * (1 - sub[..., 3:4]) + sub[..., :3] * sub[..., 3:4]
Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8)).save(out)
print(out, sheet.size)
