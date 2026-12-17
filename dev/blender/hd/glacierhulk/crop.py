"""Crop the composited frame (colour+glow+shadow on snow) to the creature.
    python3 crop.py <raw> <anim> <d> <f> <out.png> [zoom] [bg snow|ice] [tint r,g,b]"""
import sys, os
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import look
from PIL import Image
raw, anim, d, f, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
zoom = float(sys.argv[6]) if len(sys.argv) > 6 else 1.0
bg = look.ICE if len(sys.argv) > 7 and sys.argv[7] == "ice" else look.SNOW
tint = tuple(float(x) for x in sys.argv[8].split(",")) if len(sys.argv) > 8 else (0.25, 0.9, 1.0)
t, ox, oy = look.composite(raw, anim, d, f, 128, bg, tint)
arr = np.asarray(t.convert("RGB")).astype(int)
m = (abs(arr - np.array(bg)).sum(2) > 12)
ys, xs = np.where(m)
t = t.crop((xs.min() - 8, ys.min() - 8, xs.max() + 8, ys.max() + 8))
if zoom != 1:
    t = t.resize((int(t.size[0] * zoom), int(t.size[1] * zoom)), Image.LANCZOS)
t.convert("RGB").save(out)
print(out, t.size)
