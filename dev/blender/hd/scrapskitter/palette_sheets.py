"""Colour round (HD-SPEC "Bright colour, never grey"): palette sheets and
saturation numbers for the Scrap Skitter.

    python3 palette_sheets.py <out_dir> A:<raw_A> B:<raw_B> C:<raw_C>

Per palette: <out>/scrapskitter-palette-<X>.png: game camera at 128 px per
tile, calm and mad in two directions, a vanilla small biter and vanilla scrap,
and a raw close-up; all three side by side: <out>/scrapskitter-palettes.png.
Numbers (printed and written to <out>/scrapskitter-palette-metrics.txt):
median HSV saturation of lit, non-glow body pixels, the share of near-grey
body pixels (saturation < 0.15), the same for the vanilla small biter, and
the body-pixel size ratio against the small biter."""
import os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import sk_cpost as cpost
import lineup
from review_sheets import labelled, row, stack, fit, vanilla_props, on_floor, FLOOR

PPT = 128
DIRS = (2, 6, 10, 14)
NAMES = {"A": "A (recommended): cobalt plate, crimson nose, teal enamel chassis, violet anodised capacitor",
         "B": "B: crimson plate, cobalt nose, bronze chassis, gold anodised capacitor",
         "C": "C: teal plate, orange nose, violet enamel chassis, magenta anodised capacitor"}


def sat_stats(rgb, mask):
    px = rgb[mask].astype(np.float32) / 255.0
    mx, mn = px.max(axis=1), px.min(axis=1)
    s = np.where(mx > 1e-3, (mx - mn) / np.maximum(mx, 1e-3), 0)
    lit = mx > 0.25
    return float(np.median(s[lit])) if lit.any() else 0.0, float((s < 0.15).mean()), int(mask.sum())


def skitter_stats(raw, d):
    col, _, _ = cpost.load(raw, "color-run", d, 0, PPT)
    gl, _, _ = cpost.load(raw, "glowcalm-run", d, 0, PPT)
    c = np.asarray(col)
    g = np.asarray(gl)
    body = (c[..., 3] > 200) & (g[..., 3] < 24) & (c[..., :3].max(axis=2) > 30)
    return sat_stats(c[..., :3], body)


def biter_stats(d):
    b = np.asarray(lineup.biter(d, 0, lineup.SMALL, PPT))
    body = (b[..., 3] > 200) & (b[..., :3].max(axis=2) > 30)
    return sat_stats(b[..., :3], body)


def closeup(stills, name, h=520):
    """A Blender still from the review job (Factorio camera or orbit)."""
    im = Image.open(os.path.join(stills, name)).convert("RGBA")
    k = h / im.size[1]
    return im.resize((int(im.size[0] * k), h), Image.LANCZOS)


def text_line(txt, w, fsz=22):
    return labelled(Image.new("RGBA", (w, 2), (*FLOOR, 255)), txt, fsz)


def main():
    out = sys.argv[1]
    raws = dict(a.split(":", 1) for a in sys.argv[2:])
    stills = {k: v for k, v in raws.items() if k.startswith("rv")}
    raws = {k: v for k, v in raws.items() if not k.startswith("rv")}
    os.makedirs(out, exist_ok=True)
    lines = []
    bstats = [biter_stats(d) for d in DIRS]
    bmed = np.mean([s[0] for s in bstats])
    bgrey = np.mean([s[1] for s in bstats])
    bpx = np.mean([s[2] for s in bstats])
    lines.append("vanilla small biter: median saturation %.2f, near-grey %.0f %%, body px %d (at 128 px/tile)" % (bmed, bgrey * 100, bpx))
    props = vanilla_props()
    strip = []
    for key in ("A", "B", "C"):
        raw = raws[key]
        st = [skitter_stats(raw, d) for d in DIRS]
        med = np.mean([s[0] for s in st])
        grey = np.mean([s[1] for s in st])
        px = np.mean([s[2] for s in st])
        txt = "palette %s: median saturation %.2f (biter %.2f), near-grey %.0f %% (limit 15 %%), size %.2fx the small biter's body pixels" % (
            key, med, bmed, grey * 100, px / bpx)
        lines.append(txt)
        cells = []
        for d in (2, 10):
            cells.append(labelled(cpost.composite(raw, "run", d, 0, PPT, glow_key="glowcalm", bg=FLOOR).convert("RGBA"), "calm, dir %d" % d))
            cells.append(labelled(cpost.composite(raw, "run", d, 0, PPT, glow_key="glow", bg=FLOOR).convert("RGBA"), "mad, dir %d" % d))
        ch = max(c.size[1] for c in cells)
        cw = max(c.size[0] for c in cells)
        cells = [fit(c, cw, ch) for c in cells]
        cells.append(labelled(lineup.tile_bg(lineup.biter(2, 0, lineup.SMALL, PPT)), "vanilla small biter"))
        cells.append(labelled(row([props[0], props[1]]), "vanilla scrap"))
        top = labelled(row(cells), NAMES[key], 26)
        parts = [top]
        sd = stills.get("rv" + key)
        if sd:
            parts.append(labelled(row([closeup(sd, "rv_factorio.png"), closeup(sd, "rv_orbit.png"), closeup(sd, "rv_orbit_mad.png")]),
                                  "Blender close-ups: Factorio camera (calm, mad), three-quarter calm and mad", 22))
        parts.append(text_line(txt, top.size[0]))
        sheet = stack(parts, 12)
        sheet.convert("RGB").save(os.path.join(out, "scrapskitter-palette-%s.png" % key), optimize=True)
        strip.append(labelled(row(cells[:2]), "Palette %s%s" % (key, "  (recommended)" if key == "A" else ""), 26))
    strip.append(labelled(lineup.tile_bg(lineup.biter(2, 0, lineup.SMALL, PPT)), "vanilla small biter", 22))
    strip.append(labelled(props[0], "vanilla scrap", 22))
    r = row(strip, 24)
    allp = stack([r] + [text_line(t, r.size[0], 20) for t in lines], 6)
    allp.convert("RGB").save(os.path.join(out, "scrapskitter-palettes.png"), optimize=True)
    open(os.path.join(out, "scrapskitter-palette-metrics.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
