"""Compare the colour classes of rendered frames with vanilla scrap.png.
    python3 palette_check.py <frame.png> [...]
Per hue class (blue paint, maroon paint, gold leaf, rust, dark, grey): pixel
share and the 20/50/85th percentile sRGB values, for vanilla first, then the
given frames (opaque pixels only)."""
import colorsys, sys
import numpy as np
from PIL import Image

VAN = "/home/shobhitg/factorio-2.1/data/space-age/graphics/entity/scrap/scrap.png"


def classes(path, crop=None):
    im = Image.open(path).convert("RGBA")
    if crop:
        im = im.crop(crop)
    a = np.asarray(im).astype(float)
    px = a[a[..., 3] > 250][:, :3]
    px = px[:: max(1, len(px) // 40000)]
    out = {k: [] for k in ("blue", "red", "gold", "rust", "dark", "grey")}
    for p in px:
        h, s, v = colorsys.rgb_to_hsv(*(p / 255))
        if v < 0.18:
            out["dark"].append(p)
        elif s < 0.22:
            out["grey"].append(p)
        elif 0.55 < h < 0.72:
            out["blue"].append(p)
        elif h > 0.93 or h < 0.03:
            out["red"].append(p)
        elif 0.1 < h < 0.17 and s > 0.4:
            out["gold"].append(p)
        elif 0.03 <= h <= 0.1:
            out["rust"].append(p)
        else:
            out["grey"].append(p)
    n = len(px)
    res = {}
    for k, v in out.items():
        v = np.array(v)
        if len(v):
            res[k] = (len(v) / n, np.percentile(v, 20, axis=0).astype(int), np.median(v, axis=0).astype(int),
                      np.percentile(v, 85, axis=0).astype(int))
    return res


def show(name, r):
    print("==", name)
    for k, (sh, p20, p50, p85) in r.items():
        print("  %-5s %4.0f%%  p20 %-14s p50 %-14s p85 %s" % (k, sh * 100, p20, p50, p85))


show("vanilla scrap (rows 0-1)", classes(VAN, (0, 0, 1024, 256)))
for f in sys.argv[1:]:
    show(f, classes(f))
