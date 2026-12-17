"""Arc Wraith HD: raw Blender frames -> sheets, previews and lineups.

    python3 wpost.py preview <raw_dir> <out.png> <set:dir:frame,...> [night]
    python3 wpost.py sheets  <raw_dir> <mod_root>

Raw frames: wraith_<layer>_<anim>_<pass>_<dd>_<ff>.png plus a
<name>_<pass>_camera.json per set (w, h, up, cx in screen tiles, px, ss).
Every raw frame is scaled UNIFORMLY by 1/ss (no vertical stretch, see
DETAIL-METHOD section 1); the entity origin sits at screen (cx, -up) from the
frame centre.

Passes -> sprites:
- color: as rendered (straight alpha), 128 px per tile, scale 0.25;
- glow*: rendered on black: alpha = brightness, colour un-premultiplied,
  plus a soft bloom; body glow kept at 128 px per tile, tendril glow 64;
- shadow: black, alpha boosted to ~1 inside (the engine sets the opacity),
  64 px per tile.
"""
import glob, json, math, os, re, sys
from collections import defaultdict
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TERRAIN = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/terrain/fulgoran-sand.png")
PX = 128


def cam_of(raw, name, kind):
    return json.load(open(os.path.join(raw, "%s_%s_camera.json" % (name, kind))))


def clean_holdout(im):
    """The tendril layer's holdouts (bell, organs) leave a faint black film
    (alpha ~10/255): drop near-black, near-transparent pixels."""
    a = np.asarray(im).copy()
    dark = (a[..., :3].max(axis=2) < 10) & (a[..., 3] < 40)
    a[dark, 3] = 0
    return Image.fromarray(a, "RGBA")


def load(path, cam, px=PX):
    """Raw frame -> RGBA at px per tile, and the origin (x, y) in pixels."""
    im = Image.open(path).convert("RGBA")
    if "_tend_" in os.path.basename(path) and "_color_" in os.path.basename(path):
        im = clean_holdout(im)
    k = px / (cam["px"] * cam["ss"])
    W, H = max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))
    if (W, H) != im.size:
        im = premul_resize(im, (W, H))
    ox = W / 2 - cam.get("cx", 0.0) * px
    oy = H / 2 + cam["up"] * px
    return im, (ox, oy)


