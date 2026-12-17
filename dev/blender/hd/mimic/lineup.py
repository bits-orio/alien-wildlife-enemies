"""Scrap Mimic against vanilla at true game scale, on Fulgora ground.
    python3 lineup.py <out.png> <zoom> <item> [<item> ...]
zoom: 1 (32 px per tile, the game at zoom 1), 2, 4. Items, left to right,
each "kind:args" placed one after another on one ground line:
  biter:<dir>                   vanilla big biter, run frame 0
  scrap:<col>,<row>             a vanilla scrap ore pile (scrap.png cell)
  old:<dir>                     the old (v3) mimic run frame 0
  oldheap:<variant>             the old dormant heap
  raw:<dir>,<prefix>,<dd>,<ff>[,<glowkey>]   a raw HD render (colour +
                                shadow + optional glow pass)
  gap:<tiles>                   empty space
Shadows are drawn at the engine's shadow opacity, glow added on top.
DUSK=1 darkens the scene (lit by the glow only, roughly)."""
import json, os, re, sys
import numpy as np
from PIL import Image, ImageFilter

BASE = os.path.expanduser("~/factorio-2.1/data/base/graphics/entity/biter/")
SA = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/")
MOD = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
BIG = (1.0, (0.37, 0.40, 0.72, 1), (0.15, 0.55, 0.5, 0.7))
SHADOW_A = 0.55
out, zoom = sys.argv[1], float(sys.argv[2])
D = 32 * zoom                      # screen px per tile
DUSK = os.environ.get("DUSK") == "1"


def lua_layout(path):
    t = open(path).read()
    g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", t).group(1))
    sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", t)
    return g("width"), g("height"), g("line_length"), g("lines_per_file"), (float(sh.group(1)) / 32, float(sh.group(2)) / 32)


def frame(stem, idx):
    w, h, ll, lpf, shift = lua_layout(BASE + stem + ".lua")
    fi, r, c = idx // (ll * lpf), (idx % (ll * lpf)) // ll, idx % ll
    im = Image.open(BASE + "%s-%d.png" % (stem, fi + 1)).convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))
    return im, shift


def item_biter(d):
    """sprite layers as (image at D, anchor px of the entity position, kind)."""
    scale, t1, t2 = BIG
    idx = d * 16
    base, bshift = frame("biter-run", idx)
    out = np.asarray(base).astype(np.float32) / 255
    for stem, t, overlay in (("biter-run-mask1", t1, False), ("biter-run-mask2", t2, True)):
        m, mshift = frame(stem, idx)
        canvas = Image.new("RGBA", base.size, (0, 0, 0, 0))
        dx = (mshift[0] - bshift[0]) * 64
        dy = (mshift[1] - bshift[1]) * 64
        canvas.paste(m, (int(round(base.size[0] / 2 - m.size[0] / 2 + dx)), int(round(base.size[1] / 2 - m.size[1] / 2 + dy))))
        mm = np.asarray(canvas).astype(np.float32) / 255
        a = mm[..., 3:4]
        tc = np.array(t[:3], np.float32)
        if overlay:
            mc = mm[..., :3]
            ov = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
            out[..., :3] = out[..., :3] * (1 - a) + ov * a
        else:
            out[..., :3] = out[..., :3] * (1 - a) + mm[..., :3] * tc * a
    col = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")
    sh, sshift = frame("biter-run-shadow", idx)
    k = D / 64 * scale
    res = []
    for im, s, kind in ((sh, sshift, "shadow"), (col, bshift, "color")):
        im2 = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.LANCZOS)
        anchor = (im2.size[0] / 2 - s[0] * scale * D, im2.size[1] / 2 - s[1] * scale * D)
        res.append((im2, anchor, kind))
    return res


def item_scrap(col, row):
    im = Image.open(SA + "entity/scrap/scrap.png").convert("RGBA").crop((col * 128, row * 128, col * 128 + 128, row * 128 + 128))
    k = D / 64
    im2 = im.resize((round(128 * k), round(128 * k)), Image.LANCZOS)
    return [(im2, (im2.size[0] / 2, im2.size[1] / 2), "color")]


def old_sheet(anim, kind):
    t = open(os.path.join(MOD, "prototypes/fulgora_sprites.lua")).read()
    blk = t[t.index("mimic_%s = {" % anim):]
    blk = blk[blk.index(kind + " = {"):]
    blk = blk[:blk.index("}\n    }") if "}\n    }" in blk else 600]
    g = lambda k: float(re.search(k + r"\s*=\s*([-\d.]+)", blk).group(1))
    sh = re.search(r"shift = \{ ([-\d.]+), ([-\d.]+) \}", blk)
    f = re.search(r'"(v3-[^"]+)"', blk).group(1)
    return int(g("width")), int(g("height")), g("scale"), (float(sh.group(1)), float(sh.group(2))), f, blk


