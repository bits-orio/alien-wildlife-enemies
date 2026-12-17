"""Vanilla comparison frames cut from the game's own sheets, scaled to a
chosen px per tile the way the game draws them: the behemoth biter (run,
mask tints approximated as the engine applies them) and the big stomper
pentapod's body (head-main with its mask; its legs are separate sprites and
are left out).
    import vanilla; im, ox, oy = vanilla.behemoth(d, f, ppt)
Each returns an RGBA image (shadow at the game's opacity under the colour)
and the pixel of the unit's ground origin."""
import os, re
import numpy as np
from PIL import Image

DATA = os.path.expanduser("~/factorio-2.1/data/")
BITER = DATA + "base/graphics/entity/biter/"
STOMP = DATA + "space-age/graphics/entity/stomper/torso/"
SHADOW_OPACITY = 0.5


def _crop(path_fmt, w, h, ll, lpf, idx):
    fi = idx // (ll * lpf)
    r = (idx % (ll * lpf)) // ll
    c = idx % ll
    return Image.open(path_fmt % (fi + 1)).convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))


def _overlay(base, mask, tint):
    """Engine-style tint: mask pixels overlay-blended with the tint."""
    m = np.asarray(mask).astype(np.float32) / 255
    a = m[..., 3:4] * tint[3]
    tc = np.array(tint[:3], np.float32)
    mc = m[..., :3]
    ov = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
    out = base.copy()
    out[..., :3] = base[..., :3] * (1 - a) + ov * a
    return out


def _multiply(base, mask, tint):
    m = np.asarray(mask).astype(np.float32) / 255
    a = m[..., 3:4]
    out = base.copy()
    out[..., :3] = base[..., :3] * (1 - a) + m[..., :3] * np.array(tint[:3], np.float32) * a
    return out


def _lua(path):
    s = open(path).read()
    g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", s).group(1))
    sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", s)
    lpf = re.search(r"lines_per_file\s*=\s*(\d+)", s)
    return g("width"), g("height"), g("line_length"), int(lpf.group(1)) if lpf else 999, (float(sh.group(1)), float(sh.group(2)))


def _place(color, cshift, shadow, sshift, sheet_ppt, ppt):
    """Shadow under colour on one canvas, origin-aligned; shifts in tiles."""
    k = ppt / sheet_ppt
    color = color.resize((round(color.size[0] * k), round(color.size[1] * k)), Image.LANCZOS)
    shadow = shadow.resize((round(shadow.size[0] * k), round(shadow.size[1] * k)), Image.LANCZOS)
    sa = np.asarray(shadow).astype(np.float32)[..., 3] * SHADOW_OPACITY
    shadow = Image.fromarray(np.dstack([np.zeros_like(sa)] * 3 + [sa]).astype(np.uint8), "RGBA")
    # origin-relative boxes
    boxes = []
    for im, sh in ((shadow, sshift), (color, cshift)):
        cx, cy = sh[0] * ppt, sh[1] * ppt
        boxes.append((cx - im.size[0] / 2, cy - im.size[1] / 2, im))
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2].size[0] for b in boxes)
    y1 = max(b[1] + b[2].size[1] for b in boxes)
    out = Image.new("RGBA", (int(x1 - x0) + 2, int(y1 - y0) + 2), (0, 0, 0, 0))
    for bx, by, im in boxes:
        out.alpha_composite(im, (int(round(bx - x0)), int(round(by - y0))))
    return out, -x0, -y0


def behemoth(d, f=0, ppt=128):
    scale = 1.2
    tint1, tint2 = (0.2, 0.25, 0.2, 1), (0.45, 0.82, 0.1, 0.7)
    w, h, ll, lpf, sh = _lua(BITER + "biter-run.lua")
    idx = d * 16 + f
    base = np.asarray(_crop(BITER + "biter-run-%d.png", w, h, ll, lpf, idx)).astype(np.float32) / 255
    for mf, t, ov in (("biter-run-mask1", tint1, False), ("biter-run-mask2", tint2, True)):
        mw, mh, mll, mlpf, msh = _lua(BITER + mf + ".lua")
        msk = _crop(BITER + mf + "-%d.png", mw, mh, mll, mlpf, idx)
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dx = (msh[0] - sh[0]) * 2
        dy = (msh[1] - sh[1]) * 2
        canvas.paste(msk, (int(round(w / 2 - mw / 2 + dx)), int(round(h / 2 - mh / 2 + dy))))
        base = _overlay(base, canvas, t) if ov else _multiply(base, canvas, t)
    col = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8), "RGBA")
    sw, shh, sll, slpf, ssh = _lua(BITER + "biter-run-shadow.lua")
    shadow = _crop(BITER + "biter-run-shadow-%d.png", sw, shh, sll, slpf, idx)
    sheet_ppt = 32 / (0.5 * scale)
    return _place(col, (sh[0] / 32 * scale, sh[1] / 32 * scale), shadow, (ssh[0] / 32 * scale, ssh[1] / 32 * scale), sheet_ppt, ppt)


def stomper_body(d, ppt=128):
    """Big stomper (scale 1.6): head-main at 0.5 x 0.75 x 1.76, 64 directions."""
    st = 1.1 * 1.6
    sc = 0.5 * 0.75 * st
    body = tuple(c / 255 for c in (117, 116, 104)) + (1.0,)
    mask = tuple(c / 255 for c in (216, 0, 35)) + (0.6,)
    w, h, ll, _, sh = _lua(STOMP + "head-main.lua")
    idx = d * 4
    frame = Image.open(STOMP + "head-main.png").convert("RGBA").crop(((idx % ll) * w, (idx // ll) * h, (idx % ll) * w + w, (idx // ll) * h + h))
    base = np.asarray(frame).astype(np.float32) / 255
    base = _overlay(base, frame, body)       # tint_as_overlay on the whole body
    mw, mh, mll, _, msh = _lua(STOMP + "head-mask.lua")
    msk = Image.open(STOMP + "head-mask.png").convert("RGBA").crop(((idx % mll) * mw, (idx // mll) * mh, (idx % mll) * mw + mw, (idx // mll) * mh + mh))
    base = _overlay(base, msk, mask)
    col = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8), "RGBA")
    sw, shh, sll, _, ssh = _lua(STOMP + "head-shadow.lua")
    shadow = Image.open(STOMP + "head-shadow.png").convert("RGBA").crop(((idx % sll) * sw, (idx // sll) * shh, (idx % sll) * sw + sw, (idx // sll) * shh + shh))
    sheet_ppt = 32 / sc
    # the head rides 32 px (x scale) above its legs' hip line; shadow 22 px
    cs = ((sh[0]) / 32 * st * 0.75, (sh[1] - 32 * 0.75 * 0 - 32) / 32 * st * 0.75)
    ss = ((ssh[0]) / 32 * st * 0.75, (ssh[1] - 22) / 32 * st * 0.75)
    return _place(col, cs, shadow, ss, sheet_ppt, ppt)
