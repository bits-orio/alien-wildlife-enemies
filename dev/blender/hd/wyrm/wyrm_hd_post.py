"""Pack the HD Magma Wyrm renders (wyrm_hd.py sheets + lip jobs) into the
mod's sheets and write prototypes/hd/wyrm.lua.

    python3 wyrm_hd_post.py <raw_root> <mod_root>

raw_root holds <part>/{c,g,s}_####.png with <part>.json (the head may be
split over several sub-folders: every <raw_root>/**/head is merged), and
lip/lip_{front,back}.png with lip.json.

Per part (head poses get one sheet each), in <mod_root>/graphics/hd/wyrm/:
  <part>[-<pose>].png       colour, 128 px/tile, scale 0.25 (downscaled 2x from
                            the raw 256 px/tile, premultiplied Lanczos, light
                            unsharp mask), cropped to the union of all frames
  <part>[-<pose>]-glow.png  additive glow, 64 px/tile, scale 0.5: the neutral
                            emission pass bloomed, on opaque black; the script
                            tints it (calm amber, hunting lava red)
  <part>-shadow.png         draw_as_shadow, 64 px/tile, scale 0.5, every 2nd dir
  lip-front.png, lip-back.png   the rubble rim, 128 px/tile, scale 0.25
Frames run d = 0..dirs-1 (orientation d/dirs, clockwise from north), 8 a line.
Prints the video memory of all sheets (RGBA) and writes vram.json next to them.
"""
import glob, json, math, os, sys
from PIL import Image, ImageChops, ImageFilter

raw, mod = sys.argv[1], sys.argv[2]
OUTG = os.path.join(mod, "graphics", "hd", "wyrm")
OUTL = os.path.join(mod, "prototypes", "hd", "wyrm.lua")
os.makedirs(OUTG, exist_ok=True)
os.makedirs(os.path.dirname(OUTL), exist_ok=True)
LINE = 8
CPX, GPX, SPX = 128, 64, 64       # sheet px per tile: colour, glow, shadow
PAD = 4
BLOOM = 7                          # px at 64 px/tile
vram = {}


def premul_resize(im, size):
    """Resize RGBA without dark fringes: premultiply, resize, unpremultiply."""
    return im.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")


def sharpen(im):
    rgb = im.convert("RGB").filter(ImageFilter.UnsharpMask(radius=0.6, percent=55, threshold=2))
    out = rgb.convert("RGBA")
    out.putalpha(im.getchannel("A"))
    return out


def union_box(frames, thr=6):
    box = None
    for im in frames:
        a = im.getchannel("A") if im.mode == "RGBA" else im.convert("L")
        b = a.point(lambda v: 255 if v > thr else 0).getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return box


