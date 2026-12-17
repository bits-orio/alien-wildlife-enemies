#!/usr/bin/env python3
"""Palette-compress every PNG in graphics/ (256 colours, dithering 0.8, then oxipng).

Lossy, so run it on fresh render output, after dev/shrink_sheets.py; a file
that is already a palette PNG, or that would get larger, is left alone.
Needs: pip install pillow imagequant oxipng. Run from the repo root.
"""
import glob, os, sys
import imagequant, oxipng
from PIL import Image
from multiprocessing import Pool


def one(f):
    a = os.path.getsize(f)
    im = Image.open(f)
    if im.mode == "P": return (f, a, a, "already")
    im = im.convert("RGBA"); tmp = f + ".q.png"
    for minq in (70, 0):
        try:
            out = imagequant.quantize_pil_image(im, dithering_level=0.8, max_colors=256, min_quality=minq, max_quality=95)
            break
        except RuntimeError:
            continue
    out.save(tmp); oxipng.optimize(tmp, level=2)
    b = os.path.getsize(tmp)
    if b < a: os.replace(tmp, f); return (f, a, b, "q%d" % minq)
    os.remove(tmp); return (f, a, a, "kept")


if __name__ == "__main__":
    fs = sorted(glob.glob("graphics/**/*.png", recursive=True), key=os.path.getsize, reverse=True)
    with Pool(len(os.sched_getaffinity(0))) as p: r = p.map(one, fs, chunksize=1)
    print(len(r), "files", round(sum(x[1] for x in r) / 2**20), "->", round(sum(x[2] for x in r) / 2**20), "MB")
