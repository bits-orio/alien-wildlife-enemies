"""The emberwing beside vanilla flyers and a spitter, at true game size, on
Vulcanus ground (a crop of the game's volcanic-soil-dark tile texture).

    python3 lineup_vanilla.py <raw_dir> <out.png> <anim:dir:frame,...> [zoom] [glow_key|-] [old]

Columns: new emberwing (colour + glow + shadow), [the old emberwing sheet
frame], medium spitter (mask-tinted), destroyer, defender; same facing.
zoom 2 = 64 screen px per tile (output pixels = screen pixels)."""
import os, re, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import hdpost as cpost

DATA = os.path.expanduser("~/factorio-2.1/data/")
SP = DATA + "base/graphics/entity/spitter/"
MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
GROUND = DATA + "space-age/graphics/terrain/vulcanus/volcanic-soil-dark.png"
MED = (0.7, (0.7, 0.2, 0.3), (0.6, 0.5, 0.5))


def ground(w, h, zoom):
    g = Image.open(GROUND).convert("RGBA").crop((0, 320, 1024, 576))   # the 4x4-tile variants
    k = zoom / 2.0                 # texture is 64 px per tile (zoom 2)
    g = g.resize((int(1024 * k), int(256 * k)), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), (40, 34, 32, 255))
    for y in range(0, h, g.size[1]):
        for x in range(0, w, g.size[0]):
            out.alpha_composite(g, (x, y))
    return out


def lua(path):
    t = open(path).read()
    g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", t).group(1))
    sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", t)
    nf = len(re.findall(r'"-\d+\.png"', t))
    return g("width"), g("height"), g("line_length"), g("lines_per_file"), (float(sh.group(1)), float(sh.group(2))), nf


def cut(stem, idx):
    w, h, ll, lpf, sh, nf = lua(SP + stem + ".lua")
    fi = idx // (ll * lpf)
    r = (idx % (ll * lpf)) // ll
    c = idx % ll
    im = Image.open(SP + "%s-%d.png" % (stem, fi + 1)).convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))
    return im, sh