def pack(frames, name):
    fw, fh = frames[0].size
    cols = min(LINE, len(frames))
    rows = math.ceil(len(frames) / LINE)
    sheet = Image.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for i, im in enumerate(frames):
        sheet.paste(im, ((i % LINE) * fw, (i // LINE) * fh))
    assert sheet.width <= 8192 and sheet.height <= 8192, (name, sheet.size)
    sheet.save(os.path.join(OUTG, name), optimize=True)
    vram[name] = sheet.width * sheet.height * 4
    return sheet.size


def bloom(g):
    b1 = g.filter(ImageFilter.GaussianBlur(BLOOM * 0.35))
    b2 = g.filter(ImageFilter.GaussianBlur(BLOOM))
    out = ImageChops.add(g, ImageChops.multiply(b1, Image.new("RGB", g.size, (120, 120, 120))))
    return ImageChops.add(out, ImageChops.multiply(b2, Image.new("RGB", g.size, (70, 70, 70))))


def find(part, kind, f):
    for p in glob.glob(os.path.join(raw, "**", part, "%s_%04d.png" % (kind, f)), recursive=True):
        return p
    raise FileNotFoundError("%s %s %d" % (part, kind, f))


def meta_of(part):
    for p in glob.glob(os.path.join(raw, "**", part + ".json"), recursive=True):
        return json.load(open(p))
    raise FileNotFoundError(part)


lua = {}
PARTS = [p for p in os.environ.get("WYRM_POST_PARTS", "head,body_a,body_b,tail").split(",") if p]
for part in PARTS:
    m = meta_of(part)
    dirs, PXR, SPXR = m["dirs"], m["px"], m["spx"]
    poses = 2 if part == "head" else 1
    k = CPX / PXR                       # raw -> colour sheet
    colour, glow = {}, {}
    for p in range(poses):
        colour[p] = [Image.open(find(part, "c", p * dirs + d + 1)).convert("RGBA") for d in range(dirs)]
        glow[p] = [Image.open(find(part, "g", p * dirs + d + 1)).convert("RGB") for d in range(dirs)]
    W, H = colour[0][0].size
    # crop box in raw px from colour alpha and glow brightness, padded, a
    # multiple of 4 raw px so the 128 and 64 px/tile boxes map exactly
    gl_alpha = [g.convert("L").point(lambda v: 255 if v > 10 else 0) for p in glow for g in glow[p]]
    box = union_box([f for p in colour for f in colour[p]] + [Image.merge("RGBA", (a, a, a, a)) for a in gl_alpha])
    q = int(PXR / GPX)                   # raw px per glow px
    x0 = max(0, box[0] - PAD * q); y0 = max(0, box[1] - PAD * q)
    x1 = min(W, box[2] + PAD * q); y1 = min(H, box[3] + PAD * q)
    x0 -= x0 % q; y0 -= y0 % q
    x1 += (-(x1 - x0)) % q; y1 += (-(y1 - y0)) % q
    cw, ch = round((x1 - x0) * k), round((y1 - y0) * k)
    gw, gh = (x1 - x0) // q, (y1 - y0) // q
    ox, oy = W / 2, H / 2 + m["cu"] * PXR      # ground origin in the raw frame
    shift = [round(((x0 + x1) / 2 - ox) / PXR, 4), round(((y0 + y1) / 2 - oy) / PXR, 4)]
    base = part.replace("_", "-")
    for p in range(poses):
        suf = "-%d" % p if poses > 1 else ""
        pack([sharpen(premul_resize(f.crop((x0, y0, x1, y1)), (cw, ch))) for f in colour[p]], base + suf + ".png")
        gl = []
        for g in glow[p]:
            gg = bloom(g.crop((x0, y0, x1, y1)).resize((gw, gh), Image.LANCZOS))
            gl.append(Image.merge("RGBA", (*gg.split(), Image.new("L", gg.size, 255))))
        pack(gl, base + suf + "-glow.png")
    # shadow: every second direction, catcher alpha -> black at alpha
    sdirs = dirs // 2
    sh = []
    for d in range(0, dirs, 2):
        s = Image.open(find(part, "s", d + 1)).convert("RGBA")
        # drop the catcher's stray speckles (isolated low-alpha pixels)
        a = s.getchannel("A").filter(ImageFilter.MedianFilter(3)).point(lambda v: 0 if v < 12 else v)
        s = Image.merge("RGBA", (Image.new("L", s.size, 0),) * 3 + (a,))
        sh.append(s)
    SW, SH = sh[0].size
    sb = union_box(sh, 16)
    ks = SPX / SPXR
    sq = int(SPXR / SPX)
    sx0 = max(0, sb[0] - PAD * sq); sy0 = max(0, sb[1] - PAD * sq)
    sx1 = min(SW, sb[2] + PAD * sq); sy1 = min(SH, sb[3] + PAD * sq)
    sx0 -= sx0 % sq; sy0 -= sy0 % sq
    sx1 += (-(sx1 - sx0)) % sq; sy1 += (-(sy1 - sy0)) % sq
    sw_, sh_ = (sx1 - sx0) // sq, (sy1 - sy0) // sq
    sox, soy = SW / 2 - m["sx"] * SPXR, SH / 2
    sshift = [round(((sx0 + sx1) / 2 - sox) / SPXR, 4), round(((sy0 + sy1) / 2 - soy) / SPXR, 4)]
    pack([premul_resize(f.crop((sx0, sy0, sx1, sy1)), (sw_, sh_)) for f in sh], base + "-shadow.png")
    lua[base] = dict(dirs=dirs, poses=poses, width=cw, height=ch, scale=32 / CPX, shift=shift,
                     glow_width=gw, glow_height=gh, glow_scale=32 / GPX,
                     shadow_width=sw_, shadow_height=sh_, shadow_scale=32 / SPX, shadow_shift=sshift,
                     shadow_dirs=sdirs, line_length=LINE)
    print(base, lua[base])

# the rubble rim
lip = {}
lm = json.load(open(os.path.join(raw, "lip", "lip.json"))) if os.path.exists(os.path.join(raw, "lip", "lip.json")) else None
for side in (("front", "back") if lm else ()):
    im = Image.open(os.path.join(raw, "lip", "lip_%s.png" % side)).convert("RGBA")
    W, H = im.size
    PXR = lm["px"]
    b = union_box([im], 4)
    x0, y0, x1, y1 = max(0, b[0] - 8), max(0, b[1] - 8), min(W, b[2] + 8), min(H, b[3] + 8)
    k = CPX / PXR
    w, h = round((x1 - x0) * k), round((y1 - y0) * k)
    out = sharpen(premul_resize(im.crop((x0, y0, x1, y1)), (w, h)))
    out.save(os.path.join(OUTG, "lip-%s.png" % side), optimize=True)
    vram["lip-%s.png" % side] = w * h * 4
    ox, oy = W / 2, H / 2 + lm["cu"] * PXR
    lip[side] = dict(width=w, height=h, scale=32 / CPX,
                     shift=[round(((x0 + x1) / 2 - ox) / PXR, 4), round(((y0 + y1) / 2 - oy) / PXR, 4)])


def lv(v):
    if isinstance(v, dict):
        return "{ " + ", ".join("%s = %s" % (kk, lv(vv)) for kk, vv in v.items()) + " }"
    if isinstance(v, list):
        return "{ " + ", ".join(lv(x) for x in v) + " }"
    return repr(v)


lines = ["-- generated by dev/blender/hd/wyrm/wyrm_hd_post.py: frame geometry of",
         "-- graphics/hd/wyrm/ (do not edit by hand). Pure data: the runtime",
         "-- script (scripts/creatures/wyrm.lua) reads the direction counts too.",
         "-- Parts have dirs; `lip` is the rubble rim (front over the body, back under it).",
         "return {",
         '    dir = "__alien-wildlife-enemies__/graphics/hd/wyrm/",']
for name, e in lua.items():
    lines.append('    ["%s"] = %s,' % (name, lv(e)))
lines.append("    lip = %s," % lv(lip))
lines.append("}")
open(OUTL, "w").write("\n".join(lines) + "\n")
total = sum(vram.values())
for kk in sorted(vram):
    print("  %-24s %6.1f MB" % (kk, vram[kk] / 2 ** 20))
print("VRAM total %.1f MB" % (total / 2 ** 20))
json.dump({"files": vram, "total_mb": round(total / 2 ** 20, 1)}, open(os.path.join(raw, "vram.json"), "w"), indent=1)
