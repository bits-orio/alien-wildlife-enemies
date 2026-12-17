"""Mire Stalker HD: game-scale comparison against vanilla stompers and the old
stalker, and the review sheet.

    python3 compare.py vs <raw_torso_dir> <out.png> <dirs> [zoom]
    python3 compare.py review <review_dir> <out.png>

vs: per direction, one row on Gleba ground: new torso (colour + shadow +
glow, from the raw renders), old stalker torso (its sheet as the game drew
it), vanilla big and medium stomper heads (body sheet, tinted roughly as the
game does), all at the same on-screen scale (zoom 2 = 64 px per tile unless
zoom says otherwise).
"""
import os, re, sys
from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import spost

MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
SA = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/entity/stomper/")


def font(size):
    for f in ("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def overlay(base, tint):
    """tint_as_overlay, roughly: overlay blend of a flat colour over the sprite."""
    r, g, b, a = base.split()
    out = []
    for ch, t in zip((r, g, b), tint):
        out.append(ch.point(lambda v, t=t: int(2 * v * t / 255) if v < 128 else int(255 - 2 * (255 - v) * (255 - t) / 255)))
    return Image.merge("RGBA", out + [a])


def stomper_head(d, zoom_ppt, size_scale):
    """Big (1.6) or medium (1.2) stomper head, direction d of 64, scaled to the
    screen at zoom_ppt px per tile; plus its shadow. Returns (image, anchor)
    where anchor is the entity's body point in the image."""
    W, Hh = 412, 368
    head = Image.open(SA + "torso/head-main.png").convert("RGBA")
    mask = Image.open(SA + "torso/head-mask.png").convert("RGBA")
    c, r = d % 8, d // 8
    fr = head.crop((c * W, r * Hh, c * W + W, r * Hh + Hh))
    mk = mask.crop((c * W, r * Hh, c * W + W, r * Hh + Hh))
    body = (117, 116, 104) if size_scale > 1.4 else (115, 122, 114)
    fr = overlay(fr, body)
    mt = overlay(mk, (216, 0, 35) if size_scale > 1.4 else (250, 118, 0))
    mt.putalpha(mk.getchannel("A").point(lambda v: int(v * 0.4)))
    fr.alpha_composite(mt)
    sh = Image.open(SA + "torso/head-shadow.png").convert("RGBA")
    SW, SH = 510, 312
    sfr = sh.crop((c * SW, r * SH, c * SW + SW, r * SH + SH))
    a = sfr.getchannel("A") if sfr.mode == "RGBA" else sfr.convert("L")
    sfr = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a.point(lambda v: int(v * 0.6)),))
    scale = 0.5 * 0.75 * 1.1 * size_scale           # make_stomper head scale
    k = scale * zoom_ppt / 32.0                     # sheet px -> screen px
    fr = fr.resize((round(W * k), round(Hh * k)), Image.LANCZOS)
    sfr = sfr.resize((round(SW * k), round(SH * k)), Image.LANCZOS)
    # shifts (by_pixel at 32 px per tile, times 'scale/0.5' as util.sprite_load multiplies? no: shifts are absolute)
    hx, hy = 6 / 32 + 0, (-1 - 32) / 32
    sx, sy = 40 / 32, (0 - 22) / 32
    canvas = Image.new("RGBA", (max(fr.size[0], sfr.size[0]) + round(3 * zoom_ppt), max(fr.size[1], sfr.size[1]) + zoom_ppt), (0, 0, 0, 0))
    ax, ay = canvas.size[0] // 2 - zoom_ppt, canvas.size[1] // 2
    canvas.alpha_composite(sfr, (round(ax + sx * zoom_ppt - sfr.size[0] / 2), round(ay + sy * zoom_ppt - sfr.size[1] / 2)))
    canvas.alpha_composite(fr, (round(ax + hx * zoom_ppt - fr.size[0] / 2), round(ay + hy * zoom_ppt - fr.size[1] / 2)))
    return canvas


def old_torso(d, zoom_ppt):
    sheet = Image.open(os.path.join(MOD, "graphics/gleba/stalker/torso-color.png")).convert("RGBA")
    W, Hh, ll = 412, 435, 9
    c, r = d % ll, d // ll
    fr = sheet.crop((c * W, r * Hh, c * W + W, r * Hh + Hh))
    k = 0.5 * zoom_ppt / 32.0
    return fr.resize((round(W * k), round(Hh * k)), Image.LANCZOS)


