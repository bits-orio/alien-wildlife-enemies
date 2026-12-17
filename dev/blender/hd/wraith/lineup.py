"""Arc Wraith beside vanilla, at true game scale, on Fulgora sand.

    python3 lineup.py <raw_dir> <out.png> [dir] [frame]

Builds the frame at 128 px per tile (the colour sheet density), then shows
it at zoom 1 (32 px per tile) and zoom 2 (64 px per tile), by day and by
night (colour layers dimmed to 0.2, glow layers at full strength, as the
engine does with draw_as_glow). Left to right: the OLD wraith (round-3
sheets), the NEW wraith calm and mad, a medium spitter, a tesla turret
firing its beam, a defender robot in the air.
"""
import os, re, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import wpost

MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
BASE = os.path.expanduser("~/factorio-2.1/data/base/graphics/entity/")
SA = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/entity/")
PX = 128
SHADOW = 0.55          # on-screen shadow darkness used for every entity


class Canvas:
    def __init__(self, w_tiles, h_tiles, night):
        g = wpost.ground((int(w_tiles * PX), int(h_tiles * PX)), night, PX)
        self.c = np.asarray(g.convert("RGB")).astype(np.float32) / 255
        self.sh = np.zeros(self.c.shape[:2], np.float32)
        self.night = night

    def _clip(self, im, x, y):
        a = np.asarray(im).astype(np.float32) / 255
        h, w = a.shape[:2]
        H, W = self.c.shape[:2]
        xs, ys, xe, ye = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if xe <= xs or ye <= ys:
            return None
        return a[ys - y:ye - y, xs - x:xe - x], (slice(ys, ye), slice(xs, xe))

    def shadow(self, im, x, y):
        r = self._clip(im, x, y)
        if r:
            a, sl = r
            self.sh[sl] = np.maximum(self.sh[sl], a[..., 3])

    def flush_shadow(self):
        self.c *= (1 - SHADOW * self.sh)[..., None]
        self.sh[:] = 0

    def over(self, im, x, y, lit=True):
        r = self._clip(im, x, y)
        if r:
            a, sl = r
            rgb = a[..., :3] * (wpost.NIGHT if (self.night and lit) else 1.0)
            al = a[..., 3:4]
            self.c[sl] = self.c[sl] * (1 - al) + rgb * al

    def add(self, im, x, y, tint=(1, 1, 1)):
        r = self._clip(im, x, y)
        if r:
            a, sl = r
            self.c[sl] += a[..., :3] * a[..., 3:4] * np.array(tint[:3], np.float32)

    def image(self):
        return Image.fromarray((np.clip(self.c, 0, 1) * 255 + 0.5).astype(np.uint8))


def sprite(im, scale):
    """Sheet frame -> canvas pixels (sheet px x scale = zoom-1 px; x4 here)."""
    k = scale * PX / 32
    if abs(k - 1) < 1e-6:
        return im
    return wpost.premul_resize(im.convert("RGBA"), (max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))))


def place(cv, im, pos, shift, mode, scale, tint=(1, 1, 1)):
    """pos: entity position (px); shift in tiles; mode over|add|shadow."""
    s = sprite(im, scale)
    x = int(round(pos[0] + shift[0] * PX - s.size[0] / 2))
    y = int(round(pos[1] + shift[1] * PX - s.size[1] / 2))
    {"over": lambda: cv.over(s, x, y), "add": lambda: cv.add(s, x, y, tint), "shadow": lambda: cv.shadow(s, x, y),
     "over_unlit": lambda: cv.over(s, x, y, False)}[mode]()


def cut(path, w, h, ll, idx, lpf=None):
    im = Image.open(path)
    r, c = idx // ll, idx % ll
    return im.convert("RGBA").crop((c * w, r * h, c * w + w, r * h + h))


