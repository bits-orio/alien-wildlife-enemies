"""16-direction contact sheet, old fly against the new HD fly (calm and mad),
flying frame 0, at zoom 2 (64 px per tile), Gleba ground.
    python3 contact.py <raw_dir> <out.png>"""
import os, sys
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fpost, lineup

RAW, OUT = sys.argv[1:3]
PPT = 64
UP = 2.31


def new_cell(d, gk, w=4.6, h=4.2):
    W, H = int(w * PPT), int(h * PPT)
    c = lineup.ground_tile((W, H), PPT)
    gx, gy = W * 0.4, H * 0.32 + UP * PPT
    for key in ("shadow", "color"):
        im, ox, oy = fpost.load(RAW, key + "-fly", d, 0, PPT)
        if key == "shadow":
            im.putalpha(im.getchannel("A").point(lambda v: int(v * 0.6)))
        L = Image.new("RGBA", c.size)
        L.paste(im, (int(gx - ox), int(gy - oy)))
        c.alpha_composite(L)
    g, lx, ly = fpost.load(RAW, gk + "-fly", d, 0, PPT)
    L = Image.new("RGBA", c.size)
    L.paste(g, (int(gx - lx), int(gy - ly)))
    return fpost.add_glow(c, L).convert("RGB")


def old_cell(d, w=4.6, h=4.2):
    o = lineup.old_fly("fly", d, 0, PPT, 0.0)
    c = lineup.ground_tile(o.size, PPT)
    c.alpha_composite(o)
    gx, gy = o.size[0] // 2 - int(0.6 * PPT), int(o.size[1] * 0.75)
    W, H = int(w * PPT), int(h * PPT)
    x0, y0 = int(gx - W * 0.4), int(gy - H * 0.32 - UP * PPT)
    return c.crop((x0, y0, x0 + W, y0 + H)).convert("RGB")


rows = [("old", lambda d: old_cell(d)), ("new calm", lambda d: new_cell(d, "glowcalm")), ("new mad", lambda d: new_cell(d, "glow"))]
cells = {}
for name, fn in rows:
    for d in range(16):
        cells[name, d] = fn(d)
cw, ch = cells["old", 0].size
sheet = Image.new("RGB", (cw * 8, (ch + 16) * 6 + 24), (30, 32, 26))
dr = ImageDraw.Draw(sheet)
dr.text((6, 6), "Bloat Fly: old (top of each pair) vs HD calm and mad, 16 directions, flying frame 0, zoom 2 (64 px/tile), shadows included", fill=(240, 236, 214))
y = 24
for half in (0, 1):
    for name, _ in rows:
        for i in range(8):
            d = half * 8 + i
            sheet.paste(cells[name, d], (i * cw, y + 16))
            dr.text((i * cw + 4, y + 2), "%s dir %d" % (name, d), fill=(240, 236, 214))
        y += ch + 16
sheet.save(OUT)
print(OUT, sheet.size)
