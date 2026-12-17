# Mire Skitterer, round 3: a lantern-tick. Armoured pill-bug front (five
# overlapping banded plates over a low head with hooked mandibles), a swollen
# translucent bladder for a tail that glows pink, six thin bent legs.
#   blender -b -P skitter.py -- <out_dir> <job> [samples]
# jobs: preview (4 directions of run frame 0), all (run 8, attack 8, corpse 1
# frames x 16 directions, color / glow / shadow passes)
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json.
import bpy, math, sys, os, json, random
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gcommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/skitter"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 96
FPX, SS = 64, 2
N_DIR = 16
ANIMS = {"run": 8, "attack": 8, "corpse": 1}
STRIDE = 1.15
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
rng = random.Random(5)

# ── materials ──────────────────────────────────────────────────────────────
def m_plates():
    b = G.NB("plates")
    v = b.coords(1.0)
    band = b.attr("band")      # 0 front of a plate .. 1 its free rear edge
    side = b.attr("side")      # 0 on the midline .. 1 at the plate's flank
    mott = b.noise(v, 9.0, 6, 0.6, 0.4)
    green = b.ramp(mott.outputs["Fac"], [(0.25, G.hexc("#14200a")), (0.55, G.hexc("#2c4214")), (0.85, G.hexc("#5a7a2a"))])
    ridge = b.math("MULTIPLY", b.maprange(side, 0.12, 0.0), 0.55)
    green = b.mix(ridge, green, G.hexc("#a8b070"))                                                # pale dorsal ridge
    c = b.mix(b.math("MULTIPLY", b.maprange(band, 0.55, 1.0), 0.95), green, G.hexc("#4a1c40"))   # plum free edges
    c = b.mix(b.math("MULTIPLY", b.maprange(side, 0.6, 1.0), 0.7), c, G.hexc("#2a1428"))
    c = b.mix(b.math("MULTIPLY", b.maprange(band, 0.0, 0.15, 1.0, 0.0), 0.7), c, G.hexc("#0e0a06"))
    c = G.ao_dirt(b, c, 0.08, 0.3, (0.01, 0.01, 0.005), 0.8)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(mott.outputs["Fac"], 0.3, 0.7, 0.35, 0.6))
    # round 6: jewel-beetle structural colour on the armour (the pale ridge stays)
    jb = b.ramp(b.noise(b.coords(1.0), 4.0, 3).outputs["Fac"], [(0.3, G.hexc("#56b888")), (0.7, G.hexc("#7a8ae0"))])
    G.jewel(b, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ridge), 0.97), c, b.maprange(mott.outputs["Fac"], 0.3, 0.7, 0.35, 0.6),
            thick=(220, 760), scale=4.0, metal=0.9, span=0.5)
    b.set("Coat Weight", 0.6)
    b.set("Coat Roughness", 0.05)
    b.set("Coat Weight", 0.35)
    b.set("Coat Roughness", 0.15)
    fine = b.noise(v, 80.0, 4)
    b.set("Normal", b.bump(fine.outputs["Fac"], 0.3, 0.01))
    return b.done()


