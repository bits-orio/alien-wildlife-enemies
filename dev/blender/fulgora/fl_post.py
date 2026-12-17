"""Raw Blender frames -> Factorio sheets + a Lua table of their layout.
    python3 fl_post.py <render_root> <mod_root>
Each set <creature>_<anim>_<pass>_<dd>_<ff>.png is stretched to the oblique
look (x1/1.5, y*sqrt2/1.5), cropped to the union bounding box of the whole set
(per pass), and laid out one direction per line (line_length = frame count,
slice = frame count, so the order is unambiguous), split into files of at most
4096 px per side. Writes graphics/fulgora/*.png and
prototypes/fulgora_sprites.lua."""
import glob, json, math, os, re, sys
from collections import defaultdict
from PIL import Image

src, mod = sys.argv[1], sys.argv[2]
gdir = os.path.join(mod, "graphics/fulgora")
os.makedirs(gdir, exist_ok=True)
MAXPX = 4096
PX = 64
SS = 1.5

KIND = {"run": "rotated", "attack": "rotated", "fold": "variants", "dormant": "still"}


def load(path, W, H):
    im = Image.open(path).convert("RGBA")
    return im.resize((W, H), Image.LANCZOS)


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


out = {}
for cdir in sorted(glob.glob(os.path.join(src, "*"))):
    if not os.path.isdir(cdir):
        continue
    creature = os.path.basename(cdir)
    camf = os.path.join(cdir, creature + "_camera.json")
    if not os.path.exists(camf):
        continue
    cam = json.load(open(camf))
    W0, H0 = round(cam["w"] * PX), round(cam["h"] * PX)
    ox0, oy0 = W0 / 2, H0 / 2 + cam["up"] * PX
    sets = defaultdict(dict)
    for p in glob.glob(os.path.join(cdir, "*.png")):
        m = re.match(r"(\w+?)_(run|attack|fold|dormant)_(color|shadow|glow)_(\d\d)_(\d\d)\.png$", os.path.basename(p))
        if not m or m.group(1) != creature:
            continue
        sets[(m.group(2), m.group(3))][(int(m.group(4)), int(m.group(5)))] = p
    for (anim, kind), frames in sorted(sets.items()):
        if creature == "wraith" and kind == "glow":
            continue  # the wraith is self-lit: its colour layer is drawn as glow
        dirs = sorted({d for d, _ in frames})
        nf = len({f for _, f in frames})
        if any((d, f) not in frames for d in dirs for f in range(nf)):
            print("INCOMPLETE", creature, anim, kind, len(frames)); continue
        W, H, ox, oy = W0, H0, ox0, oy0
        pc = os.path.join(cdir, "%s_camera_%s.json" % (creature, kind))
        if os.path.exists(pc):
            c2 = json.load(open(pc))
            W, H = round(c2["w"] * PX), round(c2["h"] * PX)
            ox, oy = W / 2, H / 2 + c2["up"] * PX
        ims = {k: load(v, W, H) for k, v in frames.items()}
        if kind == "shadow":
            for k, im in ims.items():
                # drop the catcher's faint noise (and the fill light's soft blob)
                # and the frame border, where the catcher plane can fringe
                # vanilla shadow masks are near-opaque (the engine sets the
                # strength): boost the catcher's soft alpha to match them
                a = im.getchannel("A").point(lambda v: 0 if v < 24 else min(255, int(v * 1.8)))
                from PIL import ImageDraw
                ImageDraw.Draw(a).rectangle((0, 0, a.size[0] - 1, a.size[1] - 1), outline=0, width=4)
                ims[k] = Image.merge("RGBA", (Image.new("L", im.size, 0),) * 3 + (a,))
        box = None
        for im in ims.values():
            b = im.getchannel("A").point(lambda v: 255 if v > 9 else 0).getbbox()
            if b:
                box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        if box is None:
            print("EMPTY", creature, anim, kind); continue
        x0, y0, x1, y1 = max(0, box[0] - 2), max(0, box[1] - 2), min(W, box[2] + 2), min(H, box[3] + 2)
        fw, fh = x1 - x0, y1 - y0
        scale = 0.5
        cx_full, cy_full = x0 + fw / 2, y0 + fh / 2
        if KIND[anim] == "rotated" and nf * fw > MAXPX:
            # too wide for one line per direction: half resolution, drawn at scale 1
            ims = {k: im.crop((x0, y0, x1, y1)).resize((fw // 2, fh // 2), Image.LANCZOS) for k, im in ims.items()}
            x0, y0, x1, y1 = 0, 0, fw // 2, fh // 2
            fw, fh = fw // 2, fh // 2
            scale = 1.0
            box_px = 2
        else:
            box_px = 1
        shift = ((cx_full - ox) / PX, (cy_full - oy) / PX)
        base = "%s-%s-%s" % (creature, anim, kind)
        entry = {"width": fw, "height": fh, "shift": [round(shift[0], 4), round(shift[1], 4)], "frame_count": nf, "scale": scale}
        kindset = KIND[anim]
        if kindset == "rotated":
            assert nf * fw <= MAXPX, (base, nf * fw)
            lpf = min(len(dirs), MAXPX // fh)
            files = []
            for fi in range(0, len(dirs), lpf):
                chunk = dirs[fi:fi + lpf]
                sheet = Image.new("RGBA", (nf * fw, len(chunk) * fh), (0, 0, 0, 0))
                for li, d in enumerate(chunk):
                    for f in range(nf):
                        sheet.paste(ims[(d, f)].crop((x0, y0, x1, y1)), (f * fw, li * fh))
                fn = "%s-%d.png" % (base, len(files) + 1)
                sheet.save(os.path.join(gdir, fn), optimize=True)
                files.append(fn)
            entry.update({"direction_count": len(dirs), "line_length": nf, "lines_per_file": lpf, "files": files})
        elif kindset == "variants":
            ll = min(nf, MAXPX // fw)
            rows = math.ceil(nf / ll)
            assert rows * fh <= MAXPX
            vfiles = []
            for d in dirs:
                sheet = Image.new("RGBA", (ll * fw, rows * fh), (0, 0, 0, 0))
                for f in range(nf):
                    sheet.paste(ims[(d, f)].crop((x0, y0, x1, y1)), ((f % ll) * fw, (f // ll) * fh))
                fn = "%s-v%d.png" % (base, len(vfiles) + 1)
                sheet.save(os.path.join(gdir, fn), optimize=True)
                vfiles.append(fn)
            entry.update({"line_length": ll, "variants": vfiles, "dirs": dirs})
        else:
            sheet = Image.new("RGBA", (len(dirs) * fw, fh), (0, 0, 0, 0))
            for i, d in enumerate(dirs):
                sheet.paste(ims[(d, 0)].crop((x0, y0, x1, y1)), (i * fw, 0))
            fn = "%s.png" % base
            sheet.save(os.path.join(gdir, fn), optimize=True)
            entry.update({"file": fn, "count": len(dirs), "dirs": dirs})
        if anim == "run" and kind == "color":
            ic = ims[(6, 0)].crop(ims[(6, 0)].getchannel("A").getbbox())
            s = max(ic.size)
            sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
            sq.paste(ic, ((s - ic.size[0]) // 2, (s - ic.size[1]) // 2))
            sq.resize((64, 64), Image.LANCZOS).save(os.path.join(gdir, "%s-icon.png" % creature), optimize=True)
        out.setdefault("%s_%s" % (creature, anim), {})[kind] = entry
        print(base, fw, fh, entry["shift"])

lp = os.path.join(mod, "prototypes/fulgora_sprites.lua")
with open(lp, "w") as f:
    f.write("-- Generated by dev/blender/fulgora/fl_post.py: sheet layouts of\n"
            "-- the Fulgora enemy sprites (sizes in px at high-res, shift in tiles).\n")
    f.write("return " + lua(out) + "\n")
print("wrote", lp)
