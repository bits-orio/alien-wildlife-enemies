# Cinder Mite (Vulcanus wave enemy): a black-glass tick whose engorged
# abdomen is a cracked lava crust breathing light.
#   blender -b -P mite.py -- <out_dir> <job> [samples]
# jobs: preview (run frame 0, 4 directions, colour + aggressive glow)
#       run | attack | death (16 directions, every frame, all passes)
# Passes: color, glowcalm (run only), glow (aggressive), shadow.
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json.
import bpy, math, sys, os, json, random
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ccommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/mite"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 128
FPX, SS = 64, 2
N_DIR = 16
ANIMS = {"run": 6, "attack": 5, "death": 5}
STRIDE = 0.30
SCALE = 1.85
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
rng = random.Random(11)

EMBER = (1.0, 0.26, 0.035)
HOT = (1.0, 0.62, 0.16)
WHITE_HOT = (1.0, 0.86, 0.5)
DEEP = (0.45, 0.035, 0.0)
SULPHUR = G.hexc("#b48a12")
SULPHUR_PALE = G.hexc("#e2c35a")
ASH = G.hexc("#57524c")
OBS = (0.0095, 0.0088, 0.0125)

rim = bpy.data.lights.new("rim", "SUN")
rim.energy = 1.6
rim.angle = math.radians(20)
rim.color = (1.0, 0.42, 0.12)
RIM = bpy.data.objects.new("rim", rim)
sc.collection.objects.link(RIM)
RIM.rotation_euler = (-Vector((0.15, -0.75, -0.35)).normalized()).to_track_quat("Z", "Y").to_euler()

CTRL = {}   # name -> value node (shared knobs: GLOW, HEAT, SEAMLO, DEAD)


def knob(b, name, v):
    n = b.n("ShaderNodeValue")
    n.name = name
    n.outputs[0].default_value = v
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in CTRL.get(name, []):
        n.outputs[0].default_value = v


def magma_col(b, fac_noise, heat):
    """Colour of molten rock: deep red .. ember .. hot, shifted hotter by heat."""
    cool = b.ramp(fac_noise, [(0.2, DEEP), (0.6, EMBER), (0.95, HOT)])
    hot = b.ramp(fac_noise, [(0.2, EMBER), (0.6, HOT), (0.95, WHITE_HOT)])
    return b.mix(heat, cool, hot)