def glow_from_rgb(im, floor=0.0):
    """Additive RGB sheet (no alpha) -> alpha = brightness."""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    a = np.clip((a - floor) / (1 - floor), 0, 1)
    al = a.max(axis=2)
    col = a / np.maximum(al, 1e-4)[..., None]
    return Image.fromarray((np.dstack([col, al]) * 255).astype(np.uint8), "RGBA")


# ── entities ───────────────────────────────────────────────────────────────
def old_wraith(cv, pos, d, f, mood):
    G = os.path.join(MOD, "graphics/fulgora/")
    k = 1.3
    idx = d * 16 + f
    place(cv, cut(G + "v3-wraith-run-shadow-1.png", 72, 50, 16, idx), pos, (0.5547 * k, 0.1344 * k), "shadow", 1.0 * k)
    cv.flush_shadow()
    place(cv, cut(G + "v3-wraith-run-color-1.png", 136, 220, 16, idx), pos, (0, -1.0375 * k), "over", 0.5 * k)
    gl = "v3-wraith-run-glowcalm-1.png" if mood == "calm" else "v3-wraith-run-glow-1.png"
    t = (0.72, 0.68, 0.8) if mood == "calm" else (1, 1, 1)
    place(cv, cut(G + gl, 67, 111, 16, idx), pos, (0, -1.0219 * k), "add", 1.0 * k, t)


