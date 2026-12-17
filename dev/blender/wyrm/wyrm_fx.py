"""Effect sprites for the Magma Wyrm (procedural, PIL + numpy).

    python3 wyrm_fx.py <mod_graphics_dir> <sheet_dir> [cracks_src.png]

Writes into <mod_graphics_dir>:
  plume-<mood>-embers.png  additive ember fountain, 64 px/tile, 32 frames
  plume-<mood>-pulse.png   additive soft glow over the body, 16 px/tile
  plume-<mood>-light.png   the same blob for the light layer, 16 px/tile
  plume-<mood>-haze.png    heat haze / smoke wisps (normal blend), 32 px/tile
  cracks.png               16-frame growth of the warning fissures, 32 px/tile
  drip.png, drip-glow.png  a magma drip on the floor (cool crust, hot core)
  bloom.png                heat bloom on the floor ahead of the head (additive)
Every animation loops seamlessly (particles live modulo the loop). A preview
strip of every animation goes to <sheet_dir>/fx-preview.png.
"""
import math, os, sys, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

dst, sheet_dir = sys.argv[1], sys.argv[2]
cracks_src = sys.argv[3] if len(sys.argv) > 3 else None
os.makedirs(dst, exist_ok=True); os.makedirs(sheet_dir, exist_ok=True)
FRAMES = 32
LINE = 8

def sheet(frames, path):
    fw, fh = frames[0].size
    rows = math.ceil(len(frames) / LINE)
    s = Image.new("RGBA", (fw * min(LINE, len(frames)), fh * rows), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        s.paste(f, ((i % LINE) * fw, (i // LINE) * fh))
    s.save(path, optimize=True)
    return s.size

def rgb_on_black(arr):
    """float HxWx3 0..1+ -> opaque RGBA (black adds nothing additively)."""
    a = np.clip(arr, 0, 1)
    out = np.zeros(a.shape[:2] + (4,), np.uint8)
    out[..., :3] = (a * 255).astype(np.uint8); out[..., 3] = 255
    return Image.fromarray(out, "RGBA")

LAVA_STOPS = [(0.0, (1.0, 0.62, 0.42)), (0.2, (1.0, 0.28, 0.12)), (0.55, (0.92, 0.1, 0.04)), (1.0, (0.4, 0.02, 0.0))]

def ember_color(t, stops=None):
    # t 0 (just born, white-yellow) -> 1 (dying, deep red)
    stops = stops or [(0.0, (1.0, 0.82, 0.45)), (0.25, (1.0, 0.55, 0.15)), (0.6, (1.0, 0.3, 0.04)), (1.0, (0.5, 0.06, 0.0))]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if t <= b:
            f = (t - a) / (b - a)
            return tuple(ca[k] + (cb[k] - ca[k]) * f for k in range(3))
    return stops[-1][1]

def embers(mood, seed):
    """An ember fountain rising from a vent at the bottom centre."""
    r = random.Random(seed)
    W, H = 96, 224                     # 1.5 x 3.5 tiles at 64 px/tile
    ex, ey = W / 2, H - 40             # the vent, in px
    n = 5 if mood == "calm" else 30   # round 7: a few more embers when mad
    parts = []
    for k in range(n):
        parts.append(dict(t0=r.uniform(0, FRAMES), life=r.uniform(0.45, 0.9) * FRAMES,
                          x0=r.uniform(-9, 9), vx=r.uniform(-0.6, 0.6) * (1.0 if mood == "calm" else 1.8),
                          vy=-r.uniform(3.5, 5.5) * (0.8 if mood == "calm" else 1.25), g=r.uniform(0.1, 0.16),
                          wob=r.uniform(0, 6.28), size=r.uniform(1.2, 2.0) * (1.0 if mood == "calm" else 1.25),
                          bright=r.uniform(0.7, 1.0)))
    frames = []
    for f in range(FRAMES):
        img = np.zeros((H, W, 3), np.float32)
        layer = Image.new("RGB", (W, H)); d = ImageDraw.Draw(layer)
        for p in parts:
            age = (f - p["t0"]) % FRAMES
            if age > p["life"]: continue
            t = age / p["life"]
            def pos(a):
                return (ex + p["x0"] + p["vx"] * a + 3 * math.sin(p["wob"] + a * 0.35),
                        ey + p["vy"] * a + 0.5 * p["g"] * a * a)
            x, y = pos(age); x1, y1 = pos(max(0, age - 1.6))
            if not (0 <= x < W and 0 <= y < H): continue
            c = ember_color(t, LAVA_STOPS if mood == "hunt" else None)   # mad: lava red
            fade = (1 - t) ** 0.7 * p["bright"]
            col = tuple(int(255 * min(1, c[k] * fade)) for k in range(3))
            if mood == "hunt" and t < 0.35:
                d.line((x1, y1, x, y), fill=tuple(int(v * 0.5) for v in col), width=1)
            rr = p["size"] * (1.1 - 0.4 * t)
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=col)
        a = np.asarray(layer, np.float32) / 255
        halo = np.asarray(layer.filter(ImageFilter.GaussianBlur(3.5)), np.float32) / 255
        img = a + halo * 1.6
        frames.append(rgb_on_black(img))
    return frames

def pulse_curve(mood):
    vals = []
    for f in range(FRAMES):
        t = f / FRAMES
        if mood == "calm":
            v = 0.5 - 0.5 * math.cos(2 * math.pi * t)          # one slow breath
            v = 0.15 + 0.85 * v ** 1.6
        else:
            v = 0.62 + 0.2 * math.sin(2 * math.pi * 3 * t) + 0.12 * math.sin(2 * math.pi * 7 * t + 1.3) \
                + 0.08 * math.sin(2 * math.pi * 11 * t + 0.4)
        vals.append(max(0.0, min(1.0, v)))
    return vals

def blob(size_px, rx, ry, color, power=1.8):
    W, H = size_px
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2 + 0.5) / rx) ** 2 + ((yy - H / 2 + 0.5) / ry) ** 2)
    v = np.clip(1 - d, 0, 1) ** power
    return v[..., None] * np.array(color, np.float32)[None, None, :]

