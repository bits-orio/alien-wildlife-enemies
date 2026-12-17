# Rime Crawler (Aquilo wave enemy), HD detail pass (see ../../HD-SPEC.md and
# ../../DETAIL-METHOD.md): a frost isopod whose back is split by a geode.
#   - seven overlapping pereon tergites (roof tiles, solidified, bevelled) with
#     backswept epimera; the outer layer is slate-indigo chitin, worn through
#     to mother-of-pearl on lips, chips and the broken crack edges;
#   - frost rime crusted in the seams;
#   - a ridge of faceted crystals erupting from a midline crack lined with
#     druse; opal play-of-colour, inner fractures, refraction, prismatic edges;
#   - cephalon with compound eyes, segmented antennae (peduncle + flagellum),
#     ice mandibles; seven pairs of segmented legs; pleon, pleotelson, uropods.
#
#   blender -b -P crawler_hd.py -- <out_dir> <job> [samples] [dirs]
# jobs: look     (run frame 0 in the given directions; colour, glow, shadow)
#       preview  (run 0 in 4 directions, attack 4, corpse; all passes)
#       review   (build calm + mad copies, save the review .blend; argv[3] = path)
#       run | attack | corpse  (16 directions (corpse 4), every frame, all passes)
# Passes: color, glowcalm, glow (mad, with glints on the bite), shadow.
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json, meta.json.
import bpy, math, sys, os, json, random
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acommon as G
import detail as D

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/crawler-hd"
JOB = argv[1] if len(argv) > 1 else "look"
SAMPLES = int(argv[2]) if len(argv) > 2 else 128
FPX, SS = 128, 2           # colour sheet px per tile, raw supersampling
N_DIR = 16
ANIMS = {"run": 8, "attack": 8, "corpse": 1}
SCALE = 1.95               # review 2: "bigger" (about a vanilla small biter; the old crawler was 1.5)
STRIDE = 0.40              # pre-scale units per run cycle (0.6 tiles)
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
D.vanilla_rig(G)
sc.cycles.max_bounces = 10
sc.cycles.transmission_bounces = 8
sc.cycles.glossy_bounces = 4
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
# crisp: denoise with albedo + normal guides (keeps texture), no blur anywhere
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.filter_width = 1.0
rng = random.Random(23)

# ── palette (sRGB hex -> linear) ───────────────────────────────────────────
# Colour round (HD-SPEC "Bright colour, never grey"): three bright options,
# chosen with RC_PALETTE=A|B|C (A is the recommendation). Every surface
# carries a saturated hue; darkness only in cavities (SEAM stays coloured).
PALETTES = {
    # A: teal abalone shell, rose-lavender nacre on worn edges, violet legs
    "A": dict(CH_D="#044e6c", CH_M="#0896ad", CH_L="#1fd0d8", CH_GROW="#57ecdf",
              NACRE="#ff6fcf", SEAM="#032a44", LEG_D="#5a2ae6", LEG_L="#b48cff",
              ICE_D="#2f86c8", ICE_L="#c9f1ff", BELLY_D="#0b2c4a", BELLY_L="#1b5f7c"),
    # B: lavender pearl shell, mint nacre, teal legs
    "B": dict(CH_D="#3a1690", CH_M="#6a34d0", CH_L="#a173ff", CH_GROW="#c39cff",
              NACRE="#3ff0b8", SEAM="#1c0a4c", LEG_D="#088c96", LEG_L="#2ff0d8",
              ICE_D="#3a7fd0", ICE_L="#d6efff", BELLY_D="#24154f", BELLY_L="#46309a"),
    # C: glacier-blue shell, rose-pink nacre, mint-teal legs
    "C": dict(CH_D="#0a3aa0", CH_M="#1866e6", CH_L="#3f9bff", CH_GROW="#76c6ff",
              NACRE="#ff73b8", SEAM="#061c5c", LEG_D="#08907a", LEG_L="#3ff0c0",
              ICE_D="#3a8ad4", ICE_L="#d6f2ff", BELLY_D="#0c2456", BELLY_L="#1d4c98"),
}
PAL = PALETTES[os.environ.get("RC_PALETTE", "C")]   # the user picked C (colour round)
CH_D = G.hexc(PAL["CH_D"])      # shell, deep (cavity side)
CH_M = G.hexc(PAL["CH_M"])
CH_L = G.hexc(PAL["CH_L"])
CH_GROW = G.hexc(PAL["CH_GROW"])  # growth lines, tubercle tops
NACRE = G.hexc(PAL["NACRE"])    # mother-of-pearl body colour under the sheen
RIME = G.hexc("#d4f2ff")        # icy cyan-white, not grey-white
RIME_SH = G.hexc("#7cc4f0")
SEAM = G.hexc(PAL["SEAM"])
LEG_D = G.hexc(PAL["LEG_D"])
LEG_L = G.hexc(PAL["LEG_L"])
ICE_D = G.hexc(PAL["ICE_D"])
ICE_L = G.hexc(PAL["ICE_L"])
BELLY_D = G.hexc(PAL["BELLY_D"])
BELLY_L = G.hexc(PAL["BELLY_L"])
CALM_EMIT = (0.25, 0.85, 1.0)
MAD_EMIT = (0.72, 0.40, 1.0)
NEUTRAL_EMIT = (0.70, 0.90, 1.0)

CTRL = {}


def knob(b, name, v):
    n = b.n("ShaderNodeValue")
    n.name = name
    n.outputs[0].default_value = v
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def cknob(b, name, rgb):
    n = b.n("ShaderNodeRGB")
    n.name = name
    n.outputs[0].default_value = (*rgb, 1)
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in CTRL.get(name, []):
        n.outputs[0].default_value = (*v, 1) if isinstance(v, tuple) else v


