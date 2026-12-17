# Scrap Skitter, round 3: one curved glyph-painted scrap plate scuttling on
# six brass needle legs, dragging a glowing violet capacitor.
#   blender -b -P fl3_skitter.py -- <out_dir> preview|run|attack|corpse ...
# Sheets: run 16 dir x 10 f (color, shadow, glow = aggressive, glowcalm),
# attack 16 x 8 (color, shadow, glow), corpse 16 x 1.
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix, Quaternion
import fl3_lib as L

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/skitter3"
MODES = argv[1:] or ["preview"]
S = L.S
BODY_Z = 0.2
L1, L2 = 0.2, 0.26
LEGS = []
for side in (-1, 1):
    for k, (a, rr) in enumerate(((40, 0.42), (90, 0.46), (140, 0.42))):
        ar = math.radians(a)
        LEGS.append({"side": side, "k": k,
                     "hip": Vector((side * 0.09 * math.sin(ar), 0.1 * math.cos(ar), -0.02)),
                     "foot": Vector((side * rr * math.sin(ar), rr * math.cos(ar) * 0.95, 0.0))})
for lg in LEGS:
    lg["phase"] = 0.0 if ((lg["k"] % 2 == 0) == (lg["side"] < 0)) else 0.5


def build():
    sc = L.reset(128)
    P = {}
    P["cobalt"] = L.painted("cobalt", (0.022, 0.08, 0.3), glyph_col=(0.85, 0.6, 0.18), trim=(0.8, 0.56, 0.18), wear=0.6, rust=0.35)
    P["red"] = L.painted("red", (0.24, 0.035, 0.02), wear=0.6, rust=0.45)
    P["gun"] = L.metal("gun", (0.06, 0.08, 0.085), 0.4, rust=0.2)
    P["brass"] = L.brass("brass")
    P["steel"] = L.metal("steel", (0.36, 0.37, 0.38), 0.3, rust=0.1, edge_light=0.6, grime=0.3)
    P["cap"] = L.lens("cap", (0.45, 0.15, 1.0), 2.0)
    P["eye"] = L.lens("eye", (0.5, 0.2, 1.0), 2.5)
    P["arc"] = L.emissive("arc", (0.8, 0.9, 1.0), 24.0, base=(0.6, 0.6, 0.8))
    S["P"] = P
    root = L.empty("root")
    body = L.empty("body", root)
    S["root"], S["body"] = root, body
    # Carapace: one bent cobalt panel (glyphs), its back edge curled up.
    surf = L.ellipsoid_fn((0, 0, 0), (0.22, 0.28, 0.085), lump=0.0)
    for k, (d, sz, m, cell, lift) in enumerate((((0, 0.15, 1.0), (0.42, 0.5), P["cobalt"], 5, 0.0),
                                                 ((0, -0.7, 0.6), (0.3, 0.18), P["red"], 9, 0.02))):
        o = L.surface_panel("shell%d" % k, surf, (0, 0, 0), Vector(d), sz, 0.0, m, body, lift=lift, thick=0.016,
                            nx=12, ny=12, curl=0.02, tilt=0.02, chamfer=0.7, cell=cell, bev=0.004)
        # fold a crease down the middle: bent sheet metal, not a shell
        for v in o.data.vertices:
            v.co.z -= 0.32 * abs(v.co.x) - 0.02

    # Thorax and head under the plate.
    L.add_sphere("thorax", 1.0, (0, 0.02, -0.04), P["gun"], body, seg=20, rings=10, scale=(0.13, 0.17, 0.07))
    L.add_sphere("head", 1.0, (0, 0.2, -0.03), P["gun"], body, seg=18, rings=10, scale=(0.08, 0.06, 0.05))
    eye = L.add_sphere("eye", 0.028, (0, 0.255, -0.01), P["eye"], body, seg=14, rings=8)
    L.add_torus("eyer", 0.03, 0.006, (0, 0.252, -0.01), P["brass"], body, rot=(math.pi / 2, 0, 0), seg=16, rseg=6)
    # Capacitor abdomen: glass can with a violet core and brass caps.
    cap = L.empty("capn", body)
    cap.matrix_basis = Matrix.Translation((0, -0.24, 0.0)) @ Matrix.Rotation(math.radians(70), 4, "X")
    L.add_cyl("capc", 0.06, 0.16, (0, 0, 0), P["cap"], seg=20, parent=cap)
    for z in (-0.085, 0.085):
        L.add_cyl("capb%.2f" % z, 0.066, 0.025, (0, 0, z), P["brass"], seg=20, parent=cap, bev=0.005)
    L.add_cyl("capt", 0.012, 0.05, (0, 0, 0.11), P["steel"], seg=8, parent=cap)
    # Mandibles: bent brass sheet.
    S["mand"] = []
    for s in (-1, 1):
        m = L.empty("mand%d" % s, body)
        m.location = (s * 0.04, 0.24, -0.05)
        L.sweep("mb%d" % s, [(0, 0, 0), (s * 0.03, 0.06, 0), (s * 0.0, 0.11, -0.01)], lambda t: 0.016 * (1 - 0.8 * t), P["brass"], m,
                n=10, sides=8, flat=0.5)
        S["mand"].append((m, s))
    for i, lg in enumerate(LEGS):
        fem = L.empty("f%d" % i, root)
        tib = L.empty("t%d" % i, root)
        L.sweep("fb%d" % i, [(0, 0, 0), (L1 * 0.5, 0, 0.01), (L1, 0, 0)], lambda t: 0.014 - 0.004 * t, P["gun"], fem, n=8, sides=8)
        L.add_sphere("kn%d" % i, 0.016, (L1, 0, 0), P["brass"], fem, seg=10, rings=6)
        L.sweep("tb%d" % i, [(0, 0, 0), (L2 * 0.5, 0, 0.005), (L2, 0, 0)], lambda t: 0.011 * (1 - 0.8 * t), P["brass"], tib, n=8, sides=8)
        lg["fem"], lg["tib"] = fem, tib
    # Sparks (aggressive): little arcs from the capacitor along the plate.
    S["arcs"] = []
    for k in range(3):
        o = L.sweep("arc%d" % k, [(0, 0, 0), (0.05, 0, 0), (0.1, 0, 0), (0.15, 0, 0)], 0.004, P["arc"], body, n=12, sides=5, cap=False)
        o["keep"] = True
        o.hide_render = True
        S["arcs"].append(o)
    S["on_pass"] = on_pass
    return sc


