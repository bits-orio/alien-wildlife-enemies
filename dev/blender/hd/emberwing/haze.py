"""The mad Emberwing's heat haze at HD density (64 px per tile, scale 0.5),
replacing the round-7 48 px sheet drawn at scale 1.4 (blocky beside the HD
body). Same look: a faint warm shimmer ring with wavy heat lines and rising
ember specks, two pulses per run cycle, wider for the 1.5x wingspan.
    python3 haze.py <mod_root> [frames]
Writes graphics/hd/emberwing/fx-haze.png (16 identical direction rows)."""
import math, os, sys
import numpy as np
from PIL import Image, ImageFilter

MOD = sys.argv[1]
NF = int(sys.argv[2]) if len(sys.argv) > 2 else 8
Z = 160                     # 2.5 tiles at 64 px per tile
DEEP = np.array([0.45, 0.035, 0.0])
EMBER = np.array([1.0, 0.26, 0.035])
HOT = np.array([1.0, 0.62, 0.16])
WHITE = np.array([1.0, 0.88, 0.55])


def heat_col(h):
    h = np.clip(h, 0, 1)[..., None]
    c = np.where(h < 0.4, DEEP + (EMBER - DEEP) * (h / 0.4),
                 np.where(h < 0.75, EMBER + (HOT - EMBER) * ((h - 0.4) / 0.35), HOT + (WHITE - HOT) * ((h - 0.75) / 0.25)))
    return np.clip(c, 0, 1) ** (1 / 2.2)


zy, zx = np.mgrid[0:Z, 0:Z].astype(np.float32)
zr = np.hypot(zx - Z / 2, (zy - Z / 2) * 1.35) / (Z / 2)
za = np.arctan2(zy - Z / 2, zx - Z / 2)
r = np.random.default_rng(52)
specks = r.random((14, 3))
frames = []
for f in range(NF):
    t = f / NF
    pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 2 * t)
    wav = 0.5 + 0.5 * np.sin(11 * za + 2 * math.pi * 2 * t + 7 * zr)
    ring = np.exp(-((zr - (0.58 + 0.07 * pulse)) / 0.2) ** 2) * (0.2 + 0.3 * wav)
    a = ring * (0.25 + 0.25 * pulse) + np.clip(1 - zr, 0, 1) ** 2 * 0.08 * pulse
    img = np.dstack([heat_col(np.full((Z, Z), 0.45 + 0.2 * pulse)), np.clip(a, 0, 1)])
    for x0, y0, sp in specks:
        life = (t * (1 + sp) + y0) % 1.0
        px = Z * (0.2 + 0.6 * x0) + 5 * math.sin(2 * math.pi * (life + x0))
        py = Z * (0.72 - 0.55 * life)
        d = np.hypot(zx - px, zy - py)
        sk = np.clip(1 - d / 2.2, 0, 1) ** 1.5 * (1 - life)
        img[..., 3] = np.maximum(img[..., 3], sk)
        img[..., :3] = img[..., :3] * (1 - sk[..., None]) + heat_col(np.full((Z, Z), 0.85)) * sk[..., None]
    frames.append(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(0.8)))
sheet = Image.new("RGBA", (Z * NF, Z * 16), (0, 0, 0, 0))
for d in range(16):
    for f, im in enumerate(frames):
        sheet.paste(im, (f * Z, d * Z))
out = os.path.join(MOD, "graphics", "hd", "emberwing", "fx-haze.png")
sheet.save(out, optimize=True)
print(out, sheet.size, "VRAM %.2f MB" % (sheet.size[0] * sheet.size[1] * 4 / 1e6))
