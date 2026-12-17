"""Look-development sheet for the Glacier Hulk HD renders: each colour frame
with its shadow (behind, at the game's opacity) and its glow (tinted,
additive) composited the way the game draws them, aligned on the unit's
ground origin, on Aquilo snow and on dark ice, at sheet density x zoom.
    python3 look.py <raw_dir> <out.png> [zoom] [glow_tint r,g,b] [fpx] [grey]
zoom 1 = the colour sheet's own density (128 px per tile = game zoom 4).
grey: also a greyscale row (the squint test for form)."""
import os, sys, glob
from PIL import Image, ImageChops, ImageDraw, ImageOps
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hpost as post

SNOW, ICE = (205, 216, 226), (52, 62, 76)
SHADOW_OPACITY = 0.5


def composite(raw, anim, d, f, fpx, bg, tint=(0.25, 0.9, 1.0), glow_k=1.0):
    """One frame on a background: returns (image, origin x, origin y)."""
    lay = {}
    for ps in ("color", "glow", "shadow"):
        p = os.path.join(raw, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))
        if os.path.exists(p):
            lay[ps] = post.load(raw, ps + "-" + anim, d, f, fpx)
    col, ox, oy = lay["color"]
    # a canvas holding every layer, aligned on the origin
    x0 = min(-o[1] for o in lay.values())
    y0 = min(-o[2] for o in lay.values())
    x1 = max(o[0].size[0] - o[1] for o in lay.values())
    y1 = max(o[0].size[1] - o[2] for o in lay.values())
    W, H = int(x1 - x0) + 1, int(y1 - y0) + 1
    t = Image.new("RGBA", (W, H), (*bg, 255))

    def put(im, oxx, oyy):
        return (int(round(-x0 - oxx)), int(round(-y0 - oyy)))
    if "shadow" in lay:
        s, sx, sy = lay["shadow"]
        s2 = s.copy()
        s2.putalpha(s2.getchannel("A").point(lambda a: int(a * SHADOW_OPACITY)))
        t.alpha_composite(s2, put(s2, sx, sy))
    t.alpha_composite(col, put(col, ox, oy))
    if "glow" in lay:
        g, gx, gy = lay["glow"]
        a = g.getchannel("A")
        add = Image.merge("RGB", [a.point(lambda v, k=k: int(min(255, v * k * glow_k))) for k in tint])
        layer = Image.new("RGB", t.size, (0, 0, 0))
        layer.paste(add, put(g, gx, gy))
        t = Image.merge("RGBA", (*ImageChops.add(t.convert("RGB"), layer).split(), Image.new("L", t.size, 255)))
    return t, -x0, -y0


def main():
    raw, out = sys.argv[1], sys.argv[2]
    zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    tint = tuple(float(x) for x in sys.argv[4].split(",")) if len(sys.argv) > 4 and sys.argv[4] != "-" else (0.25, 0.9, 1.0)
    fpx = int(sys.argv[5]) if len(sys.argv) > 5 else 128
    grey = len(sys.argv) > 6 and sys.argv[6] == "grey"
    tiles = []
    for p in sorted(glob.glob(os.path.join(raw, "color-*.png"))):
        name = os.path.basename(p)[6:-4]
        anim, d, f = name.rsplit("_", 2)
        row = []
        for bg in (SNOW, ICE):
            t, _, _ = composite(raw, anim, int(d), int(f), fpx, bg, tint)
            row.append(t)
        if grey:
            row.append(ImageOps.grayscale(row[0].convert("RGB")).convert("RGBA"))
        for t in row:
            t2 = t.resize((int(t.size[0] * zoom), int(t.size[1] * zoom)), Image.LANCZOS) if zoom != 1 else t
            ImageDraw.Draw(t2).text((4, 4), name, fill=(255, 60, 60, 255))
            tiles.append(t2)
    W = max(t.size[0] for t in tiles)
    H = max(t.size[1] for t in tiles)
    cols = 3 if grey else 4
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (W * cols, H * rows), (90, 90, 90))
    for i, t in enumerate(tiles):
        sheet.paste(t.convert("RGB"), ((i % cols) * W, (i // cols) * H))
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
