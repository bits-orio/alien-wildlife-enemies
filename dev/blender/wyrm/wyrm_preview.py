"""Preview sheet of raw wyrm renders (any subset of directions), for the
render-look-fix rounds before a full render.

    python3 wyrm_preview.py <render_dir> <out.png> [part ...]

Each row is one part (head: one row per pose). Each tile: the frame stretched
to Factorio's oblique look at 64 px per tile, its shadow (if rendered) under
it, on a Vulcanus-ash floor colour. Then the same frames with the glow layer
added at the 'hunting' strength, so passive and aggressive read side by side.
"""
import json, os, sys, glob
from PIL import Image, ImageDraw, ImageFilter, ImageChops

src, out = sys.argv[1], sys.argv[2]
parts = sys.argv[3:] or ["head", "body_a", "body_b", "tail"]
BG = (52, 46, 43, 255)
TILE = 64

def frame(path, w, h):
    return Image.open(path).convert("RGBA").resize((w, h), Image.LANCZOS)

def glow_of(path, w, h, tint):
    g = Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS)
    bloom = g.filter(ImageFilter.GaussianBlur(10))
    g = ImageChops.add(g, ImageChops.multiply(bloom, Image.new("RGB", g.size, (200, 200, 200))))
    return ImageChops.multiply(g, Image.new("RGB", g.size, tint))

rows = []
for name in parts:
    mp = os.path.join(src, name + ".json")
    if not os.path.exists(mp): continue
    m = json.load(open(mp))
    dirs = m["dirs"]
    w, h = round(m["w"] * TILE), round(m["h"] * TILE)
    for p in range(m["poses"]):
        tiles = []
        for mode in ("calm", "hunt"):
            for d in m["dirset"]:
                f = p * dirs + d + 1
                cp = os.path.join(src, name, "c_%04d.png" % f)
                if not os.path.exists(cp): continue
                canvas = Image.new("RGBA", (w, h), BG)
                sp = os.path.join(src, name, "s_%04d.png" % (d + 1))
                if os.path.exists(sp):
                    sw, sh = round(m["sw"] * TILE), round(m["sh"] * TILE)
                    s = frame(sp, sw, sh)
                    a = s.getchannel("A").point(lambda v: int(v * 0.55))
                    sh_im = Image.new("RGBA", s.size, (0, 0, 0, 255)); sh_im.putalpha(a)
                    cx, cy = w / 2, h / 2 + m["cu"] * TILE
                    canvas.alpha_composite(sh_im, (int(cx + m["sx"] * TILE - sw / 2), int(cy - sh / 2)))
                canvas.alpha_composite(frame(cp, w, h))
                gp = os.path.join(src, name, "g_%04d.png" % f)
                if os.path.exists(gp):
                    tint = (115, 48, 13) if mode == "calm" else (255, 61, 31)   # = the game's glow_tint
                    rgb = ImageChops.add(canvas.convert("RGB"), glow_of(gp, w, h, tint))
                    canvas = rgb.convert("RGBA")
                ImageDraw.Draw(canvas).text((4, 4), "%s p%d d%d %s" % (name, p, d, mode), fill=(220, 220, 220, 255))
                tiles.append(canvas)
        if tiles: rows.append(tiles)
if rows:
    tw = max(t.size[0] for r in rows for t in r); th = max(t.size[1] for r in rows for t in r)
    ncol = max(len(r) for r in rows)
    sheet = Image.new("RGBA", (tw * ncol, th * len(rows)), BG)
    for j, r in enumerate(rows):
        for i, t in enumerate(r):
            sheet.paste(t, (i * tw, j * th))
    sheet.save(out)
    print(out, sheet.size)