def label(im, text, size=18):
    d = ImageDraw.Draw(im)
    d.text((8, 6), text, fill=(255, 255, 255, 255), font=font(size), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    return im


def row(images, names, h=None, ground=True):
    H = h or max(i.size[1] for i in images)
    W = sum(i.size[0] for i in images) + 20 * (len(images) + 1)
    out = spost.floor((W, H + (40 if H < 900 else 80))) if ground else Image.new("RGBA", (W, H + 40), (30, 30, 30, 255))
    x = 20
    for im, n in zip(images, names):
        out.alpha_composite(im, (x, (40 if H < 900 else 80) + (H - im.size[1]) // 2))
        ImageDraw.Draw(out).text((x, 8), n, fill=(255, 255, 255, 255), font=font(18 if H < 900 else 44), stroke_width=2 if H < 900 else 4, stroke_fill=(0, 0, 0, 255))
        x += im.size[0] + 20
    return out


def vs(raw, out, dirs, zoom_ppt=64, extra_rows=None):
    rows = []
    for d in dirs:
        new, _ = spost.composite(raw, d, zoom_ppt, pad=4)
        rows.append(row([new, old_torso(d, zoom_ppt), stomper_head(d, zoom_ppt, 1.6), stomper_head(d, zoom_ppt, 1.2)],
                        ["new HD stalker (dir %d)" % d, "old stalker", "vanilla big stomper", "vanilla medium stomper"]))
    for r_ in extra_rows or []:
        rows.append(r_)
    W = max(r_.size[0] for r_ in rows)
    H = sum(r_.size[1] for r_ in rows)
    sheet = Image.new("RGBA", (W, H), (20, 20, 20, 255))
    y = 0
    for r_ in rows:
        sheet.paste(r_, (0, y))
        y += r_.size[1]
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


def review(rdir, out):
    """The review sheet: calm and mad at the Factorio camera, close-ups, orbit."""
    def ld(n):
        return Image.open(os.path.join(rdir, n)).convert("RGBA")
    W = 2400
    full = ld("_review_factorio.png")
    full = full.resize((W, round(full.size[1] * W / full.size[0])), Image.LANCZOS)
    c1, c2 = ld("_review_factorio_close.png"), ld("_review_factorio_close_mad.png")
    hw = W // 2
    c1 = c1.resize((hw, round(c1.size[1] * hw / c1.size[0])), Image.LANCZOS)
    c2 = c2.resize((hw, round(c2.size[1] * hw / c2.size[0])), Image.LANCZOS)
    orb = ld("_review_orbit.png")
    orb = orb.resize((round(orb.size[0] * 1100 / orb.size[1]), 1100), Image.LANCZOS)
    H = full.size[1] + c1.size[1] + orb.size[1]
    sheet = Image.new("RGBA", (W, H), (24, 24, 24, 255))
    sheet.paste(full, (0, 0))
    sheet.paste(c1, (0, full.size[1]))
    sheet.paste(c2, (hw, full.size[1]))
    sheet.paste(orb, ((W - orb.size[0]) // 2, full.size[1] + c1.size[1]))
    d = ImageDraw.Draw(sheet)
    f = font(30)
    for (x, y, t) in ((14, 10, "Factorio camera (45 deg orthographic): calm (left) and mad (right)"),
                      (14, full.size[1] + 10, "calm, Factorio camera close-up"), (hw + 14, full.size[1] + 10, "mad, Factorio camera close-up"),
                      ((W - orb.size[0]) // 2 + 14, full.size[1] + c1.size[1] + 10, "three-quarter close-up (orbit camera)")):
        d.text((x, y), t, fill=(255, 255, 255, 255), font=f, stroke_width=3, stroke_fill=(0, 0, 0, 255))
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


def contact(raw, out, n=16, zoom_ppt=64):
    """All 16 (of 64) directions, old stalker (top of each pair) against new
    calm (middle) and new mad (bottom), at the same on-screen scale."""
    cells = []
    for k in range(n):
        d = k * 64 // n
        old = old_torso(d, zoom_ppt)
        new, _ = spost.composite(raw, d, zoom_ppt, pad=2, tint=(0.22, 0.95, 0.8), shadow_k=0.0)
        mad, _ = spost.composite(raw, d, zoom_ppt, pad=2, tint=(0.7, 1.0, 0.95), shadow_k=0.0, glow_key="glowmad")
        cells.append((d, old, new, mad))
    cw = max(max(o.size[0], a.size[0], m.size[0]) for _, o, a, m in cells) + 8
    ch = [max(c[i].size[1] for c in cells) + 8 for i in (1, 2, 3)]
    cols = 8
    rows = (n + cols - 1) // cols
    H = rows * (sum(ch) + 30)
    sheet = spost.floor((cw * cols, H))
    d_ = ImageDraw.Draw(sheet)
    for i, (d, o, a, m) in enumerate(cells):
        x = (i % cols) * cw
        y = (i // cols) * (sum(ch) + 30)
        d_.text((x + 6, y + 4), "dir %d: old / new calm / new mad" % d, fill=(255, 255, 255, 255), font=font(16), stroke_width=2, stroke_fill=(0, 0, 0, 255))
        yy = y + 30
        for im, hh in ((o, ch[0]), (a, ch[1]), (m, ch[2])):
            sheet.alpha_composite(im.convert("RGBA"), (x + (cw - im.size[0]) // 2, yy + (hh - im.size[1]) // 2))
            yy += hh
    sheet.convert("RGB").save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "vs":
        zoom = int(sys.argv[5]) if len(sys.argv) > 5 else 64
        vs(sys.argv[2], sys.argv[3], [int(x) for x in sys.argv[4].split(",")], zoom)
    elif cmd == "contact":
        contact(sys.argv[2], sys.argv[3])
    elif cmd == "review":
        review(sys.argv[2], sys.argv[3])
