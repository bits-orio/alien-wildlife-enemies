# Shard Harrier: a glass manta of overlapping crystal plates on a dark navy
# skeleton, two curled horns in front, a whip tail with a crystal barb. It
# flies about 1.5 tiles above the floor; its shadow falls on the ground plane
# (the shadow pass), offset by the height like a vanilla flyer's.
#   blender -b -P harrier.py -- <out_dir> <job> [samples]
# jobs: preview (glide frames 0 and 2 in 4 directions, a dive frame, the
#       corpse, a glow frame), all (run 8, attack 8 x 16 directions, corpse 4;
#       color, glow, shadow)
import bpy, math, sys, os, json, random
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/harrier"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 96
FPX, SS = 64, 2
N_DIR = 16
ANIMS = {"run": 8, "attack": 6, "corpse": 4}
HEIGHT = 1.5
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
rng = random.Random(31)


# ── materials ──────────────────────────────────────────────────────────────
def glow_node(b):
    g = b.n("ShaderNodeValue")
    g.name = "GLOW"
    g.outputs[0].default_value = 1.0
    return g.outputs[0]


def m_bone():
    """Dark navy skeleton: spine, ribs, horns, tail."""
    b = G.NB("hbone")
    v = b.coords(1.0)
    t = b.attr("tip")
    mott = b.noise(v, 18.0, 5, 0.6)
    c = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#080d1a")), (0.6, G.hexc("#16223e")), (0.85, G.hexc("#2c4268"))])
    c = b.mix(b.maprange(t, 0.75, 1.0), c, G.hexc("#9fd6f2"))
    c = G.pearl(b, v, c, 0.6, 5.0)            # round 6: a dark nacre skeleton
    G.thin_film(b, v, 300, 760, 6.0, 1.9)
    b.set("Base Color", c)
    b.set("Specular IOR Level", 1.0)
    b.set("Roughness", 0.18)
    b.set("Coat Weight", 0.7)
    b.set("Coat Roughness", 0.1)
    b.set("Normal", b.bump(mott.outputs["Fac"], 0.25, 0.01))
    return b.done()


def m_plate():
    """Crystal plates: frosted glass lit from inside, glowing edges."""
    b = G.NB("plate")
    v = b.coords(1.0)
    g = glow_node(b)
    edge = b.attr("edge")        # 0 at the plate centre .. 1 at its rim
    row = b.attr("row")          # 0 root .. 1 wing tip
    frost = b.noise(v, 40.0, 5, 0.6)
    cr = b.voronoi(v, 22.0, "DISTANCE_TO_EDGE")
    crack = b.maprange(cr.outputs["Distance"], 0.03, 0.0)
    tone = b.noise(v, 6.0, 3, 0.5)
    base = b.ramp(b.math("ADD", b.math("MULTIPLY", row, 0.7), b.math("MULTIPLY", tone.outputs["Fac"], 0.3)),
                  [(0.15, G.hexc("#0a2a50")), (0.45, G.hexc("#17528f")), (0.75, G.hexc("#2f80c4")), (1.0, G.hexc("#6cb8e8"))])
    base = b.mix(b.math("MULTIPLY", b.maprange(edge, 0.88, 1.0), 0.75), base, G.hexc("#c8efff"))
    base = b.mix(b.math("MULTIPLY", crack, 0.35), base, G.hexc("#d8f3ff"))
    # round 6: opal fire in every plate (each flashes a different colour at a
    # different angle), nacre over it, prismatic dispersion on the rims
    base = G.pearl(b, v, base, 0.4, 4.0)
    base, _ = G.opal(b, v, base, 0.75, 7.0)
    base = G.prism_rim(b, base, 0.5)
    G.thin_film(b, v, 320, 780, 5.0, 1.85)
    b.set("Base Color", base)
    b.set("Roughness", b.maprange(frost.outputs["Fac"], 0.35, 0.65, 0.18, 0.4))
    b.set("Coat Weight", 0.35)
    b.set("Coat Roughness", 0.08)
    b.set("Specular IOR Level", 0.45)
    rim = b.math("POWER", b.maprange(edge, 0.75, 1.0), 2.0)
    s = b.math("ADD", b.math("MULTIPLY", rim, 1.6), b.math("MULTIPLY", crack, 0.25))
    b.emit((0.65, 0.95, 1.0), b.math("MULTIPLY", s, g))
    b.set("Normal", b.bump(b.math("ADD", frost.outputs["Fac"], crack), 0.2, 0.004))
    return b.done()


