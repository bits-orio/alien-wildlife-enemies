"""Game-scale check: raw wyrm renders beside the vanilla small and medium
demolisher (head and a body segment) facing the same way, colour over
shadow, on Vulcanus ground, at a chosen px per tile (64 = zoom 2).

    python3 lineup_wyrm.py <raw_dir> <out.png> <part:dir,...> [px_per_tile] [dirs]

raw_dir holds <part>/c_####.png and s_####.png plus <part>.json (wyrm_hd.py).
Vanilla: __space-age__/graphics/entity/lavaslug (128 directions); sprite
scales from space-age enemies.lua: head 0.5*scale, segment 0.5*seg*scale,
small scale 0.5, medium 0.75, segment factor 1.36.
"""
import json, os, re, sys
from PIL import Image, ImageDraw, ImageFilter

LS = os.path.expanduser("~/factorio/data/space-age/graphics/entity/lavaslug/")
GROUND = os.path.expanduser("~/factorio/data/space-age/graphics/terrain/vulcanus/volcanic-ash-dark.png")
raw, out, spec = sys.argv[1], sys.argv[2], sys.argv[3]
PPT = float(sys.argv[4]) if len(sys.argv) > 4 else 64.0
DIRS = int(sys.argv[5]) if len(sys.argv) > 5 else 48
SHADOW_ALPHA = 0.55


def lua_geom(stem):
    t = open(LS + stem + ".lua").read()
    g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", t).group(1))
    sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", t)
    return g("width"), g("height"), g("line_length"), g("lines_per_file"), float(sh.group(1)), float(sh.group(2))


def vframe(stem, d128):
    w, h, ll, lpf, sx, sy = lua_geom(stem)
    fi = d128 // (ll * lpf)
    k = d128 % (ll * lpf)
    im = Image.open(LS + "%s-%d.png" % (stem, fi + 1)).convert("RGBA")
    x, y = (k % ll) * w, (k // ll) * h
    return im.crop((x, y, x + w, y + h)), sx, sy


def shadow_rgba(im, alpha=SHADOW_ALPHA):
    a = im.getchannel("A") if im.mode in ("RGBA", "LA") else im.convert("L")
    if im.mode == "LA":
        a = im.getchannel("A")
    a = a.point(lambda v: int(v * alpha))
    blk = Image.new("RGBA", im.size, (0, 0, 0, 0))
    blk.putalpha(a)
    return blk


def place(canvas, im, cx, cy):
    canvas.alpha_composite(im, (int(round(cx - im.width / 2)), int(round(cy - im.height / 2))))


def vanilla(canvas, stem, scale, d128, gx, gy):
    """Draw vanilla colour+shadow with its ground origin at gx, gy."""
    k = PPT * scale / 32.0          # sheet px -> output px
    for s, is_sh in ((stem + "-shadow", True), (stem, False)):
        im, sx, sy = vframe(s, d128)
        if is_sh:
            im = shadow_rgba(im)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        # shift: by_pixel at 32 px/tile, multiplied by scale*2 (multiply_shift)
        ox, oy = sx / 32.0 * scale * 2 * PPT, sy / 32.0 * scale * 2 * PPT
        place(canvas, im, gx + ox, gy + oy)


def ours(canvas, part, d, gx, gy, sc=1.0):
    m = json.load(open(os.path.join(raw, part + ".json")))
    px = m["px"]
    k = PPT / px * sc
    f = d + 1
    sp = os.path.join(raw, part, "s_%04d.png" % f)
    if os.path.exists(sp):
        s = Image.open(sp).convert("RGBA")
        ks = PPT / m["spx"] * sc
        s = shadow_rgba(s).resize((round(s.width * ks), round(s.height * ks)), Image.LANCZOS)
        # shadow frame centre is sx east of the origin, at ground level
        place(canvas, s, gx + m["sx"] * PPT * sc, gy)
    c = Image.open(os.path.join(raw, part, "c_%04d.png" % f)).convert("RGBA")
    c = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS)
    c = c.filter(ImageFilter.UnsharpMask(radius=0.6, percent=60, threshold=2))
    place(canvas, c, gx, gy - m["cu"] * PPT * sc)


items = [(p.split(":")[0], int(p.split(":")[1])) for p in spec.split(",")]
cell = PPT * 5.2
W = int(cell * 5)
rows = len(items)
Hh = int(cell * rows)
g = Image.open(GROUND).convert("RGBA")
canvas = Image.new("RGBA", (W, Hh), (46, 42, 40, 255))
gt = g.crop((0, 320, 1024, 576))
gt = gt.resize((max(8, int(gt.width * PPT / 64)), max(8, int(gt.height * PPT / 64))))
for y in range(0, Hh, gt.height):
    for x in range(0, W, gt.width):
        canvas.paste(gt, (x, y))
dr = ImageDraw.Draw(canvas)
for r, (part, d) in enumerate(items):
    gy = cell * r + cell * 0.6
    d128 = round(d * 128 / DIRS) % 128
    ours(canvas, part, d, cell * 0.55, gy)
    vanilla(canvas, "lavaslug-head", 0.25, d128, cell * 1.6, gy)
    vanilla(canvas, "lavaslug-segment", 0.5 * 0.5 * 1.36, d128, cell * 2.65, gy)
    vanilla(canvas, "lavaslug-head", 0.375, d128, cell * 3.65, gy)
    vanilla(canvas, "lavaslug-segment", 0.5 * 0.75 * 1.36, d128, cell * 4.6, gy + cell * 0.05)
    dr.text((6, cell * r + 6), "wyrm %s d%d | small demolisher head, segment | medium head, segment   (%d px/tile)" % (part, d, PPT),
            fill=(230, 220, 200, 255))
canvas.convert("RGB").save(out)
print(out, canvas.size)
