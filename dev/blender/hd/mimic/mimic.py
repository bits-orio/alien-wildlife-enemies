# Scrap Mimic, HD detail round (see ../../HD-SPEC.md, ../../DETAIL-METHOD.md).
# A crab golem whose back IS a heap of vanilla Fulgoran scrap: painted panels
# with gold glyphs, gunmetal armour, rust sheet, a tyre, a motor drum, a drill
# bit, hose and pipe. Folded, it is a scrap pile: the body sits on the ground,
# the legs tuck under a skirt of hinged scrap that lies out on the floor, the
# eye stalks sink, the claws fold in front like more junk, and the paint is
# plain (no foil). Awake, the skirt swings up, six plated legs with hydraulic
# pistons lift it, a heavy crusher claw and a cutter unfold, the foil and the
# neochrome come alive and the violet heart burns through the gaps. Mad: arcs
# crawl over the plates (mad glow layer only).
#   blender -b -P mimic.py -- <out_dir> <job> [samples]
# jobs: look | review | run | attack | fold | dormant | death
# Raw frames: <out>/mimic_<anim>_<pass>_<dd>_<ff>.png (+ mimic_camera.json)
import sys, os, math, random, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Matrix, Quaternion, noise as mnoise
import mlib as L
import scrap as X

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/mimic-hd"
JOB = argv[1] if len(argv) > 1 else "look"
SAMPLES = int(argv[2]) if len(argv) > 2 else 160

# frame counts (the video-memory option the user picks sets these)
N_RUN, N_ATTACK, N_FOLD, N_DEATH = (int(os.environ.get(k, v)) for k, v in
                                    (("MIM_RUN", 8), ("MIM_ATTACK", 10), ("MIM_FOLD", 16), ("MIM_DEATH", 8)))
ATTACK_DIRS = int(os.environ.get("MIM_ATTACK_DIRS", "16"))
DORMANT_DIRS = [1, 7, 9, 15]          # four heap variants: the facings scripts/creatures/fulgora.lua expects
BODY_Z = 0.52                          # chassis underside when standing
FOLD_Z = 0.06                          # ... when folded on the ground
L1, L2 = 0.62, 0.70                    # femur, tibia (+dactyl)
A1, A2 = 0.36, 0.40                    # arm: upper, fore
HX, HY = 0.92, 0.74                    # heap half extents (body frame)
STRIDE = 0.16
S = {}
SIZE = float(os.environ.get("MIM_SIZE", "1.3"))   # whole creature, in game tiles per model unit


# ── heap surface ───────────────────────────────────────────────────────────
def heap_h(x, y):
    q = (x / HX) ** 2 + (y / HY) ** 2
    lump = 0.05 * mnoise.noise(Vector((x * 2.3 + 3.1, y * 2.3, 0.7)))
    # crown pushed back-left of centre: an irregular pile, not a dome
    q2 = ((x + 0.1) / HX) ** 2 + ((y + 0.08) / HY) ** 2
    if q < 1:
        return 0.44 + 0.34 * max(0.0, 1 - q2) ** 0.7 + 0.06 * (1 - q) + lump * (1 - q)
    return 0.44 - (q - 1) * 0.6


def heap_n(x, y):
    e = 0.02
    dx = (heap_h(x + e, y) - heap_h(x - e, y)) / (2 * e)
    dy = (heap_h(x, y + e) - heap_h(x, y - e)) / (2 * e)
    return Vector((-dx, -dy, 1)).normalized()


def put(o, x, y, spin, tilt=0.0, tilt_dir=0.0, sink=0.0, lift=0.0):
    """Place piece o on the heap at (x, y): its +Z on the heap normal, tilted
    by `tilt` towards `tilt_dir`, spun by `spin` about the normal."""
    n = heap_n(x, y)
    tilt *= 0.65          # pieces mostly follow the mound: the heap keeps one lit side
    if tilt:
        ax = Vector((math.cos(tilt_dir), math.sin(tilt_dir), 0)).cross(n)
        if ax.length > 1e-4:
            n = Quaternion(ax.normalized(), tilt) @ n
    R = X.frame_from(n, (math.cos(spin), math.sin(spin), 0))
    p = Vector((x, y, heap_h(x, y))) + n * (lift - sink)
    X.place(o, p, R)
    return o


# ── build ──────────────────────────────────────────────────────────────────
def build_chassis(body, P):
    # carapace: a flat superellipsoid shell, dark gunmetal
    c = L.add_sphere("Chassis", 1.0, (0, 0, 0.30), P["gun_d"], body, seg=48, rings=24, scale=(0.80, 0.68, 0.30))
    L.bevel(c, 0.01, 1, 40)
    # belly: crab's folded abdomen plates (seen from the front-low view)
    for k in range(5):
        y = 0.28 - k * 0.15
        w = 0.36 * math.sqrt(max(0.15, 1 - ((y + 0.05) / 0.62) ** 2))
        b = L.sweep("Belly%d" % k, [(-w, y, 0.06), (0, y - 0.02, 0.03), (w, y, 0.06)], 0.07, P["gun"], body,
                    n=10, sides=12, power=3.0, flat=0.35)
    # rim armour band: plates around the chassis edge, overlapping
    for k in range(18):
        a = 2 * math.pi * k / 18
        if abs(math.sin(a / 2 - math.pi / 4)) < 0.01:
            pass
        x, y = 0.80 * math.cos(a), 0.68 * math.sin(a)
        n = Vector((x / 0.8 ** 2, y / 0.68 ** 2, 0.25)).normalized()
        pl = X.panel("RimPlate%d" % k, 0.26, 0.17, P["gun"] if k % 3 else P["gun_d"], body, thick=0.025, bend=3.0,
                     torn=0.05, seed=k, nx=8, ny=6, bev=0.005)
        X.place(pl, Vector((x, y, 0.27)), X.frame_from(n, (-math.sin(a), math.cos(a), 0)))
        for s in (-1, 1):
            bt = X.bolt("RimBolt%d_%d" % (k, s), 0.014, P["steel"], pl)
            bt.location = (s * 0.09, 0.04, 0.004)


def build_heart(body, P):
    """Violet heart-flesh deep under the heap: shows only in the gaps."""
    import bmesh
    bm = bmesh.new()
    n = 32
    vs = {}
    for j in range(n + 1):
        for i in range(n + 1):
            x = (i / n - 0.5) * 2 * HX * 0.7
            y = (j / n - 0.5) * 2 * HY * 0.7
            vs[i, j] = bm.verts.new((x, y, heap_h(x, y) - 0.16))
    for j in range(n):
        for i in range(n):
            x = ((i + 0.5) / n - 0.5) * 2 * HX * 0.7
            y = ((j + 0.5) / n - 0.5) * 2 * HY * 0.7
            if (x / HX) ** 2 + (y / HY) ** 2 < 0.45:
                bm.faces.new((vs[i, j], vs[i + 1, j], vs[i + 1, j + 1], vs[i, j + 1]))
    L.mesh_obj("HeartFlesh", bm, P["heart"], body)


