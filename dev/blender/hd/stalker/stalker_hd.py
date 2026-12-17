# Mire Stalker, HD detail round: render driver.
#   blender -b -P stalker_hd.py -- <out_dir> <job> [dirs|all] [samples] [extra]
# jobs:
#   look      torso colour (+ shadow, glow) at a few directions, quick look development
#   review    the review .blend (calm + mad copies with posed legs, Factorio and
#             orbit cameras, packed) and its renders; extra = path of the .blend
#   torso     torso colour, glow and shadow passes, 64 directions
#   legs      leg segment sheets (thigh, shin, knee, foot), 32 directions
#   corpse    the collapsed carcass, 3 variations
# Raw frames: <out_dir>/<part>/<pass>_<dir>_<frame>.png plus canvas.txt (the
# family post.py format); build.py here makes the sheets.
import bpy, math, sys, os, json, random
from mathutils import Vector

sys.dont_write_bytecode = True          # never touch the family folder's __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "gleba"))   # gcommon (family helpers, read only)
import gcommon as G
import detail as D
import model as SM

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/stalker-hd"
JOB = argv[1] if len(argv) > 1 else "look"
DIRS_ARG = argv[2] if len(argv) > 2 else "all"
SAMPLES = int(argv[3]) if len(argv) > 3 else 128
EXTRA = argv[4] if len(argv) > 4 else None
FPX = 128         # colour sheet px per tile (glow and shadow are built at 64 from the same raw)
SS = 2            # raw supersampling
SCALE = 1.625     # root scale: the old stalker's 1.25, grown 1.3x (the user, review verdict)
LS = 1.3          # leg parts grow with the body

sc = G.reset(SAMPLES)
D.vanilla_rig(G)
sc.cycles.max_bounces = 8
# crisp (HD-SPEC "Crisp, not soft"): denoise with albedo + normal guides, accurate
# prefilter, a narrow pixel filter; no DOF, motion blur or glare anywhere
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.filter_width = 1.0
sc.cycles.adaptive_threshold = 0.01
sc.render.use_motion_blur = False
SM.make_materials()


# glow passes: "glow" is the calm glow sheet; "glowmad" the mad one (hotter,
# with seam cracks across the shell, blazing throats and burning rim pores)
KNOBS = {"glowmad": {"GLOW": 1.7, "RAGE": 1.0}}


def set_pass(ps):
    kind = "glow" if ps.startswith("glow") else ps
    G.set_pass(kind)
    D.apply_pass_lights(kind)
    for k, v in KNOBS.get(ps, {"GLOW": 1.0, "RAGE": 0.0}).items():
        SM.set_knob(k, v)


def dirs(n, default):
    if DIRS_ARG == "all":
        return list(range(n))
    if DIRS_ARG == "default":
        return default
    return [int(x) for x in DIRS_ARG.split(",")]


def canvas(sub, w, h, cy, cx=0.0, ps=None, rpx=None):
    """Camera framing w tiles wide, h camera-plane units tall (h / sqrt 2 on
    screen), centred cy units up and cx tiles east; canvas-<ps>.txt when a pass
    has its own framing (the shadow falls far east of the high torso)."""
    d = os.path.join(OUT, sub)
    os.makedirs(d, exist_ok=True)
    rpx = rpx or FPX * SS
    G.camera(w, h, cy, rpx, cx)
    with open(os.path.join(d, "canvas%s.txt" % ("-" + ps if ps else "")), "w") as fh:
        fh.write("%g %g %g %d %g\n" % (w, h, cy, rpx, cx))
    return d


def scaled_torso():
    root = SM.build_torso()
    root.scale = (SCALE, SCALE, SCALE)
    root.location = (0, 0, SM.HC * (1 - SCALE))     # keep the body centre at HC
    return root


def mounts(d_out):
    """Where the hips are on screen relative to the body centre (for mount_position)."""
    with open(os.path.join(d_out, "mounts.txt"), "w") as fh:
        for o in SM.LEG_O:
            u = SM.ori_to_xy(o)
            a = math.pi / 2 - 2 * math.pi * o
            R = SM.planform(a)
            hip = Vector((u.x * (R + 0.08), u.y * (R + 0.08), -0.3)) * SCALE
            # plain 45 deg orthographic projection: y and z both show x0.707
            sx, sy = hip.x, -(hip.y + hip.z) / G.SQ2
            fh.write("%g %g %g\n" % (o, sx, sy))


