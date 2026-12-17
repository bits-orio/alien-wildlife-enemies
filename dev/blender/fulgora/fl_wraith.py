# Arc Wraith: a hovering jelly of charged plasma around a fused scrap
# nucleus. Translucent double bell with a scalloped rim, arcs crackling from
# the core to the bell wall (new every frame), trailing charged tendrils and
# frilled oral arms. Sheets: run (drift) 16 x 16, attack 16 x 12.
#   blender -b -P fl_wraith.py -- <out_dir> preview|run|attack
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, noise
import fl_lib as L
import fl_parts as FP

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/wraith"
MODES = argv[1:] or ["preview"]
HOVER = 1.35
S = {}
PROFILE = [(0.0, 0.44), (0.16, 0.43), (0.3, 0.38), (0.42, 0.28), (0.5, 0.15), (0.55, 0.03), (0.56, -0.04), (0.53, -0.08)]


def bell_mat(name, tint, alpha, emit_col, edge_str, vein_str):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    g = L.N(m)
    nt = m.node_tree
    g.set("Base Color", tint)
    g.set("Transmission Weight", 1.0)
    g.set("Roughness", 0.12)
    g.set("IOR", 1.2)
    lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.35})
    edge = g.math("POWER", lw.outputs["Facing"], 2.0)
    co = g.coords("Object")
    vn = g.noise(5.0, 6, 0.6, co, dist=1.5)
    veins = g.maprange(vn.outputs["Fac"], 0.5, 0.53, 0.0, 1.0)
    vb = g.n("ShaderNodeTexWave", {"Scale": 3.0, "Distortion": 8.0, "Detail": 3.0}, wave_type="BANDS", bands_direction="Z")
    g.l(co, vb.inputs["Vector"])
    bands = g.maprange(vb.outputs["Fac"], 0.45, 0.5, 0.0, 1.0)
    strength = g.math("ADD", g.math("MULTIPLY", edge, edge_str), g.math("MULTIPLY", g.math("MAXIMUM", veins, g.math("MULTIPLY", bands, 0.4)), vein_str))
    g.set("Emission Color", emit_col)
    g.set("Emission Strength", strength)
    tr = g.n("ShaderNodeBsdfTransparent")
    mix = g.n("ShaderNodeMixShader")
    mix.inputs[0].default_value = alpha
    g.l(tr.outputs[0], mix.inputs[1])
    g.l(g.bsdf.outputs[0], mix.inputs[2])
    g.l(mix.outputs[0], g.out.inputs["Surface"])
    return m


def revolve(name, profile, seg, lobes, lobe_amp, m, parent):
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            rr = r * (1 + lobe_amp * math.cos(lobes * a) * max(0, (0.15 - z)) / 0.25)
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(seg):
            a, b = rings[i][k], rings[i][(k + 1) % seg]
            c, d = rings[i + 1][(k + 1) % seg], rings[i + 1][k]
            bm.faces.new((a, b, c, d))
    o = L.mesh_obj(name, bm, m, parent, smooth=True)
    s = o.modifiers.new("sol", "SOLIDIFY")
    s.thickness = 0.02
    return o