def true_disp(b, h, scale):
    """Real geometric relief: the material's height drives Cycles
    displacement on an adaptively diced mesh (see adaptive()), and what is
    finer than the dicing falls back to bump."""
    d = b.n("ShaderNodeDisplacement")
    d.inputs["Midlevel"].default_value = 0.0
    d.inputs["Scale"].default_value = scale
    b.l(h, d.inputs["Height"])
    b.l(d.outputs["Displacement"], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"
    return d


def adaptive(o, px=1.0):
    """Last in the stack: adaptive Simple subdivision, diced to about px raw
    pixels, so material displacement becomes real geometry."""
    m = o.modifiers.new("dice", "SUBSURF")
    m.subdivision_type = "SIMPLE"
    m.use_adaptive_subdivision = True
    m.adaptive_pixel_size = px
    return o


def smix(b, fac, a, c):
    return b.math("ADD", b.math("MULTIPLY", fac, b.math("SUBTRACT", c, a)), a)


def growth_lines(b, v_attr, freq=26.0):
    """Fine transverse growth lines across a plate (0..1 bands)."""
    w = b.math("SINE", b.math("MULTIPLY", v_attr, freq))
    return b.maprange(w, 0.55, 1.0)


# ── materials ──────────────────────────────────────────────────────────────
def m_shell(name="Shell"):
    """Slate-indigo chitin worn through to mother-of-pearl on the plate lips,
    chips and the broken crack edges; frost rime crusted in the seams."""
    b = G.NB(name)
    v = b.coords(1.0)
    edge = b.attr("edge")        # distance to the plate border (units)
    lip = b.attr("lip")          # 0 front (tucked) .. 1 rear lip of a plate
    side = b.attr("side")        # 0 midline .. 1 epimeron tip
    crk = b.attr("crk")          # 1 along the geode crack border
    near = b.maprange(edge, 0.002, 0.016, 1.0, 0.0)
    # chitin: mottled slate with growth lines
    mott = b.noise(v, 14.0, 6, 0.62)
    c = b.ramp(mott.outputs["Fac"], [(0.32, CH_D), (0.55, CH_M), (0.78, CH_L)])
    gl = growth_lines(b, b.math("ADD", lip, b.math("MULTIPLY", mott.outputs["Fac"], 0.05)), 70.0)
    c = b.mix(b.math("MULTIPLY", gl, 0.22), c, CH_GROW)
    # tubercles: low rounded bumps of varied size, densest on the plate middles
    wv = b.mix(0.35, v, b.noise(v, 3.0, 2, 0.5, 0.0).outputs["Color"])
    tv = b.voronoi(wv, 40.0, "F1")
    tsz = b.n("ShaderNodeSeparateColor")
    b.l(tv.outputs["Color"], tsz.inputs[0])
    trad = b.math("ADD", 0.18, b.math("MULTIPLY", tsz.outputs[0], 0.22))
    tub = b.math("SUBTRACT", 1.0, b.math("DIVIDE", tv.outputs["Distance"], trad), clamp=True)
    tub = b.math("POWER", tub, 0.7)
    tub = b.math("MULTIPLY", tub, b.math("MULTIPLY", b.maprange(lip, 0.15, 0.4), b.maprange(lip, 0.95, 0.8)))
    tub = b.math("MULTIPLY", tub, b.maprange(tsz.outputs[1], 0.15, 0.3))
    pits = b.maprange(b.voronoi(b.mix(0.3, v, b.noise(v, 9.0, 2, 0.5, 0.0).outputs["Color"]), 150.0, "F1").outputs["Distance"], 0.16, 0.06)
    grain = b.noise(v, 520.0, 4, 0.62)
    scv = b.n("ShaderNodeMapping")
    scv.inputs["Scale"].default_value = (1.0, 14.0, 1.0)
    scv.inputs["Rotation"].default_value = (0.3, 0.0, 0.6)
    b.l(v, scv.inputs["Vector"])
    scr = b.maprange(b.noise(scv.outputs["Vector"], 90.0, 2, 0.5).outputs["Fac"], 0.62, 0.7)
    # micro-tubercles between the big ones, denticles along the plate lips
    mt = b.voronoi(b.mix(0.3, v, b.noise(v, 14.0, 2, 0.5, 0.0).outputs["Color"]), 95.0, "F1")
    mtub = b.math("POWER", b.maprange(mt.outputs["Distance"], 0.42, 0.0), 1.5)
    obj = b.n("ShaderNodeTexCoord")
    sx = b.n("ShaderNodeSeparateXYZ")
    b.l(obj.outputs["Object"], sx.inputs[0])
    dent = b.maprange(b.math("SINE", b.math("MULTIPLY", sx.outputs["X"], 190.0)), 0.2, 1.0)
    dent = b.math("MULTIPLY", dent, b.maprange(lip, 0.86, 0.96))
    c = b.mix(b.math("MULTIPLY", tub, 0.55), c, CH_L)
    c = b.mix(b.math("MULTIPLY", mtub, 0.25), c, CH_L)
    c = b.mix(b.math("MULTIPLY", pits, 0.6), c, SEAM)
    c = b.mix(b.math("MULTIPLY", scr, 0.25), c, CH_GROW)
    blot = b.noise(v, 5.0, 3, 0.5)
    c = b.mix(b.math("MULTIPLY", b.maprange(blot.outputs["Fac"], 0.55, 0.7), 0.45), c, CH_D)
    # nacre exposed: the rolled rear lip (top), the plate border, chips, the crack edge
    ln = b.noise(v, 38.0, 4, 0.6)
    liprim = b.math("MULTIPLY", b.maprange(lip, 0.87, 0.97), D.up_facing(b, -0.2, 0.6))
    liprim = b.math("MULTIPLY", liprim, b.maprange(ln.outputs["Fac"], 0.48, 0.6), clamp=True)
    chipn = b.noise(v, 60.0, 4, 0.65)
    chips = b.math("MULTIPLY", near, b.maprange(chipn.outputs["Fac"], 0.4, 0.52), clamp=True)
    chips = b.math("MAXIMUM", chips, b.math("MULTIPLY", b.maprange(b.noise(v, 130.0, 2).outputs["Fac"], 0.68, 0.74), 0.7))
    crack_wear = b.math("MULTIPLY", crk, b.maprange(edge, 0.0, 0.03, 1.0, 0.0), clamp=True)
    nac = b.math("MAXIMUM", b.math("MAXIMUM", liprim, chips), crack_wear)
    nac = b.math("MINIMUM", nac, 1.0)
    pearl = G.pearl(b, v, NACRE, 0.55, 4.0, floor=0.35, view=0.9)
    c = b.mix(nac, c, pearl)
    # a faint pearl glaze over the chitin too (the family's angle shift), not over the form
    c = G.pearl(b, v, c, 0.05, 2.5, floor=0.2, view=0.9)
    # rime: crusted in the seams (cavity) and on the plate front just behind the lip ahead
    cav = D.cavity(b, 0.03)
    rn = b.noise(v, 55.0, 5, 0.7)
    rn2 = b.voronoi(v, 140.0, "F1")
    seamzone = b.math("MULTIPLY", b.maprange(lip, 0.1, 0.24, 1.0, 0.0), b.maprange(side, 0.85, 0.6))
    rime = b.math("MAXIMUM", b.maprange(cav, 0.8, 0.55), seamzone)
    rime = b.math("MULTIPLY", rime, b.maprange(rn.outputs["Fac"], 0.34, 0.5), clamp=True)
    up = D.up_facing(b, 0.3, 0.9)
    snow = b.math("MULTIPLY", up, b.maprange(b.noise(v, 9.0, 4, 0.6).outputs["Fac"], 0.6, 0.72, 0.0, 0.5), clamp=True)
    rime = b.math("MAXIMUM", rime, snow)
    rcol = b.mix(b.maprange(rn2.outputs["Distance"], 0.0, 0.5), RIME, RIME_SH)
    c = b.mix(rime, c, rcol)
    c = G.ao_dirt(b, c, 0.02, 0.3, SEAM, 0.85)
    b.set("Base Color", c)
    # roughness: chitin satin with worn polished and dusty patches, nacre
    # glossy, rime rough with sparkles
    rbreak = b.noise(v, 7.0, 4, 0.6)
    rough = b.maprange(rbreak.outputs["Fac"], 0.25, 0.75, 0.2, 0.75)
    rough = smix(b, b.math("MULTIPLY", tub, 0.8), rough, 0.12)
    rough = smix(b, nac, rough, 0.1)
    spark = b.maprange(rn2.outputs["Distance"], 0.08, 0.0)
    rough = smix(b, rime, rough, b.math("SUBTRACT", 0.85, b.math("MULTIPLY", spark, 0.75)))
    b.set("Roughness", rough)
    D.film_masked(b, v, b.math("MULTIPLY", nac, b.math("SUBTRACT", 1.0, rime), clamp=True), 260.0, 420.0, 3.0, 1.5)
    b.set("Specular IOR Level", b.math("ADD", 0.18, b.math("MULTIPLY", nac, 0.7)))
    b.set("Coat Weight", b.math("MULTIPLY", nac, 0.45))
    b.set("Coat Roughness", 0.05)
    # relief at three scales: (medium) tubercles, pits, growth ridges, chips,
    # rime crust; (fine) grain and scratches, on a second bump
    h = b.math("MULTIPLY", gl, 0.08)
    h = b.math("ADD", h, b.math("MULTIPLY", tub, 1.1))
    h = b.math("ADD", h, b.math("MULTIPLY", pits, -0.8))
    h = b.math("ADD", h, b.math("MULTIPLY", mtub, 0.45))
    h = b.math("ADD", h, b.math("MULTIPLY", dent, 0.6))
    h = b.math("ADD", h, b.math("MULTIPLY", chips, -0.8))
    h = b.math("ADD", h, b.math("MULTIPLY", rime, b.math("MULTIPLY", rn.outputs["Fac"], 1.2)))
    true_disp(b, h, 0.0035)
    n1 = b.bump(h, 0.35, 0.004)
    fine = b.math("ADD", b.math("MULTIPLY", grain.outputs["Fac"], 0.7), b.math("MULTIPLY", scr, 0.5))
    b.set("Normal", b.bump(fine, 0.32, 0.0008, normal=n1))
    return b.done()


def m_belly():
    b = G.NB("Belly")
    v = b.coords(1.0)
    n = b.noise(v, 20.0, 4)
    b.set("Base Color", b.ramp(n.outputs["Fac"], [(0.3, BELLY_D), (0.7, BELLY_L)]))
    b.set("Roughness", 0.5)
    return b.done()


def m_crystal(name="Crystal", milky=0.0):
    """Faceted ice-quartz: refractive, opal flashes inside, fractures that
    catch the inner light, frost at the root, prismatic dispersion on edges."""
    b = G.NB(name)
    v = b.coords(1.0)
    tip = b.attr("tip")
    cid = b.attr("cid")
    glow = knob(b, "GLOW", 1.0)
    ecol = cknob(b, "ECOL", NEUTRAL_EMIT)
    vv = b.math("ADD", b.math("MULTIPLY", cid, 17.0), 0.0)
    off = b.n("ShaderNodeCombineXYZ")
    b.l(vv, off.inputs[0])
    b.l(vv, off.inputs[1])
    vo = b.n("ShaderNodeVectorMath", _operation="ADD")
    b.l(v, vo.inputs[0])
    b.l(off.outputs[0], vo.inputs[1])
    pv = vo.outputs[0]
    # inner fractures: planes of a coarse Voronoi in object space
    fr = b.voronoi(b.mix(0.25, pv, b.noise(pv, 3.0, 2, 0.5, 0.0).outputs["Color"]), 3.5, "DISTANCE_TO_EDGE")
    frac = b.math("POWER", b.maprange(fr.outputs["Distance"], 0.07, 0.0), 1.6)
    # a veil of milky inclusions near the fracture planes
    veil = b.math("MULTIPLY", b.maprange(fr.outputs["Distance"], 0.18, 0.02), b.maprange(b.noise(pv, 40.0, 4, 0.6).outputs["Fac"], 0.45, 0.65))
    base = b.ramp(tip, [(0.0, G.hexc("#4f8fc0")), (0.5, G.hexc("#9fd3ef")), (1.0, G.hexc("#dff4ff"))])
    base = b.mix(b.math("MULTIPLY", b.math("MAXIMUM", frac, b.math("MULTIPLY", veil, 0.6)), 0.5), base, G.hexc("#ffffff"))
    base, flash = G.opal(b, pv, base, 0.5, 6.0)
    base = G.prism_rim(b, base, 0.35)
    frost = b.noise(pv, 70.0, 4, 0.65)
    rootfrost = b.math("MULTIPLY", b.maprange(tip, 0.25, 0.0), b.maprange(frost.outputs["Fac"], 0.4, 0.55), clamp=True)
    base = b.mix(rootfrost, base, RIME)
    b.set("Base Color", base)
    tw = 0.78 - 0.4 * milky
    b.set("Transmission Weight", b.math("MULTIPLY", b.math("SUBTRACT", 1.0, rootfrost), tw))
    b.set("IOR", 1.42)
    b.set("Roughness", b.math("ADD", b.maprange(frost.outputs["Fac"], 0.3, 0.7, 0.03, 0.12), b.math("MULTIPLY", rootfrost, 0.6)))
    b.set("Coat Weight", 0.6)
    b.set("Coat Roughness", 0.03)
    b.set("Subsurface Weight", 0.15 + 0.3 * milky)
    b.set("Subsurface Radius", (0.3, 0.7, 1.0))
    b.set("Subsurface Scale", 0.03)
    G.thin_film(b, pv, 120, 380, 5.0, 1.4)
    # inner light: strongest in the core (facing), at the root and along fractures
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    core = b.maprange(lw.outputs["Facing"], 0.05, 0.85, 1.0, 0.2)
    rootg = b.maprange(tip, 0.0, 0.85, 1.0, 0.35)
    s = b.math("MULTIPLY", b.math("POWER", core, 2.0), b.math("MULTIPLY", rootg, 0.55))
    s = b.math("ADD", s, b.math("MULTIPLY", b.math("POWER", frac, 1.5), 1.1))
    s = b.math("ADD", s, b.math("MULTIPLY", flash, 0.25))
    b.emit(ecol, b.math("MULTIPLY", s, b.math("MULTIPLY", glow, 1.4)))
    b.set("Normal", b.bump(b.math("ADD", b.math("MULTIPLY", frost.outputs["Fac"], 0.3), b.math("MULTIPLY", rootfrost, 0.6)), 0.25, 0.002))
    return b.done()


def m_druse():
    """The geode lining in the crack: glittering white druse over a glowing seam."""
    b = G.NB("Druse")
    v = b.coords(1.0)
    glow = knob(b, "GLOW", 1.0)
    ecol = cknob(b, "ECOL", NEUTRAL_EMIT)
    vo = b.voronoi(v, 160.0, "F1")
    vo2 = b.voronoi(v, 60.0, "DISTANCE_TO_EDGE")
    c = b.mix(b.maprange(vo.outputs["Distance"], 0.0, 0.45), G.hexc("#f2f8ff"), CH_M)
    c = G.pearl(b, v, c, 0.35, 8.0, floor=0.3, view=0.9)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(vo.outputs["Distance"], 0.0, 0.4, 0.05, 0.5))
    b.set("Coat Weight", 0.5)
    seam = b.maprange(vo2.outputs["Distance"], 0.06, 0.0)
    b.emit(ecol, b.math("MULTIPLY", b.math("ADD", b.math("MULTIPLY", seam, 1.4), 0.25), b.math("MULTIPLY", glow, 1.2)))
    b.set("Normal", b.bump(b.maprange(vo.outputs["Distance"], 0.0, 0.5, 1.0, 0.0), 0.6, 0.004))
    return b.done()


