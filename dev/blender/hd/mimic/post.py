"""HD Scrap Mimic: raw Blender frames -> Factorio sheets + prototypes/hd/mimic.lua.
    python3 post.py <raw_root> <mod_root> [preview_dir]
raw_root holds mimic_<anim>_<pass>_<dd>_<ff>.png (any subfolders) and one
mimic_camera.json. Rules (HD-SPEC.md):
- uniform downscale, no vertical stretch; Lanczos + a light unsharp mask on
  colour (radius < 1 px);
- colour at 128 px per tile, scale 0.25; glow, glowcalm and shadow at 64 px
  per tile, scale 0.5 (sheet px per tile x scale = 32);
- shadow: black, alpha boosted so the inside reaches ~1 (the engine applies
  its own shadow opacity);
- glow*: lights-off renders -> additive sprites (colour un-premultiplied,
  alpha = brightness) with a small soft halo;
- light: per frame a radial light whose strength follows the glow energy;
- frames laid out direction-major, line_length chosen so a line fits 4096 px.
Prints the video memory (sum of sheets, RGBA)."""
import glob, json, math, os, re, sys
from collections import defaultdict
import numpy as np
from PIL import Image, ImageFilter

src, mod = sys.argv[1], sys.argv[2]
prev = sys.argv[3] if len(sys.argv) > 3 else None
GDIR = os.path.join(mod, "graphics/hd/mimic")
LUA = os.path.join(mod, "prototypes/hd/mimic.lua")
os.makedirs(GDIR, exist_ok=True)
MAXPX = 4096
COLOR_PPT, SOFT_PPT = int(os.environ.get("MIM_COLOR_PPT", "128")), 64
LIGHT_PX = 48
KIND = {"run": "rotated", "attack": "rotated", "death": "rotated", "fold": "variants", "dormant": "variants", "arcs": "variants"}
GLOW_GAIN = {"glow": 1.0, "glowcalm": 1.0, "arcs": 1.0}

cams = glob.glob(os.path.join(src, "**", "mimic_camera.json"), recursive=True)
cam = json.load(open(cams[0]))
RAW_PPT = cam.get("px", 128) * cam.get("ss", 2.0)
sets = defaultdict(dict)
for p in glob.glob(os.path.join(src, "**", "mimic_*.png"), recursive=True):
    m = re.match(r"mimic_(run|attack|fold|dormant|death|arcs)_(color|shadow|glow|glowcalm|arcs)_(\d\d)_(\d\d)\.png$", os.path.basename(p))
    if m:
        sets[(m.group(1), m.group(2))][(int(m.group(3)), int(m.group(4)))] = p


def load(path, ppt, kind):
    im = Image.open(path).convert("RGBA")
    k = ppt / RAW_PPT
    W, H = round(im.size[0] * k), round(im.size[1] * k)
    if kind == "color":
        # premultiplied resample avoids dark fringes at the alpha edge
        a = np.asarray(im).astype(np.float32) / 255
        pm = a.copy()
        pm[..., :3] *= pm[..., 3:4]
        pim = Image.fromarray((pm * 255).astype(np.uint8), "RGBA").resize((W, H), Image.LANCZOS)
        pim = pim.filter(ImageFilter.UnsharpMask(0.6, 45, 2))
        b = np.asarray(pim).astype(np.float32) / 255
        al = np.clip(b[..., 3:4], 1e-4, 1)
        b[..., :3] = np.clip(b[..., :3] / al, 0, 1)
        b[..., 3:4] = np.where(b[..., 3:4] < 0.02, 0, b[..., 3:4])
        return Image.fromarray((b * 255).astype(np.uint8), "RGBA")
    return im.resize((W, H), Image.LANCZOS)