# ── posed legs (review file and corpse) ────────────────────────────────────
def place_leg(holder, hip, knee, foot, name):
    objs = []
    for (a, b2, me, L, nm) in ((hip, knee, SM.thigh_mesh(3.0), 3.0, "thigh"), (knee, foot, SM.shin_mesh(3.4), 3.4, "shin")):
        ob = SM.adaptive(G.obj("%s %s" % (name, nm), me, SM.M["leg"], holder))
        sd = (b2 - a).cross(Vector((0, 0, 1)))
        ob.matrix_basis = G.frame_matrix(a, b2, sd.normalized() if sd.length > 1e-3 else Vector((1, 0, 0)))
        ob.scale = (0.85 * LS, 0.85 * LS, (b2 - a).length / L)
        objs.append(ob)
    kn = bpy.data.objects.new("%s knee" % name, None)
    G.link(kn, creature=False)
    kn.parent = holder
    kn.location = knee
    kn.scale = (LS, LS, LS)
    out_dir = Vector((knee.x - hip.x, knee.y - hip.y, 0)).normalized()
    kn.rotation_euler = (0, 0, math.atan2(out_dir.x, out_dir.y) * -1)
    for mat, me in SM.knee_meshes():
        o_ = G.obj("%s knee part" % name, me, SM.M[mat], kn, subsurf=1)
        if mat == "leg":
            SM.adaptive(o_)
    ft = bpy.data.objects.new("%s foot" % name, None)
    G.link(ft, creature=False)
    ft.parent = holder
    ft.location = foot
    ft.scale = (LS, LS, LS)
    ft.rotation_euler = (0, 0, math.atan2(out_dir.x, out_dir.y) * -1)
    for mat, me in SM.foot_meshes():
        o_ = G.obj("%s foot part" % name, me, SM.M[mat], ft, subsurf=1)
        if mat == "leg":
            SM.adaptive(o_)
    return objs


def stand_legs(holder):
    """Five legs standing as in game: hips under the rim, knees high, feet
    about 5 tiles out (STALKER.foot = 5.4 in gleba.lua)."""
    for i, o in enumerate(SM.LEG_O):
        u = SM.ori_to_xy(o)
        a = math.pi / 2 - 2 * math.pi * o
        R = SM.planform(a) * SCALE
        hip = u * (R + 0.05) + Vector((0, 0, SM.HC - 0.35))
        knee = u * (R + 1.4 * LS) + Vector((0, 0, SM.HC + 0.8 * LS))
        foot = u * (R + 2.9 * LS) + Vector((0, 0, 0.0))
        place_leg(holder, hip, knee, foot, "Leg %d" % (i + 1))


