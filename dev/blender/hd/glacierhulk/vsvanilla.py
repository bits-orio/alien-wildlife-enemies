"""The Glacier Hulk frame beside vanilla's closest enemies, same direction,
same ground, same px per tile (the game's own scale for each sprite).
    python3 vsvanilla.py <raw_dir> <anim> <d> <f> <out.png> [ppt] [bg snow|ice] [old]
ppt: 128 = the colour sheet's density (game zoom 4), 64 = zoom 2, 32 = zoom 1.
old: also the old (round 6) hulk sheet frame at the same scale."""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import look, vanilla
from PIL import Image, ImageDraw

MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def old_hulk(d, f, ppt):
    """Frame (d, f) of the old run sheet (44 px per tile, x1.414 tall), its
    shadow (16 px per tile), drawn as the game drew them."""
    import re
    txt = open(os.path.join(MOD, "prototypes", "aquilo_sprites_hulk.lua")).read()

    def meta(key):
        line = re.search(r"\n\s*%s = \{(.*)\},?\n" % key, txt).group(1)
        g = lambda k: float(re.search(k + r" = ([-\d.]+)", line).group(1))
        sh = re.search(r"shift = \{ ([-\d.]+), ([-\d.]+) \}", line)
        fn = re.search(r'filenames = \{ "([^"]+)"', line).group(1)
        return dict(w=int(g("width")), h=int(g("height")), ll=int(g("line_length")), fc=int(g("frame_count")),
                    scale=g("scale"), shift=(float(sh.group(1)), float(sh.group(2))), file=fn)
    out = []
    for key in ("run", "run_shadow"):
        m = meta(key)
        idx = d * m["fc"] + f
        im = Image.open(os.path.join(MOD, "graphics", "aquilo", "hulk", m["file"])).convert("RGBA")
        c, r = idx % m["ll"], idx // m["ll"]
        fr = im.crop((c * m["w"], r * m["h"], c * m["w"] + m["w"], r * m["h"] + m["h"]))
        k = ppt / 32 * m["scale"]
        fr = fr.resize((round(fr.size[0] * k), round(fr.size[1] * k)), Image.LANCZOS)
        out.append((fr, m["shift"]))
    (col, cs), (sh, ss) = out
    import numpy as np
    sa = np.asarray(sh).astype(np.float32)[..., 3] * look.SHADOW_OPACITY
    sh = Image.fromarray(np.dstack([np.zeros_like(sa)] * 3 + [sa]).astype(np.uint8), "RGBA")
    return vanilla._place(col, cs, sh, ss, ppt, ppt)


def main():
    raw, anim, d, f, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    ppt = int(sys.argv[6]) if len(sys.argv) > 6 else 128
    bg = look.ICE if len(sys.argv) > 7 and sys.argv[7] == "ice" else look.SNOW
    with_old = len(sys.argv) > 8 and sys.argv[8] == "old"
    cells = []
    calm, ox, oy = look.composite(raw, anim, d, f, 128, bg, (0.25, 0.9, 1.0), 0.7)
    mad, _, _ = look.composite(raw, anim, d, f, 128, bg, (0.72, 0.4, 1.0), 1.0)
    k = ppt / 128
    import numpy as np
    arr = np.asarray(calm.convert("RGB")).astype(int)
    ys, xs = np.where(abs(arr - np.array(bg)).sum(2) > 10)
    bx0, by0, bx1, by1 = xs.min() - 6, ys.min() - 6, xs.max() + 6, ys.max() + 6
    for label, im in (("Glacier Hulk HD, calm", calm), ("HD, mad", mad)):
        im = im.crop((bx0, by0, bx1, by1))
        cells.append((label, im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS), (ox - bx0) * k, (oy - by0) * k))
    if with_old:
        im, x, y = old_hulk(d, f if anim == "run" else 0, ppt)
        cells.append(("old hulk (round 6)", im, x, y))
    for label, (im, x, y) in (("vanilla behemoth biter", vanilla.behemoth(d, 0, ppt)), ("vanilla big stomper (body only)", vanilla.stomper_body(d, ppt))):
        cells.append((label, im, x, y))
    # one ground line: every cell's origin on the same y
    up = max(c[3] for c in cells)
    down = max(c[1].size[1] - c[3] for c in cells)
    pad = int(0.4 * ppt)
    W = sum(c[1].size[0] for c in cells) + pad * (len(cells) + 1)
    H = int(up + down) + 2 * pad
    sheet = Image.new("RGBA", (W, H), (*bg, 255))
    x = pad
    dr = ImageDraw.Draw(sheet)
    for label, im, ox_, oy_ in cells:
        if im.mode == "RGBA" and im.getpixel((0, 0))[3] == 255:
            sheet.paste(im.convert("RGB"), (int(x), int(pad + up - oy_)))
        else:
            sheet.alpha_composite(im, (int(x), int(pad + up - oy_)))
        dr.text((x, 4), label, fill=(160, 30, 30, 255))
        x += im.size[0] + pad
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
