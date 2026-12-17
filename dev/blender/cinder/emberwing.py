# Emberwing (Vulcanus flyer): a moth of black glass whose wings are sheets
# of molten lava, shedding embers and ash as it flies.
#   blender -b -P emberwing.py -- <out_dir> <job> [samples]
# jobs: preview | run | attack | death
# It flies H tiles above the floor: colour and glow are framed on the body,
# the shadow pass has its own canvas on the floor (canvas-shadow.txt).
import bpy, bmesh, math, sys, os, json, random
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ccommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/emberwing"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 128
FPX, SS = 64, 2
N_DIR = 16
DEATH_DIRS = 8
ANIMS = {"run": 8, "attack": 6, "death": 4}
H = 1.4                     # flight height (tiles)
SCALE = 1.25
HB = None   # flight height in model space (set below)
if JOB == "death":
    OUT = os.path.join(OUT, "death")     # its own tall frame: own canvas.txt
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
rng = random.Random(23)

EMBER = (1.0, 0.26, 0.035)
HOT = (1.0, 0.62, 0.16)
WHITE_HOT = (1.0, 0.86, 0.5)
DEEP = (0.45, 0.035, 0.0)
SULPHUR = G.hexc("#b48a12")
SULPHUR_PALE = G.hexc("#e2c35a")
ASH = G.hexc("#57524c")
OBS = (0.0095, 0.0088, 0.0125)
CTRL = {}


def knob(b, name, v):
    n = b.n("ShaderNodeValue")
    n.name = name
    n.outputs[0].default_value = v
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in CTRL.get(name, []):
        n.outputs[0].default_value = v


def magma_col(b, fac, heat):
    cool = b.ramp(fac, [(0.2, DEEP), (0.6, EMBER), (0.95, HOT)])
    hot = b.ramp(fac, [(0.2, EMBER), (0.6, HOT), (0.95, WHITE_HOT)])
    return b.mix(heat, cool, hot)


# ── materials ──────────────────────────────────────────────────────────────
def m_membrane():
    """Molten membrane: hot near the body (root), floating dark crust islands,
    cooling to a dark slag rim at the trailing edge; veins are obsidian."""
    b = G.NB("membrane")
    v = b.coords(1.0)
    vein, edge, root = b.attr("vein"), b.attr("edge"), b.attr("root")
    glow, heat = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.4)
    wv = b.n("ShaderNodeVectorMath")
    wv.operation = "ADD"
    b.l(v, wv.inputs[0])
    b.l(b.noise(v, 3.0, 2).outputs["Color"], wv.inputs[1])
    vor = b.voronoi(wv.outputs[0], 9.0, "DISTANCE_TO_EDGE")
    crust_cell = b.maprange(vor.outputs["Distance"], 0.003, 0.016)   # crust plates, molten cracks between
    cn = b.noise(v, 5.0, 3)
    crust = b.math("MULTIPLY", crust_cell, b.maprange(cn.outputs["Fac"], 0.22, 0.36), clamp=True)
    crust = b.math("MAXIMUM", crust, b.maprange(edge, 0.55, 0.9))          # cooled trailing edge
    crust = b.math("MULTIPLY", crust, b.maprange(root, 0.97, 0.8), clamp=True)  # root stays molten
    crust = b.math("MAXIMUM", crust, vein)                                         # veins: obsidian
    rip = b.noise(v, 30.0, 3)
    dark = b.mix(b.math("MULTIPLY", rip.outputs["Fac"], 0.5), OBS, (0.04, 0.035, 0.04))
    dark = b.mix(b.math("MULTIPLY", b.maprange(edge, 0.85, 1.0), 0.6), dark, ASH)
    molten = (0.35, 0.05, 0.0)
    c = b.mix(crust, molten, dark)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(crust, 0.0, 1.0, 0.6, 0.16))
    b.set("Coat Weight", b.maprange(vein, 0.0, 1.0, 0.1, 0.15))
    # round 6: the obsidian crust islands carry the rainbow film; the molten
    # cracks and the root glow (emission) are unchanged
    G.rainbow_film(b, v, 3.5)
    mn = b.noise(v, 6.0, 5, 0.6, 0.8)
    heatmap = b.math("ADD", b.math("MULTIPLY", root, 0.6), b.math("MULTIPLY", mn.outputs["Fac"], 0.4))
    col = magma_col(b, heatmap, heat)
    open_ = b.math("SUBTRACT", 1.0, crust, clamp=True)
    s = b.math("MULTIPLY", b.math("MULTIPLY", open_, b.maprange(edge, 1.0, 0.2, 0.35, 1.0)), b.math("MULTIPLY", glow, 1.7))
    b.emit(col, s)
    b.set("Normal", b.bump(b.math("ADD", crust, b.math("MULTIPLY", rip.outputs["Fac"], 0.2)), 0.4, 0.01))
    return b.done()


