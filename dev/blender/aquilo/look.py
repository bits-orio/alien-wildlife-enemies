"""Look-development sheet: raw frames stretched to the game projection, on an
Aquilo snow background (and a dark cave one), enlarged for inspection.
    python3 look.py <raw_dir> <out.png> [zoom] [glow_tint r,g,b]
Every color-*.png in raw_dir is shown, with its glow (tinted) and shadow
composited when present, the way the game would draw the layers."""
import os, sys, glob
from PIL import Image, ImageChops, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apost as post

raw, out = sys.argv[1], sys.argv[2]
zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
tint = tuple(float(x) for x in sys.argv[4].split(",")) if len(sys.argv) > 4 else (0.25, 0.9, 1.0)
FPX = 64
SNOW, CAVE = (214, 226, 236), (38, 44, 56)


def layer(ps, anim, d, f):
    p = os.path.join(raw, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))
    if not os.path.exists(p):
        return None
    im, _, _ = post.load(raw, ps + "-" + anim, d, f, FPX)
    return im


tiles = []
for p in sorted(glob.glob(os.path.join(raw, "color-*.png"))):
    name = os.path.basename(p)[6:-4]
    anim, d, f = name.rsplit("_", 2)
    d, f = int(d), int(f)
    col = layer("color", anim, d, f)
    glow = layer("glow", anim, d, f)
    sh = layer("shadow", anim, d, f)
    for bg in (SNOW, CAVE):
        t = Image.new("RGBA", col.size, (*bg, 255))
        if sh is not None:
            s2 = sh.copy()
            s2.putalpha(s2.getchannel("A").point(lambda a: int(a * 0.6)))
            t.alpha_composite(s2)
        t.alpha_composite(col)
        if glow is not None:
            a = glow.getchannel("A")
            add = Image.merge("RGB", [a.point(lambda v, k=k: int(v * k)) for k in tint])
            t = Image.merge("RGBA", (*ImageChops.add(t.convert("RGB"), add).split(), Image.new("L", t.size, 255)))
        t = t.resize((int(t.size[0] * zoom), int(t.size[1] * zoom)), Image.LANCZOS)
        ImageDraw.Draw(t).text((4, 4), name, fill=(255, 60, 60, 255))
        tiles.append(t)
W = max(t.size[0] for t in tiles)
H = max(t.size[1] for t in tiles)
cols = min(len(tiles), 6)
rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (W * cols, H * rows), (90, 90, 90))
for i, t in enumerate(tiles):
    sheet.paste(t.convert("RGB"), ((i % cols) * W, (i // cols) * H))
sheet.save(out)
print(out, sheet.size)
