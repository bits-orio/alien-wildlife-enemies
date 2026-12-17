# Scrap Mimic, round 3: a hermit-crab golem wearing a heap of glyph-painted
# Fulgoran panels as its shell, a violet heart burning through the seams, an
# oxide-red crusher claw and a slim teal cutter.
#   blender -b -P fl3_mimic.py -- <out_dir> preview|run|attack|fold|dormant|death ...
# Sheets: run 16 dir x 12 f, attack 16 x 12, fold 4 heap variants x 20 f,
# dormant 4 variants x 8 f (seam flicker loop), death 8 dir x 10 f.
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix, Quaternion
import fl3_lib as L

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/mimic3"
MODES = argv[1:] or ["preview"]

DORMANT_DIRS = [1, 7, 9, 15]
BODY_Z = 0.80          # standing shell centre height
FOLD_Z = 0.12          # heap: shell sits low
L1, L2 = 0.95, 1.2    # femur, tibia
A1, A2 = 0.52, 0.58    # arm: upper, fore
SHELL_C = Vector((0, -0.04, 0.0))
SHELL_R = (1.05, 0.80, 0.46)
VIOLET = (0.62, 0.36, 1.0)
WHITE_BLUE = (0.80, 0.90, 1.0)

S = L.S
LEGS = []
for side in (-1, 1):
    for k, (a, fa, rr) in enumerate(((44, 36, 1.42), (90, 90, 1.55), (136, 146, 1.42))):
        ar, far = math.radians(a), math.radians(fa)
        LEGS.append({
            "side": side, "k": k,
            "hip": Vector((side * 0.62 * math.sin(ar), 0.55 * math.cos(ar) - 0.04, -0.12)),
            "foot": Vector((side * rr * math.sin(far), rr * 0.92 * math.cos(far) - 0.04, 0.0)),
        })
for lg in LEGS:
    # alternating tripods: L-front, R-mid, L-rear vs the others
    lg["phase"] = 0.0 if ((lg["k"] % 2 == 0) == (lg["side"] < 0)) else 0.5
    lg["delay"] = [0.0, 0.1, 0.2][lg["k"]] + (0.05 if lg["side"] > 0 else 0)


def palette():
    P = {}
    P["cobalt"] = L.painted("cobalt", (0.035, 0.12, 0.42), wear=0.5, rust=0.3)
    P["cobalt2"] = L.painted("cobalt2", (0.05, 0.15, 0.36), glyph_col=(0.8, 0.55, 0.16), trim=(0.75, 0.5, 0.15), wear=0.55, rust=0.35)
    P["red"] = L.painted("red", (0.30, 0.045, 0.025), glyph_col=(0.82, 0.56, 0.16), wear=0.5, rust=0.4)
    P["red_plain"] = L.painted("red_plain", (0.28, 0.05, 0.03), wear=0.6, rust=0.45, glyphs=False)
    P["teal"] = L.painted("teal", (0.045, 0.075, 0.075), glyph_col=(0.7, 0.5, 0.18), trim=(0.62, 0.45, 0.18), wear=0.6, rust=0.3)
    P["cream"] = L.painted("cream", (0.42, 0.36, 0.26), glyph_col=(0.06, 0.12, 0.3), wear=0.6, rust=0.5)
    P["gun"] = L.metal("gun", (0.07, 0.095, 0.10), 0.4, rust=0.25)
    P["gun_dark"] = L.metal("gun_dark", (0.035, 0.045, 0.05), 0.45, rust=0.15, edge_light=0.35)
    P["rust"] = L.metal("rustm", (0.22, 0.09, 0.04), 0.8, rust=0.8, edge_light=0.2)
    P["brass"] = L.brass("brass")
    P["steel"] = L.metal("steel", (0.36, 0.37, 0.38), 0.3, rust=0.1, edge_light=0.6, grime=0.3)
    P["cable_by"] = L.cable("cable_by", (0.05, 0.12, 0.38), (0.75, 0.55, 0.08))
    P["cable_r"] = L.cable("cable_r", (0.32, 0.04, 0.03), (0.05, 0.05, 0.05), 10)
    P["hole"] = L.metal("hole", (0.01, 0.01, 0.012), 0.7, rust=0.0, edge_light=0.1)
    P["flesh"] = L.seam_glow("flesh", (0.42, 0.12, 1.0), 2.2)
    P["lens"] = L.lens("lens", (0.62, 0.32, 1.0), 6.0)
    P["arc"] = L.emissive("arc", WHITE_BLUE, 26.0, base=(0.6, 0.6, 0.8))
    P["arc_v"] = L.emissive("arc_v", (0.75, 0.5, 1.0), 18.0, base=(0.5, 0.4, 0.8))
    return P


def pick(rng, P):
    r = rng.random()
    if r < 0.42:
        return P["cobalt"] if rng.random() < 0.6 else P["cobalt2"]
    if r < 0.62:
        return P["red"] if rng.random() < 0.6 else P["red_plain"]
    if r < 0.82:
        return P["teal"]
    if r < 0.9:
        return P["cream"]
    return P["rust"]


def fib_dirs(n, seed):
    rng = random.Random(seed)
    out = []
    g = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        a = g * i + rng.uniform(-0.2, 0.2)
        out.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    return out


