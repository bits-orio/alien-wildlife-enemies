"""Scrap Skitter copy of hd/cinder-mite/hdpost.py (violet glow grading).
Raw Blender frames -> Factorio sheets (Cinder Mite HD; forked from cinder/cpost.py).

Changes from cpost: per-pass glow grading (calm: dull ember red, dimmer;
mad: hotter, brighter), a tighter bloom, shadows normalised so the full
shadow is alpha 1 (vanilla shadow sheets are ~0.95 inside).

Raw frames: <dir>/<pass>-<anim>_<dd>_<ff>.png with <dir>/canvas.txt ("w h cy
rpx cx": canvas in final tiles, centre cy tiles above the origin, raw px per
tile). load() stretches a raw frame to the final canvas (fpx px per tile,
ground square) and returns it with the pixel of the canvas origin.

Passes: color (as rendered); glow* (emission on black, alpha = holdout mask)
-> a coloured sprite whose alpha is the glow intensity (drawn additive as
glow, no tint needed: the colour carries the heat); shadow (shadow catcher)
-> black with the shadow's alpha.
"""
import json, os, sys, math
from PIL import Image, ImageFilter, ImageChops

ALPHA_FLOOR = 10


def canvas(raw_dir, ps=None):
    """canvas-<pass>.txt when a pass has its own framing (a flyer's shadow)."""
    f = os.path.join(raw_dir, "canvas-%s.txt" % ps) if ps else None
    if not (f and os.path.exists(f)):
        f = os.path.join(raw_dir, "canvas.txt")
    v = open(f).read().split()
    return float(v[0]), float(v[1]), float(v[2]), int(v[3]), float(v[4]) if len(v) > 4 else 0.0


def raw_path(raw_dir, key, d, f):
    return os.path.join(raw_dir, "%s_%02d_%02d.png" % (key, d, f))


HOT_BOOST = {"glow": (1.15, 0.18)}   # round 7: mad glow x1.15 brighter, 18% toward white-hot
CALM_GRADE = (0.8, (0.78, 0.7, 1.0))   # calm: alpha x0.8, a cooler, duller violet


def boost_hot(im, k, toward):
    r, g, b, a = im.split()
    a = a.point(lambda v: min(255, int(v * k)))
    hot = (228, 218, 255)
    r, g, b = [c.point(lambda v, h=h: int(v + (h - v) * toward)) for c, h in zip((r, g, b), hot)]
    return Image.merge("RGBA", (r, g, b, a))


def calm_grade(im, k, mul):
    r, g, b, a = im.split()
    a = a.point(lambda v: int(v * k))
    r, g, b = [c.point(lambda v, m=m: int(v * m)) for c, m in zip((r, g, b), mul)]
    return Image.merge("RGBA", (r, g, b, a))


def glow_image(im, rpx, bloom=110):
    r, g, b, a = im.split()
    mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
    inten = ImageChops.multiply(mx, a)
    blur = inten.filter(ImageFilter.GaussianBlur(radius=max(1, rpx / 64)))
    inten = ImageChops.add(inten, ImageChops.multiply(blur, Image.new("L", inten.size, bloom)))
    # colour normalised to its brightest channel; spread into the bloom halo
    rgb = Image.merge("RGB", (r, g, b))
    px = rgb.load()
    mp = mx.load()
    W, H = rgb.size
    for y in range(H):
        for x in range(W):
            m = mp[x, y]
            if m > 0:
                c = px[x, y]
                px[x, y] = (min(255, c[0] * 255 // m), min(255, c[1] * 255 // m), min(255, c[2] * 255 // m))
            else:
                px[x, y] = (170, 110, 255)
    spread = rgb.filter(ImageFilter.GaussianBlur(radius=max(1, rpx / 30)))
    rgb = Image.composite(rgb, spread, mx.point(lambda v: 255 if v > 0 else 0))
    out = rgb.convert("RGBA")
    out.putalpha(inten)
    return out


def load(raw_dir, key, d, f, fpx):
    ps = key.split("-")[0]
    w, h, cy, rpx, cx = canvas(raw_dir, ps)
    im = Image.open(raw_path(raw_dir, key, d, f)).convert("RGBA")
    # vanilla art is a plain 45 deg orthographic view (pipes are as thick
    # either way, chest tops foreshortened): scale uniformly, never stretch
    W, H = round(w * fpx), round(h / 2 ** 0.5 * fpx)
    if ps.startswith("glow"):
        im = glow_image(im, rpx)
        if ps in HOT_BOOST and key.split("-", 1)[1] in ("run", "attack"):
            im = boost_hot(im, *HOT_BOOST[ps])
        if ps == "glowcalm":
            im = calm_grade(im, *CALM_GRADE)
    elif ps == "shadow":
        # key-light-only catcher: full shadow ~ alpha 0.8 raw; normalise to 1
        # (vanilla shadow sheets are ~0.95 inside; the engine sets the darkness)
        a = im.getchannel("A").point(lambda v: min(255, int(v * 1.3)))
        im = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a,))
    a = im.getchannel("A").point(lambda v: 0 if v < ALPHA_FLOOR else v)
    im.putalpha(a)
    im = im.resize((W, H), Image.LANCZOS)
    if ps == "color":
        im = sharpen(im)
    ox, oy = W / 2 - cx * fpx, H / 2 + cy / 2 ** 0.5 * fpx
    return im, ox, oy


