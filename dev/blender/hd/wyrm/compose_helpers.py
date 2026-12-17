"""Shared compositing helpers for the wyrm review images."""
import os, re
from PIL import Image, ImageDraw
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


