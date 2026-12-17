# Bloat Fly (Gleba's flyer), round 4: a mire blowfly gorged on spores. Dark
# mossy thorax and head with big compound eyes, two pairs of smoky veined
# wings, six dangling legs, a swollen abdomen that glows acid yellow-green.
# It hovers HOVER tiles above the floor; its shadow falls on the floor.
#   blender -b -P bloatfly.py -- <out_dir> <job> [samples]
# jobs: preview (4 directions, fly frame 0), all (fly 8, attack 8, corpse 1
# frames x 16 directions; color / glow / shadow passes)
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json.
import bpy, math, sys, os, json, random
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gcommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/bloatfly"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 96
FPX, SS = 48, 2
N_DIR = 16
ANIMS = {"fly": 5, "attack": 5, "corpse": 1}
HOVER = 2.1
SCALE = 1.1
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
ACID = (0.78, 1.0, 0.23)


# ── materials ──────────────────────────────────────────────────────────────
def m_thorax():
    b = G.NB("thorax")
    v = b.coords(1.0)
    band = b.attr("band")
    mott = b.noise(v, 14.0, 6, 0.6, 0.5)
    c = b.ramp(mott.outputs["Fac"], [(0.25, G.hexc("#161e08")), (0.55, G.hexc("#2c3a14")), (0.85, G.hexc("#5a6a26"))])
    c = b.mix(b.math("MULTIPLY", band, 0.85), c, G.hexc("#3a1a36"))
    # fine bristles: dark speckle and a fuzzy rim
    br = b.voronoi(b.coords(1.0), 90.0, "F1")
    c = b.mix(b.math("MULTIPLY", b.maprange(br.outputs["Distance"], 0.12, 0.0), 0.6), c, G.hexc("#0a0c04"))
    c = G.ao_dirt(b, c, 0.08, 0.3, (0.01, 0.01, 0.005), 0.8)
    b.set("Base Color", c)
    b.set("Roughness", 0.55)
    # round 6: the thorax shares the plates' structural colour, softer (bristles)
    jb = b.ramp(b.noise(b.coords(1.0), 4.0, 3).outputs["Fac"], [(0.3, G.hexc("#4aa07a")), (0.7, G.hexc("#6a7ac8"))])
    G.jewel(b, b.val(0.8), c, b.val(0.4), thick=(220, 760), scale=6.0, metal=0.8, span=0.7)
    b.set("Sheen Weight", 0.2)
    b.set("Sheen Weight", 0.6)
    b.set("Sheen Tint", (0.8, 0.9, 0.5))
    b.set("Normal", b.bump(b.math("ADD", b.math("MULTIPLY", b.maprange(br.outputs["Distance"], 0.12, 0.0), 0.6), b.math("MULTIPLY", mott.outputs["Fac"], 0.4)), 0.45, 0.01))
    return b.done()


def m_eye():
    b = G.NB("feye")
    vo = b.voronoi(b.coords(1.0), 120.0, "F1")
    facet = b.maprange(vo.outputs["Distance"], 0.0, 0.3)
    b.set("Base Color", b.mix(facet, G.hexc("#0c140a"), G.hexc("#1e2a12")))
    b.set("Metallic", 0.3)
    b.set("Roughness", 0.15)
    b.set("Coat Weight", 1.0)
    b.set("Thin Film Thickness", 420.0)
    b.set("Normal", b.bump(facet, 0.4, 0.005))
    return b.done()


