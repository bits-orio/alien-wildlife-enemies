# Magma Wyrm, HD detail round: model, materials and render passes.
#
#   blender -b -P wyrm_hd.py -- <out_dir> <job> [samples] [part ...]
#
# jobs
#   look     colour only, a few directions (env WYRM_DIRSET="0,6,12"), for checks
#   sheets   production raw frames: colour (c_), glow (g_), shadow (s_) per part
#   review   build the review chain, save the .blend (WYRM_BLEND) and render
#            the review stills into <out_dir>
# parts: head body_a body_b tail (default all)
#
# Model (1 unit = 1 tile, facing +Y, ground z = 0, see hdlib.py):
#   each segment is a split ring: two domed basalt half-shells whose top is
#   a net of columnar-joint cells (each cell a slightly different height,
#   grooves between them), chipped borders, a rolled rear lip that rises
#   over the next segment; between the halves a deep fissure whose walls
#   glow more the deeper they go, molten channel at the bottom, sulphur
#   crust along the lips; a fringe of hexagonal basalt columns hangs down
#   each flank to the ground; a ribbed collar in front tucks under the
#   segment ahead. Head: split brow shield, columns at the cheeks, ember
#   eyes, maw with teeth, two serrated obsidian sickle mandibles (two poses).
#   Tail: two shrinking rings and a club of basalt columns.
# Moods: the molten parts render neutral (white-cream); the game tints the
#   glow layer (calm amber, hunting lava red). In the review .blend an object
#   property "mood" (1 calm, 2 hunting) tints them the same way.
import bpy, bmesh, math, os, sys, json, random
from mathutils import Vector, Matrix, noise

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hdlib as H
from hdlib import NB, smoothstep, crack_field

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/wyrm-hd"
JOB = argv[1] if len(argv) > 1 else "look"
SAMPLES = int(argv[2]) if len(argv) > 2 else 96
ONLY = set(argv[3:])
DIRS = int(os.environ.get("WYRM_DIRS", "48"))
DIRSET = [int(x) for x in os.environ.get("WYRM_DIRSET", "").split(",") if x != ""] or list(range(DIRS))
PXR = int(os.environ.get("WYRM_PX", "256"))      # raw colour/glow px per tile (sheet: 128 colour, 64 glow)
SPXR = 128                                         # raw shadow px per tile (sheet: 64)
MANDIBLE_POSES = [-4, 26]                          # degrees open: closed, wide (bite)
HEAD_SHIFT = -0.6                                  # as the old art: the script expects it
E_COLOUR = 0.05                                    # colour pass: dim neutral molten core
GLOW_K = 0.33                                      # glow pass emission scale (peak about 1.0, no clipping)

# ── materials ───────────────────────────────────────────────────────────────
# Palettes (linear RGB). Bright, coloured stone; darkness only in the joints
# (HD-SPEC "Bright colour, never grey"). WYRM_PALETTE selects one.
PALETTES = {
    # A: red-brown basalt with bronze blocks, orange-ochre dust, sulphur crusts
    "A": dict(base=[(0.04, 0.008, 0.003), (0.13, 0.03, 0.009), (0.28, 0.08, 0.022), (0.42, 0.17, 0.05)],
              alt=[(0.04, 0.018, 0.003), (0.12, 0.06, 0.012), (0.26, 0.14, 0.03), (0.4, 0.25, 0.06)],
              rust=(0.36, 0.07, 0.012), ash=(0.55, 0.26, 0.05), ash_k=0.4, grime=(0.62, 0.32, 0.2),
              temper=[(0.62, 0.46, 0.14), (0.5, 0.22, 0.06), (0.26, 0.07, 0.34), (0.08, 0.16, 0.45)],
              glass=(0.05, 0.02, 0.008), sul=((0.45, 0.3, 0.02), (0.9, 0.7, 0.1))),
    # B: gold-ochre bronze basalt, rust-red blocks, steel-blue temper
    "B": dict(base=[(0.035, 0.022, 0.004), (0.13, 0.075, 0.012), (0.3, 0.18, 0.03), (0.45, 0.32, 0.07)],
              alt=[(0.04, 0.012, 0.003), (0.14, 0.04, 0.01), (0.3, 0.1, 0.025), (0.44, 0.19, 0.05)],
              rust=(0.36, 0.08, 0.012), ash=(0.5, 0.38, 0.08), ash_k=0.5, grime=(0.6, 0.42, 0.2),
              temper=[(0.1, 0.22, 0.5), (0.3, 0.09, 0.38), (0.6, 0.47, 0.15), (0.48, 0.24, 0.07)],
              glass=(0.01, 0.025, 0.06), sul=((0.4, 0.34, 0.02), (0.8, 0.76, 0.1))),
    # C: crimson-maroon basalt with purple blocks, orange rust, rainbow edges
    "C": dict(base=[(0.04, 0.006, 0.01), (0.14, 0.018, 0.03), (0.28, 0.04, 0.05), (0.42, 0.1, 0.08)],
              alt=[(0.03, 0.008, 0.03), (0.09, 0.025, 0.08), (0.18, 0.05, 0.15), (0.3, 0.11, 0.24)],
              rust=(0.42, 0.12, 0.015), ash=(0.45, 0.2, 0.12), ash_k=0.4, grime=(0.55, 0.28, 0.32),
              temper=[(0.1, 0.3, 0.45), (0.35, 0.1, 0.42), (0.62, 0.45, 0.15), (0.12, 0.38, 0.22)],
              glass=(0.035, 0.01, 0.06), sul=((0.45, 0.3, 0.02), (0.9, 0.68, 0.1))),
}
PAL = PALETTES[os.environ.get("WYRM_PALETTE", "A")]
ASH = PAL["ash"]
SUL_D, SUL_L = PAL["sul"]
MATS = {}


def mood_tint(b):
    """Neutral (mood 0, the sprites), calm amber (1) or hunting lava red (2):
    returns (tint colour, strength factor) sockets."""
    mood = b.attr("mood", "OBJECT")
    calm = b.mr(mood, 0.4, 0.6)
    mad = b.mr(mood, 1.4, 1.6)
    tint = b.mix(b.mix((1.0, 1.0, 1.0), (1.0, 0.45, 0.1), calm), (1.0, 0.06, 0.015), mad)
    k = b.add(b.add(E_COLOUR, b.mul(calm, 0.75 - E_COLOUR)), b.mul(mad, 1.35))
    return tint, k


def hot_colour(b, hot):
    """Neutral molten ramp: warm grey -> cream -> white core."""
    return b.ramp(hot, [(0.0, (0.3, 0.26, 0.22)), (0.45, (0.85, 0.72, 0.55)), (0.8, (1.0, 0.93, 0.8)), (1.0, (1.0, 1.0, 1.0))])


def finish(b, hot, strength):
    """Emission from the hot mask, tinted by mood; plus the glow-pass switch:
    a Value node 'glow_switch' (0 colour, 1 glow) swaps the surface for its
    neutral emission on black (occluders stay black)."""
    tint, k = mood_tint(b)
    col = hot_colour(b, hot)
    moody = b.mr(b.attr("mood", "OBJECT"), 0.4, 0.6)
    madm = b.mr(b.attr("mood", "OBJECT"), 1.4, 1.6)
    core_ = b.mul(b.math("POWER", hot, 6.0), b.mul(moody, b.add(0.12, b.mul(madm, 0.2))))
    b.set("Emission Color", b.mix(b.cmul(col, tint), (1.0, 0.82, 0.55), core_))
    b.set("Emission Strength", b.mul(b.mul(hot, strength), k))
    em = b.n("ShaderNodeEmission")
    b.put(em.inputs["Color"], col)
    b.put(em.inputs["Strength"], b.mul(b.mul(hot, strength), GLOW_K))
    sw = b.N.new("ShaderNodeValue")
    sw.name = "glow_switch"
    sw.outputs[0].default_value = 0.0
    ms = b.N.new("ShaderNodeMixShader")
    b.L.new(sw.outputs[0], ms.inputs[0])
    b.L.new(b.p.outputs["BSDF"], ms.inputs[1])
    b.L.new(em.outputs[0], ms.inputs[2])
    b.L.new(ms.outputs[0], b.out.inputs["Surface"])


def film(b, mask, vec, lo=250.0, hi=370.0, ior=1.5):
    n = b.noise(vec, 2.6, 3, 0.5, 0.6)
    t = b.mr(n, 0.3, 0.7, lo, hi)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.5)
    t = b.add(t, b.mul(lw.outputs["Facing"], 40.0))
    b.set("Thin Film Thickness", b.mul(t, mask))
    b.set("Thin Film IOR", ior)


def vor(b, vec, scale, feature, randomness=0.9):
    node = b.N.new("ShaderNodeTexVoronoi")
    node.feature = feature
    node.inputs["Scale"].default_value = scale
    node.inputs["Randomness"].default_value = randomness
    b.L.new(vec, node.inputs["Vector"])
    return node


def warp(b, vec, scale, amount, seed=0):
    n = b.n("ShaderNodeTexNoise", Scale=scale, Detail=2.0, Roughness=0.5)
    b.L.new(vec, n.inputs["Vector"])
    s = b.N.new("ShaderNodeVectorMath")
    s.operation = "MULTIPLY_ADD"
    b.L.new(n.outputs["Color"], s.inputs[0])
    s.inputs[1].default_value = (amount, amount, amount)
    s.inputs[2].default_value = (-amount / 2, -amount / 2, -amount / 2)
    a = b.N.new("ShaderNodeVectorMath")
    a.operation = "ADD"
    b.L.new(vec, a.inputs[0])
    b.L.new(s.outputs[0], a.inputs[1])
    return a.outputs[0]


