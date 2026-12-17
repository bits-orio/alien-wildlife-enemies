"""Review images for the user's model check (HD-SPEC "Review checkpoint").
    python3 review_sheets.py <reviewset_raw_dir> <review_dir>
<reviewset_raw_dir>: fly.py reviewset job output (fly dirs 0,2..14; attack and
corpse dir 6; colour, glow, glowcalm, shadow). <review_dir> holds the review
job's bloatfly-gamecam.png and bloatfly-closeup.png.
Writes bloatfly-review.png and bloatfly-vs-vanilla.png there."""
import os, sys
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fpost, lineup

RAW, OUT = sys.argv[1:3]
BG = (34, 36, 28)
PPT = 128
UP = 2.1 * 1.1          # on-screen height of the body above its ground point (tiles)


def text(im, xy, s):
    d = ImageDraw.Draw(im)
    d.text((xy[0] + 1, xy[1] + 1), s, fill=(0, 0, 0))
    d.text(xy, s, fill=(240, 236, 214))


def fly_cell(anim, d, f, gk, w=3.6, h=2.6, up=UP, dusk=0.0, shadow=True):
    """The new fly on Gleba ground, w x h tiles around the body; shadow,
    colour and additive glow placed by their origins (shadow only if it
    falls inside the cell)."""
    W, H = int(w * PPT), int(h * PPT)
    cell = lineup.ground_tile((W, H), PPT)
    gx, gy = W / 2, H / 2 + up * PPT          # ground point under the fly
    if shadow:
        sh, sx, sy = fpost.load(RAW, "shadow-" + anim, d, f, PPT)
        sh.putalpha(sh.getchannel("A").point(lambda v: int(v * 0.6)))
        layer = Image.new("RGBA", cell.size)
        layer.paste(sh, (int(gx - sx), int(gy - sy)))
        cell.alpha_composite(layer)
    col, ox, oy = fpost.load(RAW, "color-" + anim, d, f, PPT)
    big = Image.new("RGBA", cell.size)
    big.paste(col, (int(gx - ox), int(gy - oy)))
    cell.alpha_composite(big)
    if dusk:
        cell = Image.blend(cell, Image.new("RGBA", cell.size, (8, 10, 22, 255)), dusk)
    if gk:
        gl, lx, ly = fpost.load(RAW, gk + "-" + anim, d, f, PPT)
        g2 = Image.new("RGBA", cell.size)
        g2.paste(gl, (int(gx - lx), int(gy - ly)))
        cell = fpost.add_glow(cell, g2, 1.0 + dusk)
    return cell.convert("RGB")


def grid(rows, title, label_h=22):
    W = max(sum(c.size[0] for _, c in r) + 6 * (len(r) - 1) for r in rows)
    Hs = [max(c.size[1] for _, c in r) + label_h for r in rows]
    out = Image.new("RGB", (W, sum(Hs) + 30), BG)
    text(out, (8, 8), title)
    y = 30
    for r, H in zip(rows, Hs):
        x = 0
        for name, c in r:
            out.paste(c, (x, y + label_h))
            text(out, (x + 6, y + 5), name)
            x += c.size[0] + 6
        y += H
    return out


# ── 1. review sheet ─────────────────────────────────────────────────────────
ONLY = os.environ.get("ONLY", "")


def review_sheet():
    gc = Image.open(os.path.join(OUT, "bloatfly-gamecam.png")).convert("RGB")
    cu = Image.open(os.path.join(OUT, "bloatfly-closeup.png")).convert("RGB")
    cu = cu.resize((round(cu.size[0] * gc.size[1] / cu.size[1]), gc.size[1]), Image.LANCZOS)
    top = [("Blender, Factorio camera (45 deg ortho, vanilla sun from the W at 44 deg). Left: calm. Right: mad.", gc),
           ("Calm, three-quarter close-up (orbit camera)", cu)]
    dirs = [(("calm" if d % 4 == 0 else "mad") + " dir %d" % d, fly_cell("fly", d, 0, "glowcalm" if d % 4 == 0 else "glow", 2.6, 2.1, shadow=False))
            for d in range(0, 16, 2)]
    att = [("attack %d%s" % (f, (" wind-up", " wind-up", " spit", " recoil", " recoil")[f]), fly_cell("attack", 6, f, "glow", 2.6, 2.1, shadow=False))
           for f in range(5)]
    att.append(("corpse", fly_cell("corpse", 6, 0, "glow", 2.6, 2.1, up=0.15)))
    a = grid([top], "Bloat Fly HD: review (model and materials; production renders wait for your verdict)")
    b = grid([dirs[:4], dirs[4:]], "Sprite frames at 128 px per tile (= zoom 4), colour + glow, flying frame 0, 8 of 16 directions (shadows omitted here: they fall 3.3 tiles east)")
    c = grid([att], "Attack (mad glow): wind-up, spit, recoil; corpse on its back")
    W = max(i.size[0] for i in (a, b, c))
    sheet = Image.new("RGB", (W, a.size[1] + b.size[1] + c.size[1]), BG)
    y = 0
    for i in (a, b, c):
        sheet.paste(i, (0, y))
        y += i.size[1]
    sheet.save(os.path.join(OUT, "bloatfly-review.png"))
    print("review", sheet.size)



if ONLY != "vs":
    review_sheet()
# ── 2. vs vanilla at true game scale (128 px per tile) ──────────────────────
rows = []
for d in (6, 10):
    cells = [("new calm", fly_cell("fly", d, 0, "glowcalm", 3.0, 2.4, shadow=False)),
             ("new mad", fly_cell("fly", d, 0, "glow", 3.0, 2.4, shadow=False))]
    old = lineup.old_fly("fly", d, 0, PPT, 0.0)
    oc = lineup.ground_tile(old.size, PPT)
    oc.alpha_composite(old)
    cx = old.size[0] // 2 - int(0.6 * PPT)                 # old_fly's ground point ...
    cy = int(old.size[1] * 0.75) - int(2.28 * PPT)          # ... and its body above it
    oc = oc.crop((cx - int(1.5 * PPT), cy - int(1.2 * PPT), cx + int(1.5 * PPT), cy + int(1.2 * PPT)))
    cells.append(("old fly (shipped sheets, stretched x1.41)", oc.convert("RGB")))
    for name, im in (("vanilla small strafer (torso+head)", lineup.strafer(d, 0.9, (125, 124, 111), (103, 151, 11), 0.2, PPT)),
                     ("vanilla medium strafer (torso+head)", lineup.strafer(d, 1.2, (115, 122, 114), (250, 118, 0), 0.3, PPT)),
                     ("vanilla medium spitter", lineup.spitter(d, PPT))):
        t = lineup.ground_tile((max(im.size[0], int(2.4 * PPT)), max(im.size[1], int(2.4 * PPT))), PPT)
        t.alpha_composite(im, ((t.size[0] - im.size[0]) // 2, (t.size[1] - im.size[1]) // 2))
        cells.append((name, t.convert("RGB")))
    rows.append(cells)
v = grid(rows, "True game scale: 128 px per tile (zoom 4), same facing per row, Gleba ground, glow additive. Rows: direction 6 and 10.")
v.save(os.path.join(OUT, "bloatfly-vs-vanilla.png"))
print("vs", v.size)