def build_heap(body, P):
    """Few, big, chunky pieces like vanilla's piles: dark armour casings make
    the bulk, a handful of painted glyph panels, rust sheet, hero junk."""
    rng = random.Random(23)
    k = [0]

    def pnl(w, h, m, x, y, spin, tilt=0.0, td=0.0, bend=None, fold=None, torn=0.14, thick=0.05, lift=0.02, nubs=0):
        k[0] += 1
        o = X.panel("Panel%02d" % k[0], w, h, m, body, thick=thick, bend=bend if bend is not None else rng.uniform(-0.8, 1.6),
                    fold=fold, torn=torn, cell=rng.randrange(16), seed=k[0] * 7, nx=22, ny=16, bev=0.009,
                    rivet_mat=P["gun_d"] if m is not P["rust"] else None, rivets=rng.choice((2, 3, 4)))
        put(o, x, y, spin, tilt, td, 0.0, lift)
        for i in range(nubs):
            nb = X.bolt("Panel%02dNub%d" % (k[0], i), 0.032, P["gold"], o)
            nb.location = (w * (0.3 - 0.14 * i), -h * 0.32, 0.012)
        return o

    def casing(r, sa, sb, x, y, spin, tilt, td, m=None, lift=0.0):
        k[0] += 1
        o = X.shell_piece("Casing%02d" % k[0], r, sa, sb, m or P["gun"], body, thick=0.06, seed=k[0], squash=(1, 1, 1.35), n=20,
                          ridge_mat=P["gun_d"] if k[0] % 3 else P["steel"])
        put(o, x, y, spin, tilt, td, 0.04, lift)
        return o

    # the outer slope, back to front (so front pieces overlap): big pieces
    # leaning outward like shingles
    ring1 = [  # angle deg (0 = east, 90 = north/back), kind
        (100, "casing"), (140, "blue"), (60, "rust"), (180, "rust"), (20, "casing"), (215, "red"),
        (-20, "blue"), (250, "casing"), (-60, "red"), (-100, "rust"), (-140, "blue2")]
    for i, (deg, kind) in enumerate(ring1):
        a = math.radians(deg + rng.uniform(-8, 8))
        rf = rng.uniform(0.66, 0.8)
        x, y = HX * rf * math.cos(a), HY * rf * math.sin(a)
        spin = a + math.pi / 2 + rng.uniform(-0.4, 0.4)
        if kind == "casing":
            casing(rng.uniform(0.42, 0.52), rng.uniform(1.0, 1.25), rng.uniform(0.8, 1.0), x, y, spin, rng.uniform(0.15, 0.35), a,
                   P["gun"] if i % 2 else P["gun_d"])
        elif kind == "rust":
            pnl(rng.uniform(0.5, 0.6), rng.uniform(0.36, 0.42), P["rust"], x, y, spin, 0.3, a, bend=0.5, fold=(0.62, 0.9), thick=0.035)
        else:
            pnl(rng.uniform(0.52, 0.64), rng.uniform(0.36, 0.44), P[kind], x, y, spin, rng.uniform(0.15, 0.4), a,
                nubs=2 if kind == "red" else 0)
    # mid ring and crown
    casing(0.5, 1.2, 1.0, -0.25, 0.05, 0.6, 0.35, 2.6)
    casing(0.45, 1.1, 0.9, 0.3, -0.25, 2.0, 0.3, -0.5, P["gun_d"])
    pnl(0.6, 0.42, P["blue"], 0.12, 0.25, 0.4, 0.55, 1.2, lift=0.06)
    pnl(0.5, 0.38, P["red"], -0.3, -0.35, 2.3, 0.6, -2.0, lift=0.08, nubs=2)
    pnl(0.46, 0.34, P["rust"], 0.42, 0.18, 1.2, 0.5, 0.2, fold=(0.6, 0.8), thick=0.035, lift=0.05)
    pnl(0.44, 0.34, P["rust"], -0.55, 0.22, -0.7, 0.45, 3.0, lift=0.04, fold=(0.66, 0.7), thick=0.035)
    # fill the crown (no pit in the middle of the pile)
    casing(0.42, 1.1, 0.95, 0.02, 0.0, 1.4, 0.2, 0.5, P["gun_d"], lift=0.06)
    casing(0.38, 1.0, 0.9, -0.12, 0.32, -0.4, 0.35, 1.8, P["gun"], lift=0.04)
    pnl(0.42, 0.3, P["blue2"], 0.25, 0.42, 2.6, 0.5, 1.0, lift=0.05)
    # motor drum lying across the back
    d = X.drum("Drum", 0.14, 0.46, P, body)
    p = Vector((-0.05, -0.42, heap_h(-0.05, -0.42) + 0.1))
    d.matrix_basis = Matrix.Translation(p) @ Matrix.Rotation(math.radians(-15), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Rotation(0.25, 4, "X")
    # tyre leaning on the right flank
    t = X.tyre("Tyre", 0.15, 0.055, P["rubber"], body, width=0.08)
    put(t, 0.62, -0.12, 0.3, 1.0, 0.0, 0.03)
    L.add_cyl("TyreHub", 0.1, 0.07, (0, 0, 0), P["gun_d"], seg=24, parent=t, bev=0.012)
    L.add_cyl("TyreHubBore", 0.035, 0.08, (0, 0, 0), P["hole"], seg=14, parent=t)
    # drill bit poking out at the front-left (vanilla's silver auger)
    dr = X.drill("Drill", 0.085, 0.46, P["steel"], body)
    p = Vector((-0.45, 0.36, heap_h(-0.45, 0.36) - 0.04))
    dr.matrix_basis = Matrix.Translation(p) @ Matrix.Rotation(math.radians(130), 4, "Z") @ Matrix.Rotation(math.radians(-68), 4, "X")
    L.add_cyl("DrillCollar", 0.1, 0.1, (0, 0, -0.02), P["gun_d"], seg=24, parent=dr, bev=0.012)
    # four-hole steel block on the back-right
    blk = L.empty("HoleBlock", body)
    put(blk, 0.45, -0.45, 0.9, 0.3, -0.8, -0.03)
    X.rbox("HoleBlockBody", (0.32, 0.2, 0.15), P["steel"], blk, bev=0.03).location = (0, 0, 0.06)
    for i in range(4):
        L.add_cyl("HoleBlockHole%d" % i, 0.03, 0.15, (-0.11 + i * 0.073, 0, 0.075), P["hole"], seg=14, parent=blk)
    # a dark block chunk on the crown
    b = X.rbox("Block0", (0.24, 0.17, 0.15), P["gun"], body, bev=0.035)
    put(b, 0.05, -0.05, 0.8, 0.25, 1.0, -0.02)
    # short corrugated hose and a pipe elbow
    pts = [Vector((-0.78, -0.2, 0)), Vector((-0.62, 0.0, 0)), Vector((-0.42, 0.06, 0))]
    pts = [Vector((p.x, p.y, heap_h(p.x, p.y) + 0.05)) for p in pts]
    X.hose("Hose", pts, 0.045, P["rubber"], body, ribs=12)
    a = Vector((0.28, 0.02, heap_h(0.28, 0.02) - 0.02))
    L.sweep("Pipe", [a, a + Vector((0.02, 0, 0.12)), a + Vector((0.1, -0.04, 0.22)), a + Vector((0.24, -0.08, 0.25))], 0.05,
            P["gun_d"], body, n=16, sides=16)
    fl = L.add_cyl("PipeFlange", 0.075, 0.035, a + Vector((0.24, -0.08, 0.25)), P["rust"], seg=20, parent=body, bev=0.008)
    fl.rotation_euler = (0, math.pi / 2 - 0.15, -0.3)
    L.add_cyl("PipeBore", 0.038, 0.037, a + Vector((0.246, -0.08, 0.25)), P["hole"], seg=14, parent=body).rotation_euler = (0, math.pi / 2 - 0.15, -0.3)
    # drape: a few big pieces hung over the chassis side under the heap edge
    paints = [P["gun"], P["blue"], P["gun_d"], P["red"], P["gun"], P["blue2"], P["gun_d"], P["red2"], P["gun"]]
    for i in range(9):
        a = 2 * math.pi * (i + 0.3) / 9
        x, y = 0.84 * math.cos(a), 0.68 * math.sin(a)
        n = Vector((math.cos(a), math.sin(a), 0.75 + 0.25 * (i % 2))).normalized()
        o = X.panel("Drape%02d" % i, rng.uniform(0.44, 0.52), rng.uniform(0.24, 0.3), paints[i], body, thick=0.04, bend=2.2,
                    torn=0.12, cell=rng.randrange(16), seed=100 + i, nx=16, ny=10, rivet_mat=P["gun_d"], rivets=2)
        X.place(o, Vector((x, y, 0.36 + 0.04 * (i % 2))), X.frame_from(n, (-math.sin(a), math.cos(a), 0)))


SKIRT_ANG = [25, 68, 112, 155, 180, -155, -112, -68, -25]   # degrees from +Y (front), clockwise +x


def build_skirt(body, P):
    rng = random.Random(41)
    S["skirt"] = []
    paints = [P["red"], P["blue"], P["gun"], P["blue2"], P["rust"], P["blue"], P["red2"], P["gun_d"], P["blue"]]
    for i, deg in enumerate(SKIRT_ANG):
        a = math.radians(90 - deg)          # angle from +X
        x, y = 0.80 * math.cos(a), 0.68 * math.sin(a)
        h = L.empty("SkirtHinge%d" % i, body)
        h.matrix_basis = Matrix.Translation((x, y, 0.16)) @ Matrix.Rotation(a, 4, "Z")
        piv = L.empty("SkirtPivot%d" % i, h)
        ln = rng.uniform(0.38, 0.46)
        pl = X.panel("Skirt%d" % i, ln, rng.uniform(0.3, 0.38), paints[i], piv, thick=0.035, bend=rng.uniform(-1.5, 1.5),
                     torn=0.25, cell=rng.randrange(16), seed=300 + i)
        # panel local: centred, +Z normal -> lay it along +X from the hinge
        pl.location = (ln / 2 - 0.03, 0, 0.0)
        pl.rotation_euler = (0, 0, math.pi / 2 * (i % 2) * 0)
        S["skirt"].append(piv)


def build_face(body, P):
    face = L.empty("Face", body)
    face.location = (0, 0.66, 0.26)
    # dark mouth recess with mandible plates
    L.sweep("Mouth", [(-0.16, 0, 0), (0, 0.02, -0.01), (0.16, 0, 0)], 0.06, P["hole"], face, n=10, sides=12, flat=0.6)
    for s in (-1, 1):
        L.sweep("Mandible%d" % s, [(s * 0.05, 0.03, -0.02), (s * 0.12, 0.08, -0.08), (s * 0.08, 0.12, -0.13)],
                lambda t: 0.032 * (1 - 0.6 * t), P["neo_d"], face, n=10, sides=10, flat=0.5)
    S["stalks"] = []
    for s in (-1, 1):
        st = L.empty("EyeStalk%d" % s, body)
        st.location = (s * 0.15, 0.6, 0.36)
        L.sweep("Stalk%d" % s, [(0, 0, -0.1), (0, 0.02, 0.06), (s * 0.02, 0.03, 0.18)], 0.024, P["neo"], st, n=10, sides=10)
        L.add_sphere("EyeLens%d" % s, 0.04, (s * 0.02, 0.035, 0.2), P["lens"], st, seg=16, rings=10)
        L.add_torus("EyeRim%d" % s, 0.038, 0.009, (s * 0.02, 0.03, 0.19), P["gold"], st, seg=16, rseg=6, rot=(1.2, 0, 0))
        S["stalks"].append(st)


def leg_geo(i, lg, P, rng):
    fem = L.empty("Femur%d" % i)
    tib = L.empty("Tibia%d" % i)
    # femur: squarish beam, neochrome metal, a painted scrap plate riveted on
    L.sweep("FemurBeam%d" % i, [(0, 0, 0), (L1 * 0.4, 0, 0.02), (L1, 0, 0)], lambda t: 0.085 - 0.018 * t, P["neo"], fem,
            n=14, sides=14, power=3.2, flat=0.85)
    pm = rng.choice((P["blue"], P["red"], P["blue2"], P["gun"]))
    plate = X.panel("FemurPlate%d" % i, L1 * 0.66, 0.19, pm, fem, thick=0.026, bend=7.5, torn=0.08, cell=rng.randrange(16),
                    seed=500 + i, nx=12, ny=8, bev=0.005)
    plate.matrix_basis = Matrix.Translation((L1 * 0.46, 0, 0.092)) @ Matrix.Rotation(0, 4, "Z")
    for k in range(2):
        b = X.bolt("FemurRivet%d_%d" % (i, k), 0.013, P["gold"], fem)
        b.location = (L1 * (0.25 + 0.42 * k), 0, 0.118)
    # hydraulic piston under the femur: dark cylinder + chrome rod
    L.add_cyl("FemurCyl%d" % i, 0.026, L1 * 0.42, (L1 * 0.28, 0, -0.07), P["gun_d"], seg=14, rot=(0, math.pi / 2, 0), parent=fem, bev=0.006)
    L.add_cyl("FemurRod%d" % i, 0.012, L1 * 0.4, (L1 * 0.66, 0, -0.065), P["chrome"], seg=10, rot=(0, math.pi / 2, 0), parent=fem)
    L.add_cyl("HipJoint%d" % i, 0.075, 0.11, (0, 0, 0), P["neo_d"], seg=20, rot=(math.pi / 2, 0, 0), parent=fem, bev=0.01)
    # knee: hinge drum with brass caps
    L.add_cyl("Knee%d" % i, 0.06, 0.15, (L1, 0, 0), P["neo_d"], seg=20, rot=(math.pi / 2, 0, 0), parent=fem, bev=0.01)
    for q in (-1, 1):
        L.add_cyl("KneeCap%d%d" % (i, q), 0.036, 0.02, (L1, q * 0.08, 0), P["gold"], seg=16, rot=(math.pi / 2, 0, 0), parent=fem, bev=0.004)
    # tibia: tapering blade to a dactyl point, a plate, a collar
    L.sweep("TibiaBlade%d" % i, [(0, 0, 0), (L2 * 0.35, 0, 0.025), (L2 * 0.75, 0, 0.0), (L2, 0, -0.01)],
            lambda t: 0.072 * (1 - 0.82 * t ** 1.3), P["neo"], tib, n=18, sides=14, power=2.8, flat=0.85)
    tp = X.panel("TibiaPlate%d" % i, L2 * 0.42, 0.14, rng.choice((P["gun"], P["red2"], P["blue2"])), tib, thick=0.018, bend=12.0,
                 torn=0.08, cell=rng.randrange(16), seed=600 + i, nx=10, ny=6, bev=0.004)
    tp.location = (L2 * 0.28, 0, 0.066)
    L.add_torus("TibiaCollar%d" % i, 0.05, 0.012, (L2 * 0.55, 0, 0.005), P["gold"], tib, rot=(0, math.pi / 2, 0), seg=18, rseg=6)
    L.add_cyl("TibiaTip%d" % i, 0.018, 0.12, (L2 - 0.03, 0, -0.01), P["steel"], seg=10, r2=0.002, rot=(0, math.pi / 2, 0), parent=tib)
    lg["fem"], lg["tib"] = fem, tib


def arm_geo(s, P):
    big = s > 0
    k = 1.3 if big else 0.75
    a = {"side": s, "big": big, "k": k}
    a["sh"] = Vector((s * 0.36, 0.5, 0.2))
    up, fo, hand = L.empty("UpperArm%d" % s), L.empty("Forearm%d" % s), L.empty("Hand%d" % s)
    jaw = L.empty("Dactyl%d" % s, hand)
    r0 = 0.07 * k
    sk = P["red"] if big else P["blue"]
    L.add_sphere("Shoulder%d" % s, r0 * 1.3, (0, 0, 0), P["neo_d"], up, seg=18, rings=10)
    L.sweep("UpperArmBeam%d" % s, [(0, 0, 0), (A1 * 0.5, 0, 0.02), (A1, 0, 0)], lambda t: r0 * (1 - 0.1 * t), P["neo"], up,
            n=12, sides=14, power=3.0)
    pl = X.panel("UpperArmPlate%d" % s, A1 * 0.7, r0 * 2.4, sk, up, thick=0.022, bend=1 / (r0 * 1.1), torn=0.06, cell=3, seed=700 + s,
                 nx=10, ny=8, bev=0.005)
    pl.location = (A1 * 0.5, 0, r0 * 1.05)
    L.add_cyl("Elbow%d" % s, r0 * 0.95, r0 * 2.2, (A1, 0, 0), P["neo_d"], seg=20, rot=(math.pi / 2, 0, 0), parent=up, bev=0.01)
    for q in (-1, 1):
        L.add_cyl("ElbowCap%d%d" % (s, q), r0 * 0.55, 0.02, (A1, q * r0 * 1.15, 0), P["gold"], seg=16, rot=(math.pi / 2, 0, 0), parent=up, bev=0.004)
    r1 = 0.075 * k
    L.sweep("ForearmBeam%d" % s, [(0, 0, 0), (A2 * 0.5, 0, 0.015), (A2, 0, 0)], lambda t: r1 * (1 + 0.35 * t), sk, fo, n=12,
            sides=16, power=3.0)
    # hydraulic ram along the forearm (the crusher's power)
    L.add_cyl("ForearmCyl%d" % s, 0.03 * k, A2 * 0.5, (A2 * 0.35, 0, r1 * 1.25), P["gun_d"], seg=14, rot=(0, math.pi / 2, 0), parent=fo, bev=0.006)
    L.add_cyl("ForearmRod%d" % s, 0.014 * k, A2 * 0.45, (A2 * 0.75, 0, r1 * 1.3), P["chrome"], seg=10, rot=(0, math.pi / 2, 0), parent=fo)
    L.add_torus("WristRing%d" % s, r1 * 1.4, 0.016, (A2, 0, 0), P["neo_d"], fo, rot=(0, math.pi / 2, 0), seg=20, rseg=6)
    # chela: a swollen squarish palm running into the fixed finger, teeth
    L.sweep("Palm%d" % s, [(0, 0, 0), (0.14 * k, 0, 0.01), (0.28 * k, 0, 0.0), (0.36 * k, 0, -0.03 * k)],
            lambda t: (0.085 + 0.06 * math.sin(math.pi * min(1.0, t * 1.1))) * k, sk, hand, n=18, sides=20, flat=1.3, power=2.8)
    L.sweep("Pollex%d" % s, [(0.32 * k, 0, -0.06 * k), (0.44 * k, 0, -0.085 * k), (0.56 * k, 0, -0.07 * k), (0.66 * k, 0, -0.02 * k)],
            lambda t: 0.06 * k * (1 - 0.8 * t), P["gun_d"], hand, n=14, sides=12, flat=1.3, power=2.4)
    for i in range(4):
        L.add_cyl("PollexTooth%d_%d" % (s, i), 0.014 * k, 0.05 * k, ((0.4 + i * 0.065) * k, 0, -0.035 * k), P["steel"], seg=8, r2=0.004, parent=hand)
    for i in range(3):
        b = X.bolt("PalmNub%d_%d" % (s, i), 0.022 * k, P["gold"], hand)
        b.location = ((0.08 + i * 0.09) * k, 0, 0.12 * k)
    L.sweep("DactylFinger%d" % s, [(0, 0, 0), (0.14 * k, 0, 0.045 * k), (0.29 * k, 0, 0.03 * k), (0.4 * k, 0, -0.05 * k)],
            lambda t: 0.052 * k * (1 - 0.8 * t), P["neo"], jaw, n=14, sides=12, flat=1.3, power=2.4)
    for i in range(3):
        L.add_cyl("DactylTooth%d_%d" % (s, i), 0.013 * k, 0.045 * k, ((0.13 + i * 0.075) * k, 0, -0.02 * k), P["steel"], seg=8, r2=0.004,
                  rot=(math.pi, 0, 0), parent=jaw)
    L.add_cyl("DactylHinge%d" % s, 0.042 * k, 0.15 * k, (0, 0, 0), P["neo_d"], seg=18, rot=(math.pi / 2, 0, 0), parent=jaw, bev=0.006)
    jaw["rest"] = (0.27 * k, 0, 0.1 * k)
    a.update({"up": up, "fo": fo, "hand": hand, "jaw": jaw})
    return a


LEGS = []
for side in (-1, 1):
    for kk, deg in enumerate((58, 92, 124)):
        ar = math.radians(deg)
        LEGS.append({"side": side, "k": kk, "ang": ar,
                     "hip": Vector((side * 0.66 * math.sin(ar), 0.56 * math.cos(ar), 0.2)),
                     "foot": Vector((side * 1.32 * math.sin(ar), 1.12 * math.cos(ar), 0.0))})
for lg in LEGS:
    lg["phase"] = 0.0 if ((lg["k"] % 2 == 0) == (lg["side"] < 0)) else 0.5
    lg["delay"] = [0.0, 0.08, 0.16][lg["k"]] + (0.04 if lg["side"] > 0 else 0)


def build_arcs(body, P):
    S["arcs"] = []
    for k in range(12):
        o = L.sweep("Arc%d" % k, [(0, 0, 0), (0.1, 0, 0), (0.2, 0, 0), (0.3, 0, 0)], 0.005, P["arc"], body, n=28, sides=5, cap=False)
        o["keep"] = True
        o.hide_render = True
        S["arcs"].append(o)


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
        r = 0.0055 * (0.5 + 0.9 * math.sin(math.pi * i / (n - 1)))
        for k in range(sides):
            a = 2 * math.pi * k / sides
            me.vertices[i * sides + k].co = p + side * math.cos(a) * r + nrm * math.sin(a) * r
    me.update()


def show_arcs(count, seed):
    rng = random.Random(seed)
    for k, o in enumerate(S["arcs"]):
        if k >= count:
            o.hide_render = True
            continue
        a = rng.uniform(0, 2 * math.pi)
        rf = rng.uniform(0.1, 0.85)
        x, y = HX * rf * math.cos(a), HY * rf * math.sin(a)
        ang = rng.uniform(0, 2 * math.pi)
        ln = rng.uniform(0.25, 0.55)
        pts = []
        for i in range(9):
            t = i / 8
            px = x + math.cos(ang) * ln * t + rng.uniform(-0.03, 0.03)
            py = y + math.sin(ang) * ln * t + rng.uniform(-0.03, 0.03)
            pts.append(Vector((px, py, heap_h(px, py) + 0.08 + rng.uniform(0, 0.05))))
        set_arc(o, pts)
        o.hide_render = True        # apply_pass_mood shows them in the arcs pass


GROUND_DEBRIS = []


def build_ground_debris(root, P):
    """Gravel and a few flakes on the floor around the dormant heap (vanilla
    piles sit in a sprinkle of grit). Folded poses only; fades as it rises."""
    rng = random.Random(9)
    g = L.empty("GroundDebris", root)
    for i in range(70):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.95, 1.35)
        p = X.pebble("Grit%d" % i, rng.uniform(0.012, 0.03), P["gravel"], g, i)
        p.location = (r * 1.08 * math.cos(a), r * 0.95 * math.sin(a), 0.0)
        p.rotation_euler = (0, 0, rng.uniform(0, 6))
    for i in range(5):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(1.0, 1.25)
        f = X.panel("Flake%d" % i, rng.uniform(0.08, 0.14), rng.uniform(0.06, 0.1), rng.choice((P["blue"], P["red"], P["gun"], P["rust"])),
                    g, thick=0.015, bend=0, torn=0.3, cell=rng.randrange(16), seed=900 + i, nx=6, ny=5, bev=0.003)
        f.location = (r * math.cos(a), r * 0.9 * math.sin(a), 0.012)
        f.rotation_euler = (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), rng.uniform(0, 6))
    S["debris"] = g


