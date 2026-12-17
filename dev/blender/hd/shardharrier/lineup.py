"""Shard Harrier lineup at true on-screen size, against vanilla and the old
round-7 harrier, on Aquilo ground (HD-SPEC "vanilla comparison").

    python3 lineup.py <raw_dir> <out.png> <dir16> <frame> [zoom ...]

One panel per zoom (1 = 32 screen px per tile, 2 = 64), each on ice and on
snow: old harrier (calm), new harrier calm, new harrier hunting, vanilla
medium spitter, vanilla destroyer robot, each facing the same way, each at
its own ground position on one line, with its shadow. Layers are drawn the
way the engine does: shadow (opacity 0.5), colour with the body tint, glow
added with the glow tint."""
import os, re, sys
from PIL import Image, ImageChops, ImageDraw
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hpost
from look import ground, CALM, HUNT

BASE = os.path.expanduser("~/factorio/data/base/graphics/entity/")
MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
SHADOW_OPACITY = 0.5


def vanilla_meta(stem):
    lua = open(BASE + stem + ".lua").read()
    g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", lua).group(1))
    sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", lua)
    files = re.findall(r'"(-\d+\.png)"', lua)
    return {"w": g("width"), "h": g("height"), "ll": g("line_length"), "lpf": g("lines_per_file"),
            "shift": (float(sh.group(1)) / 32, float(sh.group(2)) / 32), "files": [BASE + stem + f for f in files]}


def cut(m, idx):
    per = m["ll"] * m["lpf"]
    fi, r = divmod(idx, per)
    row, col = divmod(r, m["ll"])
    im = Image.open(m["files"][fi]).convert("RGBA")
    return im.crop((col * m["w"], row * m["h"], col * m["w"] + m["w"], row * m["h"] + m["h"]))


def place(canvas, im, scale, shift, gx, gy, ppt, mode="over", tint=(1, 1, 1), alpha=1.0):
    """Draw a sprite frame (sheet px, scale, shift in tiles) centred at
    ground pixel (gx, gy) + shift, at ppt screen px per tile."""
    k = scale * ppt / 32.0
    im = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.LANCZOS)
    x = round(gx + shift[0] * ppt - im.size[0] / 2)
    y = round(gy + shift[1] * ppt - im.size[1] / 2)
    if mode == "shadow":
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        canvas.alpha_composite(Image.merge("RGBA", (Image.new("L", im.size, 0),) * 3 + (a,)), (x, y))
    elif mode == "glow":
        a = im.getchannel("A")
        add = Image.new("RGB", canvas.size)
        add.paste(Image.merge("RGB", [a.point(lambda v, c=c: int(v * c * alpha)) for c in tint]), (x, y))
        rgb = ImageChops.add(canvas.convert("RGB"), add)
        canvas.paste(Image.merge("RGBA", (*rgb.split(), canvas.getchannel("A"))))
    elif mode == "mask":
        # engine-like mask tint: mask grey multiplied by the tint, drawn over
        r, g, b, a = im.split()
        im = Image.merge("RGBA", (r.point(lambda v: int(v * tint[0])), g.point(lambda v: int(v * tint[1])),
                                  b.point(lambda v: int(v * tint[2])), a.point(lambda v: int(v * alpha))))
        canvas.alpha_composite(im, (x, y))
    else:
        if tint != (1, 1, 1):
            im = hpost.tinted(im, tint)
        canvas.alpha_composite(im, (x, y))


def enemy(canvas, kind, k, t1, t2, d16, gx, gy, ppt, shadow=True):
    """A vanilla biter or spitter run frame (frame 0 of direction d16) at
    enemy scale k (enemy-constants), masks tinted with t1 / t2."""
    scale = k * 0.5
    idx = d16 * 16
    if shadow:
        sh = vanilla_meta("%s/%s-run-shadow" % (kind, kind))
        place(canvas, cut(sh, idx), scale, (sh["shift"][0] * k, sh["shift"][1] * k), gx, gy, ppt, "shadow", alpha=SHADOW_OPACITY)
    m = vanilla_meta("%s/%s-run" % (kind, kind))
    place(canvas, cut(m, idx), scale, (m["shift"][0] * k, m["shift"][1] * k), gx, gy, ppt)
    for stem, t in (("%s/%s-run-mask1" % (kind, kind), t1), ("%s/%s-run-mask2" % (kind, kind), t2)):
        mm = vanilla_meta(stem)
        place(canvas, cut(mm, idx), scale, (mm["shift"][0] * k, mm["shift"][1] * k), gx, gy, ppt, "mask", tint=t[:3], alpha=0.85)


def spitter(canvas, d16, gx, gy, ppt, shadow=True):
    enemy(canvas, "spitter", 0.7, (0.7, 0.2, 0.3), (0.6, 0.5, 0.5), d16, gx, gy, ppt, shadow)


