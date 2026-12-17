"""Bloat Fly wing texture: blowfly (Calliphoridae) venation, drawn in the
wing's normalised space (x: root 0 .. tip 1, y: leading edge 0 .. trailing
edge 1; the mesh gives the outline). Writes two images next to this file:
  wing-col.png   RGBA: vein / membrane colour, alpha = opacity
  wing-mask.png  R = vein, G = smoky membrane, B = thickness field (for the
                 interference colours: thicker towards the root and veins)
    python3 wingtex.py
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, SS = 1024, 320, 3          # final size, supersampling
rng = random.Random(5)


def bez(pts, n=60):
    """Catmull-Rom through pts -> polyline."""
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(pts[-1])
    return out


# (points, width at root, width at end) in normalised coords; widths in final px
VEINS = [
    ([(0.0, 0.012), (0.5, 0.010), (0.97, 0.014)], 9.0, 5.0),                       # costa
    ([(0.02, 0.10), (0.2, 0.07), (0.38, 0.012)], 6.0, 3.5),                        # Sc
    ([(0.02, 0.17), (0.3, 0.12), (0.56, 0.012)], 7.0, 4.0),                        # R1
    ([(0.03, 0.2), (0.26, 0.21)], 7.0, 6.0),                                       # Rs stem
    ([(0.26, 0.21), (0.55, 0.17), (0.84, 0.012)], 5.0, 3.5),                       # R2+3
    ([(0.26, 0.21), (0.6, 0.27), (0.995, 0.31)], 5.0, 3.5),                        # R4+5
    ([(0.03, 0.3), (0.35, 0.41), (0.69, 0.52), (0.75, 0.505)], 5.5, 4.0),          # M
    ([(0.75, 0.505), (0.86, 0.43), (0.985, 0.35)], 4.0, 3.0),                      # M1 bend (blowfly)
    ([(0.43, 0.25), (0.42, 0.44)], 3.5, 3.5),                                      # r-m
    ([(0.63, 0.505), (0.605, 0.72)], 3.5, 3.5),                                    # dm-cu
    ([(0.04, 0.45), (0.33, 0.62), (0.605, 0.72), (0.86, 0.95)], 5.0, 2.2),        # CuA1
    ([(0.04, 0.56), (0.2, 0.77), (0.3, 0.985)], 4.5, 2.5),                        # CuA2+A1
    ([(0.13, 0.42), (0.13, 0.6)], 3.0, 3.0),                                       # basal crossvein
]


def main():
    sw, sh = W * SS, H * SS
    vein = Image.new("L", (sw, sh), 0)
    d = ImageDraw.Draw(vein)
    for pts, w0, w1 in VEINS:
        line = bez(pts)
        n = len(line)
        for i in range(n - 1):
            t = i / (n - 1)
            w = (w0 + (w1 - w0) * t) * SS * 1.5
            (x0, y0), (x1, y1) = line[i], line[i + 1]
            d.line([(x0 * sw, y0 * sh), (x1 * sw, y1 * sh)], fill=255, width=max(1, int(w)))
            d.ellipse([x1 * sw - w / 2, y1 * sh - w / 2, x1 * sw + w / 2, y1 * sh + w / 2], fill=255)
    # root: the sclerotised hinge and the alula notch area
    d.polygon([(0, 0), (0.06 * sw, 0), (0.05 * sw, 0.6 * sh), (0, 0.7 * sh)], fill=255)
    # trailing margin: a thin fringe line (the wing rim)
    for x in range(0, sw, SS):
        u = x / sw
        d.point([(x, sh - 1), (x, sh - 2)], fill=150)
    vein = vein.filter(ImageFilter.GaussianBlur(SS * 0.6)).resize((W, H), Image.LANCZOS)
    V = np.asarray(vein).astype(np.float32) / 255.0

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    x = xx / W
    y = yy / H
    # smoky membrane: the costal cell and the base are fumose, a faint cloud
    # at the tip of R2+3, the rest clear
    smoke = np.clip(1.0 - x / 0.45, 0, 1) ** 1.5 * np.clip(1.0 - y / 0.45, 0, 1) * 0.9
    smoke += 0.35 * np.exp(-(((x - 0.8) / 0.08) ** 2 + ((y - 0.1) / 0.08) ** 2))
    smoke += 0.25 * np.clip(1.0 - x / 0.12, 0, 1)
    # microtrichia: a fine grain
    rs = np.random.RandomState(3)
    grain = rs.rand(H // 2, W // 2).astype(np.float32)
    grain = np.asarray(Image.fromarray((grain * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255
    smoke = np.clip(smoke + (grain - 0.5) * 0.12, 0, 1)
    # thickness field: thick near root/veins, thin in the cell middles
    blurV = np.asarray(vein.filter(ImageFilter.GaussianBlur(10))).astype(np.float32) / 255
    thick = np.clip(0.25 + 0.5 * (1 - x) + 1.6 * blurV + 0.15 * (grain - 0.5), 0, 1)

    vein_col = np.array([0.20, 0.13, 0.08])           # amber-brown veins
    root_col = np.array([0.10, 0.07, 0.05])
    mem_col = np.array([0.46, 0.44, 0.38])            # pale membrane
    smoke_col = np.array([0.26, 0.2, 0.15])
    c = mem_col[None, None] * (1 - smoke[..., None]) + smoke_col[None, None] * smoke[..., None]
    rootm = np.clip(1.0 - x / 0.06, 0, 1)[..., None]
    vc = vein_col[None, None] * (1 - rootm) + root_col[None, None] * rootm
    c = c * (1 - V[..., None]) + vc * V[..., None]
    alpha = np.clip(0.26 + 0.4 * smoke + 0.84 * V, 0, 1)
    col = np.dstack([c, alpha])
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8), "RGBA").save(os.path.join(HERE, "wing-col.png"))
    mask = np.dstack([V, smoke, thick])
    Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), "RGB").save(os.path.join(HERE, "wing-mask.png"))
    print("wrote wing-col.png, wing-mask.png")


if __name__ == "__main__":
    main()