def build():
    sc = L.reset(SAMPLES)
    P = X.palette()
    S["P"] = P
    rng = random.Random(5)
    root = L.empty("Root")
    body = L.empty("Body", root)
    S["root"], S["body"] = root, body
    build_chassis(body, P)
    build_heart(body, P)
    build_heap(body, P)
    build_skirt(body, P)
    build_face(body, P)
    for i, lg in enumerate(LEGS):
        leg_geo(i, lg, P, rng)
        lg["fem"].parent = root
        lg["tib"].parent = root
    S["arms"] = [arm_geo(s, P) for s in (-1, 1)]
    for a in S["arms"]:
        for k in ("up", "fo", "hand"):
            a[k].parent = root
    build_arcs(body, P)
    build_ground_debris(root, P)
    hl = bpy.data.lights.new("HeartLight", "POINT")
    hl.energy = 0
    hl.color = X.VIOLET
    hl.shadow_soft_size = 0.35
    ho = bpy.data.objects.new("HeartLight", hl)
    L.link(ho, None, body)
    ho.location = (0, 0.1, -0.05)
    S["heart_light"] = hl
    skip = ("Arc", "HeartFlesh", "Grit", "EyeLens", "ground")
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.name.startswith(skip):
            X.adaptive(o, float(os.environ.get("MIM_DICE", "1.5")))
    sc.cycles.max_subdivisions = 8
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


