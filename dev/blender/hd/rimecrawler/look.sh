#!/usr/bin/env bash
# look.sh <name> [dirs] [samples]: look render + game-size sheet + raw close-ups
set -u
here="$(cd "$(dirname "$0")" && pwd)"
W=/data/src/mts-promo-media/alien-wildlife-enemies/hd/rimecrawler/work
n=$1; dirs=${2:-2,6}; spp=${3:-64}
bash "$here/render.sh" "$W/$n" look "$spp" "$dirs" > "$W/$n.log" 2>&1
grep -E "Error|Traceback|ALL_DONE" "$W/$n.log" | head
keys=$(echo "$dirs" | tr ',' '\n' | sed 's/^/run:/; s/$/:0/' | paste -sd,)
python3 "$here/hdlook.py" "$W/$n" "$W/$n.png" "$keys" 4 - grey
python3 - "$W/$n" "$dirs" <<'PY'
import sys; sys.path.insert(0, "/home/shobhitg/src/mods/alien-wildlife-enemies/dev/blender/hd/rimecrawler")
import apost
from PIL import Image
raw, dirs = sys.argv[1], sys.argv[2].split(",")
ims = []
for d in dirs:
    im, _, _ = apost.load(raw, "color-run", int(d), 0, 256)
    bg = Image.new("RGBA", im.size, (120, 130, 150, 255)); bg.alpha_composite(im); ims.append(bg)
W = sum(i.size[0] for i in ims); sheet = Image.new("RGB", (W, ims[0].size[1]))
x = 0
for i in ims: sheet.paste(i.convert("RGB"), (x, 0)); x += i.size[0]
sheet.save(raw + "_raw.png")
PY