def premul_resize(im, size):
    a = np.asarray(im).astype(np.float32) / 255
    a[..., :3] *= a[..., 3:4]
    chans = [Image.fromarray(a[..., i], "F").resize(size, Image.LANCZOS) for i in range(4)]
    b = np.dstack([np.asarray(c) for c in chans])
    b = np.clip(b, 0, 1)
    al = b[..., 3:4]
    b[..., :3] = np.where(al > 1e-4, b[..., :3] / np.maximum(al, 1e-4), 0)
    return Image.fromarray((np.clip(b, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def to_glow(im, gain=1.0, bloom=0.3):
    """Black-background render -> additive sprite (alpha = brightness)."""
    rgb = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    if bloom:
        src = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
        r = max(1.5, im.size[0] / 90)
        b1 = np.asarray(src.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255
        b2 = np.asarray(src.filter(ImageFilter.GaussianBlur(r * 3))).astype(np.float32) / 255
        rgb = rgb + (b1 * 0.35 + b2 * 0.25) * bloom
    rgb = np.clip(rgb * gain, 0, 1)
    al = rgb.max(axis=2)
    col = rgb / np.maximum(al, 1e-4)[..., None]
    al = np.where(al < 2 / 255, 0, al)
    return Image.fromarray((np.dstack([col, al]) * 255 + 0.5).astype(np.uint8), "RGBA")


def to_shadow(im):
    a = np.asarray(im.getchannel("A")).astype(np.float32) / 255
    a = np.clip(a * 1.15, 0, 1)
    a = np.where(a < 0.03, 0, a)
    z = np.zeros_like(a)
    return Image.fromarray((np.dstack([z, z, z, a]) * 255 + 0.5).astype(np.uint8), "RGBA")


def tint(im, c):
    a = np.asarray(im).astype(np.float32)
    a[..., :3] *= np.array(c[:3], np.float32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def ground(size, night=False, px=PX):
    t = Image.open(TERRAIN).convert("RGB")
    # terrain art is 64 px per tile; scale to px
    k = px / 64
    patch = t.crop((0, 0, int(size[0] / k) + 2, int(size[1] / k) + 2)).resize((int(size[0]) + 2 * int(k), int(size[1]) + 2 * int(k)), Image.LANCZOS)
    patch = patch.crop((0, 0, size[0], size[1])).convert("RGBA")
    if night:
        patch = Image.eval(patch, lambda v: int(v * 0.22))
    return patch


# ── composites (what the game draws, roughly) ──────────────────────────────
GLOW_TINT = {"calm": (0.72, 0.6, 1.0), "mad": (1.0, 1.0, 1.0)}
NIGHT = 0.2


def tend_tint(raw, mood):
    """Tint of the tendril glow per mood (the palette's calm/mad ratio)."""
    if mood != "calm":
        return (1.0, 1.0, 1.0)
    p = os.path.join(raw, "palette.json")
    if os.path.exists(p):
        return tuple(json.load(open(p))["tend_tint_calm"])
    return GLOW_TINT["calm"]


def layer(raw, name, kind, d, f, px=PX):
    p = os.path.join(raw, "%s_%s_%02d_%02d.png" % (name, kind, d, f))
    if not os.path.exists(p):
        return None
    return load(p, cam_of(raw, name, kind), px)


def composite(raw, anim, d, f, mood="mad", night=False, px=PX, size=(6.2, 3.5), origin=(1.8, 3.2), with_shadow=True):
    """One game frame of the creature on Fulgora sand. size/origin in tiles
    (origin = entity position, from the top-left)."""
    Wp, Hp = int(size[0] * px), int(size[1] * px)
    ox, oy = origin[0] * px, origin[1] * px
    base = ground((Wp, Hp), night, px)
    over = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0))
    td = (d // 2) * 2

    def put(img_org, canvas, mode="alpha", col=None, opacity=1.0):
        if img_org is None:
            return
        im, (x0, y0) = img_org
        if col is not None:
            im = tint(im, col)
        pos = (int(round(ox - x0)), int(round(oy - y0)))
        if mode == "alpha":
            if opacity != 1.0:
                a = np.asarray(im).astype(np.float32)
                a[..., 3] *= opacity
                im = Image.fromarray(a.astype(np.uint8), "RGBA")
            canvas.alpha_composite(im, pos)
        else:   # additive
            a = np.asarray(im).astype(np.float32) / 255
            add = a[..., :3] * a[..., 3:4]
            c = np.asarray(canvas).astype(np.float32) / 255
            x, y = pos
            h, w = add.shape[:2]
            xs, ys = max(0, x), max(0, y)
            xe, ye = min(c.shape[1], x + w), min(c.shape[0], y + h)
            if xe > xs and ye > ys:
                c[ys:ye, xs:xe, :3] += add[ys - y:ye - y, xs - x:xe - x]
            canvas.paste(Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8), "RGBA"))

    bname = "wraith_body_%s" % anim if anim != "death" else "wraith_full_death"
    if with_shadow:
        sh = layer(raw, bname, "shadow", 0, f, px)
        if sh is not None:
            shadow_c = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0))
            put(sh, shadow_c, opacity=0.55 if not night else 0.4)
            base.alpha_composite(shadow_c)
    col = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0))
    put(layer(raw, bname, "color", 0, f, px), col)
    if anim != "death":
        put(layer(raw, "wraith_tend_%s" % anim, "color", d, f, px) or layer(raw, "wraith_tend_%s" % anim, "color", td, f, px), col)
    if night:
        a = np.asarray(col).astype(np.float32)
        a[..., :3] *= NIGHT
        col = Image.fromarray(a.astype(np.uint8), "RGBA")
    base.alpha_composite(col)
    gk = "glowcalm" if mood == "calm" else "glowmad"
    g = layer(raw, bname, gk if anim != "death" else "glowmad", 0, f, px)
    if g is not None:
        put((to_glow(g[0]), g[1]), base, "add")
    if anim != "death":
        g = layer(raw, "wraith_tend_%s" % anim, "glowtend", d, f, px) or layer(raw, "wraith_tend_%s" % anim, "glowtend", td, f, px)
        if g is not None:
            put((to_glow(g[0]), g[1]), base, "add", col=tend_tint(raw, mood))
    return base


def cmd_preview():
    raw, out, keys = sys.argv[2], sys.argv[3], sys.argv[4]
    night = len(sys.argv) > 5 and sys.argv[5] == "night"
    cells = []
    for k in keys.split(","):
        anim, d, f, mood = (k.split(":") + ["mad"])[:4]
        cells.append(composite(raw, anim, int(d), int(f), mood, night))
    W = sum(c.size[0] for c in cells)
    H = max(c.size[1] for c in cells)
    sheet = Image.new("RGB", (W, H))
    x = 0
    for c in cells:
        sheet.paste(c.convert("RGB"), (x, 0))
        x += c.size[0]
    sheet.save(out)
    print(out, sheet.size)


