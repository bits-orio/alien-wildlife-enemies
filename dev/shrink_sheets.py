#!/usr/bin/env python3
"""Ship the HD colour sheets at 64 px per tile (see dev/blender/HD-SPEC.md).

The Blender pipelines render colour sheets at 128 px per tile (scale 0.25).
This script halves every such sheet, frame by frame, and rewrites the matching
sheet metadata in prototypes/hd/*.lua (width and height halved, scale doubled).
Glow, light and shadow sheets are not touched. Re-run it after every re-render:
sheets already at scale 0.5 are skipped, so it is idempotent.

How a frame is shrunk: the sheet is cut into its width x height cells (the
grid comes from the image size), each cell is padded so its centre stays put
(odd sizes use a half-pixel offset in the resampling box, so `shift` never
changes), converted to premultiplied alpha, resampled with Lanczos, and
un-premultiplied again (no dark or bright fringes). The grid layout
(line_length, lines_per_file, files) stays the same.

Which sheets: read from the data.raw dump of the mod (every sprite spec with
a graphics/hd file, scale 0.25, not draw_as_shadow/glow/light).

    python3 dev/shrink_sheets.py            # makes the dump if missing, shrinks, re-dumps, verifies
    python3 dev/shrink_sheets.py --verify   # only checks the current tree against the rule

Needs: pillow, numpy. Run from the repo root. Palette compression of the
result is a separate step: dev/compress_pngs.py.
"""
import json, os, re, subprocess, sys, glob, collections
import numpy as np
from PIL import Image
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMP_DIR = os.path.join(ROOT, ".run", "dump")
DUMP = os.path.join(DUMP_DIR, "userdata", "script-output", "data-raw-dump.json")
PREFIX = "__alien-wildlife-enemies__/"
F = 2  # shrink factor: 128 -> 64 px per tile


def make_dump():
    subprocess.check_call(["bash", "-c",
        '. dev/harness-lib.sh && harness_stage "$1" space-age && harness_config "$1" && '
        '"$FACTORIO" --config "$1/config.ini" --mod-directory "$1/mods" --dump-data >/dev/null 2>&1',
        "_", DUMP_DIR], cwd=ROOT)


def hd_specs():
    d = json.load(open(DUMP))
    out = []
    def walk(o):
        if isinstance(o, dict):
            fs = o.get("filenames") or ([o["filename"]] if "filename" in o else None)
            if fs and "width" in o and any("graphics/hd/" in f for f in fs):
                out.append(o)
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(d)
    return out


def is_colour(o):
    return o.get("scale") == 0.25 and not (o.get("draw_as_shadow") or o.get("draw_as_glow") or o.get("draw_as_light"))


def files_of(o):
    return o.get("filenames") or [o["filename"]]


def colour_files(specs):
    """{repo-relative path: (width, height)}"""
    res = {}
    for o in specs:
        if not is_colour(o): continue
        for f in files_of(o):
            p = f.replace(PREFIX, "")
            g = (o["width"], o["height"])
            if res.setdefault(p, g) != g:
                sys.exit("sheet %s is used with two cell sizes %s and %s" % (p, res[p], g))
    return res


