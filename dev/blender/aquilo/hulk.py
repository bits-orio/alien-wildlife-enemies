# Glacier Hulk: a hunched golem of black frozen rock bound with glacier ice.
# A ridge of blue seracs for a back (tallest over the left shoulder), a cracked
# chest window over a glowing frozen core, ice-cased forearms ending in rock
# fists, short pillar legs. Its chunks are held by frost: the joints are
# glowing ice seams.
#   blender -b -P hulk.py -- <out_dir> <job> [samples]
# jobs: preview (run frame 0 in 4 directions, attack frames 3 and 4, death
#       frames 0/5/9), all (run 8, attack 8 x 16 directions, death 10 x 4
#       directions; color, glow, shadow)
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json.
# Rig: bones are matrices computed per frame in root space (2-bone IK for the
# limbs); every part is a rigid mesh placed by its bone's matrix.
import bpy, math, sys, os, json, random
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/hulk"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 96
FPX, SS = 64, 2
N_DIR = 16
ANIMS = {"run": 8, "attack": 8, "death": 9}
DEATH_DIRS = 4
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
rng = random.Random(23)


# ── materials ──────────────────────────────────────────────────────────────
def frost_mask(b, v, lo=0.35, hi=0.85, scale=14.0):
    geo = b.n("ShaderNodeNewGeometry")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(geo.outputs["Normal"], sep.inputs[0])
    up = b.maprange(sep.outputs["Z"], lo, hi)
    n = b.noise(v, scale, 5, 0.65, 0.3)
    return b.math("MULTIPLY", up, b.maprange(n.outputs["Fac"], 0.38, 0.6)), n


def m_rock():
    b = G.NB("rock")
    v = b.coords(1.0)
    mott = b.noise(v, 3.5, 6, 0.62, 0.2)
    grain = b.noise(v, 22.0, 5, 0.6)
    base = b.ramp(mott.outputs["Fac"], [(0.25, G.hexc("#08090c")), (0.5, G.hexc("#161a21")), (0.75, G.hexc("#2a303b")), (0.92, G.hexc("#3e4654"))])
    base = b.mix(b.math("MULTIPLY", b.maprange(grain.outputs["Fac"], 0.6, 0.78), 0.3), base, G.hexc("#4f5a6c"))
    # dark ice-filled cracks
    vc = b.voronoi(b.noise(v, 2.0, 2, 0.5, 0.6).outputs["Color"], 5.0, "DISTANCE_TO_EDGE")
    crack = b.maprange(vc.outputs["Distance"], 0.035, 0.0)
    base = b.mix(b.math("MULTIPLY", crack, 0.85), base, G.hexc("#0f2a44"))
    rime, rn = frost_mask(b, v, 0.55, 0.92, 7.0)
    c = b.mix(b.math("MINIMUM", rime, 0.95), base, G.hexc("#e9f4ff"))
    c = G.ao_dirt(b, c, 0.25, 0.3, (0.004, 0.006, 0.012), 0.85)
    # round 6: a dark pearl sheen on the black rock (not flat): a thin-film
    # specular and a faint nacre toward grazing angles, off the rime
    c = G.pearl(b, v, c, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, b.math("MINIMUM", rime, 1.0)), 0.3), 1.6)
    G.thin_film(b, v, 320, 780, 1.8, 1.9)
    b.set("Base Color", c)
    b.set("Roughness", b.flerp(rime, b.maprange(mott.outputs["Fac"], 0.3, 0.8, 0.3, 0.55), 0.9))
    b.set("Specular IOR Level", 0.8)
    b.set("Coat Weight", 0.25)
    b.set("Coat Roughness", 0.2)
    h = b.math("ADD", b.math("MULTIPLY", grain.outputs["Fac"], 0.6), b.math("MULTIPLY", crack, -0.8))
    h = b.math("ADD", h, b.math("MULTIPLY", rime, 0.5))
    b.set("Normal", b.bump(h, 0.55, 0.03))
    return b.done()