def segm(pos, psi, e):
    return Matrix.Translation(pos) @ Matrix.Rotation(psi, 4, "Z") @ Matrix.Rotation(-e, 4, "Y")


def adir(psi, e):
    return Vector((math.cos(psi) * math.cos(e), math.sin(psi) * math.cos(e), math.sin(e)))


def angle_lerp(a, b, t):
    while b - a > math.pi:
        b -= 2 * math.pi
    while a - b > math.pi:
        b += 2 * math.pi
    return a + (b - a) * t


def place_leg(lg, Bm, foot_w, fold):
    """fold 0: IK to the foot. fold 1: the leg pulled into the chassis like
    a hydraulic strut: hip drawn inward, femur and tibia telescoped short,
    femur flat outward, tibia straight down, all under the skirt."""
    hl = lg["hip"]
    hip_l = Vector((hl.x * (1 - 0.45 * fold), hl.y * (1 - 0.45 * fold), hl.z))
    hip = Bm @ hip_l
    sf = L.lerp(1.0, 0.3, fold)
    st = L.lerp(1.0, 0.28, fold)
    psi, e1, e2 = ik2(hip, Vector(foot_w), L1, L2)
    psi_t = psi
    if fold > 0:
        yaw = math.atan2(Bm[1][0], Bm[0][0])
        radial = math.atan2(hl.y, hl.x) + yaw
        psi = angle_lerp(psi, radial, fold)
        psi_t = angle_lerp(psi_t, radial, fold)
        e1 = L.lerp(e1, math.radians(-15), fold)
        e2 = L.lerp(e2, math.radians(-80), fold)
    lg["fem"].matrix_basis = segm(hip, psi, e1) @ Matrix.Diagonal((sf, 1, 1, 1))
    knee = hip + adir(psi, e1) * L1 * sf
    lg["tib"].matrix_basis = segm(knee, psi_t, e2) @ Matrix.Diagonal((st, 1, 1, 1))


