"""16-direction contact sheet, old against new, at game zoom 2 on Vulcanus
ground: row pairs (old above, new below), run frame 0, calm glow.
    python3 contact16.py <raw_dir> <out.png> [glow_key]"""
import os, sys
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdpost
import lineup_vanilla as LV

RAW, OUT = sys.argv[1], sys.argv[2]
GK = sys.argv[3] if len(sys.argv) > 3 else "glowcalm"
Z = 2
CW, CH = 300, 240        # cell, screen px at zoom 2
cells_old, cells_new = [], []
for d in range(16):
    o = LV.old_ew(d, 0, Z, LV.ground(CW * 2, CH * 2, Z))
    cells_old.append(o.crop((CW // 2, CH // 2 + 40, CW // 2 + CW, CH // 2 + 40 + CH)))
    col, ox, oy = hdpost.load(RAW, "color-run", d, 0, 32 * Z)
    sh, sx, sy = hdpost.load(RAW, "shadow-run", d, 0, 32 * Z)
    x0 = min(-ox, -sx); y0 = min(-oy, -sy)
    x1 = max(col.size[0] - ox, sh.size[0] - sx); y1 = max(col.size[1] - oy, sh.size[1] - sy)
    im = LV.compose_on(RAW, ("run", d, 0), Z, GK, LV.ground(int(x1 - x0), int(y1 - y0), Z))
    # centre the cell on the body (the unit origin, lifted by the flight height)
    cx, cy = -x0, -y0 - 1.2 * 32 * Z
    cells_new.append(im.crop((int(cx - CW / 2), int(cy - CH / 2), int(cx + CW / 2), int(cy + CH / 2))))
sheet = Image.new("RGB", (CW * 8, CH * 4 + 60), (40, 35, 33))
dr = ImageDraw.Draw(sheet)
dr.text((8, 6), "Emberwing, 16 directions, run frame 0, calm, game zoom 2 on Vulcanus ground. Rows 1+3: old. Rows 2+4: new HD (palette A, 1.5x wingspan).", fill=(240, 230, 214))
for d in range(16):
    r, c = divmod(d, 8)
    sheet.paste(cells_old[d].convert("RGB"), (c * CW, 30 + r * 2 * CH))
    sheet.paste(cells_new[d].convert("RGB"), (c * CW, 30 + (r * 2 + 1) * CH))
    dr.text((c * CW + 4, 32 + r * 2 * CH), "old d%d" % d, fill=(240, 230, 214))
    dr.text((c * CW + 4, 32 + (r * 2 + 1) * CH), "new d%d" % d, fill=(240, 230, 214))
sheet.save(OUT)
print(OUT, sheet.size)