def m_ice(name="Ice"):
    """Milky ice of the mandibles and uropods: no emission, a cold subsurface,
    nacre at grazing angles, prismatic edges."""
    b = G.NB(name)
    v = b.coords(1.0)
    t = b.attr("tip")
    n = b.noise(v, 45.0, 5, 0.6)
    c = b.ramp(n.outputs["Fac"], [(0.3, ICE_D), (0.7, ICE_L)])
    c = b.mix(b.maprange(t, 0.0, 0.3, 1.0, 0.0), c, CH_M)
    c = G.prism_rim(b, G.pearl(b, v, c, 0.4, 6.0, floor=0.15, view=0.9), 0.45)
    b.set("Base Color", c)
    b.set("Subsurface Weight", 0.5)
    b.set("Subsurface Radius", (0.3, 0.6, 1.0))
    b.set("Subsurface Scale", 0.02)
    b.set("Roughness", b.maprange(n.outputs["Fac"], 0.3, 0.7, 0.1, 0.3))
    b.set("Coat Weight", 0.8)
    b.set("Coat Roughness", 0.04)
    G.thin_film(b, v, 280, 600, 8.0, 1.6)
    ck = b.voronoi(b.mix(0.4, v, b.noise(v, 10.0, 2, 0.5, 0.0).outputs["Color"]), 70.0, "DISTANCE_TO_EDGE")
    crack = b.maprange(ck.outputs["Distance"], 0.03, 0.0)
    fz = b.noise(v, 300.0, 3, 0.7)
    ih = b.math("ADD", n.outputs["Fac"], b.math("MULTIPLY", crack, -0.8))
    true_disp(b, ih, 0.0015)
    n1 = b.bump(ih, 0.3, 0.002)
    b.set("Normal", b.bump(fz.outputs["Fac"], 0.25, 0.0006, normal=n1))
    return b.done()


