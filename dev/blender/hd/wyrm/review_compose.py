"""Compose the review images from wyrm_hd.py's review renders.

    python3 review_compose.py <review_render_dir> <out_dir>

writes <out_dir>/wyrm-review.png (calm and hunting chains at the Factorio
camera on Vulcanus ground at zoom 2, and the 3/4 close-up) and
<out_dir>/wyrm-vs-vanilla.png (the calm chain at true sheet density, 128 px
per tile, beside the small and medium demolisher's head and segment at the
same density, same ground, colour plus shadow; a greyscale copy below).
"""
import os, re, sys
from PIL import Image, ImageDraw, ImageOps

src, out = sys.argv[1], sys.argv[2]
LS = os.path.expanduser("~/factorio/data/space-age/graphics/entity/lavaslug/")
GROUND = os.path.expanduser("~/factorio/data/space-age/graphics/terrain/vulcanus/volcanic-ash-dark.png")
SHADOW_ALPHA = 0.55
RAW_PPT = 128.0


def floor(w, h, ppt):
    g = Image.open(GROUND).convert("RGBA")
    tile = g.crop((0, 320, 1024, 576))       # the atlas' fully opaque band (big variations)
    k = ppt / 64.0          # terrain at 64 px/tile
    tile = tile.resize((max(8, int(tile.width * k)), max(8, int(tile.height * k))), Image.LANCZOS)
    cv = Image.new("RGBA", (w, h), (46, 42, 40, 255))
    for yy in range(0, h, tile.height):
        for xx in range(0, w, tile.width):
            cv.paste(tile, (xx, yy))
    return cv


def catcher_on_floor(img, cv):
    """Shadow catcher render: alpha holds shadow and body; darken the floor by
    the shadow part at vanilla's shadow opacity, then the body over it."""
    cv = cv.copy()
    a = img.getchannel("A")
    # shadow-only pixels are black with partial alpha; scale them like the engine's shadow opacity
    r, g, b, _ = img.split()
    body = img.copy()
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    lum = Image.merge("RGB", (r, g, b)).convert("L")
    # pixels that are (near) black with alpha are shadow
    is_sh = Image.eval(lum, lambda v: 255 if v < 3 else 0)
    sa = Image.composite(a, Image.new("L", a.size, 0), is_sh).point(lambda v: int(v * SHADOW_ALPHA / 0.95))
    sh.putalpha(sa)
    ba = Image.composite(Image.new("L", a.size, 0), a, is_sh)
    body.putalpha(ba)
    cv.alpha_composite(sh)
    cv.alpha_composite(body)
    return cv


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


def vanilla(cv, stem, scale, d128, gx, gy, ppt):
    k = ppt * scale / 32.0
    for s, is_sh in ((stem + "-shadow", True), (stem, False)):
        im, sx, sy = vframe(s, d128)
        if is_sh:
            a = im.getchannel("A").point(lambda v: int(v * SHADOW_ALPHA))
            im = Image.new("RGBA", im.size, (0, 0, 0, 0))
            im.putalpha(a)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        ox, oy = sx / 32.0 * scale * 2 * ppt, sy / 32.0 * scale * 2 * ppt
        cv.alpha_composite(im, (int(round(gx + ox - im.width / 2)), int(round(gy + oy - im.height / 2))))


def label(cv, xy, text):
    d = ImageDraw.Draw(cv)
    d.text((xy[0] + 1, xy[1] + 1), text, fill=(0, 0, 0, 255))
    d.text(xy, text, fill=(236, 226, 206, 255))


os.makedirs(out, exist_ok=True)
# ── review sheet ────────────────────────────────────────────────────────────
calm = Image.open(os.path.join(src, "chain_calm.png")).convert("RGBA")
mad = Image.open(os.path.join(src, "chain_mad.png")).convert("RGBA")
close = Image.open(os.path.join(src, "closeup_calm.png")).convert("RGBA")
Z2 = 64.0
k = Z2 / RAW_PPT
rows = []
for name, im in (("calm (zoom 2)", calm), ("hunting (zoom 2)", mad)):
    imr = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    cv = catcher_on_floor(imr, floor(imr.width, imr.height, Z2))
    label(cv, (8, 6), "Magma Wyrm HD, " + name + ", Factorio camera, vanilla-matched sun; glow as the game tints it")
    rows.append(cv)