def m_glacier():
    """Glacier ice: deep blue strata, white crust on top, milky cracks."""
    b = G.NB("glacier")
    v = b.coords(1.0)
    t = b.attr("tip")
    warp = b.noise(v, 1.6, 3, 0.5, 1.5)
    wave = b.n("ShaderNodeTexWave", Scale=2.2, Distortion=9.0, **{"Detail": 4.0, "Detail Roughness": 0.7})
    wave.bands_direction = "Z"
    b.l(b.mix(0.25, v, warp.outputs["Color"]), wave.inputs["Vector"])
    strata = b.maprange(wave.outputs["Fac"], 0.0, 1.0, 0.25, 0.75)
    depth = b.noise(v, 2.5, 4, 0.55)
    base = b.ramp(b.math("ADD", b.math("MULTIPLY", strata, 0.45), b.math("MULTIPLY", depth.outputs["Fac"], 0.55)),
                  [(0.25, G.hexc("#103e70")), (0.45, G.hexc("#1f68ad")), (0.62, G.hexc("#3f93d4")), (0.8, G.hexc("#86c8ef"))])
    base = b.mix(b.maprange(t, 0.55, 1.0), base, G.hexc("#d6f1ff"))
    # a few long internal fractures, not a cell mosaic
    vc = b.voronoi(b.mix(0.4, v, b.noise(v, 1.2, 2, 0.5, 2.0).outputs["Color"]), 3.2, "DISTANCE_TO_EDGE")
    crack = b.math("MULTIPLY", b.maprange(vc.outputs["Distance"], 0.012, 0.0), b.maprange(b.noise(v, 2.0, 2).outputs["Fac"], 0.45, 0.6))
    base = b.mix(b.math("MULTIPLY", crack, 0.6), base, G.hexc("#e8f8ff"))
    rime, rn = frost_mask(b, v, 0.45, 0.9, 16.0)
    c = b.mix(b.math("MINIMUM", rime, 0.9), base, G.hexc("#f2f9ff"))
    # round 6: nacre bindings, opal fire inside, prismatic edges
    c = G.pearl(b, v, c, 0.45, 2.2)
    c, _ = G.opal(b, v, c, 0.55, 6.0)
    c = G.prism_rim(b, c, 0.55)
    G.thin_film(b, v, 300, 760, 2.5, 1.8)
    b.set("Base Color", c)
    b.set("Specular IOR Level", 0.9)
    b.set("Subsurface Weight", 0.85)
    b.set("Subsurface Radius", (0.15, 0.45, 1.0))
    b.set("Subsurface Scale", 0.12)
    b.set("Roughness", b.flerp(rime, 0.18, 0.7))
    b.set("Coat Weight", 0.7)
    b.set("Coat Roughness", 0.06)
    b.set("Normal", b.bump(b.math("ADD", crack, b.math("MULTIPLY", rime, 0.6)), 0.4, 0.01))
    return b.done()


def glow_node(b):
    g = b.n("ShaderNodeValue")
    g.name = "GLOW"
    g.outputs[0].default_value = 1.0
    return g.outputs[0]


def m_core():
    b = G.NB("core")
    v = b.coords(1.0)
    g = glow_node(b)
    vc = b.voronoi(v, 9.0, "DISTANCE_TO_EDGE")
    facet = b.maprange(vc.outputs["Distance"], 0.0, 0.08, 1.0, 0.55)
    b.set("Base Color", G.hexc("#bff3ff"))
    b.set("Roughness", 0.1)
    b.set("Coat Weight", 1.0)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.5)
    core = b.maprange(lw.outputs["Facing"], 0.0, 0.9, 1.0, 0.35)
    b.emit((0.7, 0.97, 1.0), b.math("MULTIPLY", b.math("MULTIPLY", b.math("MULTIPLY", core, facet), g), 4.0))
    return b.done()


def m_seam():
    """Frost crystals at the joints: lit faintly by the core."""
    b = G.NB("seam")
    v = b.coords(1.0)
    g = glow_node(b)
    n = b.noise(v, 30.0, 4)
    b.set("Base Color", b.ramp(n.outputs["Fac"], [(0.3, G.hexc("#5fb4e8")), (0.7, G.hexc("#d8f6ff"))]))
    b.set("Subsurface Weight", 1.0)
    b.set("Subsurface Radius", (0.2, 0.6, 1.0))
    b.set("Subsurface Scale", 0.05)
    b.set("Roughness", 0.2)
    G.thin_film(b, v, 350, 800, 12.0, 1.7)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    s = b.maprange(lw.outputs["Facing"], 0.1, 0.9, 1.0, 0.2)
    b.emit((0.6, 0.93, 1.0), b.math("MULTIPLY", b.math("MULTIPLY", s, g), 1.3))
    return b.done()


