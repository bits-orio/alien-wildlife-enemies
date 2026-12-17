# Mire Stalker, round 3: render driver.
#   blender -b -P stalker.py -- <out_dir> <job> [dirs|all] [samples]
# jobs:
#   preview   torso colour pass at 4 directions (look development)
#   torso     torso colour, glow and shadow passes, 64 directions
#   legs      leg segment sheets (thigh, shin, knee, foot), 32 directions
#   corpse    the collapsed carcass, 3 variations
# Raw frames go to <out_dir>/<part>/<pass>_<dir>_<frame>.png plus canvas.txt;
# post.py builds the sheets.
import bpy, math, sys, os
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gcommon as G
import stalker_model as SM

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/stalker"
JOB = argv[1] if len(argv) > 1 else "preview"
DIRS_ARG = argv[2] if len(argv) > 2 else "all"
SAMPLES = int(argv[3]) if len(argv) > 3 else 96
FPX = 64          # final px per tile (vanilla high-res)
SS = 2            # supersampling of the raw render

sc = G.reset(SAMPLES)


def dirs(n):
    if DIRS_ARG == "all":
        return list(range(n))
    return [int(x) for x in DIRS_ARG.split(",")]


def canvas(sub, w, h, cy, cx=0.0):
    d = os.path.join(OUT, sub)
    os.makedirs(d, exist_ok=True)
    G.camera(w, h, cy, FPX * SS, cx)
    with open(os.path.join(d, "canvas.txt"), "w") as fh:
        fh.write("%g %g %g %d %g\n" % (w, h, cy, FPX * SS, cx))
    return d


if JOB in ("preview", "torso"):
    root = SM.build_torso()
    SCALE = 1.25
    root.scale = (SCALE, SCALE, SCALE)
    root.location = (0, 0, SM.HC * (1 - SCALE))     # keep the body centre at HC
    W, H, CY = 6.4, 7.4, SM.HC + 0.7
    d_out = canvas("torso", W, H, CY)
    n = 64
    want = [0, 8, 24, 40] if JOB == "preview" and DIRS_ARG == "all" else dirs(n)
    passes = ["color"] if JOB == "preview" else (argv[4].split(",") if len(argv) > 4 else ["color", "glow", "shadow"])
    for ps in passes:
        G.set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in want:
            root.rotation_euler = (0, 0, -2 * math.pi * d / n)
            G.render_to(os.path.join(d_out, "%s_%02d_00.png" % (ps, d)))
            print("FRAME", ps, d, flush=True)
    # where the hips are on screen, relative to the body centre (for mount_position)
    with open(os.path.join(d_out, "mounts.txt"), "w") as fh:
        for o in SM.LEG_O:
            u = SM.ori_to_xy(o)
            a = math.pi / 2 - 2 * math.pi * o
            R = SM.planform(a)
            hip = Vector((u.x * (R + 0.2), u.y * (R + 0.2), SM.HC - 0.12))
            sx, sy = G.screen_of(hip - Vector((0, 0, SM.HC)))
            fh.write("%g %g %g\n" % (o, sx, sy))