def poisson_dirs(seed, n_try, rmin):
    """Random directions with a minimum angular spacing rmin(dir) (radians):
    big plates on the crown, smaller ones towards the rim."""
    r = random.Random(seed)
    out = []
    for _ in range(n_try):
        z = r.uniform(-0.6, 1.0)
        a = r.uniform(0, 2 * math.pi)
        q = math.sqrt(max(0.0, 1 - z * z))
        d = Vector((q * math.cos(a), q * math.sin(a), z))
        ok = True
        for e in out:
            if d.angle(e) < 0.5 * (rmin(d) + rmin(e)):
                ok = False
                break
        if ok:
            out.append(d)
    return out


def build_shell(body, P, rng):
    surf = L.ellipsoid_fn(SHELL_C, SHELL_R, lump=0.06, seed=3.1)
    S["surf"] = surf
    # The heart-flesh under the plates: lumpy, dark, violet veins; it burns
    # through the cracks of the shell.
    fl = L.add_sphere("flesh", 1.0, SHELL_C, P["flesh"], body, seg=64, rings=32)
    for v in fl.data.vertices:
        p = surf(v.co)
        v.co = SHELL_C + (p - SHELL_C) * 0.9
    seeds = poisson_dirs(17, 4000, lambda d: 0.36 + 0.3 * max(0.0, d.z) * (0.6 + 0.4 * abs(math.sin(d.x * 7 + d.y * 5))))
    P_by = {}

    def mats_for(k):
        r = random.Random(1000 + k).random()
        d = seeds[k]
        if d.z < 0.05:
            m = P["teal"] if r < 0.55 else (P["gun"] if r < 0.75 else P["red_plain"])
        elif r < 0.44:
            m = P["cobalt"] if r < 0.28 else P["cobalt2"]
        elif r < 0.7:
            m = P["red"]
        elif r < 0.86:
            m = P["teal"]
        elif r < 0.94:
            m = P["cream"]
        else:
            m = P["rust"]
        return m, random.Random(2000 + k).randrange(16)

    def lift_for(k):
        r = random.Random(3000 + k)
        ax = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.3, 0.3))).normalized()
        return r.uniform(0.01, 0.035), ax, r.uniform(-0.06, 0.06)
    S["plates"] = L.voronoi_plates("plate", surf, SHELL_C, seeds, mats_for, body, zmin=-0.62, gap=0.055, thick=0.045,
                                   lift_for=lift_for)
    for o in S["plates"]:
        r = random.Random(o.name)
        o["jx"], o["jy"], o["jz"] = r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)
        o["layer"] = r.randrange(3)
    return surf


def on_surface(surf, d, out=0.0):
    p = surf(Vector(d))
    n = (p - SHELL_C).normalized()
    return p + n * out, n


def frame_at(p, n, along):
    """Matrix placing local +X along `along` (projected tangent), +Z on n."""
    n = Vector(n).normalized()
    x = Vector(along) - n * Vector(along).dot(n)
    x.normalize()
    y = n.cross(x)
    M = Matrix((x, y, n)).transposed().to_4x4()
    M.translation = p
    return M


def build_pile(body, P, surf):
    """Loose scrap piled on the carapace at odd angles (carried in every pose,
    so nothing pops when it wakes): breaks the tiled-dome look of the heap."""
    r = random.Random(77)
    picks = (P["cobalt"], P["red"], P["teal"], P["cobalt2"], P["cream"], P["red_plain"], P["cobalt"], P["teal"], P["red"], P["cobalt2"])
    for k in range(10):
        a = 2 * math.pi * k / 10 + r.uniform(-0.3, 0.3)
        z = r.uniform(0.15, 0.85)
        q = math.sqrt(1 - z * z)
        d = Vector((q * math.cos(a), q * math.sin(a), z))
        L.surface_panel("pile%d" % k, surf, SHELL_C, d, (r.uniform(0.38, 0.62), r.uniform(0.26, 0.44)), r.uniform(-1.2, 1.2),
                        picks[k], body, lift=r.uniform(0.05, 0.1), thick=0.035, nx=8, ny=6, curl=r.uniform(-0.04, 0.06),
                        tilt=r.uniform(0.1, 0.22), taper=r.choice((0, 0.3)), chamfer=r.choice((0, 0.5)), cell=r.randrange(16), bev=0.007)