def m_abdomen():
    b = G.NB("abdomen")
    v = b.coords(5.0)
    vn = b.voronoi(b.noise(v, 1.4, 2, 0.5, 1.2).outputs["Color"], 2.4, "DISTANCE_TO_EDGE")
    veins = b.maprange(vn.outputs["Distance"], 0.05, 0.0)
    band = b.attr("band")            # segment rings
    mott = b.noise(v, 2.0, 4, 0.5)
    base = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#6a8a1a")), (0.7, G.hexc("#b4d84a"))])
    dead = b.n("ShaderNodeValue")
    dead.name = "DEAD"
    dead.outputs[0].default_value = 0.0
    blot = b.voronoi(b.coords(4.5), 1.0, "F1")
    blotch = b.maprange(blot.outputs["Distance"], 0.65, 0.1, 0.2, 1.0)
    pore = b.voronoi(b.coords(26.0), 1.0, "F1")
    pores = b.maprange(pore.outputs["Distance"], 0.12, 0.02)
    c = b.mix(veins, base, G.hexc("#1a2a08"))
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, blotch), 0.6), c, G.hexc("#3a4a14"))
    b.set("Base Color", b.mix(dead.outputs[0], c, G.hexc("#4a4a36")))
    b.set("Subsurface Weight", 0.7)
    b.set("Subsurface Radius", (0.5, 0.6, 0.15))
    b.set("Subsurface Scale", 0.08)
    b.set("Roughness", 0.22)
    b.set("Coat Weight", 1.0)
    b.set("Coat Roughness", 0.05)
    b.set("Thin Film Thickness", b.maprange(b.noise(v, 1.0, 2).outputs["Fac"], 0.3, 0.7, 300, 650))
    b.set("Thin Film IOR", 1.4)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.35)
    core = b.maprange(lw.outputs["Facing"], 0.0, 0.8, 1.0, 0.25)
    glow = b.n("ShaderNodeValue")
    glow.name = "GLOW"
    glow.outputs[0].default_value = 1.0
    lumin = b.math("ADD", b.math("MULTIPLY", core, b.math("MULTIPLY", blotch, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", veins, 0.85)))), b.math("MULTIPLY", pores, 0.9))
    strength = b.math("MULTIPLY", lumin, glow.outputs[0])
    b.emit(ACID, b.math("MULTIPLY", strength, 0.9))
    b.set("Normal", b.bump(b.math("ADD", veins, b.math("MULTIPLY", pores, -0.6)), 0.35, 0.01))
    return b.done()


def m_wing():
    b = G.NB("wing")
    tc = b.n("ShaderNodeTexCoord")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(tc.outputs["Object"], sep.inputs[0])
    rim = b.attr("rim")                # 1 along the wing's outline
    cells = b.voronoi(b.coords(9.0), 1.0, "DISTANCE_TO_EDGE")
    net = b.maprange(cells.outputs["Distance"], 0.05, 0.0)
    rad = b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", sep.outputs["Y"], 22.0)))
    radial = b.maprange(rad, 0.1, 0.0)
    veins = b.math("MAXIMUM", b.math("MULTIPLY", net, 0.8), radial)
    c = b.mix(veins, G.hexc("#d8d2c0"), G.hexc("#5a3050"))
    c = b.mix(rim, c, G.hexc("#f4f0e0"))
    b.set("Base Color", c)
    b.set("Roughness", 0.1)
    b.set("Thin Film Thickness", b.maprange(b.noise(b.coords(1.0), 2.0, 2).outputs["Fac"], 0.3, 0.7, 320, 680))
    b.set("Coat Weight", 0.5)
    b.set("Alpha", b.math("MAXIMUM", b.maprange(veins, 0.0, 1.0, 0.3, 0.95), rim))
    b.emit((0.85, 1.0, 0.6), b.math("MULTIPLY", b.math("MAXIMUM", b.math("MULTIPLY", veins, 0.5), rim), 0.35))
    return b.done()


def m_blur():
    """The wingbeat blur: a faint fan over the arc the wings sweep."""
    b = G.NB("wblur")
    u = b.attr("u")
    v = b.attr("v")
    streak = b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", u, 40.0)))
    a = b.math("MULTIPLY", b.math("MULTIPLY", b.maprange(u, 0.0, 1.0, 0.75, 0.25), b.math("SUBTRACT", 1.0, b.math("POWER", b.math("ABSOLUTE", b.math("SUBTRACT", b.math("MULTIPLY", v, 2.0), 1.0)), 3.0))),
               b.maprange(streak, 0.0, 1.0, 0.7, 1.0))
    b.set("Base Color", G.hexc("#e8e4d4"))
    b.set("Roughness", 0.3)
    b.set("Alpha", b.math("MULTIPLY", a, 0.32))
    b.emit((0.85, 1.0, 0.6), b.math("MULTIPLY", a, 0.12))
    return b.done()


def m_leg():
    b = G.NB("fleg")
    b.set("Base Color", b.ramp(b.attr("tip"), [(0.0, G.hexc("#1a1208")), (1.0, G.hexc("#3a1a30"))]))
    b.set("Roughness", 0.4)
    return b.done()


def m_trail():
    """Glowing spore motes trailing behind: glow pass only."""
    b = G.NB("ftrail")
    b.set("Base Color", (0, 0, 0))
    glow = b.n("ShaderNodeValue")
    glow.name = "GLOW"
    glow.outputs[0].default_value = 1.0
    b.emit(ACID, b.math("MULTIPLY", b.attr("fade"), glow.outputs[0]))
    return b.done()


M_TH, M_EYE, M_AB, M_WING, M_LEG, M_TR, M_BLUR = m_thorax(), m_eye(), m_abdomen(), m_wing(), m_leg(), m_trail(), m_blur()

# ── model (+Y forward, origin on the floor; the body hangs at HOVER) ─────────
root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("body", None)
G.link(body, creature=False)
body.parent = root


def blob(name, c, r, m, attr_fn=None, nu=32, nv=16, squash=None):
    def fn(u, v):
        a, p = 2 * math.pi * u, math.pi * v
        x, y, z = r[0] * math.sin(p) * math.cos(a), r[1] * math.sin(p) * math.sin(a), r[2] * math.cos(p)
        if squash:
            x, y, z = squash(x, y, z, u, v)
        return c + Vector((x, y, z)), (attr_fn(u, v, x, y, z) if attr_fn else {})
    return G.obj(name, G.grid_mesh(name, nu, nv, fn, cap0=True, cap1=True), m, body, subsurf=1)


Z = HOVER
# thorax: hunched, banded
blob("thorax", Vector((0, 0.12, Z + 0.05)), (0.24, 0.26, 0.22), M_TH,
     attr_fn=lambda u, v, x, y, z: {"band": G.smoothstep(0.6, 0.9, abs(math.sin(y * 18)))})
# head with big compound eyes and a hooked proboscis
blob("head", Vector((0, 0.42, Z + 0.02)), (0.17, 0.13, 0.15), M_TH, attr_fn=lambda u, v, x, y, z: {"band": 0.0})
for s in (-1, 1):
    blob("eye", Vector((s * 0.12, 0.46, Z + 0.06)), (0.1, 0.1, 0.12), M_EYE, nu=24, nv=12)
pts = G.bezier(Vector((0, 0.52, Z - 0.06)), Vector((0, 0.6, Z - 0.1)), Vector((0, 0.64, Z - 0.2)), Vector((0, 0.58, Z - 0.26)), 10)
G.obj("prob", G.sweep("prob", pts, lambda t: 0.03 * (1 - 0.7 * t), sides=8, attr_fn=lambda t, a: {"tip": t}), M_LEG, body)
# abdomen: swollen, segmented, glowing, ending in a stinger
AB_C = Vector((0, -0.48, Z - 0.02))
abdomen = blob("abdomen", AB_C, (0.34, 0.52, 0.3), M_AB,
               attr_fn=lambda u, v, x, y, z: {"band": 0.0},
               squash=lambda x, y, z, u, v: (x * (1 - 0.25 * max(0.0, -y / 0.52) ** 2) * (1 - 0.07 * G.smoothstep(0.82, 0.97, abs(math.cos((y + 0.52) * 9.5)))), y,
                                             z * (1 - 0.2 * max(0.0, -y / 0.52) ** 2) * (1 - 0.07 * G.smoothstep(0.82, 0.97, abs(math.cos((y + 0.52) * 9.5))))))
rng = random.Random(9)
# dark armoured plates over the top of the abdomen: the glow leaks between them
def m_plate():
    b = G.NB("fplate")
    v = b.coords(1.0)
    mott = b.noise(v, 16.0, 6, 0.6)
    edge = b.attr("edge")
    c = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#1a1018")), (0.7, G.hexc("#3c2234"))])
    c = b.mix(b.math("MULTIPLY", edge, 0.8), c, G.hexc("#6a6a3a"))
    c = G.ao_dirt(b, c, 0.06, 0.3, (0.01, 0.01, 0.01), 0.7)
    b.set("Base Color", c)
    b.set("Roughness", 0.35)
    # round 6: jewel-beetle structural colour on the armour plates
    jb = b.ramp(b.noise(b.coords(1.0), 4.0, 3).outputs["Fac"], [(0.3, G.hexc("#56b888")), (0.7, G.hexc("#7a8ae0"))])
    G.jewel(b, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, edge), 0.97), c, b.val(0.35), thick=(220, 760), scale=5.0, metal=0.9, span=0.7)
    b.set("Coat Weight", 0.6)
    b.set("Coat Roughness", 0.05)
    b.set("Coat Weight", 0.5)
    b.set("Normal", b.bump(mott.outputs["Fac"], 0.3, 0.01))
    return b.done()


M_PLATE = m_plate()
def ab_radius(y):
    """Abdomen cross-section radii (x, z) at local y (same shape as the blob)."""
    q = max(0.0, 1 - (y / 0.52) ** 2) ** 0.5
    tail = max(0.0, -y / 0.52) ** 2
    return 0.34 * q * (1 - 0.25 * tail), 0.3 * q * (1 - 0.2 * tail)


prng = random.Random(21)
PLATES = []
y0 = 0.38
for k in range(5):
    cov = prng.uniform(0.42, 0.7)
    tw = prng.uniform(-0.18, 0.18)
    ln = prng.uniform(0.09, 0.15)
    PLATES.append((y0, cov, tw, ln))
    y0 -= ln + prng.uniform(0.03, 0.07)
# a few loose scutes on the flanks
for k in range(4):
    PLATES.append((prng.uniform(-0.3, 0.25), prng.uniform(0.12, 0.2), prng.choice((-1, 1)) * prng.uniform(0.55, 0.8), prng.uniform(0.06, 0.1)))
for (y0, cov, tw, ln) in PLATES:
    def tfn(u, v, y0=y0, cov=cov, tw=tw, ln=ln):
        a = math.pi * ((u - 0.5) * cov + tw)
        jag = 0.025 * math.sin(u * 23 + y0 * 40) * G.smoothstep(0.6, 1.0, v)
        y = y0 - v * ln + jag
        rx, rz = ab_radius(y)
        lift = 1.07 + 0.06 * v
        return Vector((rx * math.sin(a) * lift, AB_C.y + y, AB_C.z + rz * math.cos(a) * lift + 0.01 * v)), {"edge": G.smoothstep(0.75, 1.0, v)}
    o = G.obj("terg", G.grid_mesh("terg", 28, 8, tfn, wrap_u=False), M_PLATE, body, subsurf=1)
    o.modifiers.new("t", "SOLIDIFY").thickness = 0.012
for k in range(36):
    a = rng.uniform(0, 2 * math.pi)
    e = rng.uniform(0.2, 1.3)
    d = Vector((math.cos(a) * math.sin(e), math.sin(a) * math.sin(e) * 0.9, math.cos(e))).normalized()
    p0 = Vector((0, 0.12, Z + 0.05)) + Vector((d.x * 0.24, d.y * 0.26, d.z * 0.22))
    ln = rng.uniform(0.05, 0.11)
    G.obj("bristle", G.sweep("br", [p0 + d * ln * i / 4 for i in range(5)], lambda t: 0.012 * (1 - t) + 0.002, sides=5, attr_fn=lambda t, a: {"tip": t}), M_LEG, body)

sting_pts = [AB_C + Vector((0, -0.5 - 0.05 * i, -0.02 * i)) for i in range(6)]
sting = G.obj("sting", G.sweep("sting", sting_pts, lambda t: 0.05 * (1 - t) + 0.005, sides=8, attr_fn=lambda t, a: {"tip": t}, tip=0.06), M_LEG, body)
# spore motes trailing (glow pass only)
MOTES = []
for k in range(14):
    off = Vector((rng.uniform(-0.25, 0.25), -0.95 - rng.uniform(0, 0.9), rng.uniform(-0.25, 0.15)))
    rr = rng.uniform(0.025, 0.05)
    o = G.obj("mote", G.grid_mesh("mote", 8, 4, lambda u, v, rr=rr: (Vector((rr * math.sin(math.pi * v) * math.cos(2 * math.pi * u), rr * math.sin(math.pi * v) * math.sin(2 * math.pi * u), rr * math.cos(math.pi * v))), {"fade": 1.0}), cap0=True, cap1=True), M_TR, body)
    MOTES.append((o, off, rng.random()))
# wings: two pairs, long and narrow, hinged at the thorax
WINGS = []
for s in (-1, 1):
    for k, (y0, ln, wd, sweep) in enumerate(((0.2, 1.0, 0.19, 0.5), (0.06, 0.75, 0.15, 0.9))):
        def fn(u, v, ln=ln, wd=wd):
            # u along the wing (0 root .. 1 tip), v across (-1 .. 1)
            w = wd * math.sin(math.pi * min(1.0, 0.08 + u * 0.95)) ** 0.5 * (1 - 0.25 * u)
            edge = max(G.smoothstep(0.8, 1.0, abs(v * 2 - 1)), G.smoothstep(0.9, 1.0, u))
            return Vector((u * ln, (v * 2 - 1) * w, 0.004 * math.sin(math.pi * u))), {"rim": edge}
        me = G.grid_mesh("wing", 20, 10, fn, wrap_u=False)
        o = bpy.data.objects.new("wing", me)
        G.link(o, M_WING)
        o.parent = body
        # the blur fan: the wing's span swept over its flap arc
        def ffn(u, v, ln=ln):
            return Vector((u * ln, 0, 0)), {"u": u, "v": v}
        fm = G.grid_mesh("fan", 12, 16, ffn, wrap_u=False)
        fo = bpy.data.objects.new("fan", fm)
        G.link(fo, M_BLUR)
        fo.parent = body
        WINGS.append({"o": o, "fan": fo, "fan_ln": ln, "s": s, "k": k, "root": Vector((s * 0.12, y0, Z + 0.16)), "sweep": sweep})
# legs: dangling
LEGS = []
for s in (-1, 1):
    for i, y in enumerate((0.24, 0.12, 0.0)):
        LEGS.append((s, i, Vector((s * 0.12, y, Z - 0.12))))
LEG_OBJ = []


def pose_wings(t, beat=1.0):
    for w in WINGS:
        ph = 2 * math.pi * t + (0.4 if w["k"] else 0.0)
        flap = 0.55 * math.sin(ph) * beat               # up/down around the body axis
        back = w["sweep"] + 0.15 * math.cos(ph) * beat   # sweep backwards
        m = Matrix.Translation(w["root"]) @ Matrix.Rotation(-w["s"] * back, 4, "Z") @ Matrix.Rotation(w["s"] * flap, 4, "Y") @ Matrix.Scale(w["s"], 4, Vector((1, 0, 0)))
        w["o"].matrix_basis = m
        # the fan covers the arc swept since the last frame and a bit beyond
        fan = w["fan"]
        me = fan.data
        n = len(me.vertices)
        cols = 12 + 1
        span = 0.55 * beat
        for j, vert in enumerate(me.vertices):
            col = j % cols
            row = j // cols
            u = col / 12.0
            v = row / 16.0
            a = -span + 2 * span * v
            bk = w["sweep"] + 0.15 * math.cos(ph) * beat
            mm = Matrix.Translation(w["root"]) @ Matrix.Rotation(-w["s"] * bk, 4, "Z") @ Matrix.Rotation(w["s"] * a, 4, "Y") @ Matrix.Scale(w["s"], 4, Vector((1, 0, 0)))
            vert.co = mm @ Vector((u * w["fan_ln"] * 0.97, 0, 0))
        me.update()
        fan.hide_render = beat < 0.5


def pose_legs(t, curl=0.0):
    """Legs are rebuilt per frame but keep their objects (the pass switcher
    holds references to every creature object)."""
    for n, (s, i, hip) in enumerate(LEGS):
        sw = 0.04 * math.sin(2 * math.pi * t + i)
        knee = hip + Vector((s * (0.18 + 0.06 * i), 0.06 - 0.08 * i, -0.16 + 0.1 * curl))
        foot = knee + Vector((s * 0.05 + sw, -0.12 - 0.05 * i, -0.38 + 0.25 * curl))
        pts = G.bezier(hip, hip.lerp(knee, 0.5) + Vector((0, 0, 0.02)), knee, foot, 10)
        me = G.sweep("leg", pts, lambda tt: 0.018 * (1 - 0.6 * tt), sides=6, attr_fn=lambda tt, a: {"tip": tt})
        me.materials.append(M_LEG)
        if n < len(LEG_OBJ):
            old = LEG_OBJ[n].data
            LEG_OBJ[n].data = me
            bpy.data.meshes.remove(old)
        else:
            o = bpy.data.objects.new("fleg", me)
            G.link(o)
            o.parent = body
            LEG_OBJ.append(o)


def set_glow(k):
    if G.STATE["pass"] == "color":
        k = min(k, 0.8)
    for m in (M_AB, M_TR):
        m.node_tree.nodes["GLOW"].outputs[0].default_value = k


def pose_motes(t, show):
    for o, off, ph in MOTES:
        f = (t + ph) % 1.0
        o.location = off + Vector((0, -0.4 * f, 0.15 * f))
        o.hide_render = not show
        o.scale = (1 - 0.6 * f,) * 3


def pose(anim, f):
    body.location = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    abdomen.scale = (1, 1, 1)
    M_AB.node_tree.nodes["DEAD"].outputs[0].default_value = 0.0
    glow_pass = G.STATE["pass"] == "glow"
    if anim == "fly":
        t = f / ANIMS["fly"]
        body.location = (0.03 * math.sin(2 * math.pi * t + 1.0), 0, 0.09 * math.sin(2 * math.pi * t))
        body.rotation_euler = (0.08 + 0.05 * math.sin(2 * math.pi * t), 0.07 * math.sin(2 * math.pi * t + 0.8), 0.03 * math.sin(2 * math.pi * t))
        set_glow(0.8 + 0.2 * math.sin(2 * math.pi * t))
        pose_wings(t * 2)
        pose_legs(t)
        pose_motes(t, False)
    elif anim == "attack":
        # the spit: rear back and curl the glowing abdomen forward under the
        # body while the glow builds (frames 0-1), thrust head and abdomen at
        # the target and fire at the peak (frame 2), recoil (3-4)
        t = f / ANIMS["attack"]
        rear = G.smoothstep(0.0, 0.4, t) * (1 - G.smoothstep(0.4, 0.55, t))
        thrust = G.smoothstep(0.35, 0.5, t) * (1 - G.smoothstep(0.55, 1.0, t))
        rot = (-0.35 * rear + 0.75 * thrust, 0, 0)
        body.rotation_euler = rot
        # pivot about the body (HOVER up), not the ground origin
        P = Vector((0, 0, Z))
        R = body.rotation_euler.to_matrix()
        body.location = Vector((0, -0.12 * rear + 0.22 * thrust, 0.12 * rear - 0.2 * thrust)) + P - R @ P
        set_glow(0.9 + 1.2 * rear + 2.6 * thrust)
        pose_wings(t * 3, 1.25)
        pose_legs(t, curl=max(rear, thrust))
        pose_motes(t, False)
    else:   # corpse: on the floor, on its side, wings crumpled, abdomen dull
        body.location = (0, 0, -Z + 0.2)
        body.rotation_euler = (0, math.radians(100), 0)
        M_AB.node_tree.nodes["DEAD"].outputs[0].default_value = 0.85
        set_glow(0.04)
        pose_wings(0.15, 0.3)
        for w in WINGS:
            w["o"].matrix_basis = w["o"].matrix_basis @ Matrix.Scale(0.8, 4)
        pose_legs(0.3, curl=1.0)
        pose_motes(0, False)
    bpy.context.view_layer.update()


root.scale = (SCALE,) * 3
W_T, H_T, CY, CX = 6.0, 6.0, 1.6, 1.2
G.camera(W_T, H_T, CY, FPX * SS, CX)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, H_T, CY, FPX * SS, CX))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
if JOB == "preview":
    G.set_pass("color")
    for d in (0, 2, 6, 10):
        pose("fly", 0)
        root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
        G.render_to(os.path.join(OUT, "color-fly_%02d_00.png" % d))
else:
    only = JOB if JOB in ANIMS else None      # e.g. "attack": re-render just that animation
    for ps in os.environ.get("PASSES", "color,glow,shadow").split(","):
        G.set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for anim, nf in ANIMS.items():
            if only and anim != only:
                continue
            for d in range(N_DIR):
                for f in range(nf):
                    pose(anim, f)
                    root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
                    bpy.context.view_layer.update()
                    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))
            print("ANIM", ps, anim, flush=True)
print("ALL_DONE")
