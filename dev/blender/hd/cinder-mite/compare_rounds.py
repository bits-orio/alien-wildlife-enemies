"""Before/after crop of two look renders at true game scale (128 px per
tile, zoom 4) enlarged 2x with nearest-neighbour, so the real sheet pixels
show.   python3 compare_rounds.py <before_raw> <after_raw> <out.png> [dirs] [glow_key]"""
import os, sys
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "cinder"))
import hdpost, lineup

A, B, OUT = sys.argv[1:4]
dirs = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "10,6").split(",")]
gk = sys.argv[5] if len(sys.argv) > 5 else "glowcalm"
FLOOR = (52, 45, 42)
cells = []
for d in dirs:
    row = []
    for name, raw in (("before (review 1)", A), ("after (review 2)", B)):
        im = hdpost.composite(raw, "run", d, 0, 128, glow_key=gk, bg=FLOOR)
        bb = im.convert("RGB").point(lambda v: 255 if v > 0 else 0).getbbox()
        row.append((name, im))
    row.append(("vanilla small biter", lineup.tile_bg(lineup.biter(d, 0, lineup.SMALL, 128))))
    cells.append(row)
W = max(c.size[0] for r in cells for _, c in r)
H = max(c.size[1] for r in cells for _, c in r)
sheet = Image.new("RGB", ((W * 2 + 20) * 3, (H * 2 + 24) * len(cells)), FLOOR)
for ri, r in enumerate(cells):
    for ci, (name, c) in enumerate(r):
        big = c.convert("RGB").resize((c.size[0] * 2, c.size[1] * 2), Image.NEAREST)
        x, y = ci * (W * 2 + 20), ri * (H * 2 + 24)
        sheet.paste(big, (x, y + 24))
        ImageDraw.Draw(sheet).text((x + 8, y + 6), "%s - direction %d - 128 px/tile (zoom 4) shown 2x" % (name, dirs[ri]), fill=(240, 230, 214))
sheet.save(OUT)
print(OUT, sheet.size)
