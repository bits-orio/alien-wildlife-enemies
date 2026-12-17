# Rime Crawler: a frost isopod whose back is a split geode. Ink-navy banded
# shell, a ridge of frosted crystal prisms lit cyan from inside, two milky ice
# pincers (the right one bigger), eight thin legs, a forked tail.
#   blender -b -P crawler.py -- <out_dir> <job> [samples]
# jobs: preview (run frame 0 in 4 directions + attack frame 4 + corpse),
#       all (run 8, attack 8 x 16 directions, corpse 4; color, glow, shadow)
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json.
import bpy, math, sys, os, json, random
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/crawler"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 96
FPX, SS = 64, 2
N_DIR = 16
ANIMS = {"run": 8, "attack": 8, "corpse": 4}
STRIDE = 0.8
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
rng = random.Random(11)
BODY_Z = 0.10


# ── materials ──────────────────────────────────────────────────────────────
def m_shell():
    b = G.NB("shell")
    v = b.coords(1.0)
    band = b.attr("band")      # 0 front of a plate .. 1 its free rear edge
    side = b.attr("side")      # 0 midline .. 1 flank
    mott = b.noise(v, 11.0, 6, 0.6, 0.3)
    base = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#0b1122")), (0.6, G.hexc("#17223c")), (0.85, G.hexc("#2a3c5e"))])
    # worn slate on the free edges, a darker crease where plates overlap
    c = b.mix(b.math("MULTIPLY", b.maprange(band, 0.6, 1.0), 0.8), base, G.hexc("#4d6a92"))
    c = b.mix(b.math("MULTIPLY", b.maprange(band, 0.0, 0.18, 1.0, 0.0), 0.8), c, G.hexc("#05070d"))
    # rime: white frost crusted on the upward-facing free edges
    geo = b.n("ShaderNodeNewGeometry")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(geo.outputs["Normal"], sep.inputs[0])
    up = b.maprange(sep.outputs["Z"], 0.35, 0.9)
    frost_n = b.noise(v, 38.0, 4, 0.7)
    rime = b.math("MULTIPLY", b.math("MULTIPLY", up, b.maprange(band, 0.78, 0.98)), b.maprange(frost_n.outputs["Fac"], 0.5, 0.66))
    c = b.mix(b.math("MINIMUM", rime, 0.9), c, G.hexc("#e6f2ff"))
    c = b.mix(b.math("MULTIPLY", b.maprange(side, 0.7, 1.0), 0.5), c, G.hexc("#0a0f1c"))
    c = G.ao_dirt(b, c, 0.06, 0.3, (0.005, 0.008, 0.015), 0.8)
    # round 6: mother-of-pearl over the ink navy (pink / mint / lavender with
    # the angle) and a thin-film specular sweeping over the bands
    # round 7: nacre lifted so the shell reads pearly head-on too, its hue
    # shifting with the sprite direction even on faces seen square-on
    c = G.pearl(b, v, c, 0.78, 3.0, floor=0.42, view=0.9)
    G.thin_film(b, v, 300, 760, 4.0, 1.9)
    b.set("Base Color", c)
    b.set("Roughness", b.flerp(rime, b.maprange(mott.outputs["Fac"], 0.3, 0.7, 0.1, 0.22), 0.75))
    b.set("Specular IOR Level", 1.0)
    b.set("Coat Weight", 0.7)
    b.set("Coat Roughness", 0.06)
    b.set("Coat IOR", 1.6)
    fine = b.noise(v, 90.0, 4)
    b.set("Normal", b.bump(b.math("ADD", fine.outputs["Fac"], b.math("MULTIPLY", rime, 0.6)), 0.35, 0.01))
    return b.done()