def m_leg(name="Legs"):
    """Leg and antenna segments: dark chitin with pale nacre segment ends,
    dark joint gaps, frost on the joints, pale tips."""
    b = G.NB(name)
    v = b.coords(1.0)
    jn = b.attr("jn")
    endz = b.attr("endz")
    tip = b.attr("tip")
    la = b.attr("la")          # angle around the segment, 0..1
    lt = b.attr("lt")          # along the limb, 0..1
    n = b.noise(v, 50.0, 3)
    ridges = b.math("MULTIPLY", b.math("SINE", b.math("MULTIPLY", la, 6.2832 * 6)), 0.5)
    gran = b.voronoi(b.mix(0.3, v, b.noise(v, 12.0, 2, 0.5, 0.0).outputs["Color"]), 260.0, "F1")
    granb = b.maprange(gran.outputs["Distance"], 0.4, 0.05)
    rings = b.maprange(b.math("SINE", b.math("MULTIPLY", lt, 260.0)), 0.7, 1.0)
    c = b.mix(b.math("MULTIPLY", n.outputs["Fac"], 0.8), LEG_D, LEG_L)
    c = b.mix(b.math("MULTIPLY", endz, 0.45), c, G.pearl(b, v, LEG_L, 0.25, 5.0, floor=0.2, view=0.9))
    c = b.mix(jn, c, SEAM)
    fr = b.math("MULTIPLY", jn, b.maprange(b.noise(v, 90.0, 3).outputs["Fac"], 0.5, 0.62), clamp=True)
    c = b.mix(fr, c, RIME)
    c = b.mix(tip, c, ICE_L)
    c = b.mix(b.math("MULTIPLY", granb, 0.35), c, LEG_L)
    c = b.mix(b.math("MULTIPLY", b.math("ADD", ridges, 0.5), 0.3), c, LEG_D)
    c = G.ao_dirt(b, c, 0.015, 0.3, SEAM, 0.6)
    b.set("Base Color", c)
    rb = b.noise(v, 30.0, 3)
    rough = b.maprange(rb.outputs["Fac"], 0.25, 0.75, 0.18, 0.7)
    rough = smix(b, endz, rough, 0.15)
    rough = smix(b, fr, rough, 0.85)
    b.set("Roughness", rough)
    b.set("Coat Weight", 0.1)
    b.set("Specular IOR Level", 0.3)
    D.film_masked(b, v, endz, 260.0, 420.0, 6.0, 1.5)
    h = b.math("ADD", b.math("MULTIPLY", jn, -1.0), b.math("MULTIPLY", ridges, 0.6))
    h = b.math("ADD", h, b.math("MULTIPLY", granb, 0.7))
    h = b.math("ADD", h, b.math("MULTIPLY", rings, 0.2))
    true_disp(b, h, 0.0016)
    n1 = b.bump(h, 0.35, 0.002)
    b.set("Normal", b.bump(b.noise(v, 500.0, 3).outputs["Fac"], 0.2, 0.0006, normal=n1))
    return b.done()


def m_eye():
    b = G.NB("Eyes")
    v = b.coords(1.0)
    glow = knob(b, "GLOW", 1.0)
    ecol = cknob(b, "ECOL", NEUTRAL_EMIT)
    om = b.voronoi(v, 900.0, "F1")
    c = b.mix(b.maprange(om.outputs["Distance"], 0.1, 0.5), CH_M, SEAM)
    b.set("Base Color", c)
    b.set("Roughness", 0.08)
    b.set("Coat Weight", 1.0)
    b.set("Coat Roughness", 0.02)
    b.emit(ecol, b.math("MULTIPLY", b.maprange(om.outputs["Distance"], 0.3, 0.0, 0.0, 0.6), b.math("MULTIPLY", glow, 1.6)))
    b.set("Normal", b.bump(b.maprange(om.outputs["Distance"], 0.0, 0.5, 1.0, 0.0), 0.5, 0.002))
    return b.done()


def m_glint():
    b = G.NB("Glint")
    k = knob(b, "GLINT", 0.0)
    b.set("Base Color", (0, 0, 0))
    b.emit((1.0, 1.0, 1.0), b.math("MULTIPLY", k, 8.0))
    return b.done()


M_SHELL = m_shell()
M_BELLY = m_belly()
M_CR = m_crystal()
M_CR_SMALL = m_crystal("CrystalSmall", milky=0.6)
M_DRUSE = m_druse()
M_ICE = m_ice()
M_LEG = m_leg()
M_EYE = m_eye()
M_GLINT = m_glint()

# ── body geometry ──────────────────────────────────────────────────────────
root = bpy.data.objects.new("Crawler", None)
G.link(root, creature=False)
body = bpy.data.objects.new("Body", None)
G.link(body, creature=False)
body.parent = root
Z0 = 0.125            # arch baseline (the epimeron junction): the body stands on its legs (review 2: raised)
A_MAX = math.pi / 2 * 0.93
S_ARCH = 0.78         # share of the plate's u range that is the dorsal arch
EP = 0.095            # epimeron flange width


def Wp(y):
    """Pereon half-width at the arch/epimeron junction."""
    q = (y - 0.02) / 0.47
    return 0.212 * max(0.0, 1 - q * q) ** 0.42


def Hp(y):
    q = (y - 0.03) / 0.52
    return 0.125 * max(0.2, 1 - q * q)        # review 2: higher dome


def arch_point(y, s, m=1.0, W=None, H=None, ep=EP, epdrop=0.028, sweep_back=0.0):
    """s in [-1, 1] across the plate (|s| > S_ARCH is the epimeron flange)."""
    W = Wp(y) if W is None else W
    H = Hp(y) if H is None else H
    a_s = abs(s)
    sg = 1.0 if s >= 0 else -1.0
    c0 = math.cos(A_MAX) ** 0.55
    if a_s <= S_ARCH:
        a = s / S_ARCH * A_MAX
        x = W * math.sin(a) / math.sin(A_MAX)
        z = Z0 + H * (abs(math.cos(a)) ** 0.55 - c0) / (1 - c0)
    else:
        e = (a_s - S_ARCH) / (1 - S_ARCH)
        x = sg * (W + ep * e)
        z = Z0 - epdrop * e - 0.015 * e * e
    p = Vector((x, y, z))
    c = Vector((0.0, y, Z0 - 0.06))
    return c + (p - c) * m


