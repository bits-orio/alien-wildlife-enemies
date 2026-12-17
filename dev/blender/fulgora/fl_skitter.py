# Scrap Skitter: a fist-sized scrap tick (one dented painted shell, wire
# legs, a capacitor abdomen, saw mandibles). Sheets: run 16 x 12, attack 16 x 8.
#   blender -b -P fl_skitter.py -- <out_dir> preview|run|attack
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix
import fl_lib as L
import fl_parts as FP

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/skitter"
MODES = argv[1:] or ["preview"]
BODY_Z = 0.2
L1, L2 = 0.2, 0.3
LEGS = []
for side in (-1, 1):
    for i, (hy, fx, fy) in enumerate(((0.08, 0.36, 0.26), (-0.02, 0.42, -0.02), (-0.12, 0.36, -0.3))):
        LEGS.append({"side": side, "hip": Vector((side * 0.12, hy, -0.02)), "foot": Vector((side * fx, fy, 0.0)),
                     "phase": 0.0 if ((i % 2 == 0) == (side < 0)) else 0.5})
S = {}


def build():
    L.reset(128)
    P = FP.palette()
    rng = random.Random(11)
    S["core"] = L.emissive("core", (0.3, 0.9, 1.0), 6.0)
    eye = L.emissive("eye", (1.0, 0.4, 0.08), 20.0)
    root = L.empty("root")
    body = L.empty("body", root)
    S["root"], S["body"] = root, body
    L.add_box("chassis", (0.24, 0.3, 0.1), (0, 0, 0), P["dark"], parent=body, bev=0.03)
    FP.pcb_panel("belly", body, Vector((0, 0.0, -0.055)), Matrix.Rotation(math.pi, 4, "X"), (0.18, 0.24), rng, [])
    center, radii = (0, 0.0, 0.0), (0.21, 0.24, 0.13)
    for k, (th0, th1, ph0, ph1, m) in enumerate(((-0.4, 3.5, 0.0, 1.0, P["blue"]), (3.0, 6.6, -0.05, 0.9, P["red"]),
                                                   (0.8, 2.4, 0.6, 1.58, P["gun"]))):
        FP.shell_plate("shell%d" % k, rng, center, radii, th0, th1, ph0, ph1, 0.01 * k, m, body, thick=0.014)
    # capacitor abdomen at the back, pointing up and back
    rot = Matrix.Rotation(math.radians(-55), 4, "X")
    FP.capacitor("abd", body, Vector((0, -0.2, 0.08)), rot, 0.18, 0.05, S["core"])
    for k, x in enumerate((-0.05, 0.05)):
        e = L.add_sphere("eye%d" % k, 0.022, (x, 0.24, 0.04), eye, parent=body, seg=12, rings=6)
        e["glow"] = True
    S["mand"] = []
    for s in (-1, 1):
        h = L.empty("mand%d" % s, body)
        FP.loft("mb%d" % s, [(0, 0, 0), (0.05, 0.08, 0), (0.0, 0.15, -0.01)], [0.02, 0.016, 0.004], [0.012, 0.01, 0.004], P["steel"], h, 6)
        for t in range(3):
            L.add_cyl("mt%d%d" % (s, t), 0.006, 0.02, (0.02 + 0.008 * t, 0.05 + 0.03 * t, 0), P["chrome"], seg=5, r2=0.0, parent=h, rot=(0, -s * math.pi / 2, 0))
        S["mand"].append((h, s))
    cols = ["cab_blk", "cab_red", "cab_yel", "cab_blk", "cab_blu", "cab_blk"]
    for i, lg in enumerate(LEGS):
        L.add_sphere("hip%d" % i, 0.03, lg["hip"], P["dark"], parent=body, seg=10, rings=6)
        fem = L.empty("fem%d" % i, body)
        FP.loft("fb%d" % i, [(0, 0, 0), (L1, 0, 0)], [0.018, 0.014], [0.018, 0.014], P[cols[i]], fem, 6)
        L.add_sphere("kn%d" % i, 0.022, (L1, 0, 0), P["steel"], parent=fem, seg=10, rings=6)
        tib = L.empty("tib%d" % i, body)
        FP.loft("tb%d" % i, [(0, 0, 0), (L2 * 0.6, 0, 0.005), (L2, 0, 0)], [0.013, 0.01, 0.003], [0.013, 0.01, 0.003], P["steel"], tib, 6)
        lg["fem"], lg["tib"] = fem, tib


