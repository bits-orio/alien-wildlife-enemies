"""Bloat Fly HD: raw Blender frames -> sprites, previews (forked from the
pilot's hd/cinder-mite/hdpost.py).

Raw frames: <dir>/<pass>-<anim>_<dd>_<ff>.png and <dir>/canvas.json, which
holds per "<pass>-<anim>" [w, h, cy, rpx, cx] in gcommon.camera units (h and
cy are heights; the plain 45 deg camera shows them x 0.707). load() scales a
raw frame UNIFORMLY to fpx px per tile (never stretched, DETAIL-METHOD 1) and
returns it with the pixel of the ground origin.

Passes: color; glow / glowcalm (emission on black, alpha = holdout) -> a
coloured sprite whose alpha is the glow intensity (drawn additive, no tint
needed); shadow (catcher, key light only) -> black, alpha normalised to ~1.
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter, ImageChops

ALPHA_FLOOR = 10
SQ2 = 2 ** 0.5


_CAN = {}


def canvas(raw_dir, key, d=None, f=None):
    """Canvas of a pass-anim key; a frame may override it ("<key>_dd_ff")."""
    if raw_dir not in _CAN:
        _CAN[raw_dir] = json.load(open(os.path.join(raw_dir, "canvas.json")))
    c = _CAN[raw_dir]
    fk = "%s_%02d_%02d" % (key, d, f) if d is not None else None
    w, h, cy, rpx, cx = c[fk] if fk in c else c[key]
    return w, h, cy, rpx, cx


def raw_path(raw_dir, key, d, f):
    return os.path.join(raw_dir, "%s_%02d_%02d.png" % (key, d, f))


def glow_image(im, rpx, bloom=0.3, gain=1.0):
    """Emission render -> colour normalised to its brightest channel, alpha =
    intensity plus a tight bloom (numpy)."""
    a = np.asarray(im).astype(np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3]
    mx = rgb.max(-1) * al
    inten = Image.fromarray((np.clip(mx, 0, 1) * 255).astype(np.uint8))
    blur = np.asarray(inten.filter(ImageFilter.GaussianBlur(radius=max(1, rpx / 70)))).astype(np.float32) / 255
    I = np.clip((mx + blur * bloom) * gain, 0, 1)
    m = rgb.max(-1, keepdims=True)
    col = np.where(m > 1e-4, rgb / np.maximum(m, 1e-4), np.array([0.78, 1.0, 0.23]))
    # spread colour into the bloom halo
    cim = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8))
    spread = np.asarray(cim.filter(ImageFilter.GaussianBlur(radius=max(1, rpx / 30)))).astype(np.float32) / 255
    col = np.where((mx > 0.004)[..., None], col, spread)
    out = np.dstack([col, I])
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA")


def load(raw_dir, key, d, f, fpx):
    ps = key.split("-")[0]
    w, h, cy, rpx, cx = canvas(raw_dir, key, d, f)
    im = Image.open(raw_path(raw_dir, key, d, f)).convert("RGBA")
    W, H = round(w * fpx), round(h / SQ2 * fpx)
    if ps.startswith("glow"):
        im = glow_image(im, rpx, bloom=0.3 if ps == "glowcalm" else 0.75, gain=1.0 if ps == "glowcalm" else 1.45)
        if key == "glow-attack":   # the spit flare is already x2.6: keep the belly's detail, not a white blob
            r, g, b, a = im.split()
            im = Image.merge("RGBA", (r, g, b, a.point(lambda v: int(v * 0.72))))
        if ps == "glowcalm":       # calm: dimmer, a little deeper green (round 7)
            r, g, b, a = im.split()
            im = Image.merge("RGBA", (r.point(lambda v: int(v * 0.8)), g, b, a.point(lambda v: int(v * 0.55))))
    elif ps == "shadow":
        # an opening removes stray single-pixel specks (they would blow up the crop)
        a = im.getchannel("A").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
        a = a.point(lambda v: min(255, int(v * 1.3)))
        im = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a,))
    a = im.getchannel("A").point(lambda v: 0 if v < ALPHA_FLOOR else v)
    im.putalpha(a)
    im = im.resize((W, H), Image.LANCZOS)
    if ps == "color":
        # HD-SPEC crisp: Lanczos plus a light unsharp mask (radius under 1 px)
        im = im.filter(ImageFilter.UnsharpMask(radius=0.7, percent=55, threshold=2))
    ox, oy = W / 2 - cx * fpx, H / 2 + cy / SQ2 * fpx
    return im, ox, oy


def bbox_of(im, thr=6):
    return im.getchannel("A").point(lambda a: 255 if a > thr else 0).getbbox()


def union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return (0, 0, 2, 2)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def add_glow(base, glow, k=1.0):
    r, g, b, a = glow.convert("RGBA").split()
    a = a.point(lambda v: min(255, int(v * k)))
    add = Image.merge("RGB", [ImageChops.multiply(c, a) for c in (r, g, b)])
    return ImageChops.add(base.convert("RGB"), add).convert("RGBA")


FLOOR = (52, 50, 38)


def ground(size, bg=FLOOR, tex=None):
    t = Image.new("RGBA", size, (*bg, 255))
    if tex:
        g = Image.open(tex).convert("RGBA")
        for y in range(0, size[1], g.size[1]):
            for x in range(0, size[0], g.size[0]):
                t.alpha_composite(g, (x, y))
    return t


def composite(raw_dir, anim, d, f, fpx, glow_key="glow", bg=FLOOR, glow_k=1.0, shadow_k=0.6, dusk=0.0, tex=None):
    """Shadow, colour and glow at fpx px per tile on a floor (preview). dusk
    darkens colour and floor (the glow stays) as the game does at night."""
    col, ox, oy = load(raw_dir, "color-" + anim, d, f, fpx)
    keys = [("col", col, ox, oy)]
    sk = "shadow-" + anim
    if os.path.exists(raw_path(raw_dir, sk, d, f)):
        sh, sx, sy = load(raw_dir, sk, d, f, fpx)
        sh = sh.resize(col.size if False else sh.size)
        sh.putalpha(sh.getchannel("A").point(lambda v: int(v * shadow_k)))
        keys.append(("sh", sh, sx, sy))
    gl = None
    if glow_key and os.path.exists(raw_path(raw_dir, glow_key + "-" + anim, d, f)):
        gl, gx, gy = load(raw_dir, glow_key + "-" + anim, d, f, fpx)
        keys.append(("gl", gl, gx, gy))
    x0 = min(-k[2] for k in keys); y0 = min(-k[3] for k in keys)
    x1 = max(k[1].size[0] - k[2] for k in keys); y1 = max(k[1].size[1] - k[3] for k in keys)
    pad = int(0.15 * fpx)
    size = (int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad)
    t = ground(size, bg, tex)
    at = lambda k: (int(round(-k[2] - x0)) + pad, int(round(-k[3] - y0)) + pad)
    for k in keys:
        if k[0] == "sh":
            t.alpha_composite(k[1], at(k))
    for k in keys:
        if k[0] == "col":
            t.alpha_composite(k[1], at(k))
    if dusk:
        t = Image.blend(t, Image.new("RGBA", t.size, (8, 10, 22, 255)), dusk)
    for k in keys:
        if k[0] == "gl":
            big = Image.new("RGBA", t.size, (0, 0, 0, 0))
            big.paste(k[1], at(k))
            t = add_glow(t, big, glow_k * (1.0 + dusk))
    return t, (int(round(-x0)) + pad, int(round(-y0)) + pad)


def strip(tiles, bg=FLOOR):
    W = sum(t.size[0] for t in tiles)
    H = max(t.size[1] for t in tiles)
    s = Image.new("RGBA", (W, H), (*bg, 255))
    x = 0
    for t in tiles:
        s.paste(t, (x, (H - t.size[1]) // 2))
        x += t.size[0]
    return s


def save_frames(frames, out_png, n_dir, n_frames, pad=1, max_w=4096, max_h=4096):
    box = union([bbox_of(im) for im, _, _ in frames])
    x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    fw, fh = x1 - x0, y1 - y0
    total = len(frames)
    ll = max(1, min(total, max_w // fw))
    if n_frames > 1 and ll >= n_frames:
        ll = (ll // n_frames) * n_frames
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


if __name__ == "__main__":
    # python3 fpost.py preview <raw> <out.png> anim:d:f,... [glow_key] [zoom] [dusk]
    raw, out = sys.argv[2], sys.argv[3]
    keys = [(a, int(d), int(f)) for a, d, f in (k.split(":") for k in sys.argv[4].split(","))]
    glow_key = sys.argv[5] if len(sys.argv) > 5 else "glow"
    zoom = float(sys.argv[6]) if len(sys.argv) > 6 else 2.0
    dusk = float(sys.argv[7]) if len(sys.argv) > 7 else 0.0
    fpx = int(32 * zoom) if zoom <= 4 else 128
    tiles = [composite(raw, a, d, f, fpx, glow_key if glow_key != "-" else None, dusk=dusk)[0] for a, d, f in keys]
    s = strip(tiles)
    k = 32 * zoom / fpx
    if k != 1:
        s = s.resize((int(s.size[0] * k), int(s.size[1] * k)), Image.NEAREST)
    s.convert("RGB").save(out)
    print(out, s.size)
