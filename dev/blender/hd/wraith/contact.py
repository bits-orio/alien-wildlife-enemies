"""16-direction contact sheet, old against new (calm and mad), run frame 0,
on Fulgora sand at zoom 2 (64 px per tile).
    python3 contact.py <raw_dir> <out.png>"""
import os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import lineup, wpost
from review import font

PX = 128
raw, out = sys.argv[1], sys.argv[2]
cells = {"old": [], "calm": [], "mad": []}
for d in range(16):
    for kind in cells:
        cv = lineup.Canvas(2.9, 3.3, False)
        pos = (1.45 * PX, 3.05 * PX)
        if kind == "old":
            lineup.old_wraith(cv, pos, d, 0, "mad")
        else:
            lineup.new_wraith(cv, raw, pos, d, 0, kind)
        im = cv.image()
        cells[kind].append(im.resize((im.size[0] // 2, im.size[1] // 2), Image.LANCZOS))
w, h = cells["old"][0].size
sheet = Image.new("RGB", (16 * w + 90, 3 * h + 30), (20, 20, 22))
dr = ImageDraw.Draw(sheet)
for r, kind in enumerate(("old", "calm", "mad")):
    dr.text((6, 30 + r * h + h // 2 - 10), {"old": "old", "calm": "new calm", "mad": "new mad"}[kind], fill=(230, 230, 230), font=font(18))
    for d in range(16):
        sheet.paste(cells[kind][d], (90 + d * w, 30 + r * h))
for d in range(16):
    dr.text((90 + d * w + w // 2 - 8, 6), str(d), fill=(230, 230, 230), font=font(16))
sheet.save(out)
print(out, sheet.size)