def place_arm(a, Bm, wrist_w, open_amt, pitch, fold=0.0):
    """fold 1: arms telescoped in, the claw laid flat on the floor in front,
    tucked under the front skirt (it reads as one more painted scrap piece)."""
    s = a["side"]
    sh = Bm @ a["sh"]
    w = Vector(wrist_w)
    if fold > 0:
        w = w.lerp(Bm @ Vector((s * 0.22, 0.5, 0.02)), fold)
    k = L.lerp(1.0, 0.45, fold)
    psi, e1, e2 = ik2(sh, w, A1 * k, A2 * k)
    a["up"].matrix_basis = segm(sh, psi, e1) @ Matrix.Diagonal((k, 1, 1, 1))
    el = sh + adir(psi, e1) * A1 * k
    a["fo"].matrix_basis = segm(el, psi, e2) @ Matrix.Diagonal((k, 1, 1, 1))
    wr = el + adir(psi, e2) * A2 * k
    hp = L.lerp(pitch, math.radians(-4), fold)          # hand elevation, absolute
    yaw = math.atan2(Bm[1][0], Bm[0][0])
    hpsi = angle_lerp(psi, yaw + math.pi / 2 - s * math.radians(20), fold)
    a["hand"].matrix_basis = segm(wr, hpsi, hp) @ Matrix.Scale(L.lerp(1.0, 0.6, fold), 4)
    a["jaw"].matrix_basis = Matrix.Translation(a["jaw"]["rest"]) @ Matrix.Rotation(-open_amt, 4, "Y")


