"""Review sheet: the game-camera frames (all layers composited the way the
game draws them) calm and mad, by day and night, and the three-quarter
close-ups.

    python3 review.py <raw_dir> <out.png> [dir]
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import wpost


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def label(im, text):
    d = ImageDraw.Draw(im)
    f = font(22)
    d.rectangle((0, 0, im.size[0], 34), fill=(0, 0, 0))
    d.text((10, 5), text, fill=(235, 235, 235), font=f)
    return im


def main():
    raw, out = sys.argv[1], sys.argv[2]
    d = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    tiles = []
    for mood, night, txt in (("calm", False, "calm, day"), ("mad", False, "mad, day"), ("mad", True, "mad, night")):
        im = wpost.composite(raw, "run", d, 0, mood, night, size=(3.4, 3.1), origin=(1.7, 2.9), with_shadow=False)
        im = im.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS)
        tiles.append(label(im.convert("RGB"), "Factorio camera, %s (x2 sheet px = zoom 8)" % txt))
    closes = []
    for mood in ("calm", "mad"):
        a = Image.open(os.path.join(raw, "wraith_closeup_%s.png" % mood)).convert("RGBA")
        bg = Image.new("RGBA", a.size, (96, 62, 52, 255))
        bg.alpha_composite(a)
        closes.append(label(bg.convert("RGB").resize((870, 870), Image.LANCZOS), "three-quarter close-up, %s" % mood))
    W = max(sum(t.size[0] for t in tiles), sum(c.size[0] for c in closes))
    H = tiles[0].size[1] + closes[0].size[1]
    sheet = Image.new("RGB", (W, H), (24, 22, 26))
    x = 0
    for t in tiles:
        sheet.paste(t, (x, 0))
        x += t.size[0]
    x = 0
    for c in closes:
        sheet.paste(c, (x, tiles[0].size[1]))
        x += c.size[0]
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