def m_glass(name):
    b = G.NB(name)
    v = b.coords(1.0)
    geo = b.n("ShaderNodeNewGeometry")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(geo.outputs["Normal"], sep.inputs[0])
    seg = b.attr("seg")
    rip = b.n("ShaderNodeTexWave")
    rip.wave_type = "RINGS"
    rip.inputs["Scale"].default_value = 14.0
    rip.inputs["Distortion"].default_value = 4.0
    b.l(v, rip.inputs["Vector"])
    c = b.mix(b.math("MULTIPLY", rip.outputs["Fac"], 0.4), OBS, (0.045, 0.042, 0.055))
    an = b.noise(v, 16.0, 5, 0.6)
    c = b.mix(b.math("MULTIPLY", b.maprange(sep.outputs["Z"], 0.6, 1.0), b.maprange(an.outputs["Fac"], 0.5, 0.7, 0.0, 0.5), clamp=True), c, ASH)
    c = b.mix(b.math("MULTIPLY", seg, 0.5), c, (0.08, 0.012, 0.004))
    b.set("Base Color", c)
    b.set("Roughness", 0.14)
    G.rainbow_film(b, v, 3.0)
    b.set("Coat Weight", 0.15)
    b.set("Coat Roughness", 0.04)
    glow, heat = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.4)
    b.emit(magma_col(b, an.outputs["Fac"], heat), b.math("MULTIPLY", seg, b.math("MULTIPLY", glow, 2.5)))
    b.set("Normal", b.bump(rip.outputs["Fac"], 0.12, 0.01))
    return b.done()


def m_sulphur():
    b = G.NB("antenna")
    tip = b.attr("tip")
    b.set("Base Color", b.mix(tip, SULPHUR, SULPHUR_PALE))
    b.set("Roughness", 0.5)
    glow = knob(b, "GLOW", 1.0)
    b.emit((1.0, 0.7, 0.2), b.math("MULTIPLY", b.math("POWER", tip, 3.0), b.math("MULTIPLY", glow, 1.5)))
    return b.done()


def m_spark():
    b = G.NB("spark")
    b.set("Base Color", (0, 0, 0))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    soft = b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.2)
    b.emit(HOT, b.math("MULTIPLY", soft, 6.0))
    return b.done()


def m_ash():
    """Ash streaks in the trail (glow pass shows them faint)."""
    b = G.NB("ashtrail")
    t = b.attr("tip")
    b.set("Base Color", (0, 0, 0))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.5)
    soft = b.math("POWER", b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.0), 2.0)
    b.emit(EMBER, b.math("MULTIPLY", b.math("MULTIPLY", b.math("POWER", b.math("SUBTRACT", 1.0, t), 2.0), soft), 0.9))
    return b.done()


def m_mouth():
    """The spit: magma welling up in the mouth (knob MOUTH), white-hot core."""
    b = G.NB("mouth")
    k = knob(b, "MOUTH", 0.0)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    core = b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.3)
    b.set("Base Color", (0.3, 0.05, 0.0))
    b.emit(b.mix(b.maprange(core, 0.5, 1.0), EMBER, WHITE_HOT), b.math("MULTIPLY", core, b.math("MULTIPLY", k, 9.0)))
    return b.done()


