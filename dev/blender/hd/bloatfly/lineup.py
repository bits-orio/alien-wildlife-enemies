"""Bloat Fly HD lineup: the new fly (calm and mad glow), the old fly, and
vanilla small/medium strafer (torso + head, mask-tinted) and medium spitter,
each facing the same way, at true on-screen size on Gleba ground.

    python3 lineup.py <raw_dir> <out.png> <anim:dir:frame,...> [zoom] [dusk]

zoom 1 = 32 px per tile, as the game at zoom 1; zoom 2 = 64 px per tile.
dusk (0..1) darkens everything but the glow layers, roughly like night.
"""
import os, re, sys, math
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import fpost

DATA = os.path.expanduser("~/factorio-2.1/data/")
MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
GROUND = os.path.join(HERE, "ground-gleba.png")   # opaque 1024x256 cut of lowland-olive-blubber (64 px/tile)


def ground_tile(size, ppt):
    g = Image.open(GROUND).convert("RGBA")
    crop = g.resize((int(g.size[0] * ppt / 64), int(g.size[1] * ppt / 64)), Image.LANCZOS)
    t = Image.new("RGBA", size, (70, 84, 34, 255))
    for y in range(0, size[1], crop.size[1]):
        for x in range(0, size[0], crop.size[0]):
            t.alpha_composite(crop, (x, y))
    return t


def overlay(base, tint, alpha=1.0):
    t = np.array(tint[:3], np.float32) / (255.0 if max(tint[:3]) > 1 else 1.0)
    b = base[..., :3]
    ov = np.where(b < 0.5, 2 * b * t, 1 - 2 * (1 - b) * (1 - t))
    out = base.copy()
    out[..., :3] = b * (1 - alpha) + ov * alpha
    return out


