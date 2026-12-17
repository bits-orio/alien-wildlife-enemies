"""Look-dev and vanilla comparison for the HD Rime Crawler, at true game size.

    python3 hdlook.py <raw_dir> <out.png> <anim:dir:frame,...> [zoom] [old_raw_or_-] [grey]

Each row: the new frame calm and mad (colour + tinted glow + shadow, the way
the game draws the layers) on Aquilo snow and on Aquilo ice, then a vanilla
small and medium biter facing the same way (mask-tinted), on the same
ground. zoom 2 = 64 screen px per tile (the game at zoom 2); zoom 1 halves.
'grey' adds a greyscale copy of the row (the squint test for form).
"""
import os, re, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import apost as post

BASE = os.path.expanduser("~/factorio-2.1/data/base/graphics/entity/biter/")
TERR = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/terrain/aquilo/")
SMALL = (0.5, (0.60, 0.58, 0.51, 1), (0.88, 0.62, 0.43, 1))
MEDIUM = (0.7, (0.78, 0.15, 0.15, 1), (0.92, 0.45, 0.42, 1))
# glow tints as the prototype applies them (glow_tint(c, a) = c * a)
CALM = tuple(x * 0.45 for x in (0.25, 0.85, 1.0))
MAD = tuple(x * 0.9 for x in (0.72, 0.4, 1.0))
SHADOW_OPACITY = 0.55
PPT = int(os.environ.get("HDLOOK_PPT", "64"))   # composite px per tile (64 = zoom 2), then resize


def ground(kind, w, h):
    f = {"snow": "snow-flat.png", "ice": "ice-smooth.png"}[kind]
    t = Image.open(TERR + f).convert("RGBA")
    # pick an opaque patch (the variant sheets have transparent corners)
    a = np.asarray(t.getchannel("A"))
    y0 = 0
    x0 = 64
    patch = t.crop((x0, y0, x0 + min(w, t.size[0] - x0), y0 + min(h, t.size[1])))
    out = Image.new("RGBA", (w, h))
    for yy in range(0, h, patch.size[1]):
        for xx in range(0, w, patch.size[0]):
            out.paste(patch, (xx, yy))
    bg = Image.new("RGBA", (w, h), (200, 210, 228, 255) if kind == "snow" else (70, 92, 115, 255))
    bg.alpha_composite(out)
    return bg


def layer(raw, ps, anim, d, f, fpx):
    p = os.path.join(raw, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))
    if not os.path.exists(p):
        return None
    return post.load(raw, ps + "-" + anim, d, f, fpx)[0]


def composite(raw, anim, d, f, glow_ps, tint, gkind, glow_key="glow"):
    col = layer(raw, "color", anim, d, f, PPT)
    sh = layer(raw, "shadow", anim, d, f, PPT)
    gl = layer(raw, glow_ps, anim, d, f, PPT) if glow_ps else None
    t = ground(gkind, *col.size)
    if sh is not None:
        s2 = sh.copy()
        s2.putalpha(s2.getchannel("A").point(lambda a: int(a * SHADOW_OPACITY)))
        t.alpha_composite(s2)
    t.alpha_composite(col)
    if gl is not None and tint:
        a = np.asarray(gl.getchannel("A")).astype(np.float32)[..., None] / 255
        rgb = np.asarray(t.convert("RGB")).astype(np.float32) / 255
        rgb = np.clip(rgb + a * np.array(tint, np.float32), 0, 1)
        t = Image.fromarray((rgb * 255).astype(np.uint8), "RGB").convert("RGBA")
    return t


def crop(stem, w, h, ll, lpf, idx):
    fi = idx // (ll * lpf)
    r = (idx % (ll * lpf)) // ll
    c = idx % ll
    return Image.open(BASE + "%s-%d.png" % (stem, fi + 1)).convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))