# ── production sheets ──────────────────────────────────────────────────────
# layer kind -> sheet px per tile. Colour and every glow at 128 (scale 0.25,
# "full resolution every frame"), the shadow at 64 (scale 0.5).
DENSITY = {"color": 128, "glowcalm": 128, "glowmad": 128, "glowtend": 128, "shadow": 64}
LIGHT_PX = 48
MAXW = 4096


def lua(v, ind=""):
    if isinstance(v, dict):
        items = ["%s  %s = %s" % (ind, k if k.isidentifier() else '["%s"]' % k, lua(x, ind + "  ")) for k, x in v.items()]
        return "{\n" + ",\n".join(items) + "\n" + ind + "}"
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(lua(x, ind) for x in v) + " }"
    if isinstance(v, str):
        return '"%s"' % v
    if isinstance(v, float):
        return "%.4f" % v
    return str(v)


def build_set(raw, name, kind, gdir, out_prefix):
    """All frames of one layer -> one sheet per direction (line_length x
    lines), cropped to the union box. Returns the lua entry and bytes."""
    frames = {}
    for p in glob.glob(os.path.join(raw, "%s_%s_*.png" % (name, kind))):
        m = re.match(r".*_(\d\d)_(\d\d)\.png$", p)
        if m:
            frames[int(m.group(1)), int(m.group(2))] = p
    dirs = sorted({d for d, _ in frames})
    nf = len({f for _, f in frames})
    missing = [(d, f) for d in dirs for f in range(nf) if (d, f) not in frames]
    if missing:
        raise SystemExit("INCOMPLETE %s %s: %s" % (name, kind, missing[:5]))
    cam = cam_of(raw, name, kind)
    px = DENSITY[kind]
    ims, org = {}, None
    energy = {}
    for k, p in frames.items():
        im, org = load(p, cam, px)
        if kind.startswith("glow"):
            e = np.asarray(im.convert("RGB")).astype(np.float64)
            energy[k] = e.sum()
            im = to_glow(im)
        elif kind == "shadow":
            im = to_shadow(im)
        else:
            im = sharpen(im)
        ims[k] = im
    box = None
    for im in ims.values():
        b = im.getchannel("A").point(lambda v: 255 if v > 2 else 0).getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    pad = 2
    box = (max(0, box[0] - pad), max(0, box[1] - pad), box[2] + pad, box[3] + pad)
    w, h = box[2] - box[0], box[3] - box[1]
    ox, oy = org
    shift = (((box[0] + box[2]) / 2 - ox) / px, ((box[1] + box[3]) / 2 - oy) / px)
    ll = nf
    while ll * w > MAXW:
        ll = (ll + 1) // 2
    lines = (nf + ll - 1) // ll
    files = []
    total = 0
    for d in dirs:
        sheet = Image.new("RGBA", (ll * w, lines * h), (0, 0, 0, 0))
        for f in range(nf):
            sheet.paste(ims[d, f].crop(box), ((f % ll) * w, (f // ll) * h))
        fn = "%s-%s-%02d.png" % (out_prefix, kind, d)
        sheet.save(os.path.join(gdir, fn), optimize=True)
        files.append(fn)
        total += sheet.size[0] * sheet.size[1] * 4
    e = {"width": w, "height": h, "shift": [round(shift[0], 4), round(shift[1], 4)], "frame_count": nf,
         "line_length": ll, "lines_per_file": lines, "scale": 32.0 / px, "files": files, "dirs": dirs}
    if energy:
        mx = max(energy.values()) or 1.0
        e["energy"] = [round(energy[dirs[0], f] / mx, 3) for f in range(nf)]
    return e, total


def light_sheet(gdir, prefix, energy, col):
    n = len(energy)
    c = (LIGHT_PX - 1) / 2
    y, x = np.mgrid[0:LIGHT_PX, 0:LIGHT_PX]
    dd = np.hypot(x - c, y - c) / c
    sheet = Image.new("RGBA", (LIGHT_PX * n, LIGHT_PX))
    for i, en in enumerate(energy):
        v = np.clip(1 - dd, 0, 1) ** 1.6 * (0.45 + 0.55 * en)
        arr = np.zeros((LIGHT_PX, LIGHT_PX, 4), np.uint8)
        arr[..., :3] = 255
        arr[..., 3] = np.clip(v * 255, 0, 255).astype(np.uint8)
        sheet.paste(Image.fromarray(arr, "RGBA"), (i * LIGHT_PX, 0))
    fn = "%s-light.png" % prefix
    sheet.save(os.path.join(gdir, fn), optimize=True)
    return {"width": LIGHT_PX, "height": LIGHT_PX, "frame_count": n, "line_length": n, "scale": 3.0, "file": fn,
            "color": col}, sheet.size[0] * sheet.size[1] * 4


def sharpen(im):
    """A light unsharp mask (radius under 1 px) on the colour, alpha kept."""
    rgb = im.convert("RGB").filter(ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=1))
    out = rgb.convert("RGBA")
    out.putalpha(im.getchannel("A"))
    return out


SETS = [
    ("body_run", "wraith_body_run", ("color", "glowcalm", "glowmad", "shadow")),
    ("body_attack", "wraith_body_attack", ("color", "glowcalm", "glowmad", "shadow")),
    ("tend_run", "wraith_tend_run", ("color", "glowtend")),
    ("tend_attack", "wraith_tend_attack", ("color", "glowtend")),
    ("death", "wraith_full_death", ("color", "glowmad")),
]


def cmd_sheets():
    raw, mod = sys.argv[2], sys.argv[3]
    gdir = os.path.join(mod, "graphics/hd/wraith")
    os.makedirs(gdir, exist_ok=True)
    data, vram = {}, 0
    for key, name, kinds in SETS:
        data[key] = {}
        for kind in kinds:
            e, b = build_set(raw, name, kind, gdir, "wraith-" + key.replace("_", "-"))
            data[key][kind] = e
            vram += b
            print(key, kind, e["width"], e["height"], len(e["files"]), "files", "%.1f MB" % (b / 2 ** 20), flush=True)
        if "glowmad" in data[key]:
            for mood, col in (("calm", (0.62, 0.42, 1.0)), ("mad", (0.78, 0.84, 1.0))):
                gk = "glowcalm" if mood == "calm" and "glowcalm" in data[key] else "glowmad"
                e, b = light_sheet(gdir, "wraith-%s-%s" % (key.replace("_", "-"), mood), data[key][gk]["energy"], list(col))
                data[key]["light_" + mood] = e
                vram += b
    pj = os.path.join(raw, "palette.json")
    tint = json.load(open(pj))["tend_tint_calm"] if os.path.exists(pj) else [0.72, 0.6, 1.0]
    data["tend_tint_calm"] = list(tint) + [1]
    data["vram_mb"] = round(vram / 2 ** 20, 1)
    print("VRAM %.1f MB" % (vram / 2 ** 20))
    tmpl = open(os.path.join(HERE, "wraith_lua_template.lua")).read()
    out = tmpl.replace("--[[DATA]]", lua(data))
    path = os.path.join(mod, "prototypes/hd/wraith.lua")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(out)
    print("wrote", path)


def cmd_icon():
    """64 px icon: the calm wraith (colour + body and tendril glow), cropped
    square on the creature, on transparency."""
    raw, out = sys.argv[2], sys.argv[3]
    W_, H_ = int(3.4 * PX), int(3.2 * PX)
    ox, oy = 1.7 * PX, 3.0 * PX
    col = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    add = np.zeros((H_, W_, 3), np.float32)
    for name, kind, d in (("wraith_body_run", "color", 0), ("wraith_tend_run", "color", 6)):
        im, (x0, y0) = layer(raw, name, kind, d, 0)
        col.alpha_composite(im, (int(ox - x0), int(oy - y0)))
    for name, kind, d, t in (("wraith_body_run", "glowcalm", 0, (1, 1, 1)), ("wraith_tend_run", "glowtend", 6, tend_tint(raw, "calm"))):
        im, (x0, y0) = layer(raw, name, kind, d, 0)
        g = np.asarray(to_glow(im, bloom=0.0)).astype(np.float32) / 255
        c = g[..., :3] * g[..., 3:4] * np.array(t, np.float32)
        x, y = int(ox - x0), int(oy - y0)
        h, w = c.shape[:2]
        xs, ys, xe, ye = max(0, x), max(0, y), min(W_, x + w), min(H_, y + h)
        add[ys:ye, xs:xe] += c[ys - y:ye - y, xs - x:xe - x]
    a = np.asarray(col).astype(np.float32) / 255
    rgb = a[..., :3] * a[..., 3:4] + add * 0.6
    al = np.clip(np.maximum(a[..., 3], add.max(axis=2) * 0.6), 0, 1)
    rgb = np.where(al[..., None] > 1e-4, rgb / np.maximum(al, 1e-4)[..., None], 0)
    im = Image.fromarray((np.dstack([np.clip(rgb, 0, 1), al]) * 255).astype(np.uint8), "RGBA")
    bb = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    side = max(bb[2] - bb[0], bb[3] - bb[1]) + 6
    im = im.crop((int(cx - side / 2), int(cy - side / 2), int(cx + side / 2), int(cy + side / 2)))
    im.resize((64, 64), Image.LANCZOS).save(out)
    print(out)


if __name__ == "__main__":
    {"preview": cmd_preview, "sheets": cmd_sheets, "icon": cmd_icon}[sys.argv[1]]()