def build_junk(body, P, rng, surf):
    # Ribbed motor drum half-sunk at the back-left (vanilla scrap's drum).
    p, n = on_surface(surf, (-0.55, -0.55, 0.62), -0.05)
    drum = L.empty("drum", body)
    drum.matrix_basis = frame_at(p, n, (0.8, -0.5, 0))
    L.add_cyl("drum_b", 0.17, 0.5, (0, 0, 0), P["gun"], seg=28, rot=(0, math.pi / 2, 0), parent=drum, bev=0.01)
    for k in range(7):
        L.add_torus("drum_r%d" % k, 0.172, 0.014, (-0.21 + k * 0.07, 0, 0), P["gun_dark"], drum, rot=(0, math.pi / 2, 0), seg=28, rseg=6)
    L.add_cyl("drum_cap", 0.12, 0.04, (0.26, 0, 0), P["brass"], seg=24, rot=(0, math.pi / 2, 0), parent=drum, bev=0.006)
    L.add_cyl("drum_hub", 0.045, 0.05, (0.29, 0, 0), P["hole"], seg=16, rot=(0, math.pi / 2, 0), parent=drum)
    # Brass pipe elbow standing out of the back-right, flanged, dark bore.
    a, _ = on_surface(surf, (0.45, -0.6, 0.55), -0.08)
    b = a + Vector((0.08, -0.05, 0.22))
    c = b + Vector((0.16, -0.08, 0.06))
    L.sweep("pipe", [a, a + Vector((0.02, 0, 0.12)), b, c], 0.055, P["brass"], body, n=16, sides=16)
    L.add_torus("pipe_fl", 0.062, 0.016, c, P["brass"], body, rot=(0, math.pi / 2 - 0.3, -0.45), seg=24, rseg=6)
    L.add_cyl("pipe_bore", 0.045, 0.02, c + Vector((0.004, -0.002, 0.001)), P["hole"], seg=16, rot=(0, math.pi / 2 - 0.3, -0.45), parent=body)
    # Second, red cable hanging off the front-left lip.
    q0, _ = on_surface(surf, (-0.6, 0.55, 0.2), 0.04)
    L.sweep("cable2", [q0, q0 + Vector((-0.12, 0.08, -0.1)), q0 + Vector((-0.14, 0.12, -0.28)), q0 + Vector((-0.08, 0.1, -0.36))],
            0.02, P["cable_r"], body, n=16, sides=8, uv_scale=(1, 4))
    # Four-hole block (vanilla scrap) on the right flank.
    p, n = on_surface(surf, (0.85, 0.05, 0.3), -0.02)
    blk = L.empty("block", body)
    blk.matrix_basis = frame_at(p, n, (0, 1, 0.3))
    L.add_box("blk_b", (0.3, 0.2, 0.12), (0, 0, 0.03), P["steel"], parent=blk, bev=0.02)
    for k in range(4):
        L.add_cyl("blk_h%d" % k, 0.03, 0.13, (-0.105 + k * 0.07, 0, 0.035), P["hole"], seg=12, parent=blk)
    # Brass caps poking out between plates.
    for k, d in enumerate(((-0.25, 0.35, 0.85), (0.6, 0.45, 0.55), (-0.8, -0.2, 0.4))):
        p, n = on_surface(surf, d, 0.0)
        cp = L.empty("capm%d" % k, body)
        cp.matrix_basis = frame_at(p, n, (1, 0, 0))
        L.add_cyl("cap%d" % k, 0.05, 0.08, (0, 0, 0.03), P["brass"], seg=18, parent=cp, bev=0.008)
        L.add_cyl("capd%d" % k, 0.025, 0.02, (0, 0, 0.075), P["hole"], seg=12, parent=cp)
    # Antenna-like bent rebar at the top: a rusty spike.
    p, n = on_surface(surf, (-0.1, -0.2, 1.0), -0.04)
    L.sweep("rebar", [p, p + Vector((0.03, -0.05, 0.18)), p + Vector((0.1, -0.12, 0.3))], lambda t: 0.018 * (1 - 0.6 * t),
            P["rust"], body, n=10, sides=6)


def build_face(body, P):
    # A narrow visor slit under the front lip: three violet lenses in dark
    # sockets, asymmetric (one big, two small), and two mandible plates.
    surf = S["surf"]
    p, n = on_surface(surf, (0, 1.0, -0.12), -0.06)
    face = L.empty("face", body)
    face.matrix_basis = frame_at(p, Vector((0, 1, 0.1)), (1, 0, 0))
    L.sweep("slot", [(-0.26, 0, 0.0), (0, 0.03, 0.01), (0.26, 0, 0.0)], 0.06, P["gun_dark"], face, n=12, sides=12, flat=0.5)
    S["lenses"] = []
    for k, (x, z, r) in enumerate(((-0.1, 0.005, 0.045), (0.05, 0.0, 0.026), (0.13, -0.005, 0.02))):
        e = L.add_sphere("lens%d" % k, r, (x, 0.035, z), P["lens"], face, seg=16, rings=8, scale=(1, 0.6, 0.75))
        L.add_torus("bez%d" % k, r * 1.1, 0.007, (x, 0.03, z), P["brass"], face, rot=(math.pi / 2, 0, 0), seg=18, rseg=6)
        S["lenses"].append(e)
    for s in (-1, 1):
        L.sweep("mand%d" % s, [(s * 0.06, 0.02, -0.05), (s * 0.13, 0.06, -0.12), (s * 0.09, 0.1, -0.18)],
                lambda t: 0.035 * (1 - 0.7 * t), P["teal"], face, n=10, sides=10, flat=0.45)


def build_underbody(body, P):
    ub = L.add_sphere("under", 1.0, (0, 0.0, -0.18), P["gun"], body, seg=32, rings=16, scale=(0.62, 0.7, 0.22))
    L.bevel(ub, 0.01, 1, 40)
    for k in range(5):
        y = -0.42 + k * 0.2
        L.add_torus("rib%d" % k, 0.5 * math.sqrt(max(0.1, 1 - (y / 0.75) ** 2)), 0.022, (0, y, -0.2), P["gun_dark"], body,
                    rot=(math.pi / 2, 0, 0), seg=28, rseg=6)


