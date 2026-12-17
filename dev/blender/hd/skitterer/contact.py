"""16-direction contact sheet, old against new (HD-SPEC evidence), true size.

    python3 contact.py <raw_dir> <out.png> [zoom] [glowkey]

Rows: old dirs 0-7, new dirs 0-7, old dirs 8-15, new dirs 8-15 (run frame
0, colour + glow + shadow as the engine draws them, on Gleba ground).
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare as C
import post_hd as P


def main():
    raw, out = sys.argv[1], sys.argv[2]
    zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 2
    gk = sys.argv[4] if len(sys.argv) > 4 else "glow"
    tint = C.MAD_GLOW if gk == "glowmad" else C.CALM_GLOW
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
    rows = []
    for half in (range(0, 8), range(8, 16)):
        for kind in ("old", "new"):
            cells = [C.old_skitter(d) if kind == "old" else P.layers(raw, "run", d, 0, gk, tint) for d in half]
            im = C.lineup(cells, zoom, spacing=2.1)
            d = ImageDraw.Draw(im)
            t = "%s  dirs %d-%d" % ("OLD" if kind == "old" else "NEW (palette C)", half[0], half[-1])
            d.text((8, 6), t, fill=(0, 0, 0), font=font)
            d.text((6, 4), t, fill=(255, 255, 255), font=font)
            rows.append(im)
    C.stack(rows, out)


if __name__ == "__main__":
    main()