def sharpen(im, radius=0.6, percent=60):
    """Light unsharp mask after the Lanczos downscale (HD-SPEC: crisp), done
    premultiplied so transparent pixels do not ring into the silhouette."""
    import numpy as np
    a = np.asarray(im).astype(np.float32) / 255.0
    pm = a.copy()
    pm[..., :3] *= a[..., 3:4]
    img = Image.fromarray((pm * 255 + 0.5).astype(np.uint8), "RGBA")
    chans = [c.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=0)) for c in img.split()]
    out = np.dstack([np.asarray(c) for c in chans]).astype(np.float32) / 255.0
    al = np.clip(out[..., 3:4], 0, 1)
    rgb = np.where(al > 1e-3, out[..., :3] / np.maximum(al, 1e-3), 0)
    res = np.concatenate([np.clip(rgb, 0, 1), al], axis=2)
    return Image.fromarray((res * 255 + 0.5).astype(np.uint8), "RGBA")


def bbox_of(im, thr=8):
    return im.getchannel("A").point(lambda a: 255 if a > thr else 0).getbbox()


def union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return (0, 0, 2, 2)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def add_glow(base, glow, k=1.0):
    """Additive composite of a glow sprite onto an RGBA image (preview only)."""
    g = glow.convert("RGBA")
    r, gg, b, a = g.split()
    a = a.point(lambda v: min(255, int(v * k)))
    add = Image.merge("RGB", [ImageChops.multiply(c, a) for c in (r, gg, b)])
    rgb = ImageChops.add(base.convert("RGB"), add)
    out = rgb.convert("RGBA")
    return out


FLOOR = (44, 36, 38)


def composite(raw_dir, anim, d, f, fpx, glow_key="glow", bg=FLOOR, glow_k=1.0):
    """Shadow, colour and glow on a Vulcanus-floor background (preview)."""
    col, ox, oy = load(raw_dir, "color-" + anim, d, f, fpx)
    sh = None
    if os.path.exists(raw_path(raw_dir, "shadow-" + anim, d, f)):
        sh, sx, sy = load(raw_dir, "shadow-" + anim, d, f, fpx)
        sh.putalpha(sh.getchannel("A").point(lambda v: int(v * 0.6)))
    # a common frame holding both (origin aligned)
    x0 = min(-ox, -sx if sh else -ox); y0 = min(-oy, -sy if sh else -oy)
    x1 = max(col.size[0] - ox, (sh.size[0] - sx) if sh else 0); y1 = max(col.size[1] - oy, (sh.size[1] - sy) if sh else 0)
    t = Image.new("RGBA", (int(x1 - x0), int(y1 - y0)), (*bg, 255))
    if sh:
        t.alpha_composite(sh, (int(-sx - x0), int(-sy - y0)))
    t.alpha_composite(col, (int(-ox - x0), int(-oy - y0)))
    pad = (int(-ox - x0), int(-oy - y0))
    if glow_key and os.path.exists(raw_path(raw_dir, glow_key + "-" + anim, d, f)):
        gl, _, _ = load(raw_dir, glow_key + "-" + anim, d, f, fpx)
        big = Image.new("RGBA", t.size, (0, 0, 0, 0))
        big.paste(gl, pad)
        t = add_glow(t, big, glow_k)
    return t


def contact(raw_dir, anim, keys, out, fpx, cols=8, glow_key="glow", bg=FLOOR):
    tiles = []
    for d, f in keys:
        if not os.path.exists(raw_path(raw_dir, "color-" + anim, d, f)):
            continue
        tiles.append(composite(raw_dir, anim, d, f, fpx, glow_key, bg))
    W = max(t.size[0] for t in tiles)
    H = max(t.size[1] for t in tiles)
    cols = min(cols, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGBA", (W * cols, H * rows), (*bg, 255))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * W, (i // cols) * H))
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


def save_frames(frames, out_png, n_dir, n_frames, pad=1, max_w=4096, max_h=4096):
    """frames: list (direction-major) of (Image, ox, oy); union-box crop;
    returns meta with files, size, line_length, lines_per_file and shift."""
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
    ox, oy = frames[0][1], frames[0][2]
    fpx_shift = None
    meta = {"files": files, "width": fw, "height": fh, "line_length": ll, "lines_per_file": lpf,
            "direction_count": n_dir, "frame_count": n_frames, "pixels": fw * fh * total,
            "crop": (x0, y0, x1, y1), "origin": (ox, oy)}
    return meta


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "preview":
        raw, out = sys.argv[2], sys.argv[3]
        keys = [(a, int(d), int(f)) for a, d, f in (k.split(":") for k in sys.argv[4].split(","))]
        glow_key = sys.argv[5] if len(sys.argv) > 5 else "glow"
        scale = int(sys.argv[6]) if len(sys.argv) > 6 else 3
        tiles = [composite(raw, a, d, f, 64, glow_key) for a, d, f in keys]
        W = sum(t.size[0] for t in tiles)
        H = max(t.size[1] for t in tiles)
        sheet = Image.new("RGBA", (W, H), (*FLOOR, 255))
        x = 0
        for t in tiles:
            sheet.paste(t, (x, 0))
            x += t.size[0]
        sheet = sheet.resize((W * scale, H * scale), Image.LANCZOS)
        sheet.convert("RGB").save(out)
        print(out, sheet.size)
