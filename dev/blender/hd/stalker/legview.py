"""Leg parts beside the vanilla big stomper's, both at sheet density (128 px
per tile, scale 0.25), upright as the engine draws them before rotating.
    python3 legview.py <raw_root> <out.png> <dirs>
"""
import os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import spost
from compare import font

SA = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/entity/stomper/legs/")


def vanilla(name, w, h, d, rows=1):
    im = Image.open(SA + name + ".png").convert("RGBA")
    return im.crop((d * w, 0, d * w + w, h))


raw, out = sys.argv[1], sys.argv[2]
dirs = [int(x) for x in sys.argv[3].split(",")]
tiles = []
for d in dirs:
    row = []
    for part, (w, h) in (("thigh", (2.3, 3.0)), ("shin", (1.8, 3.4))):
        if os.path.exists(os.path.join(raw, part, "color_%02d_00.png" % d)):
            row.append((part, spost.leg_middle(os.path.join(raw, part), d, 128, w, h)))
    for part in ("knee", "foot"):
        p = os.path.join(raw, part)
        if os.path.exists(os.path.join(p, "color_%02d_00.png" % d)):
            im, ox, oy = spost.load(p, "color", d, 0, 128)
            bb = spost.bbox_of(im)
            row.append((part, im.crop(bb) if bb else im))
    row.append(("vanilla thigh", vanilla("leg-thigh", 182, 400, d)))
    row.append(("vanilla shin", vanilla("leg-shin", 128, 278, d)))
    row.append(("vanilla knee", vanilla("leg-knee", 148, 156, d)))
    row.append(("vanilla foot", vanilla("leg-foot", 154, 116, d)))
    tiles.append((d, row))
H = max(max(im.size[1] for _, im in r) for _, r in tiles) + 40
W = max(sum(im.size[0] + 16 for _, im in r) for _, r in tiles) + 16
sheet = spost.floor((W, H * len(tiles)))
for k, (d, r) in enumerate(tiles):
    x = 16
    for name, im in r:
        sheet.alpha_composite(im, (x, k * H + 36))
        ImageDraw.Draw(sheet).text((x, k * H + 6), "%s d%d" % (name, d), fill=(255, 255, 255, 255), font=font(15), stroke_width=2, stroke_fill=(0, 0, 0, 255))
        x += im.size[0] + 16
sheet.convert("RGB").save(out)
print(out, sheet.size)