if JOB == "corpse":
    # the carcass: shell slumped to the ground and tipped, legs folded under
    # and splayed, every glow nearly out
    root = SM.build_torso()
    SCALE = 1.25
    for m in bpy.data.materials:
        e = G.EMIT.get(m.name)
        if e:
            col, st = e
            if not isinstance(st, (int, float)):
                mul = m.node_tree.nodes.new("ShaderNodeMath")
                mul.operation = "MULTIPLY"
                mul.inputs[1].default_value = 0.12
                m.node_tree.links.new(st, mul.inputs[0])
                m.node_tree.links.new(mul.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"])
    holder = bpy.data.objects.new("holder", None)
    G.link(holder, creature=False)
    root.parent = holder
    root.scale = (SCALE, SCALE, SCALE)
    root.location = (0, 0, -SCALE * (SM.HC - SM.HB - 0.15))
    import random as _r
    legs = []
    for i, o in enumerate(SM.LEG_O):
        rr = _r.Random(40 + i)
        u = SM.ori_to_xy(o)
        side = Vector((u.y, -u.x, 0)) * (1 if i % 2 else -1)
        hip = u * 1.9 + Vector((0, 0, 0.55))
        knee = u * (2.9 + rr.uniform(-0.3, 0.3)) + side * rr.uniform(0.2, 0.8) + Vector((0, 0, rr.uniform(0.35, 0.7)))
        foot = knee + (u * rr.uniform(0.6, 1.2) + side * rr.uniform(0.8, 1.6)) + Vector((0, 0, -knee.z + 0.12))
        for (a, b2, me, L) in ((hip, knee, SM.thigh_mesh(3.0), 3.0), (knee, foot, SM.shin_mesh(3.4), 3.4)):
            ob = G.obj("cleg", me, SM.M["leg"], holder, subsurf=1)
            sd = (b2 - a).cross(Vector((0, 0, 1)))
            ob.matrix_basis = G.frame_matrix(a, b2, sd.normalized() if sd.length > 1e-3 else Vector((1, 0, 0)))
            ob.scale = (0.85, 0.85, (b2 - a).length / L)
        kn = bpy.data.objects.new("ck", None)
        G.link(kn, creature=False)
        kn.parent = holder
        kn.location = knee
        kn.rotation_euler = (0.4 * rr.random(), 0.6 * rr.random(), -2 * math.pi * o)
        for mat, me in SM.knee_meshes():
            G.obj("ck", me, SM.M[mat], kn, subsurf=1)
    holder.rotation_euler = (math.radians(6), math.radians(-4), 0)
    d_out = canvas("corpse", 9.0, 8.0, 0.4)
    for ps in ("color", "shadow"):
        G.set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for v in range(3):
            holder.rotation_euler = (math.radians(6), math.radians(-4), -2 * math.pi * (v / 3 + 0.08))
            G.render_to(os.path.join(d_out, "%s_%02d_00.png" % (ps, v)))
            print("FRAME corpse", ps, v, flush=True)

if JOB == "legs":
    import json
    SM.M.update(leg=SM.m_leg(), bone=SM.m_bone())
    G.set_pass("color")
    n = 32
    U = Vector((0, math.cos(G.T), math.sin(G.T)))   # 3D direction that shows as screen-up
    MID = Vector((0, 0, 3.0))
    parts = {
        "thigh": (SM.thigh_mesh(3.0), 3.0, math.radians(32), SM.leg_spines(3.0, 5, 0.30, 0.19, 0.12, 0.85, 0.16, 0.9, 3)),
        "shin": (SM.shin_mesh(3.4), 3.4, math.radians(-64), SM.leg_spines(3.4, 7, 0.21, 0.085, 0.1, 0.8, 0.12, -0.9, 4)),
    }
    for name, (me, L, elev, spines) in parts.items():
        seg = bpy.data.objects.new(name, None)
        G.link(seg, creature=False)
        G.obj(name, me, SM.M["leg"], seg, subsurf=1)
        for sp in spines:
            G.obj("sp", sp, SM.M["bone"], seg)
        d_out = canvas(name, 4.4, 4.4, 3.0)
        rot = {}
        for d in dirs(n):
            o = d / n
            D3 = Vector((math.sin(2 * math.pi * o) * math.cos(elev), math.cos(2 * math.pi * o) * math.cos(elev), math.sin(elev)))
            sx, sy = D3.x, -(D3.y + D3.z)
            l = math.hypot(sx, sy) or 1.0
            sx, sy = sx / l, sy / l
            # in the image plane, sized so it shows L tiles long on screen
            V = Vector((1, 0, 0)) * (L * sx) + U * (-L * sy / G.SQ2)
            Dp = V.normalized()
            A = MID - V / 2
            side = Dp.cross(Vector((0, 0, 1)))
            if side.length < 1e-3:
                side = Vector((1, 0, 0))
            seg.matrix_basis = G.frame_matrix(A, A + V, side.normalized())
            seg.scale = (1, 1, V.length / L)
            rot[d] = math.degrees(math.atan2(sx, sy))
            G.render_to(os.path.join(d_out, "color_%02d_00.png" % d))
            print("FRAME", name, d, flush=True)
        json.dump(rot, open(os.path.join(d_out, "rot.json"), "w"))
        for o_ in [seg] + list(seg.children):
            bpy.data.objects.remove(o_)
    # knee and foot: not rotated by the engine; the model turns to the leg's orientation
    for name, meshes, cy, size in (("knee", SM.knee_meshes(), 3.0, 2.6), ("foot", SM.foot_meshes(), 0.45, 2.0)):
        holder = bpy.data.objects.new(name, None)
        G.link(holder, creature=False)
        for mat, me in meshes:
            G.obj(name, me, SM.M[mat], holder, subsurf=1)
        holder.location = (0, 0, cy) if name == "knee" else (0, 0, 0)
        d_out = canvas(name, size, size, cy)
        for d in dirs(n):
            holder.rotation_euler = (0, 0, -2 * math.pi * d / n)
            G.render_to(os.path.join(d_out, "color_%02d_00.png" % d))
            print("FRAME", name, d, flush=True)
        for o_ in [holder] + list(holder.children):
            bpy.data.objects.remove(o_)

print("ALL_DONE")