def pulse(mood, light=False):
    W, H = 56, 48                      # 3.5 x 3 tiles at 16 px/tile
    base = blob((W, H), 24 if not light else 27, 18 if not light else 22,
                (1.0, 0.42, 0.1) if mood == "calm" else (1.0, 0.16, 0.06), 1.6 if not light else 1.2)
    frames = []
    for v in pulse_curve(mood):
        k = (0.1 if mood == "calm" else 0.2) * v if not light else v
        frames.append(rgb_on_black(base * k))
    return frames

def haze(mood, seed):
    """Heat haze: faint warm-grey wisps rising and spreading (normal blend,
    premultiplied by the engine), more and darker when hunting."""
    r = random.Random(seed)
    W, H = 56, 120                     # 1.75 x 3.75 tiles at 32 px/tile
    ex, ey = W / 2, H - 22
    n = 3 if mood == "calm" else 10   # round 7: more heat haze when mad
    puffs = [dict(t0=r.uniform(0, FRAMES), life=r.uniform(0.7, 1.0) * FRAMES, x0=r.uniform(-4, 4),
                  vx=r.uniform(-0.25, 0.25), vy=-r.uniform(1.6, 2.4), r0=r.uniform(3, 5)) for _ in range(n)]
    frames = []
    for f in range(FRAMES):
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for p in puffs:
            age = (f - p["t0"]) % FRAMES
            if age > p["life"]: continue
            t = age / p["life"]
            x, y = ex + p["x0"] + p["vx"] * age, ey + p["vy"] * age
            rad = p["r0"] * (1 + 2.2 * t)
            alpha = (0.18 if mood == "calm" else 0.32) * math.sin(math.pi * t) ** 1.2
            col = (90, 74, 66) if mood == "calm" else (52, 40, 36)
            puff = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(puff).ellipse((x - rad, y - rad, x + rad, y + rad), fill=col + (int(255 * alpha),))
            img = Image.alpha_composite(img, puff.filter(ImageFilter.GaussianBlur(rad * 0.45)))
        frames.append(img)
    return frames