def m_eye():
    b = G.NB("eye")
    g = glow_node(b)
    b.set("Base Color", (0.03, 0.08, 0.12))
    b.emit((0.8, 0.98, 1.0), b.math("MULTIPLY", g, 6.0))
    return b.done()


M_ROCK, M_ICE, M_CORE, M_SEAM, M_EYE = m_rock(), m_glacier(), m_core(), m_seam(), m_eye()
GLOWING = (M_CORE, M_SEAM, M_EYE)

root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
ATT = []          # (obj, bone, local matrix)
BONES = {}


def attach(o, bone, local=None):
    o.parent = root
    ATT.append([o, bone, local if local is not None else Matrix.Identity(4)])
    return o


def rock(name, center, size, n=36, seed=0, disp=0.04, bev=0.03):
    r = random.Random(seed)
    o = G.obj(name, G.hull_mesh(name, G.blob_points(center, size, n, r)), M_ROCK, None)
    G.bevel(o, bev, 2)
    G.displace(o, "CLOUDS", 0.35, disp, levels=2, simple=True)
    return o


def ice_slab(name, base, axis, w, d, ln, seed=0):
    """A serac: a tall blocky ice slab with a broken top, from base along axis."""
    r = random.Random(seed)
    axis = Vector(axis).normalized()
    side = Vector((1, 0, 0)) if abs(axis.x) < 0.8 else Vector((0, 1, 0))
    side = (side - axis * side.dot(axis)).normalized()
    other = axis.cross(side)
    pts = []
    for k in range(5):
        h = ln * k / 4
        taper = 1.0 - 0.45 * (k / 4) ** 1.5
        for sx in (-1, 1):
            for sy in (-1, 1):
                pts.append(Vector(base) + axis * (h + r.uniform(-0.05, 0.05) * ln) +
                           side * sx * w * taper * r.uniform(0.75, 1.05) + other * sy * d * taper * r.uniform(0.75, 1.05))
    for k in range(3):
        pts.append(Vector(base) + axis * ln * r.uniform(1.0, 1.12) + side * r.uniform(-w, w) * 0.5 + other * r.uniform(-d, d) * 0.4)
    # a broken, slanted top: cut the hull by a tilted plane
    cut_n = (axis + side * r.uniform(-0.8, 0.8) + other * r.uniform(-0.5, 0.5)).normalized()
    cut_d = (Vector(base) + axis * ln * r.uniform(0.82, 0.95)).dot(cut_n)
    pts = [p - cut_n * max(0.0, p.dot(cut_n) - cut_d) for p in pts]
    o = G.obj(name, G.hull_mesh(name, pts, lambda co: {"tip": max(0.0, min(1.0, (co - Vector(base)).dot(axis) / ln))}), M_ICE, None)
    G.bevel(o, 0.025, 2)
    G.displace(o, "CLOUDS", 0.25, 0.025, levels=1, simple=True)
    return o


def crystals(name, center, n, size, seed, mat=None, up=(0, 0, 1)):
    r = random.Random(seed)
    out = []
    for k in range(n):
        ax = Vector(up) + Vector((r.uniform(-0.9, 0.9), r.uniform(-0.9, 0.9), r.uniform(-0.3, 0.3)))
        base = Vector(center) + Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))) * size * 0.4
        o = G.obj(name, G.prism_mesh(name, base, ax, size * r.uniform(0.15, 0.3), size * r.uniform(0.6, 1.2), sides=6, tip=0.35, rng=r, attr="tip"),
                  mat or M_SEAM, None)
        out.append(o)
    return out