def m_bone():
    """Wing bones: heat-tinted metal, straw at the root to steel blue at the tip."""
    b = G.NB("bone")
    v = b.coords(1.0)
    along = b.attr("t")
    mott = b.noise(v, 30.0, 3)
    b.set("Base Color", G.temper(b, b.math("ADD", b.math("MULTIPLY", along, 0.85), b.math("MULTIPLY", mott.outputs["Fac"], 0.2))))
    b.set("Metallic", 0.8)
    b.set("Roughness", 0.22)
    G.rainbow_film(b, v, 6.0)
    b.set("Coat Weight", 0.1)
    return b.done()


M_MEM, M_BODY, M_ANT, M_SPARK, M_TRAIL = m_membrane(), m_glass("ebody"), m_sulphur(), m_spark(), m_ash()
M_BONE = m_bone()
M_MOUTH = m_mouth()

# ── model ──────────────────────────────────────────────────────────────────
root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("body", None)
G.link(body, creature=False)
body.parent = root


def body_fn(u, v):
    """Thorax and abdomen as one surface of revolution along -Y with
    segment grooves (seg = 1 in the glowing grooves on the abdomen)."""
    y = 0.2 - v * 0.62
    a = 2 * math.pi * u
    # radius profile: head, neck, thorax bulge, abdomen taper
    def prof(y):
        r = 0.0
        r += 0.065 * math.exp(-((y - 0.17) / 0.045) ** 2)         # head
        r += 0.115 * math.exp(-((y - 0.04) / 0.085) ** 2)         # thorax
        ab = G.smoothstep(0.0, -0.08, y) * (0.095 * (1 - G.smoothstep(-0.06, -0.42, y)) + 0.014)
        return max(r, ab, 0.008)
    r = prof(y)
    groove = 0.0
    if y < -0.06:
        k = abs(math.sin((y + 0.06) / 0.055 * math.pi))
        groove = 1 - G.smoothstep(0.0, 0.35, k)
        r *= 1 - 0.12 * groove
    x = r * math.cos(a) * 1.05
    z = r * math.sin(a) * 0.85
    top = G.smoothstep(-0.2, 0.6, math.sin(a))
    return Vector((x, y, z)), {"seg": groove * top}


bod = G.obj("body", G.grid_mesh("body", 32, 60, body_fn, wrap_u=True, cap0=True, cap1=True), M_BODY, body, subsurf=1)
# the welling magma at the mouth and the gob that leaves it (attack only)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, segments=16, ring_count=10, location=(0, 0.25, 0.0))
MOUTH = bpy.context.active_object
MOUTH.data.materials.append(M_MOUTH)
MOUTH.parent = body
G.CREATURE.append(MOUTH)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, segments=16, ring_count=10, location=(0, 0.5, -0.1))
GOB = bpy.context.active_object
GOB.data.materials.append(M_MOUTH)
GOB.parent = body
G.CREATURE.append(GOB)
antennae = [(s, G.obj("ant", G.sweep("a", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.01), M_ANT, body)) for s in (-1, 1)]

# wings: (span, chord, fingers, shoulder y, sweep) per wing; built per pose
WINGS = []
for s in (-1, 1):
    WINGS.append({"s": s, "fore": True, "span": 0.82, "chord": 0.5, "fingers": 4, "y": 0.06, "sweep": 0.18, "obj": None})
    WINGS.append({"s": s, "fore": False, "span": 0.58, "chord": 0.42, "fingers": 3, "y": -0.05, "sweep": 0.55, "obj": None})


def wing_mesh(W, flap, fold=0.0, crumple=0.0):
    s = W["s"]
    span = W["span"] * (1 - 0.45 * fold)
    nf = W["fingers"]
    sweep = W["sweep"] + 0.6 * fold

    def fn(u, v):
        # u: 0 root .. 1 tip; v: 0 leading edge .. 1 trailing edge
        lead_y = 0.05 * math.sin(math.pi * u) - sweep * u * u * 0.35
        chord = W["chord"] * (1 - 0.75 * u ** 1.6) * (0.55 + 0.45 * math.sin(math.pi * min(1.0, u * 1.2 + 0.1)))
        # scalloped trailing edge between the fingers
        fpos = u * nf
        sc_ = 0.22 * abs(math.sin(math.pi * fpos)) if W["fore"] else 0.12 * abs(math.sin(math.pi * fpos))
        tv = v * (1 - sc_ * v)
        y = W["y"] + lead_y - tv * chord
        x = s * (0.06 + span * u)
        # membrane sag between the fingers
        z = -0.025 * math.sin(math.pi * v) * (0.5 + 0.5 * abs(math.sin(math.pi * fpos)))
        # flap about the body axis, the tip lagging (bends more)
        ang = flap * (0.75 + 0.45 * u) - crumple * u * 1.2
        p = Vector((x, y, z))
        rot = Matrix.Rotation(-s * ang, 3, "Y")
        p = rot @ (p - Vector((s * 0.06, 0, 0))) + Vector((s * 0.06, 0, 0))
        dv = min(abs(fpos - round(fpos)), 1.0) / 1.0
        vein = 1 - G.smoothstep(0.0, 0.08, dv)
        vein = max(vein, 1 - G.smoothstep(0.0, 0.07, v))          # leading-edge spar
        return p, {"vein": vein, "edge": v * (0.6 + 0.4 * u), "root": 1 - u}
    me = G.grid_mesh("wing", 40, 18, fn, wrap_u=False)
    return me, fn