def m_bladder():
    b = G.NB("bladder")
    v = b.coords(6.0)
    vn = b.voronoi(b.noise(v, 1.5, 2, 0.5, 1.2).outputs["Color"], 2.2, "DISTANCE_TO_EDGE")
    veins = b.maprange(vn.outputs["Distance"], 0.06, 0.0)
    mott = b.noise(v, 2.0, 4, 0.5)
    base = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#c2407e")), (0.7, G.hexc("#f08ab8"))])
    dead = b.n("ShaderNodeValue")
    dead.name = "DEAD"
    dead.outputs[0].default_value = 0.0
    alive_col = b.mix(veins, base, G.hexc("#3a0c22"))
    b.set("Base Color", b.mix(dead.outputs[0], alive_col, G.hexc("#4a3a3e")))
    b.set("Subsurface Weight", 0.8)
    b.set("Subsurface Radius", (0.6, 0.15, 0.35))
    b.set("Subsurface Scale", 0.08)
    b.set("Roughness", 0.2)
    b.set("Coat Weight", 1.0)
    b.set("Coat Roughness", 0.05)
    # round 6: an oil-slick film on the wet membrane (its glow unchanged)
    b.set("Thin Film Thickness", b.maprange(b.noise(v, 1.0, 2).outputs["Fac"], 0.3, 0.7, 300, 700))
    b.set("Thin Film IOR", 1.4)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.35)
    core = b.maprange(lw.outputs["Facing"], 0.0, 0.8, 1.0, 0.25)
    glow = b.n("ShaderNodeValue")
    glow.name = "GLOW"
    glow.outputs[0].default_value = 1.0
    strength = b.math("MULTIPLY", b.math("MULTIPLY", core, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", veins, 0.7))), glow.outputs[0])
    b.emit((1.0, 0.55, 0.78), b.math("MULTIPLY", strength, 0.9))
    b.set("Normal", b.bump(veins, 0.25, 0.01))
    return b.done()


def m_leg():
    b = G.NB("sleg")
    v = b.coords(1.0)
    mott = b.noise(v, 20.0, 4)
    tip = b.attr("tip")
    c = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#1a0c1a")), (0.8, G.hexc("#4a2444"))])
    b.set("Base Color", b.mix(tip, c, G.hexc("#c8b496")))
    b.set("Roughness", 0.35)
    b.set("Coat Weight", 0.6)
    return b.done()


def m_bone():
    b = G.NB("sbone")
    tip = b.attr("tip")
    b.set("Base Color", b.ramp(tip, [(0.0, G.hexc("#d8c5a0")), (0.6, G.hexc("#a88f6c")), (1.0, G.hexc("#2a1c18"))]))
    b.set("Roughness", 0.3)
    b.set("Coat Weight", 0.5)
    return b.done()


def m_trail():
    """The comet tail: glow pass only (hidden in the colour pass)."""
    b = G.NB("trail")
    t = b.attr("tip")
    glow = b.n("ShaderNodeValue")
    glow.name = "GLOW"
    glow.outputs[0].default_value = 1.0
    b.set("Base Color", (0, 0, 0))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.5)
    soft = b.math("POWER", b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.0), 2.5)
    b.emit((1.0, 0.75, 0.88), b.math("MULTIPLY", b.math("MULTIPLY", b.math("MULTIPLY", b.math("POWER", b.math("SUBTRACT", 1.0, t), 2.0), 0.6), soft), glow.outputs[0]))
    return b.done()


M_PL, M_BL, M_LEG, M_BONE, M_TR = m_plates(), m_bladder(), m_leg(), m_bone(), m_trail()

# ── model ──────────────────────────────────────────────────────────────────
root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("body", None)
G.link(body, creature=False)
body.parent = root
BODY_Z = 0.26


def plate_band(k, n=5):
    """One transverse armour band: a half-ellipse arch, overlapping the next."""
    y0 = 0.36 - k * 0.11
    length = 0.15
    width = 0.26 + 0.05 * math.sin(math.pi * (k + 0.5) / n)
    height = 0.15 + 0.03 * math.sin(math.pi * (k + 0.5) / n)

    def fn(u, v):
        a = math.pi * (u - 0.5) * 1.15     # around the arch, -~100..100 deg
        y = y0 - v * length
        lift = 0.012 * v                    # the free rear edge stands proud
        r = 1.0 + 0.04 * v
        x = width * math.sin(a) * r
        z = BODY_Z - 0.02 + height * math.cos(a) * r + lift
        return Vector((x, y, z)), {"band": v, "side": abs(u - 0.5) * 2}
    return G.grid_mesh("band%d" % k, 40, 10, fn, wrap_u=False)


for k in range(5):
    o = G.obj("band", plate_band(k), M_PL, body, subsurf=1)
    o.modifiers.new("t", "SOLIDIFY").thickness = 0.012

# ivory spikes off the flanks of the plates (silhouette)
for k in range(5):
    for sgn in (-1, 1):
        y0 = 0.36 - k * 0.11 - 0.12
        width = 0.26 + 0.05 * math.sin(math.pi * (k + 0.5) / 5)
        base = Vector((sgn * width * 0.98, y0, BODY_Z - 0.04))
        d = Vector((sgn * 1.0, -0.35, -0.15)).normalized()
        ln = 0.09 + 0.03 * math.sin(k * 1.7)
        pts = [base + d * ln * i / 6 for i in range(7)]
        G.obj("fspike", G.sweep("fspike", pts, lambda t: 0.025 * (1 - t) + 0.003, sides=8, attr_fn=lambda t, a: {"tip": G.smoothstep(0.3, 1.0, t)}, tip=0.02), M_BONE, body)

