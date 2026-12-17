"""2x crop check (HD-SPEC "Crisp"): the harrier and vanilla enemies at zoom 2
(64 screen px per tile) on the same ground, enlarged x2 nearest so the
density of small high-contrast detail can be compared pixel for pixel.
    python3 cmp2x.py <raw_dir> <out.png> <dir16> [anim] [frame]"""
import os, sys
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lineup as LU
from look import ground, CALM, HUNT

raw, out, d = sys.argv[1], sys.argv[2], int(sys.argv[3])
anim = sys.argv[4] if len(sys.argv) > 4 else "run"
f = int(sys.argv[5]) if len(sys.argv) > 5 else 0
ppt = 64
W, H = int(11.5 * ppt), int(2.9 * ppt)
c = ground("ice-rough.png", (W, H), ppt)
gy = int(2.3 * ppt)
LU.new_harrier(c, raw, d, f, int(1.3 * ppt), gy, ppt, CALM, anim)
LU.new_harrier(c, raw, d, f, int(4.0 * ppt), gy, ppt, HUNT, anim)
LU.spitter(c, d, int(7.0 * ppt), gy - int(0.2 * ppt), ppt)
LU.destroyer(c, d, int(10.0 * ppt), gy - int(0.9 * ppt), ppt)
c = c.crop((0, 0, int(10.9 * ppt), int(2.2 * ppt)))
c.resize((c.size[0] * 2, c.size[1] * 2), Image.NEAREST).convert("RGB").save(out)
print(out, c.size)