def build_wings(flap_fore, flap_hind, fold=0.0, crumple=0.0):
    for W in WINGS:
        me, fn = wing_mesh(W, flap_fore if W["fore"] else flap_hind, fold, crumple)
        me.materials.append(M_MEM)
        # obsidian frame: the leading spar and the finger bones, real tubes
        bones = [[fn(i / 24, 0.0)[0] + Vector((0, 0, 0.006)) for i in range(25)]]
        nf = W["fingers"]
        for k in range(1, nf):
            u = k / nf
            bones.append([fn(u, j / 10 * 0.85)[0] + Vector((0, 0, 0.006)) for j in range(11)])
        for k, pts in enumerate(bones):
            r0 = 0.022 if k == 0 else 0.015
            bm_ = G.sweep("bone", pts, lambda t, r0=r0: r0 * (1 - 0.7 * t) + 0.003, sides=6, attr_fn=lambda t, a: {"t": t})
            bm_.materials.append(M_BONE)
            key = "bone%d" % k
            if W.get(key) is None:
                W[key] = G.obj("bone", bm_, None, body)
            else:
                old = W[key].data
                W[key].data = bm_
                bpy.data.meshes.remove(old)
        if W["obj"] is None:
            W["obj"] = G.obj("wing", me, None, body)
            sol = W["obj"].modifiers.new("t", "SOLIDIFY")
            sol.thickness = 0.008
        else:
            old = W["obj"].data
            W["obj"].data = me
            bpy.data.meshes.remove(old)


def pose_antennae(t, alarm=0.0):
    for s, o in antennae:
        b0 = Vector((s * 0.02, 0.2, 0.03))
        sw = 0.02 * math.sin(2 * math.pi * t + s)
        pts = G.bezier(b0, b0 + Vector((s * 0.04, 0.08, 0.05 + 0.03 * alarm)), b0 + Vector((s * 0.12 + sw, 0.16, 0.06)),
                       b0 + Vector((s * 0.18 + sw, 0.2 - 0.04 * alarm, 0.02)), 12)
        me = G.sweep("ant", pts, lambda tt: 0.009 * (1 - 0.5 * tt) + 0.012 * math.exp(-((tt - 0.85) / 0.1) ** 2), sides=6,
                     attr_fn=lambda tt, a: {"tip": G.smoothstep(0.6, 1.0, tt)})
        me.materials.append(M_ANT)
        old = o.data
        o.data = me
        bpy.data.meshes.remove(old)


# ember sparks and an ash streak behind (aggressive glow pass only)
SPARKS = []
for i in range(16):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.014, subdivisions=1)
    o = bpy.context.active_object
    o.data.materials.append(M_SPARK)
    o.parent = root
    SPARKS.append({"o": o, "x": rng.uniform(-0.25, 0.25), "ph": rng.random(), "sz": rng.uniform(0.6, 1.4), "z": rng.uniform(-0.1, 0.1)})
    G.CREATURE.append(o)
trail = G.obj("trail", G.sweep("trail", [Vector((0, -0.42 - 0.1 * i, 0)) for i in range(8)], lambda t: 0.06 * (1 - 0.5 * t), sides=10,
                               attr_fn=lambda t, a: {"tip": t}), M_TRAIL, body)