# ── materials ──────────────────────────────────────────────────────────────
def m_abdomen():
    """Obsidian crust plates with magma in the seams (attribute seam: 1 in a
    seam, 0 on a plate; cell: per-plate random; rim: rear margin)."""
    b = G.NB("abdomen")
    v = b.coords(1.0)
    seam = b.attr("seam")
    opn = b.attr("open")
    cell = b.attr("cell")
    rim = b.attr("rim")
    glow, heat, seamlo = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.5), knob(b, "SEAMLO", 0.3)
    geo = b.n("ShaderNodeNewGeometry")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(geo.outputs["Normal"], sep.inputs[0])
    up = sep.outputs["Z"]
    # plates: glassy black with per-plate variation (some ashier, some brown)
    var = b.ramp(cell, [(0.0, OBS), (0.55, (0.016, 0.014, 0.018)), (0.8, (0.03, 0.022, 0.018)), (1.0, (0.05, 0.045, 0.042))])
    rip = b.n("ShaderNodeTexWave")
    rip.wave_type = "RINGS"
    rip.inputs["Scale"].default_value = 9.0
    rip.inputs["Distortion"].default_value = 5.0
    rip.inputs["Detail"].default_value = 3.0
    b.l(v, rip.inputs["Vector"])
    c = b.mix(b.math("MULTIPLY", rip.outputs["Fac"], 0.35), var, (0.05, 0.048, 0.055))
    an = b.noise(v, 14.0, 5, 0.6)
    ash = b.math("MULTIPLY", b.maprange(up, 0.55, 0.95), b.maprange(an.outputs["Fac"], 0.5, 0.68), clamp=True)
    c = b.mix(b.math("MULTIPLY", ash, 0.75), c, ASH)
    # chipped pale edges of plates next to the seams
    edge = b.math("MULTIPLY", b.maprange(seam, 0.05, 0.25), b.maprange(seam, 0.6, 0.35), clamp=True)
    en = b.noise(v, 30.0, 3)
    c = b.mix(b.math("MULTIPLY", edge, b.maprange(en.outputs["Fac"], 0.4, 0.6, 0.0, 0.9), clamp=True), c, G.temper(b, en.outputs["Fac"]))
    # sulphur crust along the festoon rim
    sn = b.noise(v, 22.0, 4, 0.7)
    c = b.mix(b.math("MULTIPLY", rim, b.maprange(sn.outputs["Fac"], 0.4, 0.6), clamp=True), c, SULPHUR)
    # the seams: dark slag skin where cool, molten where open
    mn = b.noise(v, 7.0, 6, 0.6, 0.8)
    open_ = b.math("DIVIDE", b.math("SUBTRACT", seam, seamlo), b.math("SUBTRACT", 1.0, seamlo), clamp=True)
    c = b.mix(b.math("MULTIPLY", b.maprange(seam, 0.3, 0.7), 1.0), c, (0.06, 0.012, 0.004))
    c = G.ao_dirt(b, c, 0.05, 0.3, (0.004, 0.003, 0.003), 0.7)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(seam, 0.0, 0.6, 0.16, 0.7))
    G.rainbow_film(b, v, 2.6)
    b.set("Coat Weight", b.maprange(seam, 0.0, 0.5, 0.18, 0.0))
    b.set("Coat Roughness", 0.06)
    flick = b.noise(v, 3.0, 2)
    col = magma_col(b, mn.outputs["Fac"], heat)
    # molten only where the seam is open; fine hairline cracks glow faintly in the plates
    hair = b.voronoi(b.coords(1.0), 26.0, "DISTANCE_TO_EDGE")
    hn = b.noise(v, 4.0, 2)
    hairline = b.math("MULTIPLY", b.maprange(hair.outputs["Distance"], 0.0, 0.012, 1.0, 0.0),
                      b.maprange(hn.outputs["Fac"], 0.5, 0.62), clamp=True)
    open_ = b.math("MAXIMUM", b.math("MULTIPLY", open_, opn), b.math("MULTIPLY", hairline, 0.45))
    strength = b.math("MULTIPLY", b.math("POWER", open_, 1.4), glow)
    strength = b.math("MULTIPLY", strength, b.maprange(flick.outputs["Fac"], 0.3, 0.7, 2.2, 4.2))
    b.emit(col, strength)
    fine = b.noise(v, 90.0, 3)
    h = b.math("ADD", b.math("MULTIPLY", rip.outputs["Fac"], 0.15), b.math("MULTIPLY", fine.outputs["Fac"], 0.12))
    b.set("Normal", b.bump(h, 0.35, 0.01))
    return b.done()


def m_glass(name="glass", sulphur_rim=0.0):
    """Knapped obsidian: near black, very glossy, conchoidal ripples, ash
    dust on top faces, pale chipped edges."""
    b = G.NB(name)
    v = b.coords(1.0)
    geo = b.n("ShaderNodeNewGeometry")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(geo.outputs["Normal"], sep.inputs[0])
    up = sep.outputs["Z"]
    rip = b.n("ShaderNodeTexWave")
    rip.wave_type = "RINGS"
    rip.inputs["Scale"].default_value = 14.0
    rip.inputs["Distortion"].default_value = 4.0
    rip.inputs["Detail"].default_value = 3.0
    b.l(v, rip.inputs["Vector"])
    c = b.mix(b.math("MULTIPLY", rip.outputs["Fac"], 0.4), OBS, (0.045, 0.042, 0.055))
    an = b.noise(v, 16.0, 5, 0.6)
    c = b.mix(b.math("MULTIPLY", b.maprange(up, 0.6, 1.0), b.maprange(an.outputs["Fac"], 0.52, 0.7, 0.0, 0.6), clamp=True), c, ASH)
    wear = b.maprange(geo.outputs["Pointiness"], 0.52, 0.6)
    c = b.mix(b.math("MULTIPLY", wear, 0.9), c, G.temper(b, b.noise(v, 9.0, 2).outputs["Fac"]))
    if sulphur_rim > 0:
        pos = b.n("ShaderNodeTexCoord")
        sxyz = b.n("ShaderNodeSeparateXYZ")
        b.l(pos.outputs["Object"], sxyz.inputs[0])
        low = b.maprange(sxyz.outputs["Z"], 0.01, -0.03)
        sn = b.noise(v, 25.0, 4, 0.7)
        c = b.mix(b.math("MULTIPLY", b.math("MULTIPLY", low, b.maprange(sn.outputs["Fac"], 0.42, 0.6), clamp=True), sulphur_rim), c, SULPHUR)
    c = G.ao_dirt(b, c, 0.04, 0.3, (0.003, 0.003, 0.003), 0.6)
    b.set("Base Color", c)
    rn = b.noise(v, 20.0, 2)
    b.set("Roughness", b.maprange(rn.outputs["Fac"], 0.3, 0.7, 0.12, 0.28))
    G.rainbow_film(b, v, 3.2)
    b.set("Coat Weight", 0.15)
    b.set("Coat Roughness", 0.04)
    b.set("Normal", b.bump(rip.outputs["Fac"], 0.12, 0.01))
    return b.done()