def leg_geo(i, lg, P, rng):
    s = lg["side"]
    fem = L.empty("femur%d" % i)
    tib = L.empty("tibia%d" % i)
    # Femur: squarish tapering beam with an arch, armour sleeve on top.
    L.sweep("fb%d" % i, [(0, 0, 0), (L1 * 0.35, 0, 0.035), (L1 * 0.7, 0, 0.03), (L1, 0, 0)],
            lambda t: 0.085 - 0.022 * t, P["gun"], fem, n=14, sides=14, power=3.0, flat=0.85)
    sm = rng.choice((P["teal"], P["gun"], P["red_plain"], P["teal"]))
    sl = L.sweep("fs%d" % i, [(0.08, 0, 0.0), (L1 * 0.45, 0, 0.045), (L1 * 0.82, 0, 0.03)],
                 lambda t: 0.11 - 0.028 * t, sm, fem, n=12, sides=16, power=2.6, flat=0.9,
                 bulge=lambda t, a: 1.0 if math.sin(a) > -0.15 else 0.6)
    L.bevel(sl, 0.006, 2, 30)
    L.add_cyl("fp%d" % i, 0.022, L1 * 0.5, (L1 * 0.4, 0, -0.075), P["gun_dark"], seg=12, rot=(0, math.pi / 2, 0), parent=fem)
    L.add_cyl("fr%d" % i, 0.012, L1 * 0.36, (L1 * 0.78, 0, -0.075), P["steel"], seg=10, rot=(0, math.pi / 2, 0), parent=fem)
    L.add_cyl("hipc%d" % i, 0.09, 0.07, (0.0, 0, 0), P["brass"], seg=20, rot=(0, math.pi / 2, 0), parent=fem, bev=0.008)
    # Knee: a fat hinge drum with brass caps and bolts.
    L.add_cyl("kn%d" % i, 0.075, 0.16, (L1, 0, 0), P["gun_dark"], seg=20, rot=(math.pi / 2, 0, 0), parent=fem, bev=0.01)
    for q in (-1, 1):
        L.add_cyl("kc%d%d" % (i, q), 0.05, 0.025, (L1, q * 0.085, 0), P["brass"], seg=18, rot=(math.pi / 2, 0, 0), parent=fem, bev=0.005)
    # Tibia: long tapering blade with a slight S, collars, worn spike tip.
    L.sweep("tb%d" % i, [(0, 0, 0), (L2 * 0.3, 0, 0.02), (L2 * 0.7, 0, -0.01), (L2 - 0.1, 0, 0)],
            lambda t: 0.068 * (1 - 0.7 * t), P["gun"], tib, n=16, sides=12, power=2.4, flat=0.8)
    tm = rng.choice((P["gun_dark"], P["teal"], P["gun_dark"]))
    ts = L.sweep("ts%d" % i, [(0.06, 0, 0.0), (L2 * 0.25, 0, 0.022), (L2 * 0.46, 0, 0.012)],
                 lambda t: 0.082 - 0.022 * t, tm, tib, n=10, sides=14, power=2.6, flat=0.85,
                 bulge=lambda t, a: 1.0 if math.sin(a) > -0.2 else 0.62)
    L.bevel(ts, 0.005, 2, 30)
    for k, x in enumerate((0.5, 0.62)):
        r = 0.058 * (1 - 0.68 * x / L2) + 0.01
        L.add_torus("tc%d_%d" % (i, k), r, 0.012, (L2 * x, 0, 0.0), P["brass"], tib, rot=(0, math.pi / 2, 0), seg=18, rseg=6)
    L.add_cyl("tip%d" % i, 0.022, 0.16, (L2 - 0.06, 0, 0), P["steel"], seg=10, r2=0.002, rot=(0, math.pi / 2, 0), parent=tib)
    lg["fem"], lg["tib"] = fem, tib


