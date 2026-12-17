"""Pack the raw Magma Wyrm renders (wyrm.py) into the mod's sprite sheets.

    python3 wyrm_post.py <render_dir> <mod_graphics_dir> <sheet_dir>

Per part (head poses get one sheet each):
  <part>[-<pose>].png        colour, 64 px/tile (hr, scale 0.5), cropped to
                             the union of all directions' pixels
  <part>[-<pose>]-glow.png   additive glow, 32 px/tile (scale 1): the
                             emission pass bloomed, on opaque black (black
                             adds nothing); the script tints it per state
  <part>-shadow.png          draw_as_shadow, 32 px/tile (scale 1)
Frames run d = 0..dirs-1 (orientation d/dirs, clockwise from north), LINE
per line. Writes sheets.json (frame sizes, shifts) for prototypes/wyrm.lua,
prints the video memory of all sheets (RGBA), and draws contact sheets of
every direction, calm and hunting, into <sheet_dir>.
"""
import json, os, sys, glob, math
from PIL import Image, ImageChops, ImageFilter, ImageDraw

src, dst, sheet_dir = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(dst, exist_ok=True); os.makedirs(sheet_dir, exist_ok=True)
LINE = 8
TILE = 64
BLOOM = 9          # px at 64 px/tile
PAD = 6            # px kept around the union box
meta_out = {}
vram = {}

def load(path, w, h, mode="RGBA"):
    return Image.open(path).convert(mode).resize((w, h), Image.LANCZOS)

def union_box(frames, pad, thr=6):
    box = None
    for im in frames:
        b = im.getchannel("A").point(lambda v: 255 if v > thr else 0).getbbox() if im.mode == "RGBA" else im.convert("L").point(lambda v: 255 if v > thr else 0).getbbox()
        if not b: continue
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    w, h = frames[0].size
    x0, y0, x1, y1 = box
    return (max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad))

GLOW_DIV = 4      # glow at 16 px/tile (it is soft light; the sharp seams are in the colour)

def even(box):
    # width/height divisible by GLOW_DIV so the low-res glow box maps exactly
    x0, y0, x1, y1 = box
    x0 -= x0 % GLOW_DIV; y0 -= y0 % GLOW_DIV
    x1 += (-(x1 - x0)) % GLOW_DIV
    y1 += (-(y1 - y0)) % GLOW_DIV
    return (x0, y0, x1, y1)