def roof(v, k_off=0.0):
    """Roof-tile radius multiplier: low tucked front, rolled lip at the rear."""
    return 1.0 + 0.06 * v ** 0.9 - 0.016 * G.smoothstep(0.88, 1.0, v) + k_off


PER_Y = [0.255 - i * 0.068 for i in range(8)]       # pereonite borders, front to rear
OV = 0.026                                           # overlap under the plate ahead
CRACK = {1: 0.07, 2: 0.10, 3: 0.12, 4: 0.12, 5: 0.11, 6: 0.07}   # crack half-gap (share of s) per tergite


def tergite_fn(k, s0, s1, crack_side=0):
    yf, yr = PER_Y[k], PER_Y[k + 1]
    tuck = OV if k > 0 else 0.03
    seed = 7.3 * k

    def fn(u, v):
        uu = s0 + (s1 - s0) * u
        if crack_side:
            # the crack border wanders
            g = CRACK[k] * (1 + 0.35 * G.fbm(Vector((v * 3.0, seed, 0.5)), 2))
            uu = (g + (1 - g) * u) if crack_side > 0 else -(g + (1 - g) * (1 - u))
        side = abs(uu)
        e = max(0.0, (side - S_ARCH) / (1 - S_ARCH))
        L = (yf - yr) + tuck
        sweep = 0.045 * e ** 1.4 * (0.8 + 0.4 * (k / 6))
        y = yf + tuck - v * (L + sweep) + 0.012 * e
        # the rear edge wavers a little (organic, each plate its own)
        y -= 0.004 * v * G.fbm(Vector((uu * 4.0, seed, 1.0)), 2)
        m = roof(v, 0.004 * k)
        p = arch_point(y, uu, m, W=Wp(yf - 0.5 * (yf - yr)), ep=EP * (1 - 0.35 * v * e))
        p.z += 0.0025 * G.fbm(Vector((p.x * 30, p.y * 30, k)), 2)
        cr = 1.0 if (crack_side and u < 0.5 and crack_side > 0) or (crack_side and u > 0.5 and crack_side < 0) else 0.0
        return p, {"lip": v, "side": e, "crk": cr}
    return fn


TERG = []
for k in range(7):
    if k in CRACK:
        TERG.append(D.shell(G, "Plate%d_L" % (k + 1), 40, 22, tergite_fn(k, 0, 1, -1), M_SHELL, body, thick=0.010, bevel=0.004))
        TERG.append(D.shell(G, "Plate%d_R" % (k + 1), 40, 22, tergite_fn(k, 0, 1, 1), M_SHELL, body, thick=0.010, bevel=0.004))
    else:
        TERG.append(D.shell(G, "Plate%d" % (k + 1), 80, 22, tergite_fn(k, -1, 1), M_SHELL, body, thick=0.010, bevel=0.004))

# pleon: five short narrow tergites, then the pleotelson shield
PLE_Y = [PER_Y[-1] - i * 0.024 for i in range(5)]


def pleon_fn(k):
    yf, yr = PLE_Y[k], PLE_Y[k + 1]
    W = 0.16 - 0.01 * k
    H = 0.07 - 0.006 * k

    def fn(u, v):
        uu = 2 * u - 1
        side = abs(uu)
        e = max(0.0, (side - S_ARCH) / (1 - S_ARCH))
        y = yf + 0.016 - v * (yf - yr + 0.016 + 0.03 * e ** 1.3)
        p = arch_point(y, uu, roof(v) * 0.985, W=W, H=H, ep=0.035 * (1 - 0.3 * v * e), epdrop=0.025)
        return p, {"lip": v, "side": e, "crk": 0.0}
    return fn


for k in range(4):
    TERG.append(D.shell(G, "Pleon%d" % (k + 1), 48, 10, pleon_fn(k), M_SHELL, body, thick=0.009, bevel=0.003))


def telson_fn(u, v):
    uu = 2 * u - 1
    yf = PLE_Y[-1] + 0.016
    y = yf - v * 0.135
    w = 0.13 * (1 - v ** 1.6) ** 0.8 + 0.006
    x = uu * w
    dome = max(0.0, 1 - uu * uu) ** 0.6
    z = Z0 - 0.01 + (0.06 * (1 - v) ** 0.8 + 0.004) * dome - 0.01 * abs(uu) ** 3
    z += 0.006 * max(0.0, 1 - abs(uu) / 0.15) * (1 - v)        # medial keel
    return Vector((x, y, z)), {"lip": 0.3 + 0.7 * v, "side": abs(uu) * 0.5, "crk": 0.0}


TERG.append(D.shell(G, "Pleotelson", 36, 16, telson_fn, M_SHELL, body, thick=0.010, bevel=0.004))
for _o in TERG:
    adaptive(_o)


# cephalon: a shield dome with a rounded front margin and eye lobes
def head_fn(u, v):
    uu = 2 * u - 1
    y0 = PER_Y[0] + 0.012
    yf = 0.355
    # outline: rounded front, broader behind; eye lobes at the corners
    w = 0.155 * (0.62 + 0.38 * (1 - v) ** 0.5)
    y = y0 + v * (yf - y0) * (1 - 0.35 * abs(uu) ** 2.2)
    x = uu * w
    dome = max(0.0, 1 - uu * uu) ** 0.55
    z = Z0 - 0.02 + (0.085 * (1 - 0.55 * v ** 1.5)) * dome
    z -= 0.01 * G.smoothstep(0.75, 1.0, v)                         # front margin bends down
    z += 0.005 * math.exp(-((abs(uu) - 0.45) / 0.12) ** 2) * (1 - v)   # frontal ridges
    return Vector((x, y, z)), {"lip": 1.0 - v, "side": abs(uu) * 0.4, "crk": 0.0}


HEAD = adaptive(D.shell(G, "Head", 40, 18, head_fn, M_SHELL, body, thick=0.03, bevel=0.004))

# belly: a dark hull closing the underside
belly = G.grid_mesh("belly", 40, 24, lambda u, v: (Vector((0.22 * math.sin(math.pi * v) ** 0.6 * math.cos(2 * math.pi * u) * (1 - 0.35 * v),
                                                          0.34 - 0.70 * v,
                                                          Z0 - 0.01 + 0.035 * math.sin(math.pi * v) * math.sin(2 * math.pi * u))), {}),
                     wrap_u=True, cap0=True, cap1=True)
G.obj("Belly", belly, M_BELLY, body)

# compound eyes on the cephalon's front corners
for s in (-1, 1):
    me = G.grid_mesh("eye", 16, 10, lambda u, v: (Vector((0.02 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                         0.028 * math.sin(math.pi * v) * math.sin(2 * math.pi * u),
                                                         0.016 * math.cos(math.pi * v))), {}), cap0=True, cap1=True)
    e = G.obj("Eye", me, M_EYE, body)
    e.location = (s * 0.112, 0.318, Z0 + 0.03)
    e.rotation_euler = (0.25, s * 0.5, s * 0.35)

# geode floor along the crack: druse strip + tiny crystal points
CR_Y0, CR_Y1 = PER_Y[1] + OV, PER_Y[7] + 0.01


def top_z(y):
    return Z0 + Hp(y) * 1.02


