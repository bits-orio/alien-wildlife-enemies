"""Mire Skitterer HD: true-size comparisons against vanilla, on Gleba ground.

Everything is placed the way the engine draws it: each layer is a sheet frame
drawn at `scale` (sheet px x scale = screen px at zoom 1, 32 px per tile) and
offset by `shift` tiles from the entity position; shadows multiply the ground
(engine shadow opacity ~0.55 here), glows add their tinted light.

    python3 compare.py old <out.png> [zoom]        old skitterer vs vanilla, 4 directions
    python3 compare.py raw <raw_dir> <out.png> <anim:d:f,...> [zoom] [glowkey]
                                                 new raw frames vs old vs vanilla
Imports only from this folder (post_hd.py) and PIL/numpy.
"""
import os, re, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
DATA = os.path.expanduser("~/factorio-2.1/data/")
BITER = DATA + "base/graphics/entity/biter/"
WRIG = DATA + "space-age/graphics/entity/wriggler/"
TILE = DATA + "space-age/graphics/terrain/gleba/"
SHADOW_OPACITY = 0.55
CALM_GLOW = (0.7, 0.7, 0.7, 0.7)      # the prototype tints of the coloured glow sheet
MAD_GLOW = (1.0, 0.92, 1.0, 1.0)


# ── engine-like layer drawing ──────────────────────────────────────────────
class Layer:
    def __init__(self, img, scale, shift, kind="normal", tint=None, overlay=False):
        self.img, self.scale, self.shift, self.kind, self.tint, self.overlay = img, scale, shift, kind, tint, overlay


def ground(w, h, zoom, tile="lowland-olive-blubber.png", dusk=0.0):
    src = Image.open(TILE + tile).convert("RGB").crop((0, 320, 2048, 576))
    ppt = 32 * zoom
    k = ppt / 64.0
    src = src.resize((max(1, int(src.size[0] * k)), max(1, int(src.size[1] * k))), Image.LANCZOS)
    out = Image.new("RGB", (w, h))
    for y in range(0, h, src.size[1]):
        for x in range(0, w, src.size[0]):
            out.paste(src, (x, y))
    a = np.asarray(out).astype(np.float32) / 255
    if dusk:
        a = a * (1 - 0.75 * dusk) * np.array([0.8, 0.85, 1.05])
    return a


def draw(canvas, glowbuf, layers, cx, cy, zoom):
    """canvas: HxWx3 float (linear-ish sRGB, as the engine blends in sRGB)."""
    for L in layers:
        s = L.scale * zoom
        im = L.img.resize((max(1, round(L.img.size[0] * s)), max(1, round(L.img.size[1] * s))), Image.LANCZOS)
        a = np.asarray(im).astype(np.float32) / 255
        x0 = int(round(cx + L.shift[0] * 32 * zoom - im.size[0] / 2))
        y0 = int(round(cy + L.shift[1] * 32 * zoom - im.size[1] / 2))
        H, W = canvas.shape[:2]
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + im.size[0]), min(H, y0 + im.size[1])
        if xa >= xb or ya >= yb:
            continue
        sub = a[ya - y0:yb - y0, xa - x0:xb - x0]
        dst = canvas[ya:yb, xa:xb]
        al = sub[..., 3:4]
        if L.kind == "shadow":
            dst *= 1 - al * SHADOW_OPACITY
        elif L.kind == "glow":
            t = np.array(L.tint[:3] if L.tint else (1, 1, 1), np.float32)
            ta = L.tint[3] if L.tint and len(L.tint) > 3 else 1.0
            glowbuf[ya:yb, xa:xb] += sub[..., :3] * al * t * ta
        else:
            col = sub[..., :3]
            if L.tint is not None:
                t = np.array(L.tint[:3], np.float32)
                ta = L.tint[3] if len(L.tint) > 3 else 1.0
                if L.overlay:
                    ov = np.where(col < 0.5, 2 * col * t, 1 - 2 * (1 - col) * (1 - t))
                    col = col + (ov - col) * ta
                else:
                    col = col * t
                    al = al * ta
            dst[:] = dst * (1 - al) + col * al