def to_shadow(im):
    a = np.asarray(im.getchannel("A")).astype(np.float32) / 255
    a = np.clip(a * 1.25, 0, 1)
    a = np.where(a < 0.04, 0, a)
    out = np.zeros(a.shape + (4,), np.uint8)
    out[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def to_glow(im, gain):
    rgb = im.convert("RGB")
    halo = rgb.filter(ImageFilter.GaussianBlur(2.5))
    a = np.asarray(rgb, np.float32) * gain + np.asarray(halo, np.float32) * 0.45 * gain
    a = np.clip(a, 0, 255)
    al = a.max(axis=2)
    col = np.clip(a * (255.0 / np.maximum(al, 1.0))[..., None], 0, 255)
    al = np.where(al < 3, 0, al)
    return Image.fromarray(np.dstack([col, al]).astype(np.uint8), "RGBA")


def light_sprite(energy, col):
    c = (LIGHT_PX - 1) / 2
    y, x = np.mgrid[0:LIGHT_PX, 0:LIGHT_PX]
    v = np.clip(1 - np.hypot(x - c, y - c) / c, 0, 1) ** 1.6 * energy
    arr = np.zeros((LIGHT_PX, LIGHT_PX, 4), np.uint8)
    for k in range(3):
        arr[..., k] = int(col[k] * 255)
    arr[..., 3] = np.clip(v * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


vram = defaultdict(int)


def write_sheets(base, frames, fw, fh):
    """frames: ordered list of images (direction-major). Returns files,
    line_length, lines_per_file."""
    ll = max(1, min(len(frames), MAXPX // fw))
    lpf = max(1, MAXPX // fh)
    files = []
    per = ll * lpf
    for fi in range(0, len(frames), per):
        chunk = frames[fi:fi + per]
        rows = (len(chunk) + ll - 1) // ll
        sheet = Image.new("RGBA", (min(ll, len(chunk)) * fw if rows == 1 else ll * fw, rows * fh), (0, 0, 0, 0))
        for i, im in enumerate(chunk):
            sheet.paste(im, ((i % ll) * fw, (i // ll) * fh))
        fn = "%s-%d.png" % (base, len(files) + 1)
        sheet.save(os.path.join(GDIR, fn), optimize=True)
        vram["mimic"] += sheet.size[0] * sheet.size[1] * 4
        vram[base] += sheet.size[0] * sheet.size[1] * 4
        files.append(fn)
        if prev:
            bg = Image.new("RGBA", sheet.size, (12, 10, 10, 255) if "glow" in base else (112, 66, 52, 255))
            bg.alpha_composite(sheet)
            bg.convert("RGB").save(os.path.join(prev, fn.replace(".png", ".jpg")), quality=88)
    return files, ll, min(lpf, (len(frames) + ll - 1) // ll)


out = {}
for (anim, kind), frames in sorted(sets.items()):
    dirs = sorted({d for d, _ in frames})
    nf = len({f for _, f in frames})
    if any((d, f) not in frames for d in dirs for f in range(nf)):
        print("INCOMPLETE", anim, kind, len(frames))
        continue
    ppt = COLOR_PPT if kind == "color" else SOFT_PPT
    ims = {k: load(v, ppt, kind) for k, v in frames.items()}
    energy = {}
    if kind == "shadow":
        ims = {k: to_shadow(im) for k, im in ims.items()}
    elif kind.startswith("glow") or kind == "arcs":
        cs = [0.0, 0.0, 0.0]
        for k, im in ims.items():
            st = np.asarray(im.convert("RGB"), np.float64).sum(axis=(0, 1))
            energy[k] = float(st.sum())
            for c in range(3):
                cs[c] += st[c]
            ims[k] = to_glow(im, GLOW_GAIN[kind])
        mx = max(energy.values()) or 1
        lcol = [c / max(cs) for c in cs] if max(cs) > 0 else [1, 1, 1]
    W0, H0 = next(iter(ims.values())).size
    ox, oy = W0 / 2, H0 / 2 + cam["up"] / math.sqrt(2) * ppt
    box = None
    for im in ims.values():
        b = im.getchannel("A").point(lambda v: 255 if v > 4 else 0).getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    if box is None:
        print("EMPTY", anim, kind)
        continue
    x0, y0, x1, y1 = max(0, box[0] - 1), max(0, box[1] - 1), min(W0, box[2] + 1), min(H0, box[3] + 1)
    fw, fh = x1 - x0, y1 - y0
    shift = [round(((x0 + fw / 2) - ox) / ppt, 4), round(((y0 + fh / 2) - oy) / ppt, 4)]
    crop = {k: im.crop((x0, y0, x1, y1)) for k, im in ims.items()}
    scale = 32 / ppt
    base = "mimic-%s-%s" % (anim, kind)
    entry = {"width": fw, "height": fh, "shift": shift, "frame_count": nf, "scale": scale}
    if KIND[anim] == "rotated":
        files, ll, lpf = write_sheets(base, [crop[(d, f)] for d in dirs for f in range(nf)], fw, fh)
        entry.update({"direction_count": len(dirs), "line_length": ll, "lines_per_file": lpf, "files": files})
    else:
        var = []
        for vi, d in enumerate(dirs):
            files, ll, lpf = write_sheets("%s-v%d" % (base, vi + 1), [crop[(d, f)] for f in range(nf)], fw, fh)
            var.append(files)
        entry.update({"line_length": ll, "lines_per_file": lpf, "variants": var})
    out.setdefault(anim, {})[kind] = entry
    print("%-28s %4d x %-4d shift %s  %d frames x %d" % (base, fw, fh, shift, nf, len(dirs)))
    if kind == "glow" and energy:
        lims = [light_sprite(0.25 + 0.75 * energy[(d, f)] / mx, lcol) for d in dirs for f in range(nf)]
        e2 = {"width": LIGHT_PX, "height": LIGHT_PX, "shift": shift, "frame_count": nf, "scale": 3.0,
              "color": [round(c, 3) for c in lcol]}
        if KIND[anim] == "rotated":
            files, ll, lpf = write_sheets("mimic-%s-light" % anim, lims, LIGHT_PX, LIGHT_PX)
            e2.update({"direction_count": len(dirs), "line_length": ll, "lines_per_file": lpf, "files": files})
        else:
            var = []
            for vi in range(len(dirs)):
                files, ll, lpf = write_sheets("mimic-%s-light-v%d" % (anim, vi + 1), lims[vi * nf:(vi + 1) * nf], LIGHT_PX, LIGHT_PX)
                var.append(files)
            e2.update({"line_length": ll, "lines_per_file": lpf, "variants": var})
        out[anim]["light"] = e2
    if anim == "run" and kind == "color":
        ic = crop[(dirs[len(dirs) * 3 // 8], 0)]
        ic = ic.crop(ic.getchannel("A").getbbox())
        s = max(ic.size)
        sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        sq.paste(ic, ((s - ic.size[0]) // 2, (s - ic.size[1]) // 2))
        sq.resize((64, 64), Image.LANCZOS).save(os.path.join(GDIR, "mimic-icon.png"), optimize=True)


def lua(v, ind=""):
    if isinstance(v, dict):
        key = lambda k: k if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k) else '["%s"]' % k
        return "{\n" + ",\n".join("%s  %s = %s" % (ind, key(k), lua(x, ind + "  ")) for k, x in v.items()) + "\n" + ind + "}"
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(lua(x, ind) for x in v) + " }"
    if isinstance(v, str):
        return '"%s"' % v
    if isinstance(v, float):
        return "%.4f" % v
    return str(v)


out["vram_mb"] = round(vram["mimic"] / 1048576, 1)
out["vram_by_sheet_mb"] = {k: round(v / 1048576, 2) for k, v in sorted(vram.items()) if k != "mimic"}
tmpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mimic_lua.tmpl")).read()
with open(LUA, "w") as f:
    f.write(tmpl.replace("--[[SHEETS]]", lua({k: v for k, v in out.items() if k != "vram_by_sheet_mb"})))
json.dump(out, open(os.path.join(src, "sheets.json"), "w"), indent=1)
print("VRAM MB", out["vram_mb"])
for k, v in sorted(out["vram_by_sheet_mb"].items(), key=lambda kv: -kv[1])[:12]:
    print("   %-34s %6.2f MB" % (k, v))
print("wrote", LUA)
