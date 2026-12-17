"""Review 2 comparison at true game scale: the round-7 harrier in game today,
the review-1 HD model, the review-2 dragon-wing model (calm and hunting) and
a vanilla medium spitter, all facing the same way on Aquilo ice, at zoom 1
and zoom 2, plus the review-2 wingbeat (every run frame) at zoom 2.
    python3 r2compare.py <r1_raw> <r2_raw> <out.png> <dir16> <r1_frame> <r2_frame> [flap_raw]"""
import os, sys
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hpost
import lineup as LU
from look import ground, CALM, HUNT

r1, r2, out, d = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
f1, f2 = int(sys.argv[5]), int(sys.argv[6])
flap_raw = sys.argv[7] if len(sys.argv) > 7 else r2


def panel(zoom):
    ppt = 32 * zoom
    sp = 5.4
    labels = ("in game today", "review 1", "review 2 calm", "review 2 hunting", "medium spitter")
    W, H = int(sp * len(labels) * ppt), int(5.2 * ppt)
    c = ground("ice-smooth.png", (W, H), ppt)
    gy = int(3.8 * ppt)
    xs = [int((0.5 + i) * sp * ppt) - int(0.5 * ppt) for i in range(len(labels))]
    LU.old_harrier(c, d, 0, xs[0], gy, ppt)
    LU.new_harrier(c, r1, d, f1, xs[1], gy, ppt, CALM)
    LU.new_harrier(c, r2, d, f2, xs[2], gy, ppt, CALM)
    LU.new_harrier(c, r2, d, f2, xs[3], gy, ppt, HUNT)
    LU.spitter(c, d, xs[4], gy, ppt)
    dr = ImageDraw.Draw(c)
    for x, t in zip(xs, labels):
        dr.text((x - int(1.6 * ppt), 4 + 12 * (zoom == 1) * (labels.index(t) % 2)), "%s, zoom %d" % (t, zoom), fill=(255, 70, 70, 255))
    return c


def flap_strip(zoom=2):
    ppt = 32 * zoom
    n = len([1 for f in range(32) if os.path.exists(hpost.raw_path(flap_raw, "color", "run", d, f))])
    sp = 4.6
    W, H = int(sp * n * ppt), int(4.4 * ppt)
    c = ground("ice-smooth.png", (W, H), ppt)
    dr = ImageDraw.Draw(c)
    for f in range(n):
        x = int((0.5 + f) * sp * ppt) - int(0.6 * ppt)
        LU.new_harrier(c, flap_raw, d, f, x, int(3.2 * ppt), ppt, CALM)
        dr.text((x - int(1.4 * ppt), 4), "run frame %d of %d, zoom %d" % (f + 1, n, zoom), fill=(255, 70, 70, 255))
    return c


parts = [panel(2), panel(1), flap_strip(2)]
Wt = max(p.size[0] for p in parts)
sheet = Image.new("RGB", (Wt, sum(p.size[1] for p in parts)), (28, 30, 36))
y = 0
for p in parts:
    sheet.paste(p.convert("RGB"), (0, y))
    y += p.size[1]
sheet.save(out)
print(out, sheet.size)
