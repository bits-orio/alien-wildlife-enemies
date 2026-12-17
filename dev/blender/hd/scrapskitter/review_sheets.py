"""Review images for the Scrap Skitter (HD-SPEC "Review checkpoint").

    python3 review_sheets.py <raw_dir> <stills_dir> <out_dir>

<out_dir>/scrapskitter-review.png: the Blender stills (calm and mad at the
Factorio camera, three-quarter close-ups).
<out_dir>/scrapskitter-vs-vanilla.png: game frames at true sheet density
(128 px per tile = zoom 4) and at zoom 2: new calm (colour + shadow + calm
glow), new mad (mad glow), the old skitter as the game drew it, a vanilla
small and medium biter facing the same way, and vanilla Fulgoran scrap and
ruins, all on Fulgora-coloured ground."""
import os, sys, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import sk_cpost as cpost
import lineup

MOD = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
SA = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/")
FLOOR = (44, 36, 38)
PPT = 128
OLD_SIZE = 1.35


def font(sz):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, sz)
    return ImageFont.load_default()


def on_floor(im):
    bg = Image.new("RGBA", im.size, (*FLOOR, 255))
    bg.alpha_composite(im.convert("RGBA"))
    return bg


def old_sheet():
    txt = open(os.path.join(MOD, "prototypes", "fulgora_sprites.lua")).read()
    blk = txt[txt.index("skitter_run = {"):txt.index("wraith_attack = {")]
    out = {}
    for k in ("color", "glowcalm", "glow", "shadow"):
        m = re.search(r"\b%s = \{(.*?)files = \{ \"(.*?)\" \}" % k, blk, re.S)
        b = m.group(1)
        g = lambda n: float(re.search(n + r" = ([-\d.]+)", b).group(1))
        sh = re.search(r"shift = \{ ([-\d.]+), ([-\d.]+) \}", b)
        out[k] = dict(w=int(g("width")), h=int(g("height")), scale=g("scale"), ll=int(g("line_length")),
                      sx=float(sh.group(1)), sy=float(sh.group(2)), file=m.group(2))
    return out


def old_frame(d, f, glow_key, ppt=PPT):
    """The old skitter as the game drew it (stretched sheets, SIZE 1.35)."""
    sh = old_sheet()
    W = H = int(2.4 * ppt)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox, oy = W / 2, H * 0.55

    def layer(k):
        e = sh[k]
        im = Image.open(os.path.join(MOD, "graphics", "fulgora", e["file"])).convert("RGBA")
        fr = im.crop((f * e["w"], d * e["h"], (f + 1) * e["w"], (d + 1) * e["h"]))
        k_px = e["scale"] * OLD_SIZE * ppt / 32.0
        fr = fr.resize((max(1, round(e["w"] * k_px)), max(1, round(e["h"] * k_px))), Image.LANCZOS)
        cx = ox + e["sx"] * OLD_SIZE * ppt - fr.size[0] / 2
        cy = oy + e["sy"] * OLD_SIZE * ppt - fr.size[1] / 2
        return fr, (int(cx), int(cy))
    fr, p = layer("shadow")
    a = np.asarray(fr).astype(np.float32)
    a[..., 3] *= 0.6
    canvas.alpha_composite(Image.fromarray(a.astype(np.uint8), "RGBA"), p)
    fr, p = layer("color")
    canvas.alpha_composite(fr, p)
    out = on_floor(canvas)
    fr, p = layer(glow_key)
    big = Image.new("RGBA", out.size, (0, 0, 0, 0))
    big.paste(fr, p)
    return cpost.add_glow(out, big).convert("RGBA")


def new_frame(raw, d, glow_key):
    return cpost.composite(raw, "run", d, 0, PPT, glow_key=glow_key, bg=FLOOR).convert("RGBA")


def vanilla_props(ppt=PPT):
    """A few vanilla scrap piles and a small ruin (sheets at 64 px per tile)."""
    k = ppt / 64.0
    sc = Image.open(SA + "entity/scrap/scrap.png").convert("RGBA")
    cells = [sc.crop((c * 128, r * 128, c * 128 + 128, r * 128 + 128)) for r, c in ((0, 0), (0, 3), (1, 1), (2, 6))]
    ru = Image.open(SA + "decorative/fulgoran-ruin/fulgoran-ruin-small.png").convert("RGBA")
    ruin = ru.crop((0, 0, 192, 192))
    ims = [c.resize((int(128 * k), int(128 * k)), Image.LANCZOS) for c in cells]
    ims.append(ruin.resize((int(192 * k), int(192 * k)), Image.LANCZOS))
    return [on_floor(i) for i in ims]