def displace_out(b, height, method="BOTH"):
    d = b.n("ShaderNodeDisplacement", Midlevel=0.0, Scale=1.0)
    b.put(d.inputs["Height"], height)
    b.L.new(d.outputs[0], b.out.inputs["Displacement"])
    b.m.displacement_method = method


def basalt(name, seed, ash=0.8, sulphur=1.0, crackglow=0.6, deepglow=1.0, tone=1.0, glass=1.0,
           heat_k=1.0, cells=None, cellf=2.1, disp=1.0, strata=0.0):
    """Basalt armour. Relief is true displacement (adaptive subdivision):
    columnar joints (V grooves of varying width and depth between stepped,
    edge-chipped blocks; where the mesh attr 'top' or cells > 0), sparse
    fine cracks, conchoidal facets, vesicle pits, grit. Mesh attributes:
    rim (plate border), depth (fissure 0 lip .. 1 floor), lip (sulphur zone),
    heat (extra hot), top (columnar joints on)."""
    b = NB(name)
    P = b.coords(seed, 1.0)
    rim, depth, lip, heat = b.attr("rim"), b.attr("depth"), b.attr("lip"), b.attr("heat")
    cm = b.attr("top") if cells is None else b.add(0.0, float(cells))
    up = b.up()
    # columnar joints
    Wp = warp(b, P, 0.9, 0.5)
    ve = vor(b, Wp, cellf, "DISTANCE_TO_EDGE")
    vc = vor(b, Wp, cellf, "F1")
    sep = b.N.new("ShaderNodeSeparateColor")
    b.L.new(vc.outputs["Color"], sep.inputs[0])
    cell = sep.outputs[0]
    dE = b.math("DIVIDE", ve.outputs["Distance"], cellf)            # tiles to the joint
    wvar = b.mr(b.noise(P, 2.2, 2), 0.3, 0.7, 0.008, 0.022)         # joint width varies
    dvar = b.mr(b.noise(P, 1.1, 2), 0.3, 0.7, 0.55, 1.0)            # and depth
    groove = b.inv(b.math("DIVIDE", dE, wvar, True))
    groove = b.math("POWER", groove, 1.6)
    chipn = b.noise(P, 22.0, 4, 0.6)
    near = b.mr(dE, 0.0, 0.035, 1.0, 0.0)                           # block edge zone
    chipmask = b.mul(near, b.mr(chipn, 0.4, 0.58), True)
    # sparse fine cracks
    fe = vor(b, warp(b, P, 2.5, 0.25), cellf * 3.4, "DISTANCE_TO_EDGE")
    fine = b.inv(b.math("DIVIDE", b.math("DIVIDE", fe.outputs["Distance"], cellf * 3.4), 0.0035, True))
    fine = b.mul(fine, b.mr(b.noise(P, 1.6, 2), 0.55, 0.68), True)
    # medium cracks: a second, partial network inside the blocks
    me_ = vor(b, warp(b, P, 1.7, 0.4), cellf * 2.4, "DISTANCE_TO_EDGE")
    mid = b.inv(b.math("DIVIDE", b.math("DIVIDE", me_.outputs["Distance"], cellf * 2.4), 0.006, True))
    mid = b.mul(b.math("POWER", mid, 1.4), b.mr(b.noise(P, 1.3, 2), 0.47, 0.6), True)
    crack = b.mul(b.mx(b.mx(b.mul(groove, dvar), b.mul(fine, 0.6)), b.mul(mid, 0.8)), cm, True)
    # relief
    facets = vor(b, b.coords(seed + 3, 1.0), 16.0, "F1").outputs["Distance"]
    pits = b.mul(b.mr(b.voronoi(P, 75), 0.0, 0.14, 1.0, 0.0), b.mr(b.noise(P, 4.0), 0.4, 0.62))
    grit = b.noise(P, 110.0, 3, 0.6)
    ridged = b.math("ABSOLUTE", b.sub(b.noise(P, 9.0, 5, 0.6), 0.5))
    # flaking skin: small exfoliating plates, each a step up with a lit edge
    fl = vor(b, warp(b, b.coords(seed + 7, 1.0), 6.0, 0.15), 7.0, "F1")
    fsep = b.N.new("ShaderNodeSeparateColor")
    b.L.new(fl.outputs["Color"], fsep.inputs[0])
    flake = b.mul(b.mr(fsep.outputs[1], 0.55, 0.6), b.mr(b.noise(P, 2.6, 3), 0.42, 0.58), True)
    fle = vor(b, warp(b, b.coords(seed + 7, 1.0), 6.0, 0.15), 7.0, "DISTANCE_TO_EDGE").outputs["Distance"]
    flake = b.mul(flake, b.mr(fle, 0.0, 0.05), True)
    # blocks: each raised with a chamfered, rounded edge down into the joint,
    # its own height and its own tilt, so every block catches the sun differently
    dv = b.N.new("ShaderNodeVectorMath")       # Voronoi Position is in input (tile) space
    dv.operation = "SUBTRACT"
    b.L.new(Wp, dv.inputs[0])
    b.L.new(vc.outputs["Position"], dv.inputs[1])
    dsep = b.N.new("ShaderNodeSeparateXYZ")
    b.L.new(dv.outputs[0], dsep.inputs[0])
    tilt = b.add(b.mul(dsep.outputs[0], b.sub(sep.outputs[1], 0.5)), b.mul(dsep.outputs[1], b.sub(sep.outputs[2], 0.5)))
    tilt = b.add(tilt, b.mul(dsep.outputs[2], b.sub(sep.outputs[1], 0.5)))
    tilt = b.mul(b.math("MINIMUM", b.math("MAXIMUM", tilt, -0.2), 0.2), 0.16)
    chamfer = b.mr(dE, 0.0, 0.04, 0.0, 1.0, smooth=True)
    h = b.mul(b.sub(cell, 0.5), b.mul(cm, 0.05))                    # stepped blocks
    h = b.add(h, b.mul(tilt, cm))
    h = b.add(h, b.mul(b.sub(chamfer, 1.0), b.mul(cm, 0.028)))
    h = b.add(h, b.mul(groove, b.mul(b.mul(dvar, cm), -0.05)))
    h = b.add(h, b.mul(fine, b.mul(cm, -0.008)))
    h = b.add(h, b.mul(mid, b.mul(cm, -0.016)))
    h = b.add(h, b.mul(chipmask, b.mul(cm, -0.022)))
    h = b.add(h, b.mul(facets, 0.006))
    h = b.add(h, b.mul(ridged, -0.016))
    h = b.add(h, b.mul(flake, 0.013))
    h = b.add(h, b.mul(pits, -0.004))
    h = b.add(h, b.mul(grit, 0.003))
    if strata:
        st = b.n("ShaderNodeTexWave", Scale=3.5, Distortion=9.0, Detail=4.0, **{"Detail Scale": 2.0})
        st.bands_direction = "Z"
        b.L.new(P, st.inputs["Vector"])
        cross = b.mr(st.outputs["Fac"], 0.9, 1.0)
        h = b.add(h, b.mul(cross, -0.01 * strata))
    # rim chips
    rimchip = b.mul(rim, b.mr(b.noise(P, 16.0, 4), 0.4, 0.6), True)
    h = b.add(h, b.mul(rimchip, -0.01))
    displace_out(b, b.mul(h, disp))
    # colour
    n1 = b.noise(P, 1.7, 4, 0.55)
    n2 = b.noise(P, 8.0, 5, 0.6)
    v = b.add(b.add(b.mul(n1, 0.55), b.mul(n2, 0.3)), b.mul(b.sub(cell, 0.5), b.mul(cm, 0.3)))
    t = tone
    pos = (0.15, 0.42, 0.68, 0.92)
    ca = b.ramp(v, [(p, tuple(x * t for x in col)) for p, col in zip(pos, PAL["base"])])
    cb = b.ramp(v, [(p, tuple(x * t for x in col)) for p, col in zip(pos, PAL["alt"])])
    # each block leans to one of the two stone colours: colour carries the blocks
    huev = b.add(b.mul(b.mr(cell, 0.3, 0.7), cm), b.mul(b.mr(b.noise(P, 1.2, 2), 0.4, 0.6), b.inv(cm)))
    c = b.mix(ca, cb, huev)
    c = b.mix(c, b.cmul(c, (1.7, 1.7, 1.7)), b.mr(grit, 0.55, 0.75, 0.0, 0.7))
    c = b.mix(c, b.cmul(c, (0.4, 0.4, 0.4)), b.mr(grit, 0.42, 0.25, 0.0, 0.7))
    rust = b.mr(b.noise(P, 2.3, 3), 0.55, 0.7)
    c = b.mix(c, PAL["rust"], b.mul(rust, 0.45))
    c = b.mix(c, (0.006, 0.006, 0.006), b.mul(pits, 0.7))
    # fresh chipped rock: bright, at block edges and plate rims
    wear = b.mx(b.mx(b.mul(chipmask, cm), b.mul(rimchip, 0.9)), b.mul(b.mr(fle, 0.05, 0.0), b.mul(flake, 0.0)))
    c = b.mix(c, b.cmul(c, (1.45, 1.42, 1.38)), b.mul(flake, 0.8))
    c = b.mix(c, b.cmul(c, (0.55, 0.55, 0.55)), b.mr(ridged, 0.12, 0.0, 0.0, 0.6))
    tn = b.noise(b.coords(seed + 11, 1.0), 5.0, 2, 0.5)
    tcol = b.ramp(tn, [(0.3, PAL["temper"][0]), (0.45, PAL["temper"][1]), (0.58, PAL["temper"][2]), (0.72, PAL["temper"][3])])
    c = b.mix(c, tcol, b.mul(wear, 0.9))       # chipped edges in temper colours
    # joints: near-black
    c = b.mix(c, (0.003, 0.003, 0.003), b.mul(crack, 0.97, True))
    cav = b.inv(b.ao(0.06))
    c = b.mix(c, (0.002, 0.002, 0.002), b.mul(cav, 1.3, True))
    c = b.mix(c, (0.002, 0.002, 0.002), b.mul(b.mr(chamfer, 0.35, 0.0), b.mul(cm, 0.8)))
    # grime and soot toward the ground: lower parts darker, like vanilla rock
    tco = b.N.new("ShaderNodeTexCoord")
    pz = b.N.new("ShaderNodeSeparateXYZ")
    b.L.new(tco.outputs["Object"], pz.inputs[0])
    low = b.mr(pz.outputs["Z"], 0.04, 0.5, 0.3, 1.0)
    c = b.cmul(c, b.mix(PAL["grime"], (1.0, 1.0, 1.0), b.mr(low, 0.3, 1.0)))
    ashm = b.mul(b.mr(up, 0.3, 0.85), b.mr(b.noise(P, 3.2, 4), 0.44, 0.62))
    ashm = b.mul(b.mul(ashm, b.add(0.25, b.mul(cav, 2.0)), True), b.inv(b.mul(crack, 1.5)))
    c = b.mix(c, ASH, b.mul(ashm, ash * PAL.get("ash_k", 1.0), True))
    # obsidian glass on some chipped edges and rims: black, polished, thin film
    gl = b.mul(b.mul(b.mx(wear, b.mul(rim, 0.6)), b.mr(b.noise(P, 4.0, 3), 0.42, 0.58)), glass, True)
    c = b.mix(c, PAL["glass"], b.mul(gl, 0.9))
    sul = b.mul(b.mul(lip, b.mr(b.noise(P, 6.0, 5, 0.7), 0.5, 0.62)), sulphur, True)
    scol = b.mix(SUL_D, SUL_L, b.mr(b.voronoi(P, 40), 0.0, 0.5))
    c = b.mix(c, scol, sul)
    hotcrack = b.mul(b.mul(b.mr(crack, 0.3, 0.9), b.mr(b.noise(P, 1.1, 2), 0.52, 0.62)), crackglow, True)
    deep = b.mul(b.math("POWER", depth, 1.6), deepglow)
    hot = b.mx(b.mx(deep, hotcrack), b.mul(heat, heat_k))
    c = b.mix(c, (0.025, 0.022, 0.02), b.mr(hot, 0.0, 0.5))
    b.set("Base Color", c)
    r = b.mr(b.add(b.mul(n2, 0.6), b.mul(b.noise(P, 3.0), 0.4)), 0.25, 0.75, 0.55, 0.88)
    r = b.fmix(r, 0.97, ashm)
    r = b.fmix(r, 0.66, wear)
    r = b.fmix(r, 0.1, gl)
    r = b.fmix(r, 0.6, sul)
    b.set("Roughness", r)
    b.set("Specular IOR Level", 0.5)
    film(b, b.mul(gl, b.inv(sul)), P)
    finish(b, hot, 3.0)
    return b.m