def m_crystal():
    """Frosted crystal lit from inside: subsurface ice, inner glow by facing."""
    b = G.NB("crystal")
    v = b.coords(1.0)
    t = b.attr("tip")
    frost = b.noise(v, 45.0, 5, 0.65)
    cracks = b.voronoi(v, 18.0, "DISTANCE_TO_EDGE")
    crack = b.maprange(cracks.outputs["Distance"], 0.03, 0.0)
    base = b.ramp(t, [(0.0, G.hexc("#163f6a")), (0.55, G.hexc("#2f86c2")), (0.9, G.hexc("#7fcbef")), (1.0, G.hexc("#d6f4ff"))])
    base = b.mix(b.math("MULTIPLY", crack, 0.4), base, G.hexc("#c8eeff"))
    # round 6: opal play-of-colour inside, prismatic dispersion on the edges
    base, _ = G.opal(b, v, base, 0.9, 10.0)
    base = G.prism_rim(b, base, 0.55)
    G.thin_film(b, v, 350, 800, 9.0, 1.7)
    b.set("Base Color", base)
    b.set("Subsurface Weight", 0.5)
    b.set("Subsurface Radius", (0.25, 0.7, 1.0))
    b.set("Subsurface Scale", 0.06)
    b.set("Roughness", b.maprange(frost.outputs["Fac"], 0.35, 0.65, 0.12, 0.45))
    b.set("Coat Weight", 0.8)
    b.set("Coat Roughness", 0.04)
    b.set("Specular IOR Level", 0.7)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.45)
    core = b.maprange(lw.outputs["Facing"], 0.05, 0.9, 1.0, 0.15)
    glow = b.n("ShaderNodeValue")
    glow.name = "GLOW"
    glow.outputs[0].default_value = 1.0
    root_glow = b.maprange(t, 0.0, 0.8, 1.0, 0.45)
    s = b.math("MULTIPLY", b.math("MULTIPLY", core, root_glow), glow.outputs[0])
    s = b.math("ADD", s, b.math("MULTIPLY", crack, b.math("MULTIPLY", glow.outputs[0], 0.5)))
    b.emit((0.62, 0.95, 1.0), b.math("MULTIPLY", s, 1.6))
    b.set("Normal", b.bump(b.math("ADD", frost.outputs["Fac"], crack), 0.25, 0.005))
    return b.done()


def m_ice():
    """Milky ice of the pincers: no emission, a cold subsurface."""
    b = G.NB("ice")
    v = b.coords(1.0)
    t = b.attr("tip")
    n = b.noise(v, 30.0, 5, 0.6)
    c = b.ramp(n.outputs["Fac"], [(0.3, G.hexc("#6c9fc6")), (0.7, G.hexc("#c6e6f7"))])
    c = b.mix(b.maprange(t, 0.0, 0.35, 1.0, 0.0), c, G.hexc("#1a2742"))
    c = G.prism_rim(b, G.pearl(b, v, c, 0.35, 6.0), 0.4)
    G.thin_film(b, v, 300, 700, 8.0, 1.8)
    b.set("Base Color", c)
    b.set("Subsurface Weight", 0.7)
    b.set("Subsurface Radius", (0.3, 0.6, 1.0))
    b.set("Subsurface Scale", 0.04)
    b.set("Roughness", 0.22)
    b.set("Coat Weight", 0.9)
    b.set("Coat Roughness", 0.05)
    b.set("Normal", b.bump(n.outputs["Fac"], 0.2, 0.005))
    return b.done()


def m_leg():
    b = G.NB("leg")
    v = b.coords(1.0)
    tip = b.attr("tip")
    mott = b.noise(v, 25.0, 4)
    c = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#0a0f1c")), (0.8, G.hexc("#263856"))])
    b.set("Base Color", b.mix(tip, c, G.hexc("#c9e3f2")))
    b.set("Roughness", 0.3)
    b.set("Coat Weight", 0.6)
    return b.done()


def m_eye():
    b = G.NB("eye")
    b.set("Base Color", (0.02, 0.05, 0.08))
    b.set("Roughness", 0.1)
    b.set("Coat Weight", 1.0)
    glow = b.n("ShaderNodeValue")
    glow.name = "GLOW"
    glow.outputs[0].default_value = 1.0
    b.emit((0.75, 0.97, 1.0), b.math("MULTIPLY", glow.outputs[0], 3.0))
    return b.done()


M_SH, M_CR, M_ICE, M_LEG, M_EYE = m_shell(), m_crystal(), m_ice(), m_leg(), m_eye()
GLOWING = (M_CR, M_EYE)

# ── model ──────────────────────────────────────────────────────────────────
root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("body", None)
G.link(body, creature=False)
body.parent = root
N_BANDS = 7


def band_geo(k):
    t = (k + 0.5) / N_BANDS
    y0 = 0.30 - k * 0.095
    width = (0.30 if k else 0.33) * (1 - 0.55 * t ** 1.6) * (0.92 + 0.12 * math.sin(math.pi * t))
    height = 0.12 * (1 - 0.45 * t) + (0.015 if k == 0 else 0.0)
    return y0, width, height