def finish(canvas, glowbuf):
    return Image.fromarray((np.clip(canvas + glowbuf, 0, 1) * 255).astype(np.uint8), "RGB")


def sheet_frame(path_stem, w, h, ll, lpf, idx, files=None):
    per = ll * lpf
    fi = idx // per
    r = (idx % per) // ll
    c = idx % ll
    fn = files[fi] if files else "%s-%d.png" % (path_stem, fi + 1)
    return Image.open(fn).convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))


def luameta(path):
    t = open(path).read()
    g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", t).group(1))
    sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", t)
    return g("width"), g("height"), g("line_length"), g("lines_per_file"), (float(sh.group(1)) / 32, float(sh.group(2)) / 32)


# ── vanilla ────────────────────────────────────────────────────────────────
def _c(t):
    return tuple(v / 255.0 for v in t)


def lerp(a, b, k):
    return tuple(a[i] + k * (b[i] - a[i]) for i in range(4))


SMALL_WRIG = dict(scale=0.6, mask=_c(lerp(lerp((103, 151, 11, 255), (255, 200, 0, 255), 0.1), (1, 1, 1, 2), 0.2)),
                  body=_c(lerp(lerp((125, 124, 111, 255), (255, 0, 0, 255), 0.1), (127, 127, 127, 255), 0.2)))
MED_WRIG = dict(scale=0.8, mask=_c(lerp((250, 118, 0, 255), (1, 1, 1, 2), 0.3)), body=_c((115, 122, 114, 255)))


def wriggler(d, f, kind, anim="run", frames=21):
    idx = d * frames + f
    s = 0.5 * 1.2 * kind["scale"]
    out = []
    for suf, k in (("-shadow", "shadow"), ("", "normal"), ("-tint", "normal")):
        w, h, ll, lpf, sh = luameta(WRIG + "wriggler-%s%s.lua" % (anim, suf))
        im = sheet_frame(WRIG + "wriggler-%s%s" % (anim, suf), w, h, ll, lpf, idx)
        tint = None if k == "shadow" else (kind["body"] if suf == "" else kind["mask"])
        out.append(Layer(im, s, sh, k, tint, overlay=True))
    return out


def small_biter(d, f=0):
    scale = 0.5
    idx = d * 16 + f
    out = []
    for suf, k, tint, ov in (("-shadow", "shadow", None, False), ("", "normal", None, False),
                             ("-mask1", "normal", (0.60, 0.58, 0.51, 1), False), ("-mask2", "normal", (0.62, 0.55, 0.2, 0.7), True)):
        w, h, ll, lpf, sh = luameta(BITER + "biter-run%s.lua" % suf)
        im = sheet_frame(BITER + "biter-run%s" % suf, w, h, ll, lpf, idx)
        out.append(Layer(im, scale * 0.5, (sh[0] * scale, sh[1] * scale), k, tint, ov))
    return out


# ── the old skitterer (graphics/gleba/skitter) ─────────────────────────────
def old_meta():
    t = open(os.path.join(MOD, "prototypes", "gleba_sprites.lua")).read()
    out = {}
    for m in re.finditer(r"(skitter_\w+) = \{ filenames = \{ \"([^\"]+)\" \}, width = (\d+), height = (\d+), line_length = (\d+), lines_per_file = (\d+), "
                         r"direction_count = (\d+), frame_count = (\d+), shift = \{ ([-\d.]+), ([-\d.]+) \}, scale = ([\d.]+)", t):
        k = m.group(1)
        out[k] = dict(file=m.group(2), w=int(m.group(3)), h=int(m.group(4)), ll=int(m.group(5)), lpf=int(m.group(6)),
                      frames=int(m.group(8)), shift=(float(m.group(9)), float(m.group(10))), scale=float(m.group(11)))
    return out