def magma(name, seed, strength=3.2):
    """The molten channel: crust plates floating on a bright melt."""
    b = NB(name)
    P = b.coords(seed, 1.0)
    e = b.voronoi(P, 9.0, "DISTANCE_TO_EDGE")
    n = b.noise(P, 5.0, 4, 0.6, 0.8)
    crust = b.mul(b.mr(e, 0.015, 0.06), b.mr(n, 0.35, 0.6), True)
    hot = b.sub(1.0, b.mul(crust, 0.75), True)
    b.set("Base Color", b.mix((0.1, 0.08, 0.07), (0.035, 0.03, 0.028), crust))
    b.set("Roughness", 0.55)
    finish(b, hot, strength)
    return b.m


def sulphur_mat(name, seed):
    b = NB(name)
    P = b.coords(seed, 1.0)
    v = b.voronoi(P, 55)
    n = b.noise(P, 9, 4)
    c = b.mix(SUL_D, SUL_L, b.mr(v, 0.0, 0.55))
    c = b.mix(c, (0.12, 0.08, 0.015), b.mul(b.mr(n, 0.55, 0.72), 0.6))
    cav = b.inv(b.ao(0.04))
    c = b.mix(c, (0.05, 0.03, 0.005), b.mul(cav, 0.7, True))
    b.set("Base Color", c)
    b.set("Roughness", 0.62)
    b.set("Specular IOR Level", 0.55)
    b.set("Normal", b.bump(b.mr(v, 0.0, 0.5, 1.0, 0.0), 0.6, 0.01))
    finish(b, 0.0, 0.0)
    return b.m


def obsidian_mat(name, seed, tipglow=1.0):
    """Mandibles and horns: black volcanic glass with conchoidal ripples, a
    thin-film sheen on the edges only, a rocky crust toward the base (attr
    'crust'), hot tip (attr 'heat')."""
    b = NB(name)
    P = b.coords(seed, 1.0)
    crust, heat = b.attr("crust"), b.attr("heat")
    sc_ = vor(b, warp(b, P, 3.0, 0.3), 9.0, "F1").outputs["Distance"]
    g0 = PAL["glass"]
    c = b.mix(g0, tuple(min(1.0, x * 2.5) for x in g0), b.mr(sc_, 0.0, 0.8, 0.0, 0.8))
    edge, bv = b.bevel_edge(0.012)
    n1 = b.noise(P, 6.0, 4)
    grit = b.noise(P, 90.0, 3, 0.6)
    rock = b.ramp(b.add(b.mul(n1, 0.7), b.mul(grit, 0.3)), [(0.2, PAL["base"][0]), (0.55, PAL["base"][1]),
                                                            (0.85, PAL["base"][2])])
    cr = b.mul(crust, b.mr(b.noise(P, 4.0, 4), 0.3, 0.5), True)
    c = b.mix(c, rock, cr)
    cav = b.inv(b.ao(0.05))
    c = b.mix(c, (0.003, 0.003, 0.003), b.mul(cav, 0.8, True))
    ashm = b.mul(b.mul(b.mr(b.up(), 0.4, 0.9), b.mr(b.noise(P, 5.0), 0.5, 0.65)), cr, True)
    c = b.mix(c, ASH, b.mul(ashm, 0.7))
    hot = b.mul(b.math("POWER", heat, 1.5), tipglow)
    c = b.mix(c, (0.06, 0.05, 0.045), hot)
    b.set("Base Color", c)
    r = b.fmix(b.mr(b.noise(P, 12), 0.3, 0.7, 0.22, 0.42), 0.82, cr)
    b.set("Roughness", r)
    b.set("Specular IOR Level", 0.35)
    film(b, b.mul(b.mx(edge, 0.25), b.inv(cr)), P)
    # relief: conchoidal scallops (true displacement), chipped edges, crust
    chips = b.mul(edge, b.mr(b.noise(P, 18.0, 3), 0.45, 0.62), True)
    ridged = b.math("ABSOLUTE", b.sub(b.noise(P, 11.0, 5, 0.6), 0.5))
    hgt = b.add(b.mul(sc_, 0.007), b.mul(chips, -0.007))
    hgt = b.add(hgt, b.mul(cr, b.add(b.mul(ridged, -0.012), b.mul(grit, 0.004))))
    displace_out(b, hgt)
    finish(b, hot, 3.0)
    return b.m


def ivory_mat(name, seed):
    b = NB(name)
    P = b.coords(seed, 1.0)
    n = b.noise(P, 14, 4)
    c = b.mix((0.42, 0.36, 0.22), (0.66, 0.6, 0.42), n)
    cav = b.inv(b.ao(0.04))
    c = b.mix(c, (0.08, 0.05, 0.02), b.mul(cav, 0.9, True))
    b.set("Base Color", c)
    b.set("Roughness", 0.42)
    finish(b, 0.0, 0.0)
    return b.m


def eye_mat(name):
    b = NB(name)
    b.set("Base Color", (0.05, 0.04, 0.03))
    b.set("Roughness", 0.1)
    finish(b, 0.8, 2.0)
    return b.m


def mats():
    if MATS:
        return MATS
    MATS.update(
        shell=basalt("Basalt shell", 11),
        brow=basalt("Basalt brow", 12, ash=0.6, tone=1.08, cellf=1.8),
        column=basalt("Basalt columns", 13, ash=0.9, sulphur=0.0, crackglow=0.0, tone=1.12, glass=0.7, cells=0.0, strata=1.0),
        collar=basalt("Joint collar", 14, ash=0.4, sulphur=0.0, crackglow=0.3, tone=0.8, glass=0.0, heat_k=0.9, cells=1.0, cellf=4.0, disp=0.3),
        core=basalt("Underbody", 15, ash=0.2, sulphur=0.0, crackglow=0.0, deepglow=0.0, tone=0.6, glass=0.0, cells=0.0),
        magma=magma("Magma", 16),
        throat=magma("Vent throat", 17, strength=3.6),
        sulphur=sulphur_mat("Sulphur crust", 18),
        mandible=obsidian_mat("Mandible obsidian", 19),
        horn=obsidian_mat("Horn obsidian", 20, tipglow=0.0),
        tooth=ivory_mat("Teeth", 21),
        eye=eye_mat("Ember eyes"),
    )
    return MATS


