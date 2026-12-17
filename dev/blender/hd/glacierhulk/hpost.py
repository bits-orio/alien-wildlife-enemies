"""Raw Blender frames -> Factorio sheets and contact sheets (Glacier Hulk HD;
a copy of the Aquilo family's apost.py with the x1.414 vertical stretch
removed: raw frames are scaled uniformly, DETAIL-METHOD.md section 1).

Raw frames: <dir>/<pass>_<dd>_<ff>.png with <dir>/canvas.txt ("w h cy rpx cx":
canvas in final tiles, centre cy tiles above the origin, raw px per tile).
load() stretches a raw frame to the final canvas (fpx px per tile, ground
square) and returns it with the pixel of the canvas origin.

Passes: color (as rendered), glow (emission on black, alpha = holdout mask)
-> white sprite whose alpha is the glow luminance (tinted by the prototype),
shadow (shadow catcher) -> black with the shadow's alpha.
"""
import json, os, sys, glob, math
from PIL import Image, ImageFilter, ImageChops

SQ2 = 2 ** 0.5
ALPHA_FLOOR = 10


def canvas(raw_dir, ps=None):
    """canvas-<pass>.txt (a pass rendered through its own camera, e.g. a wider
    one for a long shadow) wins over canvas.txt."""
    f = os.path.join(raw_dir, "canvas-%s.txt" % (ps or "").split("-")[0])
    if not (ps and os.path.exists(f)):
        f = os.path.join(raw_dir, "canvas.txt")
    v = open(f).read().split()
    return float(v[0]), float(v[1]), float(v[2]), int(v[3]), float(v[4]) if len(v) > 4 else 0.0


def raw_path(raw_dir, ps, d, f):
    return os.path.join(raw_dir, "%s_%02d_%02d.png" % (ps, d, f))


def load(raw_dir, ps, d, f, fpx):
    w, h, cy, rpx, cx = canvas(raw_dir, ps)
    im = Image.open(raw_path(raw_dir, ps, d, f)).convert("RGBA")
    W, H = round(w * fpx), round(h / SQ2 * fpx)
    kind = ps.split("-")[0]       # "glow-run" -> "glow" (the family file compared the whole name)
    if kind == "glow":
        r, g, b, a = im.split()
        lum = Image.merge("RGB", (r, g, b)).convert("L")
        lum = ImageChops.multiply(lum, a)
        # a little bloom so the glow reads at sprite scale
        bloom = lum.filter(ImageFilter.GaussianBlur(radius=max(1, rpx / 40)))
        lum = ImageChops.add(lum, ImageChops.multiply(bloom, Image.new("L", lum.size, 60)))
        im = Image.merge("RGBA", (Image.new("L", lum.size, 255),) * 3 + (lum,))
    elif kind == "shadow":
        a = im.getchannel("A")
        im = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a,))
    a = im.getchannel("A").point(lambda v: 0 if v < ALPHA_FLOOR else v)
    im.putalpha(a)
    im = im.resize((W, H), Image.LANCZOS)
    if kind == "color":
        im = sharpen(im)
    ox, oy = W / 2 - cx * fpx, H / 2 + cy / SQ2 * fpx
    return im, ox, oy


def sharpen(im, radius=0.6, amount=0.6):
    """A light unsharp mask (radius under 1 px) on premultiplied colour, so
    the transparent surround does not darken the silhouette."""
    import numpy as np
    a = np.asarray(im).astype(np.float32) / 255.0
    pm = np.dstack([a[..., :3] * a[..., 3:4], a[..., 3:4]])
    img = Image.fromarray((pm * 255 + 0.5).astype(np.uint8), "RGBA")
    bl = np.asarray(img.filter(ImageFilter.GaussianBlur(radius))).astype(np.float32) / 255.0
    sh = np.clip(pm + amount * (pm - bl), 0.0, 1.0)
    al = sh[..., 3:4]
    rgb = np.where(al > 1e-4, sh[..., :3] / np.maximum(al, 1e-4), 0.0)
    out = np.dstack([np.clip(rgb, 0, 1), al])
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")


def bbox_of(im, thr=8):
    return im.getchannel("A").point(lambda a: 255 if a > thr else 0).getbbox()


