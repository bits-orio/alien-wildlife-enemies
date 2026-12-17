"""Colour round: palette sheets and saturation numbers (HD-SPEC "Bright
colour, never grey").
    python3 palettes.py <out_dir> A=<raw_dir> B=<raw_dir> C=<raw_dir>
Each raw dir is a mite.py look render (directions 10 and 6). Writes
cinder-mite-palette-<X>.png and cinder-mite-palettes.png, prints and writes
palette-saturation.txt: median saturation of lit, non-glow body pixels and
the share of near-grey body pixels (saturation < 0.15), against the vanilla
small biter measured the same way."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "cinder"))
import hdpost, lineup

OUT = sys.argv[1]
RAWS = dict(a.split("=", 1) for a in sys.argv[2:])
FLOOR = (52, 45, 42)
NAMES = {"A": "A  ember garnet (recommended)", "B": "B  petrol and sulphur", "C": "C  temper violet"}
DIRS = (10, 6)


def hsv(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    return s, mx


def stats_mite(raw):
    S, G_ = [], []
    for d in DIRS:
        col, _, _ = hdpost.load(raw, "color-run", d, 0, 128)
        gl, _, _ = hdpost.load(raw, "glowcalm-run", d, 0, 128)
        c = np.asarray(col).astype(np.float32) / 255
        g = np.asarray(gl).astype(np.float32)[..., 3] / 255
        body = (c[..., 3] > 0.9) & (g < 0.04)
        s, v = hsv(c[..., :3])
        S.append(s[body & (v > 0.15)])
        G_.append(((s < 0.15) & body & (v > 0.06)).sum() / max(1, (body & (v > 0.06)).sum()))
    return float(np.median(np.concatenate(S))), float(np.mean(G_))


def stats_biter():
    S, G_ = [], []
    for d in DIRS:
        im = lineup.biter(d, 0, lineup.SMALL, 64)          # tinted, with shadow on a transparent canvas
        c = np.asarray(im).astype(np.float32) / 255
        body = c[..., 3] > 0.97                           # the shadow is semi-transparent
        s, v = hsv(c[..., :3])
        S.append(s[body & (v > 0.15)])
        G_.append(((s < 0.15) & body & (v > 0.06)).sum() / max(1, (body & (v > 0.06)).sum()))
    return float(np.median(np.concatenate(S))), float(np.mean(G_))


def label(im, t):
    ImageDraw.Draw(im).text((8, 6), t, fill=(240, 230, 214))
    return im


bs, bg = stats_biter()
lines = ["vanilla small biter: median saturation %.2f, near-grey share %.0f %%" % (bs, bg * 100)]
sheets = {}
for key in sorted(RAWS):
    raw = RAWS[key]
    ms, mg = stats_mite(raw)
    lines.append("palette %s: median saturation %.2f, near-grey share %.0f %%" % (key, ms, mg * 100))
    rows = []
    for d in DIRS:
        calm = hdpost.composite(raw, "run", d, 0, 128, glow_key="glowcalm", bg=FLOOR)
        mad = hdpost.composite(raw, "run", d, 0, 128, glow_key="glow", bg=FLOOR)
        bt = lineup.tile_bg(lineup.biter(d, 0, lineup.SMALL, 128))
        rows.append([label(calm.convert("RGB"), "calm, dir %d" % d), label(mad.convert("RGB"), "mad, dir %d" % d),
                     label(bt.convert("RGB"), "vanilla small biter")])
    W = sum(c.size[0] for c in rows[0])
    H = max(c.size[1] for r in rows for c in r)
    sh = Image.new("RGB", (W, H * len(rows) + 34), FLOOR)
    ImageDraw.Draw(sh).text((8, 10), "Cinder Mite palette %s - median saturation %.2f (biter %.2f), near-grey %.0f %% - 128 px/tile (zoom 4)"
                            % (NAMES[key], ms, bs, mg * 100), fill=(255, 240, 220))
    for ri, r in enumerate(rows):
        x = 0
        for c in r:
            sh.paste(c, (x, 34 + ri * H))
            x += c.size[0]
    sh.save(os.path.join(OUT, "cinder-mite-palette-%s.png" % key))
    sheets[key] = sh
strip_w = sum(s.size[0] // 2 for s in sheets.values())
strip_h = max(s.size[1] // 2 for s in sheets.values())
strip = Image.new("RGB", (strip_w, strip_h), FLOOR)
x = 0
for key in sorted(sheets):
    sm = sheets[key].resize((sheets[key].size[0] // 2, sheets[key].size[1] // 2), Image.LANCZOS)
    strip.paste(sm, (x, 0))
    x += sm.size[0]
strip.save(os.path.join(OUT, "cinder-mite-palettes.png"))
open(os.path.join(OUT, "cinder-mite-palette-saturation.txt"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