# head: a low wedge under the first plate
head = G.grid_mesh("head", 24, 12, lambda u, v: (Vector((0.15 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                      0.43 + 0.1 * math.sin(math.pi * v) * math.sin(2 * math.pi * u),
                                                      BODY_Z - 0.02 + 0.08 * math.cos(math.pi * v))), {"band": 0.5, "side": 0.5}), cap0=True, cap1=True)
G.obj("head", head, M_PL, body, subsurf=1)
mands = []
for s in (-1, 1):
    mands.append((s, G.obj("mand", G.sweep("mand", [Vector((0, 0, 0)), Vector((0, 0.08, 0)), Vector((0, 0.14, 0))], lambda t: 0.02, sides=6), M_BONE, body)))
antennae = []
for s in (-1, 1):
    antennae.append((s, G.obj("ant", G.sweep("ant", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.01, sides=6), M_LEG, body)))
# the bladder
BL_C = Vector((0, -0.38, BODY_Z + 0.04))
bladder = G.obj("bladder", G.grid_mesh("bladder", 32, 16, lambda u, v: (Vector((0.24 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                                             0.30 * math.sin(math.pi * v) * math.sin(2 * math.pi * u) - 0.04 * math.sin(math.pi * v) ** 4,
                                                                             0.2 * math.cos(math.pi * v))), {}), cap0=True, cap1=True), M_BL, body, subsurf=1)
bladder.location = BL_C
# the comet tail (glow pass only)
trail = G.obj("trail", G.sweep("trail", [Vector((0, -0.3 - 0.12 * i, 0)) for i in range(8)], lambda t: 0.18 * (1 - 0.6 * t), sides=12,
                               attr_fn=lambda t, a: {"tip": t}), M_TR, body)
trail.location = BL_C + Vector((0, 0, -0.04))

LEGS = []   # (side, index): hip y, rest foot
for s in (-1, 1):
    for i, (hy, fy, fx) in enumerate(((0.28, 0.5, 0.42), (0.14, 0.12, 0.5), (0.0, -0.25, 0.44))):
        LEGS.append({"s": s, "i": i, "hip": Vector((s * 0.2, hy, BODY_Z - 0.04)), "rest": Vector((s * fx, fy, 0.0)),
                     "phase": 0.0 if (i % 2 == 0) == (s > 0) else 0.5})
for L in LEGS:
    L["obj"] = None


def build_leg(L, foot):
    """Two segments, knee up and out, rebuilt per frame (cheap)."""
    hip = body.matrix_basis @ L["hip"]
    d = foot - hip
    out = Vector((d.x, d.y, 0)).normalized() if Vector((d.x, d.y, 0)).length > 1e-4 else Vector((L["s"], 0, 0))
    knee = hip.lerp(foot, 0.4) + Vector((0, 0, 0.18)) + out * 0.04
    pts = G.bezier(hip, hip.lerp(knee, 0.6) + Vector((0, 0, 0.03)), knee, knee, 8)[:-1] + G.bezier(knee, knee.lerp(foot, 0.4), knee.lerp(foot, 0.8), foot, 10)
    me = G.sweep("leg", pts, lambda t: 0.028 * (1 - 0.65 * t) + 0.004, sides=8, attr_fn=lambda t, a: {"tip": G.smoothstep(0.85, 1.0, t)}, tip=0.02)
    me.materials.append(M_LEG)
    if L["obj"] is None:
        L["obj"] = G.obj("leg", me, None, root)
    else:
        old = L["obj"].data
        L["obj"].data = me
        bpy.data.meshes.remove(old)


def set_glow(k):
    if G.STATE["pass"] == "color":
        k = min(k, 0.8)      # the glow layer does the flaring in game
    for m in (M_BL, M_TR):
        m.node_tree.nodes["GLOW"].outputs[0].default_value = k


def pose_soft(open_m=0.0, t=0.0):
    for s, o in mands:
        b = Vector((s * 0.06, 0.5, BODY_Z - 0.05))
        tip = b + Vector((s * (0.05 + 0.08 * open_m), 0.12, -0.03))
        hook = tip + Vector((-s * (0.07 - 0.03 * open_m), 0.04, -0.01))
        me = G.sweep("mand", G.bezier(b, b + Vector((s * 0.04, 0.06, 0)), tip, hook, 10), lambda tt: 0.024 * (1 - 0.7 * tt) + 0.003, sides=8,
                     attr_fn=lambda tt, a: {"tip": G.smoothstep(0.4, 1.0, tt)}, tip=0.015)
        me.materials.append(M_BONE)
        old = o.data
        o.data = me
        bpy.data.meshes.remove(old)
    for s, o in antennae:
        b = Vector((s * 0.06, 0.5, BODY_Z + 0.02))
        sw = 0.03 * math.sin(2 * math.pi * t + s)
        pts = G.bezier(b, b + Vector((s * 0.08, 0.08, 0.06)), b + Vector((s * 0.2 + sw, 0.06, 0.08)), b + Vector((s * 0.3 + sw, -0.05, 0.06)), 10)
        me = G.sweep("ant", pts, lambda tt: 0.012 * (1 - 0.7 * tt), sides=6)
        me.materials.append(M_LEG)
        old = o.data
        o.data = me
        bpy.data.meshes.remove(old)