def plate_band(k):
    """A transverse armour band: a domed arch with a lifted, scalloped free edge."""
    y0, width, height = band_geo(k)
    length = 0.15 if k else 0.17

    def fn(u, v):
        a = math.pi * (u - 0.5) * 1.18
        y = y0 - v * length
        lift = 0.014 * v ** 2 - 0.025 * (1 - v) ** 3
        scal = 1.0 + 0.035 * v * math.cos(9 * a + k)     # scalloped rear edge
        x = width * math.sin(a) * scal
        z = BODY_Z - 0.02 + height * math.cos(a) * (1 + 0.04 * v) + lift
        return Vector((x, y, z)), {"band": v, "side": abs(u - 0.5) * 2}
    return G.grid_mesh("band%d" % k, 44, 10, fn, wrap_u=False)


for k in range(N_BANDS):
    o = G.obj("band", plate_band(k), M_SH, body, subsurf=1)
    o.modifiers.new("t", "SOLIDIFY").thickness = 0.014

# pleura: flat backswept points off every band's flank (the serrated outline)
for k in range(N_BANDS):
    y0, w, h = band_geo(k)
    for s in (-1, 1):
        a = math.pi * 0.5 * 1.1
        b0 = Vector((s * w * 0.93, y0 - 0.06, BODY_Z - 0.02 + h * math.cos(a) * 0.9))
        ln = 0.07 + 0.03 * math.sin(k * 1.3 + s) + (0.02 if k < 2 else 0.0)
        tipv = b0 + Vector((s * ln, -ln * (0.5 + 0.12 * k), -0.03))
        pts = G.bezier(b0, b0 + Vector((s * ln * 0.4, -0.01, 0.0)), tipv + Vector((-s * 0.01, 0.02, 0.005)), tipv, 8)
        G.obj("pleur", G.sweep("pleur", pts, lambda t: 0.032 * (1 - 0.9 * t) + 0.002, sides=8,
                               section=lambda t, a: 1.0 - 0.6 * abs(math.sin(a)),
                               attr_fn=lambda t, a: {"band": 0.55 + 0.45 * t, "side": 0.6}, tip=0.01), M_SH, body)

# belly: a dark flattened hull under the plates (keeps the silhouette closed)
belly = G.grid_mesh("belly", 28, 14, lambda u, v: (Vector((0.24 * math.sin(math.pi * v) * math.cos(2 * math.pi * u) * (1 - 0.4 * v),
                                                        0.33 - 0.72 * v,
                                                        BODY_Z - 0.03 + 0.05 * math.sin(math.pi * v) * math.sin(2 * math.pi * u))), {"band": 0.3, "side": 0.8}), wrap_u=True)
G.obj("belly", belly, M_SH, body, subsurf=1)

# head: a low wedge under the first plate, with two eye beads
head = G.grid_mesh("head", 24, 12, lambda u, v: (Vector((0.17 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                      0.37 + 0.085 * math.sin(math.pi * v) * math.sin(2 * math.pi * u),
                                                      BODY_Z - 0.03 + 0.07 * math.cos(math.pi * v))), {"band": 0.4, "side": 0.4}), cap0=True, cap1=True)
G.obj("head", head, M_SH, body, subsurf=1)

for s in (-1, 1):
    e = G.obj("eye", G.grid_mesh("eye", 10, 6, lambda u, v: (Vector((0.022 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                                  0.022 * math.sin(math.pi * v) * math.sin(2 * math.pi * u),
                                                                  0.022 * math.cos(math.pi * v))), {}), cap0=True, cap1=True), M_EYE, body)
    e.location = (s * 0.085, 0.43, BODY_Z + 0.025)

