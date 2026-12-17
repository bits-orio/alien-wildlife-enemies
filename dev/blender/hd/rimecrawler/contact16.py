"""contact16.py <raw_dir> <out.png>: run frame 0 in all 16 directions, the old
crawler (cut from graphics/aquilo/crawler/run.png, as the game draws it) above
the new one (colour + calm glow + shadow), at zoom 2 (64 screen px per tile),
on Aquilo snow and ice."""
import os, sys
os.environ["HDLOOK_PPT"] = "64"
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdlook as L
from PIL import Image, ImageDraw

raw, out = sys.argv[1], sys.argv[2]
MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
old = Image.open(os.path.join(MOD, "graphics/aquilo/crawler/run.png")).convert("RGBA")
OW, OH, OLL = 161, 160, 25      # old sheet: 64 px per tile, scale 0.5 (aquilo_sprites_crawler.lua)
CW, CH = 200, 160
rows = []
for gk in ("snow", "ice"):
    ro, rn = [], []
    for d in range(16):
        i = d * 8
        fr = old.crop(((i % OLL) * OW, (i // OLL) * OH, (i % OLL) * OW + OW, (i // OLL) * OH + OH))
        g = L.ground(gk, CW, CH); g.alpha_composite(fr, ((CW - OW) // 2, (CH - OH) // 2 - 6))
        ImageDraw.Draw(g).text((3, 2), "old d%d" % d, fill=(255, 40, 40)); ro.append(g)
        im = L.composite(raw, "run", d, 0, "glowcalm", L.CALM, gk)
        g = L.ground(gk, CW, CH); g.paste(im, ((CW - im.size[0]) // 2, (CH - im.size[1]) // 2))
        ImageDraw.Draw(g).text((3, 2), "new d%d" % d, fill=(255, 40, 40)); rn.append(g)
    rows += [ro[:8], rn[:8], ro[8:], rn[8:]]
sheet = Image.new("RGB", (CW * 8, CH * len(rows)), (40, 40, 40))
for r, row in enumerate(rows):
    for c, t in enumerate(row):
        sheet.paste(t.convert("RGB"), (c * CW, r * CH))
sheet.save(out)
print(out, sheet.size)
