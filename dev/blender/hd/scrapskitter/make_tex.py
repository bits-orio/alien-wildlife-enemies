"""Paint masks for the Scrap Skitter's plates (gold leaf glyphs and trim, as
on the vanilla Fulgoran scrap panels): writes plate_tex.png next to this file.

    python3 make_tex.py

Layout (UV, 0..1, v up): u 0..0.5 = the big cobalt plate, u 0.5..1 = the
maroon nose plate. Channels: R = gold-leaf glyph, G = gold trim line,
B = a panel line (pressed groove). Glyph shapes come from the family glyph
atlas (glyphs.png, red channel)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
N = 2048
atlas = np.asarray(Image.open(os.path.join(HERE, "glyphs.png")).convert("RGB"))[..., 0]


def cut(x0, y0, x1, y1):
    return Image.fromarray(atlas[y0:y1, x0:x1])


def paste_glyph(canvas, g, cx, cy, size, rot=0):
    g = g.rotate(rot, resample=Image.BICUBIC, expand=True)
    bb = g.getbbox()
    g = g.crop(bb)
    k = size / max(g.size)
    g = g.resize((max(1, int(g.size[0] * k)), max(1, int(g.size[1] * k))), Image.LANCZOS)
    canvas.paste(Image.fromarray(np.maximum(np.asarray(canvas.crop((cx - g.size[0] // 2, cy - g.size[1] // 2,
                                                                     cx - g.size[0] // 2 + g.size[0],
                                                                     cy - g.size[1] // 2 + g.size[1]))),
                                            np.asarray(g))),
                 (cx - g.size[0] // 2, cy - g.size[1] // 2))


R = Image.new("L", (N, N), 0)
Gc = Image.new("L", (N, N), 0)
B = Image.new("L", (N, N), 0)
H = N // 2
# image x = u * N, image y = (1 - v) * N
# ── cobalt plate (left half) ──
spiral = cut(130, 1560, 380, 1850)        # big spiral with a tail
cdot = cut(1230, 170, 1380, 320)          # C with a dot
curl2 = cut(600, 110, 760, 240)           # double curl
paste_glyph(R, spiral, int(0.25 * N) - 10, int(0.52 * N), 360, rot=-8)
paste_glyph(R, cdot, int(0.36 * N), int(0.30 * N), 130, rot=10)
paste_glyph(R, curl2, int(0.13 * N), int(0.27 * N), 150, rot=-20)
paste_glyph(R, curl2, int(0.12 * N), int(0.80 * N), 120, rot=200)
d = ImageDraw.Draw(Gc)
# gold border line inset from the plate edge, broken in places (worn)
ins = 0.085
x0, x1 = int(ins * H), int(H - ins * H)
y0, y1 = int(0.07 * N), int(N - 0.10 * N)
w = 22
d.line([(x0, y0), (x1, y0)], fill=255, width=w)
d.line([(x1, y0), (x1, y1)], fill=255, width=w)
d.line([(x0, y1), (x1, y1)], fill=255, width=w)
d.line([(x0, y0), (x0, y1)], fill=255, width=w)
# a second thin line just inside, Fulgoran style double trim on one side
d.line([(x0 + 50, y0 + 50), (x0 + 50, y1 - 50)], fill=255, width=9)
# panel groove across the plate a third from the rear
db = ImageDraw.Draw(B)
db.line([(0, int(0.74 * N)), (H, int(0.70 * N))], fill=255, width=14)
db.line([(int(0.39 * N), int(0.70 * N)), (int(0.40 * N), N)], fill=255, width=12)
# ── maroon nose plate (right half) ──
paste_glyph(R, cdot, H + H // 2, int(0.50 * N), 300, rot=90)
d.line([(H + 60, int(0.15 * N)), (N - 60, int(0.15 * N))], fill=255, width=20)
d.line([(H + 60, int(0.85 * N)), (N - 60, int(0.85 * N))], fill=255, width=20)

R = R.filter(ImageFilter.GaussianBlur(1.2))
Gc = Gc.filter(ImageFilter.GaussianBlur(1.2))
B = B.filter(ImageFilter.GaussianBlur(3.0))
Image.merge("RGB", (R, Gc, B)).save(os.path.join(HERE, "plate_tex.png"), optimize=True)
print("wrote plate_tex.png")
