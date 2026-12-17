# Arc Wraith, round 3: a storm-glass jellyfish with a caged lightning heart
# and a crown of captured scrap orbiting in its field.
#   blender -b -P fl3_wraith.py -- <out_dir> preview|run|attack|death ...
# Sheets: run 16 dir x 16 f (color, shadow, glow = aggressive white-blue,
# glowcalm = violet), attack 16 x 12 (color, shadow, glow), death 1 x 18
# (color, glow; non-directional: the explosion).
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, Quaternion, noise as mnoise
import fl3_lib as L

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/wraith3"
MODES = argv[1:] or ["preview"]
S = L.S
HOVER = 1.35
BELL_R, BELL_H = 0.62, 0.62
N_TENT = 12
VIOLET = (0.55, 0.25, 1.0)
WB = (0.75, 0.88, 1.0)


def glass_mat(name, tint, rim_col, rib_col):
    """Storm glass: transmissive violet with a fresnel rim glow and emissive
    ribs; casts a faint shadow only."""
    m, g = L.new_mat(name)
    g.set("Base Color", tint)
    g.set("Transmission Weight", 0.92)
    g.set("Roughness", 0.18)
    g.set("IOR", 1.2)
    fr = g.n("ShaderNodeLayerWeight", {"Blend": 0.45})
    uv = g.n("ShaderNodeUVMap").outputs[0]
    sep = g.n("ShaderNodeSeparateXYZ")
    g.l(uv, sep.inputs[0])
    # 16 meridian ribs (u) and a few rings (v)
    rib = g.maprange(g.math("ABSOLUTE", g.math("SINE", g.math("MULTIPLY", sep.outputs[0], math.pi * 8))), 0.97, 1.0)
    ring = g.maprange(g.math("ABSOLUTE", g.math("SINE", g.math("MULTIPLY", sep.outputs[1], math.pi * 2))), 0.985, 1.0)
    rim = g.maprange(fr.outputs["Fresnel"], 0.25, 0.9)
    body = g.maprange(g.noise(4.0, 4, 0.5, g.coords("Object", False)), 0.3, 0.7, 0.02, 0.1)
    glow = g.math("ADD", g.math("ADD", g.math("MULTIPLY", rim, 0.75), body), g.math("MULTIPLY", g.math("MAXIMUM", rib, ring), 0.3))
    if L.SHINY:
        # holographic glass: the rim glow turns prismatic, sweeping the
        # spectrum with the angle; a thin film rainbows the reflections
        spec = g.ramp(L.hue_drive(g, 1.6, 0.9, 0.5, 2.0), L.SPECTRUM)
        g.set("Emission Color", g.mix(g.math("MULTIPLY", rim, 0.8), rim_col, spec))
        L.thin_film(g, 300, 800, 3.0, 1.5)
        g.set("Coat Weight", 0.5)
        g.set("Coat Roughness", 0.05)
    else:
        g.set("Emission Color", rim_col)
    g.set("Emission Strength", g.math("MULTIPLY", glow, 1.0))
    S.setdefault("glass_mats", []).append(m)
    # faint shadow: shadow rays mostly pass through
    lp = g.n("ShaderNodeLightPath")
    tr = g.n("ShaderNodeBsdfTransparent")
    mix = g.n("ShaderNodeMixShader")
    g.l(g.math("MULTIPLY", lp.outputs["Is Shadow Ray"], 0.75), mix.inputs[0])
    g.l(g.bsdf.outputs[0], mix.inputs[1])
    g.l(tr.outputs[0], mix.inputs[2])
    g.l(mix.outputs[0], g.out.inputs["Surface"])
    return m