# ── body ────────────────────────────────────────────────────────────────────
class Ring:
    """One armour ring from yf (front) to yb (rear): half width W, height H
    over zc. a0 = half-angle of the split at the top, A1 = how far the shell
    wraps down the side (radians from the top)."""

    def __init__(self, yf, yb, W, H, zc=0.17, a0=0.1, A1=1.3, D=0.3, tuck=0.16, rise=0.06, sweep=0.12, seed=1,
                 cell=1.75, front_droop=0.0, split_taper=0.0, dome=0.09):
        self.__dict__.update(locals())
        del self.__dict__["self"]
        self.r = random.Random(seed)
        r = self.r
        self.ph = [r.uniform(0, 6.28) for _ in range(8)]

    def m(self, u):
        return 1.0 - self.tuck * (1 - u) ** 2.2 + self.rise * u ** 1.5 - 0.035 * smoothstep(0.9, 1.0, u)

    def a_split(self, u):
        return self.a0 * (1 - self.split_taper * (1 - u) ** 1.5)

    def point(self, u, a, s):
        m = self.m(u)
        y = self.yf + (self.yb - self.yf) * u - self.sweep * (1 - math.cos(a))
        x = s * self.W * m * math.sin(a)
        z = self.zc + self.H * m * math.cos(a) - self.front_droop * (1 - u) ** 2
        return Vector((x, y, z))

    def a1(self, u, s):
        ph = self.ph
        bite = 0.05 * math.sin(7.1 * u + ph[0] + s) + 0.035 * math.sin(13.3 * u + ph[1] * s) + 0.03 * math.sin(33.0 * u + ph[2]) * max(0.0, math.sin(5.0 * u + ph[3]))
        return self.A1 - 0.3 * (1 - u) ** 3 - 0.22 * u ** 5 + bite

    def umax(self, v, s):
        ph = self.ph
        return 1.0 - 0.025 * (1 + math.sin(9.0 * v + ph[2] + s)) - 0.015 * (1 + math.sin(21.0 * v + ph[3] * s)) - 0.018 * max(0.0, math.sin(41.0 * v + ph[4]))

    def surf(self, u, w, s):
        """Point on the half-shell at u (front..rear), w (split..side edge),
        with the half's own dome (each half a rounded mass, not a flat slab)."""
        a_s = self.a_split(u)
        a = a_s + (self.a1(u, s) - a_s) * w
        p = self.point(u, a, s)
        lift = self.dome * math.sin(math.pi * min(1.0, w * 1.08)) ** 0.8 * math.sin(math.pi * min(1.0, max(0.0, u))) ** 0.5
        roll = -0.05 * smoothstep(0.82, 1.0, w)          # rolled-down side edge
        return p + Vector((s * 0.35 * lift, 0, lift + roll))

    def umin(self, v, s):
        ph = self.ph
        return 0.015 * (1 + math.sin(8.0 * v + ph[4] + s))


VL = 0.2   # share of the shell patch's v used by the fissure wall


def shell(ring, s, name, mat, parent, cellf=None, wall=True, thick=0.1):
    """A dorsal half-shell with its fissure wall, columnar joints displaced
    into the top."""
    seed = ring.seed * 31 + (1 if s > 0 else 2)
    cf = cellf or ring.cell

    def fn(u, v):
        uu = ring.umin(v, s) + (ring.umax(v, s) - ring.umin(v, s)) * u
        a_s = ring.a_split(uu)
        if wall and v < VL:
            t = v / VL                     # 0 floor .. 1 lip
            top = ring.point(uu, a_s, s)
            D = ring.D * (0.55 + 0.45 * math.sin(math.pi * min(1, max(0, uu))) ** 0.4)
            gb = 0.035 + 0.02 * math.sin(11 * uu + ring.ph[5])
            k = t ** 0.75
            x = s * (gb + (abs(top.x) - gb) * k)
            z = top.z - (1 - t) * D
            return Vector((x, top.y, z)), {"depth": (1 - t) ** 1.0, "lip": smoothstep(0.55, 1.0, t), "top": 0.0, "wall": 1.0}
        w = (v - VL) / (1 - VL) if wall else v
        p = ring.surf(uu, w, s)
        lipd = w * (ring.a1(uu, s) - a_s) * ring.W
        return p, {"lip": 1.0 - smoothstep(0.0, 0.09, lipd), "top": 1.0, "depth": 0.0, "wall": 0.0}

    def outward(p):
        return Vector((p.x * 0.3 + s * 0.2, 0, p.z - ring.zc + 0.3))

    def disp(p, n, at):
        e = at["edge"]
        rim = 1.0 - smoothstep(0.004, 0.045, e)
        if at["top"] > 0.5:
            # broad lumps only: joints, steps and grit are true displacement
            # in the material (adaptive subdivision)
            q = p + Vector((seed * 0.37, 0, 0))
            off = 0.026 * noise.noise(q * 1.5) + 0.01 * noise.noise(q * 4.0)
            if e < 0.11:
                chip = max(0.0, noise.noise(p * 8.0 + Vector((0, seed, 0))) - 0.05) + 0.6 * max(0.0, noise.noise(p * 19.0 + Vector((seed, 1, 0))) - 0.15)
                off -= 0.045 * (1 - e / 0.11) ** 1.5 * min(1.0, chip)
            return off, {"rim": rim}
        # fissure wall: rough strata
        off = 0.012 * noise.noise(p * 6.0 + Vector((seed, 0, 0))) + 0.006 * math.sin(p.z * 70 + 3 * noise.noise(p * 3))
        return off, {"rim": rim * 0.3}

    L = abs(ring.yf - ring.yb)
    nu = max(40, int(L / 0.011))
    nv = max(40, int(((ring.A1 - ring.a0) * ring.W + (ring.D if wall else 0)) / 0.011))
    return H.patch(name, nu, nv, fn, outward, disp, mat, parent, thick=thick, bevel=0.012)


def channel(ring, mat, parent, name="Molten channel"):
    pts = []
    for k in range(40):
        u = 0.02 + 0.96 * k / 39
        top = ring.point(u, ring.a_split(u), 1)
        D = ring.D * (0.55 + 0.45 * math.sin(math.pi * u) ** 0.4)
        pts.append(Vector((0.012 * math.sin(13 * u + ring.ph[6]), top.y, top.z - D - 0.01)))
    bm = bmesh.new()
    H.tube_bm(bm, pts, lambda t: 0.055, seg=12, flat=0.7)
    return H.bm_object(name, bm, mat, parent)


def lip_crust(ring, mat, parent, density=1.0, name="Sulphur crust"):
    """Sulphur nodules along both lips of the split and a little way in."""
    r = random.Random(ring.seed * 7 + 3)
    bm = bmesh.new()
    for s in (-1, 1):
        u = 0.03
        while u < 0.97:
            u += r.uniform(0.008, 0.02) / density
            if r.random() < 0.35 or noise.noise(Vector((u * 7.0, s * 3.0, ring.seed))) < 0.05:
                continue
            a = ring.a_split(u)
            p = ring.point(u, a, s)
            down = r.uniform(-0.02, 0.09)
            q = p + Vector((s * r.uniform(-0.02, 0.05), r.uniform(-0.01, 0.01), -down))
            sz = r.uniform(0.012, 0.03) * (1.2 if down < 0.02 else 0.8)
            rot = Matrix.Rotation(r.uniform(0, 6.28), 3, Vector((r.random(), r.random(), r.random())).normalized())
            H.ico(bm, q, (sz * r.uniform(1.0, 1.6), sz * r.uniform(1.0, 1.6), sz * r.uniform(0.6, 1.0)), 1, rot)
    o = H.bm_object(name, bm, mat, parent)
    return o


def flank_columns(ring, s, mat, parent, seed, rows=1, lean=0.55, name="Flank columns", w0=0.9, sparse=0.0):
    """A fringe of hexagonal basalt columns hanging down the flank from under
    the shell's side edge to the ground."""
    r = random.Random(seed)
    bm = bmesh.new()
    cells = []
    u = 0.04
    k = 0
    while u < 0.97:
        rad = r.uniform(0.07, 0.115)
        top = ring.surf(u, w0, s)
        top = Vector((top.x - s * 0.06, top.y, top.z - 0.05 - (0.08 if sparse else 0.0)))
        out = r.uniform(-0.01, 0.04)
        L_ = lean + r.uniform(-0.12, 0.14)
        d = Vector((s * math.sin(L_), r.uniform(-0.08, 0.08), -math.cos(L_)))
        zb = r.uniform(0.0, 0.08) + (0.09 if r.random() < 0.25 else 0.0)
        length = max(0.08, (top.z - zb) / math.cos(L_))
        a = top + Vector((s * out, 0, 0))
        b = a + d * length
        if not (sparse and r.random() < sparse):
            vs = H.prism(bm, a, b, rad, rad * r.uniform(0.85, 1.0), r.choice((5, 6, 6, 6, 7)), rot=r.uniform(0, 1.0), jitter=0.1,
                         rng=r, cap_chip=0.07)
            cells.append((len(vs), r.random()))
        step = 2 * rad * r.uniform(0.85, 1.0) / max(0.5, abs(ring.yf - ring.yb))
        u += step
        k += 1

    def attrs(me):
        vals = []
        for n_, h in cells:
            vals += [h] * n_
        vals = vals[:len(me.vertices)] + [0.5] * (len(me.vertices) - len(vals))
        return {"cell": vals}
    o = H.bm_object(name, bm, mat, parent, smooth=False, attrs=attrs)
    bv = o.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.008
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bv.angle_limit = math.radians(30)
    return o


