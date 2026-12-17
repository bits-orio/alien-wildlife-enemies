"""Colour round (HD-SPEC "Bright colour, never grey"): palette sheets and the
saturation numbers.
    python3 palettes.py <work_dir> <review_dir>
<work_dir>/pal{A,B,C}: emberwing.py look renders (run, directions 2 and 10,
frame 0) made with EW_PALETTE=A, B, C. Writes emberwing-palette-{A,B,C}.png
and emberwing-palettes.png into <review_dir>; prints the saturation table."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdpost
import lineup_vanilla as LV
import lineup as BL           # the pilot's vanilla biter (mask-tinted)

WORK, REV = sys.argv[1:3]
ZOOM = 4
BG = (40, 35, 33)
NAMES = {"A": "A (recommended): bronze and oxblood obsidian, terracotta crust, ochre ash",
         "B": "B: violet temper-steel glass, crust in heat-tint colours (steel blue, purple, bronze)",
         "C": "C: green volcanic glass, rust crust, sulphur ash"}


def sat_stats(rgba):
    """Median HSV saturation of lit body pixels and the share of near-grey
    (S < 0.15) body pixels. rgba: float array 0..1 (glow already masked out
    via alpha)."""
    a = rgba[..., 3] > 0.8
    rgb = rgba[..., :3][a]
    mx, mn = rgb.max(1), rgb.min(1)
    s = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0.0)
    lit = mx > 0.12
    return float(np.median(s[lit])), float((s < 0.15).mean()), int(a.sum())


def new_stats(raw):
    out = []
    for d in (2, 10):
        c = np.asarray(Image.open(hdpost.raw_path(raw, "color-run", d, 0)).convert("RGBA")).astype(np.float32) / 255
        g = np.asarray(Image.open(hdpost.raw_path(raw, "glowcalm-run", d, 0)).convert("RGBA")).astype(np.float32) / 255
        glow = g[..., :3].max(2) * g[..., 3]
        c[..., 3] = np.where(glow > 0.08, 0.0, c[..., 3])      # non-glow pixels only
        out.append(sat_stats(c))
    return tuple(np.mean([o[i] for o in out]) for i in range(2))


def vanilla_stats():
    res = {}
    acc = []
    for d in (2, 10):
        im = BL.biter(d, 0, BL.MEDIUM, 128)
        acc.append(sat_stats(np.asarray(im).astype(np.float32) / 255))
    res["vanilla medium biter"] = tuple(np.mean([o[i] for o in acc]) for i in range(2))
    acc = []
    for d in (2, 10):
        im = LV.spitter(d, ZOOM)
        acc.append(sat_stats(np.asarray(im).astype(np.float32) / 255))
    res["vanilla medium spitter"] = tuple(np.mean([o[i] for o in acc]) for i in range(2))
    # the old emberwing colour sheet (64 px per tile), frames of directions 2 and 10
    import re
    src = open(os.path.join(LV.MOD, "prototypes", "cinder_sprites.lua")).read()
    t = re.search(r"\semberwing_run = \{ (.*?) \},\n", src).group(1)
    w, h, ll, fc = (int(re.search(k + r" = (\d+)", t).group(1)) for k in ("width", "height", "line_length", "frame_count"))
    sheet = Image.open(os.path.join(LV.MOD, "graphics", "cinder", "emberwing-run-color.png")).convert("RGBA")
    acc = []
    for d in (2, 10):
        i = d * fc
        fr = sheet.crop(((i % ll) * w, (i // ll) * h, (i % ll) * w + w, (i // ll) * h + h))
        acc.append(sat_stats(np.asarray(fr).astype(np.float32) / 255))
    res["old emberwing"] = tuple(np.mean([o[i] for o in acc]) for i in range(2))
    return res


def text(im, xy, s):
    ImageDraw.Draw(im).text(xy, s, fill=(240, 230, 214))


def cell(raw, d, gk):
    col, ox, oy = hdpost.load(raw, "color-run", d, 0, 32 * ZOOM)
    sh, sx, sy = hdpost.load(raw, "shadow-run", d, 0, 32 * ZOOM)
    x0 = min(-ox, -sx); y0 = min(-oy, -sy)
    x1 = max(col.size[0] - ox, sh.size[0] - sx); y1 = max(col.size[1] - oy, sh.size[1] - sy)
    im = LV.compose_on(raw, ("run", d, 0), ZOOM, gk, LV.ground(int(x1 - x0), int(y1 - y0), ZOOM))
    # crop to the creature and its shadow
    return im.crop((0, 0, im.size[0], im.size[1]))


def spitter_cell(d):
    im = LV.spitter(d, ZOOM)
    box = im.getbbox()
    im = im.crop((max(0, box[0] - 20), max(0, box[1] - 20), min(im.size[0], box[2] + 20), min(im.size[1], box[3] + 20)))
    b = LV.ground(im.size[0], im.size[1], ZOOM)
    b.alpha_composite(im)
    return b


def strip(cells, title):
    H = max(c.size[1] for _, c in cells) + 24
    W = sum(c.size[0] for _, c in cells) + 10 * len(cells)
    out = Image.new("RGB", (W, H + 30), BG)
    text(out, (8, 8), title)
    x = 0
    for name, c in cells:
        out.paste(c.convert("RGB"), (x, 50 + (H - 24 - c.size[1]) // 2))
        text(out, (x + 6, 34), name)
        x += c.size[0] + 10
    return out


van = vanilla_stats()
stats = {}
rows = []
for P in "ABC":
    raw = os.path.join(WORK, "pal" + P)
    med, grey = new_stats(raw)
    stats[P] = (med, grey)
    cells = []
    for d in (2, 10):
        cells.append(("calm, facing %d" % d, cell(raw, d, "glowcalm")))
        cells.append(("mad, facing %d" % d, cell(raw, d, "glow")))
    cells.append(("vanilla medium spitter", spitter_cell(2)))
    title = ("Emberwing palette %s   |   128 px per tile (zoom 4), game camera, Vulcanus ground   |   median saturation %.2f "
             "(vanilla medium biter %.2f), near-grey body pixels %.0f %%" % (NAMES[P], med, van["vanilla medium biter"][0], grey * 100))
    im = strip(cells, title)
    im.save(os.path.join(REV, "emberwing-palette-%s.png" % P))
    rows.append(im)
    print("palette", P, im.size)
W = max(r.size[0] for r in rows)
# side by side (the user's request): A | B | C, each column its calm and mad of facing 2
cols = []
for P in "ABC":
    raw = os.path.join(WORK, "pal" + P)
    a, b = cell(raw, 2, "glowcalm"), cell(raw, 2, "glow")
    c = Image.new("RGB", (max(a.size[0], b.size[0]), a.size[1] + b.size[1] + 70), BG)
    text(c, (6, 4), NAMES[P])
    text(c, (6, 18), "median S %.2f, near-grey %.0f %%  (top calm, bottom mad)" % (stats[P][0], stats[P][1] * 100))
    c.paste(a.convert("RGB"), (0, 40))
    c.paste(b.convert("RGB"), (0, 70 + a.size[1] - 30))
    cols.append(c)
sp = spitter_cell(2)
H = max(c.size[1] for c in cols)
out = Image.new("RGB", (sum(c.size[0] for c in cols) + sp.size[0] + 40, H + 30), BG)
text(out, (8, 8), "Emberwing colour round: palettes A, B, C side by side (wingspan now 1.5x), with the vanilla medium spitter. 128 px per tile (zoom 4).")
x = 0
for c in cols:
    out.paste(c, (x, 30))
    x += c.size[0] + 10
out.paste(sp.convert("RGB"), (x, 30 + (H - sp.size[1]) // 2))
out.save(os.path.join(REV, "emberwing-palettes.png"))
print("palettes", out.size)
print("SATURATION (median of lit non-glow body pixels | share of near-grey body pixels, S < 0.15)")
for k, (m, g) in van.items():
    print("  %-24s %.3f | %4.1f %%" % (k, m, g * 100))
for P, (m, g) in stats.items():
    print("  new emberwing palette %s  %.3f | %4.1f %%" % (P, m, g * 100))
