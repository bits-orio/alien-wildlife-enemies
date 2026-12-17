"""Round-3 raw Blender frames -> Factorio sheets + prototypes/fulgora_sprites.lua.
    python3 fl3_post.py <render_root> <mod_root> [sheet_preview_dir]

Per set <creature>_<anim>_<pass>_<dd>_<ff>.png:
- stretched to the oblique look (x / SS, y * sqrt2 / SS);
- colour: cropped to the union box of the set;
- shadow: black with boosted alpha, at half resolution (drawn at scale 1);
- glow*: lights-off renders turned into additive sprites (alpha = brightness,
  colour un-premultiplied) with a soft bloom; half resolution where HALF says;
- light: per frame a small radial light whose strength follows the frame's
  glow energy (draw_as_light: the pulse lights the floor, no script);
- rotated sets: one direction per line, split at 4096 px; variant sets
  (fold, dormant): one file per heap variant.
Prints the video memory of every creature (sum of sheets, RGBA)."""
import glob, json, math, os, re, sys
from collections import defaultdict
from PIL import Image, ImageChops, ImageDraw, ImageFilter
import numpy as np

src, mod = sys.argv[1], sys.argv[2]
prev = sys.argv[3] if len(sys.argv) > 3 else None
gdir = os.path.join(mod, "graphics/fulgora")
os.makedirs(gdir, exist_ok=True)
MAXPX, PX, SS = 4096, 64, 1.5
KIND = {"run": "rotated", "attack": "rotated", "death": "rotated", "corpse": "rotated", "fold": "variants", "dormant": "variants"}
# glow gain (how bright the additive layer is) and half-resolution choices
GAIN = {"mimic": 0.6, "skitter": 0.9, "wraith": 0.3}
HALF = {("wraith", "glow"), ("wraith", "glowcalm"), ("mimic", "glow")}
# sheet resolution per creature (1 = 64 px per tile); the mimic is large, so
# 48 px per tile keeps it inside the video memory budget (exact at zoom 1)
RES = {"mimic": 0.75}
LIGHT_PX = 48


def lua(v, ind=""):
    if isinstance(v, dict):
        items = ["%s  %s = %s" % (ind, k, lua(x, ind + "  ")) for k, x in v.items()]
        return "{\n" + ",\n".join(items) + "\n" + ind + "}"
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(lua(x, ind) for x in v) + " }"
    if isinstance(v, str):
        return '"%s"' % v
    if isinstance(v, float):
        return "%.4f" % v
    return str(v)


def to_glow(im, gain):
    rgb = im.convert("RGB")
    bloom = rgb.filter(ImageFilter.GaussianBlur(5))
    a = np.asarray(rgb, dtype=np.float32) * gain + np.asarray(bloom, dtype=np.float32) * 0.7 * gain
    a = np.clip(a, 0, 255)
    al = a.max(axis=2)
    safe = np.maximum(al, 1.0)
    col = np.clip(a * (255.0 / safe[..., None]), 0, 255)
    al = np.where(al < 3, 0, al)
    outa = np.dstack([col, al]).astype(np.uint8)
    return Image.fromarray(outa, "RGBA")


