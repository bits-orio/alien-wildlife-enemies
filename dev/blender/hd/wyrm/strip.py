"""Quick look: lay raw colour frames side by side on Vulcanus-ish ash, scaled
to a given px per tile.   python3 strip.py <raw_part_dir> <out.png> <raw_px> <px> [glow]"""
import sys, glob, os
from PIL import Image
d, out, raw, px = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
fs = sorted(glob.glob(os.path.join(d, "c_*.png")))
ims = []
for f in fs:
    im = Image.open(f).convert("RGBA")
    k = px / raw
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    bg = Image.new("RGBA", im.size, (58, 52, 48, 255)); bg.alpha_composite(im); ims.append(bg)
W = sum(i.width for i in ims); Hh = max(i.height for i in ims)
s = Image.new("RGB", (W, Hh)); x = 0
for i in ims: s.paste(i, (x, 0)); x += i.width
s.save(out)
