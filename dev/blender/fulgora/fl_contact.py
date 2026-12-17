"""Contact sheet of raw renders, stretched to the final oblique look.
    python3 fl_contact.py <out.png> <cols> <zoom> <png> [png ...]
Backgrounds: a dark cave-floor grey so glows and dark plates both read."""
import sys
from PIL import Image

out, cols, zoom = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
files = sys.argv[4:]
ims = []
for f in files:
    im = Image.open(f).convert("RGBA")
    w, h = im.size
    # raw renders are 1.5x supersampled and squashed by cos 45
    W, H = round(w / 1.5 * zoom), round(h / 1.5 * 1.41421356 * zoom)
    ims.append(im.resize((W, H), Image.LANCZOS))
W = max(i.size[0] for i in ims)
H = max(i.size[1] for i in ims)
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGBA", (W * cols, H * rows), (58, 52, 50, 255))
for k, im in enumerate(ims):
    x, y = (k % cols) * W, (k // cols) * H
    tile = Image.new("RGBA", (W, H), (58, 52, 50, 255) if (k // cols + k) % 2 else (66, 60, 57, 255))
    tile.alpha_composite(im, ((W - im.size[0]) // 2, (H - im.size[1]) // 2))
    sheet.paste(tile, (x, y))
sheet.convert("RGB").save(out)
print(out, sheet.size)
