"""Review images for the user's model check (HD-SPEC "Review checkpoint").
    python3 review_sheets.py <review_raw_dir> <look_raw_dir> <out_dir>
<review_raw_dir>: emberwing.py review job output (_review_factorio.png,
                  _review_orbit.png, _review_orbit_mad.png)
<look_raw_dir>:   emberwing.py look job output (run, directions 2 and 10, frame 0)
Writes emberwing-review.png and emberwing-vs-vanilla.png."""
import os, sys
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdpost as cpost
import lineup_vanilla as LV

REV, LOOK, OUT = sys.argv[1:4]
BG = (40, 35, 33)


def text(im, xy, s):
    ImageDraw.Draw(im).text(xy, s, fill=(240, 230, 214))


# 1. calm and mad at the game camera + the two close-ups
f = Image.open(os.path.join(REV, "_review_factorio.png")).convert("RGB")
o1 = Image.open(os.path.join(REV, "_review_orbit.png")).convert("RGB")
o2 = Image.open(os.path.join(REV, "_review_orbit_mad.png")).convert("RGB")
hh = f.size[1] // 2
o1 = o1.resize((round(o1.size[0] * hh / o1.size[1]), hh), Image.LANCZOS)
o2 = o2.resize((round(o2.size[0] * hh / o2.size[1]), hh), Image.LANCZOS)
sheet = Image.new("RGB", (f.size[0] + o1.size[0] + 20, f.size[1] + 40), BG)
sheet.paste(f, (0, 40))
sheet.paste(o1, (f.size[0] + 20, 40))
sheet.paste(o2, (f.size[0] + 20, 40 + hh))
text(sheet, (10, 12), "Emberwing HD - game camera (45 deg orthographic, as vanilla), flying 1.2 tiles up, shadows on the basalt. Left: calm. Right: mad (magma welling in the mouth).")
text(sheet, (f.size[0] + 30, 12), "Three-quarter close-ups: calm (top), mad (bottom)")
sheet.save(os.path.join(OUT, "emberwing-review.png"))
print("review", sheet.size)

# 2. true game scale, 128 px per tile (zoom 4): old, new calm, new mad, and
# vanilla medium spitter, destroyer, defender, same facing, on Vulcanus ground
ZOOM = 4
rows = []
for d in (2, 10):
    cells = [("old emberwing (calm)", LV.old_ew(d, 0, ZOOM, LV.ground(700, 700, ZOOM)))]
    for key, name in (("glowcalm", "new emberwing calm"), ("glow", "new emberwing mad")):
        col, ox, oy = cpost.load(LOOK, "color-run", d, 0, 32 * ZOOM)
        sh, sx, sy = cpost.load(LOOK, "shadow-run", d, 0, 32 * ZOOM)
        x0 = min(-ox, -sx); y0 = min(-oy, -sy)
        x1 = max(col.size[0] - ox, sh.size[0] - sx); y1 = max(col.size[1] - oy, sh.size[1] - sy)
        bg = LV.ground(int(x1 - x0), int(y1 - y0), ZOOM)
        cells.append((name, LV.compose_on(LOOK, ("run", d, 0), ZOOM, key, bg)))
    g = LV.ground(1040, 840, ZOOM)
    sp = LV.spitter(d, ZOOM)
    sp = sp.resize(sp.size)
    for name, im in (("vanilla medium spitter", LV.spitter(d, ZOOM)),
                     ("vanilla destroyer", LV.robot("destroyer", d * 2, 32, 88, 77, 32, (2.5, -1.25), 108, 66, (23.5, 19), ZOOM)),
                     ("vanilla defender", LV.robot("defender", d, 16, 56, 59, 16, (0, 0.25), 88, 50, (25.5, 19), ZOOM))):
        box = im.getbbox()
        im = im.crop((max(0, box[0] - 20), max(0, box[1] - 20), min(im.size[0], box[2] + 20), min(im.size[1], box[3] + 20)))
        b = LV.ground(im.size[0], im.size[1], ZOOM)
        b.alpha_composite(im)
        cells.append((name, b))
    rows.append(cells)
H = max(c.size[1] for r in rows for _, c in r) + 24
W = max(sum(c.size[0] for _, c in r) for r in rows) + 10 * 6
out = Image.new("RGB", (W, H * len(rows) + 30), BG)
text(out, (8, 8), "True game scale x2 (128 px per tile = zoom 4). Same facing in each row. Glow additive, shadows at 0.6 darkness. Ground: the game's volcanic-soil-dark.")
for ri, r in enumerate(rows):
    x = 0
    for name, c in r:
        y = 30 + ri * H
        out.paste(c.convert("RGB"), (x, y + 20 + (H - 24 - c.size[1]) // 2))
        text(out, (x + 6, y + 4), name)
        x += c.size[0] + 10
out.save(os.path.join(OUT, "emberwing-vs-vanilla.png"))
print("vs", out.size)
