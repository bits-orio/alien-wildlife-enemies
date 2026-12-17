"""Video-memory estimate of the HD harrier sheets from rendered raw frames.
    python3 vram.py <raw_dir> [run_frames,...] [attack_frames,...]
For every rendered frame: the alpha bounding box of each layer at its sheet
density (colour 128 px/tile, glow and shadow 64), RGBA bytes. Reports
  cropped: mean bytes per frame x frames x 16 directions (the engine trims
           each frame's transparent border when it loads a sheet), and
  sheet:   the union box of the frames x frames x 16 (the sheet files as
           written, every frame padded to the largest),
for a choice of frame counts."""
import os, sys, glob, re
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hpost

raw = sys.argv[1]
RUNS = [int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "8,10,12").split(",")]
ATKS = [int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "6,5,4").split(",")]
DENS = {"color": 128, "glow": 64, "shadow": 64}
stats = {}
for anim in ("run", "attack"):
    keys = sorted({tuple(map(int, re.findall(r"_(\d+)_(\d+)\.png$", p)[0])) for p in glob.glob(os.path.join(raw, "color-%s_*.png" % anim))})
    for ps, fpx in DENS.items():
        crop, boxes = [], []
        for d, f in keys:
            if not os.path.exists(hpost.raw_path(raw, ps, anim, d, f)):
                continue
            im, ox, oy = hpost.load(raw, ps, anim, d, f, fpx)
            b = hpost.bbox(im)
            if not b:
                continue
            crop.append((b[2] - b[0]) * (b[3] - b[1]) * 4)
            boxes.append((b[0] - ox, b[1] - oy, b[2] - ox, b[3] - oy))
        if crop:
            u = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
            stats[(anim, ps)] = (sum(crop) / len(crop), (u[2] - u[0]) * (u[3] - u[1]) * 4, len(crop))
for k, (c, s, n) in sorted(stats.items()):
    print("%-7s %-7s %3d frames sampled: %.3f MB cropped per frame, %.3f MB per frame in the sheet" % (k[0], k[1], n, c / 1e6, s / 1e6))


def total(anim, nf, which):
    return sum(v[which] for (a, ps), v in stats.items() if a == anim) * nf * 16 / 1e6


for r in RUNS:
    for a in ATKS:
        print("run %2d + attack %d frames x 16 dirs: %.0f MB cropped, %.0f MB as sheets" % (
            r, a, total("run", r, 0) + total("attack", a, 0), total("run", r, 1) + total("attack", a, 1)))
