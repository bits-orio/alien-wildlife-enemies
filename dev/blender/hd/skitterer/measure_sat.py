"""HD-SPEC "Bright colour, never grey": saturation of the colour layer.

    python3 measure_sat.py <raw_dir> [dirs]     the new skitterer (raw frames)
    python3 measure_sat.py vanilla [dirs]       small biter, small/medium wriggler
    python3 measure_sat.py old [dirs]           the old skitterer sheet

Body = colour pixels with alpha > 0.9; glow pixels (calm glow alpha > 0.08)
are left out for the new creature; lit = HSV value > 0.3. Prints the median
saturation of lit body pixels and the share of body pixels with
saturation < 0.15 (near-grey). Vanilla is measured as the engine draws it
(base sprite with its tint masks).
"""
import os, sys
import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare as C


def hsv(rgb):
    mx = rgb.max(axis=-1)
    mn = rgb.min(axis=-1)
    s = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    return s, mx


def stats(rgb, body, exclude=None):
    s, v = hsv(rgb)
    m = body if exclude is None else body & ~exclude
    lit = m & (v > 0.3)
    return float(np.median(s[lit])) if lit.any() else 0.0, float((s[m] < 0.15).mean()) if m.any() else 0.0, int(m.sum())


def drawn(layers, zoom=4):
    """Composite the non-shadow layers onto a transparent canvas: rgb + alpha."""
    W = H = 900
    cv = np.zeros((H, W, 3), np.float32)
    al = np.zeros((H, W, 3), np.float32)
    gb = np.zeros_like(cv)
    norm = [L for L in layers if L.kind == "normal"]
    C.draw(cv, gb, norm, W / 2, H / 2, zoom)
    base = norm[0]
    white = Image.merge("RGBA", (Image.new("L", base.img.size, 255),) * 3 + (base.img.getchannel("A"),))
    C.draw(al, np.zeros_like(al), [C.Layer(white, base.scale, base.shift)], W / 2, H / 2, zoom)
    return cv, al[..., 0]


def report(name, vals):
    med = np.mean([v[0] for v in vals])
    grey = np.mean([v[1] for v in vals])
    print("%-28s median S (lit body) %.3f   near-grey share %.1f %%" % (name, med, 100 * grey))
    return med, grey


if __name__ == "__main__":
    what = sys.argv[1]
    dirs = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "3,10").split(",")]
    if what == "vanilla":
        for name, fn in (("vanilla small biter", lambda d: C.small_biter(d)),
                         ("vanilla small wriggler", lambda d: C.wriggler(d, 0, C.SMALL_WRIG)),
                         ("vanilla medium wriggler", lambda d: C.wriggler(d, 0, C.MED_WRIG))):
            vals = []
            for d in dirs:
                cv, al = drawn(fn(d))
                vals.append(stats(cv, al > 0.9))
            report(name, vals)
    elif what == "old":
        vals = []
        for d in dirs:
            cv, al = drawn(C.old_skitter(d))
            vals.append(stats(cv, al > 0.9))
        report("old skitterer (colour)", vals)
    else:
        import post_hd as P
        raw = what
        vals = []
        for d in dirs:
            im, _, _ = P.load(raw, "color", "run", d, 0)
            a = np.asarray(im).astype(np.float32) / 255
            body = a[..., 3] > 0.9
            ex = None
            if os.path.exists(os.path.join(raw, "glow-run_%02d_00.png" % d)):
                g, _, _ = P.load(raw, "glow", "run", d, 0, fpx=128)
                ga = np.asarray(g).astype(np.float32)[..., 3] / 255
                if ga.shape == body.shape:
                    ex = ga > 0.08
            vals.append(stats(a[..., :3], body, ex))
        report(os.path.basename(raw.rstrip("/")), vals)
