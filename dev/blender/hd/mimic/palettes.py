"""Palette round images (HD-SPEC "Bright colour, never grey").
    python3 palettes.py <work_dir> <review_dir>
work_dir holds palA, palB, palC (look renders with MIM_LOOK=pal: 01 dormant,
03 awake run frame). Writes <review_dir>/mimic-palette-{A,B,C}.png (game
camera, 128 px per tile: big biter, three vanilla scrap piles, dormant,
calm, mad) and mimic-palettes.png (all three, zoom 2, with the numbers)."""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

work, rev = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
tmp = os.path.join(rev, "mimic-work", "_parts")
os.makedirs(tmp, exist_ok=True)
NAMES = {"A": "A (recommended): Fulgoran enamel - teal-green enamel casings, deep-teal chassis, oxblood rubber, gold-anodised steel, bronze legs",
         "B": "B: rust and brass - ochre-orange casings, brass chassis, oxblood rubber, bronze legs",
         "C": "C: heart violet - violet-anodised casings and chassis, deep-teal rubber, magenta-bronze legs"}


def font(sz):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, sz)
    return ImageFont.load_default()


def label(im, lines, sz):
    h = (sz + 8) * len(lines) + 8
    c = Image.new("RGB", (im.size[0], im.size[1] + h), (20, 16, 15))
    d = ImageDraw.Draw(c)
    for i, t in enumerate(lines):
        d.text((10, 6 + i * (sz + 8)), t, fill=(235, 225, 210), font=font(sz))
    c.paste(im, (0, h))
    return c


def sat(paths):
    out = subprocess.run([sys.executable, os.path.join(HERE, "sat_check.py")] + ["%s=%s" % (k, p) for k, p in paths],
                         capture_output=True, text=True, check=True).stdout
    res = {}
    for line in out.splitlines():
        for k, _ in paths:
            if line.startswith(k + " ") or line.startswith(k):
                parts = line[len(k):].split()
                if len(parts) >= 3:
                    res[k] = (float(parts[0]), parts[1])
        if line.startswith("vanilla big biter"):
            res["biter"] = line.split()[3]
    return res, out


strips = []
for P in "ABC":
    d = os.path.join(work, "pal" + P)
    R = lambda dd, g=None: "raw:%s,mimic_look,%s,00%s" % (d, dd, "," + g if g else "")
    items = ["biter:5", "gap:0.4", "scrap:0,0", "scrap:4,0", "scrap:1,1", R("01"), "gap:0.3", R("03", "glow*0.6"), "gap:0.2", R("03", "glow+arcs")]
    res, raw = sat([("dormant", os.path.join(d, "mimic_look_color_01_00.png")), ("awake", os.path.join(d, "mimic_look_color_03_00.png"))])
    print(P, raw)
    nums = "median saturation (lit): dormant %.2f, awake %.2f; near-grey share: dormant %s, awake %s" % (
        res["dormant"][0], res["awake"][0], res["dormant"][1], res["awake"][1])
    for z, fn in ((4, "mimic-palette-%s.png" % P), (2, "z2-%s.png" % P)):
        p = os.path.join(tmp, "pal-%s-z%d.png" % (P, z))
        subprocess.run([sys.executable, os.path.join(HERE, "lineup.py"), p, str(z)] + items, check=True, capture_output=True)
        im = Image.open(p).convert("RGB")
        if z == 4:
            label(im, ["Palette " + NAMES[P], "128 px per tile: big biter | 3 vanilla scrap piles | dormant | calm | mad (arcs)", nums], 22).save(
                os.path.join(rev, fn))
        else:
            strips.append(label(im, ["Palette " + NAMES[P], nums], 18))
W = max(s.size[0] for s in strips)
H = sum(s.size[1] for s in strips) + 16
sheet = Image.new("RGB", (W, H), (20, 16, 15))
y = 0
for s in strips:
    sheet.paste(s, (0, y))
    y += s.size[1] + 8
sheet.save(os.path.join(rev, "mimic-palettes.png"))
print("wrote", rev)