# ── body parts (built in bone-local space) ─────────────────────────────────
# chest bone: origin at the chest centre; +Y forward, +Z up
CH = "chest"
attach(rock("torso", (0, 0, 0), (0.95, 0.62, 0.6), 48, 1, 0.05), CH)
for s in (-1, 1):   # the back splits along the spine: two rock ridges with the core between
    attach(rock("trap", (s * 0.42, -0.12, 0.36), (0.4, 0.48, 0.3), 26, 2 + s, 0.04), CH)
bcore = G.obj("bcore", G.hull_mesh("bcore", G.blob_points((0, 0, 0), (0.2, 0.42, 0.2), 44, random.Random(19))), M_CORE, None)
attach(bcore, CH, Matrix.Translation((0, -0.1, 0.44)))
for o in crystals("bcr", (0, -0.1, 0.52), 14, 0.26, 43, M_SEAM, up=(0, 0, 1)):
    attach(o, CH)
for s in (-1, 1):
    # pectoral slabs, cracked open in the middle over the core
    attach(rock("pec", (s * 0.42, 0.42, 0.02), (0.3, 0.2, 0.36), 26, 3 + s, 0.03), CH)
    attach(rock("pecl", (s * 0.3, 0.4, -0.38), (0.28, 0.2, 0.16), 18, 7 + s, 0.02), CH)
    # shoulder masses
    attach(rock("shoulder", (s * 0.82, 0.08, 0.12), (0.42, 0.42, 0.38), 32, 5 + s, 0.04), CH)
core = G.obj("core", G.hull_mesh("core", G.blob_points((0, 0, 0), (0.24, 0.2, 0.26), 40, random.Random(9))), M_CORE, None)
attach(core, CH, Matrix.Translation((0, 0.56, 0.0)))
for o in crystals("ccr", (0, 0.6, 0.0), 11, 0.24, 41, M_SEAM, up=(0, 1, 0.3)):
    attach(o, CH)
# glacier ridge on the back and shoulders: tallest over the left shoulder
RIDGE = [(-0.62, -0.05, 0.35, (-0.35, -0.45, 1), 0.2, 0.15, 1.15),
         (-0.3, -0.25, 0.45, (-0.25, -0.7, 1), 0.18, 0.13, 0.85),
         (0.3, -0.32, 0.45, (0.3, -0.75, 1), 0.16, 0.12, 0.7),
         (0.45, -0.18, 0.38, (0.35, -0.5, 1), 0.17, 0.13, 0.78),
         (0.78, 0.05, 0.32, (0.55, -0.25, 1), 0.13, 0.11, 0.5),
         (-0.9, 0.12, 0.25, (-0.7, -0.1, 1), 0.12, 0.1, 0.55),
         (-0.25, -0.55, 0.15, (-0.2, -1.0, 0.6), 0.15, 0.11, 0.55)]
for i, (x, y, z, ax, w, d, ln) in enumerate(RIDGE):
    attach(ice_slab("slab", (x, y, z), ax, w, d, ln, 100 + i), CH)
for i in range(10):
    r = random.Random(300 + i)
    x = r.choice((-1, 1)) * r.uniform(0.22, 0.85)
    attach(ice_slab("sslab", (x, r.uniform(-0.35, 0.0), 0.3 + 0.1 * r.random()), (x * 0.6 + r.uniform(-0.3, 0.3), -0.6, 1), 0.07, 0.06, r.uniform(0.2, 0.4), 200 + i), CH)

# head bone: small, sunk forward; a heavy brow over two glowing slits
HD = "head"
attach(rock("skull", (0, 0.05, 0), (0.3, 0.32, 0.26), 30, 12, 0.025, 0.02), HD)
attach(rock("brow", (0, 0.22, 0.1), (0.3, 0.12, 0.08), 18, 13, 0.015, 0.015), HD)
attach(rock("jaw", (0, 0.18, -0.16), (0.24, 0.18, 0.1), 20, 14, 0.015, 0.015), HD)
for s in (-1, 1):
    e = G.obj("eye", G.hull_mesh("eye", [Vector((s * 0.11 + dx, 0.31 + dy, 0.03 + dz)) for dx in (-0.06, 0.06) for dy in (-0.02, 0.01) for dz in (-0.012, 0.012)]), M_EYE, None)
    attach(e, HD)
    attach(ice_slab("horn", (s * 0.2, 0.0, 0.12), (s * 0.6, -0.5, 1), 0.05, 0.04, 0.28, 400 + s), HD)

