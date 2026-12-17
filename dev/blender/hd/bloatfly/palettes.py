"""Colour round: palette sheets A/B/C and the saturation numbers.
    python3 palettes.py <work_dir> <review_dir>
<work_dir>/pal-{A,B,C}: fly.py 'palette' job outputs (fly dirs 6 and 10,
attack frame 1 at dir 6; colour, glow, glowcalm, shadow)."""
import os, sys, json
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fpost, lineup

WORK, OUT = sys.argv[1:3]
PPT = 128
UP = 2.31
BG = (34, 36, 28)
NAMES = {"A": "A (recommended): greenbottle emerald/teal, gold edges, amber wings, scarlet eyes",
         "B": "B: violet/magenta/copper, rose wings, gold eyes",
         "C": "C: sapphire/cyan/green, yellow edges, aqua wings, crimson eyes"}


def text(im, xy, s):
    d = ImageDraw.Draw(im)
    d.text((xy[0] + 1, xy[1] + 1), s, fill=(0, 0, 0))
    d.text(xy, s, fill=(240, 236, 214))


def fly_cell(raw, anim, d, f, gk, w=5.0, h=4.6, up=UP, dusk=0.0):
    W, H = int(w * PPT), int(h * PPT)
    cell = lineup.ground_tile((W, H), PPT)
    gx, gy = W * 0.44, H * 0.36 + up * PPT
    sh, sx, sy = fpost.load(raw, "shadow-" + anim, d, f, PPT)
    sh.putalpha(sh.getchannel("A").point(lambda v: int(v * 0.6)))
    layer = Image.new("RGBA", cell.size)
    layer.paste(sh, (int(gx - sx), int(gy - sy)))
    cell.alpha_composite(layer)
    col, ox, oy = fpost.load(raw, "color-" + anim, d, f, PPT)
    layer = Image.new("RGBA", cell.size)
    layer.paste(col, (int(gx - ox), int(gy - oy)))
    cell.alpha_composite(layer)
    if dusk:
        cell = Image.blend(cell, Image.new("RGBA", cell.size, (8, 10, 22, 255)), dusk)
    gl, lx, ly = fpost.load(raw, gk + "-" + anim, d, f, PPT)
    g2 = Image.new("RGBA", cell.size)
    g2.paste(gl, (int(gx - lx), int(gy - ly)))
    return fpost.add_glow(cell, g2, 1.0 + dusk).convert("RGB")


def grid(rows, title, lh=22):
    W = max(sum(c.size[0] for _, c in r) + 6 * (len(r) - 1) for r in rows)
    Hs = [max(c.size[1] for _, c in r) + lh for r in rows]
    out = Image.new("RGB", (W, sum(Hs) + 30), BG)
    text(out, (8, 8), title)
    y = 30
    for r, H in zip(rows, Hs):
        x = 0
        for name, c in r:
            out.paste(c, (x, y + lh))
            text(out, (x + 6, y + 5), name)
            x += c.size[0] + 6
        y += H
    return out


def vanilla(im):
    t = lineup.ground_tile((max(im.size[0], int(3.6 * PPT)), max(im.size[1], int(3.6 * PPT))), PPT)
    t.alpha_composite(im, ((t.size[0] - im.size[0]) // 2, (t.size[1] - im.size[1]) // 2))
    return t.convert("RGB")


stats = {}
# vanilla references for the saturation numbers
for name, im in (("vanilla small biter", lineup.biter(6, "small")), ("vanilla medium biter", lineup.biter(6, "medium")),
                 ("vanilla small strafer", lineup.strafer(6, 0.9, (125, 124, 111), (103, 151, 11), 0.2, PPT)),
                 ("vanilla medium strafer", lineup.strafer(6, 1.2, (115, 122, 114), (250, 118, 0), 0.3, PPT))):
    stats[name] = lineup.saturation(im)
sheets = {}
for P in ("A", "B", "C"):
    raw = os.path.join(WORK, "pal-" + P)
    if not os.path.exists(os.path.join(raw, "canvas.json")):
        continue
    meds, greys = [], []
    for d in (6, 10):
        col, _, _ = fpost.load(raw, "color-fly", d, 0, PPT)
        gl, _, _ = fpost.load(raw, "glow-fly", d, 0, PPT)
        m, g = lineup.saturation(col, gl)
        meds.append(m)
        greys.append(g)
    stats["new " + P] = (sum(meds) / 2, sum(greys) / 2)
    rows = [[("calm, dir 6", fly_cell(raw, "fly", 6, 0, "glowcalm")), ("mad, dir 6", fly_cell(raw, "fly", 6, 0, "glow")),
             ("mad, attack wind-up", fly_cell(raw, "attack", 6, 1, "glow"))],
            [("calm, dir 10", fly_cell(raw, "fly", 10, 0, "glowcalm")), ("mad, dir 10", fly_cell(raw, "fly", 10, 0, "glow")),
             ("mad at dusk, dir 10", fly_cell(raw, "fly", 10, 0, "glow", dusk=0.6))],
            [("vanilla small strafer (torso+head)", vanilla(lineup.strafer(6, 0.9, (125, 124, 111), (103, 151, 11), 0.2, PPT))),
             ("vanilla medium strafer (torso+head)", vanilla(lineup.strafer(6, 1.2, (115, 122, 114), (250, 118, 0), 0.3, PPT))),
             ("vanilla medium spitter", vanilla(lineup.spitter(6, PPT)))]]
    m, g = stats["new " + P]
    sheet = grid(rows, "Bloat Fly palette %s   |   128 px per tile, game camera, 1.5x size, shadow ~1.75 tiles east   |   median saturation %.2f, near-grey %.0f %%"
                 % (NAMES[P], m, g * 100))
    sheet.save(os.path.join(OUT, "bloatfly-palette-%s.png" % P))
    sheets[P] = sheet
    print(P, sheet.size, stats["new " + P], flush=True)
if sheets:
    # side by side: calm + mad dir 6 of each palette, plus the medium strafer
    cols = []
    for P in sorted(sheets):
        raw = os.path.join(WORK, "pal-" + P)
        cols.append([("%s calm" % P, fly_cell(raw, "fly", 6, 0, "glowcalm", 4.4)), ("%s mad" % P, fly_cell(raw, "fly", 6, 0, "glow", 4.4))])
    row = [c for col in cols for c in col] + [("vanilla small strafer", vanilla(lineup.strafer(6, 0.9, (125, 124, 111), (103, 151, 11), 0.2, PPT)))]
    s = grid([row], "Bloat Fly palettes A (recommended), B, C side by side; 128 px per tile, dir 6, calm and mad")
    s.save(os.path.join(OUT, "bloatfly-palettes.png"))
for k, (m, g) in stats.items():
    print("%-24s median saturation %.3f   near-grey (S<0.15) %.1f %%" % (k, m, g * 100))
json.dump(stats, open(os.path.join(WORK, "saturation.json"), "w"), indent=1)
