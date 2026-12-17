"""Old against new, every direction: per segment type, the pre-HD sheets
(graphics/wyrm/, prototypes/wyrm_sheets.lua) above the HD sheets
(graphics/hd/wyrm/, prototypes/hd/wyrm.lua), each frame composed as the game
draws it (shadow at the engine's opacity, colour, additive glow tinted calm
or hunting) on Vulcanus ground at zoom 2 (64 px per tile).

    python3 contact.py <mod_root> <out_dir> [calm|hunt]
"""
import os, re, sys
from PIL import Image, ImageChops, ImageDraw

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location("ch", os.path.join(os.path.dirname(os.path.abspath(__file__)), "compose_helpers.py"))
CH = importlib.util.module_from_spec(spec); spec.loader.exec_module(CH)

mod, out = sys.argv[1], sys.argv[2]
mood = sys.argv[3] if len(sys.argv) > 3 else "calm"
TINT = {"calm": (0.85, 0.4, 0.09), "hunt": (1.0, 0.1, 0.025)}[mood]
PPT = 64
CELL = int(PPT * 4.6)
PER_ROW = 16
os.makedirs(out, exist_ok=True)


def parse(path):
    t = open(path).read()
    parts = {}
    for m in re.finditer(r'\["([a-z-]+)"\]\s*=\s*\{(.*?)\},\n', t):
        body = m.group(2)
        e = {}
        for k, v in re.findall(r'(\w+)\s*=\s*(\{[^}]*\}|[-\d.]+)', body):
            e[k] = [float(x) for x in re.findall(r'[-\d.]+', v)] if v.startswith("{") else float(v)
        parts[m.group(1)] = e
    return parts


def frame(sheet, w, h, ll, i):
    x, y = (i % ll) * w, (i // ll) * h
    return sheet.crop((x, y, x + w, y + h))


def compose(gdir, f, part, d, scale_c, scale_g, scale_s, pose_suffix):
    ll = int(f["line_length"])
    w, h = int(f["width"]), int(f["height"])
    cv = CH.floor(CELL, CELL, PPT)
    cx, cy = CELL / 2, CELL * 0.58
    sh = Image.open(os.path.join(gdir, part + "-shadow.png")).convert("RGBA")
    s = frame(sh, int(f["shadow_width"]), int(f["shadow_height"]), ll, d // 2)
    a = s.getchannel("A").point(lambda v: int(v * 0.55))
    s = Image.new("RGBA", s.size, (0, 0, 0, 0)); s.putalpha(a)
    k = PPT * scale_s / 32
    s = s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))), Image.LANCZOS)
    ss = f["shadow_shift"]
    cv.alpha_composite(s, (int(cx + ss[0] * PPT - s.width / 2), int(cy + ss[1] * PPT - s.height / 2)))
    col = Image.open(os.path.join(gdir, part + pose_suffix + ".png")).convert("RGBA")
    c = frame(col, w, h, ll, d)
    k = PPT * scale_c / 32
    c = c.convert("RGBa").resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS).convert("RGBA")
    sh_ = f["shift"]
    pos = (int(cx + sh_[0] * PPT - c.width / 2), int(cy + sh_[1] * PPT - c.height / 2))
    cv.alpha_composite(c, pos)
    gl = Image.open(os.path.join(gdir, part + pose_suffix + "-glow.png")).convert("RGB")
    g = frame(gl, int(f["glow_width"]), int(f["glow_height"]), ll, d)
    g = g.resize(c.size, Image.LANCZOS)
    g = ImageChops.multiply(g, Image.new("RGB", g.size, tuple(int(255 * t) for t in TINT)))
    base = cv.convert("RGB")
    layer = Image.new("RGB", base.size, (0, 0, 0)); layer.paste(g, pos)
    return ImageChops.add(base, layer)


old = parse(os.path.join(mod, "prototypes", "wyrm_sheets.lua"))
new = parse(os.path.join(mod, "prototypes", "hd", "wyrm.lua"))
OG = os.path.join(mod, "graphics", "wyrm")
NG = os.path.join(mod, "graphics", "hd", "wyrm")
for part in ("head", "body-a", "body-b", "tail"):
    fo, fn = old[part], new[part]
    dirs = int(fn["dirs"])
    rows = (dirs + PER_ROW - 1) // PER_ROW
    sheet = Image.new("RGB", (CELL * PER_ROW, CELL * rows * 2 + 40), (20, 18, 17))
    dr = ImageDraw.Draw(sheet)
    for v, (f, gdir, sc, sg, ss, suf) in enumerate((
            (fo, OG, 0.5, fo.get("glow_scale", 2.0), 1.0, "-0" if part == "head" else ""),
            (fn, NG, fn.get("scale", 0.25), fn.get("glow_scale", 0.5), fn.get("shadow_scale", 0.5), "-0" if part == "head" else ""))):
        for d in range(dirs):
            dd = d if int(f["dirs"]) == dirs else round(d * f["dirs"] / dirs) % int(f["dirs"])
            im = compose(gdir, f, part, dd, sc, sg, ss, suf)
            x, y = (d % PER_ROW) * CELL, 20 * (v + 1) + (v * rows + d // PER_ROW) * CELL
            sheet.paste(im, (x, y))
        dr.text((8, 4 + v * (rows * CELL + 20)), ("OLD (pre-HD)" if v == 0 else "NEW (HD)") + "  %s  all %d directions, %s glow, zoom 2" % (part, dirs, mood),
                fill=(236, 226, 206))
    p = os.path.join(out, "contact-%s-%s.png" % (part, mood))
    sheet.save(p)
    print(p, sheet.size)