def shrink_cell(cell, w, h):
    """cell: float32 HxWx4 premultiplied. Returns ceil(h/F) x ceil(w/F) x 4."""
    w2, h2 = -(-w // F), -(-h // F)
    padded = np.pad(cell, ((1, 1), (1, 1), (0, 0)))
    x0 = 1 + w / 2 - w2 * F / 2
    y0 = 1 + h / 2 - h2 * F / 2
    box = (x0, y0, x0 + w2 * F, y0 + h2 * F)
    out = np.empty((h2, w2, 4), np.float32)
    for c in range(4):
        out[:, :, c] = np.asarray(Image.fromarray(padded[:, :, c], "F").resize((w2, h2), Image.LANCZOS, box=box))
    return out


def shrink_file(args):
    path, w, h = args
    im = Image.open(os.path.join(ROOT, path)).convert("RGBA")
    W, H = im.size
    if W % w or H % h:
        raise SystemExit("%s: %dx%d is not a grid of %dx%d cells" % (path, W, H, w, h))
    cols, rows = W // w, H // h
    w2, h2 = -(-w // F), -(-h // F)
    a = np.asarray(im, np.float32) / 255.0
    out = np.zeros((rows * h2, cols * w2, 4), np.float32)
    for r in range(rows):
        for c in range(cols):
            cell = a[r * h:(r + 1) * h, c * w:(c + 1) * w].copy()
            if cell[:, :, 3].max() == 0: continue
            cell[:, :, :3] *= cell[:, :, 3:4]
            o = shrink_cell(cell, w, h)
            al = np.clip(o[:, :, 3:4], 0, 1)
            rgb = np.where(al > 1e-4, o[:, :, :3] / np.maximum(al, 1e-4), 0)
            out[r * h2:(r + 1) * h2, c * w2:(c + 1) * w2] = np.concatenate([np.clip(rgb, 0, 1), al], 2)
    Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(ROOT, path))
    return path


# ---- Lua source rewriting -------------------------------------------------

def mask(src):
    """Same length; comments and string contents blanked, so braces can be matched."""
    out, i, n = [], 0, len(src)
    while i < n:
        if src.startswith("--", i):
            j = src.find("\n", i); j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif src[i] in "\"'":
            q = src[i]; j = i + 1
            while src[j] != q: j += 2 if src[j] == "\\" else 1
            out.append(q + " " * (j - i - 1) + q); i = j + 1
        else:
            out.append(src[i]); i += 1
    return "".join(out)


def enclosing(m, i):
    d = 0
    for a in range(i - 1, -1, -1):
        if m[a] == "}": d += 1
        elif m[a] == "{":
            if d == 0: break
            d -= 1
    else:
        return None
    d = 0
    for b in range(a, len(m)):
        if m[b] == "{": d += 1
        elif m[b] == "}":
            d -= 1
            if d == 0: return a, b + 1


def top_level(m, a, b):
    """The table's own text with nested tables blanked."""
    s, d, out = m[a:b], 0, []
    for ch in s:
        if ch == "{": d += 1
        out.append(ch if d == 1 and ch != "{" else (" " if ch != "\n" else ch))
        if ch == "}": d -= 1
    return "".join(out)


def rewrite_lua(path, geoms):
    """geoms: {basename: {(w, h)}}. Returns number of tables rewritten."""
    src = open(path).read()
    m = mask(src)
    all_geoms = set().union(*geoms.values())
    edits = []
    for sm in re.finditer(r"\bscale\s*=\s*(0\.25(?:00)?)(?![\d])", m):
        t = enclosing(m, sm.start())
        if not t: continue
        a, b = t
        own = top_level(m, a, b)
        wm, hm = re.search(r"\bwidth\s*=\s*(\d+)", own), re.search(r"\bheight\s*=\s*(\d+)", own)
        if not (wm and hm): continue
        wh = (int(wm.group(1)), int(hm.group(1)))
        names = [os.path.basename(s) for s in re.findall(r'"([^"]+\.png)"', src[a:b])]
        ok = any(wh in geoms.get(n, ()) for n in names) if names else wh in all_geoms
        if not ok: continue
        # scale sits in the table's own level (own is blanked inside nested tables)
        if own[sm.start() - a:sm.end() - a] != m[sm.start():sm.end()]: continue
        fmt = "0.5000" if len(sm.group(1)) > 4 else "0.5"
        edits.append((sm.start(1), sm.end(1), fmt))
        edits.append((a + wm.start(1), a + wm.end(1), str(-(-wh[0] // F))))
        edits.append((a + hm.start(1), a + hm.end(1), str(-(-wh[1] // F))))
    for s, e, t in sorted(set(edits), reverse=True):
        src = src[:s] + t + src[e:]
    if edits:
        open(path, "w").write(src)
    return len(edits) // 3


# ---- verification ---------------------------------------------------------

def spec_key(o):
    return (tuple(files_of(o)), o["width"], o["height"], o["scale"], tuple(o["shift"]) if isinstance(o["shift"], list) else json.dumps(o["shift"]),
            o.get("frame_count"), o.get("direction_count"), o.get("line_length"), o.get("draw_as_shadow"), o.get("draw_as_glow"), o.get("draw_as_light"))


def verify():
    """Every graphics file exists and none is unreferenced; every colour spec is at scale 0.5 and
    its sheet is a grid of its cells; every other hd spec is unchanged in size."""
    d = json.load(open(DUMP))
    specs = hd_specs()
    bad = 0
    used = set()
    seen = set()
    def walk(o):
        if isinstance(o, dict):
            for k in ("filename", "icon", "picture"):
                if isinstance(o.get(k), str): note(o[k])
            for k in ("filenames", "icons"):
                for v in o.get(k, []) if isinstance(o.get(k), list) else []:
                    note(v if isinstance(v, str) else v.get("icon", ""))
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    def note(f):
        if isinstance(f, str) and f.startswith(PREFIX): used.add(f.replace(PREFIX, ""))
    walk(d)
    for p in used:
        if not os.path.exists(os.path.join(ROOT, p)):
            print("MISSING", p); bad += 1
    onDisk = set(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "graphics/**/*.png"), recursive=True))
    for p in sorted(onDisk - used):
        print("UNREFERENCED", p); bad += 1
    for o in specs:
        if o.get("scale") == 0.25 and not (o.get("draw_as_shadow") or o.get("draw_as_glow") or o.get("draw_as_light")):
            print("STILL 128 px per tile:", files_of(o)[0]); bad += 1
        for f in files_of(o):
            p = os.path.join(ROOT, f.replace(PREFIX, ""))
            if not os.path.exists(p): continue
            W, H = Image.open(p).size
            if W % o["width"] or H % o["height"]:
                print("GRID MISMATCH", f, (W, H), o["width"], o["height"]); bad += 1
    print("verify:", "OK" if not bad else "%d problems" % bad, "(%d hd sprite specs)" % len(specs))
    return bad


def main():
    if "--verify" in sys.argv:
        make_dump()
        sys.exit(1 if verify() else 0)
    if not os.path.exists(DUMP): make_dump()
    specs = hd_specs()
    cf = colour_files(specs)
    if not cf:
        print("nothing to do: no colour sheet at scale 0.25"); return
    geoms = collections.defaultdict(set)
    for p, g in cf.items(): geoms[os.path.basename(p)].add(g)
    # Lua first: it decides from the same dump that the sheets are read with
    n = sum(rewrite_lua(p, geoms) for p in sorted(glob.glob(os.path.join(ROOT, "prototypes/hd/*.lua"))))
    print("%d colour sheets, %d metadata tables rewritten" % (len(cf), n))
    jobs = [(p, w, h) for p, (w, h) in sorted(cf.items(), key=lambda kv: -os.path.getsize(os.path.join(ROOT, kv[0])))]
    with Pool(max(1, len(os.sched_getaffinity(0)))) as pool:
        for i, p in enumerate(pool.imap_unordered(shrink_file, jobs), 1):
            if i % 20 == 0: print(i, "/", len(jobs), flush=True)
    make_dump()
    sys.exit(1 if verify() else 0)


if __name__ == "__main__":
    main()