# pelvis bone
PV = "pelvis"
attach(rock("pelvis", (0, 0, 0), (0.55, 0.45, 0.38), 30, 20, 0.04), PV)
attach(rock("belly", (0, 0.3, 0.12), (0.5, 0.35, 0.35), 26, 21, 0.04), PV)

# limbs: parts modelled along +Z from 0 to their length
L_UP, L_FORE, L_THIGH, L_SHIN = 0.78, 0.82, 0.45, 0.42
for s, side in ((-1, "L"), (1, "R")):
    attach(rock("uarm" + side, (0, 0, L_UP * 0.5), (0.27, 0.25, L_UP * 0.58), 28, 30 + s, 0.035), "uarm" + side)
    # the ice gauntlet: a lumpy cast of glacier ice, thicker toward the wrist,
    # built from scattered points (no regular rings), smoothed and displaced
    gr = random.Random(77 + s)
    gpts = []
    for k in range(70):
        z = gr.uniform(0.0, 0.82)
        rr = 0.19 + 0.13 * (z / 0.82) ** 0.8
        a = gr.uniform(0, 2 * math.pi)
        lump = gr.uniform(0.85, 1.12)
        gpts.append(Vector((math.cos(a) * rr * lump, math.sin(a) * rr * 0.88 * lump, z)))
    gaunt = G.obj("fore" + side, G.hull_mesh("fore", gpts, lambda co: {"tip": 0.25 + 0.4 * co.z}), M_ICE, None)
    G.displace(gaunt, "CLOUDS", 0.16, 0.06, levels=2, simple=False)
    attach(gaunt, "fore" + side)
    for k in range(3):   # shards jutting back off the gauntlet
        r = random.Random(90 + k + 7 * s)
        attach(ice_slab("gshard" + side, (s * 0.12, -0.15, 0.25 + 0.2 * k), (s * 0.5, -1.0, 0.6), 0.06, 0.05, r.uniform(0.25, 0.4), 95 + k + 7 * s), "fore" + side)
    attach(rock("forerock" + side, (0, -0.05, L_FORE * 0.25), (0.25, 0.22, L_FORE * 0.33), 22, 42 + s, 0.03), "fore" + side)
    for k in range(4):   # icicles hanging off the forearm's outer edge
        r = random.Random(50 + k + 10 * s)
        o = G.obj("icicle", G.prism_mesh("icicle", Vector((s * 0.2 + r.uniform(-0.05, 0.05), -0.18, L_FORE * (0.25 + 0.17 * k))),
                                         Vector((s * 0.4, -1.0, -0.2)), 0.035, r.uniform(0.15, 0.3), sides=6, tip=0.6, rng=r, attr="tip"), M_ICE, None)
        attach(o, "fore" + side)
    attach(rock("fist" + side, (0, 0, 0), (0.34, 0.36, 0.3), 30, 60 + s, 0.035), "fist" + side)
    for k in range(4):   # knuckles
        attach(rock("knuckle" + side, (-0.2 + 0.13 * k, 0.26, 0.05), (0.09, 0.09, 0.09), 12, 70 + k + 10 * s, 0.012, 0.012), "fist" + side)
    attach(rock("thigh" + side, (0, 0, L_THIGH * 0.5), (0.27, 0.26, L_THIGH * 0.62), 22, 80 + s, 0.03), "thigh" + side)
    attach(rock("shin" + side, (0, 0, L_SHIN * 0.5), (0.25, 0.24, L_SHIN * 0.62), 22, 85 + s, 0.03), "shin" + side)
    attach(rock("foot" + side, (0, 0.08, 0.0), (0.27, 0.34, 0.14), 20, 90 + s, 0.02), "foot" + side)
    # glowing frost seams at the joints
    for bone, at, n in (("uarm" + side, (0, 0, 0.02), 5), ("fore" + side, (0, 0, 0.0), 5), ("fist" + side, (0, -0.15, 0.1), 3),
                        ("thigh" + side, (0, 0, 0.0), 3), ("shin" + side, (0, 0, 0.0), 3)):
        for o in crystals("seam", at, n, 0.17, hash((bone, n)) % 1000):
            attach(o, bone)


