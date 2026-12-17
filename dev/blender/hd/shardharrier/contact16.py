"""16-direction contact sheet, old against new, at zoom 2 on Aquilo ice: the
round-7 harrier (its sheets, calm tint and glow) above the HD harrier (calm),
and the HD harrier hunting below, run frame 0 (new: frame given).
    python3 contact16.py <raw_dir> <out.png> [new_frame]"""
import os, sys
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lineup as LU
from look import ground, CALM, HUNT

raw, out = sys.argv[1], sys.argv[2]
nf = int(sys.argv[3]) if len(sys.argv) > 3 else 0
ppt = 64
cw, ch = int(4.4 * ppt), int(4.2 * ppt)
rows = (("round 7 (old)", None), ("HD calm", CALM), ("HD hunting", HUNT))
sheet = Image.new("RGB", (cw * 8, ch * 2 * len(rows)), (20, 22, 28))
for r, (label, mood) in enumerate(rows):
    for d in range(16):
        c = ground("ice-smooth.png", (cw, ch), ppt)
        gx, gy = int(1.6 * ppt), int(3.0 * ppt)
        if mood is None:
            LU.old_harrier(c, d, 0, gx, gy, ppt)
        else:
            LU.new_harrier(c, raw, d, nf, gx, gy, ppt, mood)
        ImageDraw.Draw(c).text((4, 4), "%s  dir %d" % (label, d), fill=(255, 80, 80, 255))
        sheet.paste(c.convert("RGB"), ((d % 8) * cw, (2 * r + d // 8) * ch))
sheet.save(out)
print(out, sheet.size)
