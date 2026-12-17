# Scrap Mimic: a crab golem of mismatched Fulgoran plates that folds into a
# scrap heap. Sheets: run (16 dir x 16 f), attack (16 x 12), fold (4 dormant
# variants x 24 f, heap -> standing), dormant (4 variants, 1 frame).
#   blender -b -P fl_mimic.py -- <out_dir> preview|run|attack|fold|dormant ...
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix
import fl_lib as L
import fl_parts as FP

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/mimic"
MODES = argv[1:] or ["preview"]

DORMANT_DIRS = [2, 6, 9, 13]
BODY_Z = 0.56
FOLD_Z = 0.15
L1, L2 = 0.56, 0.82
# hip (body-local) and rest foot (root frame, ground) per leg; side = sign x
LEGS = []
for side in (-1, 1):
    for hy, fx, fy in ((0.27, 1.0, 0.66), (-0.03, 1.12, -0.02), (-0.33, 0.98, -0.70)):
        LEGS.append({"side": side, "hip": Vector((side * 0.45, hy, -0.06)), "foot": Vector((side * fx, fy, 0.0))})
# tripod groups
for i, lg in enumerate(LEGS):
    k = i % 3
    lg["phase"] = 0.0 if ((k % 2 == 0) == (lg["side"] < 0)) else 0.5
    lg["delay"] = [0.0, 0.12, 0.24][k] + (0.05 if lg["side"] > 0 else 0)

S = {}