def m_leg():
    b = G.NB("leg")
    v = b.coords(1.0)
    band = b.attr("band")
    tip = b.attr("tip")
    mott = b.noise(v, 40.0, 3)
    along = b.attr("t")
    seg = b.math("FRACT", b.math("MULTIPLY", along, 3.0))      # each leg segment runs straw -> blue
    tint = G.temper(b, b.math("ADD", b.math("MULTIPLY", seg, 0.8), b.math("MULTIPLY", mott.outputs["Fac"], 0.25)))
    c = b.mix(0.55, OBS, tint)
    c = b.mix(band, c, (0.5, 0.2, 0.04))
    c = b.mix(tip, c, (0.12, 0.06, 0.02))
    b.set("Base Color", c)
    b.set("Metallic", b.maprange(band, 0.0, 1.0, 0.75, 0.0))
    b.set("Roughness", b.maprange(band, 0.0, 1.0, 0.2, 0.55))
    G.rainbow_film(b, v, 5.0)
    b.set("Coat Weight", b.maprange(band, 0.0, 1.0, 0.15, 0.05))
    b.set("Coat Roughness", 0.05)
    b.set("Specular IOR Level", 0.7)
    glow = knob(b, "GLOW", 1.0)
    b.emit((1.0, 0.36, 0.06), b.math("MULTIPLY", b.math("POWER", band, 1.5), b.math("MULTIPLY", glow, 2.2)))
    return b.done()


def m_fang():
    """Chelicerae: obsidian hooks whose tips are white-hot (the burning bite)."""
    b = G.NB("fang")
    tip = b.attr("tip")
    glow, heat = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.5)
    c = b.mix(tip, OBS, (0.5, 0.1, 0.01))
    b.set("Base Color", c)
    b.set("Roughness", 0.15)
    b.set("Coat Weight", 0.6)
    col = b.mix(heat, EMBER, WHITE_HOT)
    b.emit(col, b.math("MULTIPLY", b.math("POWER", tip, 2.0), b.math("MULTIPLY", glow, 4.0)))
    return b.done()


def m_eye():
    b = G.NB("eye")
    glow = knob(b, "GLOW", 1.0)
    b.set("Base Color", SULPHUR_PALE)
    b.set("Roughness", 0.1)
    b.set("Coat Weight", 1.0)
    b.emit((1.0, 0.75, 0.2), b.math("MULTIPLY", glow, 1.6))
    return b.done()


def m_spark():
    """Ember sparks (aggressive glow pass only)."""
    b = G.NB("spark")
    k = knob(b, "SPARK", 1.0)
    b.set("Base Color", (0, 0, 0))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    soft = b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.2)
    b.emit(HOT, b.math("MULTIPLY", soft, b.math("MULTIPLY", k, 6.0)))
    return b.done()