def cracks(src):
    """Warning fissures growing out from the centre over 16 frames."""
    im = Image.open(src).convert("RGBA").resize((192, 192), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / (W / 2)
    frames = []
    for f in range(16):
        t = (f + 1) / 16
        reveal = np.clip((t * 1.15 - d) / 0.12, 0, 1)
        out = a.copy()
        out[..., 3] *= reveal
        # premultiply-friendly: keep colour, scale alpha; hotter as it grows
        out[..., :3] = np.clip(out[..., :3] * (0.75 + 0.5 * t), 0, 1)
        frames.append(Image.fromarray((out * 255).astype(np.uint8), "RGBA"))
    return frames

def drip(seed):
    r = random.Random(seed)
    W, H = 64, 48
    crust = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dc = ImageDraw.Draw(crust)
    hot = Image.new("RGB", (W, H)); dh = ImageDraw.Draw(hot)
    for k in range(7):
        x, y = W / 2 + r.gauss(0, 6), H / 2 + r.gauss(0, 4)
        rx, ry = r.uniform(2, 6), r.uniform(1.5, 4)
        dc.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(20, 14, 12, 220))
        if k < 4:
            dh.ellipse((x - rx * 0.5, y - ry * 0.5, x + rx * 0.5, y + ry * 0.5), fill=(200, 70, 12))
    crust = crust.filter(ImageFilter.GaussianBlur(1.2))
    hot = hot.filter(ImageFilter.GaussianBlur(2.0))
    ha = np.asarray(hot, np.float32) / 255
    ha = ha * 0.8 + np.asarray(hot.filter(ImageFilter.GaussianBlur(4)), np.float32) / 255 * 0.5
    return crust, rgb_on_black(ha)

def bloom():
    W, H = 128, 96
    # shown only while hunting: lava red (round 7)
    return rgb_on_black(blob((W, H), 62, 46, (1.0, 0.18, 0.06), 2.2) * 0.62)

out = {}
for mood, seed in (("calm", 1), ("hunt", 2)):
    out["plume-%s-embers" % mood] = embers(mood, seed)
    out["plume-%s-pulse" % mood] = pulse(mood)
    out["plume-%s-light" % mood] = pulse(mood, light=True)
    out["plume-%s-haze" % mood] = haze(mood, seed + 10)
if cracks_src:
    out["cracks"] = cracks(cracks_src)
for name, frames in out.items():
    print(name, sheet(frames, os.path.join(dst, name + ".png")), len(frames))
crust, hot = drip(5)
crust.save(os.path.join(dst, "drip.png")); hot.save(os.path.join(dst, "drip-glow.png"))
bloom().save(os.path.join(dst, "bloom.png"))

# preview: each animation's frames in a row on the ash floor colour
rows = []
for name, frames in out.items():
    fw, fh = frames[0].size
    sc = 64 / {"embers": 64, "pulse": 16, "light": 16, "haze": 32}.get(name.split("-")[-1], 32)
    row = Image.new("RGB", (int(fw * sc) * 16, int(fh * sc)), (52, 46, 43))
    for i, f in enumerate(frames[::2][:16]):
        g = f.resize((int(fw * sc), int(fh * sc)))
        if "haze" in name or "cracks" in name:
            row.paste(g, (i * int(fw * sc), 0), g)
        else:
            base = Image.new("RGB", g.size, (52, 46, 43))
            row.paste(Image.fromarray(np.clip(np.asarray(base, np.int32) + np.asarray(g.convert("RGB"), np.int32), 0, 255).astype(np.uint8)), (i * int(fw * sc), 0))
    rows.append(row)
W = max(r.size[0] for r in rows); H = sum(r.size[1] for r in rows)
pv = Image.new("RGB", (W, H), (52, 46, 43)); y = 0
for r in rows: pv.paste(r, (0, y)); y += r.size[1]
pv.save(os.path.join(sheet_dir, "fx-preview.png"))
print("preview", pv.size)