def arm_geo(s, P):
    a = {"side": s}
    big = s > 0
    a["sh"] = Vector((s * (0.44 if big else 0.4), 0.5, -0.12))
    up = L.empty("uarm%d" % s)
    fo = L.empty("farm%d" % s)
    hand = L.empty("hand%d" % s)
    jaw = L.empty("jaw%d" % s, hand)
    r0 = 0.095 if big else 0.065
    sk = P["red"] if big else P["teal"]
    L.add_sphere("shd%d" % s, r0 * 1.15, (0, 0, 0), P["gun_dark"], up, seg=18, rings=10)
    L.sweep("ua%d" % s, [(0, 0, 0), (A1 * 0.5, 0, 0.03), (A1, 0, 0)], lambda t: r0 * (1 - 0.15 * t), P["gun"], up, n=12, sides=14, power=2.6)
    sl = L.sweep("uas%d" % s, [(0.06, 0, 0), (A1 * 0.5, 0, 0.04), (A1 * 0.88, 0, 0.02)], lambda t: r0 * 1.22, sk, up, n=10, sides=16,
                 power=2.8, bulge=lambda t, ang: 1.0 if math.sin(ang) > -0.3 else 0.7)
    L.bevel(sl, 0.006, 2, 30)
    L.add_cyl("el%d" % s, r0 * 0.95, r0 * 1.9, (A1, 0, 0), P["gun_dark"], seg=20, rot=(math.pi / 2, 0, 0), parent=up, bev=0.01)
    L.add_cyl("elc%d" % s, r0 * 0.6, r0 * 2.2, (A1, 0, 0), P["brass"], seg=16, rot=(math.pi / 2, 0, 0), parent=up, bev=0.005)
    # Forearm thickens towards the hand.
    r1 = 0.08 if big else 0.055
    L.sweep("fa%d" % s, [(0, 0, 0), (A2 * 0.5, 0, 0.02), (A2, 0, 0)], lambda t: r1 * (1 + 0.45 * t), sk, fo, n=12, sides=16, power=2.4)
    for k in range(3):
        L.add_torus("fab%d%d" % (s, k), r1 * (1.05 + 0.18 * k), 0.012, (0.12 + k * 0.13, 0, 0), P["brass"], fo,
                    rot=(0, math.pi / 2, 0), seg=20, rseg=6)
    if big:
        # Crusher chela: a swollen, laterally flattened palm running into the
        # fixed finger, a hinged dactyl on top, brass teeth on both.
        L.add_torus("wring", 0.085, 0.02, (0.02, 0, 0), P["brass"], hand, rot=(0, math.pi / 2, 0), seg=20, rseg=6)
        L.sweep("palm", [(0, 0, 0), (0.12, 0, 0.012), (0.26, 0, 0.0), (0.34, 0, -0.03)],
                lambda t: 0.07 + 0.05 * math.sin(math.pi * min(1.0, t * 1.15)), P["red"], hand, n=16, sides=18, flat=1.45, power=2.2)
        L.sweep("pollex", [(0.3, 0, -0.06), (0.42, 0, -0.08), (0.55, 0, -0.06), (0.64, 0, -0.01)],
                lambda t: 0.055 * (1 - 0.82 * t), P["red"], hand, n=14, sides=12, flat=1.35, power=2.2)
        for k in range(4):
            L.add_cyl("lt%d" % k, 0.014, 0.05, (0.38 + k * 0.065, 0, -0.03 - 0.004 * k), P["brass"], seg=8, r2=0.004, parent=hand)
        L.sweep("dactyl", [(0.0, 0, 0.0), (0.14, 0, 0.04), (0.28, 0, 0.02), (0.38, 0, -0.05)],
                lambda t: 0.05 * (1 - 0.8 * t), P["gun_dark"], jaw, n=14, sides=12, flat=1.35, power=2.2)
        for k in range(3):
            L.add_cyl("ut%d" % k, 0.013, 0.045, (0.12 + k * 0.075, 0, -0.025), P["brass"], seg=8, r2=0.004, rot=(math.pi, 0, 0), parent=jaw)
        L.add_cyl("hinge", 0.04, 0.14, (0, 0, 0), P["brass"], seg=18, rot=(math.pi / 2, 0, 0), parent=jaw, bev=0.006)
        jaw.location = (0.27, 0, 0.1)
    else:
        # Cutter: two thin scissor blades with gold edges.
        L.sweep("cpalm", [(0, 0, 0), (0.12, 0, 0)], 0.07, P["teal"], hand, n=6, sides=14, power=2.6)
        L.sweep("blade1", [(0.08, 0, -0.01), (0.25, 0, -0.03), (0.42, 0, 0.0)], lambda t: 0.06 * (1 - 0.85 * t), P["steel"], hand,
                n=12, sides=12, power=3.0, flat=0.3, up=(0, 1, 0))
        L.sweep("blade2", [(0.0, 0, 0.0), (0.18, 0, 0.03), (0.34, 0, 0.0)], lambda t: 0.05 * (1 - 0.85 * t), P["brass"], jaw,
                n=12, sides=12, power=3.0, flat=0.3, up=(0, 1, 0))
        jaw.location = (0.08, 0, 0.02)
    a.update({"up": up, "fo": fo, "hand": hand, "jaw": jaw, "big": big})
    return a


def build_arcs(body, P):
    """Arc filaments that crawl over the plates (aggressive state)."""
    S["arcs"] = []
    for k in range(10):
        o = L.sweep("arc%d" % k, [(0, 0, 0), (0.1, 0, 0), (0.2, 0, 0), (0.3, 0, 0)], 0.006, P["arc"], body, n=24, sides=5, cap=False)
        o.hide_render = True
        o["keep"] = True
        S["arcs"].append(o)
    S["arc_rng"] = random.Random(5)


def arc_path(rng, surf, d0, length, out=0.03, jag=0.035, n=24):
    d0 = Vector(d0).normalized()
    ax = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).cross(d0).normalized()
    pts = []
    for i in range(n):
        t = i / (n - 1)
        d = Quaternion(ax, length * t) @ d0
        p, nn = on_surface(surf, d, out + rng.uniform(0, 0.02))
        tang = ax.cross(nn).normalized()
        p += tang * rng.uniform(-jag, jag) + nn * rng.uniform(-0.01, 0.015)
        pts.append(p)
    return pts