# ── rig ────────────────────────────────────────────────────────────────────
def trs(pos, rx=0.0, ry=0.0, rz=0.0):
    return Matrix.Translation(pos) @ Euler((rx, ry, rz), "ZXY").to_matrix().to_4x4()


def seg(a, b, pole):
    """Matrix of a +Z segment from a to b, local +Y toward the pole side."""
    z = (b - a).normalized()
    y = (pole - z * pole.dot(z))
    if y.length < 1e-6:
        y = z.orthogonal()
    y.normalize()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = a
    return m


def ik(a, target, l1, l2, pole):
    d = target - a
    dist = max(0.05, min(d.length, (l1 + l2) * 0.999))
    dn = d.normalized()
    cos_a = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
    ang = math.acos(max(-1.0, min(1.0, cos_a)))
    p = (pole - dn * pole.dot(dn)).normalized()
    elbow = a + (dn * math.cos(ang) + p * math.sin(ang)) * l1
    end = a + dn * dist
    return elbow, end


SHOULDER = {"L": Vector((-0.95, 0.12, 0.05)), "R": Vector((0.95, 0.12, 0.05))}
HIP = {"L": Vector((-0.42, -0.05, -0.15)), "R": Vector((0.42, -0.05, -0.15))}


def solve(chest, head, pelvis, fists, feet, fist_rot=None):
    """chest/head/pelvis: matrices; fists/feet: {side: position}."""
    BONES.clear()
    BONES["chest"], BONES["head"], BONES["pelvis"] = chest, head, pelvis
    for side, s in (("L", -1), ("R", 1)):
        sh = chest @ SHOULDER[side]
        f = fists[side]
        pole = Vector((s * 0.8, -0.7, 0.3))
        elbow, wrist = ik(sh, f + Vector((0, 0, 0.32)), L_UP, L_FORE, pole)
        BONES["uarm" + side] = seg(sh, elbow, Vector((0, 1, 0)))
        BONES["fore" + side] = seg(elbow, wrist, Vector((0, 1, 0)))
        fr = fist_rot[side] if fist_rot else 0.0
        BONES["fist" + side] = trs(wrist - Vector((0, 0, 0.18)), fr, 0, s * 0.15)
        hip = pelvis @ HIP[side]
        ft = feet[side]
        knee, ankle = ik(hip, ft + Vector((0, 0, 0.12)), L_THIGH, L_SHIN, Vector((0, 1, 0.2)))
        BONES["thigh" + side] = seg(hip, knee, Vector((0, 1, 0)))
        BONES["shin" + side] = seg(knee, ankle, Vector((0, 1, 0)))
        BONES["foot" + side] = trs(ft + Vector((0, 0, 0.1)), 0, 0, s * 0.1)


def apply_bones():
    for o, bone, local in ATT:
        o.matrix_basis = BONES[bone] @ local


def set_glow(k):
    if G.STATE["pass"] == "color":
        k = min(k, 0.45)
    for m in GLOWING:
        m.node_tree.nodes["GLOW"].outputs[0].default_value = k


# ── poses ──────────────────────────────────────────────────────────────────
FIST_REST = {"L": Vector((-1.05, 0.6, 0.0)), "R": Vector((1.05, 0.6, 0.0))}
FOOT_REST = {"L": Vector((-0.5, -0.5, 0.0)), "R": Vector((0.5, -0.5, 0.0))}
STRIDE = 0.75


def stance(t=0.0, bob=0.0):
    pelvis = trs(Vector((0, -0.45, 0.78 + bob)), -0.25, 0.0, 0.0)
    chest = trs(Vector((0, 0.15, 1.32 + bob)), -0.42, 0.0, 0.0)
    head = chest @ trs(Vector((0, 0.72, 0.3)), 0.3, 0, 0)
    return pelvis, chest, head


def walk_target(rest, t, phase, lift):
    ph = (t + phase) % 1.0
    duty = 0.6
    if ph < duty:
        return rest + Vector((0, STRIDE * (0.5 - ph / duty), 0))
    u = (ph - duty) / (1 - duty)
    return rest + Vector((0, STRIDE * (-0.5 + G.smoothstep(0, 1, u)), lift * math.sin(math.pi * u)))