def old_skitter(d, f=0, anim="run", mad=False):
    M = old_meta()
    out = []
    for suf, k in (("_shadow", "shadow"), ("", "normal"), ("_glow", "glow")):
        m = M.get("skitter_%s%s" % (anim, suf))
        if not m:
            continue
        idx = d * m["frames"] + f
        im = sheet_frame(None, m["w"], m["h"], m["ll"], m["lpf"], idx,
                         files=[os.path.join(MOD, "graphics", "gleba", "skitter", m["file"])])
        tint = ((1.0, 0.55, 0.85) if mad else (1.0, 0.35, 0.72)) if k == "glow" else None
        out.append(Layer(im, m["scale"], m["shift"], k, tint))
    return out


def lineup(cells, zoom, tile="lowland-olive-blubber.png", dusk=0.0, spacing=2.2, label_h=0):
    """cells: list of layer lists, drawn left to right, spacing tiles apart."""
    ppt = 32 * zoom
    W = int(ppt * spacing * (len(cells) + 0.4))
    H = int(ppt * 2.6)
    cv = ground(W, H, zoom, tile, 0.0)
    gb = np.zeros_like(cv)
    for i, layers in enumerate(cells):
        cx = ppt * spacing * (i + 0.7)
        draw(cv, gb, layers, cx, H * 0.62, zoom)
    if dusk:      # the scene darkens and cools; glow layers stay at full strength
        cv *= (1 - 0.75 * dusk) * np.array([0.8, 0.85, 1.05])
    return finish(cv, gb)


def stack(rows, out):
    W = max(r.size[0] for r in rows)
    H = sum(r.size[1] for r in rows)
    sh = Image.new("RGB", (W, H), (20, 20, 20))
    y = 0
    for r in rows:
        sh.paste(r, (0, y))
        y += r.size[1]
    sh.save(out)
    print(out, sh.size)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "old":
        out = sys.argv[2]
        zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 2
        rows = []
        for d in (2, 4, 6, 10):
            rows.append(lineup([old_skitter(d), old_skitter(d, mad=True), wriggler(d, 0, SMALL_WRIG), wriggler(d, 0, MED_WRIG), small_biter(d)], zoom))
        stack(rows, out)
    elif cmd == "review":
        # new calm | new mad | old | small wriggler | medium wriggler | small biter
        import post_hd as P
        raw, out = sys.argv[2], sys.argv[3]
        dirs = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "3,10").split(",")]
        zoom = float(sys.argv[5]) if len(sys.argv) > 5 else 4
        tile = os.environ.get("TILE", "lowland-olive-blubber.png")
        rows = []
        for dusk in (0.0, 0.8):
            for d in dirs:
                cells = [P.layers(raw, "run", d, 0, glow_tint=CALM_GLOW), P.layers(raw, "run", d, 0, glow_tint=MAD_GLOW),
                         old_skitter(d), wriggler(d, 0, SMALL_WRIG), wriggler(d, 0, MED_WRIG), small_biter(d)]
                rows.append(lineup(cells, zoom, tile, dusk))
            if dusk == 0.0:
                rows.append(rows[0].convert("L").convert("RGB"))
        stack(rows, out)
    elif cmd == "raw":
        import post_hd as P
        raw, out, keys = sys.argv[2], sys.argv[3], sys.argv[4]
        zoom = float(sys.argv[5]) if len(sys.argv) > 5 else 2
        gk = sys.argv[6] if len(sys.argv) > 6 else "glow"
        dusk = float(os.environ.get("DUSK", "0"))
        tile = os.environ.get("TILE", "lowland-olive-blubber.png")
        rows = []
        for k in keys.split(","):
            anim, d, f = k.split(":")
            d, f = int(d), int(f)
            new = P.layers(raw, anim, d, f, glow_key=gk)
            old_anim = "corpse" if anim == "death" else anim
            rows.append(lineup([new, old_skitter(d, 0, old_anim if old_anim in ("run", "attack", "corpse") else "run"),
                                wriggler(d, 0, SMALL_WRIG), wriggler(d, 0, MED_WRIG), small_biter(d)], zoom, tile, dusk))
        stack(rows, out)