def m_membrane():
    b = G.NB("membrane")
    v = b.coords(1.0)
    n = b.noise(v, 8.0, 4)
    b.set("Base Color", b.ramp(n.outputs["Fac"], [(0.3, G.hexc("#0b1428")), (0.8, G.hexc("#1b2f52"))]))
    b.set("Roughness", 0.4)
    b.set("Subsurface Weight", 0.3)
    b.set("Subsurface Radius", (0.2, 0.4, 1.0))
    b.set("Subsurface Scale", 0.02)
    return b.done()


def m_eye():
    b = G.NB("heye")
    g = glow_node(b)
    b.set("Base Color", (0.02, 0.05, 0.1))
    b.emit((0.8, 0.98, 1.0), b.math("MULTIPLY", g, 5.0))
    return b.done()


def m_trail():
    """Glitter streaming off the wing tips: glow pass only."""
    b = G.NB("htrail")
    g = glow_node(b)
    t = b.attr("tip")
    v = b.coords(1.0)
    vo = b.voronoi(v, 60.0, "F1")
    dots = b.math("POWER", b.maprange(vo.outputs["Distance"], 0.25, 0.0), 2.0)
    fade = b.math("POWER", b.math("SUBTRACT", 1.0, t), 1.5)
    b.set("Base Color", (0, 0, 0))
    b.emit((0.85, 0.97, 1.0), b.math("MULTIPLY", g, 2.5))
    return b.done()


M_BONE, M_PLATE, M_MEM, M_EYE, M_TR = m_bone(), m_plate(), m_membrane(), m_eye(), m_trail()
GLOWING = (M_PLATE, M_EYE, M_TR)

root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("body", None)
G.link(body, creature=False)
body.parent = root


def replace(o, me, mat):
    me.materials.append(mat)
    old = o.data
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


# body: a flattened diamond with a dorsal keel (static, in body space)
def body_fn(u, v):
    a = 2 * math.pi * u
    r = math.sin(math.pi * v)
    y = 0.48 - 0.98 * v
    w = 0.26 * r * (1 - 0.35 * v) + 0.02
    x = w * math.cos(a)
    z = 0.075 * r * math.sin(a) * (1.35 if math.sin(a) > 0 else 0.7) + 0.035 * r * max(0.0, math.sin(a)) ** 8
    return Vector((x, y, z)), {"tip": 0.0}


G.obj("hbody", G.grid_mesh("hbody", 32, 20, body_fn, wrap_u=True), M_BONE, body, subsurf=1)
for s in (-1, 1):
    e = G.obj("heye", G.grid_mesh("heye", 10, 6, lambda u, v: (Vector((0.02 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                                   0.02 * math.sin(math.pi * v) * math.sin(2 * math.pi * u),
                                                                   0.02 * math.cos(math.pi * v))), {}), cap0=True, cap1=True), M_EYE, body)
    e.location = (s * 0.13, 0.36, 0.035)
# dorsal crystal crest along the spine
for i in range(5):
    y = 0.22 - 0.13 * i
    G.obj("crest", G.prism_mesh("crest", Vector((rng.uniform(-0.01, 0.01), y, 0.06)), Vector((0, -0.9, 1)), 0.022, 0.12 - 0.015 * i,
                                sides=6, tip=0.4, rng=rng, attr="edge"), M_PLATE, body)

# ── wings ──────────────────────────────────────────────────────────────────
SPAN = 1.2


def le(u): return 0.36 - 0.55 * u ** 1.25          # leading edge y
def te(u): return -0.42 + 0.30 * u ** 0.8          # trailing edge y


def wing_point(s, u, v, flap, wave, fold):
    """Point on wing s (-1/1) at span u (0 root .. 1 tip), chord v (0 lead .. 1 trail)."""
    x = s * (0.22 + (SPAN - 0.22) * u * (1 - 0.35 * fold))
    y = le(u) + (te(u) - le(u)) * v - fold * 0.35 * u ** 1.5
    z = flap * u ** 1.5 + wave * math.sin(math.pi * v) * u + 0.05 * math.sin(math.pi * v) * (1 - u)
    return Vector((x, y, z))