def build():
    L.reset(200)
    P = FP.palette()
    S["outer"] = bell_mat("bell_outer", (0.55, 0.42, 0.95), 0.5, (0.42, 0.18, 1.0), 1.4, 0.6)
    S["inner"] = bell_mat("bell_inner", (0.4, 0.7, 1.0), 0.35, (0.15, 0.6, 1.0), 0.8, 1.2)
    S["arc"] = L.emissive("arc", (0.7, 0.6, 1.0), 8.0)
    S["core"] = L.emissive("corem", (0.55, 0.9, 1.0), 6.0)
    S["tend"] = bell_mat("tendril", (0.5, 0.35, 0.9), 0.6, (0.45, 0.15, 1.0), 1.0, 0.8)
    S["tip"] = L.emissive("tip", (0.3, 0.8, 1.0), 5.0)
    root = L.empty("root")
    body = L.empty("body", root)
    S["root"], S["body"] = root, body
    bell = L.empty("bell", body)
    S["bell"] = bell
    o = revolve("outer", PROFILE, 64, 12, 0.07, S["outer"], bell)
    o["glow"] = True
    i = revolve("inner", [(r * 0.74, z * 0.8 + 0.02) for r, z in PROFILE[:-2]], 48, 8, 0.0, S["inner"], bell)
    i["glow"] = True
    # Rim of little glowing nodes (like a jellyfish's sense organs).
    for k in range(12):
        a = 2 * math.pi * (k + 0.5) / 12
        n = L.add_sphere("rimnode%d" % k, 0.022, (0.55 * math.cos(a), 0.55 * math.sin(a), -0.05), S["tip"], parent=bell, seg=10, rings=6)
        n["glow"] = True
    # Nucleus: a bright core in a cage of fused scrap.
    nuc = L.empty("nucleus", body)
    S["nuc"] = nuc
    c = L.add_sphere("core", 0.075, (0, 0, 0), S["core"], parent=nuc, seg=20, rings=10)
    c["glow"] = True
    L.add_torus("ring", 0.13, 0.01, (0, 0, 0), P["copper"], parent=nuc, rot=(0.5, 0.2, 0), seg=32, rseg=6)
    L.add_torus("ring2", 0.16, 0.008, (0, 0, 0), P["steel"], parent=nuc, rot=(-0.4, 0.9, 0), seg=32, rseg=6)
    rng = random.Random(3)
    S["frags"] = []
    for k in range(4):
        h = L.empty("frag%d" % k, nuc)
        m = FP.pick_plate(rng)
        L.add_box("fb%d" % k, (0.09, 0.06, 0.012), (0, 0, 0), m, parent=h, bev=0.004)
        if k % 2 == 0:
            FP.pcb_panel("fp%d" % k, h, Vector((0, 0, 0.01)), Matrix.Identity(4), (0.07, 0.05), rng, [])
        S["frags"].append((h, 2 * math.pi * k / 4, rng.uniform(-0.5, 0.5)))
    # Arcs (geometry rewritten each frame).
    S["arcs"] = []
    for k in range(9):
        a = L.add_curve("arc%d" % k, [(0, 0, 0)] * 10, 0.006, S["arc"], body)
        a.data.splines[0].order_u = 2
        a["glow"] = True
        S["arcs"].append(a)
    # Tendrils and oral arms.
    S["tendrils"] = []
    for k in range(14):
        a = 2 * math.pi * (k + 0.25) / 14
        t = L.add_curve("tend%d" % k, [(0, 0, 0)] * 9, 0.018, S["tend"], body, taper=[1.0 - j / 8.0 * 0.9 for j in range(9)])
        t["glow"] = True
        tip = L.add_sphere("ttip%d" % k, 0.014, (0, 0, 0), S["tip"], parent=body, seg=8, rings=5)
        tip["glow"] = True
        S["tendrils"].append((t, tip, a, 0.55 + 0.35 * ((k * 7) % 5) / 4.0))
    S["arms"] = []
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.3
        t = L.add_curve("oral%d" % k, [(0, 0, 0)] * 7, 0.035, S["outer"], body, taper=[1.0, 1.1, 1.0, 0.85, 0.65, 0.45, 0.2])
        t["glow"] = True
        S["arms"].append((t, a))


def jag(p0, p1, rng, amp, n=10):
    pts = []
    for j in range(n):
        u = j / (n - 1)
        p = p0.lerp(p1, u)
        if 0 < j < n - 1:
            w = amp * math.sin(math.pi * u)
            p = p + Vector((rng.uniform(-w, w), rng.uniform(-w, w), rng.uniform(-w, w)))
        pts.append(p)
    return pts