def medium_biter(canvas, d16, gx, gy, ppt, shadow=True):
    enemy(canvas, "biter", 0.7, (0.49, 0.46, 0.51), (0.6, 0.36, 0.36), d16, gx, gy, ppt, shadow)


def destroyer(canvas, d16, gx, gy, ppt):
    d = d16 * 2
    sh = Image.open(BASE + "destroyer-robot/destroyer-robot-shadow.png").convert("RGBA").crop((d * 108, 0, d * 108 + 108, 66))
    place(canvas, sh, 0.5, (23.5 / 32, 19 / 32), gx, gy, ppt, "shadow", alpha=SHADOW_OPACITY)
    im = Image.open(BASE + "destroyer-robot/destroyer-robot.png").convert("RGBA").crop((d * 88, 0, d * 88 + 88, 77))
    place(canvas, im, 0.5, (2.5 / 32, -1.25 / 32), gx, gy, ppt)
    mk = Image.open(BASE + "destroyer-robot/destroyer-robot-mask.png").convert("RGBA").crop((d * 52, 0, d * 52 + 52, 42))
    place(canvas, mk, 0.5, (2.5 / 32, -7 / 32), gx, gy, ppt, "mask", tint=(1.0, 0.6, 0.2), alpha=0.7)


def old_harrier(canvas, d16, f, gx, gy, ppt):
    """Round-7 harrier from its current sheets (prototypes/aquilo_sprites_harrier.lua)."""
    lua = open(os.path.join(MOD, "prototypes", "aquilo_sprites_harrier.lua")).read()
    for key, mode in (("run_shadow", "shadow"), ("run", "over"), ("run_glow", "glow")):
        ln = re.search(r"\n\s*%s = \{(.*)\}," % key, lua).group(1)
        g = lambda k: float(re.search(k + r"\s*=\s*([-\d.]+)", ln).group(1))
        fn = re.search(r'filenames = \{ "([^"]+)"', ln).group(1)
        w, h, ll = int(g("width")), int(g("height")), int(g("line_length"))
        sh = re.search(r"shift = \{ ([-\d.]+), ([-\d.]+) \}", ln)
        idx = d16 * int(g("frame_count")) + f
        r, c = divmod(idx, ll)
        im = Image.open(os.path.join(MOD, "graphics", "aquilo", "harrier", fn)).convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))
        if mode == "shadow":
            place(canvas, im, g("scale"), (float(sh.group(1)), float(sh.group(2))), gx, gy, ppt, "shadow", alpha=SHADOW_OPACITY)
        elif mode == "over":
            place(canvas, im, g("scale"), (float(sh.group(1)), float(sh.group(2))), gx, gy, ppt, tint=CALM[0])
        else:
            place(canvas, im, g("scale"), (float(sh.group(1)), float(sh.group(2))), gx, gy, ppt, "glow", tint=CALM[1][:3], alpha=1.0)


def new_harrier(canvas, raw, d16, f, gx, gy, ppt, mood, anim="run"):
    out, _ = hpost.compose(raw, anim, d16, f, ppt, tint=mood[0], glow=mood[1], shadow_alpha=SHADOW_OPACITY,
                           bg=canvas, origin=(gx, gy))
    canvas.paste(out)


def panel(raw, d16, f, zoom, terrain, anim="run"):
    ppt = 32 * zoom
    spacing = 6.2
    W, H = int(spacing * 5 * ppt), int(4.8 * ppt)
    c = ground(terrain, (W, H), ppt)
    gy = int(3.5 * ppt)
    xs = [int((0.5 + i) * spacing * ppt) - int(1.0 * ppt) for i in range(5)]
    old_harrier(c, d16, f, xs[0], gy, ppt)
    new_harrier(c, raw, d16, f, xs[1], gy, ppt, CALM, anim)
    new_harrier(c, raw, d16, f, xs[2], gy, ppt, HUNT, anim)
    spitter(c, d16, xs[3], gy, ppt)
    destroyer(c, d16, xs[4], gy, ppt)
    dr = ImageDraw.Draw(c)
    for x, t in zip(xs, ("old harrier (calm)", "new calm", "new hunting", "medium spitter", "destroyer")):
        dr.text((x - int(1.2 * ppt), 4), "%s  zoom %d" % (t, zoom), fill=(200, 30, 30, 255))
    return c


if __name__ == "__main__":
    raw, out, d16, f = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    zooms = [int(z) for z in sys.argv[5:]] or [1, 2]
    anim = os.environ.get("ANIM", "run")
    panels = [panel(raw, d16, f, z, t, anim) for z in zooms for t in ("ice-smooth.png", "snow-flat.png")]
    Wd = max(p.size[0] for p in panels)
    sheet = Image.new("RGB", (Wd, sum(p.size[1] for p in panels)), (40, 40, 40))
    y = 0
    for p in panels:
        sheet.paste(p.convert("RGB"), (0, y))
        y += p.size[1]
    sheet.save(out)
    print(out, sheet.size)
