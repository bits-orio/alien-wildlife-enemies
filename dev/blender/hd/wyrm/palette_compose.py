"""Palette round: per palette, the calm and hunting chain at 128 px per tile
on Vulcanus ground beside the vanilla small and medium demolisher (head and
segment), plus a strip of all palettes and saturation numbers.

    python3 palette_compose.py <render_root> <out_dir> A B C

<render_root>/<P>/chain_{neutral,calm,mad}.png come from wyrm_hd.py's palette job.
Saturation (HD-SPEC "Bright colour, never grey"): on the neutral render (the
game's colour layer), body pixels = alpha > 0.95 and not shadow; lit = HSV value
> 0.2; glow excluded (S > 0.6 and V > 0.7 and hue in red..yellow).
"""
import os, sys, glob, json
import numpy as np
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location("rc_helpers", os.path.join(os.path.dirname(os.path.abspath(__file__)), "compose_helpers.py"))
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)

root, out = sys.argv[1], sys.argv[2]
pals = sys.argv[3:] or ["A", "B", "C"]
ppt = 128.0
os.makedirs(out, exist_ok=True)


def hsv(rgb):
    rgb = rgb.astype(np.float32) / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6
    return h, s, mx


def measure(img):
    a = np.asarray(img.convert("RGBA"))
    rgb, al = a[..., :3], a[..., 3]
    h, s, v = hsv(rgb)
    body = (al > 242) & (v > 0.02)
    glow = (s > 0.6) & (v > 0.7) & ((h < 0.17) | (h > 0.95))
    lit = body & (v > 0.2) & ~glow
    return dict(median_sat_lit=round(float(np.median(s[lit])), 3) if lit.any() else None,
                near_grey_pct=round(float(100 * (s[body & ~glow] < 0.15).mean()), 1), body_px=int(body.sum()))


def vanilla_stats():
    frames = []
    for stem in ("lavaslug-head", "lavaslug-segment"):
        for d in range(0, 128, 16):
            im, _, _ = H.vframe(stem, d)
            frames.append(im)
    al = np.concatenate([np.asarray(f)[..., 3].ravel() for f in frames])
    rgb = np.concatenate([np.asarray(f)[..., :3].reshape(-1, 3) for f in frames])
    h, s, v = hsv(rgb)
    body = (al > 242) & (v > 0.02)
    glow = (s > 0.6) & (v > 0.7) & ((h < 0.17) | (h > 0.95))
    lit = body & (v > 0.2) & ~glow
    res = dict(demolisher=dict(median_sat_lit=round(float(np.median(s[lit])), 3), near_grey_pct=round(float(100 * (s[body & ~glow] < 0.15).mean()), 1)))
    # vanilla small biter base sheet (the engine tints it with masks; this is the untinted sheet)
    bi = Image.open(os.path.expanduser("~/factorio/data/base/graphics/entity/biter/biter-run-1.png")).convert("RGBA")
    a = np.asarray(bi)
    h, s, v = hsv(a[..., :3]); body = (a[..., 3] > 242) & (v > 0.02); lit = body & (v > 0.2)
    res["biter_untinted"] = dict(median_sat_lit=round(float(np.median(s[lit])), 3), near_grey_pct=round(float(100 * (s[body] < 0.15).mean()), 1))
    return res


stats = {"vanilla": vanilla_stats()}
panels = []
for P in pals:
    d = os.path.join(root, P)
    neutral = Image.open(os.path.join(d, "chain_neutral.png")).convert("RGBA")
    stats[P] = measure(neutral)
    rows = []
    for mood in ("calm", "mad"):
        im = Image.open(os.path.join(d, "chain_%s.png" % mood)).convert("RGBA")
        bb = im.getchannel("A").getbbox()
        im = im.crop((max(0, bb[0] - 30), max(0, bb[1] - 30), min(im.width, bb[2] + 30), min(im.height, bb[3] + 30)))
        rows.append(im)
    W = max(r.width for r in rows) + int(ppt * 8.5)
    Ht = sum(r.height for r in rows)
    cv = H.floor(W, Ht, ppt)
    y = 0
    for mood, r in zip(("calm", "hunting"), rows):
        cv.paste(H.catcher_on_floor(r, cv.crop((0, y, r.width, y + r.height))), (0, y))
        H.label(cv, (10, y + 8), "palette %s, %s (128 px per tile = zoom 4)" % (P, mood))
        y += r.height
    vx = max(r.width for r in rows)
    H.vanilla(cv, "lavaslug-head", 0.25, 32, vx + ppt * 2.6, Ht * 0.25, ppt)
    H.vanilla(cv, "lavaslug-segment", 0.5 * 0.5 * 1.36, 32, vx + ppt * 5.0, Ht * 0.72, ppt)
    H.label(cv, (vx + 10, 8), "vanilla small demolisher head and segment")
    st = stats[P]
    H.label(cv, (10, Ht - 22), "median saturation of lit body pixels %.2f (demolisher %.2f); near-grey %.1f %% (demolisher %.1f %%)" % (
        st["median_sat_lit"], stats["vanilla"]["demolisher"]["median_sat_lit"], st["near_grey_pct"], stats["vanilla"]["demolisher"]["near_grey_pct"]))
    cv.convert("RGB").save(os.path.join(out, "wyrm-palette-%s.png" % P))
    panels.append(cv)
# strip: all palettes side by side, at half size
k = 0.5
sm = [p.resize((int(p.width * k), int(p.height * k)), Image.LANCZOS) for p in panels]
strip = Image.new("RGB", (sum(p.width for p in sm) + 12 * (len(sm) - 1), max(p.height for p in sm)), (20, 18, 17))
x = 0
for p in sm:
    strip.paste(p.convert("RGB"), (x, 0)); x += p.width + 12
strip.save(os.path.join(out, "wyrm-palettes.png"))
json.dump(stats, open(os.path.join(out, "wyrm-palette-saturation.json"), "w"), indent=1)
print(json.dumps(stats, indent=1))
