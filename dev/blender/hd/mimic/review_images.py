"""Review images for the user (HD-SPEC review checkpoint).
    python3 review_images.py <look_dir> <review_dir> <out_dir>
look_dir: a `look` job render with color, shadow, glow and glowcalm passes;
review_dir: the `review` job output (review-closeup.png, review-factorio-cam.png).
Writes <out_dir>/mimic-review.png and <out_dir>/mimic-vs-vanilla.png (+ zoom 1
and zoom 2 versions of the comparison)."""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

look, rev, out = sys.argv[1], sys.argv[2], sys.argv[3]
HERE = os.path.dirname(os.path.abspath(__file__))
LU = os.path.join(HERE, "lineup.py")
tmp = os.path.join(rev, "_parts")
os.makedirs(tmp, exist_ok=True)


def lineup(name, zoom, items, env=None):
    p = os.path.join(tmp, name)
    subprocess.run([sys.executable, LU, p, str(zoom)] + items, check=True, env=dict(os.environ, **(env or {})))
    return Image.open(p).convert("RGB")


def font(sz):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, sz)
    return ImageFont.load_default()


def label(im, text, sz=26):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.size[0], sz + 14), fill=(20, 16, 15))
    d.text((10, 6), text, fill=(235, 225, 210), font=font(sz))
    return im


def stack(ims, pad=8, bg=(20, 16, 15)):
    W = max(i.size[0] for i in ims)
    H = sum(i.size[1] for i in ims) + pad * (len(ims) - 1)
    s = Image.new("RGB", (W, H), bg)
    y = 0
    for i in ims:
        s.paste(i, (0, y))
        y += i.size[1] + pad
    return s


R = lambda dd, ff, g=None: "raw:%s,mimic_look,%s,%s%s" % (look, dd, ff, "," + g if g else "")
# 1. review sheet: game-angle frames at true sheet density (zoom 4 = 128 px per tile)
row1 = label(lineup("r1.png", 4, [R("01", "00"), R("03", "00", "glow*0.6"), R("03", "00", "glow+arcs"), R("06", "00", "glow+arcs")]),
             "Game camera, 128 px per tile:  dormant heap  |  awake, calm  |  awake, mad (arcs)  |  mad, crusher raised")
parts = [row1]
for fn, title in (("review-closeup.png", "Three-quarter close-up (Blender, Cycles)"),
                  ("review-factorio-cam.png", "Review file, Factorio camera: dormant heap | calm (rigged) | mad")):
    p = os.path.join(rev, fn)
    if os.path.exists(p):
        im = Image.open(p).convert("RGB")
        k = row1.size[0] / im.size[0]
        im = im.resize((row1.size[0], round(im.size[1] * k)), Image.LANCZOS)
        canvas = Image.new("RGB", (im.size[0], im.size[1] + 40), (20, 16, 15))
        canvas.paste(im, (0, 40))
        parts.append(label(canvas, title))
stack(parts).save(os.path.join(out, "mimic-review.png"))
# 2. against vanilla, same ground, true game scale
items = ["biter:5", "gap:0.6", "scrap:0,0", "scrap:4,0", "scrap:1,1", R("01", "00"), "gap:0.4", R("03", "00", "glow*0.6"), "gap:0.2", "old:5"]
z4 = label(lineup("v4.png", 4, items), "128 px per tile (zoom 4 in game terms): big biter | 3 vanilla scrap piles | dormant mimic | awake mimic | old mimic")
z2 = label(lineup("v2.png", 2, items), "zoom 2", 20)
z1 = label(lineup("v1.png", 1, items), "zoom 1", 16)
stack([z4, z2, z1]).save(os.path.join(out, "mimic-vs-vanilla.png"))
dusk = label(lineup("v2d.png", 2, items, {"DUSK": "1"}), "zoom 2, dusk (approximation: scene darkened, glow added)", 20)
dusk.save(os.path.join(out, "mimic-vs-vanilla-dusk.png"))
print("wrote", out)
# 3. before / after (review round 2) beside the vanilla piles, day and dusk
if len(sys.argv) > 4:
    before = sys.argv[4]
    B = lambda dd, ff, g=None: "raw:%s,mimic_look,%s,%s%s" % (before, dd, ff, "," + g if g else "")
    piles = ["scrap:0,0", "scrap:4,0", "scrap:1,1"]
    rows = []
    for z, env, tag in ((2, None, "day"), (2, {"DUSK": "1"}, "dusk")):
        rb = lineup("cb_%s.png" % tag, z, piles + [B("01", "00"), B("03", "00", "glow*0.6"), B("03", "00", "glow+arcs")], env)
        ra = lineup("ca_%s.png" % tag, z, piles + [R("01", "00"), R("03", "00", "glow*0.6"), R("03", "00", "glow+arcs")], env)
        rows += [label(rb, "BEFORE (round 1), zoom 2, %s: 3 vanilla scrap piles | dormant | calm | mad" % tag, 20),
                 label(ra, "AFTER (round 2, brighter), zoom 2, %s" % tag, 20)]
    stack(rows).save(os.path.join(out, "mimic-r2-compare.png"))
    print("wrote r2 compare")