druse = G.grid_mesh("druse", 8, 40, lambda u, v: (Vector(((2 * u - 1) * 0.05 * math.sin(math.pi * v) ** 0.4,
                                                         CR_Y0 - v * (CR_Y0 - CR_Y1),
                                                         top_z(CR_Y0 - v * (CR_Y0 - CR_Y1)) - 0.012 - 0.02 * (2 * u - 1) ** 2)), {}),
                     wrap_u=False)
G.obj("Druse", druse, M_DRUSE, body)


def crystal_mesh(name, base, axis, r, length, crng, sides=6, term=0.3, cid=0.0):
    """Faceted crystal: an irregular hexagonal prism (uneven face widths,
    slight taper) with an off-centre pyramidal termination. Flat shaded."""
    import bmesh
    axis = Vector(axis).normalized()
    side = axis.orthogonal().normalized()
    other = axis.cross(side)
    bm = bmesh.new()
    angs = []
    a = crng.uniform(0, 2 * math.pi)
    for i in range(sides):
        angs.append(a)
        a += 2 * math.pi / sides * crng.uniform(0.7, 1.3)
    tot = a - angs[0]
    angs = [angs[0] + (x - angs[0]) * 2 * math.pi / tot for x in angs]
    rad = [r * crng.uniform(0.85, 1.12) for _ in range(sides)]
    body_l = length * (1 - term)
    vals, ids = [], []
    rings = []
    for h, rr in ((-r * 0.6, 1.0), (body_l * 0.55, 0.98), (body_l, 0.93)):
        ring = []
        for i in range(sides):
            p = Vector(base) + axis * h + (side * math.cos(angs[i]) + other * math.sin(angs[i])) * rad[i] * rr
            ring.append(bm.verts.new(p))
            vals.append(max(0.0, h) / length)
            ids.append(cid)
        rings.append(ring)
    off = (side * crng.uniform(-1, 1) + other * crng.uniform(-1, 1)) * r * 0.3
    apex = bm.verts.new(Vector(base) + axis * length + off)
    vals.append(1.0)
    ids.append(cid)
    for rr in range(2):
        a_, b_ = rings[rr], rings[rr + 1]
        for i in range(sides):
            k = (i + 1) % sides
            bm.faces.new((a_[i], a_[k], b_[k], b_[i]))
    for i in range(sides):
        bm.faces.new((rings[2][i], rings[2][(i + 1) % sides], apex))
    bm.faces.new(list(reversed(rings[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    G.set_attrs(me, {"tip": vals, "cid": ids})
    for p in me.polygons:
        p.use_smooth = False
    return me


CRYSTALS = []          # (object, tip point in body space, main?)


def add_crystal(name, base, axis, r, length, mat, crng, main):
    me = crystal_mesh(name, base, axis, r, length, crng, cid=crng.random())
    o = G.obj(name, me, mat, body)
    bv = o.modifiers.new("bevel", "BEVEL")
    bv.width = min(0.0025, r * 0.12)
    bv.segments = 1
    bv.limit_method = "ANGLE"
    bv.angle_limit = math.radians(25)
    tipp = Vector(base) + Vector(axis).normalized() * length
    CRYSTALS.append({"o": o, "tip": tipp, "main": main, "base": Vector(base), "axis": Vector(axis).normalized(), "len": length})
    return o


crng = random.Random(5)
N_MAIN = 11
for i in range(N_MAIN):
    t = (i + 0.5) / N_MAIN
    y = CR_Y0 - 0.01 - t * (CR_Y0 - CR_Y1 - 0.02) + crng.uniform(-0.008, 0.008)
    h = 0.15 + 0.17 * math.sin(math.pi * (0.05 + 0.9 * t)) ** 0.9     # review 2: ridge a bit higher
    h *= crng.uniform(0.8, 1.1)
    if i in (4, 9):
        h *= 0.5                       # broken ones
    lean = (1 if i % 2 else -1) * crng.uniform(0.25, 0.7)
    axis = Vector((lean, -0.25 - 0.2 * t, 1.0))
    base = Vector((crng.uniform(-0.012, 0.012), y, top_z(y) - 0.02))
    add_crystal("Crystal", base, axis, 0.03 + 0.012 * crng.random() + 0.012 * math.sin(math.pi * t), h, M_CR, crng, True)
    for j in range(2 + (i % 2)):
        ax2 = axis + Vector((crng.uniform(-0.9, 0.9), crng.uniform(-0.3, 0.4), 0.0))
        b2 = base + Vector((crng.uniform(-0.025, 0.025), crng.uniform(-0.02, 0.02), -0.006))
        add_crystal("CrystalSmall", b2, ax2, 0.011 + 0.008 * crng.random(), h * crng.uniform(0.3, 0.55), M_CR_SMALL, crng, False)
# druse points: tiny crystals lining the crack
for i in range(70):
    t = crng.random()
    y = CR_Y0 - t * (CR_Y0 - CR_Y1)
    x = crng.uniform(-0.04, 0.04) * math.sin(math.pi * t) ** 0.4
    base = Vector((x, y, top_z(y) - 0.016 - 15 * x * x))
    ax = Vector((x * 12 + crng.uniform(-0.4, 0.4), crng.uniform(-0.4, 0.3), 1.0))
    add_crystal("Druse", base, ax, 0.004 + 0.004 * crng.random(), 0.012 + 0.018 * crng.random(), M_CR_SMALL, crng, False)

# uropods: two flat ice blades each side of the pleotelson
for s in (-1, 1):
    b0 = Vector((s * 0.1, PLE_Y[-1] - 0.01, Z0 - 0.005))
    for r_len, spread in ((0.13, 0.55), (0.095, 0.2)):
        d = Vector((s * math.sin(spread), -math.cos(spread), -0.05)).normalized()
        pts = G.bezier(b0, b0 + d * r_len * 0.35 + Vector((0, 0, 0.01)), b0 + d * r_len * 0.7, b0 + d * r_len, 10)
        adaptive(G.obj("Uropod", G.sweep("uro", pts, lambda t: 0.018 * (1 - 0.8 * t) + 0.002, sides=8,
                                section=lambda t, a: 1.0 - 0.5 * abs(math.sin(a)),
                                attr_fn=lambda t, a: {"tip": t}, tip=0.012), M_ICE, body))


# ── rebuilt per pose: antennae, mandibles, legs ────────────────────────────
def seg_radius(t, joints, r0, r1, pinch=0.4):
    r = r0 + (r1 - r0) * t
    for j in joints:
        dt = t - j
        r *= 1 - pinch * math.exp(-(dt / 0.008) ** 2)
        r *= 1 + 0.15 * math.exp(-((dt - 0.018) / 0.012) ** 2)
    return r


def seg_attr(joints, tip_from=1.1):
    def f(t, a):
        jn = max(math.exp(-((t - j) / 0.007) ** 2) for j in joints)
        endz = max(G.smoothstep(0.016, 0.0, abs(t - j + 0.01)) for j in joints)
        return {"jn": jn, "endz": endz, "tip": G.smoothstep(tip_from, 1.0, t) if tip_from < 1 else 0.0,
                "la": a / (2 * math.pi), "lt": t}
    return f


def replace_mesh(store, key, me, mat, parent):
    me.materials.append(mat)
    if key not in store:
        store[key] = adaptive(G.obj(key if isinstance(key, str) else "part", me, None, parent))
    else:
        old = store[key].data
        store[key].data = me
        bpy.data.meshes.remove(old)
    return store[key]


def spline(pts, n):
    """Catmull-Rom through pts, n samples."""
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    segs = len(pts) - 1
    for i in range(n):
        x = i / (n - 1) * segs
        k = min(segs - 1, int(x))
        t = x - k
        p0, p1, p2, p3 = P[k], P[k + 1], P[k + 2], P[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return out


PARTS = {}


def build_antennae(t, alert, fwd=0.0):
    for s in (-1, 1):
        sw = 0.025 * math.sin(2 * math.pi * t + (0 if s > 0 else 1.3))
        lift = 0.05 * alert
        b0 = Vector((s * 0.07, 0.345, Z0 + 0.035))
        # second antenna: peduncle forward-out, flagellum sweeping back along the flank
        ctrl = [b0,
                b0 + Vector((s * 0.05, 0.05, 0.02 + lift * 0.5)),
                b0 + Vector((s * (0.13 + 0.02 * fwd), 0.10 + 0.04 * fwd, 0.035 + lift)),
                b0 + Vector((s * (0.22 + sw), 0.09 + 0.12 * fwd, 0.035 + lift)),
                b0 + Vector((s * (0.29 + sw), 0.0 + 0.2 * fwd, 0.02 + lift * 0.7)),
                b0 + Vector((s * (0.32 + sw * 1.3), -0.09 + 0.25 * fwd, 0.0 + lift * 0.4))]
        pts = spline(ctrl, 60)
        joints = [0.06, 0.13, 0.22, 0.34] + [0.34 + 0.095 * i for i in range(1, 7)]
        me = G.sweep("ant", pts, lambda tt: seg_radius(tt, joints, 0.013, 0.0035, 0.3), sides=8,
                     attr_fn=seg_attr(joints, 0.93), tip=0.006)
        replace_mesh(PARTS, "Antenna%s" % ("R" if s > 0 else "L"), me, M_LEG, body)
        # first antenna: short and thin, between the big ones
        b1 = Vector((s * 0.035, 0.355, Z0 + 0.03))
        pts = spline([b1, b1 + Vector((s * 0.02, 0.035, 0.02 + lift * 0.3)), b1 + Vector((s * 0.05, 0.065, 0.015 + lift * 0.3))], 16)
        j1 = [0.3, 0.6, 0.8]
        me = G.sweep("ant1", pts, lambda tt: seg_radius(tt, j1, 0.007, 0.003, 0.3), sides=6, attr_fn=seg_attr(j1, 0.85), tip=0.004)
        replace_mesh(PARTS, "Antennule%s" % ("R" if s > 0 else "L"), me, M_LEG, body)


def build_mandibles(open_m):
    for s in (-1, 1):
        b0 = Vector((s * 0.045, 0.335, Z0 - 0.012))
        ang = 0.15 + 0.75 * open_m
        d = Vector((s * math.sin(ang) * 0.6, math.cos(ang), -0.05)).normalized()
        tip = b0 + d * 0.085 + Vector((-s * 0.035 * (1 - open_m * 0.6), 0, 0))
        pts = G.bezier(b0, b0 + d * 0.04 + Vector((s * 0.008, 0, 0.004)), tip + Vector((s * 0.02, -0.012, 0)), tip, 12)
        me = G.sweep("mand", pts, lambda tt: (0.017 * (1 - 0.8 * tt) + 0.0025) * (1 + 0.12 * max(0.0, math.sin(tt * 38))),
                     sides=8, section=lambda tt, a: 1.0 - 0.5 * abs(math.sin(a)),
                     attr_fn=lambda tt, a: {"tip": G.smoothstep(0.2, 1.0, tt)}, tip=0.01)
        replace_mesh(PARTS, "Mandible%s" % ("R" if s > 0 else "L"), me, M_ICE, body)


LEGS = []
for s in (-1, 1):
    for i in range(7):
        hy = 0.2 - i * 0.064
        ang = math.radians(-52 + i * 17.5)        # front legs reach forward, rear back
        reach = 0.30 - 0.02 * abs(i - 3) / 3
        hip = Vector((s * 0.11, hy, Z0 - 0.03))
        rest = Vector((s * (0.11 + reach * math.cos(ang)), hy - reach * math.sin(ang), 0.0))
        LEGS.append({"s": s, "i": i, "hip": hip, "rest": rest,
                     "phase": (i * 0.37 + (0.5 if s > 0 else 0.0)) % 1.0, "obj": None})


def build_leg(L, foot, lift=0.0, curl=0.0):
    """Basis, ischium, merus, carpus, propodus, dactylus: tapered segments
    with pinched joint gaps; the knee arches just outside the epimeron."""
    hip = body.matrix_basis @ L["hip"]
    d = foot - hip
    flat = Vector((d.x, d.y, 0))
    out = flat.normalized() if flat.length > 1e-4 else Vector((L["s"], 0, 0))
    reach = flat.length
    k1 = hip + out * (0.42 * reach) + Vector((0, 0, 0.012 + lift * 0.5))
    knee = hip + out * (0.7 * reach) + Vector((0, 0, Z0 - hip.z + body.location.z - 0.005 + lift - 0.06 * curl))
    ankle = hip + out * (0.88 * reach) + Vector((0, 0, 0.5 * (knee.z - hip.z) + 0.5 * lift))
    if curl > 0:
        foot = hip.lerp(foot, 1 - 0.6 * curl) + Vector((0, 0, 0.07 * curl))
        ankle = hip.lerp(ankle, 1 - 0.45 * curl) + Vector((0, 0, 0.07 * curl))
        knee = hip.lerp(knee, 1 - 0.3 * curl) + Vector((0, 0, 0.03 * curl))
    pts = spline([hip, k1, knee, ankle, foot + Vector((0, 0, 0.006))], 44)
    lens = [0.0]
    for a, b in zip(pts, pts[1:]):
        lens.append(lens[-1] + (b - a).length)
    Lt = lens[-1]

    def tat(p):
        best = min(range(len(pts)), key=lambda i: (pts[i] - p).length)
        return lens[best] / Lt
    joints = [tat(k1), tat(knee) - 0.03, tat(knee) + 0.12, tat(ankle), 0.93]
    me = G.sweep("leg", pts, lambda t: seg_radius(t, joints, 0.024, 0.0065, 0.38), sides=10,
                 attr_fn=seg_attr(joints, 0.94), tip=0.012)
    me.materials.append(M_LEG)
    if L["obj"] is None:
        L["obj"] = adaptive(G.obj("Leg", me, None, root))
    else:
        old = L["obj"].data
        L["obj"].data = me
        bpy.data.meshes.remove(old)


def foot_at(L, t):
    ph = (t + L["phase"]) % 1.0
    duty = 0.6
    if ph < duty:
        return L["rest"] + Vector((0, STRIDE * (0.5 - ph / duty) * 0.5, 0))
    u = (ph - duty) / (1 - duty)
    return L["rest"] + Vector((0, STRIDE * (-0.25 + G.smoothstep(0, 1, u) * 0.5), 0.05 * math.sin(math.pi * u)))


# ── glints (mad bite) ──────────────────────────────────────────────────────
def star_mesh(name, r):
    import bmesh
    bm = bmesh.new()
    c = bm.verts.new((0, 0, 0))
    pts = []
    for i in range(8):
        a = math.pi / 4 * i
        rr = r if i % 2 == 0 else r * 0.12
        pts.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), 0)))
    for i in range(8):
        bm.faces.new((c, pts[i], pts[(i + 1) % 8]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


GLINTS = []
for i in range(6):
    o = G.obj("Glint", star_mesh("glint", 0.05), M_GLINT, None)
    o.visible_shadow = False
    GLINTS.append({"o": o, "c": i, "ph": rng.random(), "sz": rng.uniform(0.6, 1.2)})

# corpse shards
SHARDS = []
srng = random.Random(77)
for k in range(16):
    a = srng.uniform(0, 2 * math.pi)
    r = srng.uniform(0.15, 0.5)
    base = Vector((math.cos(a) * r, math.sin(a) * r * 0.9, 0.005))
    axis = Vector((srng.uniform(-1, 1), srng.uniform(-1, 1), srng.uniform(0.05, 0.4)))
    me = crystal_mesh("shard", base, axis, 0.008 + 0.01 * srng.random(), 0.03 + 0.07 * srng.random(), srng, cid=srng.random())
    o = G.obj("Shard", me, M_CR_SMALL, root)
    SHARDS.append(o)

# ── poses ──────────────────────────────────────────────────────────────────
STATE_KNOBS = {
    # pass -> crystal GLOW, emission colour
    "color": (0.22, NEUTRAL_EMIT),
    "glowcalm": (0.75, (1.0, 1.0, 1.0)),
    "glow": (1.0, (1.0, 1.0, 1.0)),
    "shadow": (0.0, NEUTRAL_EMIT),
}
CUR = {"pass": "color", "glint": 0.0}
BROKEN = set()


def knobs(extra=1.0):
    g, col = STATE_KNOBS[CUR["pass"]]
    set_knob("GLOW", g * extra)
    set_knob("ECOL", col)


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, 0)
    corpse = anim == "corpse"
    for o in SHARDS:
        o.hide_render = not corpse
    for i, c in enumerate(CRYSTALS):
        c["o"].hide_render = corpse and c["main"] and i % 3 != 1
    CUR["glint"] = 0.0
    if anim == "run":
        t = f / ANIMS["run"]
        body.location = (0, 0, 0.008 * math.cos(4 * math.pi * t))
        body.rotation_euler = (0.012 * math.sin(4 * math.pi * t), 0.025 * math.sin(2 * math.pi * t), 0.02 * math.sin(2 * math.pi * t))
        pulse = 1.0 + 0.15 * math.sin(2 * math.pi * t)
        knobs(pulse)
        build_antennae(t, 0.0)
        build_mandibles(0.12 + 0.08 * math.sin(4 * math.pi * t))
        bpy.context.view_layer.update()
        for L in LEGS:
            build_leg(L, foot_at(L, t))
    elif anim == "attack":
        t = (f + 0.5) / ANIMS["attack"]
        rear = G.smoothstep(0, 0.38, t) * (1 - G.smoothstep(0.4, 0.55, t))
        lunge = G.smoothstep(0.4, 0.55, t) * (1 - G.smoothstep(0.62, 1.0, t))
        body.location = (0, 0.12 * lunge - 0.04 * rear, 0.05 * rear - 0.01 * lunge)
        body.rotation_euler = (-0.30 * rear + 0.10 * lunge, 0, 0)
        flare = math.exp(-((t - 0.5) / 0.15) ** 2)
        knobs(1.0 + 1.2 * flare)
        CUR["glint"] = flare if CUR["pass"] == "glow" else 0.0
        open_m = min(1.0, rear * 1.4) * (1 - G.smoothstep(0.46, 0.56, t))
        build_antennae(t, rear + 0.5 * lunge, fwd=rear)
        build_mandibles(open_m + 0.08)
        bpy.context.view_layer.update()
        for L in LEGS:
            ft = L["rest"].copy()
            lift = 0.0
            if L["i"] == 0:
                ft = ft + Vector((0, 0.07 * lunge, 0.05 * rear))
                lift = 0.06 * rear
            ft = ft + Vector((0, 0.03 * lunge, 0))
            build_leg(L, ft, lift)
    else:   # corpse: collapsed, rolled a little, legs curled, crystals shattered
        body.location = (0, 0, -0.065)
        body.rotation_euler = (0.06, -0.22, 0.1)
        knobs(0.0)
        build_antennae(0.3, -0.6)
        build_mandibles(0.7)
        bpy.context.view_layer.update()
        for L in LEGS:
            build_leg(L, L["rest"].copy(), 0.0, curl=0.75 + 0.2 * ((L["i"] * 7) % 3) / 2)
    set_knob("GLINT", CUR["glint"])
    for g in GLINTS:
        g["o"].hide_render = CUR["glint"] < 0.05
    bpy.context.view_layer.update()


CAM_ROT = Matrix.Rotation(G.T, 4, "X")


def place_glints(f):
    if CUR["glint"] < 0.05:
        return
    mains = [c for c in CRYSTALS if c["main"]]
    for k, g in enumerate(GLINTS):
        c = mains[(k * 3 + 1) % len(mains)]
        p = body.matrix_world @ c["tip"]
        sz = g["sz"] * SCALE * (0.6 + 0.6 * math.sin(math.pi * ((f * 0.37 + g["ph"]) % 1.0)))
        g["o"].matrix_world = Matrix.Translation(p) @ CAM_ROT @ Matrix.Rotation(g["ph"] * 3, 4, "Z") @ Matrix.Scale(sz, 4)


root.scale = (SCALE, SCALE, SCALE)
W_T, H_T, CY = 3.1, 3.1, 0.32
G.camera(W_T, H_T, CY, FPX * SS)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, H_T, CY, FPX * SS, 0.0))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
json.dump({"stride": STRIDE * SCALE, "scale": SCALE}, open(os.path.join(OUT, "meta.json"), "w"))


