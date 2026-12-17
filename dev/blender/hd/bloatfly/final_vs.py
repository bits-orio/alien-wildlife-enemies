"""Final before/after at true game scale (128 px per tile) from the
production raw frames: old fly, new calm, new mad, new mad at dusk, vanilla
strafers and spitter, directions 6 and 10.
    python3 final_vs.py <prod_raw_dir> <out.png>"""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], sys.argv[1], os.path.dirname(sys.argv[2])] + sys.argv[2:]
import importlib.util
from PIL import Image
spec = importlib.util.spec_from_file_location("pal", os.path.join(HERE, "palettes.py"))
RAW, OUT = sys.argv[1], sys.argv[3]
import fpost, lineup
PPT = 128
# reuse the cell builders of palettes.py without running its main part
src = open(os.path.join(HERE, "palettes.py")).read().split("stats = {}")[0]
ns = {"__file__": os.path.join(HERE, "palettes.py")}
sys.argv = [sys.argv[0], RAW, os.path.dirname(OUT)]
exec(compile(src, "palettes.py", "exec"), ns)
rows = []
for d in (6, 10):
    o = lineup.old_fly("fly", d, 0, PPT, 0.0)
    oc = lineup.ground_tile(o.size, PPT)
    oc.alpha_composite(o)
    gx, gy = o.size[0] // 2 - int(0.6 * PPT), int(o.size[1] * 0.75)
    W, H = int(5.0 * PPT), int(4.6 * PPT)
    x0, y0 = int(gx - W * 0.44), int(gy - H * 0.36 - 2.31 * PPT)
    rows.append([("old fly", oc.crop((x0, y0, x0 + W, y0 + H)).convert("RGB")),
                 ("new calm", ns["fly_cell"](RAW, "fly", d, 0, "glowcalm")),
                 ("new mad", ns["fly_cell"](RAW, "fly", d, 0, "glow")),
                 ("new mad at dusk", ns["fly_cell"](RAW, "fly", d, 0, "glow", dusk=0.6)),
                 ("vanilla small strafer (torso+head)", ns["vanilla"](lineup.strafer(d, 0.9, (125, 124, 111), (103, 151, 11), 0.2, PPT))),
                 ("vanilla medium spitter", ns["vanilla"](lineup.spitter(d, PPT)))])
g = ns["grid"](rows, "Bloat Fly HD (palette B, 1.5x, production sheets) vs old and vanilla: true game scale 128 px per tile (zoom 4), dirs 6 and 10")
g.save(OUT)
print(OUT, g.size)