def m_slag():
    """The puddle the mite leaves when it pops (death animation only)."""
    b = G.NB("slag")
    v = b.coords(1.0)
    glow, heat = knob(b, "SGLOW", 1.0), knob(b, "HEAT", 0.5)
    vor = b.voronoi(b.noise(v, 3.0, 2).outputs["Color"], 9.0, "DISTANCE_TO_EDGE")
    crack = b.maprange(vor.outputs["Distance"], 0.07, 0.0)
    n = b.noise(v, 12.0, 5)
    c = b.mix(b.math("MULTIPLY", n.outputs["Fac"], 0.6), (0.012, 0.01, 0.01), (0.05, 0.04, 0.035))
    c = b.mix(crack, c, (0.08, 0.015, 0.005))
    b.set("Base Color", c)
    b.set("Roughness", 0.35)
    b.set("Coat Weight", 0.4)
    col = magma_col(b, n.outputs["Fac"], heat)
    b.emit(col, b.math("MULTIPLY", b.math("ADD", crack, 0.25), b.math("MULTIPLY", glow, 3.0)))
    b.set("Normal", b.bump(b.math("MULTIPLY", crack, -1.0), 0.6, 0.02))
    return b.done()


M_AB, M_SC, M_LEG, M_FANG, M_EYE, M_SPARK, M_SLAG = m_abdomen(), m_glass("scutum", 1.0), m_leg(), m_fang(), m_eye(), m_spark(), m_slag()

# ── model ──────────────────────────────────────────────────────────────────
root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("body", None)
G.link(body, creature=False)
body.parent = root
BODY_Z = 0.2

# abdomen: an ellipsoid crust split into plates by a voronoi on its surface
AB_C = Vector((0.0, -0.16, 0.235))
AB_R = Vector((0.27, 0.30, 0.165))
seeds = []
NS = 44
for i in range(NS):
    y = 1 - (i + 0.5) / NS * 2
    r = math.sqrt(max(0.0, 1 - y * y))
    a = i * math.pi * (3 - math.sqrt(5)) + rng.uniform(-0.25, 0.25)
    d = Vector((math.cos(a) * r, y, math.sin(a) * r)) + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)))
    d.normalize()
    t = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
    t = (t - d * t.dot(d)).normalized() * rng.uniform(0.05, 0.16)
    w = rng.uniform(0.6, 1.5) * (1.0 + 0.35 * max(0.0, -d.y))   # rear cells smaller, sizes vary
    seeds.append((d, t, rng.random(), rng.uniform(-0.01, 0.025), w))


def abdomen_fn(u, v):
    th = math.pi * v              # 0 = front pole (+Y) .. pi = rear pole
    ph = 2 * math.pi * u
    d = Vector((math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)))
    best = [9.0, 9.0]
    bi = bj = 0
    for k, (s, _, _, _, w) in enumerate(seeds):
        dist = (d - s).length * w
        if dist < best[0]:
            best[1] = best[0]
            bj = bi
            best[0] = dist
            bi = k
        elif dist < best[1]:
            best[1] = dist
            bj = k
    # a few seams are the molten fissures, most are cooled shut
    so = G.hash01(min(bi, bj), max(bi, bj), 77)
    opn = G.smoothstep(0.5, 0.8, so) * (0.6 + 0.4 * so)
    edge = (best[1] - best[0]) * 0.5
    s, tilt, rnd, lift, _ = seeds[bi]
    belly = G.smoothstep(-0.35, -0.75, d.z)
    plate = G.smoothstep(0.006, 0.024, edge) * (1 - belly)
    # flat-topped, tilted slabs (not pillows): a small crown only near the rim
    # closed seams barely dip (one crust), open fissures cut deep
    plate_eff = 1 - (1 - plate) * (0.2 + 0.8 * opn)
    disp = (0.05 + lift) * plate_eff + (d - s).dot(tilt) * plate_eff * 0.6 + 0.006 * G.smoothstep(0.02, 0.09, edge) * plate
    # festoons: scalloped grooves along the rear lower margin
    rear = G.smoothstep(0.1, -0.5, d.y) * G.smoothstep(-0.55, -0.2, d.z) * G.smoothstep(0.25, -0.05, d.z)
    lobe = abs(math.sin(math.atan2(d.x, -d.y) * 5.5))
    disp += rear * (0.03 * lobe - 0.02)
    seam = 1.0 - G.smoothstep(0.002, (0.012 + 0.026 * opn) * (0.7 + 0.6 * rnd), edge)
    seam = max(seam * (1 - belly), 0.35 * belly)
    seam = max(seam, rear * (1 - G.smoothstep(0.05, 0.3, lobe)))
    rr = 1 + disp
    p = Vector((AB_R.x * d.x * rr, AB_R.y * d.y * rr, AB_R.z * d.z * rr))
    if d.z < -0.3:                # flatter belly
        p.z *= 0.75 + 0.25 * G.smoothstep(-1.0, -0.3, d.z)
    p += AB_C
    opn = max(opn * (1 - belly), 0.5 * belly)
    return p, {"seam": seam, "open": opn, "cell": rnd if plate > 0.1 else 0.5, "rim": rear * G.smoothstep(0.2, 0.6, lobe)}


