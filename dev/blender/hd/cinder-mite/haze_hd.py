"""The mad Cinder Mite's heat haze at HD density (64 px per tile, scale 0.5),
forked from cinder/fxgen.py's haze_sheet (48 px at scale 1.4 there, about
21 px per tile). Same look: a faint warm shimmer ring with wavy heat lines
and rising ember specks, two pulses per run cycle; same frames in every
direction (16 rows, a layer of the 16-direction run animation).
    python3 haze_hd.py <mod_root>   -> graphics/hd/cinder-mite/mite-haze-6.png"""
import math, os, sys
import numpy as np
from PIL import Image, ImageFilter

MOD = sys.argv[1]
OUT = os.path.join(MOD, "graphics", "hd", "cinder-mite", "mite-haze-6.png")
DEEP = np.array([0.45, 0.035, 0.0])
EMBER = np.array([1.0, 0.26, 0.035])
HOT = np.array([1.0, 0.62, 0.16])
WHITE = np.array([1.0, 0.88, 0.55])
K = 48 * 1.4 * 2 / 48          # old pixels -> new pixels (2.8)


def heat_col(h):
    h = np.clip(h, 0, 1)[..., None]
    c = np.where(h < 0.4, DEEP + (EMBER - DEEP) * (h / 0.4),
                 np.where(h < 0.75, EMBER + (HOT - EMBER) * ((h - 0.4) / 0.35), HOT + (WHITE - HOT) * ((h - 0.75) / 0.25)))
    return np.clip(c, 0, 1) ** (1 / 2.2)


def haze_sheet(nf, seed):
    Z = int(round(48 * K))     # 134 px = 2.1 tiles at 64 px per tile
    zy, zx = np.mgrid[0:Z, 0:Z]
    zr = np.hypot(zx - Z / 2, (zy - Z / 2) * 1.2) / (Z / 2)
    za = np.arctan2(zy - Z / 2, zx - Z / 2)
    r = np.random.default_rng(seed)
    specks = r.random((14, 3))
    frames = []
    for f in range(nf):
        t = f / nf
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 2 * t)
        wav = 0.5 + 0.5 * np.sin(9 * za + 2 * math.pi * 2 * t + 6 * zr)
        ring = np.exp(-((zr - (0.55 + 0.08 * pulse)) / 0.18) ** 2) * (0.25 + 0.35 * wav)
        a = ring * (0.35 + 0.35 * pulse) + np.clip(1 - zr, 0, 1) ** 2 * 0.12 * pulse
        img = np.dstack([heat_col(np.full((Z, Z), 0.45 + 0.2 * pulse)), np.clip(a, 0, 1)])
        for x0, y0, sp in specks:
            life = (t * (1 + sp) + y0) % 1.0
            px = Z * (0.25 + 0.5 * x0) + 2 * K * math.sin(2 * math.pi * (life + x0))
            py = Z * (0.75 - 0.6 * life)
            d = np.hypot(zx - px, zy - py)
            sk = np.clip(1 - d / (1.3 * K), 0, 1) ** 1.5 * (1 - life)
            img[..., 3] = np.maximum(img[..., 3], sk)
            img[..., :3] = img[..., :3] * (1 - sk[..., None]) + heat_col(np.full((Z, Z), 0.85)) * sk[..., None]
        frames.append(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(0.6)))
    sheet = Image.new("RGBA", (Z * nf, Z * 16), (0, 0, 0, 0))
    for d in range(16):
        for f, im in enumerate(frames):
            sheet.paste(im, (f * Z, d * Z))
    sheet.save(OUT, optimize=True)
    print(OUT, sheet.size, "%.2f MB" % (sheet.size[0] * sheet.size[1] * 4 / 1e6))
    return Z


print("HAZE_SIZE", haze_sheet(6, 51))