def item_old(d, anim="run", variant=None):
    res = []
    for kind in ("shadow", "color"):
        w, h, scale, shift, f, blk = old_sheet(anim, kind)
        if variant is not None:
            f = re.findall(r'"(v3-[^"]+)"', blk)[variant]
            im = Image.open(os.path.join(MOD, "graphics/fulgora", f)).convert("RGBA").crop((0, 0, w, h))
        else:
            ll = int(re.search(r"line_length = (\d+)", blk).group(1))
            im = Image.open(os.path.join(MOD, "graphics/fulgora", f)).convert("RGBA").crop((0, d * h, w, d * h + h))
        size = 1.25 * scale     # SIZE.mimic x sheet scale
        k = D / 32 * size
        im2 = im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
        anchor = (im2.size[0] / 2 - shift[0] * 1.25 * D, im2.size[1] / 2 - shift[1] * 1.25 * D)
        res.append((im2, anchor, kind))
    return res


def item_raw(d, prefix, dd, ff, glow=None):
    """glow: pass names joined by '+', each optionally '*k' (e.g. glow*0.6
    for the calm twin's tinted glow, glow+arcs for the mad twin)."""
    cam = json.load(open(os.path.join(d, "mimic_camera.json")))
    pxr = cam.get("px", 128) * cam.get("ss", 2.0)          # raw px per tile
    k = D / pxr
    res = []
    kinds = [("shadow", 1.0), ("color", 1.0)]
    for tok in (glow.split("+") if glow else []):
        n, _, g = tok.partition("*")
        kinds.append((n, float(g) if g else 1.0))
    for kind, gain in kinds:
        p = os.path.join(d, "%s_%s_%s_%s.png" % (prefix, kind, dd, ff))
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGBA")
        W, H = im.size
        im2 = im.resize((round(W * k), round(H * k)), Image.LANCZOS)
        if kind == "color" and k < 1:
            im2 = im2.filter(ImageFilter.UnsharpMask(0.6, 40, 2))
        if kind not in ("shadow", "color") and gain != 1.0:
            a = np.asarray(im2).astype(np.float32)
            a[..., :3] *= gain
            im2 = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
        oy = H / 2 + cam["up"] / 2 ** 0.5 * pxr
        res.append((im2, (W / 2 * k, oy * k), "glow" if kind not in ("shadow", "color") else kind))
    return res


def ground(w, h):
    t = Image.open(SA + "terrain/fulgoran-sand.png").convert("RGB").crop((0, 0, 512, 512))
    k = D / 64
    t = t.resize((round(512 * k), round(512 * k)), Image.LANCZOS)
    g = Image.new("RGB", (w, h))
    for y in range(0, h, t.size[1]):
        for x in range(0, w, t.size[0]):
            g.paste(t, (x, y))
    return g


items = []
x = 1.6
for spec in sys.argv[3:]:
    kind, _, arg = spec.partition(":")
    if kind == "gap":
        x += float(arg)
        continue
    if kind == "biter":
        layers, wd = item_biter(int(arg)), 3.4
    elif kind == "scrap":
        c, r = arg.split(",")
        layers, wd = item_scrap(int(c), int(r)), 1.8
    elif kind == "old":
        layers, wd = item_old(int(arg)), 4.2
    elif kind == "oldheap":
        layers, wd = item_old(0, "dormant", int(arg)), 3.2
    elif kind == "raw":
        a = arg.split(",")
        layers, wd = item_raw(a[0], a[1], a[2], a[3], a[4] if len(a) > 4 else None), 4.0
    items.append((x + wd / 2, layers))
    x += wd
W, H = int(x * D + 1.6 * D), int(5.2 * D)
base_y = 3.4 * D
g = np.asarray(ground(W, H)).astype(np.float32) / 255
glow = np.zeros_like(g)
if DUSK:
    g *= 0.32
for order in ("shadow", "color", "glow"):
    for cx, layers in items:
        for im, anchor, kind in layers:
            if kind != order:
                continue
            a = np.asarray(im).astype(np.float32) / 255
            x0, y0 = int(round(cx * D - anchor[0])), int(round(base_y - anchor[1]))
            xs, ys = max(0, x0), max(0, y0)
            xe, ye = min(W, x0 + im.size[0]), min(H, y0 + im.size[1])
            if xe <= xs or ye <= ys:
                continue
            sub = a[ys - y0:ye - y0, xs - x0:xe - x0]
            if kind == "shadow":
                al = sub[..., 3:4] * SHADOW_A
                g[ys:ye, xs:xe] *= 1 - al
            elif kind == "color":
                al = sub[..., 3:4]
                c = sub[..., :3] * (0.32 if DUSK else 1.0)
                g[ys:ye, xs:xe] = g[ys:ye, xs:xe] * (1 - al) + c * al
            else:
                glow[ys:ye, xs:xe] += sub[..., :3] * 0.8
img = np.clip(g + glow, 0, 1)
Image.fromarray((img * 255).astype(np.uint8), "RGB").save(out)
print(out, W, H)