def union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return (0, 0, 2, 2)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def rotated_sheet(raw_dir, ps, n_dir, frames, out_png, fpx, max_w=4096, max_h=4096, pad=1):
    """RotatedAnimation sheet: every frame cropped to the union box, frames of a
    direction consecutive, line_length chosen to fit max_w; split into several
    files (filenames + lines_per_file) when taller than max_h. Returns meta."""
    ims = {}
    for d in range(n_dir):
        for f in range(frames):
            ims[(d, f)] = load(raw_dir, ps, d, f, fpx)
    box = union([bbox_of(im) for im, _, _ in ims.values()])
    x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    fw, fh = x1 - x0, y1 - y0
    total = n_dir * frames
    ll = max(1, min(total, max_w // fw))
    if frames > 1:
        ll = max(frames, (ll // frames) * frames) if ll >= frames else ll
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
            d, f = divmod(i, frames)
            im = ims[(d, f)][0]
            j = i - r0 * ll
            sheet.paste(im.crop((x0, y0, x1, y1)), ((j % ll) * fw, (j // ll) * fh))
        name = base + ("-%d" % (k + 1) if nfiles > 1 else "") + ext
        sheet.save(name, optimize=True)
        files.append(os.path.basename(name))
    ox, oy = ims[(0, 0)][1], ims[(0, 0)][2]
    shift = (((x0 + x1) / 2 - ox) / fpx, ((y0 + y1) / 2 - oy) / fpx)
    meta = {"files": files, "width": fw, "height": fh, "line_length": ll, "lines_per_file": lpf,
            "direction_count": n_dir, "frame_count": frames, "shift": [round(shift[0], 4), round(shift[1], 4)],
            "pixels": fw * fh * total}
    print(os.path.basename(out_png), meta)
    return meta


def contact(raw_dir, ps, keys, out, fpx, bg=(74, 62, 44), cols=8, compare=None):
    """keys: list of (d, f). Tiles on a ground-ish background."""
    tiles = []
    for d, f in keys:
        if not os.path.exists(raw_path(raw_dir, ps, d, f)):
            continue
        im, _, _ = load(raw_dir, ps, d, f, fpx)
        t = Image.new("RGBA", im.size, (*bg, 255))
        if ps == "glow":
            t = Image.new("RGBA", im.size, (10, 10, 14, 255))
        t.alpha_composite(im)
        tiles.append(t)
    if compare:
        tiles.append(compare)
    W = max(t.size[0] for t in tiles)
    H = max(t.size[1] for t in tiles)
    cols = min(cols, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGBA", (W * cols, H * rows), (*bg, 255))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * W, (i // cols) * H))
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "contact":
        raw, ps, out, fpx = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
        ds = [int(x) for x in sys.argv[6].split(",")]
        frames = int(sys.argv[7]) if len(sys.argv) > 7 else 1
        contact(raw, ps, [(d, f) for d in ds for f in range(frames)], out, fpx, cols=int(sys.argv[8]) if len(sys.argv) > 8 else 8)


def leg_middle(raw_dir, d, fpx, w_tiles, h_tiles):
    """A leg segment frame turned upright (top joint up), cropped to w x h tiles."""
    rot = json.load(open(os.path.join(raw_dir, "rot.json")))
    im, ox, oy = load(raw_dir, "color", d, 0, fpx)
    cxp, cyp = im.size[0] / 2, im.size[1] / 2
    im = im.rotate(-rot[str(d)], resample=Image.BICUBIC, center=(cxp, cyp))
    W, H = round(w_tiles * fpx), round(h_tiles * fpx)
    return im.crop((round(cxp - W / 2), round(cyp - H / 2), round(cxp - W / 2) + W, round(cyp - H / 2) + H))


def strip(ims, out, bg=(74, 62, 44)):
    W = max(i.size[0] for i in ims)
    H = max(i.size[1] for i in ims)
    sheet = Image.new("RGBA", (W * len(ims), H), (*bg, 255))
    for k, im in enumerate(ims):
        sheet.alpha_composite(im, (k * W, 0))
    sheet.convert("RGB").save(out)
