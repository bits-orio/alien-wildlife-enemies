"""Colour round: palette pages and the saturation check (HD-SPEC "Bright
colour, never grey").

    python3 palettes.py page <raw_dir> <out.png> <title> [dir]
    python3 palettes.py strip <out.png> <pageA.png> <pageB.png> <pageC.png>
    python3 palettes.py sat <raw_dir> [dir]      # prints the numbers

page: the game camera at 128 px per tile, calm and mad, beside the tesla
turret firing its beam, by day (top) and by night (bottom).
sat: median HSV saturation of the lit, non-glow pixels (the colour layers,
alpha > 0.5) and the share of near-grey pixels (saturation < 0.15), against
the vanilla medium spitter and small biter (mask-tinted the way the engine
tints them).
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import wpost, lineup
from review import font

PX = 128


def page(raw, out, title, d=4):
    rows = []
    for night in (False, True):
        cv = lineup.Canvas(10.4, 3.9, night)
        gy = 3.35 * PX
        lineup.new_wraith(cv, raw, (2.0 * PX, gy), d, 0, "calm")
        lineup.new_wraith(cv, raw, (5.0 * PX, gy), d, 0, "mad")
        lineup.tesla(cv, (8.6 * PX, gy - 0.9 * PX), beam_to=(6.0 * PX, gy - 2.3 * PX))
        rows.append(cv.image())
    W = rows[0].size[0]
    H = sum(r.size[1] for r in rows) + 44
    sheet = Image.new("RGB", (W, H), (18, 18, 20))
    dr = ImageDraw.Draw(sheet)
    dr.text((10, 8), "%s   (calm | mad | tesla turret; day above, night below; 128 px per tile)" % title,
            fill=(240, 240, 240), font=font(24))
    y = 44
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.size[1]
    sheet.save(out)
    print(out, sheet.size)


def strip(out, pages):
    ims = [Image.open(p) for p in pages]
    ims = [im.resize((im.size[0] // 2, im.size[1] // 2), Image.LANCZOS) for im in ims]
    W = sum(i.size[0] for i in ims) + 8 * (len(ims) - 1)
    H = max(i.size[1] for i in ims)
    sheet = Image.new("RGB", (W, H), (40, 40, 44))
    x = 0
    for im in ims:
        sheet.paste(im, (x, 0))
        x += im.size[0] + 8
    sheet.save(out)
    print(out, sheet.size)


def stats(rgba):
    a = np.asarray(rgba).astype(np.float32) / 255
    m = a[..., 3] > 0.5
    rgb = a[..., :3][m]
    mx, mn = rgb.max(axis=1), rgb.min(axis=1)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    return float(np.median(sat)), float((sat < 0.15).mean()), int(m.sum())


def wraith_colour(raw, d):
    """Body + tendril colour layers of one frame on a transparent canvas."""
    cv = Image.new("RGBA", (int(4 * PX), int(4 * PX)), (0, 0, 0, 0))
    pos = (2 * PX, 3.4 * PX)
    for name, dd in (("wraith_body_run", 0), ("wraith_tend_run", (d // 2) * 2)):
        l = wpost.layer(raw, name, "color", dd, 0)
        if l:
            im, (ox, oy) = l
            cv.alpha_composite(im, (int(pos[0] - ox), int(pos[1] - oy)))
    return cv


def vanilla_spitter(d):
    cv = lineup.Canvas(4, 4, False)
    cv.c[:] = 0
    # draw on an empty canvas with alpha tracking: reuse the tint code
    S = lineup.BASE + "spitter/"
    idx = d * 16
    fi, loc = idx // 90, idx % 90
    base = lineup.cut(S + "spitter-run-%d.png" % (fi + 1), 250, 220, 6, loc)
    return tint_masks(base, S, "spitter-run", fi, loc, (250, 220), ((250, 196), (248, 194)), (-17 + 11) * 2,
                      (0.7, 0.2, 0.3), (0.6, 0.5, 0.5))


def vanilla_biter(d):
    S = lineup.BASE + "biter/"
    idx = d * 16
    fi, loc = idx // 64, idx % 64
    base = lineup.cut(S + "biter-run-%d.png" % (fi + 1), 398, 310, 8, loc)
    import re
    def wh(n):
        t = open(S + n + ".lua").read()
        return int(re.search(r"width\s*=\s*(\d+)", t).group(1)), int(re.search(r"height\s*=\s*(\d+)", t).group(1))
    return tint_masks(base, S, "biter-run", fi, loc, (398, 310), (wh("biter-run-mask1"), wh("biter-run-mask2")), -64,
                      (0.60, 0.58, 0.51), (0.62, 0.55, 0.2), ll=8)


def tint_masks(base, S, stem, fi, loc, size, msizes, dy, t1, t2, ll=6):
    b = np.asarray(base).astype(np.float32) / 255
    for (mf, t, overlay), (w, h) in zip(((stem + "-mask1", t1, False), (stem + "-mask2", t2, True)), msizes):
        m = lineup.cut(S + "%s-%d.png" % (mf, fi + 1), w, h, ll, loc)
        canvas = Image.new("RGBA", size, (0, 0, 0, 0))
        canvas.paste(m, (int(size[0] / 2 - w / 2), int(size[1] / 2 - h / 2 + dy)))
        mm = np.asarray(canvas).astype(np.float32) / 255
        a = mm[..., 3:4]
        tc = np.array(t, np.float32)
        if overlay:
            mc = mm[..., :3]
            ov = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
            b[..., :3] = b[..., :3] * (1 - a) + ov * a
        else:
            b[..., :3] = b[..., :3] * (1 - a) + mm[..., :3] * tc * a
    return Image.fromarray((np.clip(b, 0, 1) * 255).astype(np.uint8), "RGBA")


def sat(raw, d=4):
    out = {}
    out["wraith"] = stats(wraith_colour(raw, d))
    out["medium spitter"] = stats(vanilla_spitter(d))
    out["small biter"] = stats(vanilla_biter(d))
    for k, (med, grey, n) in out.items():
        print("%-15s median saturation %.2f   near-grey (s < 0.15) %4.1f %%   (%d px)" % (k, med, grey * 100, n))
    return out


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "page":
        page(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 4)
    elif cmd == "strip":
        strip(sys.argv[2], sys.argv[3:])
    elif cmd == "sat":
        sat(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