# the crystal ridge: prisms of different heights on the midline, leaning back
CRYSTALS = []
for i in range(11):
    t = i / 10
    y = 0.22 - 0.48 * t + rng.uniform(-0.02, 0.02)
    _, w, h = band_geo(min(N_BANDS - 1, int((0.30 - y) / 0.095)))
    x = rng.uniform(-0.05, 0.05) + (0.06 if i % 3 == 1 else -0.05 if i % 3 == 2 else 0.0)
    ln = (0.10 + 0.2 * math.sin(math.pi * (0.15 + 0.75 * t))) * rng.uniform(0.75, 1.1)
    if i == 6:
        ln *= 0.45      # a broken one
    axis = Vector((x * 2.2 + rng.uniform(-0.15, 0.15), -0.55 - rng.uniform(0, 0.25), 1.0))
    base = Vector((x, y, BODY_Z + h * 0.82))
    CRYSTALS.append(G.obj("cr", G.prism_mesh("cr", base, axis, 0.022 + 0.018 * rng.random(), ln, sides=6, tip=0.3 if i != 6 else 0.05, rng=rng, attr="tip"), M_CR, body))
    for j in range(2 if i % 2 == 0 else 1):
        ax2 = axis + Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.2, 0.3), 0))
        CRYSTALS.append(G.obj("cr2", G.prism_mesh("cr2", base + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), -0.01)), ax2,
                                                  0.012 + 0.01 * rng.random(), ln * rng.uniform(0.35, 0.6), sides=6, tip=0.35, rng=rng, attr="tip"), M_CR, body))

# forked tail: two backswept ice spines
for s in (-1, 1):
    b0 = Vector((s * 0.05, -0.40, BODY_Z - 0.02))
    pts = G.bezier(b0, b0 + Vector((s * 0.03, -0.06, 0.0)), b0 + Vector((s * 0.08, -0.13, 0.02)), b0 + Vector((s * 0.12, -0.21, 0.03)), 10)
    G.obj("tail", G.sweep("tail", pts, lambda t: 0.03 * (1 - 0.85 * t) + 0.003, sides=8, attr_fn=lambda t, a: {"tip": t}, tip=0.02), M_ICE, body)

# ── pincers (rebuilt per pose) ─────────────────────────────────────────────
claws = {}


def build_claw(s, open_m):
    big = 1.25 if s > 0 else 1.0
    shoulder = Vector((s * 0.12, 0.40, BODY_Z - 0.04))
    elbow = shoulder + Vector((s * 0.10, 0.07, 0.03))
    wrist = elbow + Vector((-s * 0.03, 0.10 * big, 0.0))
    arm = G.bezier(shoulder, shoulder.lerp(elbow, 0.5) + Vector((0, 0, 0.02)), elbow, wrist, 10)
    parts = [G.sweep("arm", arm, lambda t: (0.03 - 0.01 * t) * big, sides=10, attr_fn=lambda t, a: {"tip": 0.2 + 0.3 * t})]
    # the palm and two fingers (fixed and moving) hooking inward
    palm_end = wrist + Vector((0, 0.06 * big, 0))
    parts.append(G.sweep("palm", [wrist + Vector((0, -0.01, 0)), wrist.lerp(palm_end, 0.5) + Vector((0, 0, 0.008)), palm_end],
                         lambda t: 0.052 * big * (1 - 0.2 * t), sides=12, section=lambda t, a: 1.0 - 0.25 * abs(math.sin(a)), attr_fn=lambda t, a: {"tip": 0.5}))
    for f, ang in ((0, 0.25 + 0.5 * open_m), (1, -0.25 - 0.3 * open_m)):
        d0 = Vector((-s * math.sin(ang) * 0.35, math.cos(ang), 0.0)).normalized()
        start = palm_end + Vector((s * (0.012 if f == 0 else -0.012), 0, 0))
        tip = start + d0 * 0.11 * big + Vector((-s * (0.07 if f == 0 else 0.04) * big, 0.0, -0.01))
        pts = G.bezier(start, start + d0 * 0.05 * big, tip + Vector((s * 0.02, -0.02, 0)), tip, 10)
        parts.append(G.sweep("finger", pts, lambda t: 0.03 * big * (1 - 0.85 * t) + 0.002, sides=8, attr_fn=lambda t, a: {"tip": 0.6 + 0.4 * t}, tip=0.012))
    for k, me in enumerate(parts):
        me.materials.append(M_ICE)
        key = (s, k)
        if key not in claws:
            claws[key] = G.obj("claw", me, None, body)
        else:
            old = claws[key].data
            claws[key].data = me
            bpy.data.meshes.remove(old)


antennae = {}