def set_arc(o, pts):
    me = o.data
    sides = 5
    path = L.catmull(pts, len(me.vertices) // sides)
    # rebuild ring vertices around the new path (keeps topology)
    import bmesh
    n = len(path)
    for i, p in enumerate(path):
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        side = tan.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = tan.cross(Vector((0, 1, 0)))
        side.normalize()
        nrm = side.cross(tan).normalized()
        r = 0.006 * (0.6 + 0.8 * math.sin(math.pi * i / (n - 1)))
        for k in range(sides):
            a = 2 * math.pi * k / sides
            me.vertices[i * sides + k].co = p + side * math.cos(a) * r + nrm * math.sin(a) * r
    me.update()


def show_arcs(count, seed, charge=None):
    rng = random.Random(seed)
    surf = S["surf"]
    for k, o in enumerate(S["arcs"]):
        if k < count:
            d0 = Vector((rng.uniform(-1, 1), rng.uniform(-0.8, 0.9), rng.uniform(0.0, 1.0)))
            set_arc(o, arc_path(rng, surf, d0, rng.uniform(0.35, 0.8)))
            o.hide_render = False
        else:
            o.hide_render = True


def build():
    sc = L.reset(128)
    P = palette()
    S["P"] = P
    rng = random.Random(7)
    root = L.empty("root")
    body = L.empty("body", root)
    S["root"], S["body"] = root, body
    surf = build_shell(body, P, rng)
    build_junk(body, P, rng, surf)
    build_pile(body, P, surf)
    build_face(body, P)
    build_underbody(body, P)
    for i, lg in enumerate(LEGS):
        leg_geo(i, lg, P, rng)
        lg["fem"].parent = root
        lg["tib"].parent = root
    S["arms"] = [arm_geo(s, P) for s in (-1, 1)]
    for a in S["arms"]:
        for k in ("up", "fo", "hand"):
            a[k].parent = root
    build_arcs(body, P)
    # discharge flash at the crusher tip (attack only)
    S["flash"] = L.add_sphere("flash", 0.09, (0.55, 0, -0.03), P["arc"], S["arms"][1]["hand"], seg=16, rings=8)
    S["flash"].hide_render = True
    S["flash"]["keep"] = True
    fl = bpy.data.lights.new("flashl", "POINT")
    fl.energy = 0
    fl.color = WHITE_BLUE
    fl.shadow_soft_size = 0.1
    flo = bpy.data.objects.new("flashl", fl)
    L.link(flo, None, S["arms"][1]["hand"])
    flo.location = (0.5, 0, 0.1)
    S["flash_light"] = fl
    heart = bpy.data.lights.new("heart", "POINT")
    heart.energy = 0
    heart.color = VIOLET
    heart.shadow_soft_size = 0.3
    ho = bpy.data.objects.new("heart", heart)
    L.link(ho, None, body)
    ho.location = (0, 0.6, -0.15)
    S["heart_light"] = heart
    return sc


# ── posing ─────────────────────────────────────────────────────────────────
def body_matrix(z, y=0.0, pitch=0.0, roll=0.0, yaw=0.0, x=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y")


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


def seg(pos, psi, e, roll=0.0):
    return Matrix.Translation(pos) @ Matrix.Rotation(psi, 4, "Z") @ Matrix.Rotation(-e, 4, "Y") @ Matrix.Rotation(roll, 4, "X")


def angle_lerp(a, b, t):
    while b - a > math.pi:
        b -= 2 * math.pi
    while a - b > math.pi:
        b += 2 * math.pi
    return a + (b - a) * t


def place_leg(lg, Bm, foot_w, fold):
    """Legs live in root space; hips ride the body. fold: 0 standing, 1 the
    heap pose (femur flat and out under the rim, tibia folded back under)."""
    hip = Bm @ lg["hip"]
    psi, e1, e2 = ik2(hip, Vector(foot_w), L1, L2)
    psi_t = psi
    if fold > 0:
        s = lg["side"]
        out = math.atan2(lg["hip"].y * 1.4, lg["hip"].x)
        psi = angle_lerp(psi, out, fold)
        e1 = L.lerp(e1, math.radians(-30), fold)
        psi_t = angle_lerp(psi_t, out + s * 0.4, fold)
        e2 = L.lerp(e2, math.radians(-50), fold)
    sf, st = L.lerp(1, 0.28, fold), L.lerp(1, 0.2, fold)
    lg["fem"].matrix_basis = seg(hip, psi, e1) @ Matrix.Diagonal((sf, 1, 1, 1))
    knee = hip + Vector((math.cos(psi) * math.cos(e1), math.sin(psi) * math.cos(e1), math.sin(e1))) * L1 * sf
    lg["tib"].matrix_basis = seg(knee, psi_t, e2) @ Matrix.Diagonal((st, 1, 1, 1))


def place_arm(a, Bm, wrist_w, open_amt, pitch, fold):
    sh = Bm @ a["sh"]
    w = Vector(wrist_w)
    if fold > 0:
        s = a["side"]
        w = w.lerp(Bm @ Vector((s * 0.5, 0.9, -0.3)), fold)
    psi, e1, e2 = ik2(sh, w, A1, A2)
    sa = L.lerp(1, 0.45, fold)
    a["up"].matrix_basis = seg(sh, psi, e1) @ Matrix.Diagonal((sa, 1, 1, 1))
    el = sh + Vector((math.cos(psi) * math.cos(e1), math.sin(psi) * math.cos(e1), math.sin(e1))) * A1 * sa
    a["fo"].matrix_basis = seg(el, psi, e2) @ Matrix.Diagonal((sa, 1, 1, 1))
    wr = el + Vector((math.cos(psi) * math.cos(e2), math.sin(psi) * math.cos(e2), math.sin(e2))) * A2 * sa
    a["hand"].matrix_basis = seg(wr, psi, e2 + pitch) @ Matrix.Scale(a["hand"].get("scale", 1.0), 4)
    base = Matrix.Translation(a["jaw"].location.copy() if "jaw_loc" not in a else a["jaw_loc"])
    a.setdefault("jaw_loc", a["jaw"].location.copy())
    a["jaw"].matrix_basis = Matrix.Translation(a["jaw_loc"]) @ Matrix.Rotation(-open_amt, 4, "Y")


def place_plates(fold, seed=0):
    for o in S.get("plates", []):
        p0 = Vector(o["p0"])
        n = Vector(o["n"])
        q0 = Quaternion(o["base_q"])
        if fold <= 0:
            o.location, o.rotation_quaternion = p0, q0
            continue
        # slump: plates rotate loose and sag outwards
        q = Quaternion(n, fold * 0.6 * o["jz"]) @ Quaternion(Vector((1, 0, 0)), fold * 0.42 * o["jx"]) @ Quaternion(Vector((0, 1, 0)), fold * 0.42 * o["jy"])
        o.location = p0 + n * (0.04 * fold * (1 + o["layer"])) + Vector((0, 0, -0.06 * fold * max(0.0, -n.z + 0.3)))
        o.rotation_quaternion = q @ q0


def set_glow(level, flash=0.0):
    P = S["P"]
    L.set_strength(P["flesh"], 2.2 * level)
    L.set_strength(P["lens"], 6.0 * min(1.5, level))
    S["heart_light"].energy = 18.0 * level
    S["flash_light"].energy = 60.0 * flash
    S["flash"].hide_render = flash < 0.3


def pose(d, f, anim, nframes):
    S["root"].matrix_basis = Matrix.Rotation(-2 * math.pi * d / 16, 4, "Z")
    t = f / nframes
    if anim == "run":
        Bm = body_matrix(BODY_Z + 0.035 * math.cos(4 * math.pi * t), 0.0, math.radians(2.5) * math.sin(2 * math.pi * t),
                         math.radians(3) * math.sin(2 * math.pi * t))
        S["body"].matrix_basis = Bm
        stride, lift = 0.34, 0.26
        for lg in LEGS:
            ph = (t + lg["phase"]) % 1.0
            if ph < 0.5:
                off, z = stride * (1 - 4 * ph), 0.0
            else:
                q = (ph - 0.5) / 0.5
                off, z = -stride + 2 * stride * L.smooth(q), lift * math.sin(math.pi * q)
            place_leg(lg, Bm, lg["foot"] + Vector((0, off, z)), 0)
        for a in S["arms"]:
            s = a["side"]
            sw = 0.05 * math.sin(2 * math.pi * t + (0 if s < 0 else math.pi))
            place_arm(a, Bm, (s * 0.56, 1.3 + sw, 0.36 + 0.03 * math.cos(2 * math.pi * t)), 0.2 if a["big"] else 0.15,
                      math.radians(-25), 0)
        place_plates(0)
        set_glow(1.0 + 0.25 * math.sin(2 * math.pi * t * 2))
        show_arcs(2 + (f % 3), 100 + d * 37 + f)
    elif anim == "attack":
        # crusher rises with a charge (0-0.5), slams (0.5-0.62), discharge, recovers
        if t < 0.5:
            k = L.smooth(t / 0.5)
            lunge, pitch = -0.08 * k, math.radians(-9) * k
            wy, wz, op, pr = L.lerp(1.12, 0.95, k), L.lerp(0.42, 1.25, k), L.lerp(0.2, 0.9, k), L.lerp(-25, 35, k)
            flash = 0.0
            charge = k
        elif t < 0.62:
            k = L.smooth((t - 0.5) / 0.12)
            lunge, pitch = L.lerp(-0.08, 0.18, k), L.lerp(math.radians(-9), math.radians(9), k)
            wy, wz, op, pr = L.lerp(0.95, 1.45, k), L.lerp(1.25, 0.14, k), L.lerp(0.9, 0.0, k), L.lerp(35, -40, k)
            flash = k
            charge = 1.0
        elif t < 0.75:
            lunge, pitch, wy, wz, op, pr = 0.18, math.radians(9), 1.45, 0.14, 0.0, -40
            flash = 1.0 - (t - 0.62) / 0.13
            charge = 0.3
        else:
            k = L.smooth((t - 0.75) / 0.25)
            lunge, pitch = L.lerp(0.18, 0.0, k), L.lerp(math.radians(9), 0, k)
            wy, wz, op, pr = L.lerp(1.45, 1.12, k), L.lerp(0.14, 0.42, k), L.lerp(0.0, 0.2, k), L.lerp(-40, -25, k)
            flash, charge = 0.0, 0.0
        Bm = body_matrix(BODY_Z - 0.06 * abs(pitch) * 4, lunge, pitch)
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            place_leg(lg, Bm, lg["foot"], 0)
        for a in S["arms"]:
            s = a["side"]
            if a["big"]:
                place_arm(a, Bm, (s * 0.42, wy, wz), op, math.radians(pr), 0)
            else:
                place_arm(a, Bm, (s * 0.52, 1.05, 0.48 + 0.1 * charge), 0.3 * charge, math.radians(-20), 0)
        place_plates(0)
        set_glow(1.0 + 0.8 * charge + 1.2 * flash, flash)
        show_arcs(3 + int(5 * charge), 900 + d * 41 + f)
    elif anim in ("fold", "dormant"):
        # fold: t=0 heap, t=1 standing (the run frame-0 pose)
        tt = 0.0 if anim == "dormant" else f / (nframes - 1)
        rise = L.smooth((tt - 0.18) / 0.55)
        fold = 1 - rise
        shudder = 0.03 * math.sin(tt * 40) * (1 if 0.05 < tt < 0.25 else 0)
        z = L.lerp(FOLD_Z, BODY_Z, rise) + shudder
        Bm = body_matrix(z, 0, math.radians(-6) * fold, math.radians(8) * fold, math.radians(12) * fold)
        S["body"].matrix_basis = Bm @ Matrix.Diagonal((L.lerp(1.22, 1.0, rise), L.lerp(1.12, 1.0, rise), L.lerp(0.5, 1.0, rise), 1))
        for lg in LEGS:
            lf = 1 - L.smooth((tt - 0.15 - lg["delay"]) / 0.45)
            place_leg(lg, Bm, lg["foot"], lf)
        for a in S["arms"]:
            s = a["side"]
            af = 1 - L.smooth((tt - 0.45) / 0.4)
            place_arm(a, Bm, (s * 0.5, 1.12, 0.45), 0.15 + 0.5 * math.sin(math.pi * L.smooth((tt - 0.55) / 0.45)),
                      math.radians(-25), af)
        place_plates(fold)
        if anim == "dormant":
            # flicker loop: a faint seam spark on frames 2-3 and 6
            lvl = {3: 0.12, 4: 0.05}.get(f, 0.0)
            set_glow(lvl)
            show_arcs(1 if f == 3 else 0, 300 + d * 7 + f)
        else:
            set_glow(L.smooth((tt - 0.3) / 0.5) + 0.8 * math.exp(-((tt - 0.75) / 0.08) ** 2))
            show_arcs(int(4 * L.smooth((tt - 0.4) / 0.4)), 500 + d * 7 + f)
    elif anim == "death":
        # legs buckle outward, shell drops and tilts, plates pop, glow flares and dies
        k = L.smooth(t / 0.55)
        z = L.lerp(BODY_Z, FOLD_Z - 0.06, k)
        Bm = body_matrix(z, 0.05 * k, math.radians(14) * k, math.radians(-10) * k, 0)
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            s = lg["side"]
            splay = lg["foot"] + Vector((s * 0.35 * k, 0.15 * k * (1 if lg["foot"].y > 0 else -1), 0))
            place_leg(lg, Bm, splay, 0)
        for a in S["arms"]:
            s = a["side"]
            place_arm(a, Bm, (s * 0.62, L.lerp(1.12, 1.05, k), L.lerp(0.42, 0.06, k)), L.lerp(0.2, 0.7, k), math.radians(-25 - 30 * k), 0)
        place_plates(L.smooth(t / 0.4) * 1.6)
        flare = math.exp(-((t - 0.18) / 0.1) ** 2) * 2.0
        set_glow(max(0.0, (1 - L.smooth(t / 0.7))) + flare)
        show_arcs(int(6 * math.exp(-((t - 0.2) / 0.15) ** 2)), 700 + d * 7 + f)


def freeze():
    """run/attack never move plates: bake the static parts per node."""
    anim = {S["root"], S["body"]}
    for lg in LEGS:
        anim |= {lg["fem"], lg["tib"]}
    for a in S["arms"]:
        anim |= {a["up"], a["fo"], a["hand"], a["jaw"]}
    place_plates(0)
    bpy.context.view_layer.update()
    L.merge_static(anim)
    S["plates"] = []


CAM = (5.2, 5.0, 0.95)


def main():
    build()
    os.makedirs(OUT, exist_ok=True)
    cam = L.camera(*CAM)
    json.dump(cam, open(os.path.join(OUT, "mimic_camera.json"), "w"))
    if not any(m in ("fold", "dormant", "death", "preview") for m in MODES):
        freeze()
    samples = {"color": 128, "shadow": 24, "glow": 48}
    for mode in MODES:
        if mode == "preview":
            fr = [(d, 0, "run", 12) for d in (0, 2, 4, 6, 8, 10, 12, 14)]
            fr += [(9, f, "fold", 20) for f in (0, 5, 9, 13, 16, 19)]
            fr += [(5, f, "attack", 12) for f in (0, 3, 6, 7, 9)]
            fr += [(6, f, "death", 10) for f in (0, 3, 9)]
            L.run_sheet(OUT, "mimic_prev", [(i, 0) + x for i, x in enumerate(fr)],
                        lambda i, z, d, f, a, n: pose(d, f, a, n), ["color"] + (["glow"] if os.environ.get("FL_PREV_GLOW") else []), samples)
        elif mode == "run":
            L.run_sheet(OUT, "mimic_run", [(d, f, "run", 12) for d in range(16) for f in range(12)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "attack":
            L.run_sheet(OUT, "mimic_attack", [(d, f, "attack", 12) for d in range(16) for f in range(12)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "fold":
            L.run_sheet(OUT, "mimic_fold", [(v, f, "fold", 20) for v in DORMANT_DIRS for f in range(20)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "dormant":
            L.run_sheet(OUT, "mimic_dormant", [(v, f, "dormant", 8) for v in DORMANT_DIRS for f in range(8)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "death":
            L.run_sheet(OUT, "mimic_death", [(d, f, "death", 10) for d in range(0, 16, 2) for f in range(10)], pose, ["color", "shadow", "glow"], samples)


main()
