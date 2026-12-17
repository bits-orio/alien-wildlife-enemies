"""Saturation measure (HD-SPEC "Bright colour, never grey"): median HSV
saturation of a creature's lit, non-glow body pixels, and the share of
near-grey pixels (saturation under 0.15).

    python3 saturation.py <image.png> [...]       RGBA images, alpha = body
Lit: value between 0.12 and 0.92 (shadow cores and glow cores left out).
Vanilla references are measured the same way from their colour sheets.
"""
import sys, os
import numpy as np
from PIL import Image

SA = os.path.expanduser("~/factorio-2.1/data/")


def measure(im):
    a = np.asarray(im.convert("RGBA")).astype(np.float32) / 255.0
    body = a[..., 3] > 0.8
    rgb = a[..., :3][body]
    mx, mn = rgb.max(1), rgb.min(1)
    v = mx
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lit = (v > 0.12) & (v < 0.92)
    s = s[lit]
    return float(np.median(s)), float((s < 0.15).mean()), int(lit.sum())


def vanilla():
    out = {}
    b = Image.open(SA + "base/graphics/entity/biter/biter-run-1.png")
    out["vanilla biter (run sheet 1, untinted base)"] = measure(b)
    h = Image.open(SA + "space-age/graphics/entity/stomper/torso/head-main.png")
    out["vanilla stomper head (untinted base)"] = measure(h)
    return out


if __name__ == "__main__":
    for k, (med, grey, n) in vanilla().items():
        print("%-48s median S %.3f  near-grey %4.1f %%  (%d px)" % (k, med, grey * 100, n))
    for f in sys.argv[1:]:
        med, grey, n = measure(Image.open(f))
        print("%-48s median S %.3f  near-grey %4.1f %%  (%d px)" % (os.path.basename(f), med, grey * 100, n))