# ── jobs ───────────────────────────────────────────────────────────────────
if JOB in ("look", "torso"):
    root = scaled_torso()
    W, Hh, CY = 7.8, 11.0, SM.HC + 0.3
    d_out = canvas("torso", W, Hh, CY)
    mounts(d_out)
    json.dump({"hc": SM.HC, "scale": SCALE, "leg_scale": LS}, open(os.path.join(d_out, "meta.json"), "w"))
    n = 64
    want = dirs(n, [0, 8, 20, 40])
    passes = (EXTRA.split(",") if EXTRA else (["color"] if JOB == "look" else ["color", "glow", "glowmad", "shadow"]))
    for ps in passes:
        set_pass(ps)
        # glow and shadow sheets are 64 px per tile: raw at 128 (2x supersampled)
        if ps == "shadow":
            # ground shadow: 1.02 tiles east per tile of height (body 4.1, crown tips 7.3)
            canvas("torso", 11.6, 9.8, 0.0, 4.6, ps="shadow", rpx=128)
        elif ps.startswith("glow"):
            canvas("torso", W, Hh, CY, ps=ps, rpx=128)
        else:
            canvas("torso", W, Hh, CY)
        sc.cycles.samples = SAMPLES if ps == "color" else max(24, SAMPLES // 4)
        for d in want:
            root.rotation_euler = (0, 0, -2 * math.pi * d / n)
            G.render_to(os.path.join(d_out, "%s_%02d_00.png" % (ps, d)))
            print("FRAME", ps, d, flush=True)

if JOB == "legs":
    set_pass("color")
    n = 32
    U = Vector((0, math.cos(G.T), math.sin(G.T)))   # 3D direction that shows as screen-up
    MID = Vector((0, 0, 3.0))
    parts = {
        "thigh": (SM.thigh_mesh(3.0), 3.0, math.radians(32), SM.leg_spines(3.0, 5, 0.47, 0.3, 0.12, 0.85, 0.13, 0.9, 3)),
        "shin": (SM.shin_mesh(3.4), 3.4, math.radians(-64), SM.leg_spines(3.4, 6, 0.33, 0.15, 0.1, 0.75, 0.1, -0.9, 4)),
    }
    only = EXTRA.split(",") if EXTRA else ["thigh", "shin", "knee", "foot"]
    for name, (me, L, elev, spines) in parts.items():
        if name not in only:
            continue
        seg = bpy.data.objects.new(name, None)
        G.link(seg, creature=False)
        SM.adaptive(G.obj(name, me, SM.M["leg"], seg))
        for sp in spines:
            G.obj("sp", sp, SM.M["bone"], seg)
        d_out = canvas(name, 4.6, 4.6 * G.SQ2, 3.0)     # 4.6 x 4.6 screen tiles (no stretch)
        rot = {}
        for d in dirs(n, [0, 4, 8, 12, 16, 20, 24, 28]):
            o = d / n
            D3 = Vector((math.sin(2 * math.pi * o) * math.cos(elev), math.cos(2 * math.pi * o) * math.cos(elev), math.sin(elev)))
            sx, sy = D3.x, -(D3.y + D3.z) / G.SQ2      # screen direction, unstretched projection
            l = math.hypot(sx, sy) or 1.0
            sx, sy = sx / l, sy / l
            # in the image plane, L tiles long on screen (square pixels, no stretch)
            V = Vector((1, 0, 0)) * (L * sx) + U * (-L * sy)
            Dp = V.normalized()
            A = MID - V / 2
            side = Dp.cross(Vector((0, 0, 1)))
            if side.length < 1e-3:
                side = Vector((1, 0, 0))
            seg.matrix_basis = G.frame_matrix(A, A + V, side.normalized())
            seg.scale = (LS, LS, V.length / L)       # thicker by LS; the engine stretches the length
            rot[d] = math.degrees(math.atan2(sx, sy))
            G.render_to(os.path.join(d_out, "color_%02d_00.png" % d))
            print("FRAME", name, d, flush=True)
        json.dump(rot, open(os.path.join(d_out, "rot.json"), "w"))
        for o_ in [seg] + list(seg.children):
            bpy.data.objects.remove(o_)
    for name, meshes, cy, size in (("knee", SM.knee_meshes(), 3.0, 2.4), ("foot", SM.foot_meshes(), 0.55, 2.4)):
        if name not in only:
            continue
        holder = bpy.data.objects.new(name, None)
        G.link(holder, creature=False)
        for mat, me in meshes:
            o_ = G.obj(name, me, SM.M[mat], holder, subsurf=1)
            if mat == "leg":
                SM.adaptive(o_)
        holder.location = (0, 0, cy) if name == "knee" else (0, 0, 0)
        holder.scale = (LS, LS, LS)
        d_out = canvas(name, size, size * G.SQ2, cy)
        for d in dirs(n, [0, 4, 8, 12, 16, 20, 24, 28]):
            holder.rotation_euler = (0, 0, -2 * math.pi * d / n)
            G.render_to(os.path.join(d_out, "color_%02d_00.png" % d))
            print("FRAME", name, d, flush=True)
        for o_ in [holder] + list(holder.children):
            bpy.data.objects.remove(o_)

if JOB == "corpse":
    # the carcass: shell slumped to the ground and tipped, legs folded under
    # and splayed, every glow nearly out
    for ps_ in ("color", "shadow"):
        KNOBS[ps_] = {"GLOW": 0.1, "RAGE": 0.0}      # dead: every glow nearly out
    root = SM.build_torso()
    holder = bpy.data.objects.new("holder", None)
    G.link(holder, creature=False)
    root.parent = holder
    root.scale = (SCALE, SCALE, SCALE)
    root.location = (0, 0, -SCALE * (SM.HC - SM.HB - 0.15))
    for i, o in enumerate(SM.LEG_O):
        rr = random.Random(40 + i)
        u = SM.ori_to_xy(o)
        side = Vector((u.y, -u.x, 0)) * (1 if i % 2 else -1)
        hip = (u * 1.9 + Vector((0, 0, 0.55))) * LS
        knee = (u * (2.9 + rr.uniform(-0.3, 0.3)) + side * rr.uniform(0.2, 0.8) + Vector((0, 0, rr.uniform(0.35, 0.7)))) * LS
        foot = knee + (u * rr.uniform(0.6, 1.2) + side * rr.uniform(0.8, 1.6)) * LS + Vector((0, 0, -knee.z + 0.12))
        place_leg(holder, hip, knee, foot, "cleg%d" % i)
    d_out = canvas("corpse", 14.0, 15.0, 0.5)        # 14 x 10.6 screen tiles
    for ps in ("color", "shadow"):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(24, SAMPLES // 4)
        for v in range(3):
            holder.rotation_euler = (math.radians(6), math.radians(-4), -2 * math.pi * (v / 3 + 0.08))
            G.render_to(os.path.join(d_out, "%s_%02d_00.png" % (ps, v)))
            print("FRAME corpse", ps, v, flush=True)

if JOB == "palette":
    import review
    review.palette_run(sc, OUT, SM.PAL_NAME, scaled_torso, stand_legs, set_pass, SAMPLES)

if JOB == "review":
    import review
    review.run(sc, OUT, EXTRA, scaled_torso, stand_legs, set_pass, SAMPLES)

print("ALL_DONE")