def new_wraith(cv, raw, pos, d, f, mood):
    td = d if os.path.exists(os.path.join(raw, "wraith_tend_run_color_%02d_00.png" % d)) else (d // 2) * 2
    sh = wpost.layer(raw, "wraith_body_run", "shadow", 0, f)
    if sh:
        im, (ox, oy) = sh
        cv.shadow(wpost.to_shadow(im), int(pos[0] - ox), int(pos[1] - oy))
    cv.flush_shadow()
    for name, kind, dd in (("wraith_body_run", "color", 0), ("wraith_tend_run", "color", td)):
        l = wpost.layer(raw, name, kind, dd, f)
        if l:
            im, (ox, oy) = l
            cv.over(im, int(pos[0] - ox), int(pos[1] - oy))
    gk = "glowcalm" if mood == "calm" else "glowmad"
    for name, kind, dd, tint in (("wraith_body_run", gk, 0, (1, 1, 1)), ("wraith_tend_run", "glowtend", td, wpost.tend_tint(raw, mood))):
        l = wpost.layer(raw, name, kind, dd, f)
        if l:
            im, (ox, oy) = l
            cv.add(wpost.to_glow(im), int(pos[0] - ox), int(pos[1] - oy), tint)


def spitter(cv, pos, d):
    S = BASE + "spitter/"
    sc = 0.7 * 0.5
    idx = d * 16
    file_i = idx // (6 * 15)
    loc = idx % (6 * 15)
    base = cut(S + "spitter-run-%d.png" % (file_i + 1), 250, 220, 6, loc)
    sfile = idx // (6 * 22)
    shadow = cut(S + "spitter-run-shadow-%d.png" % (sfile + 1), 304, 176, 6, idx % (6 * 22))
    place(cv, shadow, pos, (16.5 / 32 * 0.7, 0), "shadow", sc)
    cv.flush_shadow()
    # mask tints (enemy-constants: medium spitter)
    t1, t2 = (0.7, 0.2, 0.3), (0.6, 0.5, 0.5)
    b = np.asarray(base).astype(np.float32) / 255
    for mf, t, overlay, (w, h) in (("spitter-run-mask1", t1, False, (250, 196)), ("spitter-run-mask2", t2, True, (248, 194))):
        m = cut(S + "%s-%d.png" % (mf, file_i + 1), w, h, 6, loc)
        canvas = Image.new("RGBA", (250, 220), (0, 0, 0, 0))
        canvas.paste(m, (int(125 - w / 2), int(110 - h / 2 + (-17 + 11) * 2)))
        mm = np.asarray(canvas).astype(np.float32) / 255
        a = mm[..., 3:4]
        tc = np.array(t, np.float32)
        if overlay:
            mc = mm[..., :3]
            ov = np.where(mc < 0.5, 2 * mc * tc, 1 - 2 * (1 - mc) * (1 - tc))
            b[..., :3] = b[..., :3] * (1 - a) + ov * a
        else:
            b[..., :3] = b[..., :3] * (1 - a) + mm[..., :3] * tc * a
    img = Image.fromarray((np.clip(b, 0, 1) * 255).astype(np.uint8), "RGBA")
    place(cv, img, pos, (0, -11 / 32 * 0.7), "over", sc)


def tesla(cv, pos, beam_to=None):
    T = SA + "tesla-turret/"
    place(cv, Image.open(T + "tesla-turret-base-shadow.png").convert("RGBA"), pos, (-20 / 32, 28.5 / 32), "shadow", 0.5)
    place(cv, cut(T + "tesla-turret-head-attacking-shadow.png", 138, 90, 8, 0), pos, (-5.5 / 32, 36.5 / 32), "shadow", 0.5)
    cv.flush_shadow()
    place(cv, Image.open(T + "tesla-turret-base.png").convert("RGBA"), pos, (-1 / 32, 25.5 / 32), "over", 0.5)
    place(cv, cut(T + "tesla-turret-head-attacking.png", 130, 134, 8, 0), pos, (0, -48.5 / 32), "over", 0.5)
    place(cv, glow_from_rgb(cut(T + "tesla-turret-head-attacking-emit.png", 130, 134, 8, 0)), pos, (0, -48.5 / 32), "add", 0.5)
    if beam_to is not None:
        # the beam: tesla-body segments, 1 tile each, additive
        x0, y0 = pos[0], pos[1] - 1.9 * PX
        x1, y1 = beam_to
        n = max(1, int(round(abs(x1 - x0) / PX * 2)))
        for i in range(n):
            seg = glow_from_rgb(cut(SA + "beam/tesla-body-%d.png" % (i % 6 + 1), 64, 64, 10, 0), 0.3)
            t = (i + 0.5) / n
            place(cv, seg, (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t), (0, 0), "add", 0.5)


def defender(cv, pos, d, height=1.6):
    D = BASE + "defender-robot/"
    place(cv, cut(D + "defender-robot-shadow.png", 88, 50, 16, d), pos, (25.5 / 32, 19 / 32), "shadow", 0.5)
    cv.flush_shadow()
    place(cv, cut(D + "defender-robot.png", 56, 59, 16, d), pos, (0, 0.25 / 32 - height), "over", 0.5)


def build(raw, d, f, night):
    cv = Canvas(19.0, 4.2, night)
    gy = 3.6 * PX
    old_wraith(cv, (1.6 * PX, gy), d, f, "mad")
    new_wraith(cv, raw, (4.4 * PX, gy), d, f, "calm")
    new_wraith(cv, raw, (7.2 * PX, gy), d, f, "mad")
    spitter(cv, (10.0 * PX, gy - 0.3 * PX), d)
    defender(cv, (12.6 * PX, gy), d)
    tesla(cv, (16.6 * PX, gy - 0.9 * PX), beam_to=(14.2 * PX, gy - 2.6 * PX))
    return cv.image()


def main():
    raw, out = sys.argv[1], sys.argv[2]
    d = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    f = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    rows = []
    for night in (False, True):
        im = build(raw, d, f, night)
        z2 = im.resize((im.size[0] // 2, im.size[1] // 2), Image.LANCZOS)
        z1 = im.resize((im.size[0] // 4, im.size[1] // 4), Image.LANCZOS)
        rows.append((z2, z1))
    W = rows[0][0].size[0]
    H = sum(r[0].size[1] + r[1].size[1] for r in rows)
    sheet = Image.new("RGB", (W, H), (20, 20, 20))
    y = 0
    for z2, z1 in rows:
        sheet.paste(z2, (0, y))
        y += z2.size[1]
        sheet.paste(z1, (0, y))
        y += z1.size[1]
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
