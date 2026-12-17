"""Saturation check (HD-SPEC "Bright colour, never grey").
    python3 sat_check.py <label=frame.png> [...]
For each colour frame (opaque pixels, lit: HSV value > 0.15, so deep
cavities and cast shadows do not count): median HSV saturation and the share
of near-grey pixels (saturation < 0.15) among all opaque body pixels.
Vanilla references first: the big biter (run, direction 5, mask tints
applied as in game) and the vanilla scrap piles (scrap.png rows 0-1)."""
import os, sys, tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_argv = sys.argv
sys.argv = ["lineup", os.path.join(tempfile.gettempdir(), "sat_check_dummy.png"), "2"]
import lineup  # noqa: E402  (module-level run draws an empty dummy strip)
sys.argv = _argv


def stats(im):
    a = np.asarray(im.convert("RGBA")).astype(np.float32) / 255
    m = a[..., 3] > 0.98
    rgb = a[m][:, :3]
    mx, mn = rgb.max(axis=1), rgb.min(axis=1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lit = mx > 0.15
    return float(np.median(sat[lit])), float((sat < 0.15).mean()), float(mx.mean())


rows = []
big = [l for l in lineup.item_biter(5) if l[2] == "color"][0][0]
rows.append(("vanilla big biter", stats(big)))
scrap = Image.open(lineup.SA + "entity/scrap/scrap.png").crop((0, 0, 1024, 256))
rows.append(("vanilla scrap piles", stats(scrap)))
for arg in sys.argv[1:]:
    lab, _, path = arg.partition("=")
    rows.append((lab, stats(Image.open(path))))
print("%-28s %18s %16s %10s" % ("", "median sat (lit)", "near-grey share", "mean V"))
for lab, (ms, ng, v) in rows:
    print("%-28s %18.2f %15.0f%% %10.2f" % (lab, ms, ng * 100, v))