def foot_at(L, t):
    ph = (t + L["phase"]) % 1.0
    duty = 0.5
    if ph < duty:
        return L["rest"] + Vector((0, STRIDE * (0.25 - ph / duty * 0.5), 0))
    u = (ph - duty) / (1 - duty)
    return L["rest"] + Vector((0, STRIDE * (-0.25 + G.smoothstep(0, 1, u) * 0.5), 0.12 * math.sin(math.pi * u)))


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    M_BL.node_tree.nodes["DEAD"].outputs[0].default_value = 0.0
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, 0)
    bladder.scale = (1, 1, 1)
    trail.hide_render = G.STATE["pass"] != "glow" or anim != "run"
    if anim == "run":
        t = f / ANIMS["run"]
        body.location = (0, 0, 0.015 * math.cos(4 * math.pi * t))
        body.rotation_euler = (0, 0.04 * math.sin(2 * math.pi * t), 0)
        k = 1 + 0.06 * math.sin(2 * math.pi * t)
        bladder.scale = (k, k, k)
        set_glow(0.75 + 0.25 * math.sin(2 * math.pi * t))
        pose_soft(0.2, t)
        for L in LEGS:
            build_leg(L, foot_at(L, t))
    elif anim == "attack":
        t = f / ANIMS["attack"]
        # rear (0..0.4), lunge and bite (0.4..0.6), recover
        rear = G.smoothstep(0, 0.4, t) * (1 - G.smoothstep(0.4, 0.55, t))
        lunge = G.smoothstep(0.4, 0.55, t) * (1 - G.smoothstep(0.6, 1.0, t))
        body.location = (0, 0.12 * lunge - 0.04 * rear, 0.06 * rear)
        body.rotation_euler = (-0.35 * rear + 0.12 * lunge, 0, 0)
        k = 1 + 0.12 * lunge
        bladder.scale = (k, k, k)
        set_glow(1.0 + 1.6 * math.exp(-((t - 0.5) / 0.15) ** 2))
        pose_soft(rear + 0.3 * (1 - lunge), t)
        bpy.context.view_layer.update()
        for L in LEGS:
            ft = L["rest"].copy()
            if L["i"] == 0:
                ft = ft + Vector((0, 0.1 * lunge, 0.15 * rear))
            build_leg(L, ft)
    else:   # corpse: on its side, legs curled, the lantern dark
        body.rotation_euler = (0, math.radians(150), 0)
        body.location = (0.05, 0, 0.42)
        bladder.scale = (0.75, 0.75, 0.55)
        M_BL.node_tree.nodes["DEAD"].outputs[0].default_value = 0.85
        set_glow(0.05)
        pose_soft(0.6, 0.3)
        bpy.context.view_layer.update()
        for L in LEGS:
            hip = body.matrix_basis @ L["hip"]
            build_leg(L, hip + Vector((L["s"] * 0.08, 0.05 * (L["i"] - 1), 0.18)))
    bpy.context.view_layer.update()


root.scale = (1.3, 1.3, 1.3)
W_T = 2.6
G.camera(W_T, W_T, 0.32, FPX * SS)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, W_T, 0.32, FPX * SS, 0.0))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
if JOB == "preview":
    G.set_pass("color")
    for d in (0, 2, 6, 10):
        root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
        pose("run", 0)
        root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
        G.render_to(os.path.join(OUT, "color-run_%02d_00.png" % d))
else:
    for ps in os.environ.get("PASSES", "color,glow,shadow").split(","):
        G.set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for anim, nf in ANIMS.items():
            for d in range(N_DIR):
                for f in range(nf):
                    pose(anim, f)
                    root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
                    bpy.context.view_layer.update()
                    if anim != "corpse":
                        for L in LEGS:
                            pass
                    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))
            print("ANIM", ps, anim, flush=True)
print("ALL_DONE")