def set_arc(o, pts):
    me = o.data
    sides = 5
    path = L.catmull(pts, len(me.vertices) // sides)
    n = len(path)
    for i, p in enumerate(path):
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        side = tan.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = tan.cross(Vector((0, 1, 0)))
        side.normalize()
        nrm = side.cross(tan).normalized()
        r = 0.004 * (0.5 + math.sin(math.pi * i / (n - 1)))
        for k in range(sides):
            a = 2 * math.pi * k / sides
            me.vertices[i * sides + k].co = p + side * math.cos(a) * r + nrm * math.sin(a) * r
    me.update()


def sparks(count, seed):
    rng = random.Random(seed)
    for k, o in enumerate(S["arcs"]):
        if k < count:
            a = Vector((rng.uniform(-0.05, 0.05), -0.22, 0.06))
            b = Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.05, 0.2), rng.uniform(0.06, 0.12)))
            pts = [a.lerp(b, t) + Vector((rng.uniform(-0.025, 0.025), rng.uniform(-0.02, 0.02), rng.uniform(0, 0.02))) for t in (0, 0.33, 0.66, 1)]
            set_arc(o, pts)
            o.hide_render = False
        else:
            o.hide_render = True


def ik2(hip, foot, a, b):
    dx, dy = foot[0] - hip[0], foot[1] - hip[1]
    psi = math.atan2(dy, dx)
    D = math.hypot(dx, dy)
    H = hip[2] - foot[2]
    r = max(abs(a - b) + 1e-3, min(math.hypot(D, H), a + b - 1e-3))
    phi = math.atan2(-H, D)
    c = (a * a + r * r - b * b) / (2 * a * r)
    e1 = phi + math.acos(max(-1, min(1, c)))
    kx, kz = a * math.cos(e1), a * math.sin(e1)
    e2 = math.atan2(r * math.sin(phi) - kz, r * math.cos(phi) - kx)
    return psi, e1, e2


def seg(pos, psi, e):
    return Matrix.Translation(pos) @ Matrix.Rotation(psi, 4, "Z") @ Matrix.Rotation(-e, 4, "Y")


def place_leg(lg, Bm, foot):
    hip = Bm @ lg["hip"]
    psi, e1, e2 = ik2(hip, foot, L1, L2)
    lg["fem"].matrix_basis = seg(hip, psi, e1)
    knee = hip + Vector((math.cos(psi) * math.cos(e1), math.sin(psi) * math.cos(e1), math.sin(e1))) * L1
    lg["tib"].matrix_basis = seg(knee, psi, e2)