plates = []
for s in (-1, 1):
    for row in range(7):
        u0 = 0.06 + row * 0.145
        n = 6 - row // 2
        for k in range(n):
            v0 = 0.06 + 0.86 * k / max(1, n - 1)
            size = 0.21 * (1 - 0.5 * u0)
            # a flat crystal shingle: a fan of a centre and a 7-point rim (a
            # hexagon drawn out to a point at the back), top and bottom faces
            r = random.Random(1000 + s * 100 + row * 10 + k)
            rim = []
            for j in range(6):
                a = 2 * math.pi * j / 6 + r.uniform(-0.15, 0.15)
                rr = size * r.uniform(0.8, 1.05)
                rim.append(Vector((math.cos(a) * rr * 0.8, math.sin(a) * rr, 0.0)))
            rim.insert(5, Vector((0, -size * 1.3, 0)))
            import bmesh as _bm
            bm = _bm.new()
            vals = []
            top_c = bm.verts.new((0, 0, 0.016)); vals.append(0.0)
            bot_c = bm.verts.new((0, 0, -0.012)); vals.append(0.0)
            top = [bm.verts.new(q + Vector((0, 0, 0.006))) for q in rim]; vals += [1.0] * len(rim)
            bot = [bm.verts.new(q - Vector((0, 0, 0.006))) for q in rim]; vals += [1.0] * len(rim)
            n7 = len(rim)
            for j in range(n7):
                jj = (j + 1) % n7
                bm.faces.new((top_c, top[j], top[jj]))
                bm.faces.new((bot_c, bot[jj], bot[j]))
                bm.faces.new((top[j], bot[j], bot[jj], top[jj]))
            me = bpy.data.meshes.new("plate")
            bm.to_mesh(me)
            bm.free()
            G.set_attrs(me, {"edge": vals, "row": [u0] * len(vals)})
            o = G.obj("plate", me, M_PLATE, root)
            G.bevel(o, 0.006, 1)
            plates.append({"o": o, "s": s, "u": u0, "v": v0, "tilt": r.uniform(-0.15, 0.15)})

membranes = {}
ribs = {}
trails = {}


def build_wing(s, flap, wave, fold, glow_trail):
    nu, nv = 14, 8
    me = G.grid_mesh("mem", nu, nv, lambda u, v: (wing_point(s, u, v, flap, wave, fold), {"tip": 0.0}), wrap_u=False)
    if s not in membranes:
        membranes[s] = G.obj("mem", me, M_MEM, root)
        me.materials.append(M_MEM) if not me.materials else None
    else:
        replace(membranes[s], me, M_MEM)
    sol = membranes[s].modifiers.get("t") or membranes[s].modifiers.new("t", "SOLIDIFY")
    sol.thickness = 0.02
    # ribs: the leading edge and two inner spars
    for k, vv in enumerate((0.0, 0.35, 0.65)):
        pts = [wing_point(s, i / 12, vv, flap, wave, fold) + Vector((0, 0, 0.018)) for i in range(13)]
        rm = G.sweep("rib", pts, lambda t, k=k: (0.035 if k == 0 else 0.018) * (1 - 0.8 * t) + 0.004, sides=8,
                     attr_fn=lambda t, a: {"tip": G.smoothstep(0.85, 1.0, t)}, tip=0.03 if k == 0 else 0.01)
        key = (s, k)
        if key not in ribs:
            rm.materials.append(M_BONE)
            ribs[key] = G.obj("rib", rm, None, root)
        else:
            replace(ribs[key], rm, M_BONE)
    for p in plates:
        if p["s"] != s:
            continue
        u, v = p["u"], p["v"]
        a = wing_point(s, u, v, flap, wave, fold)
        du = (wing_point(s, min(1, u + 0.02), v, flap, wave, fold) - wing_point(s, max(0, u - 0.02), v, flap, wave, fold)).normalized()
        dv = (wing_point(s, u, min(1, v + 0.02), flap, wave, fold) - wing_point(s, u, max(0, v - 0.02), flap, wave, fold)).normalized()
        nrm = du.cross(dv).normalized() * s
        if nrm.z < 0:
            nrm = -nrm
        yax = -dv                                         # plate points backward along the chord
        yax = (yax - nrm * yax.dot(nrm)).normalized()
        xax = yax.cross(nrm)
        m = Matrix((xax, yax, nrm)).transposed().to_4x4()
        m.translation = a + nrm * (0.03 + 0.012 * p["v"])
        p["o"].matrix_basis = m @ Matrix.Rotation(p["tilt"], 4, "Z")
    # glitter streaming off the wing tip (glow pass only): beads that shrink
    tip = wing_point(s, 1.0, 0.5, flap, wave, fold)
    if s not in trails:
        trails[s] = []
        for i in range(10):
            me = G.grid_mesh("spark", 8, 5, lambda u, v: (Vector((math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                                math.sin(math.pi * v) * math.sin(2 * math.pi * u), math.cos(math.pi * v))), {"tip": 0.0}),
                             cap0=True, cap1=True)
            trails[s].append(G.obj("spark", me, M_TR, root))
    r = random.Random(500 + s)
    for i, o in enumerate(trails[s]):
        f = (i + 1) / 10
        o.location = tip + Vector((r.uniform(-0.06, 0.06) * (1 + 3 * f), -0.12 - 1.0 * f, -0.12 * f + r.uniform(-0.05, 0.05)))
        k = 0.035 * (1 - 0.7 * f) * r.uniform(0.6, 1.3)
        o.scale = (k, k, k)
        o.hide_render = not glow_trail


