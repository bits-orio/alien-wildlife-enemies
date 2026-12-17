import sys, math
import numpy as np
from PIL import Image
B = "/home/shobhitg/factorio-2.1/data/base/graphics/entity/"
def frames(stem, w, h, ll, lpf, nfiles, idx):
    # idx = global frame index (direction-major: dir*frame_count + f)
    fi = idx // (ll * lpf); r = (idx % (ll * lpf)) // ll; c = idx % ll
    im = Image.open(B + stem + "-%d.png" % (fi + 1)).convert("RGBA")
    return np.asarray(im.crop((c * w, r * h, c * w + w, r * h + h))).astype(np.float32) / 255
def analyse(name, col, sh, fc, shift_c, shift_s):
    cw, ch, cll, clpf = col; sw, shh, sll, slpf = sh
    gx, gy, offs, lens, soft = [], [], [], [], []
    for d in range(16):
        idx = d * fc
        c = frames(name + "-run", cw, ch, cll, clpf, 4, idx)
        s = frames(name + "-run-shadow", sw, shh, sll, slpf, 4, idx)
        a = c[..., 3]; m = a > 0.5
        lum = (0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2])
        ys, xs = np.nonzero(m)
        X = np.stack([xs - xs.mean(), ys - ys.mean(), np.ones_like(xs, dtype=float)], 1)
        coef, *_ = np.linalg.lstsq(X, lum[ys, xs], rcond=None)
        gx.append(coef[0]); gy.append(coef[1])
        # centroids in tile units relative to the unit's position (64 px/tile hr)
        ccx = xs.mean() - cw / 2 + shift_c[0] * 2; ccy = ys.max() - ch / 2 + shift_c[1] * 2   # feet ~ bottom of mask
        sa = s[..., 3]
        sy, sx = np.nonzero(sa > 0.1)
        wsum = sa[sy, sx]
        scx = (sx * wsum).sum() / wsum.sum() - sw / 2 + shift_s[0] * 2
        scy = (sy * wsum).sum() / wsum.sum() - shh / 2 + shift_s[1] * 2
        bcx = xs.mean() - cw / 2 + shift_c[0] * 2; bcy = ys.mean() - ch / 2 + shift_c[1] * 2
        offs.append((scx - bcx, scy - bcy))
        lens.append((sx.max() - sw / 2 + shift_s[0] * 2) - (xs.max() - cw / 2 + shift_c[0] * 2))
        # softness: fraction of shadow pixels with partial alpha (penumbra) and max alpha
        soft.append(((sa > 0.05) & (sa < 0.95 * sa.max())).sum() / max(1, (sa > 0.05).sum()))
        if d == 0:
            print(name, "shadow max alpha", sa.max(), "colour mask px", m.sum())
    g = np.array([np.mean(gx), np.mean(gy)])
    print(name, "mean luminance gradient per px (x right, y down):", g, "angle deg (screen, 0=right, ccw from right with y up):",
          math.degrees(math.atan2(-g[1], g[0])))
    o = np.array(offs).mean(0)
    print(name, "shadow centroid - body centroid (hr px @64/tile): ", o, " tiles:", o / 64)
    print(name, "shadow right edge beyond body right edge (px):", np.mean(lens))
    print(name, "penumbra fraction", np.mean(soft))
analyse("biter/biter", (398, 310, 8, 8), (432, 292, 8, 8), 16, (-1, -5), (8, -1))

def edges(name, col, sh, fc, shift_c, shift_s, nfile_c=4):
    cw, ch, cll, clpf = col; sw, shh, sll, slpf = sh
    out = []
    for d in range(16):
        idx = d * fc
        c = frames(name + "-run", cw, ch, cll, clpf, 4, idx)
        s = frames(name + "-run-shadow", sw, shh, sll, slpf, 4, idx)
        ys, xs = np.nonzero(c[..., 3] > 0.5)
        sy, sx = np.nonzero(s[..., 3] > 0.3)
        C = lambda v, size, sh_: v - size / 2 + sh_ * 2
        out.append((C(xs.min(), cw, shift_c[0]), C(xs.max(), cw, shift_c[0]), C(ys.min(), ch, shift_c[1]), C(ys.max(), ch, shift_c[1]),
                    C(sx.min(), sw, shift_s[0]), C(sx.max(), sw, shift_s[0]), C(sy.min(), shh, shift_s[1]), C(sy.max(), shh, shift_s[1])))
    o = np.array(out)
    print(name, "per-dir edges (px@64/tile) col L R T B | shadow L R T B")
    for d, r in enumerate(o): print(d, np.round(r).astype(int))
    print("mean", np.round(o.mean(0), 1))
edges("biter/biter", (398, 310, 8, 8), (432, 292, 8, 8), 16, (-1, -5), (8, -1))

def soft(name, sh, fc, nfile=4):
    sw, shh, sll, slpf = sh
    ws, fills = [], []
    for d in range(16):
        s = frames(name + "-run-shadow", sw, shh, sll, slpf, nfile, d * fc)[..., 3]
        gy, gx = np.gradient(s)
        g = np.hypot(gx, gy)
        band = (s > 0.2) & (s < 0.8)
        ws.append(0.6 / g[band].mean())   # px for a 0.2->0.8 transition
        core = s > 0.05
        fills.append(s[core].mean())
    print(name, "shadow 20-80%% edge width px@64/tile: %.2f   mean alpha inside: %.2f" % (np.mean(ws), np.mean(fills)))
soft("biter/biter", (432, 292, 8, 8), 16)
import re
def lua_dims(path):
    t = open(B + path).read()
    g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", t).group(1))
    sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", t)
    return (g("width"), g("height"), g("line_length"), g("lines_per_file")), (float(sh.group(1)), float(sh.group(2)))
for nm in ("spitter/spitter",):
    c, cs = lua_dims(nm + "-run.lua"); s, ss = lua_dims(nm + "-run-shadow.lua")
    import glob
    nfc = len(glob.glob(B + nm + "-run-[0-9].png"))
    print(nm, c, s, cs, ss, "files", nfc)
    globals()["frames_files"] = nfc
    analyse(nm, c, s, 16, cs, ss)
    soft(nm, s, 16, nfc)