def biter(d, kind, gkind, raw=False):
    """Vanilla biter (frame 0 of direction d) at PPT px per tile on ground."""
    scale, t1, t2 = kind
    idx = d * 16
    base = np.asarray(crop("biter-run", 398, 310, 8, 8, idx)).astype(np.float32) / 255
    out = base.copy()
    for mf, t, overlay in (("biter-run-mask1", t1, False), ("biter-run-mask2", t2, True)):
        lua = open(BASE + mf + ".lua").read()
        g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", lua).group(1))
        w, h = g("width"), g("height")
        sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", lua)
        msk = crop(mf, w, h, g("line_length"), g("lines_per_file"), idx)
        canvas = Image.new("RGBA", (398, 310), (0, 0, 0, 0))
        bx, by = -1.0, -5.0
        dx = (float(sh.group(1)) - bx) * 2
        dy = (float(sh.group(2)) - by) * 2
        canvas.paste(msk, (int(round(199 - w / 2 + dx)), int(round(155 - h / 2 + dy))))
        m = np.asarray(canvas).astype(np.float32) / 255
        a = m[..., 3:4]
        tc = np.array(t[:3], np.float32)
        if overlay:
            mc = m[..., :3]
            ov = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
            out[..., :3] = out[..., :3] * (1 - a) + ov * a
        else:
            out[..., :3] = out[..., :3] * (1 - a) + m[..., :3] * tc * a
    shadow = crop("biter-run-shadow", 432, 292, 8, 8, idx)
    img = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")
    if raw:            # the mask-tinted frame alone (128 px per tile for the small biter)
        return img
    W, H = 520, 360
    t = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sa = np.asarray(shadow).astype(np.float32)[..., 3] * SHADOW_OPACITY
    t.alpha_composite(Image.fromarray(np.dstack([np.zeros_like(sa)] * 3 + [sa]).astype(np.uint8), "RGBA"),
                      (int(W / 2 - 216 + 18), int(H / 2 - 146 + 8)))
    t.alpha_composite(img, (int(W / 2 - 199), int(H / 2 - 155)))
    s = scale * 0.5 * PPT / 32
    t = t.resize((int(W * s), int(H * s)), Image.LANCZOS)
    bg = ground(gkind, *t.size)
    bg.alpha_composite(t)
    return bg


def label(im, text):
    ImageDraw.Draw(im).text((3, 2), text, fill=(255, 40, 40, 255))
    return im


def main():
    raw, out, keys = sys.argv[1], sys.argv[2], sys.argv[3]
    zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
    old = sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] != "-" else None
    grey = len(sys.argv) > 6 and sys.argv[6] == "grey"
    rows = []
    for k in keys.split(","):
        anim, d, f = k.split(":")
        d, f = int(d), int(f)
        for gk in ("snow", "ice"):
            cells = [label(composite(raw, anim, d, f, "glowcalm", CALM, gk), "calm"),
                     label(composite(raw, anim, d, f, "glow", MAD, gk), "mad")]
            if old:
                cells.append(label(composite(old, anim, d, f, "glow", CALM, gk), "old"))
            if anim == "run":
                cells += [label(biter(d, SMALL, gk), "small"), label(biter(d, MEDIUM, gk), "medium")]
            rows.append(cells)
            if grey:
                rows.append([c.convert("L").convert("RGBA") for c in cells])
    cell = os.environ.get("HDLOOK_CELL")
    if cell:      # every cell recentred on a fixed-size piece of the same ground
        cw, ch = (int(x) for x in cell.split(","))
        fixed = []
        for ri, r in enumerate(rows):
            gk = "snow" if (ri // (2 if grey else 1)) % 2 == 0 else "ice"
            out_r = []
            for c in r:
                g = ground(gk, cw, ch)
                if c.mode == "RGBA" and c.getchannel("R") != c.getchannel("G"):
                    pass
                g.paste(c, ((cw - c.size[0]) // 2, (ch - c.size[1]) // 2))
                out_r.append(g if not (grey and ri % 2 == 1) else g.convert("L").convert("RGBA"))
            fixed.append(out_r)
        rows = fixed
    H = max(c.size[1] for r in rows for c in r)
    W = max(sum(c.size[0] for c in r) for r in rows)
    sheet = Image.new("RGB", (W, H * len(rows)), (60, 60, 60))
    for ri, r in enumerate(rows):
        x = 0
        for c in r:
            sheet.paste(c.convert("RGB"), (x, ri * H + (H - c.size[1]) // 2))
            x += c.size[0]
    k = zoom / (PPT / 32.0)
    if k != 1:
        sheet = sheet.resize((int(sheet.size[0] * k), int(sheet.size[1] * k)), Image.LANCZOS if k < 1 else Image.NEAREST)
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