def place_leg(lg, Bm, foot):
    fl = Bm.inverted() @ Vector(foot)
    psi, e1, e2 = FP.ik2(lg["hip"], fl, L1, L2)
    lg["fem"].matrix_basis = FP.seg_matrix(lg["hip"], psi, e1)
    lg["tib"].matrix_basis = FP.seg_matrix(FP.knee_pos(lg["hip"], psi, e1, L1), psi, e2)


def pose(d, f, anim, n):
    S["root"].matrix_basis = Matrix.Rotation(-2 * math.pi * d / 16, 4, "Z")
    t = f / n
    if anim == "run":
        Bm = Matrix.Translation((0, 0, BODY_Z + 0.015 * math.cos(4 * math.pi * t))) @ Matrix.Rotation(math.radians(4) * math.sin(2 * math.pi * t), 4, "Y")
        stride, lift = 0.12, 0.08
        for lg in LEGS:
            ph = (t + lg["phase"]) % 1.0
            if ph < 0.5:
                off, z = stride * (1 - 4 * ph), 0.0
            else:
                q = (ph - 0.5) / 0.5
                off, z = -stride + 2 * stride * L.smooth(q), lift * math.sin(math.pi * q)
            place_leg(lg, Bm, lg["foot"] + Vector((0, off, z)))
        snap = 0.15 + 0.1 * math.sin(4 * math.pi * t)
    else:
        # rear up (0-0.4), lunge and bite (0.4-0.6), settle
        if t < 0.4:
            k = L.smooth(t / 0.4)
            y, z, pitch, snap = -0.04 * k, BODY_Z + 0.06 * k, math.radians(-25) * k, 0.15 + 0.35 * k
        elif t < 0.6:
            k = L.smooth((t - 0.4) / 0.2)
            y, z, pitch, snap = L.lerp(-0.04, 0.12, k), L.lerp(BODY_Z + 0.06, BODY_Z - 0.03, k), L.lerp(math.radians(-25), math.radians(15), k), L.lerp(0.5, -0.1, k)
        else:
            k = L.smooth((t - 0.6) / 0.4)
            y, z, pitch, snap = L.lerp(0.12, 0, k), L.lerp(BODY_Z - 0.03, BODY_Z, k), L.lerp(math.radians(15), 0, k), L.lerp(-0.1, 0.15, k)
        Bm = Matrix.Translation((0, y, z)) @ Matrix.Rotation(pitch, 4, "X")
        for lg in LEGS:
            place_leg(lg, Bm, lg["foot"])
    for h, s in S["mand"]:
        h.matrix_basis = Matrix.Translation((s * 0.06, 0.2, -0.02)) @ Matrix.Rotation(s * snap, 4, "Z") @ Matrix.Scale(-1 if s < 0 else 1, 4, (1, 0, 0))


def main():
    build()
    cam = L.camera(2.0, 2.2, 0.3)
    samples = {"color": 128, "shadow": 24, "glow": 48}
    for mode in MODES:
        if mode == "preview":
            fr = [(d, 0, "run", 12) for d in (0, 2, 4, 6, 8, 10, 12, 14)] + [(5, f, "attack", 8) for f in (0, 3, 5, 7)]
            L.run_sheet(OUT, "skitter_prev", [(i, 0) + x for i, x in enumerate(fr)], lambda i, z, d, f, a, n: pose(d, f, a, n), ["color"], samples)
        elif mode == "run":
            L.run_sheet(OUT, "skitter_run", [(d, f, "run", 12) for d in range(16) for f in range(12)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "attack":
            L.run_sheet(OUT, "skitter_attack", [(d, f, "attack", 8) for d in range(16) for f in range(8)], pose, ["color", "shadow", "glow"], samples)
    json.dump(cam, open(os.path.join(OUT, "skitter_camera.json"), "w"))


main()