def build_antennae(t, alert):
    for s in (-1, 1):
        b0 = Vector((s * 0.05, 0.44, BODY_Z + 0.03))
        sw = 0.04 * math.sin(2 * math.pi * t + s)
        lift = 0.06 * alert
        pts = G.bezier(b0, b0 + Vector((s * 0.06, 0.12, 0.05 + lift)), b0 + Vector((s * 0.22 + sw, 0.12, 0.07 + lift)),
                       b0 + Vector((s * 0.36 + sw, -0.04, 0.04 + lift)), 12)
        me = G.sweep("ant", pts, lambda tt: 0.009 * (1 - 0.7 * tt), sides=6, attr_fn=lambda tt, a: {"tip": G.smoothstep(0.8, 1.0, tt)})
        me.materials.append(M_LEG)
        if s not in antennae:
            antennae[s] = G.obj("ant", me, None, body)
        else:
            old = antennae[s].data
            antennae[s].data = me
            bpy.data.meshes.remove(old)


# ── legs ───────────────────────────────────────────────────────────────────
LEGS = []
for s in (-1, 1):
    for i, (hy, fy, fx) in enumerate(((0.22, 0.40, 0.44), (0.10, 0.14, 0.50), (-0.03, -0.12, 0.48), (-0.16, -0.36, 0.40))):
        LEGS.append({"s": s, "i": i, "hip": Vector((s * 0.17, hy, BODY_Z - 0.05)), "rest": Vector((s * fx, fy, 0.0)),
                     "phase": 0.0 if (i % 2 == 0) == (s > 0) else 0.5, "obj": None})


def build_leg(L, foot):
    hip = body.matrix_basis @ L["hip"]
    d = foot - hip
    flat = Vector((d.x, d.y, 0))
    out = flat.normalized() if flat.length > 1e-4 else Vector((L["s"], 0, 0))
    knee = hip.lerp(foot, 0.45) + Vector((0, 0, 0.10)) + out * 0.03
    pts = G.bezier(hip, hip.lerp(knee, 0.6) + Vector((0, 0, 0.02)), knee, knee, 8)[:-1] + G.bezier(knee, knee.lerp(foot, 0.4), knee.lerp(foot, 0.8), foot, 10)
    me = G.sweep("leg", pts, lambda t: 0.026 * (1 - 0.7 * t) + 0.003, sides=8, attr_fn=lambda t, a: {"tip": G.smoothstep(0.82, 1.0, t)}, tip=0.015)
    me.materials.append(M_LEG)
    if L["obj"] is None:
        L["obj"] = G.obj("leg", me, None, root)
    else:
        old = L["obj"].data
        L["obj"].data = me
        bpy.data.meshes.remove(old)


def set_glow(k):
    if G.STATE["pass"] == "color":
        k = min(k, 0.15)     # the glow layer carries the colour and the flare in game
    for m in GLOWING:
        m.node_tree.nodes["GLOW"].outputs[0].default_value = k


def foot_at(L, t):
    ph = (t + L["phase"]) % 1.0
    duty = 0.55
    if ph < duty:
        return L["rest"] + Vector((0, STRIDE * (0.5 - ph / duty) * 0.5 * 2 * 0.5, 0))
    u = (ph - duty) / (1 - duty)
    return L["rest"] + Vector((0, STRIDE * (-0.25 + G.smoothstep(0, 1, u) * 0.5), 0.1 * math.sin(math.pi * u)))


CORPSE_BITS = []


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, 0)
    for o in CORPSE_BITS:
        o.hide_render = anim != "corpse"
    for o in list(body.children):
        if o.name.startswith(("band", "belly", "head", "eye", "cr", "tail", "claw", "ant", "pleur", "shield")):
            o.hide_render = anim == "corpse"
    for L in LEGS:
        if L["obj"]:
            L["obj"].hide_render = anim == "corpse"
    if anim == "run":
        t = f / ANIMS["run"]
        body.location = (0, 0, 0.01 * math.cos(4 * math.pi * t))
        body.rotation_euler = (0, 0.03 * math.sin(2 * math.pi * t), 0.025 * math.sin(2 * math.pi * t))
        set_glow(0.8 + 0.2 * math.sin(2 * math.pi * t))
        build_claw(-1, 0.15)
        build_claw(1, 0.15)
        build_antennae(t, 0.0)
        bpy.context.view_layer.update()
        for L in LEGS:
            build_leg(L, foot_at(L, t))
    elif anim == "attack":
        t = f / ANIMS["attack"]
        rear = G.smoothstep(0, 0.4, t) * (1 - G.smoothstep(0.45, 0.6, t))
        lunge = G.smoothstep(0.42, 0.58, t) * (1 - G.smoothstep(0.65, 1.0, t))
        body.location = (0, 0.10 * lunge - 0.03 * rear, 0.05 * rear)
        body.rotation_euler = (-0.32 * rear + 0.10 * lunge, 0, 0)
        set_glow(1.0 + 1.5 * math.exp(-((t - 0.5) / 0.14) ** 2))
        snap = 1.0 if t < 0.45 else max(0.0, 1.0 - (t - 0.45) / 0.1)
        build_claw(-1, rear * 1.0 + 0.1 * snap)
        build_claw(1, rear * 1.0 + 0.1 * snap)
        build_antennae(t, rear + lunge)
        bpy.context.view_layer.update()
        for L in LEGS:
            ft = L["rest"].copy()
            if L["i"] == 0:
                ft = ft + Vector((0, 0.06 * lunge, 0.08 * rear))
            build_leg(L, ft)
    else:
        set_glow(0.12)
    bpy.context.view_layer.update()