def labelled(im, text, fsz=22):
    pad = fsz + 12
    out = Image.new("RGBA", (im.size[0], im.size[1] + pad), (*FLOOR, 255))
    out.paste(im, (0, pad))
    ImageDraw.Draw(out).text((8, 4), text, fill=(230, 225, 220), font=font(fsz))
    return out


def row(cells, gap=8):
    W = sum(c.size[0] for c in cells) + gap * (len(cells) - 1)
    H = max(c.size[1] for c in cells)
    out = Image.new("RGBA", (W, H), (*FLOOR, 255))
    x = 0
    for c in cells:
        out.paste(c, (x, (H - c.size[1]) // 2))
        x += c.size[0] + gap
    return out


def stack(rows, gap=10, bg=FLOOR):
    W = max(r.size[0] for r in rows)
    H = sum(r.size[1] for r in rows) + gap * (len(rows) - 1)
    out = Image.new("RGBA", (W, H), (*bg, 255))
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.size[1] + gap
    return out


def fit(im, w, h):
    """Crop or pad around the centre to w x h."""
    out = Image.new("RGBA", (w, h), (*FLOOR, 255))
    out.paste(im, ((w - im.size[0]) // 2, (h - im.size[1]) // 2))
    return out


def main():
    raw, stills, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out_dir, exist_ok=True)
    # ── vs vanilla ──
    rows = []
    for d in (2, 6, 10, 14):
        cells = [new_frame(raw, d, "glowcalm"), new_frame(raw, d, "glow"), old_frame(d, 0, "glowcalm"),
                 lineup.tile_bg(lineup.biter(d, 0, lineup.SMALL, PPT)), lineup.tile_bg(lineup.biter(d, 0, lineup.MEDIUM, PPT))]
        cw = max(c.size[0] for c in cells[:3])
        ch = max(c.size[1] for c in cells[:3])
        cells = [fit(c, cw, ch) for c in cells[:3]] + cells[3:]
        names = ["NEW calm", "NEW mad", "OLD (as in game)", "vanilla small biter", "vanilla medium biter"]
        rows.append(row([labelled(c, "%s  dir %d" % (n, d) if i == 0 else n) for i, (c, n) in enumerate(zip(cells, names))]))
    props = vanilla_props()
    rows.append(row([labelled(props[0], "vanilla scrap")] + props[1:4] + [labelled(props[4], "vanilla ruin")]))
    top = labelled(stack(rows), "Scrap Skitter HD, true sheet density 128 px per tile (= zoom 4), Fulgora ground, vanilla light", 26)
    # zoom 2 strip: what the game shows at zoom 2
    z2 = []
    for d in (2, 6, 10, 14):
        c = new_frame(raw, d, "glowcalm")
        c = c.resize((c.size[0] // 2, c.size[1] // 2), Image.LANCZOS)
        z2.append(c)
    sb = lineup.tile_bg(lineup.biter(6, 0, lineup.SMALL, 64))
    z2.append(sb)
    z2.append(on_floor(old_frame(6, 0, "glowcalm", 64)))
    z2row = labelled(row(z2), "zoom 2 (64 px per tile): new calm, four directions; vanilla small biter; old skitter", 22)
    sheet = stack([top, z2row], 24)
    sheet.convert("RGB").save(os.path.join(out_dir, "scrapskitter-vs-vanilla.png"), optimize=True)
    # ── review (Blender stills) ──
    fac = Image.open(os.path.join(stills, "rv_factorio.png")).convert("RGBA")
    o1 = Image.open(os.path.join(stills, "rv_orbit.png")).convert("RGBA")
    o2 = Image.open(os.path.join(stills, "rv_orbit_mad.png")).convert("RGBA")
    k = (fac.size[0]) / (o1.size[0] + o2.size[0] + 10)
    o1 = o1.resize((int(o1.size[0] * k), int(o1.size[1] * k)), Image.LANCZOS)
    o2 = o2.resize((int(o2.size[0] * k), int(o2.size[1] * k)), Image.LANCZOS)
    rv = stack([labelled(fac, "Factorio camera (45 deg orthographic, vanilla-matched light): calm (left), mad (right, sparks on)", 24),
                labelled(row([o1, o2], 10), "Three-quarter close-ups: calm, mad", 24)], 16)
    rv.convert("RGB").save(os.path.join(out_dir, "scrapskitter-review.png"), optimize=True)
    print("wrote", out_dir)


if __name__ == "__main__":
    main()
