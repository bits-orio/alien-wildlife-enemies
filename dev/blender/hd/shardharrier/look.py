"""Look-development sheet for the HD Shard Harrier.
    python3 look.py <raw_dir> <out.png> <anim:dir:frame,...> [ppt]
Per frame, one row: the neutral colour layer close up (ppt px per tile,
default 128 = the sheet density), the calm and the hunting game composites
(prototype body tint, glow tint, shadow) on Aquilo ice and snow at the same
size, and a greyscale squint of the calm one (HD-SPEC: if it reads flat in
grey, it is flat)."""
import os, sys
from PIL import Image, ImageDraw, ImageOps
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hpost

TERRAIN = os.path.expanduser("~/factorio/data/space-age/graphics/terrain/aquilo/")
CALM = ((0.72, 0.95, 1.0), (0.25 * 0.75, 0.85 * 0.75, 1.0 * 0.75, 0.75))
HUNT = ((1.0, 0.68, 1.0), (0.72, 0.40, 1.0, 1.0))


def ground(name, size, ppt):
    """Tile a terrain texture (64 px per tile at 0.5 scale in its sheet: 1
    tile = 64 px) to size at ppt px per tile."""
    t = Image.open(TERRAIN + name).convert("RGBA")
    t = t.crop((0, t.size[1] - 256, 256, t.size[1]))      # the opaque bottom of the sheet
    avg = t.convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))
    solid = Image.new("RGBA", t.size, (*avg, 255))
    solid.alpha_composite(t)
    t = solid
    k = ppt / 64.0
    t = t.resize((max(1, int(t.size[0] * k)), max(1, int(t.size[1] * k))), Image.LANCZOS)
    out = Image.new("RGBA", size)
    for x in range(0, size[0], t.size[0]):
        for y in range(0, size[1], t.size[1]):
            out.paste(t, (x, y))
    return out


def tile(raw, anim, d, f, ppt, mood, terrain, size, origin):
    bg = ground(terrain, size, ppt)
    im, _ = hpost.compose(raw, anim, d, f, ppt, tint=mood[0], glow=mood[1], bg=bg, origin=origin)
    return im


if __name__ == "__main__":
    raw, out, keys = sys.argv[1], sys.argv[2], sys.argv[3]
    ppt = int(sys.argv[4]) if len(sys.argv) > 4 else 128
    rows = []
    for k in keys.split(","):
        anim, d, f = k.split(":")
        d, f = int(d), int(f)
        W, H = int(5.2 * ppt), int(4.6 * ppt)
        origin = (int(2.2 * ppt), int(3.1 * ppt))
        neutral = Image.new("RGBA", (W, H), (60, 66, 80, 255))
        col, ox, oy = hpost.load(raw, "color", anim, d, f, ppt)
        neutral.alpha_composite(col, (int(origin[0] - ox), int(origin[1] - oy)))
        calm = tile(raw, anim, d, f, ppt, CALM, "snow-flat.png", (W, H), origin)
        hunt = tile(raw, anim, d, f, ppt, HUNT, "ice-smooth.png", (W, H), origin)
        grey = ImageOps.grayscale(calm.convert("RGB")).convert("RGBA")
        row = Image.new("RGBA", (W * 4, H))
        for i, t in enumerate((neutral, calm, hunt, grey)):
            row.paste(t, (i * W, 0))
        ImageDraw.Draw(row).text((6, 6), "%s d%d f%d  %d px/tile" % (anim, d, f, ppt), fill=(255, 80, 80, 255))
        rows.append(row)
    sheet = Image.new("RGB", (rows[0].size[0], sum(r.size[1] for r in rows)))
    y = 0
    for r in rows:
        sheet.paste(r.convert("RGB"), (0, y))
        y += r.size[1]
    sheet.save(out)
    print(out, sheet.size)