# horns and tail (rebuilt per frame)
horns, tail = {}, {}


def build_soft(t, curl, sway):
    for s in (-1, 1):
        b0 = Vector((s * 0.15, 0.42, 0.01))
        pts = G.bezier(b0, b0 + Vector((s * 0.06, 0.14, 0.0)), b0 + Vector((s * (0.02 - 0.06 * curl), 0.24, 0.03 + 0.04 * curl)),
                       b0 + Vector((-s * (0.04 + 0.06 * curl), 0.2 - 0.05 * curl, 0.05 + 0.05 * curl)), 12)
        me = G.sweep("horn", pts, lambda tt: 0.035 * (1 - 0.75 * tt) + 0.005, sides=8, attr_fn=lambda tt, a: {"tip": G.smoothstep(0.7, 1.0, tt)})
        if s not in horns:
            me.materials.append(M_BONE)
            horns[s] = G.obj("horn", me, None, body)
        else:
            replace(horns[s], me, M_BONE)
    pts = []
    for i in range(16):
        f = i / 15
        pts.append(Vector((0.18 * sway * math.sin(2 * math.pi * t - 2.5 * f) * f, -0.45 - 0.95 * f, -0.02 - 0.06 * f + 0.05 * math.sin(2 * math.pi * t - 2 * f) * f)))
    me = G.sweep("tail", pts, lambda tt: 0.03 * (1 - 0.85 * tt) + 0.004, sides=8, attr_fn=lambda tt, a: {"tip": G.smoothstep(0.9, 1.0, tt)})
    if "t" not in tail:
        me.materials.append(M_BONE)
        tail["t"] = G.obj("tail", me, None, body)
        tail["barb"] = G.obj("barb", G.prism_mesh("barb", Vector((0, 0, 0)), Vector((0, -1, 0.1)), 0.03, 0.16, sides=6, tip=0.5, rng=rng, attr="edge"), M_PLATE, body)
    else:
        replace(tail["t"], me, M_BONE)
    tail["barb"].location = pts[-1]
    d = (pts[-1] - pts[-2]).normalized()
    tail["barb"].rotation_euler = Vector((0, -1, 0.1)).normalized().rotation_difference(d).to_euler()


def set_glow(k):
    if G.STATE["pass"] == "color":
        k = min(k, 0.12)
    for m in GLOWING:
        m.node_tree.nodes["GLOW"].outputs[0].default_value = k


CORPSE = []


def show_live(on):
    for o in list(body.children) + [p["o"] for p in plates] + list(membranes.values()) + list(ribs.values()):
        o.hide_render = not on
    for lst in trails.values():
        for o in lst:
            o.hide_render = True
    for o in CORPSE:
        o.hide_render = on


def place_body(z, pitch, roll=0.0):
    body.location = (0, 0, z)
    body.rotation_euler = (pitch, roll, 0)
    root_children_follow(z, pitch, roll)


WING_PARENT = None


