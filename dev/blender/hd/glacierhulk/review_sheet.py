"""Review sheet: the Factorio-camera render (calm left, mad right) above the
three-quarter close-up, labelled.
    python3 review_sheet.py <dir with _review_factorio.png, _review_orbit.png> <out.png>"""
import os, sys
from PIL import Image, ImageDraw

d, out = sys.argv[1], sys.argv[2]
fac = Image.open(os.path.join(d, "_review_factorio.png")).convert("RGB")
orb = Image.open(os.path.join(d, "_review_orbit.png")).convert("RGB")
W = max(fac.size[0], orb.size[0])
sheet = Image.new("RGB", (W, fac.size[1] + orb.size[1] + 60), (40, 44, 52))
dr = ImageDraw.Draw(sheet)
dr.text((12, 8), "Glacier Hulk HD review: Factorio camera (45 deg orthographic, vanilla sun from the west), calm left, mad right", fill=(235, 235, 235))
sheet.paste(fac, ((W - fac.size[0]) // 2, 28))
y = 28 + fac.size[1] + 6
dr.text((12, y), "Three-quarter close-up (calm), perspective", fill=(235, 235, 235))
sheet.paste(orb, ((W - orb.size[0]) // 2, y + 22))
sheet.save(out)
print(out, sheet.size)
