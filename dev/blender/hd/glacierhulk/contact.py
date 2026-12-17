"""16-direction contact sheet, old (round 6) hulk above the new HD hulk, run
frame 0 (colour + glow + shadow as the game draws them), both at the same
on-screen scale, on Aquilo snow.
    python3 contact.py <raw_dir> <out.png> [ppt] [frame]"""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import look, vsvanilla
from PIL import Image, ImageDraw

raw, out = sys.argv[1], sys.argv[2]
ppt = int(sys.argv[3]) if len(sys.argv) > 3 else 64
frame = int(sys.argv[4]) if len(sys.argv) > 4 else 0
bg = look.SNOW
cell_w, cell_h = int(6.2 * ppt), int(6.4 * ppt)
sheet = Image.new("RGB", (cell_w * 8, cell_h * 4 + 60), bg)
dr = ImageDraw.Draw(sheet)
dr.text((8, 6), "Glacier Hulk, 16 directions, run frame %d, %d px per tile (zoom %g): rows 1-2 old (round 6), rows 3-4 new HD (palette A)" % (frame, ppt, ppt / 32), fill=(20, 20, 60))
for d in range(16):
    for k, kind in enumerate(("old", "new")):
        if kind == "old":
            im, ox, oy = vsvanilla.old_hulk(d, frame, ppt)
            t = Image.new("RGBA", im.size, (*bg, 255))
            t.alpha_composite(im)
        else:
            t, ox, oy = look.composite(raw, "run", d, frame, 128, bg)
            s = ppt / 128
            t = t.resize((round(t.size[0] * s), round(t.size[1] * s)), Image.LANCZOS)
            ox, oy = ox * s, oy * s
        col, row = d % 8, (d // 8) + 2 * k
        x0, y0 = col * cell_w, 40 + row * cell_h
        # the unit's ground origin at the cell's lower third
        px, py = x0 + cell_w * 0.42 - ox, y0 + cell_h * 0.78 - oy
        cell = Image.new("RGB", (cell_w, cell_h), bg)
        cell.paste(t.convert("RGB"), (int(px - x0), int(py - y0)))
        sheet.paste(cell, (x0, y0))
        dr.text((x0 + 4, y0 + 4), "%s d%d" % (kind, d), fill=(150, 20, 20))
sheet.save(out)
print(out, sheet.size)