STATE_KNOBS = {"color": (0.28, 0.0, 0), "glowcalm": (0.42, 0.0, 0), "glow": (0.8, 0.25, 12), "shadow": (0.0, 0.0, 0)}
CUR = {"pass": "color"}


def knobs(extra=1.0, heat_add=0.0):
    g, h, k = STATE_KNOBS[CUR["pass"]]
    set_knob("GLOW", g * extra)
    set_knob("HEAT", min(1.0, h + heat_add))
    return k


def place_sparks(t, k, height):
    trail.hide_render = not (CUR["pass"] == "glow" and k > 0)
    for i, s in enumerate(SPARKS):
        show = CUR["pass"] == "glow" and i < k
        s["o"].hide_render = not show
        if not show:
            continue
        life = (t + s["ph"]) % 1.0
        # drift back behind it and sink (ember rain), body frame
        s["o"].location = Vector((s["x"] * (1 + life), -0.3 - life * 0.7, height + s["z"] - life * 0.45))
        sz = s["sz"] * (1 - life) ** 0.6
        s["o"].scale = (sz, sz, sz)


def pose(anim, f):
    MOUTH.hide_render = anim != "attack"
    GOB.hide_render = True
    set_knob("MOUTH", 0.0)
    root.rotation_euler = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, HB)
    if anim == "run":
        t = f / ANIMS["run"]
        flap = 0.1 + 0.5 * math.cos(2 * math.pi * t)              # wings up at f0, down at f4
        flap_h = 0.05 + 0.4 * math.cos(2 * math.pi * t - 0.6)
        body.location = (0, 0, HB - 0.05 * math.cos(2 * math.pi * t))
        body.rotation_euler = (0.06 * math.sin(2 * math.pi * t), 0, 0)
        k = knobs(1.0 + 0.15 * math.sin(2 * math.pi * t) * (CUR["pass"] == "glow"))
        build_wings(flap, flap_h)
        pose_antennae(t)
        place_sparks(t, k, HB)
    elif anim == "attack":
        t = f / ANIMS["attack"]
        # wind-up: rear back, wings high, magma wells up in the mouth;
        # spit (frame 3): head thrusts forward and down, the gob leaves
        rear = G.smoothstep(0, 0.4, t) * (1 - G.smoothstep(0.45, 0.6, t))
        spit = math.exp(-((t - 0.5) / 0.1) ** 2)
        body.location = (0, 0.16 * spit - 0.09 * rear, HB + 0.1 * rear - 0.08 * spit)
        body.rotation_euler = (0.45 * rear - 0.45 * spit, 0, 0)
        well = G.smoothstep(0.0, 0.45, t) * (1 - G.smoothstep(0.5, 0.62, t))
        set_knob("MOUTH", 0.25 + 1.2 * well + 0.6 * spit)
        sz = 0.6 + 0.9 * well
        MOUTH.scale = (sz, sz, sz)
        GOB.hide_render = not (0.55 < t < 0.8)
        GOB.location = (0, 0.5 + 0.4 * (t - 0.6), -0.1 - 0.4 * (t - 0.6))
        flap = 0.95 * rear - 0.5 * spit + 0.2 * math.cos(2 * math.pi * t)
        k = knobs(1.0 + 0.9 * spit, 0.4 * spit)
        build_wings(flap, flap * 0.8, fold=0.25 * spit)
        pose_antennae(t, rear)
        place_sparks(t * 2, k, HB)
    else:   # death: wings crumple, it falls and smashes on the floor
        t = f / (ANIMS["death"] - 1)
        fall = G.smoothstep(0.05, 0.75, t) ** 1.6
        body.location = (0.15 * fall, -0.1 * fall, HB * (1 - fall) + 0.06)
        body.rotation_euler = (-0.6 * fall, 0.9 * fall, 0.3 * fall)
        cool = 1 - G.smoothstep(0.3, 1.0, t)
        k = knobs(cool * (1 + 0.8 * math.exp(-((t - 0.8) / 0.1) ** 2)) + 0.02)
        build_wings(0.4 - 0.9 * fall, 0.3 - 0.8 * fall, fold=0.6 * fall, crumple=0.8 * fall)
        pose_antennae(0.3, 0)
        place_sparks(t, 0, HB)
    bpy.context.view_layer.update()


