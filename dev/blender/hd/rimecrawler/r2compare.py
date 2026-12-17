"""r2compare.py <r1_raw> <r2_raw> <out.png>: review 1 against review 2 at game
scale (zoom 2, 64 screen px per tile) beside the vanilla small biter, calm
and mad, on Aquilo snow and ice, directions 2 and 6."""
import os, sys
os.environ.setdefault("HDLOOK_PPT", "64")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hdlook as L
from PIL import Image, ImageDraw

r1, r2, out = sys.argv[1:4]
CW, CH = 230, 170
rows = []
for d in (2, 6):
    for gk in ("snow", "ice"):
        cells = []
        for raw, tag in ((r1, "review 1"), (r2, "review 2")):
            for ps, tint, mood in (("glowcalm", L.CALM, "calm"), ("glow", L.MAD, "mad")):
                cells.append((L.composite(raw, "run", d, 0, ps, tint, gk), "%s %s" % (tag, mood)))
        cells.append((L.biter(d, L.SMALL, gk), "vanilla small biter"))
        row = []
        for im, lab in cells:
            g = L.ground(gk, CW, CH)
            g.paste(im, ((CW - im.size[0]) // 2, (CH - im.size[1]) // 2))
            ImageDraw.Draw(g).text((3, 2), lab, fill=(255, 40, 40))
            row.append(g)
        rows.append(row)
sheet = Image.new("RGB", (CW * len(rows[0]), CH * len(rows) + 16), (30, 30, 34))
for ri, r in enumerate(rows):
    for ci, c in enumerate(r):
        sheet.paste(c.convert("RGB"), (ci * CW, 16 + ri * CH))
ImageDraw.Draw(sheet).text((4, 2), "Rime Crawler: review 1 vs review 2 (1.3x bigger, taller dome, raised body, higher ridge) at zoom 2 beside the vanilla small biter",
                           fill=(255, 255, 255))
sheet.save(out)
print(out, sheet.size)