# ── corpse: shell fragments and broken crystals strewn on the floor ────────
def build_corpse():
    crng = random.Random(77)
    for k in range(9):
        y0, w, h = band_geo(crng.randrange(N_BANDS))
        a = crng.uniform(0, 2 * math.pi)
        r = crng.uniform(0.0, 0.32)
        c = Vector((math.cos(a) * r, math.sin(a) * r * 1.1, 0.02))
        pts = G.blob_points(c, (w * crng.uniform(0.35, 0.6), 0.06, 0.035), 22, crng, flat=0.6)
        o = G.obj("frag", G.hull_mesh("frag", pts, lambda co: {"band": 0.8, "side": 0.3}), M_SH, root)
        G.bevel(o, 0.006, 1)
        CORPSE_BITS.append(o)
    for k in range(14):
        a = crng.uniform(0, 2 * math.pi)
        r = crng.uniform(0.0, 0.45)
        base = Vector((math.cos(a) * r, math.sin(a) * r, 0.0))
        axis = Vector((crng.uniform(-1, 1), crng.uniform(-1, 1), crng.uniform(0.05, 0.6)))
        o = G.obj("shard", G.prism_mesh("shard", base, axis, 0.012 + 0.012 * crng.random(), 0.05 + 0.12 * crng.random(), sides=6, tip=0.4, rng=crng, attr="tip"), M_CR, root)
        CORPSE_BITS.append(o)
    for k in range(3):
        L = LEGS[crng.randrange(len(LEGS))]
        a = crng.uniform(0, 2 * math.pi)
        p0 = Vector((math.cos(a) * 0.2, math.sin(a) * 0.2, 0.015))
        p1 = p0 + Vector((math.cos(a + 0.6) * 0.18, math.sin(a + 0.6) * 0.18, 0.0))
        me = G.sweep("dleg", G.bezier(p0, p0.lerp(p1, 0.3) + Vector((0, 0, 0.04)), p0.lerp(p1, 0.7) + Vector((0, 0, 0.03)), p1, 8),
                     lambda t: 0.014 * (1 - 0.6 * t), sides=6, attr_fn=lambda t, a: {"tip": t})
        o = G.obj("dleg", me, M_LEG, root)
        CORPSE_BITS.append(o)


build_corpse()

root.scale = (1.5, 1.5, 1.5)
W_T = 2.7
CY = 0.26
G.camera(W_T, W_T, CY, FPX * SS)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, W_T, CY, FPX * SS, 0.0))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))


def shoot(ps, anim, d, f):
    pose(anim, f)
    root.rotation_euler = (0, 0, -2 * math.pi * d / (N_DIR if anim != "corpse" else 4))
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


if JOB == "preview":
    G.set_pass("color")
    for d in (0, 2, 5, 10):
        shoot("color", "run", d, 0)
    shoot("color", "attack", 3, 4)
    shoot("color", "corpse", 0, 0)
    G.set_pass("glow")
    shoot("glow", "run", 2, 0)
else:
    for ps in ("color", "glow", "shadow"):
        G.set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for anim, nf in ANIMS.items():
            if anim == "corpse" and ps == "glow":
                continue
            nd = N_DIR if anim != "corpse" else 1
            for d in range(nd if anim != "corpse" else 4):
                for f in range(nf if anim != "corpse" else 1):
                    shoot(ps, anim, d, f)
            print("ANIM", ps, anim, flush=True)
print("ALL_DONE")