abdomen = G.obj("abdomen", G.grid_mesh("abdomen", 128, 84, abdomen_fn, wrap_u=True, cap0=True, cap1=True), M_AB, body)

# scutum: a knapped obsidian shield, convex hull of jittered dome points
import bmesh
SC_C = Vector((0.0, 0.17, 0.2))


def scutum_mesh():
    bm = bmesh.new()
    pts = []
    for i in range(42):
        u = rng.random()
        a = rng.uniform(0, 2 * math.pi)
        r = math.sqrt(u)
        x, y = r * math.cos(a), r * math.sin(a)
        # shield outline: wider at the back, pointed at the front
        w = 0.2 * (1 - 0.35 * max(0.0, y)) + 0.012 * math.sin(3 * a)
        ln = 0.18
        h = 0.13 * math.sqrt(max(0.0, 1 - r * r)) * (1 + 0.15 * (1 - y)) + rng.uniform(-0.006, 0.006)
        pts.append(Vector((x * w, y * ln, h)))
    for i in range(22):
        a = 2 * math.pi * i / 22 + rng.uniform(-0.08, 0.08)
        y = math.sin(a)
        w = 0.2 * (1 - 0.35 * max(0.0, y))
        pts.append(Vector((math.cos(a) * w, y * 0.18, -0.03)))
    vs = [bm.verts.new(p) for p in pts]
    bmesh.ops.convex_hull(bm, input=vs)
    me = bpy.data.meshes.new("scutum")
    bm.to_mesh(me)
    bm.free()
    return me


sc_o = G.obj("scutum", scutum_mesh(), M_SC, body)
sc_o.location = SC_C
bv = sc_o.modifiers.new("bev", "BEVEL")
bv.width = 0.006
bv.segments = 2
bv.limit_method = "ANGLE"
bv.angle_limit = math.radians(8)
for p_ in sc_o.data.polygons:
    p_.use_smooth = False
# a raised medial keel plate on the scutum (two facets catch light)
keel = G.obj("keel", scutum_mesh(), M_SC, body)
keel.location = SC_C + Vector((0, -0.02, 0.07))
keel.scale = (0.38, 0.75, 0.55)
kb = keel.modifiers.new("bev", "BEVEL")
kb.width = 0.003
kb.limit_method = "ANGLE"

# capitulum (head) under the scutum's front, chelicerae and palps
head = G.obj("head", G.grid_mesh("head", 24, 14, lambda u, v: (Vector((0.075 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                                    0.385 + 0.07 * math.cos(math.pi * v),
                                                                    0.17 + 0.045 * math.sin(math.pi * v) * math.sin(2 * math.pi * u))), {}),
                                     cap0=True, cap1=True), M_SC, body, subsurf=1)
EYES = []
for sx in (-1, 1):
    for k, (ex, ey) in enumerate(((0.07, 0.31), (0.12, 0.27))):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.016 - 0.004 * k, segments=12, ring_count=8, location=(sx * ex, ey, 0.27 - 0.03 * k))
        e = bpy.context.active_object
        e.data.materials.append(M_EYE)
        e.parent = body
        G.CREATURE.append(e)
fangs, palps = [], []
for s in (-1, 1):
    fangs.append((s, G.obj("fang", G.sweep("f", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.02), M_FANG, body)))
    palps.append((s, G.obj("palp", G.sweep("p", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.02), M_LEG, body)))

