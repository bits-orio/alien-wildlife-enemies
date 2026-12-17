"""Scrap Skitter HD: raw Blender frames -> Factorio sheets and
prototypes/hd/scrapskitter.lua.

    python3 post.py <raw_dir> [preview_dir]

Raw frames (skitter.py): <raw>/<pass>-<anim>_<dd>_<ff>.png + canvas.txt.
Layers and densities (HD-SPEC: sheet px per tile x scale = 32):
- color: 128 px per tile, scale 0.25 (Lanczos + a light premultiplied
  unsharp mask, sk_cpost.load);
- glow (mad), glowcalm (calm): 64 px per tile, scale 0.5, additive;
- shadow: 64 px per tile, scale 0.5, black with alpha;
- light: per frame a soft radial light whose strength follows the frame's
  glow energy (48 px at scale 3, draw_as_light), from the mad glow.
The old in-game size (fulgora.lua SIZE.skitter = 1.35) is baked into the
render, so fulgora.lua draws these with cur = 1.
Layout: one direction per line (line_length = frame count), split into files
at 4096 px. Writes graphics/hd/scrapskitter/*.png, the icon and the Lua table
(with vram_mb, the sum of all sheets as RGBA)."""
import json, os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import sk_cpost as cpost

MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
GDIR = os.path.join(MOD, "graphics", "hd", "scrapskitter")
GPATH = "__alien-wildlife-enemies__/graphics/hd/scrapskitter/"
LUA = os.path.join(MOD, "prototypes", "hd", "scrapskitter.lua")
MAXPX = 4096
DENSITY = {"color": 128, "glow": 64, "glowcalm": 64, "shadow": 64}
PASSES = {"run": ("color", "shadow", "glow", "glowcalm"), "attack": ("color", "shadow", "glow", "glowcalm"), "corpse": ("color", "shadow")}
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


def light_sprite(energy, col):
    c = (LIGHT_PX - 1) / 2
    y, x = np.mgrid[0:LIGHT_PX, 0:LIGHT_PX]
    d = np.hypot(x - c, y - c) / c
    v = np.clip(1 - d, 0, 1) ** 1.6 * energy
    arr = np.zeros((LIGHT_PX, LIGHT_PX, 4), np.uint8)
    for k in range(3):
        arr[..., k] = int(col[k] * 255)
    arr[..., 3] = np.clip(v * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def main():
    raw = sys.argv[1]
    prev = sys.argv[2] if len(sys.argv) > 2 else None
    os.makedirs(GDIR, exist_ok=True)
    os.makedirs(os.path.dirname(LUA), exist_ok=True)
    anims = json.load(open(os.path.join(raw, "anims.json")))
    out, vram = {}, 0
    for anim, nf in anims.items():
        dirs = list(range(16))
        if not all(os.path.exists(cpost.raw_path(raw, "color-" + anim, d, f)) for d in dirs for f in range(nf)):
            print("SKIP (incomplete)", anim)
            continue
        entry = {}
        for ps in PASSES[anim]:
            fpx = DENSITY[ps]
            frames, energy = {}, {}
            for d in dirs:
                for f in range(nf):
                    im, ox, oy = cpost.load(raw, "%s-%s" % (ps, anim), d, f, fpx)
                    frames[d, f] = im
                    if ps == "glow":
                        a = np.asarray(im).astype(np.float64)
                        energy[d, f] = float((a[..., :3].max(axis=2) * a[..., 3]).sum())
            box = cpost.union([cpost.bbox_of(im, 4) for im in frames.values()])
            x0, y0, x1, y1 = box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2
            fw, fh = x1 - x0, y1 - y0
            assert nf * fw <= MAXPX, (anim, ps, fw)
            shift = (((x0 + fw / 2) - ox) / fpx, ((y0 + fh / 2) - oy) / fpx)
            lpf = max(1, MAXPX // fh)
            files = []
            for k in range(0, len(dirs), lpf):
                chunk = dirs[k:k + lpf]
                sheet = Image.new("RGBA", (nf * fw, len(chunk) * fh), (0, 0, 0, 0))
                for li, d in enumerate(chunk):
                    for f in range(nf):
                        sheet.paste(frames[d, f].crop((x0, y0, x1, y1)), (f * fw, li * fh))
                fn = "skitter-%s-%s-%d.png" % (anim, ps, len(files) + 1)
                sheet.save(os.path.join(GDIR, fn), optimize=True)
                vram += sheet.size[0] * sheet.size[1] * 4
                files.append(GPATH + fn)
                if prev:
                    os.makedirs(prev, exist_ok=True)
                    bg = Image.new("RGBA", sheet.size, (12, 10, 12, 255) if ps.startswith("glow") else (*cpost.FLOOR, 255))
                    bg.alpha_composite(sheet)
                    bg.convert("RGB").save(os.path.join(prev, fn.replace(".png", ".jpg")), quality=90)
            entry[ps] = {"width": fw, "height": fh, "shift": [round(shift[0], 4), round(shift[1], 4)], "frame_count": nf,
                         "scale": 32.0 / fpx, "direction_count": len(dirs), "line_length": nf,
                         "lines_per_file": min(lpf, len(dirs)), "files": files}
            print(anim, ps, fw, fh, entry[ps]["shift"], "files", len(files), flush=True)
            if ps == "glow" and energy:
                mx = max(energy.values()) or 1.0
                lcol = [0.74, 0.6, 1.0]
                sheet = Image.new("RGBA", (nf * LIGHT_PX, len(dirs) * LIGHT_PX), (0, 0, 0, 0))
                for li, d in enumerate(dirs):
                    for f in range(nf):
                        sheet.paste(light_sprite(0.25 + 0.75 * energy[d, f] / mx, lcol), (f * LIGHT_PX, li * LIGHT_PX))
                fn = "skitter-%s-light-1.png" % anim
                sheet.save(os.path.join(GDIR, fn), optimize=True)
                vram += sheet.size[0] * sheet.size[1] * 4
                entry["light"] = {"width": LIGHT_PX, "height": LIGHT_PX, "shift": entry["glow"]["shift"], "frame_count": nf,
                                  "scale": 3.0, "direction_count": len(dirs), "line_length": nf, "lines_per_file": len(dirs),
                                  "files": [GPATH + fn], "color": lcol}
            if anim == "run" and ps == "color":
                ic = frames[6, 0].crop((x0, y0, x1, y1))
                ic = ic.crop(ic.getchannel("A").getbbox())
                s = max(ic.size)
                sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
                sq.paste(ic, ((s - ic.size[0]) // 2, (s - ic.size[1]) // 2))
                sq.resize((64, 64), Image.LANCZOS).save(os.path.join(GDIR, "skitter-icon.png"), optimize=True)
        out[anim] = entry
    out["icon"] = GPATH + "skitter-icon.png"
    out["vram_mb"] = round(vram / 1048576, 1)
    with open(LUA, "w") as fh:
        fh.write("-- Generated by dev/blender/hd/scrapskitter/post.py: the Scrap Skitter's HD sheets\n"
                 "-- (colour 128 px per tile at scale 0.25; glow, calm glow and shadow 64 px per tile at\n"
                 "-- scale 0.5; the old SIZE.skitter 1.35 is baked into the render, so draw with cur = 1).\n"
                 "-- Sizes in px, shift in tiles, files are full paths; vram_mb = all sheets as RGBA.\n")
        fh.write("return " + lua(out) + "\n")
    print("VRAM MB", out["vram_mb"])
    print("wrote", LUA)


if __name__ == "__main__":
    main()
