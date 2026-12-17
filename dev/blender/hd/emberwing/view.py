"""Quick look at raw emberwing frames: colour + glow + shadow composited on
Vulcanus-floor colour at a chosen px per tile, side by side, plus a grey
(squint test) copy below.
    python3 view.py <raw_dir> <out.png> <anim:dir:frame,...> [glow_key|-] [px_per_tile] [enlarge]
px_per_tile 64 = the game at zoom 2, 32 = zoom 1; enlarge scales the result
with nearest neighbour (pixel peeping)."""
import os, sys
from PIL import Image, ImageOps
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hdpost as cpost

FLOOR = (52, 45, 42)
raw, out, keys = sys.argv[1], sys.argv[2], sys.argv[3]
gk = sys.argv[4] if len(sys.argv) > 4 else "glow"
ppt = int(sys.argv[5]) if len(sys.argv) > 5 else 128
enl = int(sys.argv[6]) if len(sys.argv) > 6 else 1
tiles = []
for k in keys.split(","):
    a, d, f = k.split(":")
    tiles.append(cpost.composite(raw, a, int(d), int(f), ppt, None if gk == "-" else gk, bg=FLOOR))
W = sum(t.size[0] for t in tiles)
Hh = max(t.size[1] for t in tiles)
sheet = Image.new("RGB", (W, Hh * 2), FLOOR)
x = 0
for t in tiles:
    sheet.paste(t.convert("RGB"), (x, 0))
    sheet.paste(ImageOps.grayscale(t.convert("RGB")).convert("RGB"), (x, Hh))
    x += t.size[0]
if enl > 1:
    sheet = sheet.resize((sheet.size[0] * enl, sheet.size[1] * enl), Image.NEAREST)
sheet.save(out)
print(out, sheet.size)
