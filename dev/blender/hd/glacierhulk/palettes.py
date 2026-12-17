"""Palette round (HD-SPEC "Bright colour, never grey"): per palette, calm and
mad at the game camera, 128 px per tile, beside the vanilla behemoth biter
and big stomper, with the saturation numbers; then all three in one strip.
    python3 palettes.py <out_dir> <d> A=<raw_dir> B=<raw_dir> C=<raw_dir>
Saturation is measured on the colour layer: body pixels (alpha > 0.5);
"lit" = HSV value >= 0.2, and not under the glow layer (glow alpha < 0.1).
near-grey = body pixels with saturation < 0.15."""
import os, sys, json
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hpost as post, look, vanilla
from PIL import Image, ImageDraw

NAMES = {"A": "A  sapphire basalt (recommended)", "B": "B  teal-black stone, gold veins", "C": "C  iron-red rock under blue ice"}


def hsv(rgb):
    mx = rgb.max(-1)
    mn = rgb.min(-1)
    s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    return s, mx


def measure_rgba(arr, glow=None):
    a = arr[..., 3] / 255.0
    rgb = arr[..., :3] / 255.0
    body = a > 0.5
    s, v = hsv(rgb)
    lit = body & (v >= 0.2)
    if glow is not None:
        lit &= glow < 0.1
    return dict(median_sat_lit=round(float(np.median(s[lit])), 3) if lit.any() else 0.0,
                near_grey_share=round(float((s[body] < 0.15).mean()), 3), body_px=int(body.sum()))


def measure_hulk(raw, d):
    col, ox, oy = post.load(raw, "color-run", d, 0, 128)
    g, gx, gy = post.load(raw, "glow-run", d, 0, 128)
    ga = np.zeros(col.size[::-1])
    gi = np.asarray(g)[..., 3] / 255.0
    x0, y0 = int(round(ox - gx)), int(round(oy - gy))
    h, w = ga.shape
    gh, gw = gi.shape
    ys, xs = max(0, y0), max(0, x0)
    ye, xe = min(h, y0 + gh), min(w, x0 + gw)
    ga[ys:ye, xs:xe] = gi[ys - y0:ye - y0, xs - x0:xe - x0]
    return measure_rgba(np.asarray(col).astype(np.float32), ga)


def measure_vanilla(d):
    out = {}
    for name, fn in (("behemoth", lambda: vanilla.behemoth(d, 0, 128)), ("big stomper body", lambda: vanilla.stomper_body(d, 128))):
        im, _, _ = fn()
        arr = np.asarray(im).astype(np.float32)
        # the shadow is composited under the colour: keep only coloured pixels
        arr = arr.copy()
        dark = arr[..., :3].max(-1) < 3
        arr[dark, 3] = 0
        out[name] = measure_rgba(arr)
    return out


def panel(raw, d, key, stats, vstats):
    bg = look.SNOW
    calm, ox, oy = look.composite(raw, "run", d, 0, 128, bg, (0.25, 0.9, 1.0), 0.7)
    mad, _, _ = look.composite(raw, "run", d, 0, 128, bg, (0.72, 0.4, 1.0), 1.0)
    arr = np.asarray(calm.convert("RGB")).astype(int)
    ys, xs = np.where(abs(arr - np.array(bg)).sum(2) > 10)
    box = (xs.min() - 8, ys.min() - 8, xs.max() + 8, ys.max() + 8)
    cells = [("calm", calm.crop(box), oy - box[1]), ("mad", mad.crop(box), oy - box[1])]
    for name, fn in (("vanilla behemoth biter", lambda: vanilla.behemoth(d, 0, 128)), ("vanilla big stomper (body)", lambda: vanilla.stomper_body(d, 128))):
        im, x, y = fn()
        t = Image.new("RGBA", im.size, (*bg, 255))
        t.alpha_composite(im)
        cells.append((name, t, y))
    up = max(c[2] for c in cells)
    down = max(c[1].size[1] - c[2] for c in cells)
    pad = 40
    W = sum(c[1].size[0] for c in cells) + pad * (len(cells) + 1)
    H = int(up + down) + 2 * pad + 70
    sheet = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 8), "Glacier Hulk palette %s  |  game camera, 128 px per tile (zoom 4), run frame, direction %d" % (NAMES[key], d), fill=(20, 20, 60))
    dr.text((pad, 24), "colour layer: median saturation of lit pixels %.2f, near-grey share %.0f %%   |   behemoth %.2f / %.0f %%, big stomper %.2f / %.0f %%" % (
        stats["median_sat_lit"], 100 * stats["near_grey_share"], vstats["behemoth"]["median_sat_lit"], 100 * vstats["behemoth"]["near_grey_share"],
        vstats["big stomper body"]["median_sat_lit"], 100 * vstats["big stomper body"]["near_grey_share"]), fill=(20, 20, 60))
    x = pad
    for label, im, oyy in cells:
        sheet.paste(im.convert("RGB"), (int(x), int(70 + pad + up - oyy)))
        dr.text((x, 50), label, fill=(150, 20, 20))
        x += im.size[0] + pad
    return sheet


def main():
    out, d = sys.argv[1], int(sys.argv[2])
    jobs = dict(a.split("=", 1) for a in sys.argv[3:])
    vstats = measure_vanilla(d)
    report = {"vanilla": vstats}
    sheets = []
    for key in sorted(jobs):
        st = measure_hulk(jobs[key], d)
        report[key] = st
        sh = panel(jobs[key], d, key, st, vstats)
        p = os.path.join(out, "glacierhulk-palette-%s.png" % key)
        sh.save(p)
        sheets.append(sh)
        print(p, sh.size, st)
    # the strip: the three calm/mad pairs side by side (vanilla once)
    W = max(s.size[0] for s in sheets)
    strip = Image.new("RGB", (W, sum(s.size[1] for s in sheets)), look.SNOW)
    y = 0
    for s in sheets:
        strip.paste(s, (0, y))
        y += s.size[1]
    strip.save(os.path.join(out, "glacierhulk-palettes.png"))
    json.dump(report, open(os.path.join(out, "glacierhulk-palettes.json"), "w"), indent=1)
    print("REPORT", json.dumps(report))


if __name__ == "__main__":
    main()
