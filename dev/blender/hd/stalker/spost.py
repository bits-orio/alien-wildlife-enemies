"""Raw Blender frames -> Factorio sheets and previews (Mire Stalker HD; forked
from the pilot's hdpost.py and the family's gleba/post.py).

Camera: a plain 45 deg orthographic view with square pixels; raw frames are
scaled uniformly, never stretched (DETAIL-METHOD section 1). A point at
height z shows 0.707 z up.

Raw frames: <dir>/<pass>_<dd>_<ff>.png with <dir>/canvas.txt ("w h cy rpx cx":
w in tiles; h and cy in camera-plane units, which show h / sqrt 2 and
cy / sqrt 2 tiles on screen; rpx raw px per unit).

Passes: color (as rendered); glow (emission on black, alpha = holdout mask)
-> a white sprite whose alpha is the glow luminance, tinted by the prototype
(teal calm, hotter when mad); shadow (key-light-only catcher) -> black with
the shadow's alpha, normalised so the full shadow is about 1.
"""
import json, os, math
from PIL import Image, ImageFilter, ImageChops

SQ2 = 2 ** 0.5
ALPHA_FLOOR = 10
HERE = os.path.dirname(os.path.abspath(__file__))
TERRAIN = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/terrain/gleba/")


def canvas(raw_dir, ps=None):
    f = os.path.join(raw_dir, "canvas-%s.txt" % ps) if ps else None
    if not (f and os.path.exists(f)):
        f = os.path.join(raw_dir, "canvas.txt")
    v = open(f).read().split()
    return float(v[0]), float(v[1]), float(v[2]), int(v[3]), float(v[4]) if len(v) > 4 else 0.0


def raw_path(raw_dir, ps, d, f=0):
    return os.path.join(raw_dir, "%s_%02d_%02d.png" % (ps, d, f))


def glow_white(im, rpx, bloom=120):
    r, g, b, a = im.split()
    lum = ImageChops.lighter(ImageChops.lighter(r, g), b)
    lum = ImageChops.multiply(lum, a)
    blur = lum.filter(ImageFilter.GaussianBlur(radius=max(1, rpx / 48)))
    lum = ImageChops.add(lum, ImageChops.multiply(blur, Image.new("L", lum.size, bloom)))
    return Image.merge("RGBA", (Image.new("L", lum.size, 255),) * 3 + (lum,))


def load(raw_dir, ps, d, f, fpx):
    """Frame scaled uniformly to fpx px per tile, and the pixel of the ground
    origin (the point below the creature's centre)."""
    w, h, cy, rpx, cx = canvas(raw_dir, ps)
    im = Image.open(raw_path(raw_dir, ps, d, f)).convert("RGBA")
    W, H = round(w * fpx), round(h / SQ2 * fpx)
    if ps.startswith("glow"):
        im = glow_white(im, rpx)
    elif ps == "shadow":
        a = im.getchannel("A").point(lambda v: min(255, int(v * 1.3)))
        im = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a,))
    a = im.getchannel("A").point(lambda v: 0 if v < ALPHA_FLOOR else v)
    im.putalpha(a)
    im = im.resize((W, H), Image.LANCZOS)
    if ps == "color":
        # a light unsharp mask (radius under 1 px) after the Lanczos downscale
        # (inside the silhouette only, so no dark fringe on the outline)
        a = im.getchannel("A")
        sharp = im.convert("RGB").filter(ImageFilter.UnsharpMask(radius=0.7, percent=55, threshold=1)).convert("RGBA")
        sharp.putalpha(a)
        im = Image.composite(sharp, im, a.filter(ImageFilter.MinFilter(3)))
    ox, oy = W / 2 - cx * fpx, H / 2 + cy / SQ2 * fpx
    return im, ox, oy


def bbox_of(im, thr=6):
    return im.getchannel("A").point(lambda a: 255 if a > thr else 0).getbbox()