# ember sparks (glow pass only)
SPARKS = []
for i in range(14):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.012, subdivisions=1, location=(0, 0, 0))
    o = bpy.context.active_object
    o.data.materials.append(M_SPARK)
    o.parent = root
    SPARKS.append({"o": o, "a": rng.uniform(0, 2 * math.pi), "r": rng.uniform(0.04, 0.24), "ph": rng.random(),
                   "sz": rng.uniform(0.6, 1.4), "y": rng.uniform(-0.3, 0.0)})
    G.CREATURE.append(o)

# slag puddle (death only)
slag = G.obj("slag", G.grid_mesh("slag", 48, 10, lambda u, v: (Vector(((0.05 + 0.32 * v * (1 + 0.18 * math.sin(5 * 2 * math.pi * u + 1.3) + 0.1 * math.sin(9 * 2 * math.pi * u))) * math.cos(2 * math.pi * u),
                                                                       (0.05 + 0.3 * v * (1 + 0.15 * math.sin(4 * 2 * math.pi * u))) * math.sin(2 * math.pi * u) - 0.1,
                                                                       0.012 * (1 - v * v))), {}), wrap_u=True, cap0=True), M_SLAG, root)

LEGS = []
HIPS = [(0.3, (0.33, 0.42)), (0.22, (0.41, 0.18)), (0.14, (0.41, -0.06)), (0.06, (0.34, -0.27))]
for s in (-1, 1):
    for i, (hy, (fx, fy)) in enumerate(HIPS):
        grp = (i % 2 == 0) == (s < 0)
        LEGS.append({"s": s, "i": i, "hip": Vector((s * 0.12, hy, BODY_Z - 0.06)), "rest": Vector((s * fx, fy, 0.0)),
                     "phase": 0.0 if grp else 0.5, "obj": None})


def build_leg(L, foot, lift=0.0, curl=0.0):
    hip = body.matrix_basis @ L["hip"]
    d = foot - hip
    flat = Vector((d.x, d.y, 0))
    out = flat.normalized() if flat.length > 1e-4 else Vector((L["s"], 0, 0))
    reach = flat.length
    knee = hip + out * (0.42 * reach) + Vector((0, 0, 0.07 + lift - 0.05 * curl))
    ankle = hip + out * (0.82 * reach) + Vector((0, 0, 0.03 + 0.5 * lift - 0.02 * curl))
    if curl > 0:
        # dead: fold the leg in under the body
        foot = hip.lerp(foot, 1 - 0.65 * curl) + Vector((0, 0, 0.12 * curl))
        ankle = hip.lerp(ankle, 1 - 0.4 * curl) + Vector((0, 0, 0.05 * curl))
    pts = (G.bezier(hip, hip.lerp(knee, 0.5) + Vector((0, 0, 0.03)), knee - out * 0.02, knee, 7)[:-1]
           + G.bezier(knee, knee + out * 0.06, ankle + Vector((0, 0, 0.03)), ankle, 6)[:-1]
           + G.bezier(ankle, ankle.lerp(foot, 0.4), foot + Vector((0, 0, 0.02)), foot, 6))
    joints = (0.12, 0.42, 0.74, 0.9)

    def rad(t):
        r = 0.036 * (1 - 0.6 * t) + 0.006
        for j in joints:
            r += 0.006 * math.exp(-((t - j) / 0.025) ** 2)
        return r

    def attr(t, a):
        band = 0.0
        for j in joints[1:3]:
            band = max(band, 0.85 * G.smoothstep(0.022, 0.0, abs(t - j - 0.025)))
        return {"band": band, "tip": G.smoothstep(0.9, 1.0, t), "t": t}

    me = G.sweep("leg", pts, rad, sides=10, attr_fn=attr, tip=0.025)
    me.materials.append(M_LEG)
    if L["obj"] is None:
        L["obj"] = G.obj("leg", me, None, root)
    else:
        old = L["obj"].data
        L["obj"].data = me
        bpy.data.meshes.remove(old)


def replace(o, me, m):
    me.materials.append(m)
    old = o.data
    o.data = me
    bpy.data.meshes.remove(old)