def pose_run(f):
    t = f / ANIMS["run"]
    bob = 0.05 * math.cos(4 * math.pi * t)
    sway = 0.07 * math.sin(2 * math.pi * t)
    yaw = 0.1 * math.sin(2 * math.pi * t)
    pelvis = trs(Vector((sway * 0.5, -0.45, 0.78 + bob)), -0.25, sway * 0.6, -yaw * 0.6)
    chest = trs(Vector((sway, 0.15, 1.32 + bob)), -0.42 - 0.03 * math.cos(4 * math.pi * t), -sway * 1.2, yaw)
    head = chest @ trs(Vector((0, 0.72, 0.3)), 0.3 + 0.06 * math.cos(4 * math.pi * t), 0, -yaw * 0.5)
    fists = {"L": walk_target(FIST_REST["L"], t, 0.0, 0.35), "R": walk_target(FIST_REST["R"], t, 0.5, 0.35)}
    feet = {"L": walk_target(FOOT_REST["L"], t, 0.5, 0.18), "R": walk_target(FOOT_REST["R"], t, 0.0, 0.18)}
    solve(chest, head, pelvis, fists, feet)
    set_glow(0.85 + 0.15 * math.cos(2 * math.pi * t))


# ground-pound keys: (rise, back tilt, fist height, fist forward)
POUND = [(-0.08, 0.05, 0.0, 0.85),     # 0 crouch
         (0.12, -0.05, 0.9, 0.7),      # 1 rising
         (0.32, -0.3, 2.0, 0.35),      # 2 fists up
         (0.38, -0.38, 2.35, 0.25),    # 3 peak (end of warmup)
         (-0.18, 0.75, 0.0, 1.45),     # 4 SLAM
         (-0.22, 0.8, 0.0, 1.5),       # 5 follow-through
         (-0.08, 0.55, 0.05, 1.2),     # 6 recover
         (0.0, 0.25, 0.0, 0.95)]       # 7 back to stance


def pose_attack(f):
    rise, tilt, fz, fy = POUND[f]
    pelvis = trs(Vector((0, -0.5, 0.78 + rise * 0.6)), -(0.25 + tilt * 0.3), 0, 0)
    chest = trs(Vector((0, 0.15 + tilt * 0.25, 1.32 + rise)), -(0.42 + tilt * 0.6), 0, 0)
    head = chest @ trs(Vector((0, 0.72, 0.3)), 0.3 + tilt * 0.3, 0, 0)
    spread = 0.5 if fz > 1.0 else (0.55 if f in (4, 5) else 1.0)
    fists = {s: Vector((sx * 1.05 * spread, fy, fz)) for s, sx in (("L", -1), ("R", 1))}
    feet = {"L": FOOT_REST["L"] + Vector((0, 0.1 if f >= 4 else 0, 0)), "R": FOOT_REST["R"] + Vector((0, 0.1 if f >= 4 else 0, 0))}
    rot = {"L": -1.2 if fz > 1.0 else 0.0, "R": -1.2 if fz > 1.0 else 0.0}
    solve(chest, head, pelvis, fists, feet, rot)
    set_glow([0.9, 1.1, 1.5, 1.9, 2.6, 2.0, 1.3, 1.0][f])


# death: every part leaves its stance place, falls and settles in a heap
DEATH = {}


def death_plan():
    pelvis, chest, head = stance()
    solve(chest, head, pelvis, dict(FIST_REST), dict(FOOT_REST))
    r = random.Random(500)
    for i, (o, bone, local) in enumerate(ATT):
        m0 = BONES[bone] @ local
        p0 = m0.to_translation()
        # where it comes to rest: slumped forward and spread out
        ang = math.atan2(p0.y + 0.4, p0.x) + r.uniform(-0.4, 0.4)
        out = 0.25 + 0.55 * min(1.0, p0.z / 2.2) + r.uniform(0, 0.25)
        p1 = Vector((p0.x * 0.75 + math.cos(ang) * out * 0.6, p0.y * 0.7 + 0.35 + math.sin(ang) * out * 0.5, 0.0))
        dims = o.dimensions
        p1.z = 0.12 + 0.25 * min(dims) * 0.5
        rot = Euler((r.uniform(-1.4, 1.4), r.uniform(-1.4, 1.4), r.uniform(-0.8, 0.8))).to_matrix().to_4x4()
        delay = max(0.0, 0.18 + 0.22 * (1.0 - p0.z / 2.4) + r.uniform(-0.05, 0.08))
        if bone.startswith(("foot", "shin")):
            delay = 0.45
        DEATH[i] = (m0, p1, rot, delay)