def pose(d, f, anim, n):
    S["root"].matrix_basis = Matrix.Rotation(-2 * math.pi * d / 16, 4, "Z")
    t = f / n
    rng = random.Random(1000 * (1 if anim == "run" else 2) + f * 31 + d * 7)
    if anim == "run":
        pulse = math.sin(2 * math.pi * t)            # +1 expanded, -1 contracted
        tilt = math.radians(12)
        z = HOVER + 0.05 * math.sin(2 * math.pi * t + 1.0)
        trail, flare, intensity = 1.0, 0.0, 1.0
        narcs = 5 + (f % 3)
    else:
        # gather (0-0.4): contract, glow builds; discharge (0.4-0.6); relax
        if t < 0.4:
            k = L.smooth(t / 0.4)
            pulse, flare, intensity = -k, 0.0, 1 + 1.2 * k
        elif t < 0.6:
            k = L.smooth((t - 0.4) / 0.2)
            pulse, flare, intensity = L.lerp(-1, 1, k), k, 2.6
        else:
            k = L.smooth((t - 0.6) / 0.4)
            pulse, flare, intensity = L.lerp(1, 0, k), 1 - k, L.lerp(2.6, 1.0, k)
        tilt = math.radians(12 + 14 * flare)
        z = HOVER + 0.08 * pulse * 0.5
        trail = 1 - flare
        narcs = 9 if 0.3 < t < 0.7 else 7
    sx = 1 + 0.08 * pulse
    sz = 1 - 0.07 * pulse
    Bm = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(tilt, 4, "X")
    S["body"].matrix_basis = Bm
    S["bell"].matrix_basis = Matrix.Diagonal((sx, sx, sz, 1))
    # nucleus spins slowly, fragments orbit
    S["nuc"].matrix_basis = Matrix.Translation((0, 0, 0.12)) @ Matrix.Rotation(2 * math.pi * t, 4, "Z")
    for h, a0, tz in S["frags"]:
        a = a0 + 2 * math.pi * t
        h.matrix_basis = Matrix.Translation((0.15 * math.cos(a), 0.15 * math.sin(a), tz * 0.12)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(0.6, 4, "X")
    S["core"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 6.0 * intensity
    S["arc"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 8.0 * intensity
    # arcs: core -> bell wall (some fork to the rim nodes)
    core = Vector((0, 0, 0.12))
    for k, arc in enumerate(S["arcs"]):
        if k >= narcs:
            arc.hide_render = True
            continue
        arc.hide_render = False
        a = rng.uniform(0, 2 * math.pi)
        prof = PROFILE[rng.randint(2, 6)]
        end = Vector((prof[0] * 0.72 * sx * math.cos(a), prof[0] * 0.72 * sx * math.sin(a), prof[1] * 0.8 * sz))
        if anim == "attack" and 0.4 < t < 0.65 and k < 3:
            # discharge reaches out of the bell, forward and down
            end = Vector((rng.uniform(-0.3, 0.3), 0.9 + rng.uniform(0, 0.3), -0.9 - rng.uniform(0, 0.3)))
        L.set_curve_points(arc, jag(core, end, rng, 0.07 if end.length < 0.8 else 0.18))
        arc.data.bevel_depth = 0.005 + 0.004 * intensity
    # tendrils: hang from the rim, wave travels down, trail back (-Y) when
    # drifting, flare forward/out on discharge
    for k, (td, tip, a0, ln) in enumerate(S["tendrils"]):
        r0 = 0.5 * sx
        base = Vector((r0 * math.cos(a0), r0 * math.sin(a0), -0.06 * sz))
        out = Vector((math.cos(a0), math.sin(a0), 0))
        pts = []
        L_ = ln * (0.9 + 0.12 * pulse * -1)
        for j in range(9):
            u = j / 8
            ph = 2 * math.pi * (t * 1.0 - u * 0.9) + a0 * 1.7
            wav = 0.06 * u * math.sin(ph)
            p = base + Vector((0, 0, -L_ * u))
            p += out * (0.05 * u + 0.25 * flare * u * u + wav)
            p += Vector((0, -0.22 * trail * u * u, 0))
            p += out.cross(Vector((0, 0, 1))) * (0.05 * u * math.cos(ph))
            pts.append(p)
        L.set_curve_points(td, pts, [1.0 - j / 8.0 * 0.9 for j in range(9)])
        tip.location = pts[-1]
    for k, (arm, a0) in enumerate(S["arms"]):
        pts = []
        for j in range(7):
            u = j / 6
            ph = 2 * math.pi * (t - u * 0.6) + k
            p = Vector((0.06 * math.cos(a0) + 0.08 * u * math.cos(a0 + ph * 0.3), 0.06 * math.sin(a0) + 0.08 * u * math.sin(a0 + ph * 0.3), 0.05 - 0.6 * u))
            p += Vector((0, -0.14 * trail * u * u + 0.2 * flare * u, 0))
            pts.append(p)
        L.set_curve_points(arm, pts)


def main():
    build()
    cam = L.camera(5.0, 4.6, 0.6)
    samples = {"color": 256, "shadow": 32, "glow": 96}
    for mode in MODES:
        if mode == "preview":
            fr = [(d, 0, "run", 16) for d in (0, 4, 8, 12)] + [(8, f, "run", 16) for f in (4, 8, 12)] + [(6, f, "attack", 12) for f in (0, 4, 6, 9)]
            L.run_sheet(OUT, "wraith_prev", [(i, 0) + x for i, x in enumerate(fr)], lambda i, z, d, f, a, n: pose(d, f, a, n), ["color"], samples)
        elif mode == "run":
            L.run_sheet(OUT, "wraith_run", [(d, f, "run", 16) for d in range(16) for f in range(16)], pose, ["color", "shadow", "glow"], samples)
        elif mode == "attack":
            L.run_sheet(OUT, "wraith_attack", [(d, f, "attack", 12) for d in range(16) for f in range(12)], pose, ["color", "shadow", "glow"], samples)
    json.dump(cam, open(os.path.join(OUT, "wraith_camera.json"), "w"))


main()