def pose_mouth(open_m, t):
    for s, o in fangs:
        b0 = Vector((s * 0.03, 0.43, 0.15))
        tip = b0 + Vector((s * (0.02 + 0.05 * open_m), 0.1, -0.03))
        hook = tip + Vector((-s * (0.045 - 0.02 * open_m), 0.025, -0.02))
        me = G.sweep("fang", G.bezier(b0, b0 + Vector((s * 0.03, 0.05, 0.01)), tip, hook, 9), lambda tt: 0.022 * (1 - 0.75 * tt) + 0.003,
                     sides=8, attr_fn=lambda tt, a: {"tip": G.smoothstep(0.45, 1.0, tt)}, tip=0.012)
        replace(o, me, M_FANG)
    for s, o in palps:
        b0 = Vector((s * 0.06, 0.42, 0.16))
        sw = 0.015 * math.sin(2 * math.pi * t + s)
        pts = G.bezier(b0, b0 + Vector((s * 0.04, 0.04, 0.03)), b0 + Vector((s * 0.06 + sw, 0.08, 0.02)), b0 + Vector((s * 0.055 + sw, 0.11, -0.03)), 9)
        me = G.sweep("palp", pts, lambda tt: 0.016 + 0.01 * G.smoothstep(0.6, 1.0, tt) * (1 - G.smoothstep(0.92, 1.0, tt)), sides=8,
                     attr_fn=lambda tt, a: {"band": G.smoothstep(0.55, 0.7, tt) * (1 - G.smoothstep(0.75, 0.85, tt)), "tip": 0.0})
        replace(o, me, M_LEG)


def foot_at(L, t):
    ph = (t + L["phase"]) % 1.0
    duty = 0.55
    if ph < duty:
        return L["rest"] + Vector((0, STRIDE * (0.25 - ph / duty * 0.5), 0))
    u = (ph - duty) / (1 - duty)
    return L["rest"] + Vector((0, STRIDE * (-0.25 + G.smoothstep(0, 1, u) * 0.5), 0.1 * math.sin(math.pi * u)))


def place_sparks(t, k):
    """Embers rising off the abdomen; t = cycle phase, k = how many show."""
    for i, s in enumerate(SPARKS):
        life = (t * 1.0 + s["ph"]) % 1.0
        show = G.STATE["pass"] == "glow" and i < k
        s["o"].hide_render = not show
        if not show:
            continue
        a = s["a"] + life * 1.5
        p = AB_C + Vector((math.cos(a) * s["r"], s["y"] + math.sin(a) * s["r"] * 0.6, 0.12 + life * 0.55))
        s["o"].location = p
        sz = s["sz"] * (1 - life) ** 0.7
        s["o"].scale = (sz, sz, sz)
        M_SPARK.node_tree.nodes["SPARK"].outputs[0].default_value = 1.0


STATE_KNOBS = {
    # pass -> GLOW, HEAT, SEAMLO, sparks
    "color": (0.33, 0.0, 0.5, 0),
    "glowcalm": (0.55, 0.0, 0.62, 0),
    "glow": (0.95, 0.3, 0.12, 10),
    "shadow": (0.0, 0.0, 1.0, 0),
}
CUR = {"pass": "color"}


