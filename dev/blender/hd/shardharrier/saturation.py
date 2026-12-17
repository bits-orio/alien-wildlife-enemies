"""Colour check (HD-SPEC "Bright colour, never grey"): median HSV saturation
of the lit, non-glow body pixels and the share of near-grey pixels
(saturation < 0.15), for the harrier's colour layer (neutral, and with the
calm and hunting body tints the prototypes apply) and for vanilla enemies
drawn the same way (medium biter, medium spitter; masks tinted).
    python3 saturation.py <raw_dir> <dir16> <frame> [anim]"""
import os, sys
import numpy as np
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hpost, lineup
from look import CALM, HUNT


def stats(im):
    a = np.asarray(im.convert("RGBA")).astype(np.float32) / 255
    body = a[..., 3] > 0.9
    rgb = a[..., :3][body]
    mx, mn = rgb.max(1), rgb.min(1)
    sat = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    lit = mx > 0.12                      # leave out the darkest shadowed pixels
    return float(np.median(sat[lit])), float((sat < 0.15).mean()), int(body.sum())


if __name__ == "__main__":
    raw, d, f = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    anim = sys.argv[4] if len(sys.argv) > 4 else "run"
    col, _, _ = hpost.load(raw, "color", anim, d, f, 128)
    rows = [("harrier, neutral sheet", col), ("harrier, calm tint", hpost.tinted(col, CALM[0])), ("harrier, hunting tint", hpost.tinted(col, HUNT[0]))]
    for name, fn in (("vanilla medium biter", lineup.medium_biter), ("vanilla medium spitter", lineup.spitter)):
        c = Image.new("RGBA", (900, 700), (0, 0, 0, 0))
        fn(c, d, 450, 450, 128, shadow=False)
        rows.append((name, c))
    for name, im in rows:
        med, grey, n = stats(im)
        print("%-26s median saturation %.3f   near-grey share %4.1f %%   (%d px)" % (name, med, grey * 100, n))
