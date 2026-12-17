"""Palette round (HD-SPEC "Bright colour, never grey"): each palette option
at the game camera, 128 px per tile (zoom 4), calm and hunting with the
prototypes' tints and glow, beside a vanilla medium spitter and medium
biter, on Aquilo ice; the saturation numbers printed on each.
    python3 palettes.py <out_dir> <dir16> <frame> A=<raw> B=<raw> C=<raw>
Writes shardharrier-palette-A.png (B, C) and shardharrier-palettes.png."""
import os, sys
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hpost, lineup
from look import ground, CALM, HUNT
from saturation import stats

NAMES = {"A": "A (recommended): nacre and ice", "B": "B: teal shell, lavender crystal", "C": "C: aurora, cyan crystal on violet nacre"}
out, d, f = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
jobs = [a.split("=", 1) for a in sys.argv[4:]]
ppt = 128
panels = []
for key, raw in jobs:
    W, H = int(20.5 * ppt), int(4.8 * ppt)
    c = ground("ice-smooth.png", (W, H), ppt)
    gy = int(3.5 * ppt)
    lineup.new_harrier(c, raw, d, f, int(2.6 * ppt), gy, ppt, CALM)
    lineup.new_harrier(c, raw, d, f, int(9.2 * ppt), gy, ppt, HUNT)
    lineup.spitter(c, d, int(15.4 * ppt), gy - int(0.6 * ppt), ppt)
    lineup.medium_biter(c, d, int(18.6 * ppt), gy - int(0.6 * ppt), ppt)
    col, _, _ = hpost.load(raw, "color", "run", d, f, 128)
    sn, gn, _ = stats(col)
    sc_, gc, _ = stats(hpost.tinted(col, CALM[0]))
    sh_, gh, _ = stats(hpost.tinted(col, HUNT[0]))
    dr = ImageDraw.Draw(c)
    dr.rectangle((0, 0, W, 44), fill=(20, 22, 28, 255))
    dr.text((10, 6), "Palette %s   calm (left), hunting, medium spitter, medium biter; 128 px per tile (zoom 4)" % NAMES[key], fill=(255, 255, 255, 255))
    dr.text((10, 24), "median saturation: sheet %.2f, calm %.2f, hunting %.2f;  near-grey (S<0.15): sheet %.0f %%, calm %.0f %%, hunting %.0f %%"
            % (sn, sc_, sh_, gn * 100, gc * 100, gh * 100), fill=(255, 220, 120, 255))
    c = c.convert("RGB")
    c.save(os.path.join(out, "shardharrier-palette-%s.png" % key))
    panels.append(c)
    print(key, "sat sheet %.3f calm %.3f hunt %.3f grey %.3f %.3f %.3f" % (sn, sc_, sh_, gn, gc, gh))
# all three side by side: the calm and hunting part of each panel, half size
k = 0.5
small = [p.crop((0, 0, int(13.2 * ppt), p.size[1])) for p in panels]
small = [p.resize((int(p.size[0] * k), int(p.size[1] * k)), Image.LANCZOS) for p in small]
sheet = Image.new("RGB", (sum(p.size[0] for p in small) + 8 * (len(small) - 1), small[0].size[1]), (20, 22, 28))
x = 0
for p in small:
    sheet.paste(p, (x, 0))
    x += p.size[0] + 8
sheet.save(os.path.join(out, "shardharrier-palettes.png"))
print("palettes", sheet.size)
