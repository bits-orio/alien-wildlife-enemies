"""Contact sheet of raw frames, stretched to the in-game oblique look and laid
on a floor-coloured tile so they read as in game.
    python3 fl3_contact.py <out.png> <cols> <scale> <glob> [<glob2> ...]
A glow frame next to its colour frame (same name with _glow_) is added on top
(as the game does, additive) when FL_GLOW=1."""
import glob, math, os, sys
from PIL import Image, ImageChops, ImageDraw

out, cols, scale = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
files = []
for g in sys.argv[4:]:
    files += sorted(glob.glob(g))
SS = 1.5
FLOOR = tuple(int(x) for x in os.environ.get("FL_FLOOR", "92,62,50").split(","))
ims = []
for f in files:
    im = Image.open(f).convert("RGBA")
    W, H = round(im.size[0] / SS), round(im.size[1] * math.sqrt(2) / SS)
    im = im.resize((round(W * scale), round(H * scale)), Image.LANCZOS)
    bg = Image.new("RGBA", im.size, FLOOR + (255,))
    bg.alpha_composite(im)
    gf = f.replace("_color_", "_glow_")
    if os.environ.get("FL_GLOW") and gf != f and os.path.exists(gf):
        g = Image.open(gf).convert("RGB").resize(im.size, Image.LANCZOS)
        bg = Image.merge("RGBA", (*ImageChops.add(bg.convert("RGB"), g).split(), Image.new("L", im.size, 255)))
    d = ImageDraw.Draw(bg)
    d.text((4, 2), os.path.basename(f).replace(".png", "")[-14:], fill=(255, 255, 255, 200))
    ims.append(bg)
w = max(i.size[0] for i in ims)
h = max(i.size[1] for i in ims)
rows = math.ceil(len(ims) / cols)
sheet = Image.new("RGB", (cols * w, rows * h), FLOOR)
for k, im in enumerate(ims):
    sheet.paste(im.convert("RGB"), ((k % cols) * w, (k // cols) * h))
sheet.save(out)
print(out, sheet.size)