def collar(yf, yb, rx, rz, zc, mat, parent, seed, bands=2, name="Joint collar"):
    """The ribbed collar a segment tucks under the one ahead: bands with
    glowing folds between them."""
    def fn(u, v):
        y = yf + (yb - yf) * u
        a = (v * 2 - 1) * math.pi
        g = 0.0
        for kb in range(1, bands + 1):
            g = max(g, math.exp(-((u - kb / (bands + 1)) / 0.07) ** 2))
        k = (0.8 + 0.2 * u) * (1 - 0.1 * g) * (0.3 + 0.7 * math.sqrt(min(1.0, u / 0.25)))
        x = rx * k * math.sin(a)
        z = zc + rz * k * math.cos(a)
        return Vector((x, y, max(z, -0.05))), {"heat": g ** 2 * 0.8, "groove": g}

    def outward(p):
        return Vector((p.x, 0, p.z - zc))

    def disp(p, n, at):
        return -0.03 * at["groove"] + 0.008 * noise.noise(p * 5), {}
    nu = max(30, int(abs(yf - yb) / 0.011))
    nv = int(3.7 * max(rx, rz) / 0.012)
    o = H.patch(name, nu, nv, fn, outward, disp, mat, parent, thick=0.0, bevel=0.0)
    bm = bmesh.new()
    H.ellipsoid(bm, (0, yf - 0.03, zc), (rx * 0.3, 0.08, rz * 0.3), (16, 8))
    H.bm_object(name + " cap", bm, mat, parent)
    return o


def core(parent, mat, yc=0.0, ly=0.88, w=0.72, h=0.5, zc=0.25, name="Underbody"):
    bm = bmesh.new()
    H.ellipsoid(bm, (0, yc, zc), (w, ly, h), (48, 24))
    o = H.bm_object(name, bm, mat, parent)
    H.displace_mod(o, 0.25, 0.06, depth=3)
    H.displace_mod(o, 0.06, 0.015)
    return o


def vent(ring, u, w, s, M, parent, seed, size=1.0):
    """A small crater of short columns around a glowing throat, sulphur at
    its foot."""
    r = random.Random(seed)
    base = ring.surf(u, w, s)
    nrm = (ring.surf(u, w + 0.03, s) - ring.surf(u, w - 0.03, s)).cross(
        ring.surf(min(1, u + 0.02), w, s) - ring.surf(max(0, u - 0.02), w, s)).normalized()
    if nrm.z < 0:
        nrm = -nrm
    nrm = (nrm + Vector((0, 0, 1))).normalized()
    t1 = nrm.cross(Vector((0, 1, 0))).normalized()
    t2 = nrm.cross(t1).normalized()
    bm = bmesh.new()
    n = 8
    for k in range(n):
        th = 2 * math.pi * k / n + r.uniform(-0.15, 0.15)
        rr = 0.1 * size
        a_ = base + (t1 * math.cos(th) + t2 * math.sin(th)) * rr - nrm * 0.06
        d = (nrm * 1.0 + (t1 * math.cos(th) + t2 * math.sin(th)) * 0.35).normalized()
        H.prism(bm, a_, a_ + d * r.uniform(0.14, 0.24) * size, 0.055 * size, 0.05 * size, 6, rot=r.uniform(0, 1), jitter=0.08,
                rng=r, cap_chip=0.03)
    o = H.bm_object("Vent columns", bm, M["column"], parent, smooth=False)
    bv = o.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.006
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bm = bmesh.new()
    H.ellipsoid(bm, base - nrm * 0.0, (0.075 * size, 0.075 * size, 0.035 * size), (16, 8))
    H.bm_object("Vent throat", bm, M["throat"], parent)
    bm = bmesh.new()
    for k in range(14):
        th = r.uniform(0, 6.28)
        q = base + (t1 * math.cos(th) + t2 * math.sin(th)) * r.uniform(0.17, 0.26) * size
        sz = r.uniform(0.015, 0.03) * size
        H.ico(bm, q, (sz * 1.4, sz * 1.4, sz * 0.8), 1)
    H.bm_object("Vent sulphur", bm, M["sulphur"], parent)
    return base


def crest(ring, u0, u1, w, s, mat, parent, seed, n=5):
    r = random.Random(seed)
    bm = bmesh.new()
    for k in range(n):
        u = u0 + (u1 - u0) * (k + r.uniform(-0.2, 0.2)) / max(1, n - 1)
        p = ring.surf(u, w + r.uniform(-0.1, 0.1), s) - Vector((0, 0, 0.08))
        d = Vector((s * r.uniform(0.15, 0.35), r.uniform(-0.25, 0.05), 1.0)).normalized()
        h = r.uniform(0.28, 0.5) * (1 - 0.35 * abs(k - n / 2) / n)
        H.prism(bm, p, p + d * h, 0.085, 0.075, 6, rot=r.uniform(0, 1), jitter=0.07, rng=r, cap_chip=0.06)
    o = H.bm_object("Column crest", bm, mat, parent, smooth=False)
    bv = o.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.008
    bv.segments = 2
    bv.limit_method = "ANGLE"
    return o


def ring_set(ring, parent, M, tag="", columns=True, crust=True, chan=True, col_seed=0):
    for s in (-1, 1):
        shell(ring, s, "Dorsal shell %s%s" % ("L" if s < 0 else "R", tag), M["shell"], parent)
        if columns:
            flank_columns(ring, s, M["column"], parent, ring.seed * 13 + s + col_seed, name="Flank columns %s%s" % ("L" if s < 0 else "R", tag))
            flank_columns(ring, s, M["column"], parent, ring.seed * 17 + s + col_seed, lean=0.75, w0=0.97, sparse=0.45,
                          name="Flank columns outer %s%s" % ("L" if s < 0 else "R", tag))
    if chan:
        channel(ring, M["magma"], parent, "Molten channel" + tag)
    if crust:
        lip_crust(ring, M["sulphur"], parent, name="Sulphur crust" + tag)


BODY_RING = dict(yf=0.78, yb=-1.02, W=0.98, H=0.72, zc=0.13, a0=0.13, A1=1.45, D=0.4, dome=0.13, cell=1.35)


def body_a(parent):
    M = mats()
    core(parent, M["core"])
    collar(1.0, 0.5, 0.6, 0.42, 0.16, M["collar"], parent, 101)
    ring = Ring(seed=111, **BODY_RING)
    ring_set(ring, parent, M)
    vent(ring, 0.62, 0.45, 1, M, parent, 112, size=1.0)


def body_b(parent):
    M = mats()
    core(parent, M["core"])
    collar(1.0, 0.5, 0.6, 0.42, 0.16, M["collar"], parent, 201)
    ring = Ring(seed=211, **dict(BODY_RING, H=0.62, W=1.02))
    ring_set(ring, parent, M)
    crest(ring, 0.25, 0.75, 0.35, -1, M["column"], parent, 212, n=5)
    vent(ring, 0.5, 0.5, 1, M, parent, 213, size=0.75)


def tail(parent):
    M = mats()
    core(parent, M["core"], yc=0.1, ly=0.95, w=0.68, h=0.42, zc=0.24)
    collar(1.12, 0.62, 0.66, 0.44, 0.19, M["collar"], parent, 401)
    r1 = Ring(yf=0.8, yb=-0.2, W=0.88, H=0.54, zc=0.16, a0=0.09, A1=1.3, D=0.26, seed=411, cell=3.4)
    ring_set(r1, parent, M, " front")
    r2 = Ring(yf=-0.08, yb=-0.85, W=0.7, H=0.44, zc=0.15, a0=0.08, A1=1.3, D=0.2, seed=412, cell=3.8, tuck=0.2)
    ring_set(r2, parent, M, " rear")
    # club: a bundle of basalt columns pointing back, glowing gaps between
    r = random.Random(413)
    bm = bmesh.new()
    base = Vector((0, -0.75, 0.3))
    for k in range(9):
        th = 2 * math.pi * k / 9 + r.uniform(-0.2, 0.2)
        spread = r.uniform(0.25, 0.55)
        d = Vector((math.sin(th) * spread, -1.0, 0.15 + math.cos(th) * spread * 0.7)).normalized()
        a = base + Vector((math.sin(th) * 0.12, 0.1, math.cos(th) * 0.08))
        H.prism(bm, a, a + d * r.uniform(0.38, 0.62), 0.1, 0.075, 6, rot=r.uniform(0, 1), jitter=0.06, rng=r, cap_chip=0.06)
    H.prism(bm, base, base + Vector((0, -0.75, 0.05)), 0.12, 0.09, 6, rot=0.3, jitter=0.05, rng=r, cap_chip=0.05)
    o = H.bm_object("Tail club", bm, M["column"], parent, smooth=False)
    bv = o.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.008
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bm = bmesh.new()
    H.ellipsoid(bm, base + Vector((0, -0.15, 0.02)), (0.2, 0.25, 0.16), (16, 10))
    H.bm_object("Tail club core", bm, M["throat"], parent)