def spitter(d, zoom):
    """Medium spitter, run frame 0, facing d (16 dirs); layers placed by
    their shifts (by_pixel at 32 px per tile x multiply_shift)."""
    scale, t1, t2 = MED
    idx = d * 16
    base, bsh = cut("spitter-run", idx)
    k = scale * 0.5 * zoom            # sheet px -> screen px
    W, Hh = 520, 420
    cv = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))

    def place(im, sh, tint=None, overlay=False, alpha=1.0):
        im = im.resize((max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k))), Image.LANCZOS)
        a = np.asarray(im).astype(np.float32) / 255
        if alpha != 1.0:
            a[..., 3] *= alpha
        x = W / 2 - im.size[0] / 2 + sh[0] * scale * zoom
        y = Hh / 2 - im.size[1] / 2 + sh[1] * scale * zoom
        if tint is not None:
            tc = np.array(tint, np.float32)
            region = np.asarray(cv.crop((int(x), int(y), int(x) + im.size[0], int(y) + im.size[1]))).astype(np.float32) / 255
            if overlay:
                mc = a[..., :3]
                rgb = np.where(region[..., :3] < 0.5, 2 * region[..., :3] * mc * tc, 1 - 2 * (1 - region[..., :3]) * (1 - mc * tc))
            else:
                rgb = a[..., :3] * tc
            a = np.dstack([rgb, a[..., 3:4]])
        cv.alpha_composite(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA"), (int(round(x)), int(round(y))))
    sh_im, ssh = cut("spitter-run-shadow", idx)
    sa = np.asarray(sh_im).astype(np.float32)
    sh_im = Image.fromarray(np.dstack([np.zeros_like(sa[..., 0])] * 3 + [sa[..., 3] * 0.55]).astype(np.uint8), "RGBA")
    place(sh_im, ssh)
    place(base, bsh)
    m1, s1 = cut("spitter-run-mask1", idx)
    place(m1, s1, t1)
    m2, s2 = cut("spitter-run-mask2", idx)
    place(m2, s2, t2, overlay=True)
    return cv


def robot(name, d, n_dir, w, h, ll, shift, sw, shh, sshift, zoom, height=1.0):
    """A combat robot frame (scale 0.5) and its shadow, flying 'height'."""
    E = DATA + "base/graphics/entity/%s-robot/" % name
    k = 0.5 * zoom
    W, Hh = 360, 360
    cv = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
    i = d % ll
    s = Image.open(E + "%s-robot-shadow.png" % name).convert("RGBA").crop((i * sw, 0, i * sw + sw, shh))
    sa = np.asarray(s).astype(np.float32)
    s = Image.fromarray(np.dstack([np.zeros_like(sa[..., 0])] * 3 + [sa[..., 3] * 0.55]).astype(np.uint8), "RGBA")
    s = s.resize((int(sw * k), int(shh * k)), Image.LANCZOS)
    cv.alpha_composite(s, (int(W / 2 - s.size[0] / 2 + sshift[0] * zoom), int(Hh / 2 - s.size[1] / 2 + sshift[1] * zoom)))
    im = Image.open(E + "%s-robot.png" % name).convert("RGBA").crop((i * w, 0, i * w + w, h))
    im = im.resize((int(w * k), int(h * k)), Image.LANCZOS)
    cv.alpha_composite(im, (int(W / 2 - im.size[0] / 2 + shift[0] * zoom), int(Hh / 2 - im.size[1] / 2 + shift[1] * zoom)))
    return cv


def old_ew(d, f, zoom, bg=None):
    """The old emberwing from graphics/cinder (sheet 64 px per tile, scale 0.5)."""
    import importlib.util
    S = {}
    src = open(os.path.join(MOD, "prototypes", "cinder_sprites.lua")).read()
    def entry(key):
        m = re.search(r"\s%s = \{ (.*?) \},\n" % key, src)
        t = m.group(1)
        g = lambda k: float(re.search(k + r" = ([-\d.]+)", t).group(1))
        fn = re.search(r'filenames = \{ "([^"]+)"', t).group(1)
        sh = re.search(r"shift = \{ ([-\d.]+), ([-\d.]+) \}", t)
        return fn, int(g("width")), int(g("height")), int(g("line_length")), int(g("frame_count")), float(sh.group(1)), float(sh.group(2)), g("scale")
    W, Hh = bg.size if bg is not None else (520, 520)
    cv = bg.copy() if bg is not None else Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
    dy = 0.35 * Hh       # the flyer is drawn well above its unit position
    for key, kind in (("emberwing_run_shadow", "s"), ("emberwing_run", "c"), ("emberwing_run_glow", "g")):
        fn, w, h, ll, fc, sx, sy, scale = entry(key)
        idx = d * fc + f
        im = Image.open(os.path.join(MOD, "graphics", "cinder", fn)).convert("RGBA")
        fr = im.crop(((idx % ll) * w, (idx // ll) * h, (idx % ll) * w + w, (idx // ll) * h + h))
        k = scale * zoom
        fr = fr.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
        x, y = int(W / 2 - fr.size[0] / 2 + sx * 32 * zoom), int(Hh / 2 - fr.size[1] / 2 + sy * 32 * zoom + dy)
        if kind == "s":
            a = np.asarray(fr).astype(np.float32)
            fr = Image.fromarray(np.dstack([np.zeros_like(a[..., 0])] * 3 + [a[..., 3] * 0.55]).astype(np.uint8), "RGBA")
            cv.alpha_composite(fr, (x, y))
        elif kind == "c":
            cv.alpha_composite(fr, (x, y))
        else:
            big = Image.new("RGBA", cv.size, (0, 0, 0, 0))
            big.paste(fr, (x, y))
            cv = cpost.add_glow(cv, big).convert("RGBA")
    return cv


def main():
    raw, out, keys = sys.argv[1], sys.argv[2], sys.argv[3]
    zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
    gk = sys.argv[5] if len(sys.argv) > 5 else "glow"
    with_old = len(sys.argv) > 6 and sys.argv[6] == "old"
    rows = []
    for k in keys.split(","):
        a, d, f = k.split(":")
        d, f = int(d), int(f)
        cells = [cpost.composite(raw, a, d, f, int(32 * zoom), None if gk == "-" else gk, bg=(0, 0, 0))]
        # composite() fills the background; make it transparent again
        c = cells[0]
        if with_old:
            cells.append(old_ew(d, f, zoom, ground(520, 520, zoom)))
        cells.append(spitter(d, zoom))
        cells.append(robot("destroyer", d * 2, 32, 88, 77, 32, (2.5, -1.25), 108, 66, (23.5, 19), zoom))
        cells.append(robot("defender", d, 16, 56, 59, 16, (0, 0.25), 88, 50, (25.5, 19), zoom))
        rows.append(cells)
    Hh = max(c.size[1] for r in rows for c in r)
    W = max(sum(c.size[0] for c in r) for r in rows)
    sheet = ground(W, Hh * len(rows), zoom)
    for ri, r in enumerate(rows):
        x = 0
        for ci, c in enumerate(r):
            if ci == 0:
                # cpost.composite has an opaque bg (black): key it out by
                # rebuilding over the ground
                bg = sheet.crop((x, ri * Hh + (Hh - c.size[1]) // 2, x + c.size[0], ri * Hh + (Hh - c.size[1]) // 2 + c.size[1]))
                c = compose_on(raw, k_of(keys, ri), zoom, gk, bg)
            sheet.alpha_composite(c, (x, ri * Hh + (Hh - c.size[1]) // 2))
            x += c.size[0]
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


def k_of(keys, i):
    a, d, f = keys.split(",")[i].split(":")
    return a, int(d), int(f)


def compose_on(raw, key, zoom, gk, bg):
    """cpost.composite, but over a given background image (the ground)."""
    anim, d, f = key
    fpx = int(32 * zoom)
    col, ox, oy = cpost.load(raw, "color-" + anim, d, f, fpx)
    sh, sx, sy = cpost.load(raw, "shadow-" + anim, d, f, fpx)
    sh.putalpha(sh.getchannel("A").point(lambda v: int(v * 0.6)))
    x0 = min(-ox, -sx); y0 = min(-oy, -sy)
    t = bg.copy().convert("RGBA")
    t.alpha_composite(sh, (int(-sx - x0), int(-sy - y0)))
    t.alpha_composite(col, (int(-ox - x0), int(-oy - y0)))
    if gk != "-" and os.path.exists(cpost.raw_path(raw, gk + "-" + anim, d, f)):
        gl, _, _ = cpost.load(raw, gk + "-" + anim, d, f, fpx)
        big = Image.new("RGBA", t.size, (0, 0, 0, 0))
        big.paste(gl, (int(-ox - x0), int(-oy - y0)))
        t = cpost.add_glow(t, big).convert("RGBA")
    return t


if __name__ == "__main__":
    main()