def build():
    sc = L.reset(160)
    P = FP.palette()
    rng = random.Random(7)
    S["core_mat"] = L.emissive("core", (0.25, 0.85, 1.0), 6.0)
    S["eye_mat"] = L.emissive("eye", (1.0, 0.55, 0.12), 22.0)
    led_g = L.emissive("led_g", (0.2, 1.0, 0.3), 18.0)
    led_r = L.emissive("led_r", (1.0, 0.15, 0.1), 18.0)
    root = L.empty("root")
    body = L.empty("body", root)
    S["root"], S["body"] = root, body
    # Chassis: beveled armoured box with a belly keel and side rails.
    ch = L.add_box("chassis", (0.9, 0.82, 0.24), (0, 0, 0), P["dark"], parent=body)
    L.bevel(ch, 0.06, 3, 50)
    L.add_box("keel", (0.5, 0.9, 0.08), (0, 0, -0.17), P["gun"], parent=body, bev=0.02)
    for s in (-1, 1):
        L.add_box("rail%d" % s, (0.04, 0.95, 0.06), (s * 0.44, 0, 0.1), P["steel"], parent=body, bev=0.01)
        # exposed circuit boards on the flanks
        FP.pcb_panel("pcb%d" % s, body, Vector((s * 0.455, 0.08, -0.02)),
                     Matrix.Rotation(s * math.pi / 2, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "Z"), (0.42, 0.18), rng,
                     [led_g, led_r] if s > 0 else [led_g])
    # Shell: overlapping mismatched plates on an ellipsoid.
    center, radii = (0, -0.04, 0.06), (0.95, 0.64, 0.35)
    S["plates"] = []
    rows = [(math.radians(-8), math.radians(26), 11, 0.0), (math.radians(20), math.radians(52), 9, 0.018),
            (math.radians(46), math.radians(74), 6, 0.034), (math.radians(68), math.radians(90), 3, 0.05)]
    for ri, (ph0, ph1, n, lift) in enumerate(rows):
        off = rng.uniform(0, 2 * math.pi)
        for k in range(n):
            th0 = off + 2 * math.pi * k / n
            th1 = th0 + 2 * math.pi / n * 1.28
            thc = (th0 + th1) / 2
            # leave a face opening at the front of the lower rows
            fwd = math.cos(thc - math.pi / 2)
            visor = ri <= 1 and fwd > 0.8
            o, c, nn = FP.shell_plate("plate%d_%d" % (ri, k), rng, center, radii, th0, th1, ph0, ph1, lift,
                                      FP.pick_plate(rng), body)
            o["row"] = ri
            o["visor"] = 1 if visor else 0
            o["splay"] = rng.uniform(0.6, 1.0)
            o["jx"], o["jy"], o["jz"] = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)
            S["plates"].append(o)
    # Face: dark recess, three amber eyes in chrome bezels, two saw-blade jaws.
    face = L.add_box("face", (0.5, 0.06, 0.22), (0, 0.55, 0.02), P["dark"], parent=body, bev=0.02)
    S["eyes"] = []
    for k, (x, z, r) in enumerate(((-0.13, 0.07, 0.035), (0.0, 0.1, 0.045), (0.13, 0.07, 0.035), (-0.07, -0.01, 0.022), (0.07, -0.01, 0.022))):
        e = L.add_sphere("eye%d" % k, r, (x, 0.585, z), S["eye_mat"], parent=body, seg=16, rings=8)
        e["glow"] = True
        S["eyes"].append(e)
        L.add_torus("bezel%d" % k, r * 1.15, 0.008, (x, 0.585, z), P["chrome"], parent=body, rot=(math.pi / 2, 0, 0), seg=20, rseg=6)
    S["saws"] = []
    for s in (-1, 1):
        sw = FP.saw_blade("saw%d" % s, body, 0.12)
        base = Matrix.Translation((s * 0.17, 0.6, -0.13)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        sw.matrix_basis = base
        S["saws"].append((sw, base))
        L.add_cyl("sawaxle%d" % s, 0.025, 0.12, (s * 0.1, 0.6, -0.13), P["chrome"], seg=10, parent=body, rot=(0, math.pi / 2, 0))
    # Capacitors on the back, in cradles, cabled into the chassis.
    S["caps"] = []
    for s in (-1, 1):
        rot = Matrix.Rotation(math.radians(-38), 4, "X") @ Matrix.Rotation(s * math.radians(12), 4, "Y")
        cp = FP.capacitor("cap%d" % s, body, Vector((s * 0.24, -0.62, 0.36)), rot, 0.36, 0.08, S["core_mat"])
        S["caps"].append(cp)
        L.add_box("cradle%d" % s, (0.2, 0.08, 0.05), (s * 0.24, -0.55, 0.2), P["gun"], parent=body, bev=0.01)
    cols = ["cab_red", "cab_yel", "cab_blk", "cab_blu", "cab_blk", "cab_red"]
    for k in range(6):
        s = -1 if k < 3 else 1
        x0 = s * (0.2 + 0.03 * (k % 3))
        pts = [(x0, -0.72, 0.22), (x0 + s * 0.12, -0.75, 0.05), (s * 0.36, -0.58, -0.04 - 0.03 * (k % 3)), (s * 0.44, -0.3 + 0.12 * (k % 3), 0.0)]
        L.add_curve("cable%d" % k, pts, 0.014 + 0.004 * (k % 2), P[cols[k]], body)
    # Cable bundle draped over the shell from the back to the face.
    for k in range(3):
        pts = [(0.3 + 0.03 * k, -0.62, 0.3), (0.62, -0.35 + 0.05 * k, 0.32), (0.75, 0.0 + 0.06 * k, 0.2), (0.62, 0.35, 0.12)]
        L.add_curve("bundle%d" % k, pts, 0.016, P[cols[k + 1]], body)
    # A torn circuit board sticking out of the shell, and a second pipe stub.
    FP.pcb_panel("pcbtop", body, Vector((0.05, -0.38, 0.5)), Matrix.Rotation(math.radians(-60), 4, "X") @ Matrix.Rotation(0.3, 4, "Z"), (0.22, 0.14), rng, [led_g])
    FP.loft("pipe2", [(0.45, -0.1, 0.3), (0.55, 0.05, 0.42), (0.5, 0.2, 0.47)], [0.03] * 3, [0.03] * 3, P["steel"], body, 10)
    # Junk welded on: a flanged pipe, a gear, a vent box with an antenna.
    pipe = FP.loft("pipe", [(-0.42, 0.05, 0.52), (-0.1, 0.2, 0.62), (0.25, 0.3, 0.58)], [0.045] * 3, [0.045] * 3, P["rust"], body, 12)
    for x, y, z in ((-0.42, 0.05, 0.52), (0.25, 0.3, 0.58)):
        L.add_cyl("flange%.2f" % x, 0.065, 0.02, (x, y, z), P["steel"], seg=16, parent=body, rot=(0, math.pi / 2, 0.4), bev=0.004)
    g = FP.gear("gear", body, 0.13, 14, 0.035, P["rust"])
    g.matrix_basis = Matrix.Translation((0.3, -0.25, 0.55)) @ Matrix.Rotation(math.radians(55), 4, "Y")
    vent = L.add_box("vent", (0.18, 0.14, 0.09), (-0.2, -0.32, 0.6), P["gun"], parent=body, bev=0.01)
    for k in range(4):
        L.add_box("slot%d" % k, (0.14, 0.012, 0.01), (-0.2, -0.38 + k * 0.035, 0.65), P["chip"], parent=body)
    ant = L.add_curve("antenna", [(-0.25, -0.3, 0.64), (-0.3, -0.35, 0.85), (-0.38, -0.45, 0.98)], 0.006, P["steel"], body)
    tip = L.add_sphere("ant_tip", 0.018, (-0.38, -0.45, 0.99), led_r, parent=body, seg=10, rings=6)
    tip["glow"] = True
    # Legs: hip ball + bracket, femur beam with armour and piston, knee
    # joint, ringed tapered tibia, spike foot.
    for i, lg in enumerate(LEGS):
        s = lg["side"]
        hip = lg["hip"]
        L.add_sphere("hip%d" % i, 0.075, hip, P["dark"], parent=body, seg=16, rings=8)
        L.add_box("hipbr%d" % i, (0.1, 0.12, 0.08), hip - Vector((s * 0.05, 0, 0)), P["steel"], parent=body, bev=0.01)
        fem = L.empty("femur%d" % i, body)
        pm = FP.pick_plate(rng)
        L.add_box("fbeam%d" % i, (L1, 0.085, 0.095), (L1 / 2, 0, 0), P["gun"], parent=fem, bev=0.015)
        L.add_box("farmor%d" % i, (L1 * 0.78, 0.12, 0.025), (L1 * 0.5, 0, 0.06), pm, parent=fem, bev=0.006)
        L.add_cyl("fpist%d" % i, 0.024, L1 * 0.5, (L1 * 0.32, 0, -0.07), P["dark"], seg=12, parent=fem, rot=(0, math.pi / 2, 0))
        L.add_cyl("frod%d" % i, 0.012, L1 * 0.42, (L1 * 0.7, 0, -0.07), P["chrome"], seg=10, parent=fem, rot=(0, math.pi / 2, 0))
        for b in range(3):
            L.add_cyl("fbolt%d_%d" % (i, b), 0.012, 0.012, (L1 * (0.25 + b * 0.25), s * 0.0, 0.075), P["steel"], seg=6, parent=fem)
        L.add_curve("fcable%d" % i, [(0.02, 0.05, -0.02), (L1 * 0.5, 0.06, -0.03), (L1 - 0.03, 0.05, -0.01)], 0.01, P[cols[i % 6]], fem)
        L.add_cyl("knee%d" % i, 0.068, 0.15, (L1, 0, 0), P["dark"], seg=18, parent=fem, rot=(math.pi / 2, 0, 0), bev=0.008)
        for q in (-1, 1):
            L.add_cyl("kcap%d%d" % (i, q), 0.035, 0.02, (L1, q * 0.08, 0), P["chrome"], seg=12, parent=fem, rot=(math.pi / 2, 0, 0))
        tib = L.empty("tibia%d" % i, body)
        n = 7
        path = [(L2 * k / (n - 1), 0, 0) for k in range(n)]
        wid = [0.05 - 0.028 * k / (n - 1) for k in range(n)]
        FP.loft("tshaft%d" % i, path[:-1] + [(L2 - 0.12, 0, 0)], wid, wid, FP.pick_plate(rng), tib, 10)
        for q in range(3):
            x = 0.12 + q * 0.17
            r = 0.05 - 0.028 * x / L2 + 0.008
            L.add_torus("tring%d_%d" % (i, q), r, 0.008, (x, 0, 0), P["steel"], parent=tib, rot=(0, math.pi / 2, 0), seg=16, rseg=6)
        L.add_cyl("tfoot%d" % i, 0.026, 0.16, (L2 - 0.06, 0, 0), P["steel"], seg=10, r2=0.003, parent=tib, rot=(0, math.pi / 2, 0))
        L.add_box("ttoe%d" % i, (0.08, 0.015, 0.03), (L2 - 0.1, 0, -0.03), P["rust"], parent=tib, bev=0.004)
        lg["fem"], lg["tib"] = fem, tib
    # Claws: shoulder, upper arm, elbow, forearm, pincer (fixed + hinged jaw).
    S["arms"] = []
    for s in (-1, 1):
        a = {"side": s, "sh": Vector((s * 0.29, 0.42, -0.02))}
        L.add_sphere("shoulder%d" % s, 0.085, a["sh"], P["dark"], parent=body, seg=16, rings=8)
        up = L.empty("uarm%d" % s, body)
        L.add_box("ua%d" % s, (0.42, 0.14, 0.15), (0.21, 0, 0), P["red"], parent=up, bev=0.025)
        L.add_box("uaa%d" % s, (0.3, 0.17, 0.03), (0.22, 0, 0.085), FP.pick_plate(rng), parent=up, bev=0.008)
        L.add_cyl("uap%d" % s, 0.028, 0.3, (0.2, 0, -0.085), P["dark"], seg=12, parent=up, rot=(0, math.pi / 2, 0))
        L.add_cyl("elbow%d" % s, 0.07, 0.16, (0.42, 0, 0), P["dark"], seg=18, parent=up, rot=(math.pi / 2, 0, 0), bev=0.008)
        fo = L.empty("farm%d" % s, body)
        FP.loft("fa%d" % s, [(0, 0, 0), (0.2, 0, 0.015), (0.45, 0, 0)], [0.09, 0.095, 0.075], [0.09, 0.1, 0.08], P["maroon"], fo, 10)
        L.add_box("faarm%d" % s, (0.32, 0.15, 0.035), (0.22, 0, 0.1), P["blue"], parent=fo, bev=0.008)
        for b in range(3):
            L.add_cyl("fab%d%d" % (s, b), 0.014, 0.014, (0.1 + 0.1 * b, 0.05, 0.12), P["steel"], seg=6, parent=fo)
        pin = L.empty("pincer%d" % s, body)
        L.add_cyl("wrist%d" % s, 0.06, 0.1, (0, 0, 0), P["steel"], seg=14, parent=pin, rot=(0, math.pi / 2, 0), bev=0.006)
        jaws = []
        for j, sgn in enumerate((-1, 1)):
            jh = L.empty("jaw%d_%d" % (s, j), pin)
            path = [(0.0, 0, 0), (0.15, 0, sgn * 0.05), (0.3, 0, sgn * 0.04), (0.42, 0, -sgn * 0.03)]
            FP.loft("jawb%d_%d" % (s, j), path, [0.055, 0.05, 0.035, 0.008], [0.06, 0.05, 0.035, 0.008], P["steel"] if j else P["red"], jh, 8)
            for t in range(5):
                x = 0.1 + t * 0.06
                L.add_cyl("tooth%d%d%d" % (s, j, t), 0.012, 0.035, (x, 0, sgn * 0.0), P["chrome"], seg=6, r2=0.0, parent=jh, rot=(math.pi if sgn > 0 else 0, 0, 0))
            jaws.append(jh)
        a.update({"up": up, "fo": fo, "pin": pin, "jaws": jaws})
        S["arms"].append(a)
    return sc


def body_matrix(z, y=0.0, pitch=0.0, roll=0.0, yaw=0.0):
    return Matrix.Translation((0, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y")


def place_leg(lg, Bm, foot_world, fold, rng_fold=None):
    Binv = Bm.inverted()
    fl = Binv @ Vector(foot_world)
    hip = lg["hip"]
    psi, e1, e2 = FP.ik2(hip, fl, L1, L2)
    if fold > 0:
        s = lg["side"]
        psi_f = math.atan2(hip.y, s * 0.5)
        e1_f = math.radians(8)
        e2_f = math.radians(-25)
        # unwrap yaw towards psi
        while psi_f - psi > math.pi: psi_f -= 2 * math.pi
        while psi - psi_f > math.pi: psi_f += 2 * math.pi
        psi = L.lerp(psi, psi_f, fold)
        e1 = L.lerp(e1, e1_f, fold)
        e2 = L.lerp(e2, e2_f, fold)
    # legs telescope into the heap when folded
    sf, st = L.lerp(1, 0.32, fold), L.lerp(1, 0.22, fold)
    lg["fem"].matrix_basis = FP.seg_matrix(hip, psi, e1) @ Matrix.Scale(sf, 4, (1, 0, 0))
    knee = FP.knee_pos(hip, psi, e1, L1 * sf)
    lg["tib"].matrix_basis = FP.seg_matrix(knee, psi, e2) @ Matrix.Scale(st, 4, (1, 0, 0))


def place_arm(a, Bm, wrist_world, open_amt, droop, fold):
    Binv = Bm.inverted()
    w = Binv @ Vector(wrist_world)
    sh = a["sh"]
    psi, e1, e2 = FP.ik2(sh, w, 0.42, 0.45)
    if fold > 0:
        psi_f = math.atan2(0.9, a["side"] * -0.25)
        while psi_f - psi > math.pi: psi_f -= 2 * math.pi
        while psi - psi_f > math.pi: psi_f += 2 * math.pi
        psi = L.lerp(psi, psi_f, fold)
        e1 = L.lerp(e1, math.radians(-5), fold)
        e2 = L.lerp(e2, math.radians(-20), fold)
        droop = L.lerp(droop, math.radians(-40), fold)
    sf = L.lerp(1, 0.35, fold)
    a["up"].matrix_basis = FP.seg_matrix(sh, psi, e1) @ Matrix.Scale(sf, 4, (1, 0, 0))
    el = FP.knee_pos(sh, psi, e1, 0.42 * sf)
    a["fo"].matrix_basis = FP.seg_matrix(el, psi, e2) @ Matrix.Scale(sf, 4, (1, 0, 0))
    wr = FP.knee_pos(el, psi, e2, 0.45 * sf)
    a["pin"].matrix_basis = FP.seg_matrix(wr, psi, e2 + droop) @ Matrix.Scale(L.lerp(1, 0.5, fold), 4)
    for j, jh in enumerate(a["jaws"]):
        sgn = -1 if j == 0 else 1
        jh.matrix_basis = Matrix.Rotation(-sgn * open_amt, 4, "Y")


def place_plates(fold, wobble):
    for o in S["plates"]:
        c = Vector(o["rest"])
        n = Vector(o["n"])
        t = Vector((0, 0, 1)).cross(n)
        if t.length < 1e-3:
            t = Vector((1, 0, 0))
        t.normalize()
        row = o["row"]
        f = fold * o["splay"]
        a = f * math.radians(34 - row * 6) + wobble * 0.04 * o["jx"]
        drop = f * (0.14 + 0.06 * (3 - row))
        if o["visor"]:
            # the visor plates over the face swing up and out when awake
            a = a - (1 - fold) * math.radians(75)
            drop = drop - (1 - fold) * 0.06
        pos = c + n * (0.05 * f) + Vector((0, 0, -drop * (1 - row / 4)))
        jit = Matrix.Rotation(f * 0.45 * o["jz"], 4, n) @ Matrix.Rotation(f * 0.3 * o["jy"], 4, "X") @ Matrix.Rotation(f * 0.2 * o["jx"], 4, "Y")
        o.matrix_basis = Matrix.Translation(pos) @ Matrix.Rotation(a, 4, t) @ jit


def set_glow(level):
    if S.get("glow_level") == level:
        return
    S["glow_level"] = level
    S["core_mat"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 6.0 * level
    for e in S["eyes"]:
        e.hide_render = level < 0.25
    S["eye_mat"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 22.0 * level


def pose(d, f, anim, nframes):
    S["root"].matrix_basis = Matrix.Rotation(-2 * math.pi * d / 16, 4, "Z")
    t = f / nframes
    fold = 0.0
    if anim == "run":
        p = t
        Bm = body_matrix(BODY_Z + 0.03 * math.cos(4 * math.pi * p), 0.0, math.radians(2) * math.sin(2 * math.pi * p),
                         math.radians(3) * math.sin(2 * math.pi * p))
        stride, lift = 0.30, 0.2
        for lg in LEGS:
            ph = (p + lg["phase"]) % 1.0
            if ph < 0.5:
                off = stride * (1 - 4 * ph)
                z = 0.0
            else:
                q = (ph - 0.5) / 0.5
                off = -stride + 2 * stride * L.smooth(q)
                z = lift * math.sin(math.pi * q)
            foot = lg["foot"] + Vector((0, off, z))
            place_leg(lg, Bm, foot, 0)
        for a in S["arms"]:
            s = a["side"]
            sw = 0.06 * math.sin(2 * math.pi * p + (0 if s < 0 else math.pi))
            place_arm(a, Bm, (s * 0.44, 0.98 + sw, 0.6 + 0.03 * math.cos(2 * math.pi * p)), 0.25, math.radians(-45), 0)
        place_plates(0, math.sin(2 * math.pi * p * 2))
        spin = 2 * math.pi * p * 2
        glow = 1.0
    elif anim == "attack":
        # raise (0-0.45), slam (0.45-0.6), hold, recover (0.7-1)
        if t < 0.45:
            k = L.smooth(t / 0.45)
            lunge, pitch = -0.06 * k, math.radians(-8) * k
            wy, wz, op, dr = L.lerp(0.98, 0.86, k), L.lerp(0.6, 1.1, k), L.lerp(0.25, 0.75, k), L.lerp(-45, 30, k)
        elif t < 0.6:
            k = L.smooth((t - 0.45) / 0.15)
            lunge, pitch = L.lerp(-0.06, 0.16, k), L.lerp(math.radians(-8), math.radians(10), k)
            wy, wz, op, dr = L.lerp(0.86, 1.32, k), L.lerp(1.05, 0.12, k), L.lerp(0.75, 0.0, k), L.lerp(30, -55, k)
        elif t < 0.7:
            lunge, pitch, wy, wz, op, dr = 0.16, math.radians(10), 1.32, 0.12, 0.0, -55
        else:
            k = L.smooth((t - 0.7) / 0.3)
            lunge, pitch = L.lerp(0.16, 0.0, k), L.lerp(math.radians(10), 0, k)
            wy, wz, op, dr = L.lerp(1.32, 0.98, k), L.lerp(0.12, 0.6, k), L.lerp(0.0, 0.25, k), L.lerp(-55, -45, k)
        Bm = body_matrix(BODY_Z - 0.04 * abs(pitch) * 5, lunge, pitch)
        for lg in LEGS:
            place_leg(lg, Bm, lg["foot"], 0)
        for a in S["arms"]:
            s = a["side"]
            place_arm(a, Bm, (s * 0.42, wy, wz), op, math.radians(dr), 0)
        place_plates(0, 0)
        spin = 2 * math.pi * t * 3
        glow = 1.0 + 0.6 * math.exp(-((t - 0.55) / 0.08) ** 2)
    else:  # fold / dormant: t=0 heap, t=1 standing (run frame 0 pose)
        tt = 0.0 if anim == "dormant" else f / (nframes - 1)
        rise = L.smooth((tt - 0.15) / 0.55)
        fold = 1 - rise
        z = L.lerp(FOLD_Z, BODY_Z, rise) + 0.05 * math.sin(math.pi * L.smooth((tt - 0.05) / 0.3)) * (1 if tt < 0.4 else 0)
        Bm = body_matrix(z + 0.03 * (1 if tt >= 0.999 else 0), 0, math.radians(-7) * fold, math.radians(9) * fold, math.radians(10) * fold)
        for lg in LEGS:
            lf = 1 - L.smooth((tt - 0.2 - lg["delay"]) / 0.45)
            place_leg(lg, Bm, lg["foot"], lf)
        for a in S["arms"]:
            s = a["side"]
            af = 1 - L.smooth((tt - 0.5) / 0.4)
            place_arm(a, Bm, (s * 0.44, 0.98, 0.62), 0.15 + 0.4 * math.sin(math.pi * L.smooth((tt - 0.6) / 0.4)), math.radians(-25), af)
        place_plates(fold, 0)
        spin = 2 * math.pi * tt * 2
        glow = 0.0 if anim == "dormant" else L.smooth((tt - 0.3) / 0.5)
    for sw, base in S["saws"]:
        sw.matrix_basis = base @ Matrix.Rotation(spin, 4, "Z")
    set_glow(glow)


def freeze():
    """run/attack never move plates or toggle eyes: bake static parts."""
    anim = {S["root"], S["body"]}
    for lg in LEGS:
        anim |= {lg["fem"], lg["tib"]}
    for a in S["arms"]:
        anim |= {a["up"], a["fo"], a["pin"]} | set(a["jaws"])
    for sw, _ in S["saws"]:
        anim.add(sw)
    place_plates(0, 0)
    bpy.context.view_layer.update()
    L.merge_static(anim)
    S["plates"], S["eyes"] = [], []


def main():
    build()
    os.makedirs(OUT, exist_ok=True)
    import json as _j
    _j.dump({"w": 4.6, "h": 4.8, "up": 0.9}, open(os.path.join(OUT, "mimic_camera.json"), "w"))
    if not any(m in ("fold", "dormant", "preview") for m in MODES):
        freeze()
    cam = L.camera(4.6, 4.8, 0.9)
    samples = {"color": 160, "shadow": 32, "glow": 64}
    for mode in MODES:
        if mode == "preview":
            fr = [(d, 0, "run", 16) for d in (0, 2, 4, 6, 8, 10, 12, 14)]
            fr += [(8, f, "fold", 24) for f in (0, 6, 10, 14, 18, 23)]
            fr += [(3, f, "attack", 12) for f in (0, 4, 6, 8)]
            fr += [(8, f, "run", 16) for f in (2, 4, 6)]
            L.run_sheet(OUT, "mimic_prev", [(i, 0) + x for i, x in enumerate(fr)],
                        lambda i, z, d, f, a, n: pose(d, f, a, n), ["color"], samples)
        elif mode == "run":
            L.run_sheet(OUT, "mimic_run", [(d, f, "run", 16) for d in range(16) for f in range(16)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "attack":
            L.run_sheet(OUT, "mimic_attack", [(d, f, "attack", 12) for d in range(16) for f in range(12)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "fold":
            L.run_sheet(OUT, "mimic_fold", [(v, f, "fold", 24) for v in DORMANT_DIRS for f in range(24)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "dormant":
            L.run_sheet(OUT, "mimic_dormant", [(v, 0, "dormant", 1) for v in DORMANT_DIRS], pose, ["color", "shadow"], samples)
    import json
    json.dump(cam, open(os.path.join(OUT, "mimic_camera.json"), "w"))


main()