def pack(frames, out):
    fw, fh = frames[0].size
    rows = math.ceil(len(frames) / LINE)
    sheet = Image.new("RGBA", (fw * min(LINE, len(frames)), fh * rows), (0, 0, 0, 0))
    for i, im in enumerate(frames):
        sheet.paste(im, ((i % LINE) * fw, (i // LINE) * fh))
    sheet.save(out, optimize=True)
    vram[os.path.basename(out)] = sheet.size[0] * sheet.size[1] * 4
    return sheet.size

def bloom(g):
    b1 = g.filter(ImageFilter.GaussianBlur(BLOOM * 0.4))
    b2 = g.filter(ImageFilter.GaussianBlur(BLOOM))
    out = ImageChops.add(g, ImageChops.multiply(b1, Image.new("RGB", g.size, (110, 110, 110))))
    return ImageChops.add(out, ImageChops.multiply(b2, Image.new("RGB", g.size, (70, 70, 70))))

contact = {}
for mpath in sorted(glob.glob(os.path.join(src, "*.json"))):
    name = os.path.basename(mpath)[:-5]
    m = json.load(open(mpath))
    dirs, poses = m["dirs"], m["poses"]
    W, H = round(m["w"] * TILE), round(m["h"] * TILE)
    ox, oy = W / 2, H / 2 + m["cu"] * TILE      # ground origin in the frame
    colour = {p: [load(os.path.join(src, name, "c_%04d.png" % (p * dirs + d + 1)), W, H) for d in range(dirs)] for p in range(poses)}
    glow = {p: [bloom(load(os.path.join(src, name, "g_%04d.png" % (p * dirs + d + 1)), W, H, "RGB")) for d in range(dirs)] for p in range(poses)}
    box = union_box([f for p in colour for f in colour[p]] + [f for p in glow for f in glow[p]], PAD)
    box = even(box)
    cw, ch = box[2] - box[0], box[3] - box[1]
    shift = ((box[0] + box[2]) / 2 - ox) / TILE, ((box[1] + box[3]) / 2 - oy) / TILE
    base = name.replace("_", "-")
    for p in range(poses):
        suffix = "-%d" % p if poses > 1 else ""
        pack([f.crop(box) for f in colour[p]], os.path.join(dst, base + suffix + ".png"))
        gl = []
        for f in glow[p]:
            g = f.crop(box).resize((cw // GLOW_DIV, ch // GLOW_DIV), Image.LANCZOS)
            gl.append(Image.merge("RGBA", (*g.split(), Image.new("L", g.size, 255))))
        pack(gl, os.path.join(dst, base + suffix + "-glow.png"))
    # shadows: 32 px/tile, pure black, alpha = density
    SW, SH = round(m["sw"] * 32), round(m["sh"] * 32)
    sdirs = dirs // 2   # shadows: half the directions (soft, nobody sees the step)
    sh = []
    for d in range(0, dirs, 2):
        im = load(os.path.join(src, name, "s_%04d.png" % (d + 1)), SW, SH)
        a = im.getchannel("A")
        sh.append(Image.merge("RGBA", (a.point(lambda _: 0),) * 3 + (a,)))
    sbox = union_box(sh, 3)
    sox, soy = SW / 2 - m["sx"] * 32, SH / 2
    sshift = ((sbox[0] + sbox[2]) / 2 - sox) / 32, ((sbox[1] + sbox[3]) / 2 - soy) / 32
    pack([f.crop(sbox) for f in sh], os.path.join(dst, base + "-shadow.png"))
    meta_out[name] = {"dirs": dirs, "poses": poses, "width": cw, "height": ch, "shift": [round(shift[0], 4), round(shift[1], 4)],
                      "glow_width": cw // GLOW_DIV, "glow_height": ch // GLOW_DIV, "glow_scale": 0.5 * GLOW_DIV,
                      "shadow_width": sbox[2] - sbox[0], "shadow_height": sbox[3] - sbox[1],
                      "shadow_shift": [round(sshift[0], 4), round(sshift[1], 4)], "shadow_dirs": sdirs, "line_length": LINE}
    print(name, meta_out[name])
    contact[name] = (colour, glow, sh, box, sbox, m)

json.dump(meta_out, open(os.path.join(dst, "sheets.json"), "w"), indent=1)
# the same geometry as Lua for the prototype file (prototypes/wyrm_sheets.lua)
lua_path = os.environ.get("WYRM_SHEETS_LUA")
if lua_path:
    def lv(v):
        if isinstance(v, list): return "{ " + ", ".join(lv(x) for x in v) + " }"
        return repr(v)
    lines = ["-- generated by dev/blender/wyrm_post.py: frame geometry of", "-- graphics/wyrm/ (do not edit by hand)", "return {"]
    for name, e in meta_out.items():
        lines.append('    ["%s"] = { %s },' % (name.replace("_", "-"), ", ".join("%s = %s" % (k, lv(v)) for k, v in e.items())))
    lines.append("}")
    open(lua_path, "w").write("\n".join(lines) + "\n")
total = sum(vram.values())
for k in sorted(vram): print("  %-22s %6.1f MB" % (k, vram[k] / 2 ** 20))
print("VRAM total %.1f MB" % (total / 2 ** 20))
json.dump({"files": vram, "total_mb": round(total / 2 ** 20, 1)}, open(os.path.join(sheet_dir, "vram.json"), "w"), indent=1)

# Contact sheets: every direction of every part (pose 0; the head's other
# poses on extra rows), calm and hunting glow, shadow under each, on ash.
BG = (52, 46, 43)
for mode, tint in (("calm", (140, 55, 28)), ("hunt", (255, 225, 180))):
    rows = []
    for name, (colour, glow, sh, box, sbox, m) in contact.items():
        for p in sorted(colour):
            tiles = []
            for d in range(m["dirs"]):
                c = colour[p][d].crop(box)
                g = ImageChops.multiply(glow[p][d].crop(box), Image.new("RGB", c.size, tint))
                cv = Image.new("RGBA", (c.size[0] + 80, c.size[1] + 40), BG + (255,))
                s = sh[d // 2].crop(sbox).resize(((sbox[2] - sbox[0]) * 2, (sbox[3] - sbox[1]) * 2))
                sa = s.getchannel("A").point(lambda v: int(v * 0.55)); s.putalpha(sa)
                # place: colour box at (40, 20); shadow by the shift difference
                meta = meta_out[name]
                cx = 40 + c.size[0] / 2 - meta["shift"][0] * TILE
                cy = 20 + c.size[1] / 2 - meta["shift"][1] * TILE
                cv.alpha_composite(s, (int(cx + meta["shadow_shift"][0] * TILE - s.size[0] / 2), int(cy + meta["shadow_shift"][1] * TILE - s.size[1] / 2)))
                cv.alpha_composite(c, (40, 20))
                rgb = cv.convert("RGB")
                gl = Image.new("RGB", rgb.size, (0, 0, 0)); gl.paste(g, (40, 20))
                rgb = ImageChops.add(rgb, gl)
                ImageDraw.Draw(rgb).text((4, 4), "%s p%d d%d" % (name, p, d), fill=(210, 210, 210))
                tiles.append(rgb.resize((rgb.size[0] // 2, rgb.size[1] // 2), Image.LANCZOS))
            rows.append(tiles)
    for k, start in enumerate(range(0, 64, 32)):
        tw = max(t.size[0] for r in rows for t in r); th = max(t.size[1] for r in rows for t in r)
        sheet = Image.new("RGB", (tw * 16, th * 2 * len(rows)), BG)
        for j, r in enumerate(rows):
            for i, t in enumerate(r[start:start + 32]):
                sheet.paste(t, ((i % 16) * tw, (j * 2 + i // 16) * th))
        sheet.save(os.path.join(sheet_dir, "contact-%s-%d.png" % (mode, k)))
print("contacts written to", sheet_dir)