def set_pass(ps):
    CUR["pass"] = ps
    kind = "glow" if ps.startswith("glow") else ps
    G.set_pass(kind)
    D.apply_pass_lights(kind)
    D.RIG["rim"].energy = D.RIG["rim"].energy if kind == "color" else 0.0


def render(ps, anim, d, f):
    pose(anim, f)
    nd = 4 if anim == "corpse" else N_DIR
    root.rotation_euler = (0, 0, -2 * math.pi * d / nd)
    bpy.context.view_layer.update()
    place_glints(f)
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


def passes_for(anim):
    if anim == "corpse":
        return ["color", "shadow"]
    return ["color", "glowcalm", "glow", "shadow"]


if JOB == "look":
    dirs = [int(x) for x in (argv[3] if len(argv) > 3 else "2,6").split(",")]
    for ps in ("color", "glowcalm", "glow", "shadow"):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else 32
        for d in dirs:
            render(ps, "run", d, 0)
elif JOB == "preview":
    for ps in ("color", "glowcalm", "glow", "shadow"):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in (0, 2, 5, 10):
            render(ps, "run", d, 0)
        render(ps, "attack", 2, 4)
        if ps in ("color", "shadow"):
            render(ps, "corpse", 1, 0)
elif JOB in ANIMS:
    anim = JOB
    nd = 4 if anim == "corpse" else N_DIR
    for ps in passes_for(anim):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in range(nd):
            for f in range(ANIMS[anim]):
                render(ps, anim, d, f)
        print("PASS", ps, anim, flush=True)
elif JOB == "review":
    import review_scene
    import types
    review_scene.build(types.SimpleNamespace(**globals()), argv[3] if len(argv) > 3 else os.path.join(OUT, "rimecrawler.blend"))
print("ALL_DONE")