def light_sprite(energy, col):
    """A soft radial light, brightness = energy (0..1)."""
    c = (LIGHT_PX - 1) / 2
    y, x = np.mgrid[0:LIGHT_PX, 0:LIGHT_PX]
    d = np.hypot(x - c, y - c) / c
    v = np.clip(1 - d, 0, 1) ** 1.6 * energy
    arr = np.zeros((LIGHT_PX, LIGHT_PX, 4), np.uint8)
    for k in range(3):
        arr[..., k] = int(col[k] * 255)
    arr[..., 3] = np.clip(v * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


out = {}
vram = defaultdict(int)
for cdir in sorted(glob.glob(os.path.join(src, "*"))):
    if not os.path.isdir(cdir):
        continue
    creature = os.path.basename(cdir)
    camf = os.path.join(cdir, creature + "_camera.json")
    if not os.path.exists(camf):
        continue
    cam = json.load(open(camf))
    res = RES.get(creature, 1.0)
    PXc = PX * res
    W0, H0 = round(cam["w"] * PXc), round(cam["h"] * PXc)
    ox, oy = W0 / 2, H0 / 2 + cam["up"] * PXc
    sets = defaultdict(dict)
    for p in glob.glob(os.path.join(cdir, "*.png")):
        m = re.match(r"(\w+?)_(run|attack|fold|dormant|death|corpse)_(color|shadow|glow|glowcalm)_(\d\d)_(\d\d)\.png$", os.path.basename(p))
        if m and m.group(1) == creature:
            sets[(m.group(2), m.group(3))][(int(m.group(4)), int(m.group(5)))] = p
    for (anim, kind), frames in sorted(sets.items()):
        dirs = sorted({d for d, _ in frames})
        nf = len({f for _, f in frames})
        if any((d, f) not in frames for d in dirs for f in range(nf)):
            print("INCOMPLETE", creature, anim, kind, len(frames))
            continue
        ims = {k: Image.open(v).convert("RGBA").resize((W0, H0), Image.LANCZOS) for k, v in frames.items()}
        energy = {}
        if kind == "shadow":
            for k, im in ims.items():
                a = im.getchannel("A").point(lambda v: 0 if v < 24 else min(255, int(v * 1.8)))
                ImageDraw.Draw(a).rectangle((0, 0, a.size[0] - 1, a.size[1] - 1), outline=0, width=4)
                ims[k] = Image.merge("RGBA", (Image.new("L", im.size, 0),) * 3 + (a,))
        elif kind.startswith("glow"):
            col_sum = [0.0, 0.0, 0.0]
            for k, im in ims.items():
                st = np.asarray(im.convert("RGB"), dtype=np.float64).sum(axis=(0, 1)).tolist()
                energy[k] = sum(st)
                for c in range(3):
                    col_sum[c] += st[c]
                ims[k] = to_glow(im, GAIN.get(creature, 1.0))
            mx = max(energy.values()) or 1
            tot = sum(col_sum) or 1
            lcol = [c / tot * 3 for c in col_sum]
            m = max(lcol)
            lcol = [min(1.0, c / m) for c in lcol]
        box = None
        for im in ims.values():
            b = im.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox()
            if b:
                box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        if box is None:
            print("EMPTY", creature, anim, kind)
            continue
        x0, y0, x1, y1 = max(0, box[0] - 2), max(0, box[1] - 2), min(W0, box[2] + 2), min(H0, box[3] + 2)
        fw, fh = x1 - x0, y1 - y0
        shift = (((x0 + fw / 2) - ox) / PXc, ((y0 + fh / 2) - oy) / PXc)
        half = kind == "shadow" or (creature, kind) in HALF
        crop = {k: im.crop((x0, y0, x1, y1)) for k, im in ims.items()}
        scale = 0.5 / res
        if half or (KIND[anim] == "rotated" and nf * fw > MAXPX):
            fw, fh = (fw + 1) // 2, (fh + 1) // 2
            crop = {k: im.resize((fw, fh), Image.LANCZOS) for k, im in crop.items()}
            scale = 1.0 / res
        base = "v3-%s-%s-%s" % (creature, anim, kind)
        entry = {"width": fw, "height": fh, "shift": [round(shift[0], 4), round(shift[1], 4)], "frame_count": nf, "scale": scale}

        def emit(name, layout):
            """layout: list of rows, each a list of frame keys."""
            files = []
            rows_per_file = max(1, MAXPX // fh)
            for fi in range(0, len(layout), rows_per_file):
                chunk = layout[fi:fi + rows_per_file]
                cols = max(len(r) for r in chunk)
                sheet = Image.new("RGBA", (cols * fw, len(chunk) * fh), (0, 0, 0, 0))
                for li, row in enumerate(chunk):
                    for ci, key in enumerate(row):
                        sheet.paste(crop[key], (ci * fw, li * fh))
                fn = "%s-%d.png" % (name, len(files) + 1)
                sheet.save(os.path.join(gdir, fn), optimize=True)
                vram[creature] += sheet.size[0] * sheet.size[1] * 4
                files.append(fn)
                if prev:
                    pv = sheet.convert("RGBA")
                    bg = Image.new("RGBA", pv.size, (12, 10, 10, 255) if kind.startswith("glow") else (92, 62, 50, 255))
                    bg.alpha_composite(pv)
                    bg.convert("RGB").save(os.path.join(prev, fn.replace(".png", ".jpg")), quality=88)
            return files, rows_per_file
        if KIND[anim] == "rotated":
            assert nf * fw <= MAXPX, (base, nf * fw)
            files, lpf = emit(base, [[(d, f) for f in range(nf)] for d in dirs])
            entry.update({"direction_count": len(dirs), "line_length": nf, "lines_per_file": min(lpf, len(dirs)), "files": files})
        else:
            ll = min(nf, MAXPX // fw)
            vfiles = []
            for vi, d in enumerate(dirs):
                rows = [[(d, f) for f in range(r, min(nf, r + ll))] for r in range(0, nf, ll)]
                fs, _ = emit("%s-v%d" % (base, vi + 1), rows)
                vfiles.append(fs[0])
            entry.update({"line_length": ll, "variants": vfiles, "dirs": dirs})
        out.setdefault("%s_%s" % (creature, anim), {})[kind] = entry
        print(base, fw, fh, entry["shift"], "x", nf, "frames,", len(dirs), "dirs")
        # light layer from the glow energy (aggressive glow only)
        if kind == "glow" and energy:
            lname = "v3-%s-%s-light" % (creature, anim)
            lims = {k: light_sprite(0.25 + 0.75 * energy[k] / mx, lcol) for k in energy}
            files = []
            if KIND[anim] == "rotated":
                sheet = Image.new("RGBA", (nf * LIGHT_PX, len(dirs) * LIGHT_PX), (0, 0, 0, 0))
                for li, d in enumerate(dirs):
                    for f in range(nf):
                        sheet.paste(lims[(d, f)], (f * LIGHT_PX, li * LIGHT_PX))
                fn = lname + "-1.png"
                sheet.save(os.path.join(gdir, fn), optimize=True)
                vram[creature] += sheet.size[0] * sheet.size[1] * 4
                out["%s_%s" % (creature, anim)]["light"] = {"width": LIGHT_PX, "height": LIGHT_PX, "shift": entry["shift"], "frame_count": nf,
                                                           "scale": 3.0, "direction_count": len(dirs), "line_length": nf,
                                                           "lines_per_file": len(dirs), "files": [fn], "color": [round(c, 3) for c in lcol]}
            else:
                vf = []
                for vi, d in enumerate(dirs):
                    sheet = Image.new("RGBA", (nf * LIGHT_PX, LIGHT_PX), (0, 0, 0, 0))
                    for f in range(nf):
                        sheet.paste(lims[(d, f)], (f * LIGHT_PX, 0))
                    fn = "%s-v%d-1.png" % (lname, vi + 1)
                    sheet.save(os.path.join(gdir, fn), optimize=True)
                    vram[creature] += sheet.size[0] * sheet.size[1] * 4
                    vf.append(fn)
                out["%s_%s" % (creature, anim)]["light"] = {"width": LIGHT_PX, "height": LIGHT_PX, "shift": entry["shift"], "frame_count": nf,
                                                           "scale": 3.0, "line_length": nf, "variants": vf, "dirs": dirs,
                                                           "color": [round(c, 3) for c in lcol]}
        if anim == "run" and kind == "color":
            k0 = (dirs[len(dirs) * 3 // 8], 0)
            ic = crop[k0]
            ic = ic.crop(ic.getchannel("A").getbbox())
            s = max(ic.size)
            sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
            sq.paste(ic, ((s - ic.size[0]) // 2, (s - ic.size[1]) // 2))
            fn = "v3-%s-icon.png" % creature
            sq.resize((64, 64), Image.LANCZOS).save(os.path.join(gdir, fn), optimize=True)

out["vram_mb"] = {k: round(v / 1048576, 1) for k, v in vram.items()}
lp = os.path.join(mod, "prototypes/fulgora_sprites.lua")
with open(lp, "w") as f:
    f.write("-- Generated by dev/blender/fulgora/fl3_post.py: sheet layouts of\n"
            "-- the Fulgora fauna sprites (sizes in px, shift in tiles; vram_mb = sum of sheets, RGBA).\n")
    f.write("return " + lua(out) + "\n")
print("VRAM MB", out["vram_mb"])
print("wrote", lp)