def knobs(extra=1.0, heat_add=0.0):
    g, h, lo, k = STATE_KNOBS[CUR["pass"]]
    set_knob("GLOW", g * extra)
    set_knob("HEAT", min(1.0, h + heat_add))
    set_knob("SEAMLO", lo)
    return k


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, 0)
    abdomen.scale = (1, 1, 1)
    abdomen.location = (0, 0, 0)
    slag.hide_render = True
    set_knob("SGLOW", 0.0)
    if anim == "run":
        t = f / ANIMS["run"]
        body.location = (0, 0, 0.012 * math.cos(4 * math.pi * t))
        body.rotation_euler = (0.02 * math.sin(4 * math.pi * t), 0.035 * math.sin(2 * math.pi * t), 0)
        k = 1 + 0.03 * math.sin(2 * math.pi * t)
        abdomen.scale = (k, 1, k)
        flick = 1.0 + 0.18 * math.sin(2 * math.pi * t * 2 + 0.7) * (CUR["pass"] == "glow")
        n = knobs(flick)
        place_sparks(t, n)
        pose_mouth(0.15 + 0.1 * math.sin(4 * math.pi * t), t)
        for L in LEGS:
            build_leg(L, foot_at(L, t))
    elif anim == "attack":
        t = (f + 0.5) / ANIMS["attack"]
        rear = G.smoothstep(0, 0.38, t) * (1 - G.smoothstep(0.38, 0.55, t))
        lunge = G.smoothstep(0.38, 0.55, t) * (1 - G.smoothstep(0.62, 1.0, t))
        body.location = (0, 0.13 * lunge - 0.05 * rear, 0.05 * rear - 0.02 * lunge)
        body.rotation_euler = (-0.32 * rear + 0.14 * lunge, 0, 0)
        k = 1 + 0.08 * rear + 0.12 * lunge
        abdomen.scale = (k, k, k)
        flare = math.exp(-((t - 0.5) / 0.16) ** 2)
        n = knobs(1.0 + 1.1 * flare, 0.35 * flare)
        place_sparks(t * 2, int(n * (0.6 + 0.4 * flare)) if n else 0)
        pose_mouth(min(1.0, rear * 1.3 + 0.2) * (1 - G.smoothstep(0.5, 0.6, t)) + 0.1, t)
        bpy.context.view_layer.update()
        for L in LEGS:
            ft = L["rest"].copy()
            lift = 0.0
            if L["i"] == 0:
                ft = ft + Vector((0, 0.08 * lunge, 0.06 * rear))
                lift = 0.08 * rear
            build_leg(L, ft, lift)
    else:   # death: legs fold under, the body sinks, the abdomen ruptures and cools
        t = f / (ANIMS["death"] - 1)
        sink = G.smoothstep(0.0, 0.6, t)
        body.location = (0, 0, -0.09 * sink)
        body.rotation_euler = (0.1 * sink, -0.2 * sink, 0)
        abdomen.scale = (1 + 0.1 * math.exp(-((t - 0.15) / 0.12) ** 2) - 0.1 * sink, 1.0 - 0.05 * sink, 1.0 - 0.35 * sink)
        burst = math.exp(-((t - 0.2) / 0.16) ** 2)
        cool = 1 - G.smoothstep(0.15, 1.0, t)
        knobs(cool * (1 + 1.4 * burst) + 0.02, 0.5 * burst)
        place_sparks(t, int(8 * burst) if CUR["pass"] == "glow" else 0)
        slag.hide_render = True     # the slag puddle is an effect (fx-slag), not part of the husk
        g = 0.25 + 0.75 * G.smoothstep(0.05, 0.45, t)
        slag.scale = (g, g, 1)
        set_knob("SGLOW", (0.9 * cool + 0.05) * (1.0 if CUR["pass"] != "color" else 0.6))
        pose_mouth(0.8 * sink, 0.3)
        bpy.context.view_layer.update()
        for L in LEGS:
            build_leg(L, L["rest"].copy(), 0.0, curl=sink)
    bpy.context.view_layer.update()


root.scale = (SCALE, SCALE, SCALE)
W_T = 3.3
G.camera(W_T, W_T, 0.3, FPX * SS)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, W_T, 0.3, FPX * SS, 0.0))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
meta = {"stride": STRIDE * SCALE, "scale": SCALE}
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"))


def set_pass(ps):
    CUR["pass"] = ps
    G.set_pass("glow" if ps.startswith("glow") else ps)
    RIM.hide_render = ps == "shadow"


def render(ps, anim, d, f):
    pose(anim, f)
    root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


if JOB == "preview":
    for ps in ("color", "glow"):
        set_pass(ps)
        for d in (0, 2, 5, 10):
            render(ps, "run", d, 0)
        render(ps, "attack", 2, 4)
        render(ps, "death", 2, 7)
else:
    anim = JOB
    passes = ["color", "glow", "shadow"] + (["glowcalm"] if anim == "run" else [])
    for ps in passes:
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in range(N_DIR):
            for f in range(ANIMS[anim]):
                render(ps, anim, d, f)
        print("PASS", ps, anim, flush=True)
print("ALL_DONE")