def place_skirt(ang_deg):
    for i, piv in enumerate(S["skirt"]):
        jit = (((i * 37) % 7) - 3) * 2.0
        piv.matrix_basis = Matrix.Rotation(math.radians(ang_deg + jit), 4, "Y")


def place_stalks(up):
    for st in S["stalks"]:
        st.location.z = L.lerp(0.18, 0.36, up)
        st.scale = (1, 1, L.lerp(0.4, 1.0, up))


def set_mood(awake, heart, eye, arcs=0.0):
    X.set_knob("awake", awake)
    X.set_knob("heart", heart)
    X.set_knob("eye", eye)
    X.set_knob("arc", arcs)
    S["heart_light"].energy = 6.0 * heart


# Pass-dependent mood: colour sees the calm level (shared by both twins),
# glowcalm the calm heart, glow the mad heart and arcs.
MOOD = {"heart": 1.0}


def apply_pass_mood(kind):
    """colour: no emission (shared by both twins). glow: heart and eyes at
    the mad level (the calm twin draws it tinted down). arcs: the crawling
    arcs alone (the mad twin's extra layer). glowcalm: calm level, kept for
    review comparisons."""
    h = MOOD["heart"]
    if kind == "glow":
        set_mood(MOOD["awake"], h * 1.5, min(3.5, 2.6 * h), 0.0)
    elif kind == "arcs":
        set_mood(MOOD["awake"], 0.0, 0.0, 14.0)
    elif kind == "glowcalm":
        set_mood(MOOD["awake"], h * 0.9, 1.8 * h, 0.0)
    else:
        set_mood(MOOD["awake"], 0.0, 0.0, 0.0)
    if kind in ("color", "shadow", "arcs"):
        S["heart_light"].energy = 0.0
    for o in S["arcs"]:
        o.hide_render = not (kind in ("arcs", "glowmad") and o.get("on"))
    if kind == "glowmad":          # review: heart and arcs together
        set_mood(MOOD["awake"], h * 1.5, min(3.5, 2.6 * h), 14.0)


def pose(d, f, anim, nframes):
    S["root"].matrix_basis = Matrix.Rotation(-2 * math.pi * d / 16, 4, "Z") @ Matrix.Scale(SIZE, 4)
    t = f / nframes
    debris = 0.0
    if anim == "run":
        Bm = body_matrix(BODY_Z + 0.03 * math.cos(4 * math.pi * t), 0.0, math.radians(2) * math.sin(2 * math.pi * t),
                         math.radians(2.5) * math.sin(2 * math.pi * t))
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            ph = (t + lg["phase"]) % 1.0
            if ph < 0.5:
                off, z = STRIDE * (1 - 4 * ph), 0.0
            else:
                q = (ph - 0.5) / 0.5
                off, z = -STRIDE + 2 * STRIDE * L.smooth(q), 0.2 * math.sin(math.pi * q)
            place_leg(lg, Bm, lg["foot"] + Vector((0, off, z)), 0)
        for a in S["arms"]:
            s = a["side"]
            sw = 0.04 * math.sin(2 * math.pi * t + (0 if s < 0 else math.pi))
            place_arm(a, Bm, (s * 0.42, 0.92 + sw, 0.46), 0.25 if a["big"] else 0.2, math.radians(-12))
        place_skirt(55)
        place_stalks(1.0)
        MOOD.update(awake=1.0, heart=1.0 + 0.3 * math.sin(4 * math.pi * t), mad_k=1.0)
        arcs = 3 + (f % 3)
    elif anim == "attack":
        # crusher rises and opens (0-0.45), slams (0.45-0.6), discharge, recover
        if t < 0.45:
            k = L.smooth(t / 0.45)
            lunge, pitch = -0.06 * k, math.radians(-8) * k
            wy, wz, op, pr = L.lerp(0.95, 0.72, k), L.lerp(0.42, 1.45, k), L.lerp(0.25, 0.95, k), L.lerp(-12, 50, k)
            flash, charge = 0.0, k
        elif t < 0.6:
            k = L.smooth((t - 0.45) / 0.15)
            lunge, pitch = L.lerp(-0.06, 0.14, k), L.lerp(math.radians(-8), math.radians(8), k)
            wy, wz, op, pr = L.lerp(0.72, 1.3, k), L.lerp(1.45, 0.12, k), L.lerp(0.95, 0.0, k), L.lerp(50, -40, k)
            flash, charge = k, 1.0
        elif t < 0.75:
            lunge, pitch, wy, wz, op, pr = 0.14, math.radians(8), 1.3, 0.12, 0.0, -40
            flash, charge = 1.0 - (t - 0.6) / 0.15, 0.4
        else:
            k = L.smooth((t - 0.75) / 0.25)
            lunge, pitch = L.lerp(0.14, 0.0, k), L.lerp(math.radians(8), 0, k)
            wy, wz, op, pr = L.lerp(1.3, 0.95, k), L.lerp(0.12, 0.42, k), L.lerp(0.0, 0.25, k), L.lerp(-40, -12, k)
            flash, charge = 0.0, 0.0
        Bm = body_matrix(BODY_Z - 0.2 * abs(pitch), lunge, pitch)
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            place_leg(lg, Bm, lg["foot"], 0)
        for a in S["arms"]:
            s = a["side"]
            if a["big"]:
                place_arm(a, Bm, (s * 0.36, wy, wz), op, math.radians(pr))
            else:
                place_arm(a, Bm, (s * 0.42, 0.9, 0.46 + 0.1 * charge), 0.35 * charge, math.radians(-12 + 20 * charge))
        place_skirt(55)
        place_stalks(1.0)
        MOOD.update(awake=1.0, heart=1.0 + 0.7 * charge + 1.0 * flash, mad_k=1.0)
        arcs = 3 + int(6 * charge)
    elif anim in ("fold", "dormant"):
        # fold: t=0 heap, t=1 standing (the run frame-0 pose)
        tt = 0.0 if anim == "dormant" else f / (nframes - 1)
        rise = L.smooth((tt - 0.2) / 0.55)
        fold = 1 - rise
        shudder = 0.02 * math.sin(tt * 45) * (1 if 0.04 < tt < 0.22 else 0)
        z = L.lerp(FOLD_Z, BODY_Z + 0.03, rise) + shudder
        Bm = body_matrix(z, 0, math.radians(-3) * fold, math.radians(4) * fold)
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            lf = 1 - L.smooth((tt - 0.15 - lg["delay"]) / 0.45)
            place_leg(lg, Bm, lg["foot"] + Vector((0, STRIDE * (1 if lg["phase"] == 0 else -1) * rise, 0)), lf)
        for a in S["arms"]:
            s = a["side"]
            af = 1 - L.smooth((tt - 0.45) / 0.4)
            place_arm(a, Bm, (s * 0.42, 0.92, 0.46), 0.25 + 0.5 * math.sin(math.pi * L.smooth((tt - 0.55) / 0.45)),
                      math.radians(-12), af)
        # skirt: lying on the floor (folded) -> hanging (standing)
        rimz = z + 0.16
        flat = math.degrees(math.asin(max(0.0, min(1.0, (rimz - 0.02) / 0.42))))
        place_skirt(L.lerp(flat, 55, L.smooth((tt - 0.25) / 0.5)))
        place_stalks(L.smooth((tt - 0.1) / 0.3))
        debris = 1 - L.smooth((tt - 0.15) / 0.35)
        if anim == "dormant":
            MOOD.update(awake=0.0, heart=0.0, mad_k=1.0)
            arcs = 0
        else:
            MOOD.update(awake=L.smooth((tt - 0.15) / 0.6), heart=L.smooth((tt - 0.1) / 0.5) + 0.7 * math.exp(-((tt - 0.7) / 0.1) ** 2),
                        mad_k=1.0)
            arcs = int(5 * L.smooth((tt - 0.4) / 0.4))
    elif anim == "death":
        k = L.smooth(t / 0.6)
        z = L.lerp(BODY_Z, FOLD_Z - 0.02, k)
        Bm = body_matrix(z, 0.05 * k, math.radians(10) * k, math.radians(-9) * k)
        S["body"].matrix_basis = Bm
        for lg in LEGS:
            s = lg["side"]
            splay = lg["foot"] + Vector((s * 0.28 * k, 0.12 * k * (1 if lg["foot"].y > 0 else -1), 0))
            place_leg(lg, Bm, splay, 0.35 * k)
        for a in S["arms"]:
            s = a["side"]
            place_arm(a, Bm, (s * 0.5, L.lerp(0.95, 0.9, k), L.lerp(0.42, 0.05, k)), L.lerp(0.25, 0.8, k), math.radians(-12 - 20 * k))
        rimz = z + 0.16
        flat = math.degrees(math.asin(max(0.0, min(1.0, (rimz - 0.02) / 0.42))))
        place_skirt(L.lerp(55, flat - 8, k))
        place_stalks(1 - k)
        flare = math.exp(-((t - 0.15) / 0.1) ** 2) * 1.8
        MOOD.update(awake=1 - 0.7 * k, heart=max(0.0, 1 - L.smooth(t / 0.75)) + flare, mad_k=1.0)
        arcs = int(7 * math.exp(-((t - 0.2) / 0.15) ** 2))
    for c in S["debris"].children:
        c.hide_render = debris < 0.5
    rng = random.Random(1000 + d * 31 + f)
    show_arcs(arcs, 1000 + d * 31 + f)
    for i, o in enumerate(S["arcs"]):
        o["on"] = i < arcs
    apply_pass_mood(S.get("pass", "color"))


