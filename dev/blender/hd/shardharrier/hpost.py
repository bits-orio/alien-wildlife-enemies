"""Raw Blender frames of the HD Shard Harrier -> game-projection images.

Raw frames: <raw>/<pass>-<anim>_<dd>_<ff>.png, with canvas files written by
harrier.py: canvas.txt (colour and glow), canvas-shadow.txt, and the
-corpse variants. Each holds "w h cy rpx cx": canvas width in tiles and height
in camera-up units x sqrt 2 (acommon's convention), its centre cy/sqrt 2
tiles up on screen and cx tiles east of the unit's ground position, raw px
per tile. Plain orthographic projection: a point z up shows 0.707 z up.

load() returns the frame at fpx sheet px per tile with the pixel of the
unit's ground position. Passes: color as rendered; glow -> white with the
glow luminance as alpha (the prototype tints it); shadow -> black with the
catcher's alpha.
"""
import os
from PIL import Image, ImageChops, ImageFilter

ALPHA_FLOOR = 6
SQ2 = 2 ** 0.5


def canvas(raw, ps, anim):
    name = "canvas%s%s.txt" % ("-corpse" if anim == "corpse" else "", "-shadow" if ps == "shadow" else "")
    v = open(os.path.join(raw, name)).read().split()
    return float(v[0]), float(v[1]), float(v[2]), int(v[3]), float(v[4])


def raw_path(raw, ps, anim, d, f):
    return os.path.join(raw, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))


def load(raw, ps, anim, d, f, fpx):
    w, h, cy, rpx, cx = canvas(raw, ps, anim)
    im = Image.open(raw_path(raw, ps, anim, d, f)).convert("RGBA")
    # plain orthographic 45 deg camera, square pixels: scale uniformly, never
    # stretch (DETAIL-METHOD.md section 1); the raw covers h / sqrt 2 tiles
    W, H = round(w * fpx), round(h / SQ2 * fpx)
    if ps == "glow":
        r, g, b, a = im.split()
        lum = Image.merge("RGB", (r, g, b)).convert("L")
        lum = ImageChops.multiply(lum, a)
        # a touch of bloom so the glow reads at sprite size
        bloom = lum.filter(ImageFilter.GaussianBlur(radius=max(1, rpx / 64)))
        lum = ImageChops.add(lum, ImageChops.multiply(bloom, Image.new("L", lum.size, 110)))
        im = Image.merge("RGBA", (Image.new("L", lum.size, 255),) * 3 + (lum,))
    elif ps == "shadow":
        a = im.getchannel("A")
        im = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a,))
    a = im.getchannel("A").point(lambda v: 0 if v < ALPHA_FLOOR else v)
    im.putalpha(a)
    im = im.resize((W, H), Image.LANCZOS)
    if ps == "color":
        im = sharpen(im)
    ox, oy = W / 2 - cx * fpx, H / 2 + cy / SQ2 * fpx
    return im, ox, oy


def sharpen(im, radius=0.6, percent=55):
    """Light unsharp mask on premultiplied colour (no dark fringe at the
    silhouette); alpha untouched (HD-SPEC: Lanczos plus a light unsharp)."""
    import numpy as np
    a = np.asarray(im).astype(np.float32) / 255.0
    al = a[..., 3:4]
    pm = Image.fromarray((a[..., :3] * al * 255).round().astype("uint8"), "RGB")
    pm = pm.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=1))
    rgb = np.asarray(pm).astype(np.float32) / 255.0
    rgb = np.where(al > 0.004, rgb / np.maximum(al, 0.004), 0.0).clip(0, 1)
    out = np.concatenate([rgb, al], axis=2)
    return Image.fromarray((out * 255).round().astype("uint8"), "RGBA")


def bbox(im, thr=2):
    return im.getchannel("A").point(lambda a: 255 if a > thr else 0).getbbox()


def tinted(im, tint):
    """Multiply an RGBA image's colour by tint (r, g, b), as the engine does."""
    r, g, b, a = im.split()
    r = r.point(lambda v: int(v * tint[0]))
    g = g.point(lambda v: int(v * tint[1]))
    b = b.point(lambda v: int(v * tint[2]))
    return Image.merge("RGBA", (r, g, b, a))


def compose(raw, anim, d, f, ppt, tint=(1, 1, 1), glow=None, shadow_alpha=0.5, bg=None, size=None, origin=None):
    """Game-like composite of one frame at ppt screen px per tile: shadow
    (multiplied, its alpha scaled like the engine's shadow opacity), colour
    with the body tint, glow added with its tint (r, g, b, a). Returns
    (image, origin_px). bg: an RGBA image to draw on (its size and the
    origin pixel given)."""
    col, cox, coy = load(raw, "color", anim, d, f, ppt)
    layers = [(col, cox, coy, "color")]
    if os.path.exists(raw_path(raw, "shadow", anim, d, f)):
        s, sx, sy = load(raw, "shadow", anim, d, f, ppt)
        layers.insert(0, (s, sx, sy, "shadow"))
    if glow and os.path.exists(raw_path(raw, "glow", anim, d, f)):
        g, gx, gy = load(raw, "glow", anim, d, f, ppt)
        layers.append((g, gx, gy, "glow"))
    if bg is None:
        W = max(l[0].size[0] for l in layers) + 2 * ppt
        H = max(l[0].size[1] for l in layers) + 2 * ppt
        bg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        origin = (W // 2 - ppt, int(H * 0.7))
    out = bg.copy()
    for im, ox, oy, kind in layers:
        pos = (int(round(origin[0] - ox)), int(round(origin[1] - oy)))
        if kind == "shadow":
            a = im.getchannel("A").point(lambda v: int(v * shadow_alpha))
            im = Image.merge("RGBA", (Image.new("L", im.size, 0),) * 3 + (a,))
            out.alpha_composite(im, pos)
        elif kind == "color":
            out.alpha_composite(tinted(im, tint) if tint != (1, 1, 1) else im, pos)
        else:
            a = im.getchannel("A")
            add = Image.new("RGB", out.size, (0, 0, 0))
            k = glow[3] if len(glow) > 3 else 1.0
            gl = Image.merge("RGB", [a.point(lambda v, c=c: int(v * c * k)) for c in glow[:3]])
            add.paste(gl, pos)
            rgb = ImageChops.add(out.convert("RGB"), add)
            out = Image.merge("RGBA", (*rgb.split(), out.getchannel("A")))
    return out, origin
