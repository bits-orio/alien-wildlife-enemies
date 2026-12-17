"""Palette round sheets: hd/review/stalker-palette-{A,B,C}.png and
stalker-palettes.png, with the saturation measure printed on each.
    python3 palettes.py <palette_render_dir> <review_dir>
Each palette sheet: calm (left) and mad (right) at the game camera, 128 px per
tile, beside the vanilla big stomper head at the same on-screen scale.
"""
import os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import spost
from compare import font, stomper_head
from saturation import measure, vanilla

NAMES = {"A": "A (recommended): jewel beetle - olive-gold, teal, blue-violet; plum membranes; green mire mud; ochre-coral chimneys",
         "B": "B: emerald and copper, teal-blue flanks; magenta membranes; olive mud; violet chimneys with gold rims",
         "C": "C: oil-slick violet - blue-violet and magenta with gold edges; teal mud; lime chimneys"}

src, rev = sys.argv[1], sys.argv[2]
van = vanilla()
vb = van["vanilla biter (run sheet 1, untinted base)"]
sheets = []
lines = []
for tag in "ABC":
    p = os.path.join(src, "palette-%s.png" % tag)
    if not os.path.exists(p):
        continue
    im = Image.open(p).convert("RGBA")
    med, grey, n = measure(Image.open(os.path.join(src, "palette-%s-alpha.png" % tag)))
    st = stomper_head(40, 128, 1.6)
    bb = st.getbbox()
    st = st.crop(bb)
    W = im.size[0] + st.size[0] + 60
    H = max(im.size[1], st.size[1]) + 120
    sheet = spost.floor((W, H))
    sheet.alpha_composite(im, (0, 120))
    sheet.alpha_composite(st, (im.size[0] + 40, 120 + (im.size[1] - st.size[1]) // 2))
    d = ImageDraw.Draw(sheet)
    txt = "Palette %s   |   median saturation %.2f, near-grey %.1f %%   (vanilla biter %.2f / %.1f %%)" % (NAMES[tag], med, grey * 100, vb[0], vb[1] * 100)
    d.text((20, 14), txt, fill=(255, 255, 255, 255), font=font(38), stroke_width=4, stroke_fill=(0, 0, 0, 255))
    d.text((20, 66), "calm (left), mad (right), game camera at 128 px per tile; vanilla big stomper head at the same scale", fill=(255, 255, 255, 255), font=font(30), stroke_width=3, stroke_fill=(0, 0, 0, 255))
    out = os.path.join(rev, "stalker-palette-%s.png" % tag)
    sheet.convert("RGB").save(out)
    sheets.append(sheet)
    lines.append("%s median S %.3f near-grey %.1f %%" % (tag, med, grey * 100))
    print(out, sheet.size, lines[-1], flush=True)
if sheets:
    w = 1800
    sm = [s.resize((w, round(s.size[1] * w / s.size[0])), Image.LANCZOS) for s in sheets]
    strip = Image.new("RGBA", (w * len(sm), max(s.size[1] for s in sm)), (20, 20, 20, 255))
    for i, s in enumerate(sm):
        strip.paste(s, (i * w, 0))
    strip.convert("RGB").save(os.path.join(rev, "stalker-palettes.png"))
    print(os.path.join(rev, "stalker-palettes.png"), strip.size)
for k, (m, g, n) in van.items():
    lines.append("%s median S %.3f near-grey %.1f %%" % (k, m, g * 100))
open(os.path.join(src, "saturation.txt"), "w").write("\n".join(lines) + "\n")