def cell(path, w, h, ll, idx, lpf=None, files=None):
    if files:
        per = ll * lpf
        path = files[idx // per]
        idx = idx % per
    im = Image.open(path).convert("RGBA")
    c, r = idx % ll, idx // ll
    return np.asarray(im.crop((c * w, r * h, c * w + w, r * h + h))).astype(np.float32) / 255


def strafer(d, scale_k, body_tint, mask_tint, mask_a, ppt):
    """Strafer torso + head (no legs), 64 directions, head shifted 22 px up."""
    S = DATA + "space-age/graphics/entity/strafer/torso/"
    i = d * 4
    sc = 0.5 * 0.6 * scale_k
    torso = overlay(cell(S + "torso-main.png", 168, 154, 8, i), body_tint)
    head = overlay(cell(S + "head-main.png", 400, 306, 8, i), body_tint)
    hm = cell(S + "head-main-mask.png", 400, 306, 8, i)
    a = hm[..., 3:4] * mask_a
    hmo = overlay(hm, mask_tint)
    head[..., :3] = head[..., :3] * (1 - a) + hmo[..., :3] * a
    W, H = 420, 360
    out = Image.new("RGBA", (W, H))
    ti = Image.fromarray((np.clip(torso, 0, 1) * 255).astype(np.uint8))
    hi = Image.fromarray((np.clip(head, 0, 1) * 255).astype(np.uint8))
    out.alpha_composite(ti, (W // 2 - 84, H // 2 - 77))
    # head shift: by_pixel(0, -22) at 32 px/tile, in sheet px = -22 / sc
    out.alpha_composite(hi, (W // 2 - 200, int(H // 2 - 153 - 22 / sc)))
    k = sc * ppt / 32
    return out.resize((int(W * k), int(H * k)), Image.LANCZOS)


def spitter(d, ppt, scale=0.7, t1=(0.7, 0.2, 0.3), t2=(0.6, 0.5, 0.5)):
    B = DATA + "base/graphics/entity/spitter/"
    idx = d * 16
    files = [B + "spitter-run-%d.png" % k for k in (1, 2, 3)]
    base = cell(None, 250, 220, 6, idx, 15, files)
    out = base.copy()
    for mf, t, ov in (("spitter-run-mask1", t1, False), ("spitter-run-mask2", t2, True)):
        lua = open(B + mf + ".lua").read()
        g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", lua).group(1))
        w, h = g("width"), g("height")
        sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", lua)
        m = cell(None, w, h, g("line_length"), idx, g("lines_per_file"), [B + mf + "-%d.png" % k for k in (1, 2, 3)])
        canvas = np.zeros((220, 250, 4), np.float32)
        dx = int(round((float(sh.group(1)) - 0.0) * 2 + 125 - w / 2))
        dy = int(round((float(sh.group(2)) + 11.0) * 2 + 110 - h / 2))
        y0, x0 = max(0, dy), max(0, dx)
        y1, x1 = min(220, dy + h), min(250, dx + w)
        canvas[y0:y1, x0:x1] = m[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
        a = canvas[..., 3:4]
        tc = np.array(t, np.float32)
        if ov:
            mc = canvas[..., :3]
            o = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
            out[..., :3] = out[..., :3] * (1 - a) + o * a
        else:
            out[..., :3] = out[..., :3] * (1 - a) + canvas[..., :3] * tc * a
    sh_lua = B + "spitter-run-shadow-%d.png"
    shadow = cell(None, 304, 176, 6, idx, 22, [sh_lua % k for k in (1, 2)])
    W, H = 380, 260
    t = Image.new("RGBA", (W, H))
    sa = shadow[..., 3] * 0.6
    t.alpha_composite(Image.fromarray(np.dstack([np.zeros_like(sa)] * 3 + [sa * 255]).astype(np.uint8), "RGBA"), (W // 2 - 152 + 33, H // 2 - 88 + 22))
    t.alpha_composite(Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)), (W // 2 - 125, H // 2 - 110))
    k = scale * 0.5 * ppt / 32
    return t.resize((int(W * k), int(H * k)), Image.LANCZOS)


def old_fly(anim, d, f, ppt, dusk):
    """The old fly from the shipped sheets (graphics/gleba/bloatfly)."""
    sys.path.insert(0, os.path.join(MOD, "prototypes"))
    lua = open(os.path.join(MOD, "prototypes", "gleba_sprites.lua")).read()

    def meta(key):
        m = re.search(r"\b%s = \{ filenames = \{ \"([^\"]+)\" \}, width = (\d+), height = (\d+), line_length = (\d+), lines_per_file = (\d+), direction_count = (\d+), frame_count = (\d+), shift = \{ ([-\d.]+), ([-\d.]+) \}, scale = ([\d.]+)" % key, lua)
        return m.groups()
    G = os.path.join(MOD, "graphics", "gleba", "bloatfly")
    W, H = int(5 * ppt), int(5 * ppt)
    out = Image.new("RGBA", (W, H))
    ox, oy = W // 2 - int(0.6 * ppt), int(H * 0.75)
    layers = []
    for key in ("fly_%s_shadow" % anim, "fly_" + anim, "fly_%s_glow" % anim):
        fn, w, h, ll, lpf, dc, fc, sx, sy, scale = meta(key)
        w, h, ll, fc = int(w), int(h), int(ll), int(fc)
        idx = d * fc + f
        im = Image.open(os.path.join(G, fn)).convert("RGBA")
        fr = im.crop(((idx % ll) * w, (idx // ll) * h, (idx % ll) * w + w, (idx // ll) * h + h))
        k = float(scale) * ppt / 32
        fr = fr.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
        px, py = int(ox + float(sx) * ppt - fr.size[0] / 2), int(oy + float(sy) * ppt - fr.size[1] / 2)
        layers.append((key, fr, px, py))
    for key, fr, px, py in layers:
        if key.endswith("shadow"):
            a = fr.getchannel("A").point(lambda v: int(v * 0.6))
            fr = Image.merge("RGBA", (Image.new("L", fr.size, 0),) * 3 + (a,))
            out.alpha_composite(fr, (px, py))
        elif not key.endswith("glow"):
            out.alpha_composite(fr, (px, py))
    if dusk:
        dk = Image.new("RGBA", out.size, (8, 10, 22, int(255 * dusk)))
        dk.putalpha(Image.fromarray((np.asarray(out.getchannel("A")).astype(np.float32) * dusk).astype(np.uint8)))
        out.alpha_composite(dk)
    for key, fr, px, py in layers:
        if key.endswith("glow"):
            r, g, b, a = fr.split()
            tint = (0.78, 1.0, 0.23)
            glow = Image.merge("RGBA", [c.point(lambda v, t=t: int(v * t)) for c, t in zip((r, g, b), tint)] + [a])
            big = Image.new("RGBA", out.size)
            big.paste(glow, (px, py))
            al = out.getchannel("A")
            out = fpost.add_glow(out, big, 1.0 + dusk)
            out.putalpha(Image.fromarray(np.maximum(np.asarray(al), np.asarray(big.getchannel("A")))))
    return out


def darken(im, dusk):
    if not dusk:
        return im
    a = im.getchannel("A")
    dk = Image.blend(im, Image.new("RGBA", im.size, (8, 10, 22, 255)), dusk)
    dk.putalpha(a)
    return dk


def put(sheet, im, x, y):
    sheet.alpha_composite(im, (int(x), int(y)))


def main():
    raw, out, keys = sys.argv[1], sys.argv[2], sys.argv[3]
    zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
    dusk = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
    ppt = int(32 * zoom)
    rows = []
    for k in keys.split(","):
        anim, d, f = k.split(":")
        d, f = int(d), int(f)
        cells = []
        for gk in ("glowcalm", "glow"):
            if not os.path.exists(fpost.raw_path(raw, gk + "-" + anim, d, f)):
                continue
            im, org = fpost.composite(raw, anim, d, f, ppt, gk, bg=(0, 0, 0), dusk=0.0)
            # re-composite on transparent: the composite has a floor; cut it by building the layers again
            col, ox, oy = fpost.load(raw, "color-" + anim, d, f, ppt)
            sh, sx, sy = fpost.load(raw, "shadow-" + anim, d, f, ppt)
            gl, gx, gy = fpost.load(raw, gk + "-" + anim, d, f, ppt)
            cells.append(("new " + gk, col, ox, oy, sh, sx, sy, gl, gx, gy))
        cells.append(("old", old_fly("fly" if anim == "fly" else anim, d, f, ppt, dusk)))
        cells.append(("small strafer", darken(strafer(d, 0.9, (125, 124, 111), (103, 151, 11), 0.2, ppt), dusk)))
        cells.append(("medium strafer", darken(strafer(d, 1.2, (115, 122, 114), (250, 118, 0), 0.3, ppt), dusk)))
        cells.append(("medium spitter", darken(spitter(d, ppt), dusk)))
        rows.append(cells)
    CW = int(5.2 * ppt)
    CH = int(4.6 * ppt)
    sheet = ground_tile((CW * max(len(r) for r in rows), CH * len(rows)), ppt)
    if dusk:
        sheet = Image.blend(sheet, Image.new("RGBA", sheet.size, (8, 10, 22, 255)), dusk)
    for ri, cells in enumerate(rows):
        for ci, c in enumerate(cells):
            x0, y0 = ci * CW, ri * CH
            if c[0].startswith("new"):
                _, col, ox, oy, sh, sx, sy, gl, gx, gy = c
                gx0, gy0 = x0 + CW * 0.25, y0 + CH * 0.82        # ground point of the fly
                sh = sh.copy()
                sh.putalpha(sh.getchannel("A").point(lambda v: int(v * 0.6)))
                put(sheet, sh, gx0 - sx, gy0 - sy)
                put(sheet, darken(col, dusk), gx0 - ox, gy0 - oy)
                big = Image.new("RGBA", sheet.size)
                big.paste(gl, (int(gx0 - gx), int(gy0 - gy)))
                sheet = fpost.add_glow(sheet, big, 1.0 + dusk)
            else:
                im = c[1]
                put(sheet, im, x0 + (CW - im.size[0]) / 2, y0 + (CH - im.size[1]) / 2)
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()


def biter(d, kind="small"):
    """Vanilla biter run frame 0 with its mask tints (as the pilot's lineup),
    sheet resolution (64 px per tile), no shadow."""
    B = DATA + "base/graphics/entity/biter/"
    t1, t2 = {"small": ((0.60, 0.58, 0.51), (0.88, 0.62, 0.43)), "medium": ((0.78, 0.15, 0.15), (0.92, 0.45, 0.42))}[kind]
    idx = d * 16
    base = cell(None, 398, 310, 8, idx, 8, [B + "biter-run-%d.png" % k for k in (1, 2, 3, 4)])
    out = base.copy()
    for mf, t, ov in (("biter-run-mask1", t1, False), ("biter-run-mask2", t2, True)):
        lua = open(B + mf + ".lua").read()
        g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", lua).group(1))
        w, h = g("width"), g("height")
        sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", lua)
        m = cell(None, w, h, g("line_length"), idx, g("lines_per_file"), [B + mf + "-%d.png" % k for k in (1, 2, 3, 4)])
        canvas = np.zeros((310, 398, 4), np.float32)
        dx = int(round((float(sh.group(1)) + 1.0) * 2 + 199 - w / 2))
        dy = int(round((float(sh.group(2)) + 5.0) * 2 + 155 - h / 2))
        y0, x0 = max(0, dy), max(0, dx)
        y1, x1 = min(310, dy + h), min(398, dx + w)
        canvas[y0:y1, x0:x1] = m[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
        a = canvas[..., 3:4]
        tc = np.array(t, np.float32)
        if ov:
            mc = canvas[..., :3]
            o = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
            out[..., :3] = out[..., :3] * (1 - a) + o * a
        else:
            out[..., :3] = out[..., :3] * (1 - a) + canvas[..., :3] * tc * a
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")


def saturation(im, glow=None, lit=0.2):
    """(median S of lit non-glow body pixels, share of body pixels with S < 0.15)."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32) / 255
    body = a[..., 3] > 0.5
    if glow is not None:
        g = np.asarray(glow.convert("RGBA").resize(im.size, Image.BILINEAR)).astype(np.float32)[..., 3] / 255
        body_ng = body & (g < 0.15)
    else:
        body_ng = body
    rgb = a[..., :3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    S = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    litm = body_ng & (mx > lit)
    med = float(np.median(S[litm])) if litm.any() else 0.0
    grey = float((S[body] < 0.15).mean()) if body.any() else 0.0
    return med, grey