# ── head ────────────────────────────────────────────────────────────────────
def blade_sweep(bm, pts, rad, s, flat=0.42, seg=16):
    """A blade along pts: lens section, thick rounded outer edge (side s),
    thin sharp inner edge."""
    n = len(pts)
    rings = []
    lay = bm.verts.layers.float.get("crust") or bm.verts.layers.float.new("crust")
    for i, p in enumerate(pts):
        t = i / (n - 1)
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(Vector((0, 0, 1))).normalized() * (-s)      # points outward
        upv = side.cross(d).normalized() * (-s)
        if upv.z < 0:
            upv = -upv
        r = rad(t)
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ca, sa = math.cos(a), math.sin(a)
            th = 0.3 + 0.7 * (1 + ca) / 2                          # outer thick, inner thin
            v_ = bm.verts.new(p + side * (ca * r) + upv * (sa * r * flat * th))
            v_[lay] = 0.45 * smoothstep(0.2, 0.9, ca) * (1.0 - smoothstep(0.55, 0.8, t))   # rock rind on the outer back; glass elsewhere
            ring.append(v_)
        rings.append(ring)
    for i in range(n - 1):
        for k in range(seg):
            kk = (k + 1) % seg
            bm.faces.new((rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    tip = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * rad(1.0) * 0.8)
    for k in range(seg):
        bm.faces.new((rings[-1][k], rings[-1][(k + 1) % seg], tip))


def mandible(s, pivot, M):
    """A sickle mandible from its pivot: a lens-section blade sweeping forward
    and hooking in, thick outer edge, sharp serrated inner edge, an armoured
    basalt knuckle at the base."""
    ctrl = [(0, 0, 0), (s * 0.22, 0.3, 0.04), (s * 0.3, 0.68, 0.06), (s * 0.22, 1.02, 0.06), (s * 0.02, 1.26, 0.04),
            (-s * 0.17, 1.35, 0.02)]
    pts = H.catmull(ctrl, 10)
    n = len(pts)
    bm = bmesh.new()
    rad = lambda t: 0.17 * (1 - t) ** 0.8 + 0.012
    blade_sweep(bm, pts, rad, s)
    r = random.Random(64 + s)
    for k in range(7):
        i = 12 + k * 5
        if i >= n - 4:
            break
        p = pts[i]
        td = (pts[i + 1] - pts[i - 1]).normalized()
        inward = td.cross(Vector((0, 0, 1))).normalized() * s
        w = rad(i / n)
        base = p + inward * w * 0.75
        tl = (0.16 - 0.014 * k) * r.uniform(0.85, 1.15)
        tipp = base + (inward - td * 0.55).normalized() * tl
        H.tube_bm(bm, [base - inward * w * 0.3, base, (base + tipp) / 2, tipp], lambda t, w=w: (w * 0.5) * (1 - t) ** 1.2 + 0.004,
                  seg=6, flat=0.45)
    H.ellipsoid(bm, (s * 0.03, 0.05, 0.03), (0.21, 0.25, 0.16), (18, 10))
    me = bpy.data.meshes.new("Mandible")
    bm.to_mesh(me)
    bm.free()
    tip = pts[-1]
    ca = me.attributes.get("crust")
    crust = [d.value for d in ca.data] if ca else [0.0] * len(me.vertices)
    heat = []
    for k, v in enumerate(me.vertices):
        crust[k] = max(crust[k], 1.0 - smoothstep(0.22, 0.4, v.co.length))
        heat.append(1.0 - smoothstep(0.0, 0.26, (v.co - tip).length))
    H.set_attrs(me, {"crust": crust, "heat": heat})
    me.shade_smooth()
    o = H.link(bpy.data.objects.new("Mandible " + ("R" if s > 0 else "L"), me), M["mandible"], pivot)
    sub = o.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return o


def head(parent, pivots):
    M = mats()
    core(parent, M["core"], yc=0.35, ly=1.0, w=0.86, h=0.44, zc=0.26, name="Skull")
    # crown ring behind the brow (joins the body chain)
    crown = Ring(yf=0.05, yb=-1.08, W=1.0, H=0.66, zc=0.15, a0=0.1, A1=1.45, D=0.3, seed=511, tuck=0.06, dome=0.12)
    ring_set(crown, parent, M, " crown")
    # brow shield: a low wedge, two halves, the split pinching out toward
    # the snout, the front edge drooping over eyes and maw
    brow = Ring(yf=1.32, yb=-0.12, W=1.16, H=0.46, zc=0.2, a0=0.075, A1=1.36, D=0.2, seed=521, tuck=0.0,
                rise=0.18, sweep=0.22, front_droop=0.3, split_taper=0.85, dome=0.12)
    for s in (-1, 1):
        shell(brow, s, "Brow shield " + ("L" if s < 0 else "R"), M["brow"], parent, thick=0.13)
        flank_columns(brow, s, M["column"], parent, 530 + s, lean=0.5, name="Cheek columns " + ("L" if s < 0 else "R"))
    channel(brow, M["magma"], parent, "Brow fissure")
    lip_crust(brow, M["sulphur"], parent, 0.7, name="Brow sulphur")
    # horns: chunky back-swept columns at the brow's rear corners
    r = random.Random(540)
    bm = bmesh.new()
    for s in (-1, 1):
        a = brow.surf(0.8, 0.62, s) - Vector((0, 0, 0.08))
        H.prism(bm, a, a + Vector((s * 0.2, -0.36, 0.3)), 0.12, 0.05, 6, rot=0.2, jitter=0.08, rng=r, cap_chip=0.04)
        a2 = brow.surf(0.62, 0.86, s) - Vector((0, 0, 0.06))
        H.prism(bm, a2, a2 + Vector((s * 0.26, -0.18, 0.18)), 0.09, 0.045, 6, rot=0.5, jitter=0.08, rng=r, cap_chip=0.04)
    o = H.bm_object("Horns", bm, M["column"], parent, smooth=False)
    bv = o.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.008
    bv.segments = 2
    bv.limit_method = "ANGLE"
    # ember eyes set into the brow's front slope, in obsidian sockets
    bm_e, bm_s = bmesh.new(), bmesh.new()
    for s in (-1, 1):
        for (eu, ew, rr) in ((0.1, 0.36, 0.05), (0.15, 0.6, 0.042), (0.24, 0.8, 0.034)):
            c = brow.surf(eu, ew, s) - Vector((0, 0, 0.01))
            H.ellipsoid(bm_s, c, (rr * 1.6, rr * 1.5, rr * 0.9), (16, 8))
            H.ellipsoid(bm_e, c + Vector((0, 0.01, 0.028)), (rr, rr, rr * 0.7), (16, 8))
    H.bm_object("Eye sockets", bm_s, M["horn"], parent)
    H.bm_object("Ember eyes", bm_e, M["eye"], parent)
    # maw under the snout: a glowing throat ringed with teeth, a lower lip
    bm = bmesh.new()
    H.ellipsoid(bm, (0, 1.3, 0.17), (0.34, 0.18, 0.12), (20, 10))
    H.bm_object("Maw", bm, M["throat"], parent)
    bm = bmesh.new()
    H.ellipsoid(bm, (0, 1.24, 0.05), (0.42, 0.22, 0.08), (24, 10))
    o = H.bm_object("Lower lip", bm, M["core"], parent)
    bm = bmesh.new()
    for k in range(9):
        a = math.pi * (0.1 + 0.8 * k / 8)
        b0 = Vector((0.34 * math.cos(a), 1.3 + 0.1 * math.sin(a), 0.27))
        pts = [b0, b0 + Vector((-0.04 * math.cos(a), 0.05, -0.07)), b0 + Vector((-0.06 * math.cos(a), 0.08, -0.14))]
        H.tube_bm(bm, pts, lambda t: 0.03 * (1 - t) + 0.003, seg=8)
    for k in range(7):
        a = math.pi * (0.15 + 0.7 * k / 6)
        b0 = Vector((0.28 * math.cos(a), 1.3 - 0.04 * math.sin(a), 0.08))
        pts = [b0, b0 + Vector((-0.03 * math.cos(a), 0.05, 0.06)), b0 + Vector((-0.04 * math.cos(a), 0.07, 0.12))]
        H.tube_bm(bm, pts, lambda t: 0.026 * (1 - t) + 0.003, seg=8)
    H.bm_object("Teeth", bm, M["tooth"], parent)
    for s in (1, -1):
        pv = pivots[s]
        pv.location = Vector((s * 0.42, 1.2, 0.17))
        mandible(s, pv, M)


# ── assembly, ghosts, passes ────────────────────────────────────────────────
PARTS = {"head": head, "body_a": body_a, "body_b": body_b, "tail": tail}
FRAMES = {
    # raw camera frame in screen tiles (post crops tight); cu: frame centre
    # above the ground origin on screen; sw, sh, sx: shadow frame, shifted east
    "head":   dict(w=5.0, h=4.4, cu=0.3, sw=6.0, sh=4.0, sx=0.6),
    "body_a": dict(w=3.8, h=3.4, cu=0.3, sw=4.8, sh=3.0, sx=0.5),
    "body_b": dict(w=3.8, h=3.6, cu=0.4, sw=4.8, sh=3.0, sx=0.5),
    "tail":   dict(w=3.8, h=3.4, cu=0.3, sw=4.8, sh=3.0, sx=0.5),
}
GHOSTS = {"head": [-2.5], "body_a": [1.62, -1.62], "body_b": [1.62, -1.62], "tail": [1.55]}


def build_part(name, root):
    pivots = {}
    if name == "head":
        for s in (1, -1):
            pv = bpy.data.objects.new("Mandible pivot " + ("R" if s > 0 else "L"), None)
            bpy.context.scene.collection.objects.link(pv)
            pv.parent = root
            pivots[s] = pv
        head(root, pivots)
        for o in list(bpy.context.scene.objects):
            if o.parent is root:
                o.location.y += HEAD_SHIFT
    else:
        PARTS[name](root)
    adaptive(root)
    return pivots


def adaptive(root, px=1.0):
    """True displacement: a simple (non-smoothing) adaptive subdivision last
    in every mesh's stack, diced to about px raw pixels."""
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.name == "Ground":
            continue
        if any(m.type == "SUBSURF" and m.use_adaptive_subdivision for m in o.modifiers):
            continue
        m = o.modifiers.new("Adaptive subdivision", "SUBSURF")
        m.subdivision_type = "SIMPLE"
        m.levels = 0
        m.render_levels = 1
        m.use_adaptive_subdivision = True
        m.adaptive_pixel_size = px


def ghosts(name, root):
    """Camera-invisible neighbour segments: they cast their shadows and
    occlusion onto this segment (the rear lip of the one ahead over the
    collar, etc.), as in the game where the segments touch."""
    groot = bpy.data.objects.new("ghost source", None)
    bpy.context.scene.collection.objects.link(groot)
    body_a(groot)
    out = []
    for gy in GHOSTS[name]:
        g = bpy.data.objects.new("ghost %.2f" % gy, None)
        bpy.context.scene.collection.objects.link(g)
        g.parent = root
        g.location = (0, gy, 0)
        for o in [c for c in bpy.context.scene.objects if c.parent is groot]:
            o2 = o.copy()
            bpy.context.scene.collection.objects.link(o2)
            o2.parent = g
            o2.visible_camera = False
            out.append(o2)
    for o in [c for c in bpy.context.scene.objects if c.parent is groot]:
        bpy.data.objects.remove(o)
    bpy.data.objects.remove(groot)
    return out


def key_frames(sc, root, pivots, poses, dirset):
    frames = []
    for mi, ang in enumerate(poses):
        for d in dirset:
            f = mi * DIRS + d + 1
            root.rotation_euler = (0, 0, -2 * math.pi * d / DIRS)
            root.keyframe_insert("rotation_euler", frame=f)
            for s, pv in pivots.items():
                pv.rotation_euler = (0, 0, -s * math.radians(ang))
                pv.keyframe_insert("rotation_euler", frame=f)
            frames.append(f)
    for o in [root] + list(pivots.values()):
        ad = o.animation_data
        if ad and ad.action:
            curves = []
            try:
                curves = list(ad.action.fcurves)
            except AttributeError:
                for layer in ad.action.layers:
                    for strip in layer.strips:
                        for cb in strip.channelbags:
                            curves += list(cb.fcurves)
            for fc in curves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
    return frames


def set_glow(on):
    for m in bpy.data.materials:
        if m.node_tree:
            n = m.node_tree.nodes.get("glow_switch")
            if n:
                n.outputs[0].default_value = 1.0 if on else 0.0


def render_frames(sc, frames, pattern):
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = pattern % f
        bpy.ops.render.render(write_still=True)


def render_part(name, job):
    sc = H.setup_scene(SAMPLES)
    MATS.clear()
    root = bpy.data.objects.new("Wyrm " + name, None)
    sc.collection.objects.link(root)
    pivots = build_part(name, root)
    gh = ghosts(name, root)
    poses = MANDIBLE_POSES if name == "head" else [0]
    frames = key_frames(sc, root, pivots, poses, DIRSET)
    fr = FRAMES[name]
    d = os.path.join(OUT, name)
    os.makedirs(d, exist_ok=True)
    ground = H.STATE["ground"]
    # colour: ground is a holdout (hides below z=0) but still bounces light
    ground.is_holdout = True
    ground.visible_shadow = False
    H.pass_lights("colour")
    co = H.camera(sc, fr["w"], fr["h"], fr["cu"], PXR)
    render_frames(sc, frames, os.path.join(d, "c_%04d.png"))
    for g in gh:
        g.hide_render = True
    if job == "sheets":
        # glow: emission only, everything else black (occluding)
        set_glow(True)
        H.pass_lights("glow")
        sc.cycles.samples = max(24, SAMPLES // 3)
        render_frames(sc, frames, os.path.join(d, "g_%04d.png"))
        set_glow(False)
    if True:
        # shadow: key sun only, creature invisible to the camera, catcher on
        bpy.data.objects.remove(co)
        H.pass_lights("shadow")
        ground.is_holdout = False
        ground.visible_shadow = True
        ground.is_shadow_catcher = True
        for o in sc.objects:
            if o.type in ("MESH",) and o is not ground:
                o.visible_camera = False
        H.camera(sc, fr["sw"], fr["sh"], 0.0, SPXR, east=fr["sx"])
        render_frames(sc, [f for f in frames if f <= DIRS and (f - 1) % 2 == 0], os.path.join(d, "s_%04d.png"))
    meta = dict(fr, dirs=DIRS, poses=len(poses), px=PXR, spx=SPXR, dirset=DIRSET)
    json.dump(meta, open(os.path.join(OUT, name + ".json"), "w"))
    print("RENDERED", name, meta)



# ── review: the chain the game would draw, calm and hunting ─────────────────
def taper(k, n):
    t = (k - 1) / max(1, n - 1)
    return 1.0 - 0.28 * t * t


def chain_spec(intensity=2):
    """As scripts/creatures/wyrm.lua SPEC.segments: (part, gap, scale)."""
    n = 4 + 2 * intensity
    out = [("head", 0.0, 1.2)]
    for k in range(1, n + 1):
        ty = "body_b" if k % 3 == 2 else "body_a"
        out.append((ty, 2.5 if k == 1 else 1.62 * taper(k, n + 1), taper(k, n + 1)))
    out.append(("tail", 1.45 * taper(n + 1, n + 1), taper(n + 1, n + 1)))
    return out


def copy_tree(src, dst_parent, coll):
    """Linked copy (shared meshes) of src's children under dst_parent."""
    for c in [o for o in bpy.data.objects if o.parent is src]:
        c2 = c.copy()
        coll.objects.link(c2)
        c2.parent = dst_parent
        c2.matrix_parent_inverse = c.matrix_parent_inverse.copy()
        copy_tree(c, c2, coll)


def all_children(o):
    out = []
    for c in [x for x in bpy.data.objects if x.parent is o]:
        out.append(c)
        out += all_children(c)
    return out


def path_point(s_):
    """A gentle S-curve heading east (x), the head at s=0, the body behind."""
    w = 0.9 * math.sin(s_ * 0.32)
    return Vector((-s_ * 0.8 + w * 0.6, -s_ * 0.6 - w * 0.8))


def arch_height(s_, L):
    """Height of a segment at distance s_ behind the head along a body of
    length L: the tail just out of the ground, a hump, the head lower."""
    t = s_ / L
    return 0.85 * math.sin(math.pi * min(1.0, t * 1.05)) ** 1.2 + 0.2 * (1 - t) ** 3


def build_chain(sc, name, mood, origin, sources, pivots_src):
    coll = bpy.data.collections.new(name)
    sc.collection.children.link(coll)
    spec = chain_spec()
    acc, offs = 0.0, []
    for part, gap, scale in spec:
        acc += gap
        offs.append(acc)
    L = offs[-1]
    roots = []
    for (part, gap, scale), s_ in zip(spec, offs):
        p = path_point(s_)
        p2 = path_point(s_ + 0.3)
        heading = math.atan2(-(p.x - p2.x), (p.y - p2.y))       # rotation about z, 0 = facing +y
        r = bpy.data.objects.new("%s %s" % (name, part.replace("_", " ")), None)
        coll.objects.link(r)
        r.location = Vector((origin.x + p.x, origin.y + p.y, arch_height(s_, L)))
        r.rotation_euler = (0, 0, heading)
        r.scale = (scale, scale, scale)
        copy_tree(sources[part], r, coll)
        r["mood"] = mood
        for c in all_children(r):
            c["mood"] = mood
        roots.append(r)
    return roots


def review_job():
    import subprocess
    sc = H.setup_scene(SAMPLES)
    MATS.clear()
    sources, pivots = {}, {}
    for part in PARTS:
        root = bpy.data.objects.new("Part " + part.replace("_", " "), None)
        sc.collection.objects.link(root)
        pv = build_part(part, root)
        if part == "head":
            for s, o in pv.items():
                o.rotation_euler = (0, 0, -s * math.radians(MANDIBLE_POSES[0]))
        sources[part] = root
    calm = build_chain(sc, "Wyrm calm", 1, Vector((-3.0, 3.0)), sources, pivots)
    mad = build_chain(sc, "Wyrm hunting", 2, Vector((6.0, 3.0)), sources, pivots)
    # open the hunting head's mandibles (bite pose)
    for c in all_children(mad[0]):
        if c.name.startswith("Mandible pivot"):
            s = 1 if c.name.rstrip(".0123456789").endswith("R") else -1
            c.rotation_euler = (0, 0, -s * math.radians(MANDIBLE_POSES[1]))
    for root in sources.values():
        for c in all_children(root):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(root)
    ground = H.STATE["ground"]
    gm = ground.data.materials[0]
    # cameras: the Factorio camera over both chains, an orbit close-up
    fac = H.camera(sc, 25.0, 9.0, -0.6, 128, east=-3.5)
    fac.location.y -= 0.0
    persp = bpy.data.cameras.new("Orbit camera")
    persp.lens = 55
    po = bpy.data.objects.new("Orbit camera", persp)
    sc.collection.objects.link(po)
    head_loc = calm[0].location
    fwd = Vector((0.8, 0.6, 0.0))
    perp = Vector((0.6, -0.8, 0.0))
    po.location = head_loc + perp * 4.6 + fwd * 2.2 + Vector((0, 0, 3.0))
    d = (head_loc - fwd * 2.2 + Vector((0, 0, 0.2)) - po.location)
    po.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    os.makedirs(OUT, exist_ok=True)
    # renders: Factorio camera, ground as shadow catcher (composited on the
    # Vulcanus floor later), then the close-up on the plain ground
    ground.is_shadow_catcher = True
    sc.camera = fac
    mode = os.environ.get("WYRM_REVIEW_RENDER", "all")      # all | closeup | none
    do_render = mode == "all"
    sc.render.filepath = os.path.join(OUT, "chain_factorio.png")
    if do_render:
        bpy.ops.render.render(write_still=True)
    # per-mood frames, one chain hidden at a time
    for name, show, hide, ex in (("calm", calm, mad, -8.2), ("mad", mad, calm, 0.8)):
        for r in hide:
            for c in [r] + all_children(r):
                c.hide_render = True
        cam2 = H.camera(sc, 15.5, 8.4, -0.6, 128, east=ex, name="Factorio camera " + name)
        sc.render.filepath = os.path.join(OUT, "chain_%s.png" % name)
        if do_render:
            bpy.ops.render.render(write_still=True)
        for r in hide:
            for c in [r] + all_children(r):
                c.hide_render = False
        bpy.data.objects.remove(cam2)
    ground.is_shadow_catcher = False
    sc.camera = po
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    for r in mad:
        for c in [r] + all_children(r):
            c.hide_render = True
    sc.render.filepath = os.path.join(OUT, "closeup_calm.png")
    if mode in ("all", "closeup"):
        bpy.ops.render.render(write_still=True)
    for r in mad:
        for c in [r] + all_children(r):
            c.hide_render = False
    # the review file: opens in Material Preview through the Factorio
    # camera; Rendered (Z) or F12 shows the true displacement
    sc.camera = fac
    sc.render.resolution_x, sc.render.resolution_y = int(25.0 * 64), int(9.0 * 64)
    sc.render.resolution_percentage = 100
    sc.cycles.samples = 64
    sc.cycles.preview_samples = 64
    sc.cycles.use_preview_denoising = True
    for scr in bpy.data.screens:
        for area in scr.areas:
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "MATERIAL"
                    sp.shading.use_scene_lights = True        # the vanilla-matched sun, not a studio HDRI
                    sp.shading.use_scene_world = True
                    sp.shading.use_scene_lights_render = True
                    sp.shading.use_scene_world_render = True
                    sp.camera = fac
                    if sp.region_3d:
                        sp.region_3d.view_perspective = "CAMERA"
    t = bpy.data.texts.new("HOW TO VIEW")
    t.write("""Magma Wyrm HD review file.

It opens in Material Preview (EEVEE, bump only), looking through the
'Factorio camera' (orthographic, 45 deg, the game's view; sun from the west at
44 deg like vanilla).

To see the real surface (true displacement via adaptive subdivision):
  hover the 3D view, press Z, choose Rendered   (Cycles, 64 samples, denoised)
  or press F12 for a full render.

Collections: 'Wyrm calm' (veins dim amber) and 'Wyrm hunting' (deep lava red,
mandibles open). Each object has a custom property 'mood' (1 calm, 2 hunting);
the sprites themselves are rendered neutral (mood 0) and the game tints the
glow layer.
Cameras: 'Factorio camera' (active), 'Orbit camera' (three-quarter close-up):
Numpad 0 = active camera; select 'Orbit camera' and Ctrl+Numpad 0 to switch.
Segments sit at different heights (the arch) with level bodies, exactly as the
game can draw them.
Source: dev/blender/hd/wyrm/wyrm_hd.py in the mod repo.
""")
    blend = os.environ.get("WYRM_BLEND")
    if blend:
        for a in bpy.data.objects:
            a.select_set(False)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    print("REVIEW DONE")


def palette_job():
    """One calm chain, rendered at the Factorio camera at 128 px per tile in
    three moods: neutral (mood 0 = the game's colour layer, for measuring),
    calm and hunting (mandibles open)."""
    sc = H.setup_scene(SAMPLES)
    MATS.clear()
    sources = {}
    for part in PARTS:
        root = bpy.data.objects.new("Part " + part.replace("_", " "), None)
        sc.collection.objects.link(root)
        pv = build_part(part, root)
        if part == "head":
            for s_, o in pv.items():
                o.rotation_euler = (0, 0, -s_ * math.radians(MANDIBLE_POSES[0]))
        sources[part] = root
    chain = build_chain(sc, "Wyrm", 1, Vector((0.0, 0.0)), sources, {})
    for root in sources.values():
        for c in all_children(root):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(root)
    H.STATE["ground"].is_shadow_catcher = True
    H.camera(sc, 15.5, 8.4, -0.6, 128, east=-5.2)
    objs = [o for r in chain for o in [r] + all_children(r)]
    pivs = [o for o in objs if o.name.startswith("Mandible pivot")]
    os.makedirs(OUT, exist_ok=True)
    for mood, name in ((0, "neutral"), (1, "calm"), (2, "mad")):
        for o in objs:
            o["mood"] = mood
            o.update_tag()
        for pv in pivs:
            sgn = 1 if pv.name.split(".")[0].endswith("R") else -1
            pv.rotation_euler = (0, 0, -sgn * math.radians(MANDIBLE_POSES[1 if mood == 2 else 0]))
        sc.render.filepath = os.path.join(OUT, "chain_%s.png" % name)
        bpy.ops.render.render(write_still=True)
    print("PALETTE DONE")


def lip_job():
    """The rubble rim at the wyrm's holes: broken basalt blocks and column
    stubs heaped around a pit 2.7 tiles across. Two sprites at the game
    camera: front (the southern half, drawn over the sinking body) and back
    (the northern half, the pit and every block's ground shadow, drawn under
    it). Raw at PXR px per tile; centre of the hole at the ground origin."""
    sc = H.setup_scene(SAMPLES)
    MATS.clear()
    M = mats()
    rubble = basalt("Rubble", 31, ash=1.2, sulphur=0.0, crackglow=0.5, tone=1.05, cells=1.0, cellf=3.2, glass=0.8)
    r = random.Random(77)
    front, back = [], []
    R0, R1 = 1.35, 2.35
    # the berm: broken crust heaped around the hole, highest near the rim
    def berm_h(rr, th):
        t = (rr - R0) / (R1 - R0)
        base = 0.55 * math.sin(math.pi * min(1.0, max(0.0, t * 0.9 + 0.1))) ** 0.8 * (1 - 0.6 * t)
        return base * (0.8 + 0.35 * noise.noise(Vector((math.cos(th) * 2.0, math.sin(th) * 2.0, 0.3))))
    for half, lst in ((0, back), (1, front)):
        def fn(u, v, half=half):
            th = math.pi * (half + u)
            rr = R0 - 0.12 + (R1 + 0.1 - R0) * v
            z = berm_h(rr, th) if 0.0 < v < 1.0 else -0.02
            return Vector((math.cos(th) * rr, math.sin(th) * rr, z)), {"top": 1.0}
        def outward(p):
            return Vector((0, 0, 1))
        def disp(p, n, at):
            return 0.03 * noise.noise(p * 3.0) + 0.012 * noise.noise(p * 9.0), {}
        lst.append(H.patch("Berm %s" % ("front" if half else "back"), 180, 40, fn, outward, disp, rubble, None, thick=0.0))
    for k in range(110):
        th = r.uniform(0, 2 * math.pi)
        rr = R0 + (R1 - R0) * r.random() ** 1.3
        hgt = berm_h(rr, th)
        c = Vector((math.cos(th) * rr, math.sin(th) * rr, hgt + r.uniform(-0.05, 0.08)))
        bm = bmesh.new()
        if r.random() < 0.45:
            d = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.3, 0.6))).normalized()
            L = r.uniform(0.2, 0.45)
            H.prism(bm, c - d * L / 2, c + d * L / 2, r.uniform(0.07, 0.12), r.uniform(0.06, 0.1), 6, rot=r.random(), jitter=0.1, rng=r,
                    cap_chip=0.05)
            sm = False
        else:
            sz = r.uniform(0.09, 0.2)
            rot = Matrix.Rotation(r.uniform(0, 6.28), 3, Vector((r.random(), r.random(), r.random())).normalized())
            H.ico(bm, c, (sz * r.uniform(1.0, 1.6), sz * r.uniform(0.8, 1.3), sz * r.uniform(0.5, 0.9)), 1, rot)
            sm = False
        o = H.bm_object("Rubble %d" % k, bm, rubble, None, smooth=sm)
        bv = o.modifiers.new("Bevel", "BEVEL")
        bv.width = 0.01
        bv.segments = 2
        bv.limit_method = "ANGLE"
        (front if c.y < 0 else back).append(o)
    # the pit: a dark, cracked recess with heat deep in the cracks
    bm = bmesh.new()
    rg = bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=R0 + 0.15)
    me = bpy.data.meshes.new("Pit")
    bm.to_mesh(me)
    bm.free()
    pit = H.link(bpy.data.objects.new("Pit", me), basalt("Pit floor", 33, ash=0.1, sulphur=0.0, crackglow=1.0, tone=0.3, cells=1.0,
                                                        cellf=2.6, glass=0.0))
    pit.location.z = 0.004
    adaptive(None)
    ground = H.STATE["ground"]
    ground.is_shadow_catcher = True
    H.pass_lights("colour")
    H.camera(sc, 5.6, 4.6, 0.25, PXR)
    os.makedirs(OUT, exist_ok=True)
    for o in bpy.data.objects:
        if o.type == "MESH" and o is not ground:
            o["mood"] = 1.0       # the pit glows calm amber (a static sprite)
    # back: back rubble, pit, all shadows; front rubble invisible to the camera
    for o in front:
        o.visible_camera = False
    sc.render.filepath = os.path.join(OUT, "lip_back.png")
    bpy.ops.render.render(write_still=True)
    # front: front rubble only, no catcher (its shadow is in the back sprite)
    for o in front:
        o.visible_camera = True
    for o in back + [pit]:
        o.visible_camera = False
    ground.is_shadow_catcher = False
    ground.is_holdout = True
    sc.render.filepath = os.path.join(OUT, "lip_front.png")
    bpy.ops.render.render(write_still=True)
    json.dump(dict(w=5.6, h=4.6, cu=0.25, px=PXR), open(os.path.join(OUT, "lip.json"), "w"))
    print("LIP DONE")


if __name__ == "__main__" and JOB == "lip":
    lip_job()

if __name__ == "__main__" and JOB == "palette":
    palette_job()

if __name__ == "__main__" and JOB == "review":
    review_job()

if __name__ == "__main__" and JOB in ("look", "sheets"):
    os.makedirs(OUT, exist_ok=True)
    for name in PARTS:
        if ONLY and name not in ONLY:
            continue
        render_part(name, JOB)
