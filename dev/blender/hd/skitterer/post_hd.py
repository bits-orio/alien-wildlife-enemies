"""Mire Skitterer HD: raw Blender frames -> Factorio sheets (and layers for
compare.py). Based on dev/blender/gleba/post.py, with the HD densities:

  colour  128 px per tile, used at scale 0.25
  glow     64 px per tile, scale 0.5; COLOURED (rgb = hue normalised to its
           brightest channel, alpha = that brightness), drawn additive, so the
           photophore's white-pink core and the deep magenta veins survive
  shadow   64 px per tile, scale 0.5; black, alpha = the catcher's alpha

Raw frames: <raw>/<pass>-<anim>_<dd>_<ff>.png, <raw>/canvas.txt
("w h cy rpx cx": canvas w tiles wide, its centre cy tiles of height above
the origin, raw px per tile). The camera is a plain 45 deg orthographic one
with square pixels and load() scales UNIFORMLY: no vertical stretch (the
family pipelines' x1.414 stretch drew everything 1.41x too tall).

    python3 post_hd.py sheets <raw> <graphics_out> <lua_out>
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PPT = {"color": 128, "glow": 64, "shadow": 64}
ALPHA_FLOOR = 6
SQ2 = 2 ** 0.5


def canvas(raw):
    v = open(os.path.join(raw, "canvas.txt")).read().split()
    return float(v[0]), float(v[1]), float(v[2]), int(v[3]), float(v[4]) if len(v) > 4 else 0.0


def ppt(ps):
    return PPT["glow"] if ps.startswith("glow") else PPT[ps]


# the shadow pass may come from its own render folder (a canvas shifted east)
RAW_FOR = {"shadow": os.environ.get("SHADOW_RAW")}


def load(raw, ps, anim, d, f, fpx=None):
    raw = RAW_FOR.get(ps) or raw
    fpx = fpx or ppt(ps)
    w, h, cy, rpx, cx = canvas(raw)
    im = Image.open(os.path.join(raw, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))).convert("RGBA")
    # plain orthographic camera, square pixels: scale UNIFORMLY (no x1.414
    # vertical stretch; a point z up shows 0.707 z up, as in vanilla art)
    k = fpx / float(rpx)
    W, H = round(im.size[0] * k), round(im.size[1] * k)
    if ps.startswith("glow"):
        a = np.asarray(im).astype(np.float32) / 255
        rgb = a[..., :3] * a[..., 3:4]
        # a little bloom so the glow reads at sprite scale
        bl = np.asarray(Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(radius=max(1.0, rpx / 36)))).astype(np.float32) / 255
        rgb = np.clip(rgb + bl * 0.55, 0, 1)
        m = rgb.max(axis=2, keepdims=True)
        hue = np.where(m > 1e-4, rgb / np.maximum(m, 1e-4), 0)
        out = np.dstack([hue, m])
        im = Image.fromarray((out * 255).astype(np.uint8), "RGBA")
    elif ps == "shadow":
        a = im.getchannel("A")
        im = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a,))
    floor = 16 if ps == "shadow" else ALPHA_FLOOR       # the shadow catcher leaves stray low-alpha pixels
    a = im.getchannel("A").point(lambda v: 0 if v < floor else v)
    im.putalpha(a)
    if ps == "color":
        # premultiply before resampling so transparent edges do not fringe
        arr = np.asarray(im).astype(np.float32) / 255
        arr[..., :3] *= arr[..., 3:4]
        pm = Image.fromarray((arr * 255).astype(np.uint8), "RGBA").resize((W, H), Image.LANCZOS)
        arr = np.asarray(pm).astype(np.float32) / 255
        al = arr[..., 3:4]
        arr[..., :3] = np.where(al > 1e-3, arr[..., :3] / np.maximum(al, 1e-3), 0)
        im = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), "RGBA")
        # crisp: a light unsharp mask (radius under 1 px) on the colour only
        rgb = im.convert("RGB").filter(ImageFilter.UnsharpMask(radius=0.7, percent=55, threshold=2))
        im = Image.merge("RGBA", (*rgb.split(), im.getchannel("A")))
    else:
        im = im.resize((W, H), Image.LANCZOS)
    ox, oy = W / 2 - cx * fpx, H / 2 + cy / SQ2 * fpx
    return im, ox, oy


def layers(raw, anim, d, f, glow_key="glow", glow_tint=(1.0, 1.0, 1.0, 1.0)):
    """compare.Layer list (shadow, colour, glow) for one raw frame."""
    import compare as C
    out = []
    for ps, kind in (("shadow", "shadow"), ("color", "normal"), (glow_key, "glow")):
        if not ps or not os.path.exists(os.path.join(raw, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))):
            continue
        im, ox, oy = load(raw, ps, anim, d, f)
        fpx = ppt(ps)
        shift = ((im.size[0] / 2 - ox) / fpx, (im.size[1] / 2 - oy) / fpx)
        out.append(C.Layer(im, 32.0 / fpx, shift, kind, glow_tint if kind == "glow" else None))
    return out


def bbox_of(im, thr=4):
    return im.getchannel("A").point(lambda a: 255 if a > thr else 0).getbbox()


def union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return (0, 0, 2, 2)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def rotated_sheet(raw, ps, anim, n_dir, frames, out_png, max_w=4096, max_h=4096, pad=1):
    """RotatedAnimation sheet: frames cropped to the union box, a direction's
    frames consecutive, split into files of at most max_h. Returns meta."""
    fpx = ppt(ps)
    ims = {}
    for d in range(n_dir):
        for f in range(frames):
            ims[(d, f)] = load(raw, ps, anim, d, f)
    box = union([bbox_of(im) for im, _, _ in ims.values()])
    x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    fw, fh = x1 - x0, y1 - y0
    total = n_dir * frames
    ll = max(1, min(total, max_w // fw))
    rows = (total + ll - 1) // ll
    lpf = max(1, min(rows, max_h // fh))
    nfiles = (rows + lpf - 1) // lpf
    base, ext = os.path.splitext(out_png)
    files = []
    for k in range(nfiles):
        r0 = k * lpf
        nr = min(lpf, rows - r0)
        sheet = Image.new("RGBA", (ll * fw, nr * fh), (0, 0, 0, 0))
        for i in range(r0 * ll, min(total, (r0 + nr) * ll)):
            d, f = divmod(i, frames)
            j = i - r0 * ll
            sheet.paste(ims[(d, f)][0].crop((x0, y0, x1, y1)), ((j % ll) * fw, (j // ll) * fh))
        name = base + ("-%d" % (k + 1) if nfiles > 1 else "") + ext
        sheet.save(name, optimize=True)
        files.append(os.path.basename(name))
    ox, oy = ims[(0, 0)][1], ims[(0, 0)][2]
    shift = (((x0 + x1) / 2 - ox) / fpx, ((y0 + y1) / 2 - oy) / fpx)
    meta = {"files": files, "width": fw, "height": fh, "line_length": ll, "lines_per_file": lpf,
            "direction_count": n_dir, "frame_count": frames, "shift": [round(shift[0], 4), round(shift[1], 4)],
            "scale": 32.0 / fpx, "bytes": fw * fh * total * 4}
    print(os.path.basename(out_png), {k: meta[k] for k in ("files", "width", "height", "line_length", "lines_per_file", "shift")}, flush=True)
    return meta


def lua_value(v):
    if isinstance(v, dict):
        return "{ " + ", ".join("%s = %s" % (k, lua_value(x)) for k, x in v.items()) + " }"
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(lua_value(x) for x in v) + " }"
    if isinstance(v, str):
        return '"%s"' % v
    if isinstance(v, float):
        return ("%.4f" % v).rstrip("0").rstrip(".")
    return str(v)


LUA_TAIL = """
-- ── layer builders used by prototypes/gleba.lua ─────────────────────────────
local G = "__alien-wildlife-enemies__/graphics/hd/skitterer/"
local CALM_GLOW = { 0.7, 0.7, 0.7, 0.7 }     -- the glow sheets are coloured: tint only dims them
local MAD_GLOW = { 1, 1, 1, 1 }