def root_children_follow(z, pitch, roll):
    # wings, plates, ribs and trails are built in body space: give them the body's transform
    M = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y")
    for o in list(membranes.values()) + list(ribs.values()):
        o.matrix_basis = M
    for lst in trails.values():
        for o in lst:
            o.matrix_basis = M @ o.matrix_basis
    for p in plates:
        p["o"].matrix_basis = M @ p["o"].matrix_basis


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    if anim == "corpse":
        show_live(False)
        set_glow(0.1)
        return
    show_live(True)
    glow_trail = G.STATE["pass"] == "glow"
    if anim == "run":
        t = f / ANIMS["run"]
        flap = 0.42 * math.sin(2 * math.pi * t)
        wave = 0.06 * math.sin(2 * math.pi * t - 1.2)
        build_wing(-1, flap, wave, 0.0, glow_trail)
        build_wing(1, flap, wave, 0.0, glow_trail)
        build_soft(t, 0.0, 1.0)
        place_body(HEIGHT - 0.1 * math.sin(2 * math.pi * t), -0.04 * math.cos(2 * math.pi * t))
        set_glow(0.85 + 0.15 * math.sin(2 * math.pi * t))
    else:
        t = f / ANIMS["attack"]
        # stoop: wings rise and sweep back (0..0.35), dive and slash (0.35..0.6), climb (0.6..1)
        up = G.smoothstep(0.0, 0.35, t) * (1 - G.smoothstep(0.4, 0.55, t))
        dive = G.smoothstep(0.3, 0.5, t) * (1 - G.smoothstep(0.62, 1.0, t))
        flap = 0.5 * up - 0.25 * dive
        fold = 0.9 * dive + 0.3 * up
        build_wing(-1, flap, 0.05, fold, glow_trail)
        build_wing(1, flap, 0.05, fold, glow_trail)
        build_soft(t, dive, 1.6)
        place_body(HEIGHT + 0.15 * up - 0.75 * dive, 0.45 * dive - 0.1 * up)
        set_glow(1.0 + 1.6 * math.exp(-((t - 0.5) / 0.14) ** 2))
    bpy.context.view_layer.update()


def build_corpse():
    r = random.Random(77)
    for k in range(16):
        a = r.uniform(0, 2 * math.pi)
        rad = r.uniform(0.05, 0.75)
        c = Vector((math.cos(a) * rad, math.sin(a) * rad * 0.9, 0.012))
        size = r.uniform(0.07, 0.15)
        pts = []
        for j in range(5):
            aa = 2 * math.pi * j / 5 + r.uniform(-0.3, 0.3)
            for dz in (0.0, 0.02):
                pts.append(c + Vector((math.cos(aa) * size, math.sin(aa) * size * 0.7, dz)))
        o = G.obj("cplate", G.hull_mesh("cplate", pts, lambda co: {"edge": 0.7, "row": 0.5}), M_PLATE, root)
        o.rotation_euler = (r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), 0)
        CORPSE.append(o)
    o = G.obj("cbody", G.grid_mesh("cbody", 24, 14, body_fn, wrap_u=True), M_BONE, root, subsurf=1)
    o.location = (0.05, 0.0, 0.04)
    o.rotation_euler = (0, 0.25, 0.6)
    CORPSE.append(o)
    for k in range(3):
        p0 = Vector((r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), 0.02))
        p1 = p0 + Vector((r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), 0.0))
        o = G.obj("crib", G.sweep("crib", G.bezier(p0, p0.lerp(p1, 0.3) + Vector((0, 0, 0.03)), p0.lerp(p1, 0.7), p1, 8),
                                  lambda t: 0.018 * (1 - 0.7 * t), sides=6, attr_fn=lambda t, a: {"tip": t}), M_BONE, root)
        CORPSE.append(o)


# first build so every object exists, then the corpse
build_wing(-1, 0, 0, 0, False)
build_wing(1, 0, 0, 0, False)
build_soft(0, 0, 1)
build_corpse()

root.scale = (0.85, 0.85, 0.85)
W_T, H_T, CY, CX = 5.6, 4.0, 1.0, 1.1
G.camera(W_T, H_T, CY, FPX * SS, CX)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, H_T, CY, FPX * SS, CX))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))


def shoot(ps, anim, d, f):
    pose(anim, f)
    n = N_DIR if anim != "corpse" else 4
    root.rotation_euler = (0, 0, -2 * math.pi * d / n)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


if JOB == "preview":
    G.set_pass("color")
    for d in (0, 3, 6, 12):
        shoot("color", "run", d, 0)
    shoot("color", "run", 3, 2)
    shoot("color", "attack", 3, 4)
    shoot("color", "corpse", 0, 0)
    G.set_pass("glow")
    shoot("glow", "run", 3, 0)
    G.set_pass("shadow")
    shoot("shadow", "run", 3, 0)
else:
    for ps in ("color", "glow", "shadow"):
        G.set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for anim, nf in ANIMS.items():
            if anim == "corpse" and ps == "glow":
                continue
            nd = N_DIR if anim != "corpse" else 4
            for d in range(nd):
                for f in range(nf if anim != "corpse" else 1):
                    shoot(ps, anim, d, f)
            print("ANIM", ps, anim, flush=True)
print("ALL_DONE")