cbg = Image.new("RGBA", close.size, (40, 36, 34, 255))
cbg.alpha_composite(close)
cw = rows[0].width
cl = cbg.resize((cw, round(cbg.height * cw / cbg.width)), Image.LANCZOS)
label(cl, (8, 6), "three-quarter close-up (calm)")
Ht = sum(r.height for r in rows) + cl.height
sheet = Image.new("RGB", (cw, Ht))
y = 0
for r in rows + [cl]:
    sheet.paste(r.convert("RGB"), (0, y))
    y += r.height
sheet.save(os.path.join(out, "wyrm-review.png"))

# ── vs vanilla at 128 px/tile ───────────────────────────────────────────────
ppt = RAW_PPT
bb = calm.getchannel("A").getbbox()
x0 = bb[0] + int((bb[2] - bb[0]) * 0.42)   # the front of the chain: head and five segments
part = calm.crop((x0, max(0, bb[1] - 40), min(calm.width, bb[2] + 40), min(calm.height, bb[3] - int((bb[3] - bb[1]) * 0.25))))
W = max(part.width, int(ppt * 15.5))
rowh = int(ppt * 7.0)
cv = floor(W, part.height + 2 * rowh, ppt)
top = catcher_on_floor(part, cv.crop((0, 0, part.width, part.height)))
cv.paste(top, (0, 0))
label(cv, (10, 8), "Magma Wyrm HD (calm): segments rise in an arch and overlap, ground shadow offset east by the height; 128 px per tile (= zoom 4)")
d128 = 32   # east
gy = part.height + rowh * 0.6
vanilla(cv, "lavaslug-head", 0.25, d128, ppt * 3.0, gy, ppt)
vanilla(cv, "lavaslug-segment", 0.5 * 0.5 * 1.36, d128, ppt * 8.5, gy, ppt)
label(cv, (10, part.height + 8), "vanilla small demolisher: head, body segment (same density, same floor, colour + shadow)")
gy = part.height + rowh * 1.62
vanilla(cv, "lavaslug-head", 0.375, d128, ppt * 3.8, gy, ppt)
vanilla(cv, "lavaslug-segment", 0.5 * 0.75 * 1.36, d128, ppt * 11.0, gy, ppt)
label(cv, (10, part.height + rowh + 8), "vanilla medium demolisher: head, body segment")
grey = ImageOps.grayscale(cv.convert("RGB")).convert("RGB")
gw = W // 2
grey = grey.resize((gw, round(grey.height * gw / W)), Image.LANCZOS)
final = Image.new("RGB", (W, cv.height + grey.height), (20, 18, 17))
final.paste(cv.convert("RGB"), (0, 0))
final.paste(grey, (0, cv.height))
label(final, (10, cv.height + 6), "the same in greyscale (form check)")
final.save(os.path.join(out, "wyrm-vs-vanilla.png"))
print("wrote", os.path.join(out, "wyrm-review.png"), os.path.join(out, "wyrm-vs-vanilla.png"))

# ── 2x surface crop: shell detail against the demolisher's rock hide ────────
ppt2 = RAW_PPT * 2
bb = calm.getchannel("A").getbbox()
cx = bb[0] + int((bb[2] - bb[0]) * 0.6)
cy = bb[1] + int((bb[3] - bb[1]) * 0.42)
half_w, half_h = int(RAW_PPT * 1.6), int(RAW_PPT * 1.1)
wc = calm.crop((cx - half_w, cy - half_h, cx + half_w, cy + half_h))
wc = wc.resize((wc.width * 2, wc.height * 2), Image.LANCZOS)
wbg = floor(wc.width, wc.height, ppt2)
wbg = catcher_on_floor(wc, wbg)
vbg = floor(wc.width, wc.height, ppt2)
vanilla(vbg, "lavaslug-segment", 0.5 * 0.5 * 1.36, 32, wc.width * 0.55, wc.height * 0.95, ppt2)
pair = Image.new("RGB", (wc.width * 2 + 16, wc.height), (20, 18, 17))
pair.paste(wbg.convert("RGB"), (0, 0))
pair.paste(vbg.convert("RGB"), (wc.width + 16, 0))
label(pair, (10, 8), "Magma Wyrm shell, 2x crop (256 px per tile)")
label(pair, (wc.width + 26, 8), "vanilla small demolisher segment, same 256 px per tile")
pair.save(os.path.join(out, "wyrm-surface-2x.png"))
print("wrote", os.path.join(out, "wyrm-surface-2x.png"))
