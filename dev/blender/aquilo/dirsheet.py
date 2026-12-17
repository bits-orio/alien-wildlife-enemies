"""Per-direction evidence sheet: one pose of a creature in every direction,
one row per render round (e.g. round 3 above round 6), on the Aquilo snow
colour and on a dark cave colour, so a hue change with direction (and the
change between rounds) shows at a glance.
    python3 dirsheet.py <out.png> <anim> <frame> <label>=<raw_dir> [...]"""
import os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apost as post

out, anim, frame = sys.argv[1], sys.argv[2], int(sys.argv[3])
rows = [a.split("=", 1) for a in sys.argv[4:]]
FPX = 64
tiles = []
for label, raw in rows:
    n = 16 if anim != "death" else 4
    ims = [post.load(raw, "color-" + anim, d, frame, FPX)[0] for d in range(n)]
    box = post.union([post.bbox_of(im) for im in ims])
    tiles.append((label, [im.crop(box) for im in ims]))
W = max(im.size[0] for _, l in tiles for im in l)
H = max(im.size[1] for _, l in tiles for im in l)
n = max(len(l) for _, l in tiles)
sheet = Image.new("RGB", (W * n, H * 2 * len(tiles)), (60, 60, 60))
d = ImageDraw.Draw(sheet)
for r, (label, ims) in enumerate(tiles):
    for k, bg in enumerate(((214, 226, 236), (36, 42, 56))):
        y = (2 * r + k) * H
        for i, im in enumerate(ims):
            t = Image.new("RGBA", (W, H), (*bg, 255))
            t.alpha_composite(im, ((W - im.size[0]) // 2, (H - im.size[1]) // 2))
            sheet.paste(t.convert("RGB"), (i * W, y))
            d.text((i * W + 3, y + 2), "%s d%d" % (label, i), fill=(220, 40, 40))
sheet.save(out)
print(out, sheet.size)
