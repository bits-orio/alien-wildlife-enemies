"""palettes.py <work_dir> <review_dir>: the colour round (HD-SPEC "Bright
colour, never grey"). For each palette raw dir <work>/pal{A,B,C} (look job,
directions 2 and 6): rimecrawler-palette-X.png (calm, mad, vanilla small
biter; snow and ice; 128 px per tile), rimecrawler-palettes.png (all three
side by side), and the saturation numbers (median HSV saturation of lit,
non-glow body pixels; share of near-grey pixels, S < 0.15) against the
vanilla small biter."""
import os, sys
os.environ["HDLOOK_PPT"] = "128"
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import hdlook as L
import apost
from PIL import Image, ImageDraw

work, rev = sys.argv[1], sys.argv[2]
NAMES = {"A": "A (recommended): teal abalone, rose-lavender nacre, violet legs",
         "B": "B: lavender pearl, mint nacre, teal legs",
         "C": "C: glacier blue, rose-pink nacre, mint-teal legs"}
CW, CH = 400, 290


def sat_stats(rgb, mask):
    px = rgb[mask].astype(np.float32) / 255
    mx, mn = px.max(1), px.min(1)
    lit = mx >= 0.25
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)[lit]
    return float(np.median(s)), float((s < 0.15).mean()), int(lit.sum())


def creature_stats(raw):
    out = []
    for d in (2, 6):
        col = np.asarray(apost.load(raw, "color-run", d, 0, 128)[0])
        glow = np.asarray(apost.load(raw, "glowcalm-run", d, 0, 128)[0])[..., 3]
        body = (col[..., 3] > 200) & (glow < 4)       # any emission = a glow part (the crystals, eyes)
        out.append(sat_stats(col[..., :3], body))
    return out


def biter_stats():
    out = []
    for d in (2, 6):
        b = np.asarray(L.biter(d, L.SMALL, "snow", raw=True))
        out.append(sat_stats(b[..., :3], b[..., 3] > 200))
    return out


def cell(im, gk, label):
    g = L.ground(gk, CW, CH)
    g.paste(im, ((CW - im.size[0]) // 2, (CH - im.size[1]) // 2))
    ImageDraw.Draw(g).text((4, 3), label, fill=(255, 40, 40))
    return g


bs = biter_stats()
lines = ["vanilla small biter: median S %.2f / %.2f, near-grey %.0f %% / %.0f %% (dirs 2 / 6)" % (bs[0][0], bs[1][0], 100 * bs[0][1], 100 * bs[1][1])]
strips = {}
for P in "ABC":
    raw = os.path.join(work, "pal" + P)
    st = creature_stats(raw)
    lines.append("palette %s: median S %.2f / %.2f, near-grey %.0f %% / %.0f %%" % (P, st[0][0], st[1][0], 100 * st[0][1], 100 * st[1][1]))
    rows = []
    for d in (2, 6):
        for gk in ("snow", "ice"):
            rows.append([cell(L.composite(raw, "run", d, 0, "glowcalm", L.CALM, gk), gk, "%s calm" % P),
                         cell(L.composite(raw, "run", d, 0, "glow", L.MAD, gk), gk, "%s mad" % P),
                         cell(L.biter(d, L.SMALL, gk), gk, "vanilla small biter")])
    sheet = Image.new("RGB", (CW * 3, CH * 4 + 18), (30, 30, 34))
    for ri, r in enumerate(rows):
        for ci, c in enumerate(r):
            sheet.paste(c.convert("RGB"), (ci * CW, 18 + ri * CH))
    ImageDraw.Draw(sheet).text((4, 3), "Rime Crawler palette " + NAMES[P] + "  |  128 px per tile (zoom 4)  |  " + lines[-1], fill=(255, 255, 255))
    sheet.save(os.path.join(rev, "rimecrawler-palette-%s.png" % P))
    strips[P] = rows
# all three side by side: direction 6, calm and mad, snow and ice, plus the biter once
W = CW * 7
allp = Image.new("RGB", (W, CH * 2 + 18), (30, 30, 34))
for ri, gk in enumerate(("snow", "ice")):
    x = 0
    for P in "ABC":
        for c in strips[P][2 + ri][:2]:
            allp.paste(c.convert("RGB"), (x, 18 + ri * CH))
            x += CW
    allp.paste(strips["A"][2 + ri][2].convert("RGB"), (x, 18 + ri * CH))
ImageDraw.Draw(allp).text((4, 3), "Rime Crawler palettes A (recommended) | B | C, calm and mad, beside the vanilla small biter, 128 px per tile", fill=(255, 255, 255))
allp.save(os.path.join(rev, "rimecrawler-palettes.png"))
print("\n".join(lines))
open(os.path.join(work, "saturation.txt"), "w").write("\n".join(lines) + "\n")