root.scale = (SCALE, SCALE, SCALE)
HB = H / SCALE


def make_camera(name, w, h, cy, cx):
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    cam.sensor_fit = "HORIZONTAL"
    cam.ortho_scale = w
    cam.clip_end = 300
    co = bpy.data.objects.new(name, cam)
    sc.collection.objects.link(co)
    T = math.radians(45)
    co.rotation_euler = (T, 0, 0)
    up = Vector((0, math.cos(T), math.sin(T)))
    fwd = Vector((0, math.sin(T), -math.cos(T)))
    co.location = up * (cy / G.SQ2) - fwd * 80 + Vector((cx, 0, 0))
    return {"obj": co, "w": w, "h": h, "cy": cy, "cx": cx}


CAMS = {
    "air": make_camera("cam_air", 3.2, 2.8, H + 0.05, 0.0),
    "shadow": make_camera("cam_sh", 3.6, 3.0, -0.33 * H, 1.06 * H),
    "death": make_camera("cam_death", 3.2, 4.0, H * 0.5, 0.0),
    "death_shadow": make_camera("cam_dsh", 3.6, 3.0, -0.2 * H, 0.6 * H),
}


def use_cam(c):
    sc.camera = c["obj"]
    sc.render.resolution_x = int(round(c["w"] * FPX * SS))
    sc.render.resolution_y = int(round(c["h"] / G.SQ2 * FPX * SS))


def write_canvas(fname, c):
    with open(os.path.join(OUT, fname), "w") as fh:
        fh.write("%g %g %g %d %g\n" % (c["w"], c["h"], c["cy"], FPX * SS, c["cx"]))


json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
json.dump({"height": H, "death_dirs": DEATH_DIRS}, open(os.path.join(OUT, "meta.json"), "w"))


rim = bpy.data.lights.new("rim", "SUN")
rim.energy = 0.7
rim.angle = math.radians(20)
rim.color = (1.0, 0.45, 0.15)
RIM = bpy.data.objects.new("rim", rim)
sc.collection.objects.link(RIM)
RIM.rotation_euler = (-Vector((0.15, -0.75, -0.35)).normalized()).to_track_quat("Z", "Y").to_euler()


def set_pass(ps):
    CUR["pass"] = ps
    G.set_pass("glow" if ps.startswith("glow") else ps)
    RIM.hide_render = ps == "shadow"


def render(ps, anim, d, f, n_dir):
    pose(anim, f)
    root.rotation_euler = (0, 0, -2 * math.pi * d / n_dir)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


def run_job(anim, passes, dirs, frames):
    n_dir = DEATH_DIRS if anim == "death" else N_DIR
    for ps in passes:
        set_pass(ps)
        if anim == "death":
            c = CAMS["death_shadow"] if ps == "shadow" else CAMS["death"]
        elif ps == "shadow":
            c = CAMS["shadow"]
        else:
            c = CAMS["air"]
        use_cam(c)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in dirs(n_dir):
            for f in frames(anim):
                render(ps, anim, d, f, n_dir)
        print("PASS", ps, anim, flush=True)


# canvases: anim-specific for death (its own tall frame)
if JOB != "death":
    write_canvas("canvas.txt", CAMS["air"])
    write_canvas("canvas-shadow.txt", CAMS["shadow"])
else:
    write_canvas("canvas.txt", CAMS["death"])
    write_canvas("canvas-shadow.txt", CAMS["death_shadow"])
if JOB == "preview":
    run_job("run", ["color", "glow", "shadow"], lambda n: (0, 2, 5, 10), lambda a: (0, 4))
    run_job("attack", ["color", "glow"], lambda n: (2,), lambda a: (4,))
elif JOB == "death":
    # the falling animation has its own folder layout: write into OUT/death
    run_job("death", ["color", "glow", "shadow"], lambda n: range(n), lambda a: range(ANIMS[a]))
else:
    passes = ["color", "glow", "shadow"] + (["glowcalm"] if JOB == "run" else [])
    run_job(JOB, passes, lambda n: range(n), lambda a: range(ANIMS[a]))
print("ALL_DONE")
