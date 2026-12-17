"""Review images for the user's model check (HD-SPEC "Review checkpoint").
    python3 review_sheets.py <review_raw_dir> <look_raw_dir> <out_dir>
<review_raw_dir>: mite.py review job output (_review_factorio.png, _review_orbit.png)
<look_raw_dir>:   mite.py look job output (directions 6 and 10)
Writes cinder-mite-review.png and cinder-mite-vs-vanilla.png."""
import os, sys
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "cinder"))
import hdpost as cpost, lineup, sheetview

REV, LOOK, OUT = sys.argv[1:4]
MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
BG = (40, 35, 33)


def text(im, xy, s, size=1):
    ImageDraw.Draw(im).text(xy, s, fill=(240, 230, 214))


# 1. calm and mad at the game camera (stretched as the game shows it) + orbit
f = Image.open(os.path.join(REV, "_review_factorio.png")).convert("RGB")
o = Image.open(os.path.join(REV, "_review_orbit.png")).convert("RGB")
o = o.resize((round(o.size[0] * f.size[1] / o.size[1]), f.size[1]), Image.LANCZOS)
sheet = Image.new("RGB", (f.size[0] + o.size[0] + 20, f.size[1] + 40), BG)
sheet.paste(f, (0, 40))
sheet.paste(o, (f.size[0] + 20, 40))
text(sheet, (10, 12), "Cinder Mite HD - game camera (45 deg orthographic, as vanilla). Left: calm. Right: mad.")
text(sheet, (f.size[0] + 30, 12), "Calm, three-quarter close-up (orbit camera)")
sheet.save(os.path.join(OUT, "cinder-mite-review.png"))
print("review", sheet.size)

# 2. true game scale, 128 px per tile: old, new calm, new mad, small and medium biter
PPT = 128
old = sheetview.parse(os.path.join(MOD, "prototypes", "cinder_sprites.lua"))
og = os.path.join(MOD, "graphics", "cinder")
rows = []
for d in (6, 10):
    cells = [("old mite (calm glow)", sheetview.compose(old, og, "mite", "run", d, 0, PPT, "glowcalm", size=(3.3, 3.0)))]
    for key, name in (("glowcalm", "new mite calm"), ("glow", "new mite mad")):
        cells.append((name, cpost.composite(LOOK, "run", d, 0, PPT, glow_key=key, bg=sheetview.FLOOR)))
    for kind, name in ((lineup.SMALL, "vanilla small biter"), (lineup.MEDIUM, "vanilla medium biter")):
        cells.append((name, lineup.tile_bg(lineup.biter(d, 0, kind, PPT))))
    rows.append(cells)
H = max(c.size[1] for r in rows for _, c in r) + 24
W = max(sum(c.size[0] for _, c in r) for r in rows) + 10 * 5
out = Image.new("RGB", (W, H * len(rows) + 30), sheetview.FLOOR)
text(out, (8, 8), "True game scale: 128 px per tile (zoom 4). Same direction in each row. Glow drawn additive, shadows at the engine's darkness.")
for ri, r in enumerate(rows):
    x = 0
    for name, c in r:
        y = 30 + ri * H
        out.paste(c.convert("RGB"), (x, y + 20 + (H - 24 - c.size[1]) // 2))
        text(out, (x + 6, y + 4), name)
        x += c.size[0] + 10
out.save(os.path.join(OUT, "cinder-mite-vs-vanilla.png"))
print("vs", out.size)
