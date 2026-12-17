"""Compose game-accurate frames from finished sprite sheets (any sheet
table written like prototypes/cinder_sprites.lua): colour, additive glow and
shadow, each placed by its own shift and scale, at a chosen on-screen
density. Used for old-vs-new contact sheets and review images.

    python3 sheetview.py contact <old.lua> <old_gfx_dir> <new.lua> <new_gfx_dir> <out.png> [ppt] [glow_old] [glow_new]
"""
import os, re, sys
from PIL import Image, ImageChops, ImageDraw

FLOOR = (52, 45, 42)
SHADOW_ALPHA = 0.55      # the engine draws shadows at about this darkness on floors


def parse(lua_path):
    """{key: {field: value}} from a generated sheet table."""
    out = {}
    for line in open(lua_path):
        m = re.match(r"\s*(\w+)\s*=\s*\{(.*)\},?\s*$", line)
        if not m:
            continue
        body = m.group(2)
        d = {}
        fm = re.search(r'filenames\s*=\s*\{([^}]*)\}', body)
        if fm:
            d["filenames"] = re.findall(r'"([^"]+)"', fm.group(1))
        for k in ("width", "height", "line_length", "lines_per_file", "direction_count", "frame_count"):
            km = re.search(r"\b%s\s*=\s*(\d+)" % k, body)
            if km:
                d[k] = int(km.group(1))
        sm = re.search(r"shift\s*=\s*\{\s*([-\d.e]+),\s*([-\d.e]+)\s*\}", body)
        d["shift"] = (float(sm.group(1)), float(sm.group(2))) if sm else (0.0, 0.0)
        cm = re.search(r"\bscale\s*=\s*([-\d.e]+)", body)
        d["scale"] = float(cm.group(1)) if cm else 1.0
        out[m.group(1)] = d
    return out


def frame(m, gfx, d, f):
    nf = m.get("frame_count", 1)
    idx = d * nf + f
    per = m["line_length"] * m["lines_per_file"]
    fi, k = idx // per, idx % per
    r, c = k // m["line_length"], k % m["line_length"]
    im = Image.open(os.path.join(gfx, m["filenames"][fi])).convert("RGBA")
    w, h = m["width"], m["height"]
    return im.crop((c * w, r * h, c * w + w, r * h + h))


def place(canvas, im, m, ppt, origin, mode="over", alpha=1.0):
    k = m["scale"] * ppt / 32.0
    im = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.LANCZOS)
    cx = origin[0] + m["shift"][0] * ppt
    cy = origin[1] + m["shift"][1] * ppt
    x, y = round(cx - im.size[0] / 2), round(cy - im.size[1] / 2)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(im, (x, y))
    if mode == "shadow":
        a = layer.getchannel("A").point(lambda v: int(v * SHADOW_ALPHA * alpha))
        dark = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        dark.putalpha(a)
        canvas.alpha_composite(dark)
    elif mode == "add":
        r, g, b, a = layer.split()
        a = a.point(lambda v: int(v * alpha))
        add = Image.merge("RGB", [ImageChops.multiply(ch, a) for ch in (r, g, b)])
        rgb = ImageChops.add(canvas.convert("RGB"), add)
        canvas.paste(rgb.convert("RGBA"))
    else:
        canvas.alpha_composite(layer)


def compose(S, gfx, prefix, anim, d, f, ppt, glow="glow", size=(3.2, 2.6), oy=0.62):
    """One frame of creature `prefix` (e.g. "mite") on a floor; the unit's
    position sits at (centre, oy of the height)."""
    W, H = round(size[0] * ppt), round(size[1] * ppt)
    t = Image.new("RGBA", (W, H), (*FLOOR, 255))
    o = (W / 2, H * oy)
    base = "%s_%s" % (prefix, anim)
    if base + "_shadow" in S:
        place(t, frame(S[base + "_shadow"], gfx, d, f), S[base + "_shadow"], ppt, o, "shadow")
    place(t, frame(S[base], gfx, d, f), S[base], ppt, o)
    if glow and base + "_" + glow in S:
        place(t, frame(S[base + "_" + glow], gfx, d, f), S[base + "_" + glow], ppt, o, "add")
    return t


def label(im, text):
    dr = ImageDraw.Draw(im)
    dr.text((6, 4), text, fill=(235, 225, 210))
    return im


def contact(old_lua, old_gfx, new_lua, new_gfx, out, ppt=64, glow_old="glow", glow_new="glow", prefix="mite", anim="run", f=0):
    So, Sn = parse(old_lua), parse(new_lua)
    tiles = []
    for d in range(16):
        a = label(compose(So, old_gfx, prefix, anim, d, f, ppt, glow_old), "old d%d" % d)
        b = label(compose(Sn, new_gfx, prefix, anim, d, f, ppt, glow_new), "new d%d" % d)
        tiles.append((a, b))
    w, h = tiles[0][0].size
    cols = 8
    sheet = Image.new("RGB", (w * cols, h * 4), FLOOR)
    for i, (a, b) in enumerate(tiles):
        col, row = i % cols, (i // cols) * 2
        sheet.paste(a.convert("RGB"), (col * w, row * h))
        sheet.paste(b.convert("RGB"), (col * w, (row + 1) * h))
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    if sys.argv[1] == "contact":
        a = sys.argv[2:]
        contact(a[0], a[1], a[2], a[3], a[4], int(a[5]) if len(a) > 5 else 64,
                a[6] if len(a) > 6 else "glow", a[7] if len(a) > 7 else "glow")
