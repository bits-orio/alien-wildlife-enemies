"""(Scrap Skitter copy of hd/cinder-mite/lineup.py.)
Side-by-side check of raw creature renders against vanilla biters, at the
on-screen size the game shows them (detail pass, see DETAIL-METHOD.md).

    python3 lineup.py <raw_dir> <out.png> <anim:dir:frame,...> [zoom] [glow_key|-] [px_per_tile]

Each row: the creature frame (colour + glow + shadow, cpost.composite at
64 px/tile = zoom 2), a vanilla small biter and a medium biter (tinted with
their masks) facing the same direction. zoom 1 shrinks everything by half,
as the game does; zoom 4 enlarges for pixel peeping.
"""
import os, re, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import sk_cpost as cpost

BASE = os.path.expanduser("~/factorio-2.1/data/base/graphics/entity/biter/")
SMALL = (0.5, (0.60, 0.58, 0.51, 1), (0.88, 0.62, 0.43, 1))     # scale, tint1, tint2 (enemy-constants)
MEDIUM = (0.7, (0.78, 0.15, 0.15, 1), (0.92, 0.45, 0.42, 1))
FLOOR = (44, 36, 38)      # Fulgora ground, dark mauve-brown


def crop(stem, w, h, ll, lpf, idx):
    fi = idx // (ll * lpf)
    r = (idx % (ll * lpf)) // ll
    c = idx % ll
    return Image.open(BASE + "%s-%d.png" % (stem, fi + 1)).convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))


def biter(d, f, kind, ppt=64):
    """Vanilla biter frame with mask tints applied (approximation of the
    engine: mask1 multiplied by tint1, mask2 overlay-tinted)."""
    scale, t1, t2 = kind
    idx = d * 16 + f
    base = np.asarray(crop("biter-run", 398, 310, 8, 8, idx)).astype(np.float32) / 255
    out = base.copy()
    for mf, t, overlay in (("biter-run-mask1", t1, False), ("biter-run-mask2", t2, True)):
        lua = open(BASE + mf + ".lua").read()
        g = lambda k: int(re.search(k + r"\s*=\s*(\d+)", lua).group(1))
        w, h = g("width"), g("height")
        sh = re.search(r"by_pixel\(\s*([-\d.]+),\s*([-\d.]+)\)", lua)
        msk = crop(mf, w, h, g("line_length"), g("lines_per_file"), idx)
        # place the mask on the base frame using both shifts (px at 32/tile -> 64/tile)
        canvas = Image.new("RGBA", (398, 310), (0, 0, 0, 0))
        bx, by = -1.0, -5.0
        dx = (float(sh.group(1)) - bx) * 2
        dy = (float(sh.group(2)) - by) * 2
        canvas.paste(msk, (int(round(199 - w / 2 + dx)), int(round(155 - h / 2 + dy))))
        m = np.asarray(canvas).astype(np.float32) / 255
        a = m[..., 3:4]
        tc = np.array(t[:3], np.float32)
        if overlay:
            mc = m[..., :3]
            ov = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
            out[..., :3] = out[..., :3] * (1 - a) + ov * a
        else:
            out[..., :3] = out[..., :3] * (1 - a) + m[..., :3] * tc * a
    shadow = crop("biter-run-shadow", 432, 292, 8, 8, idx)
    img = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA")
    # shadow behind (shift 8,-1 vs -1,-5 at 32/tile)
    W, H = 520, 360
    t = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sa = np.asarray(shadow).astype(np.float32)[..., 3] * 0.55
    sh_img = Image.fromarray(np.dstack([np.zeros_like(sa)] * 3 + [sa]).astype(np.uint8), "RGBA")
    t.alpha_composite(sh_img, (int(W / 2 - 216 + 18), int(H / 2 - 146 + 8)))
    t.alpha_composite(img, (int(W / 2 - 199), int(H / 2 - 155)))
    s = scale * 0.5 * ppt / 32   # game scale (biter scale x 0.5) x zoom (ppt / 32)
    return t.resize((int(W * s), int(H * s)), Image.LANCZOS)


def tile_bg(im):
    bg = Image.new("RGBA", im.size, (*FLOOR, 255))
    bg.alpha_composite(im)
    return bg


def main():
    raw, out, keys = sys.argv[1], sys.argv[2], sys.argv[3]
    zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
    glow_key = sys.argv[5] if len(sys.argv) > 5 else "glow"
    ppt = int(sys.argv[6]) if len(sys.argv) > 6 else 64      # px per tile the frames are built at
    rows = []
    for k in keys.split(","):
        anim, d, f = k.split(":")
        d, f = int(d), int(f)
        cells = []
        if raw != "-":
            m = cpost.composite(raw, anim, d, f, ppt, glow_key=glow_key if glow_key != "-" else None, bg=FLOOR)
            cells.append(m)
        for kind in (SMALL, MEDIUM):
            cells.append(tile_bg(biter(d, 0, kind, ppt)))
        rows.append(cells)
    H = max(c.size[1] for r in rows for c in r)
    W = max(sum(c.size[0] for c in r) for r in rows)
    sheet = Image.new("RGB", (W, H * len(rows)), FLOOR)
    for ri, r in enumerate(rows):
        x = 0
        for c in r:
            sheet.paste(c.convert("RGB"), (x, ri * H + (H - c.size[1]) // 2))
            x += c.size[0]
    k = zoom / (ppt / 32.0)
    if k != 1:
        sheet = sheet.resize((int(sheet.size[0] * k), int(sheet.size[1] * k)), Image.LANCZOS if k < 1 else Image.NEAREST)
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