def bell_mesh(name, m, parent):
    """Bell: a ribbed dome with a scalloped, flaring rim; UV u around, v down."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    nu, nv = 64, 20
    rows = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu):
            u = i / nu
            a = 2 * math.pi * u
            # profile: dome to flared rim
            th = v * math.pi * 0.56
            r = math.sin(th) * BELL_R * (1 + 0.18 * v * v)
            z = math.cos(th) * BELL_H - 0.08 * v * v
            # 8 scallops at the rim, 16 shallow ribs
            r *= 1 + 0.06 * v ** 3 * math.cos(8 * a) + 0.015 * math.cos(16 * a)
            row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rows.append(row)
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((rows[j][i], rows[j][(i + 1) % nu], rows[j + 1][(i + 1) % nu], rows[j + 1][i]))
            for lp, (uu, vv) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uvl].uv = (uu / nu, vv / nv)
    o = L.mesh_obj(name, bm, m, parent)
    L.solidify(o, 0.03, -1.0)
    return o


def build():
    sc = L.reset(128)
    P = {}
    P["glass"] = glass_mat("glass", (0.32, 0.3, 1.0), (0.26, 0.18, 1.0), WB)
    P["inner"] = glass_mat("inner", (0.4, 0.38, 1.0), (0.2, 0.14, 1.0), WB)
    P["heart"] = L.emissive("heart", WB, 20.0, base=(0.8, 0.85, 1.0))
    P["bolt"] = L.emissive("bolt", (0.85, 0.92, 1.0), 26.0, base=(0.8, 0.8, 1.0))
    P["tent"] = L.emissive("tent", (0.36, 0.24, 1.0), 3.5, base=(0.15, 0.1, 0.4))
    P["frill"] = glass_mat("frill", (0.4, 0.3, 1.0), (0.32, 0.16, 1.0), WB)
    P["cobalt"] = L.painted("cobalt", (0.035, 0.12, 0.42), trim=(0.8, 0.56, 0.18), wear=0.55, rust=0.3)
    P["red"] = L.painted("red", (0.28, 0.04, 0.025), wear=0.5, rust=0.4)
    P["brass"] = L.brass("brass")
    P["gun"] = L.metal("gun", (0.06, 0.08, 0.085), 0.4, rust=0.25)
    S["P"] = P
    root = L.empty("root")
    body = L.empty("body", root)
    S["root"], S["body"] = root, body
    bell = L.empty("bellp", body)
    S["bell"] = bell
    S["bells"] = [bell_mesh("bell", P["glass"], bell)]
    inner = bell_mesh("bell_in", P["inner"], bell)
    S["bells"].append(inner)
    for o in S["bells"]:
        o["rest"] = [tuple(v.co) for v in o.data.vertices]
    inner.scale = (0.72, 0.72, 0.72)
    inner.location = (0, 0, 0.04)
    heart = L.add_sphere("heart", 0.12, (0, 0, 0.28), P["heart"], bell, seg=20, rings=10)
    S["heart"] = heart
    # Lightning filaments heart -> bell ribs (rebuilt per frame).
    S["bolts"] = []
    for k in range(9):
        o = L.sweep("bolt%d" % k, [(0, 0, 0), (0.1, 0, 0), (0.2, 0, 0), (0.3, 0, 0)], 0.008, P["bolt"], bell, n=16, sides=5, cap=False)
        S["bolts"].append(o)
    # Charge corona (attack wind-up): crackling arcs that leap off the bell.
    S["corona"] = []
    for k in range(10):
        o = L.sweep("corona%d" % k, [(0, 0, 0), (0.1, 0, 0), (0.2, 0, 0), (0.3, 0, 0)], 0.008, P["bolt"], body, n=16, sides=5, cap=False)
        o.hide_render = True
        S["corona"].append(o)
    # Frilled oral arms under the bell.
    S["frills"] = []
    for k in range(4):
        o = L.sweep("frill%d" % k, [(0, 0, 0), (0, 0, -0.1), (0, 0, -0.2), (0, 0, -0.3), (0, 0, -0.4)], 0.05, P["frill"], body,
                    n=20, sides=10, flat=0.35, cap=True)
        S["frills"].append(o)
    # Ion tendrils from the rim, trailing.
    S["tents"] = []
    for k in range(N_TENT):
        o = L.sweep("tent%d" % k, [(0, 0, 0), (0, 0, -0.2), (0, 0, -0.4), (0, 0, -0.6), (0, 0, -0.8)], 0.012, P["tent"], body,
                    n=24, sides=6, cap=False)
        tip = L.add_sphere("tip%d" % k, 0.018, (0, 0, 0), P["bolt"], body, seg=8, rings=4)
        S["tents"].append((o, tip))
    # Scrap crown orbiting in the field.
    S["crown"] = []
    shapes = [("cobalt", (0.3, 0.2)), ("red", (0.22, 0.16)), ("ring", None), ("cobalt", (0.2, 0.25)), ("gun", (0.18, 0.14))]
    for k, (kind, sz) in enumerate(shapes):
        n = L.empty("crown%d" % k, body)
        if kind == "ring":
            L.add_torus("ring%d" % k, 0.1, 0.025, (0, 0, 0), P["brass"], n, seg=20, rseg=8)
        else:
            surf = L.ellipsoid_fn((0, 0, -1.0), (1.0, 1.0, 1.0))
            L.surface_panel("frag%d" % k, surf, (0, 0, -1.0), Vector((0, 0, 1)), sz, 0.3 * k, P[kind], n, thick=0.02,
                            nx=6, ny=6, curl=0.01, chamfer=0.6, cell=(k * 5) % 16, bev=0.004)
        S["crown"].append(n)
    S["flash"] = L.add_sphere("flash", 0.12, (0, 0, 0.28), P["bolt"], bell, seg=20, rings=10)
    S["flash"].hide_render = True
    hl = bpy.data.lights.new("heartl", "POINT")
    hl.energy = 12
    hl.color = WB
    hl.shadow_soft_size = 0.1
    ho = bpy.data.objects.new("heartl", hl)
    L.link(ho, None, bell)
    ho.location = (0, 0, 0.28)
    S["heart_light"] = hl
    S["on_pass"] = on_pass
    return sc


def tube(o, path, r0, r1, sides):
    me = o.data
    n = len(path)
    for i, p in enumerate(path):
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        side = tan.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = tan.cross(Vector((0, 1, 0)))
        side.normalize()
        nrm = side.cross(tan).normalized()
        r = L.lerp(r0, r1, i / (n - 1))
        for k in range(sides):
            a = 2 * math.pi * k / sides
            me.vertices[i * sides + k].co = p + side * math.cos(a) * r + nrm * math.sin(a) * r
    me.update()


def bolt_path(rng, a, b, n=16, jag=0.06):
    pts = []
    d = b - a
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    up = side.cross(d).normalized()
    for i in range(n):
        t = i / (n - 1)
        w = math.sin(math.pi * t)
        pts.append(a + d * t + side * rng.uniform(-jag, jag) * w + up * rng.uniform(-jag, jag) * w)
    return pts


def pose(d, f, anim, nframes):
    S["root"].matrix_basis = Matrix.Rotation(-2 * math.pi * d / 16, 4, "Z")
    t = f / nframes
    rng = random.Random(1000 * (1 + ["run", "attack", "death", "prev"].index(anim)) + d * 31 + f)
    contract = 0.5 - 0.5 * math.cos(2 * math.pi * t)       # swim pulse 0..1
    flare = 0.0
    flash = 0.0
    if anim == "attack":
        # bell flares open, charges, fires (frames 5-7), relaxes
        flare = L.smooth(t / 0.45) * (1 if t < 0.6 else 1 - L.smooth((t - 0.6) / 0.4))
        flash = math.exp(-((t - 0.5) / 0.07) ** 2)
        contract = 0.2 * (1 - flare)
    death = anim == "death"
    if death:
        # implode into the heart, flash, burst
        k = L.smooth(t / 0.45)
        sc = L.lerp(1.0, 0.15, k)
        flash = math.exp(-((t - 0.45) / 0.08) ** 2) * 1.5
        S["death_k"] = k
    z = HOVER + 0.06 * math.sin(2 * math.pi * t + 0.6)
    sx = 1.0 - 0.12 * contract + 0.18 * flare
    sz = 1.0 + 0.1 * contract - 0.08 * flare
    if death:
        sx = sz = sc
    S["body"].matrix_basis = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(0.06 * math.sin(2 * math.pi * t), 4, "X")
    for o in S["bells"]:
        for v, r in zip(o.data.vertices, o["rest"]):
            r = Vector(r)
            w = mnoise.noise(r * 2.2 + Vector((0, 0, 1.7 * math.sin(2 * math.pi * t)))) * 0.045 + \
                mnoise.noise(r * 2.2 + Vector((3.1, 1.3 * math.cos(2 * math.pi * t), 0))) * 0.03
            v.co = r + r.normalized() * w
        o.data.update()
    S["bell"].matrix_basis = Matrix.Diagonal((sx, sx, sz, 1))
    # lightning inside the bell, re-rolled each frame
    heart = Vector((0, 0, 0.28))
    nb = 5 + (f % 3) if not death else int(9 * (1 - S.get("death_k", 0)))
    if anim == "attack":
        nb = 4 + int(5 * flare)
    for k, o in enumerate(S["bolts"]):
        if k < nb:
            a = 2 * math.pi * (k / max(1, nb)) + rng.uniform(-0.3, 0.3)
            v = rng.uniform(0.25, 0.85)
            th = v * math.pi * 0.56
            tgt = Vector((math.sin(th) * BELL_R * 0.92 * math.cos(a), math.sin(th) * BELL_R * 0.92 * math.sin(a), math.cos(th) * BELL_H * 0.92))
            tube(o, bolt_path(rng, heart, tgt), 0.009, 0.003, 5)
            o.hide_render = False
        else:
            o.hide_render = True
    # wind-up: arcs crackle off the bell, more and longer as the charge builds
    charge = 0.0
    if anim == "attack":
        charge = L.smooth((t - 0.1) / 0.38) if t < 0.52 else max(0.0, 1 - (t - 0.52) / 0.15)
    nc = int(round(10 * charge))
    for k, o in enumerate(S["corona"]):
        if k < nc:
            a = 2 * math.pi * k / 10 + rng.uniform(-0.25, 0.25)
            th = rng.uniform(0.25, 0.95) * math.pi * 0.5
            start = Vector((math.sin(th) * BELL_R * sx * math.cos(a), math.sin(th) * BELL_R * sx * math.sin(a), math.cos(th) * BELL_H * sz))
            out = start.normalized() * (0.25 + 0.4 * charge * rng.uniform(0.6, 1.0))
            tube(o, bolt_path(rng, start, start + out, n=16, jag=0.05), 0.012, 0.003, 5)
            o.hide_render = False
        else:
            o.hide_render = True
    S["heart"].scale = ((1 + 0.45 * charge + 0.5 * flash) if anim == "attack" else 1.0,) * 3
    # frills sway; tendrils trail behind (-Y) with a travelling wave
    for k, o in enumerate(S["frills"]):
        a = 2 * math.pi * k / 4 + 0.4
        base = Vector((0.12 * math.cos(a) * sx, 0.12 * math.sin(a) * sx, 0.05))
        pts = []
        for i in range(20):
            q = i / 19
            w = math.sin(2 * math.pi * (q * 1.3 - t)) * 0.05 * q
            pts.append(base + Vector((math.cos(a) * (0.05 * q + w), math.sin(a) * (0.05 * q) - 0.12 * q * q + w, -0.55 * q * (1 - 0.3 * flare))))
        tube(o, pts, 0.05, 0.015, 10)
        o.hide_render = death and S.get("death_k", 0) > 0.6
    for k, (o, tip) in enumerate(S["tents"]):
        a = 2 * math.pi * (k + 0.5) / N_TENT
        rr = BELL_R * 1.1 * sx
        base = Vector((rr * math.cos(a), rr * math.sin(a), -0.04))
        L_t = 0.9 + 0.25 * ((k * 7) % 5) / 4
        pts = []
        for i in range(24):
            q = i / 23
            wave = math.sin(2 * math.pi * (q * 1.6 - t) + k) * 0.07 * q
            drift = -0.35 * q * q                     # trail backwards
            pts.append(base * (1 - 0.35 * q) + Vector((wave * math.sin(a), drift + wave * math.cos(a), -L_t * q * (1 - 0.15 * flare))))
        if death:
            pts = [heart.lerp(p, 1 - S["death_k"]) for p in pts]
        tube(o, pts, 0.014, 0.003, 6)
        tip.location = pts[-1]
        tip.hide_render = (k + f) % 3 != 0
    # scrap crown orbits and tumbles; drops on death
    for k, n in enumerate(S["crown"]):
        a = 2 * math.pi * (k / len(S["crown"]) + t / 2) + k
        r = BELL_R * 1.35 + 0.05 * math.sin(k)
        zc = 0.2 + 0.12 * math.sin(2 * math.pi * t + k * 1.7)
        if death:
            r *= 1 + 0.8 * t
            zc = L.lerp(zc, -HOVER + 0.05, L.smooth(t))
        n.matrix_basis = Matrix.Translation((r * math.cos(a), r * math.sin(a), zc)) @ \
            Matrix.Rotation(2 * math.pi * t + k, 4, Vector((math.sin(k), math.cos(k), 0.5)).normalized())
    S["flash"].hide_render = flash < 0.35
    S["flash"].scale = (1 + 0.8 * min(1.0, flash),) * 3
    S["lvl"] = 1.0 + 0.4 * contract + 1.5 * flare + 2.0 * flash + 0.7 * charge
    if death:
        S["lvl"] = max(0.0, 1 - S["death_k"]) + 3 * flash
    on_pass("color")


def on_pass(kind):
    P = S["P"]
    lvl = S.get("lvl", 1.0)
    calm = kind == "glowcalm"
    # calm: violet; aggressive: the heart and bolts burn white-blue
    hc = (0.45, 0.35, 1.0) if calm else WB
    for key in ("heart", "bolt"):
        nt = P[key].node_tree.nodes["Principled BSDF"]
        nt.inputs["Emission Color"].default_value = (*hc, 1)
    k = 0.45 if kind == "color" else 1.0
    L.set_strength(P["heart"], (6.0 if calm else 12.0) * lvl * k)
    L.set_strength(P["bolt"], (7.0 if calm else 16.0) * lvl * k)
    L.set_strength(P["tent"], (1.6 if calm else 2.6) * lvl * k)
    for m in S["glass_mats"]:
        L.set_strength(m, (0.8 if calm else 1.0) * min(2.0, lvl) * k * 1.6)
    S["heart_light"].energy = (4 if calm else 9) * lvl * k
    for o in S["bolts"]:
        pass


CAM = (3.4, 4.6, 1.35)


def main():
    build()
    os.makedirs(OUT, exist_ok=True)
    cam = L.camera(*CAM)
    json.dump(cam, open(os.path.join(OUT, "wraith_camera.json"), "w"))
    samples = {"color": 128, "shadow": 24, "glow": 48}
    for mode in MODES:
        if mode == "preview":
            fr = [(d, 0, "run", 16) for d in (0, 4, 8, 12)] + [(6, f, "run", 16) for f in (0, 4, 8, 12)]
            fr += [(6, f, "attack", 12) for f in (0, 4, 6, 9)] + [(0, f, "death", 18) for f in (0, 6, 8, 12)]
            passes = ["color"] + (["glow", "glowcalm"] if os.environ.get("FL_PREV_GLOW") else [])
            L.run_sheet(OUT, "wraith_prev", [(i, 0) + x for i, x in enumerate(fr)], lambda i, z, d, f, a, n: pose(d, f, a, n), passes, samples)
        elif mode == "run":
            L.run_sheet(OUT, "wraith_run", [(d, f, "run", 16) for d in range(16) for f in range(16)], pose, ["color", "shadow", "glow", "glowcalm"], samples)
        elif mode == "attack":
            L.run_sheet(OUT, "wraith_attack", [(d, f, "attack", 12) for d in range(16) for f in range(12)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "death":
            L.run_sheet(OUT, "wraith_death", [(0, f, "death", 18) for f in range(18)], pose, ["color", "glow"], samples)


main()