def pose_death(f):
    t = f / (ANIMS["death"] - 1)
    for i, (o, bone, local) in enumerate(ATT):
        m0, p1, rot, delay = DEATH[i]
        u = G.smoothstep(delay, min(1.0, delay + 0.45), t)
        p0 = m0.to_translation()
        # fall: an arc that drops faster at the end, a small bounce
        drop = u * u
        pos = p0.lerp(p1, u)
        pos.z = p0.z + (p1.z - p0.z) * drop + 0.05 * math.sin(math.pi * u) * (1 - u)
        shake = 0.02 * math.sin(37 * i + 9 * t) * (1 - u) * G.smoothstep(0.0, 0.15, t)
        r0 = m0.to_3x3().to_4x4()
        rr = r0.lerp(rot @ r0, u) if hasattr(r0, "lerp") else r0
        q = m0.to_quaternion().slerp((rot @ m0).to_quaternion(), u)
        o.matrix_basis = Matrix.Translation(pos + Vector((shake, 0, 0))) @ q.to_matrix().to_4x4()
    # the core flares, then goes dark
    set_glow(max(0.0, 2.5 * math.exp(-((t - 0.05) / 0.1) ** 2) + 0.9 * (1 - G.smoothstep(0.1, 0.45, t)) - 0.05))


def pose(anim, f):
    if anim == "run":
        pose_run(f)
        apply_bones()
    elif anim == "attack":
        pose_attack(f)
        apply_bones()
    else:
        pose_death(f)
    bpy.context.view_layer.update()


SCALE = 1.45
RPX = 96          # raw px per tile (the sheets are built at 44 px per tile)
root.scale = (SCALE, SCALE, SCALE)
W_T, H_T, CY = 5.0 * SCALE, 5.9 * SCALE, 0.95 * SCALE
G.camera(W_T, H_T, CY, RPX)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, H_T, CY, RPX, 0.0))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
pose_run(0)
apply_bones()
bpy.context.view_layer.update()
death_plan()


def shoot(ps, anim, d, f):
    pose(anim, f)
    n = N_DIR if anim != "death" else DEATH_DIRS
    root.rotation_euler = (0, 0, -2 * math.pi * d / n)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


if JOB == "preview":
    G.set_pass("color")
    for d in (0, 2, 6, 10):
        shoot("color", "run", d, 0)
    shoot("color", "attack", 2, 3)
    shoot("color", "attack", 2, 4)
    for f in (0, 5, 9):
        shoot("color", "death", 1, f)
    G.set_pass("glow")
    shoot("glow", "run", 2, 0)
else:
    passes = argv[3].split(",") if len(argv) > 3 else ["color", "glow", "shadow"]
    anims = argv[4].split(",") if len(argv) > 4 else list(ANIMS)
    for ps in passes:
        G.set_pass(ps)
        if ps == "shadow":
            # the shadow falls a long way east: a canvas widened to the right
            SW, SCX = W_T + 3.6 * SCALE, 1.8 * SCALE
            G.camera(SW, H_T, CY, RPX, SCX)
            with open(os.path.join(OUT, "canvas-shadow.txt"), "w") as fh:
                fh.write("%g %g %g %d %g\n" % (SW, H_T, CY, RPX, SCX))
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for anim in anims:
            if anim == "death" and ps == "glow":
                continue
            n = N_DIR if anim != "death" else DEATH_DIRS
            for d in range(n):
                for f in range(ANIMS[anim]):
                    shoot(ps, anim, d, f)
            print("ANIM", ps, anim, flush=True)
print("ALL_DONE")