local function sheet(m, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, surface = "gleba", usage = "enemy" }
    if m.frame_count > 1 then t.frame_count = m.frame_count end
    if #m.files > 1 then
        t.filenames = {}
        for i, f in pairs(m.files) do t.filenames[i] = G .. f end
        t.lines_per_file = m.lines_per_file
    else
        t.filename = G .. m.files[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

local function anim(key, speed, mad)
    local glow = (mad and S[key .. "_glowmad"]) or S[key .. "_glow"]
    return { layers = {
        sheet(S[key .. "_color"], { animation_speed = speed }),
        sheet(glow, { animation_speed = speed, draw_as_glow = true, blend_mode = "additive", tint = mad and MAD_GLOW or CALM_GLOW }),
        sheet(S[key .. "_shadow"], { animation_speed = speed, draw_as_shadow = true }),
    } }
end

return {
    distance_per_frame = S.distance_per_frame,
    run = function(mad) return anim("run", 1, mad) end,
    attack = function(mad) return anim("attack", 0.5, mad) end,     -- 10 frames in 20 ticks, as the old 8 at 0.4
    corpse = function() return anim("corpse", 1, false) end,
}
"""


if __name__ == "__main__" and sys.argv[1] == "sheets":
    raw, gout, lua_out = sys.argv[2], sys.argv[3], sys.argv[4]
    os.makedirs(gout, exist_ok=True)
    anims = json.load(open(os.path.join(raw, "anims.json")))
    meta = json.load(open(os.path.join(raw, "meta.json")))
    sheets = {}
    total = 0
    for anim, nf in anims.items():
        for ps in ("color", "glow", "glowmad", "shadow"):
            if not os.path.exists(os.path.join(raw, "%s-%s_00_00.png" % (ps, anim))):
                continue
            m = rotated_sheet(raw, ps, anim, 16, nf, os.path.join(gout, "%s-%s.png" % (anim, ps)))
            total += m.pop("bytes")
            sheets["%s_%s" % (anim, ps)] = m
    with open(lua_out, "w") as fh:
        fh.write("-- Mire Skitterer, HD detail round. The sheet table is generated by\n")
        fh.write("-- dev/blender/hd/skitterer/post_hd.py from the renders of skitterer.py (palette C);\n")
        fh.write("-- colour 128 px per tile at scale 0.25, glow (calm), glowmad (mad) and shadow\n")
        fh.write("-- 64 px per tile at scale 0.5. Video memory of all sheets (RGBA): %.1f MB.\n" % (total / 1048576.0))
        fh.write("local S = {\n    distance_per_frame = %s,\n" % lua_value(round(meta["distance_per_frame"], 4)))
        for k, m in sheets.items():
            fh.write("    %s = %s,\n" % (k, lua_value(m)))
        fh.write("}\n")
        fh.write(LUA_TAIL)
    print("VRAM_MB %.1f" % (total / 1048576.0))