def on_pass(kind):
    P = S["P"]
    lv = S.get("glow_t", 1.0)
    calm = kind == "glowcalm"
    L.set_strength(P["cap"], (0.9 if calm else 2.0) * lv)
    L.set_strength(P["eye"], (1.0 if calm else 2.5) * lv)
    for o in S["arcs"]:
        if calm:
            o.hide_render = True
        elif o.get("want"):
            o.hide_render = False


def pose(d, f, anim, nframes):
    S["root"].matrix_basis = Matrix.Rotation(-2 * math.pi * d / 16, 4, "Z")
    t = f / nframes
    if anim in ("run", "corpse"):
        Bm = Matrix.Translation((0, 0, BODY_Z + 0.02 * math.cos(4 * math.pi * t))) @ Matrix.Rotation(math.radians(4) * math.sin(2 * math.pi * t), 4, "Y")
        if anim == "corpse":
            Bm = Matrix.Translation((0, 0, 0.07)) @ Matrix.Rotation(math.radians(160), 4, "Y")
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            ph = (t + lg["phase"]) % 1.0
            if anim == "corpse":
                place_leg(lg, Bm, Bm @ (lg["hip"] + Vector((lg["side"] * 0.12, 0, 0.18))))
                continue
            if ph < 0.5:
                off, z = 0.12 * (1 - 4 * ph), 0.0
            else:
                q = (ph - 0.5) / 0.5
                off, z = -0.12 + 0.24 * L.smooth(q), 0.09 * math.sin(math.pi * q)
            place_leg(lg, Bm, lg["foot"] + Vector((0, off, z)))
        for m, s in S["mand"]:
            m.rotation_euler = (0, 0, s * 0.25 * math.sin(2 * math.pi * t * 2))
        S["glow_t"] = 0.0 if anim == "corpse" else 1.0
        n = 1 + (f % 2) if anim == "run" else 0
        sparks(n, 40 + d * 13 + f)
    else:  # attack: rear up, lunge, snap, spark
        k = math.sin(math.pi * t)
        lunge = 0.12 * L.smooth(t / 0.5) * (1 if t < 0.6 else (1 - L.smooth((t - 0.6) / 0.4)))
        Bm = Matrix.Translation((0, lunge, BODY_Z + 0.06 * k)) @ Matrix.Rotation(math.radians(-25) * k, 4, "X")
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            place_leg(lg, Bm, lg["foot"] + Vector((0, 0.06 * k if lg["k"] == 0 else 0, 0.08 * k if lg["k"] == 0 else 0)))
        snap = 0.5 if t < 0.5 else -0.15
        for m, s in S["mand"]:
            m.rotation_euler = (0, 0, s * snap)
        S["glow_t"] = 1.0 + 1.5 * math.exp(-((t - 0.55) / 0.12) ** 2)
        sparks(3 if 0.4 < t < 0.75 else 1, 70 + d * 13 + f)
    for o in S["arcs"]:
        o["want"] = not o.hide_render
    on_pass("color")


CAM = (1.4, 1.4, 0.15)


def main():
    build()
    os.makedirs(OUT, exist_ok=True)
    cam = L.camera(*CAM)
    json.dump(cam, open(os.path.join(OUT, "skitter_camera.json"), "w"))
    samples = {"color": 128, "shadow": 24, "glow": 48}
    for mode in MODES:
        if mode == "preview":
            fr = [(d, 0, "run", 10) for d in (0, 2, 4, 6, 8, 10, 12, 14)] + [(5, f, "attack", 8) for f in (0, 3, 4, 6)]
            L.run_sheet(OUT, "skitter_prev", [(i, 0) + x for i, x in enumerate(fr)], lambda i, z, d, f, a, n: pose(d, f, a, n), ["color"], samples)
        elif mode == "run":
            L.run_sheet(OUT, "skitter_run", [(d, f, "run", 10) for d in range(16) for f in range(10)], pose, ["color", "shadow", "glow", "glowcalm"], samples)
        elif mode == "attack":
            L.run_sheet(OUT, "skitter_attack", [(d, f, "attack", 8) for d in range(16) for f in range(8)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "corpse":
            L.run_sheet(OUT, "skitter_corpse", [(d, 0, "corpse", 1) for d in range(16)], pose, ["color", "shadow"], samples)


main()