def on_pass(kind):
    S["pass"] = kind
    apply_pass_mood(kind)


L.S["on_pass"] = on_pass


def freeze():
    """Run/attack never move the heap: bake static parts per animated node."""
    anim = {S["root"], S["body"]}
    for lg in LEGS:
        anim |= {lg["fem"], lg["tib"]}
    for a in S["arms"]:
        anim |= {a["up"], a["fo"], a["hand"], a["jaw"]}
    anim |= set(S["skirt"]) | set(S["stalks"]) | {S["debris"]}
    for o in S["arcs"]:
        anim.add(o)
    bpy.context.view_layer.update()
    L.merge_static(anim)



# ── review file (HD-SPEC review checkpoint) ─────────────────────────────────
def snapshot(prefix, offset, knobs, coll):
    """Bake the current pose into static copies (own material copies with
    their knobs set), moved by offset: a second creature beside the rig."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    mats = {}

    def mcopy(m):
        if m is None:
            return None
        if m.name not in mats:
            c = m.copy()
            c.name = prefix + m.name
            for n in c.node_tree.nodes:
                if n.name.startswith("knob_"):
                    n.outputs[0].default_value = knobs.get(n.name[5:], n.outputs[0].default_value)
            mats[m.name] = c
        return mats[m.name]
    made = 0
    for o in list(bpy.data.objects):
        if o.type != "MESH" or o.hide_render or o.name == "ground" or o.name.startswith(("Dormant", "Mad")):
            continue
        adaptive = [md for md in o.modifiers if md.type == "SUBSURF" and md.use_adaptive_subdivision]
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        me.name = prefix + o.name
        for i, sl in enumerate(me.materials):
            me.materials[i] = mcopy(sl)
        c = bpy.data.objects.new(prefix + o.name, me)
        coll.objects.link(c)
        c.matrix_world = Matrix.Translation(offset) @ o.matrix_world
        if adaptive:
            X.adaptive(c, adaptive[0].adaptive_pixel_size)
        made += 1
    print("SNAPSHOT", prefix, made, flush=True)


def review():
    """mimic.blend for the user: the calm creature (live rig) in the middle,
    a mad copy on the right, the dormant heap on the left; a Factorio camera
    (45 deg ortho, the game's view) and a free perspective camera."""
    sc = bpy.context.scene
    root_coll = sc.collection
    cd = bpy.data.collections.new("Dormant heap (static copy)")
    cm = bpy.data.collections.new("Mad (static copy)")
    root_coll.children.link(cd)
    root_coll.children.link(cm)
    S["pass"] = "review"
    # dormant heap
    pose(9, 0, "dormant", 1)
    snapshot("Dormant_", Vector((-4.2, 0, 0)), {"awake": 0.0, "heart": 0.0, "eye": 0.0, "arc": 0.0}, cd)
    # mad: attack wind-up, arcs on
    S["pass"] = "glow"
    pose(6, 3, "attack", N_ATTACK)
    for o in S["arcs"]:
        o.hide_render = not o.get("on")
    snapshot("Mad_", Vector((4.2, 0, 0)), {"awake": 1.0, "heart": 1.6, "eye": 2.6, "arc": 14.0}, cm)
    # the live rig: calm, standing
    S["pass"] = "review"
    pose(6, 0, "run", N_RUN)
    set_mood(1.0, 0.9, 1.8, 0.0)
    S["heart_light"].energy = 4.0
    for o in S["arcs"]:
        o.hide_render = True
    for c in S["debris"].children:
        c.hide_render = True
    # ground: Fulgora sand under everything (the shadow catcher stays hidden)
    g = bpy.data.objects["ground"]
    g.is_shadow_catcher = False
    g.hide_render = False
    gm = bpy.data.materials.new("FulgoraGround")
    gm.use_nodes = True
    nt = gm.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.expanduser("~/factorio-2.1/data/space-age/graphics/terrain/fulgoran-sand.png"))
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / 8, 1 / 8, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nt.links.new(mp.outputs[0], tex.inputs[0])
    bs = nt.nodes["Principled BSDF"]
    nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.9
    g.data.materials.clear()
    g.data.materials.append(gm)
    # cameras
    fc = bpy.data.cameras.new("Factorio camera")
    fc.type = "ORTHO"
    fc.ortho_scale = 13.0
    fo = bpy.data.objects.new("Factorio camera", fc)
    root_coll.objects.link(fo)
    fo.rotation_euler = (math.radians(45), 0, 0)
    fo.location = (0, -40 * math.sin(math.radians(45)) + 0.6, 40 * math.cos(math.radians(45)) + 0.6)
    pc = bpy.data.cameras.new("Orbit view")
    pc.lens = 50
    po = bpy.data.objects.new("Orbit view", pc)
    root_coll.objects.link(po)
    po.location = (3.4, -4.6, 3.0)
    tgt = Vector((0, 0, 0.8))
    po.rotation_euler = (tgt - po.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = fo
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.film_transparent = False
    sc.cycles.samples = 48
    sc.cycles.preview_samples = 64
    try:
        sc.cycles.use_preview_denoising = True
    except Exception:
        pass
    # open in Material Preview, looking through the Factorio camera (Blender
    # does not keep Rendered shading in a saved file)
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type != "VIEW_3D":
                continue
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "MATERIAL"
                    sp.shading.use_scene_lights = True
                    sp.shading.use_scene_world = True
                    sp.shading.use_scene_lights_render = True
                    sp.shading.use_scene_world_render = True
                    sp.camera = fo
                    sp.clip_end = 400
                    sp.show_object_viewport_light = False
                    sp.show_object_viewport_empty = False
                    sp.overlay.show_relationship_lines = False
                    sp.overlay.show_extras = False
            for rg in area.regions:
                if rg.type == "WINDOW" and rg.data is not None:
                    rg.data.view_perspective = "CAMERA"
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVE"):
            o.hide_viewport = o.hide_render       # arcs, grit: as rendered
    tx = bpy.data.texts.new("HOW TO VIEW")
    tx.write(
        "Scrap Mimic HD review file\n\n"
        "It opens in Material Preview through the 'Factorio camera' (the game's 45 deg view).\n"
        "Material Preview shows colour, paint and glyphs but NOT the real surface relief.\n\n"
        "To see the real displacement, rivets and lighting as the sprites are rendered:\n"
        "  - hover the 3D view, press Z and choose Rendered (Cycles, 64 preview samples), or\n"
        "  - press F12 for a full render through the active camera.\n\n"
        "Left: the dormant heap (static copy). Middle: the calm creature (the live rig).\n"
        "Right: the mad creature, crusher raised, arcs on (static copy).\n"
        "Cameras: 'Factorio camera' (orthographic, game angle) and 'Orbit view' (free perspective;\n"
        "select it and press Numpad 0, or just orbit the viewport).\n"
        "Lights: 'key' = the measured vanilla sun (west, 44 deg), 'rim' faint, 'bounce' faint.\n")
    L.S["world_bg"].inputs[1].default_value = L.SKY_STRENGTH
    for k in ("key", "bounce", "rim"):
        L.S[k].hide_render = False
    # tidy: drop the sprite camera
    old = bpy.data.objects.get("cam")
    if old:
        bpy.data.objects.remove(old)
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("PACK", e)
    path = os.path.join(OUT, "mimic.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("SAVED", path, flush=True)
    # review renders: the Factorio camera view and the close-up
    if os.environ.get("MIM_REVIEW_RENDER", "1") == "1":
        sc.cycles.samples = 192
        for camo, fn, res in ((fo, "review-factorio-cam.png", (2400, 1000)), (po, "review-closeup.png", (1600, 1200))):
            sc.camera = camo
            sc.render.resolution_x, sc.render.resolution_y = res
            sc.render.filepath = os.path.join(OUT, fn)
            bpy.ops.render.render(write_still=True)
        sc.camera = fo


# canvas: wide enough for the shadow (east) and the raised claw (north)
CAM = (6.4, 7.2, 0.7)


def main():
    build()
    os.makedirs(OUT, exist_ok=True)
    cam = L.camera(*CAM)
    cam["px"] = L.PX
    cam["ss"] = L.SS
    json.dump(cam, open(os.path.join(OUT, "mimic_camera.json"), "w"))
    samples = {"color": SAMPLES, "shadow": max(16, SAMPLES // 5), "glow": max(32, SAMPLES // 3), "glowcalm": max(32, SAMPLES // 3)}
    # no freeze(): merging would collapse the per-piece random variation
    # and object-space texture of every scrap piece
    if JOB == "look":
        fr = [(v, 0, "dormant", 1) for v in DORMANT_DIRS[:2]]
        fr += [(d, 0, "run", N_RUN) for d in (2, 5, 10, 13)]
        fr += [(5, 4, "attack", N_ATTACK), (5, 6, "attack", N_ATTACK), (6, 8, "fold", N_FOLD)]
        if os.environ.get("MIM_LOOK") == "pal":     # palette round: same indices 01 and 03 only
            fr = [(DORMANT_DIRS[0], 0, "dormant", 1), (DORMANT_DIRS[1], 0, "dormant", 1), (2, 0, "run", N_RUN), (5, 0, "run", N_RUN)]
        passes = os.environ.get("MIM_PASSES", "color").split(",")
        L.run_sheet(OUT, "mimic_look", [(i, 0) + x for i, x in enumerate(fr)], lambda i, z, d, f, a, n: pose(d, f, a, n), passes, samples)
    elif JOB == "run":
        L.run_sheet(OUT, "mimic_run", [(d, f, "run", N_RUN) for d in range(16) for f in range(N_RUN)], pose,
                    ["color", "shadow", "glow"], samples)
    elif JOB == "arcs":
        # the mad twin's arcs layer: one direction, 8 frames, reused for all
        L.run_sheet(OUT, "mimic_arcs", [(5, f, "run", 8) for f in range(8)], pose, ["arcs"], samples)
    elif JOB == "attack":
        step = 16 // ATTACK_DIRS
        L.run_sheet(OUT, "mimic_attack", [(d, f, "attack", N_ATTACK) for d in range(0, 16, step) for f in range(N_ATTACK)], pose,
                    ["color", "shadow", "glow"], samples)
    elif JOB == "fold":
        L.run_sheet(OUT, "mimic_fold", [(v, f, "fold", N_FOLD) for v in DORMANT_DIRS for f in range(N_FOLD)], pose,
                    ["color", "shadow", "glow"], samples)
    elif JOB == "dormant":
        L.run_sheet(OUT, "mimic_dormant", [(v, 0, "dormant", 1) for v in DORMANT_DIRS], pose, ["color", "shadow"], samples)
    elif JOB == "death":
        L.run_sheet(OUT, "mimic_death", [(d, f, "death", N_DEATH) for d in range(0, 16, 2) for f in range(N_DEATH)], pose,
                    ["color", "shadow", "glow"], samples)
    elif JOB == "review":
        review()
    elif JOB == "save":
        pose(5, 0, "run", N_RUN)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mimic_debug.blend"))


main()