def union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return (0, 0, 2, 2)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def save_frames(frames, out_png, n_dir, n_frames, pad=1, max_w=8192, max_h=8192):
    """frames: list (direction-major) of (Image, ox, oy); union-box crop.
    Returns meta (files, size, line_length, lines_per_file, crop, origin)."""
    box = union([bbox_of(im) for im, _, _ in frames])
    x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    fw, fh = x1 - x0, y1 - y0
    total = len(frames)
    ll = max(1, min(total, max_w // fw))
    rows = (total + ll - 1) // ll
    lpf = max(1, min(rows, max_h // fh))
    nfiles = (rows + lpf - 1) // lpf
    base, ext = os.path.splitext(out_png)
    files = []
    for k in range(nfiles):
        r0 = k * lpf
        nr = min(lpf, rows - r0)
        sheet = Image.new("RGBA", (ll * fw, nr * fh), (0, 0, 0, 0))
        for i in range(r0 * ll, min(total, (r0 + nr) * ll)):
            j = i - r0 * ll
            sheet.paste(frames[i][0].crop((x0, y0, x1, y1)), ((j % ll) * fw, (j // ll) * fh))
        name = base + ("-%d" % (k + 1) if nfiles > 1 else "") + ext
        sheet.save(name, optimize=True)
        files.append(os.path.basename(name))
    return {"files": files, "width": fw, "height": fh, "line_length": ll, "lines_per_file": lpf,
            "direction_count": n_dir, "frame_count": n_frames, "pixels": fw * fh * total,
            "crop": (x0, y0, x1, y1), "origin": (frames[0][1], frames[0][2])}


def shift_rel(meta, fpx, up=0.0):
    """Sheet shift in tiles relative to a point `up` screen tiles above the origin."""
    x0, y0, x1, y1 = meta["crop"]
    ox, oy = meta["origin"]
    return [round(((x0 + x1) / 2 - ox) / fpx, 4), round(((y0 + y1) / 2 - oy) / fpx + up, 4)]


def leg_middle(raw_dir, d, fpx, w_tiles, h_tiles):
    """A leg segment frame turned upright (top joint up), cropped to w x h tiles
    around the segment's centre (the canvas centre)."""
    rot = json.load(open(os.path.join(raw_dir, "rot.json")))
    im, ox, oy = load(raw_dir, "color", d, 0, fpx)
    cxp, cyp = im.size[0] / 2, im.size[1] / 2
    im = im.rotate(-rot[str(d)], resample=Image.BICUBIC, center=(cxp, cyp))
    W, H = round(w_tiles * fpx), round(h_tiles * fpx)
    return im.crop((round(cxp - W / 2), round(cyp - H / 2), round(cxp - W / 2) + W, round(cyp - H / 2) + H))


def floor(size, name="midland-turquoise-bark.png", dim=1.0):
    """A Gleba ground background tiled from a vanilla terrain sheet (two of
    its opaque 4x4-tile variants, 64 px per tile)."""
    src = Image.open(TERRAIN + name).convert("RGB").crop((0, 320, 512, 576))
    out = Image.new("RGB", size)
    for y in range(0, size[1], 256):
        for x in range(0, size[0], 512):
            out.paste(src, (x, y))
    if dim != 1.0:
        out = out.point(lambda v: int(v * dim))
    return out.convert("RGBA")


def add_glow(base, glow, tint=(0.25, 1.0, 0.85), k=1.0):
    """Additive glow (white sprite, alpha = intensity) tinted, as the engine draws it."""
    a = glow.getchannel("A").point(lambda v: min(255, int(v * k)))
    add = Image.merge("RGB", [a.point(lambda v, t=t: int(v * t)) for t in tint])
    rgb = ImageChops.add(base.convert("RGB"), add)
    return rgb.convert("RGBA")


def composite(raw_dir, d, fpx, ground=None, tint=(0.25, 1.0, 0.85), glow_k=1.0, shadow_k=0.6, pad=0, glow_key="glow"):
    """Shadow, colour and glow of one torso direction on Gleba ground."""
    col, ox, oy = load(raw_dir, "color", d, 0, fpx)
    layers = [("color", col, ox, oy)]
    if shadow_k > 0 and os.path.exists(raw_path(raw_dir, "shadow", d)):
        sh, sx, sy = load(raw_dir, "shadow", d, 0, fpx)
        sh.putalpha(sh.getchannel("A").point(lambda v: int(v * shadow_k)))
        layers.insert(0, ("shadow", sh, sx, sy))
    x0 = min(-l[2] for l in layers) - pad
    y0 = min(-l[3] for l in layers) - pad
    x1 = max(l[1].size[0] - l[2] for l in layers) + pad
    y1 = max(l[1].size[1] - l[3] for l in layers) + pad
    size = (int(x1 - x0), int(y1 - y0))
    t = floor(size) if ground is None else ground.crop((0, 0) + size)
    for _, im, lx, ly in layers:
        t.alpha_composite(im, (int(-lx - x0), int(-ly - y0)))
    if os.path.exists(raw_path(raw_dir, glow_key, d)):
        gl, gx, gy = load(raw_dir, glow_key, d, 0, fpx)
        big = Image.new("RGBA", t.size, (0, 0, 0, 0))
        big.paste(gl, (int(-gx - x0), int(-gy - y0)))
        t = add_glow(t, big, tint, glow_k)
    return t, (-x0, -y0)
