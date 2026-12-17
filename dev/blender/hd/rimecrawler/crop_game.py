"""crop_game.py <look.png> <ndirs> <out.png>: calm+mad cells (snow and ice rows) of a hdlook sheet."""
import sys
from PIL import Image
im = Image.open(sys.argv[1]); n = int(sys.argv[2])
H = im.size[1] // (4 * n)
rows = [im.crop((0, r * H, 612, r * H + H)) for d in range(n) for r in (4 * d, 4 * d + 2)]
out = Image.new("RGB", (612 * n, H * 2))
for i, r in enumerate(rows):
    out.paste(r, ((i // 2) * 612, (i % 2) * H))
out.crop((0, int(H * 0.25), out.size[0], int(H * 1.75))).save(sys.argv[3])
