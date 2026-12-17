# Shard Harrier (Aquilo flyer), HD detail pass (see ../../HD-SPEC.md and
# ../../DETAIL-METHOD.md): a glass manta. A ribbed nacre body of overlapping
# dorsal scutes with cephalic lobes; wings of faceted crystal shingles (real
# thickness, a cut crown of lit and shadowed facets, bevels, inner fractures,
# opal fire inside) laid like roof tiles over a dark membrane on a frosted
# leading-edge spar; a long whip tail of bevelled crystal vertebrae ending in
# a blade. It glides about 1.5 tiles up; its shadow falls on the ground plane
# due east (vanilla light), offset by the height.
#
#   blender -b -P harrier.py -- <out_dir> <job> [samples]
# jobs: look <dir> <anim> <frame>   one frame, colour + glow + shadow
#       preview                     run frame 0 in 8 directions, attack 3, corpse
#       review <blend_path>         the review .blend (calm + hunting copies)
#       run | attack | corpse       16 (corpse 4) directions, every frame, all passes
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, canvas-shadow.txt,
# anims.json. Colour sheets 128 px/tile, glow and shadow 64 px/tile.
import bpy, math, sys, os, json, random
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True          # never touch the family folder's __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "aquilo"))   # acommon (family helpers, read only)
import acommon as G
import detail as D

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/harrier-hd"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(os.environ.get("HSAMPLES", "160"))
FPX, SS = 128, 2              # colour sheet px per tile, raw supersampling
SFPX = 64                     # shadow sheet px per tile
N_DIR = 16
ANIMS = {"run": 12, "attack": 6, "corpse": 4}       # user-approved: a 12-frame wingbeat
HEIGHT = 1.7                  # flying height (tiles)
BODY_S = 1.15                 # review 2: the body grows a little, the wings a lot
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
D.vanilla_rig(G)
sc.cycles.max_bounces = 8
sc.cycles.glossy_bounces = 4
# crisp (HD-SPEC): the denoiser guided by albedo and normals, accurate
# prefilter, a tight pixel filter; no DOF, motion blur or glare anywhere
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.filter_width = 1.0
sc.cycles.adaptive_threshold = 0.01
sc.render.use_motion_blur = False
rng = random.Random(31)



def set_pass(kind):
    G.set_pass(kind)
    D.apply_pass_lights(kind)      # key, sky, bounce and the faint rim (detail.py)


# ── palette (sRGB hex -> linear) ───────────────────────────────────────────
# HD-SPEC "Bright colour, never grey": every surface carries a saturated hue;
# darkness only in cavities and shadows. Three palette options (HPALETTE=A|B|C,
# A = the recommendation). All stay mid-value so the key light models every
# facet, and saturated so the in-game mood tints (calm 0.72/0.95/1.0 -> cyan,
# hunt 1/0.68/1 -> violet) keep the hues instead of turning them muddy.
PALETTES = {
    # A: "nacre and ice": periwinkle ice crystal, lavender-blue nacre bones
    #    and body, deep teal membrane
    "A": dict(cr=("#1f3f9a", "#4a78e0", "#8fb8ff", "#d8ecff"), sh=("#2a2f86", "#4a55b8", "#7d88e6", "#cfd6ff"),
              mem=("#0f3a66", "#1f6a9a")),
    # B: "teal shell, lavender crystal"
    "B": dict(cr=("#4a3aa8", "#7a66e0", "#b8a8ff", "#ece4ff"), sh=("#0f5a6a", "#1f8a96", "#4fc0c8", "#c8f6f4"),
              mem=("#3a1f7a", "#5a3aa8")),
    # C: "aurora": cyan crystal on a violet nacre body
    "C": dict(cr=("#126e9a", "#26a8d8", "#7fe0ff", "#dcfaff"), sh=("#4a2a8a", "#7048c0", "#a07ae8", "#ecd8ff"),
              mem=("#1a4a7a", "#2a6aa8")),
}
PALETTE = os.environ.get("HPALETTE", "C")          # user pick (review 2): C, aurora
_P = PALETTES[PALETTE]
CR_DEEP, CR_MID, CR_HI, CR_RIM = (G.hexc(c) for c in _P["cr"])
FROST = G.hexc("#eef6ff")
FROST_SH = G.hexc("#b9d2f0")
SH_D, SH_M, SH_L, SH_WORN = (G.hexc(c) for c in _P["sh"])
MEM_D, MEM_L = (G.hexc(c) for c in _P["mem"])
SH_PIT = tuple(c * 0.35 for c in SH_D)        # pits and crevices: deep, still coloured
# opal fire, Aquilo range: cyan, blue, violet, magenta, rose (no green or
# yellow: they go muddy under the hunting tint)
OPAL = ("#5fe3ff", "#6f8dff", "#a46bff", "#ff5fd8", "#ff7fae", "#8fd0ff")
NEUTRAL_EMIT = (0.86, 0.95, 1.0)
CALM_TINT, HUNT_TINT = (0.72, 0.95, 1.0), (1.0, 0.68, 1.0)      # prototypes' body tints
CALM_GLOW, HUNT_GLOW = (0.25, 0.85, 1.0), (0.72, 0.40, 1.0)     # prototypes' glow tints


# ── material helpers ───────────────────────────────────────────────────────
def knob(b, name, v):
    n = b.n("ShaderNodeValue")
    n.name = name
    n.outputs[0].default_value = v
    return n.outputs[0]


def obj_prop(b, name):
    a = b.n("ShaderNodeAttribute")
    a.attribute_type = "OBJECT"
    a.attribute_name = name
    return a.outputs["Fac"]


def mood(b):
    """Review-file moods: objects with custom props calm / hunt = 1 show the
    in-game body tint and glow colour. Production objects have neither prop:
    neutral colour (the game applies the tints), white glow."""
    calm, hunt = obj_prop(b, "calm"), obj_prop(b, "hunt")
    tint = b.mix(hunt, b.mix(calm, (1, 1, 1), CALM_TINT), HUNT_TINT)
    emit = b.mix(hunt, b.mix(calm, NEUTRAL_EMIT, CALM_GLOW), HUNT_GLOW)
    gain = b.math("ADD", 1.0, b.math("ADD", b.math("MULTIPLY", calm, 3.0), b.math("MULTIPLY", hunt, 6.5)))
    return tint, emit, gain


def view_obj(b):
    """Incoming (towards the camera) in object space: parallax inside crystal."""
    geo = b.n("ShaderNodeNewGeometry")
    vt = b.n("ShaderNodeVectorTransform")
    vt.vector_type = "VECTOR"
    vt.convert_from = "WORLD"
    vt.convert_to = "OBJECT"
    b.l(geo.outputs["Incoming"], vt.inputs[0])
    return vt.outputs[0]


def depth(b, v, inc, d):
    sc_ = b.n("ShaderNodeVectorMath")
    sc_.operation = "SCALE"
    b.l(inc, sc_.inputs[0])
    sc_.inputs["Scale"].default_value = -d
    ad = b.n("ShaderNodeVectorMath")
    ad.operation = "ADD"
    b.l(v, ad.inputs[0])
    b.l(sc_.outputs[0], ad.inputs[1])
    return ad.outputs[0]


def opal_fire(b, v, scale=11.0):
    """Opal play-of-colour cells inside the crystal: a per-cell hue shifted by
    Fresnel, and a window so only some cells flash in any one view."""
    warp = b.mix(0.35, v, b.noise(v, 3.0, 2, 0.5, 1.0).outputs["Color"])
    vo = b.voronoi(warp, scale, "F1")
    cell = b.n("ShaderNodeSeparateColor")
    b.l(vo.outputs["Color"], cell.inputs[0])
    fr = b.n("ShaderNodeFresnel", IOR=1.45)
    h = b.math("FRACT", b.math("ADD", cell.outputs[0], b.math("MULTIPLY", fr.outputs["Fac"], 2.0)))
    stops = [(i / len(OPAL), G.hexc(c)) for i, c in enumerate(OPAL)] + [(1.0, G.hexc(OPAL[0]))]
    spec = b.ramp(h, stops)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    win = b.math("FRACT", b.math("ADD", cell.outputs[1], b.math("MULTIPLY", lw.outputs["Facing"], 1.4)))
    flash = b.math("MULTIPLY", b.maprange(win, 0.35, 0.68), b.maprange(win, 1.0, 0.8))
    # soft-cored cells: brightest in the middle of a cell, dark seams between
    core = b.math("POWER", b.maprange(vo.outputs["Distance"], 0.6, 0.0), 1.5)
    flash = b.math("MINIMUM", b.math("MULTIPLY", b.math("MULTIPLY", flash, core), 3.0), 1.0)
    return spec, flash


def cleavage(b, p, seed, rot, freq, width):
    """Parallel straight crack lines: distance to the nearest plane of a
    family at angle (seed * 2 pi + rot) around z, tilted a little in z."""
    th = b.math("ADD", b.math("MULTIPLY", seed, 2 * math.pi), rot)
    cmb = b.n("ShaderNodeCombineXYZ")
    b.l(b.math("COSINE", th), cmb.inputs[0])
    b.l(b.math("SINE", th), cmb.inputs[1])
    cmb.inputs[2].default_value = 0.35
    dot = b.n("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    b.l(p, dot.inputs[0])
    b.l(cmb.outputs[0], dot.inputs[1])
    q = b.math("FRACT", b.math("ADD", b.math("MULTIPLY", dot.outputs["Value"], freq), b.math("MULTIPLY", seed, 3.7)))
    dist = b.math("DIVIDE", b.math("ABSOLUTE", b.math("SUBTRACT", q, 0.5)), freq)
    return b.maprange(dist, width, width * 0.25)


# ── materials ──────────────────────────────────────────────────────────────
GLOW_KNOBS = []


def m_crystal():
    """Crystal plates (wing shingles, crest, barb)."""
    b = G.NB("Crystal")
    v = b.coords(1.0)
    g = knob(b, "GLOW", 1.0)
    GLOW_KNOBS.append(g)
    tint, emit_col, gain = mood(b)
    edge = b.attr("edge")        # 0 table centre .. 1 girdle rim
    front = b.attr("front")      # -1 rear tip .. +1 front (plate-local)
    lead = b.attr("lead")        # 1 leading-edge row .. 0 trailing
    seed = b.attr("seed")
    inc = view_obj(b)
    vs = b.n("ShaderNodeVectorMath")
    vs.operation = "ADD"
    b.l(v, vs.inputs[0])
    cmb = b.n("ShaderNodeCombineXYZ")
    b.l(b.math("MULTIPLY", seed, 37.0), cmb.inputs[0])
    b.l(b.math("MULTIPLY", seed, 11.0), cmb.inputs[1])
    b.l(cmb.outputs[0], vs.inputs[1])
    vseed = vs.outputs[0]                     # per-plate offset coords
    p1 = depth(b, vseed, inc, 0.010)
    p2 = depth(b, vseed, inc, 0.022)
    # body of the crystal: deep in the middle of each plate, lighter to its
    # rim (internal reflection), streaked by a slow noise
    tone = b.noise(p1, 14.0, 3, 0.5, 0.4)
    t = b.math("ADD", b.math("MULTIPLY", edge, 0.2), b.math("MULTIPLY", tone.outputs["Fac"], 0.8))
    base = b.ramp(t, [(0.2, CR_DEEP), (0.5, CR_MID), (0.85, CR_HI)])
    hue = b.ramp(seed, [(0.0, G.hexc("#2b6f93")), (0.5, CR_MID), (1.0, G.hexc("#5a3f99"))])
    base = b.mix(0.35, base, hue)
    # inner fractures: two layers of planar-looking cracks seen through the
    # top facet (parallax), pale and a little emissive
    # straight cleavage planes (crystals break flat), one set per depth,
    # each at its own angle per plate, broken up so a plate shows one or two
    c1 = cleavage(b, p1, seed, 0.0, 6.0, 0.0055)
    c2 = cleavage(b, p2, seed, 1.9, 4.5, 0.0045)
    brk = b.maprange(b.noise(vseed, 9.0, 2, 0.5).outputs["Fac"], 0.42, 0.56)
    crack = b.math("MULTIPLY", b.math("MAXIMUM", c1, b.math("MULTIPLY", c2, 0.7)), brk)
    crack = b.math("MULTIPLY", crack, b.maprange(edge, 0.95, 0.55))      # not on the rim bevel
    base = b.mix(b.math("MULTIPLY", crack, 0.55), base, CR_RIM)
    # opal fire deep inside
    spec, flash = opal_fire(b, depth(b, vseed, inc, 0.016), 10.0)
    base = b.mix(b.math("MULTIPLY", flash, 0.3), base, spec)
    # nacre toward grazing facets (hard plates only: sheen rule)
    base = G.pearl(b, v, base, 0.16, 5.0, blend=0.4)
    # bevel rim: brighter, prismatic
    rim = b.math("POWER", b.maprange(edge, 0.82, 1.0), 1.5)
    base = b.mix(b.math("MULTIPLY", rim, 0.3), base, CR_RIM)
    base = G.prism_rim(b, base, 0.22)
    # frost: on the leading-edge plates' front edges, and in the low parts
    up = D.up_facing(b, 0.2, 0.8)
    fz = b.noise(v, 70.0, 3, 0.6)
    gran = b.voronoi(v, 260.0, "F1").outputs["Distance"]
    fmask = b.math("ADD", b.math("MULTIPLY", lead, 0.75), b.math("MULTIPLY", front, 0.45))
    fmask = b.math("ADD", fmask, b.math("MULTIPLY", edge, 0.25))
    fmask = b.math("ADD", fmask, b.math("MULTIPLY", fz.outputs["Fac"], 0.55))
    frost = b.maprange(fmask, 1.0, 1.2)
    frost = b.math("MULTIPLY", frost, b.math("ADD", 0.35, b.math("MULTIPLY", up, 0.65)))
    # cavity: darken where plates overlap, and catch rime there
    cav = D.cavity(b, 0.035)
    occl = b.maprange(cav, 0.25, 1.0, 0.35, 1.0)
    rime = b.math("MULTIPLY", b.maprange(cav, 0.55, 0.25), b.math("MULTIPLY", up, b.maprange(fz.outputs["Fac"], 0.45, 0.6)))
    frost = b.math("MAXIMUM", frost, b.math("MULTIPLY", rime, 0.8))
    base = b.mix(frost, base, b.mix(up, FROST_SH, FROST))
    base = b.mix(1.0, base, b.mix(occl, (0, 0, 0), (1, 1, 1)), "MULTIPLY")
    base = b.mix(1.0, base, tint, "MULTIPLY")
    b.set("Base Color", base)
    # roughness: polished facets (crisp glints), frosted where rimed
    rough = b.maprange(b.noise(v, 30.0, 3).outputs["Fac"], 0.3, 0.7, 0.05, 0.14)
    rough = D_smix(b, frost, rough, b.maprange(gran, 0.1, 0.5, 0.2, 0.8))
    b.set("Roughness", rough)
    b.set("Specular IOR Level", 0.55)
    b.set("Coat Weight", b.math("MULTIPLY", b.math("SUBTRACT", 1.0, frost), 0.35))
    b.set("Coat Roughness", 0.03)
    D.film_masked(b, v, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, frost), 0.85), 260.0, 380.0, 4.0)
    bump = b.math("ADD", b.math("MULTIPLY", gran, frost), b.math("MULTIPLY", crack, -0.4))
    scr = b.n("ShaderNodeTexWave", Scale=180.0, Distortion=14.0, Detail=3.0, **{"Detail Scale": 2.0})
    scr.wave_type = "BANDS"
    b.l(vseed, scr.inputs["Vector"])
    scratch = b.maprange(scr.outputs["Fac"], 0.92, 1.0)
    pit = b.maprange(b.voronoi(vseed, 140.0, "F1").outputs["Distance"], 0.12, 0.0)
    fine = b.math("ADD", b.math("MULTIPLY", scratch, -0.15), b.math("MULTIPLY", pit, -0.25))
    bump = b.math("ADD", bump, b.math("MULTIPLY", fine, b.math("SUBTRACT", 1.0, frost)))
    rough = b.math("ADD", rough, b.math("MULTIPLY", b.math("ADD", scratch, pit), 0.12))
    b.set("Roughness", rough)
    b.set("Normal", b.bump(bump, 0.25, 0.003))
    # glow: fractures, opal fire, a thin rim; never on frost
    heart = b.math("MULTIPLY", b.math("POWER", b.maprange(edge, 0.7, 0.0), 2.0), b.maprange(tone.outputs["Fac"], 0.35, 0.65, 0.3, 1.0))
    s = b.math("ADD", b.math("MULTIPLY", crack, 1.3), b.math("MULTIPLY", flash, 1.6))
    s = b.math("ADD", s, b.math("MULTIPLY", heart, 0.8))
    s = b.math("MULTIPLY", s, b.math("SUBTRACT", 1.0, frost))
    b.emit(emit_col, b.math("MULTIPLY", b.math("MULTIPLY", s, g), gain))
    return b.done()


def D_smix(b, fac, a, c):
    """float lerp a -> c by fac (a, c socket or number)."""
    return b.math("ADD", a, b.math("MULTIPLY", fac, b.math("SUBTRACT", c, a)))


def m_shell():
    """Nacre shell: dorsal scutes, cephalic lobes, spar, fin rays, tail
    vertebrae. Dark slate navy with mother-of-pearl toward grazing angles.
    Relief at three scales as true displacement (HD-SPEC: bump alone reads
    flat): growth ridges and chipped rims (medium), pits (medium), grain
    (fine) on top of the modelled scutes and vertebrae (large). Value from
    near-black pits and crevices to bright chipped nacre; roughness from
    polished nacre to dusty rime."""
    b = G.NB("Shell")
    v = b.coords(1.0)
    tint, _, _ = mood(b)
    edge = b.attr("edge")        # distance to the part's border (units); 0 = rim
    fr = b.attr("frost")         # 1 on the leading-edge spar
    n1 = b.noise(v, 22.0, 5, 0.6)
    base = b.ramp(n1.outputs["Fac"], [(0.3, SH_D), (0.55, SH_M), (0.8, SH_L)])
    # growth ridges of nacre across the scutes
    gl = b.n("ShaderNodeTexWave", Scale=26.0, Distortion=9.0, Detail=4.0, **{"Detail Roughness": 0.6})
    gl.wave_type = "BANDS"
    gl.bands_direction = "Y"
    b.l(v, gl.inputs["Vector"])
    ridge = b.math("MULTIPLY", b.math("POWER", gl.outputs["Fac"], 3.0), b.maprange(b.noise(v, 6.0, 2).outputs["Fac"], 0.35, 0.65))
    base = b.mix(b.math("MULTIPLY", ridge, 0.3), base, SH_L)
    # chipped rims and scattered chips: bright fractured nacre
    chipn = b.noise(v, 70.0, 3, 0.6)
    rimwear = b.math("MULTIPLY", b.maprange(edge, 0.02, 0.005), b.maprange(chipn.outputs["Fac"], 0.36, 0.5))
    cells = b.voronoi(b.mix(0.3, v, b.noise(v, 30.0, 2).outputs["Color"]), 48.0, "F1")
    cellv = b.n("ShaderNodeSeparateColor")
    b.l(cells.outputs["Color"], cellv.inputs[0])
    spot = b.math("MULTIPLY", b.maprange(cellv.outputs[0], 0.86, 0.9), b.maprange(cells.outputs["Distance"], 0.42, 0.3))
    wear = b.math("MINIMUM", b.math("ADD", rimwear, spot), 1.0)
    # pits, clustered
    pits = b.math("MULTIPLY", b.maprange(b.voronoi(v, 90.0, "F1").outputs["Distance"], 0.2, 0.04),
                  b.maprange(b.noise(v, 8.0, 2).outputs["Fac"], 0.42, 0.58))
    base = b.mix(b.math("MULTIPLY", pits, 0.85), base, SH_PIT)
    base = b.mix(wear, base, SH_WORN)
    base = G.pearl(b, v, base, 0.3, 4.0, blend=0.45)
    cav = D.cavity(b, 0.04)
    up = D.up_facing(b, 0.3, 0.85)
    fz = b.noise(v, 70.0, 3, 0.6)
    gran = b.voronoi(v, 260.0, "F1").outputs["Distance"]
    rime = b.math("MULTIPLY", b.maprange(cav, 0.6, 0.25), b.math("MULTIPLY", up, b.maprange(fz.outputs["Fac"], 0.42, 0.58)))
    spar = b.math("MULTIPLY", fr, b.math("MULTIPLY", b.maprange(fz.outputs["Fac"], 0.46, 0.6), b.math("ADD", 0.25, b.math("MULTIPLY", up, 0.75))))
    frost = b.math("MINIMUM", b.math("ADD", rime, spar), 1.0)
    base = b.mix(frost, base, b.mix(up, FROST_SH, FROST))
    base = b.mix(1.0, base, b.mix(b.maprange(cav, 0.15, 1.0, 0.3, 1.0), (0, 0, 0), (1, 1, 1)), "MULTIPLY")
    base = b.mix(1.0, base, tint, "MULTIPLY")
    b.set("Base Color", base)
    rough = b.maprange(n1.outputs["Fac"], 0.3, 0.7, 0.1, 0.3)
    rough = D_smix(b, pits, rough, 0.7)
    rough = D_smix(b, wear, rough, 0.55)
    rough = D_smix(b, frost, rough, b.maprange(gran, 0.1, 0.5, 0.15, 0.85))
    b.set("Roughness", rough)
    b.set("Coat Weight", b.math("MULTIPLY", b.math("SUBTRACT", 1.0, b.math("MAXIMUM", frost, wear)), 0.6))
    b.set("Coat Roughness", 0.05)
    D.film_masked(b, v, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, b.math("MAXIMUM", frost, wear)), 0.7), 240.0, 360.0, 3.0)
    grain = b.noise(v, 420.0, 2, 0.5).outputs["Fac"]
    # true displacement for the medium relief, bump for the finest grain
    h = b.math("ADD", 0.5, b.math("MULTIPLY", ridge, 0.3))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", pits, 0.7))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", wear, 0.45))
    h = b.math("ADD", h, b.math("MULTIPLY", gran, b.math("MULTIPLY", frost, 0.4)))
    disp = b.n("ShaderNodeDisplacement", Midlevel=0.5, Scale=0.0045)
    b.l(h, disp.inputs["Height"])
    b.l(disp.outputs[0], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"
    b.set("Normal", b.bump(b.math("MULTIPLY", grain, 0.25), 0.2, 0.002))
    return b.done()


def subdiv(o, levels=2, simple=True):
    """Render subdivision so the material's true displacement has vertices."""
    m = o.modifiers.new("disp_sub", "SUBSURF")
    m.subdivision_type = "SIMPLE" if simple else "CATMULL_CLARK"
    m.levels = 0
    m.render_levels = levels
    return m


def m_membrane():
    b = G.NB("Membrane")
    v = b.coords(1.0)
    tint, _, _ = mood(b)
    rays = b.attr("ray")         # 0..1 across the radial fin rays
    n = b.noise(v, 16.0, 4)
    base = b.ramp(n.outputs["Fac"], [(0.3, MEM_D), (0.8, MEM_L)])
    ridge = b.math("POWER", b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", rays, math.pi * 9))), 3.0)
    base = b.mix(b.math("MULTIPLY", ridge, 0.35), base, SH_L)
    base = G.pearl(b, v, base, 0.25, 6.0, blend=0.5)
    cav = D.cavity(b, 0.04)
    base = b.mix(1.0, base, b.mix(b.maprange(cav, 0.2, 1.0, 0.35, 1.0), (0, 0, 0), (1, 1, 1)), "MULTIPLY")
    base = b.mix(1.0, base, tint, "MULTIPLY")
    b.set("Base Color", base)
    b.set("Roughness", 0.42)
    b.set("Normal", b.bump(ridge, 0.3, 0.004))
    return b.done()


def m_eye():
    b = G.NB("Eyes")
    g = knob(b, "GLOW", 1.0)
    GLOW_KNOBS.append(g)
    _, emit_col, gain = mood(b)
    b.set("Base Color", (0.03, 0.06, 0.1))
    b.set("Roughness", 0.05)
    b.set("Coat Weight", 1.0)
    b.emit(emit_col, b.math("MULTIPLY", b.math("MULTIPLY", g, 4.0), gain))
    return b.done()


def m_trail():
    """Frost glitter streaming off the wing tips: glow pass only."""
    b = G.NB("Glitter")
    g = knob(b, "GLOW", 1.0)
    GLOW_KNOBS.append(g)
    _, emit_col, gain = mood(b)
    b.set("Base Color", (0, 0, 0))
    b.emit(emit_col, b.math("MULTIPLY", b.math("MULTIPLY", g, 2.0), gain))
    return b.done()


M_CR, M_SH, M_MEM, M_EYE, M_TR = m_crystal(), m_shell(), m_membrane(), m_eye(), m_trail()

root = bpy.data.objects.new("Harrier", None)
G.link(root, creature=False)
body = bpy.data.objects.new("Body", None)
G.link(body, creature=False)
body.parent = root
body.scale = (BODY_S, BODY_S, BODY_S)


def child(name, me, mat, parent=None, flat=False):
    o = G.obj(name, me, mat, parent or body)
    if flat:
        for p in o.data.polygons:
            p.use_smooth = False
    return o


def set_mesh(o, me, mat):
    me.materials.append(mat)
    old = o.data
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


def add_attr(me, name, val):
    if name not in me.attributes:
        G.set_attrs(me, {name: [val] * len(me.vertices)})


# ── crystal shingle mesh ───────────────────────────────────────────────────
def shingle_mesh(name, L, W, H, T, r, lead=0.0):
    """A cut crystal shingle in its own frame (+y = front, rear tip at -y):
    flat base (z = 0), a vertical girdle T tall, and a crown of facets rising
    H to a table, so the key light lights the west facets and leaves the east
    ones in shadow. Attributes: edge (0 table .. 1 girdle), front (-1..1),
    lead, seed."""
    import bmesh
    out = [(-0.17, 0.44), (-0.5, 0.14), (-0.44, -0.18), (-0.2, -0.44), (0.0, -0.6),
           (0.2, -0.44), (0.44, -0.18), (0.5, 0.14), (0.17, 0.44)]
    out = [(x * W * r.uniform(0.92, 1.08), y * L * r.uniform(0.93, 1.07)) for x, y in out]
    cx, cy = 0.02 * W * r.uniform(-1, 1), -0.05 * L
    tab = [(cx + (x - cx) * 0.13, cy + (y - cy) * 0.55) for x, y in out]
    bm = bmesh.new()
    vals = {"edge": [], "front": []}

    def vert(x, y, z, e):
        vals["edge"].append(e)
        vals["front"].append(max(-1.0, min(1.0, y / (0.5 * L))))
        return bm.verts.new((x, y, z))

    n = len(out)
    ridge = H * 1.0
    bot = [vert(x, y, 0.0, 1.0) for x, y in out]
    gird = [vert(x, y, T, 1.0) for x, y in out]
    # table: slightly ridged along the plate's long axis (a keel), tilted up
    # toward the rear like a roof tile's lip
    top = [vert(x, y, T + ridge * (1.0 - 0.35 * abs(y - cy) / (0.3 * L)) + 0.12 * H * (-y / L), 0.0) for x, y in tab]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[j], bot[i], gird[i], gird[j]))
        bm.faces.new((gird[i], top[i], top[j], gird[j]))
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    nv = len(me.vertices)
    G.set_attrs(me, {"edge": vals["edge"], "front": vals["front"], "lead": [lead] * nv, "seed": [r.random()] * nv})
    for p in me.polygons:
        p.use_smooth = False
    return me


def bevel_mod(o, w, seg=1, angle=25):
    m = o.modifiers.new("bevel", "BEVEL")
    m.width = w
    m.segments = seg
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = False
    return m


# ── body: a manta disc of overlapping dorsal scutes ────────────────────────
Y_HEAD, Y_TAIL = 0.43, -0.47


def hw(y):
    s = max(0.0, min(1.0, (Y_HEAD - y) / (Y_HEAD - Y_TAIL)))
    return 0.255 * math.sin(math.pi * s) ** 0.55 * (1 - 0.32 * s) + 0.012


def hh(y):
    s = max(0.0, min(1.0, (Y_HEAD - y) / (Y_HEAD - Y_TAIL)))
    return 0.10 * math.sin(math.pi * s) ** 0.6 + 0.004


def core_fn(u, v):
    a = 2 * math.pi * u
    y = Y_HEAD - (Y_HEAD - Y_TAIL) * v
    x = hw(y) * math.cos(a)
    sa = math.sin(a)
    z = hh(y) * sa * (1.0 if sa > 0 else 0.5)
    return Vector((x, y, z)), {"edge": 0.05, "ray": 0.0, "frost": 0.0}


CORE = child("Body_core", G.grid_mesh("Body_core", 40, 30, core_fn, wrap_u=True), M_SH)
s_ = CORE.modifiers.new("s", "SUBSURF")
s_.levels = 1
s_.render_levels = 3


def top_z(x, y):
    w = hw(y)
    q = max(0.0, 1 - (x / w) ** 2)
    keel = 0.012 * math.exp(-(x / 0.035) ** 2) * (hh(y) / 0.10)
    return hh(y) * math.sqrt(q) + keel


# scute borders at equal arc length (DETAIL-METHOD: equal t squeezes the ends)
NSC = 7
BORD = [Y_HEAD - 0.02 - (Y_HEAD - Y_TAIL - 0.05) * (1 - math.cos(math.pi * (0.04 + 0.92 * q))) / 2 for q in [k / NSC for k in range(NSC + 1)]]


def scute_fn(k):
    y0, y1 = BORD[k] + 0.012, BORD[k + 1] - 0.022          # overlap the next scute

    def fn(u, v):
        y = y0 + (y1 - y0) * v
        x = (2 * u - 1) * hw(y) * 0.9
        # roof tile: rises from a tucked front to a rolled rear lip
        lift = 0.004 + 0.024 * v ** 0.85 - 0.010 * G.smoothstep(0.86, 1.0, v)
        # transverse rib: a raised band across the middle of each scute
        rib = 0.006 * math.exp(-((v - 0.45) / 0.18) ** 2)
        z = top_z(x, y) + lift + rib - 0.012 * abs(2 * u - 1) ** 3
        return Vector((x, y, z)), {"ray": 0.0, "frost": 0.0}
    return fn


SCUTES = [D.shell(G, "Body_scute_%d" % k, 30, 14, scute_fn(k), M_SH, body, thick=0.013, bevel=0.004) for k in range(NSC)]
for o in SCUTES:
    subdiv(o, 2)

# dorsal crest: a short row of crystals along the keel
CREST = []
for i in range(5):
    y = 0.24 - 0.13 * i
    me = G.prism_mesh("Crest", Vector((0, 0, 0)), Vector((0, -0.75, 1)), 0.020 - 0.002 * i, 0.10 - 0.012 * i, sides=6, tip=0.42, rng=rng, attr="edge")
    add_attr(me, "front", 0.0)
    add_attr(me, "lead", 0.0)
    add_attr(me, "seed", rng.random())
    o = child("Crest_%d" % i, me, M_CR, flat=True)
    bevel_mod(o, 0.003)
    o.location = (0, y, top_z(0, y) + 0.02)
    CREST.append(o)

# eyes on the flanks of the head
for s in (-1, 1):
    e = child("Eye", G.grid_mesh("Eye", 12, 8, lambda u, v: (Vector((0.024 * math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                                    0.024 * math.sin(math.pi * v) * math.sin(2 * math.pi * u),
                                                                    0.024 * math.cos(math.pi * v))), {}), cap0=True, cap1=True), M_EYE)
    e.location = (s * 0.17, 0.30, 0.035)


# ── wings: a dragon-wing frame under crystal plates ────────────────────────
# Review 1 verdict: "wingspan could be much bigger, which flap like little
# dragon wings". Each wing is a bat/dragon frame: a strong leading arm
# (humerus, elbow, forearm, wrist with a crystal thumb claw) and four finger
# spars fanning from the wrist. Crystal-plated membrane is stretched between
# the bones in panels (inner panel arm-to-body, three finger panels), with a
# scalloped free trailing edge. The bones ride on top of the plates.
#
# The frame is laid out flat for the right wing (x out, y forward, local
# body units: x BODY_S for tiles), folded in 2D, then bent up or down about
# the shoulder with the outer wing lagging (bend()), and mirrored for the left.
S0 = Vector((0.20, 0.16))
E0 = Vector((0.62, 0.36))
W0 = Vector((1.02, 0.30))
F0 = [Vector((1.70, -0.32)), Vector((1.40, -0.80)), Vector((0.99, -0.97)), Vector((0.60, -0.82))]
B0 = Vector((0.21, -0.42))
SCALLOP = 0.24


def rot2(v, a):
    c, s_ = math.cos(a), math.sin(a)
    return Vector((v.x * c - v.y * s_, v.x * s_ + v.y * c))


def skeleton(fold):
    """Joint positions (2D) for a fold 0 (spread) .. 1 (folded back)."""
    S = S0.copy()
    E = S + rot2(E0 - S0, -0.25 * fold)
    W = E + rot2(W0 - E0, -0.75 * fold)
    F = []
    for k, f0 in enumerate(F0):
        ang = -fold * (0.95 + 0.45 * (3 - k) / 3)
        d = rot2(f0 - W0, ang)
        F.append(W + d * (1 - 0.12 * fold))
    return {"S": S, "E": E, "W": W, "F": F, "B": B0.copy()}


def finger_pt(K, k, s):
    """Point at s (0 wrist .. 1 tip) along finger k, bowed backward."""
    W, T = K["W"], K["F"][k]
    d = T - W
    perp = Vector((d.y, -d.x)).normalized()       # to the right of the finger = backward
    return W + d * s + perp * (0.05 * math.sin(math.pi * s) * d.length * 0.35)


def arm_pt(K, s):
    """Leading arm S -> E -> W at s 0..1 (by segment length)."""
    a = (K["E"] - K["S"]).length
    b = (K["W"] - K["E"]).length
    q = s * (a + b)
    if q <= a:
        return K["S"].lerp(K["E"], q / a)
    return K["E"].lerp(K["W"], (q - a) / b)


def panel_pt(K, p, s, w):
    """Membrane point of panel p at (s, w): p 0 = inner panel (arm .. body,
    s from the body out to finger 4), p 1..3 = between fingers p-1 and p (s
    from the wrist out). w 0 = the leading side, 1 = the trailing side."""
    W = K["W"]
    if p == 0:
        c0 = arm_pt(K, s)
        tr = K["B"].lerp(K["F"][3], s)
        c1 = tr + (W - tr) * (SCALLOP * math.sin(math.pi * s))
        q = c0.lerp(c1, w)
        sag = 0.035 * math.sin(math.pi * w) * math.sin(math.pi * min(1.0, s * 1.2))
    else:
        c0, c1 = finger_pt(K, p - 1, s), finger_pt(K, p, s)
        q = c0.lerp(c1, w)
        q = q + (W - q) * (SCALLOP * math.sin(math.pi * w) * s ** 4)
        sag = 0.035 * math.sin(math.pi * w) * s
    return Vector((q.x, q.y, -sag))


class Bend:
    """Wing bend about the shoulder line (x = S.x): angle th1 at the root,
    th1 + th2 past the wrist (the outer wing lags in the stroke)."""

    def __init__(self, th1, th2, x0=0.20):
        self.x0 = x0
        self.n = 260
        self.step = 0.01
        self.ang, self.X, self.Z = [], [0.0], [0.0]
        for i in range(self.n + 1):
            d = i * self.step
            self.ang.append(th1 + th2 * G.smoothstep(0.45, 1.45, d))
        for i in range(1, self.n + 1):
            a = 0.5 * (self.ang[i] + self.ang[i - 1])
            self.X.append(self.X[-1] + self.step * math.cos(a))
            self.Z.append(self.Z[-1] + self.step * math.sin(a))

    def __call__(self, p, s=1):
        d = max(0.0, p.x - self.x0)
        f = min(self.n - 1e-6, d / self.step)
        i = int(f)
        t = f - i
        a = self.ang[i] + (self.ang[i + 1] - self.ang[i]) * t
        X = self.X[i] + (self.X[i + 1] - self.X[i]) * t
        Z = self.Z[i] + (self.Z[i + 1] - self.Z[i]) * t
        z = p.z if len(p) > 2 else 0.0
        return Vector((s * (self.x0 + X - z * math.sin(a)), p.y, Z + z * math.cos(a)))


def mapped_frame(Bd, s, p, du, dv):
    """Bend a flat point and two flat tangents; return position, du, dv, normal."""
    e = 0.004
    a = Bd(p, s)
    u = (Bd(p + du * e, s) - a).normalized()
    v = (Bd(p + dv * e, s) - a).normalized()
    n = u.cross(v).normalized()
    if n.z < 0:
        n = -n
    return a, u, v, n


def flat3(v2, z=0.0):
    return Vector((v2.x, v2.y, z))


# plates: laid out on the spread wing, re-placed every frame from (panel, s, w)
PLATES = []
K_SPREAD = skeleton(0.0)
for s in (-1, 1):
    seed0 = 1000 + s * 97
    for p in range(4):
        if p == 0:
            nrow, lp, wp = 7, 0.27, 0.20
        else:
            nrow, lp, wp = 6, 0.25 - 0.02 * p, 0.19 - 0.015 * p
        for ri in range(nrow):
            sv = (0.06 + 0.86 * (ri + 0.5) / nrow) if p == 0 else (0.13 + 0.76 * (ri + 0.5) / nrow)
            # plates across: as many as the panel's local width needs
            a_ = panel_pt(K_SPREAD, p, sv, 0.0)
            b_ = panel_pt(K_SPREAD, p, sv, 1.0)
            width = (a_ - b_).length
            n = max(1, int(round(width / (0.62 * wp))))
            for k in range(n):
                off = 0.5 if (ri % 2 and n > 1) else 0.0
                wv = 0.16 + 0.68 * (k + off) / (n - 1 + off) if n > 1 else 0.5
                r = random.Random(seed0 + p * 1009 + ri * 31 + k)
                L, Wd = lp * r.uniform(0.86, 1.16), wp * r.uniform(0.85, 1.15)
                lead = max(0.0, 1.0 - wv * 3.0) if p in (0, 1) else 0.0
                me = shingle_mesh("Plate", L, Wd, 0.028 * r.uniform(0.8, 1.3), 0.016, r, lead=lead)
                o = child("Plate_%s_p%d_%d_%d" % ("L" if s < 0 else "R", p, ri, k), me, M_CR, flat=True)
                bevel_mod(o, 0.005)
                PLATES.append({"o": o, "s": s, "p": p, "sv": sv + r.uniform(-0.015, 0.015), "w": wv,
                               "tilt": r.uniform(-0.2, 0.2), "pitch": r.uniform(0.14, 0.24)})

# frost shards along the leading edge (arm and first finger), a thumb claw
SHARDS = []
for s in (-1, 1):
    r = random.Random(4000 + s)
    for i in range(16):
        q = 0.08 + 0.88 * i / 15 + r.uniform(-0.015, 0.015)
        ln = (0.085 - 0.03 * q) * r.uniform(0.7, 1.25)
        me = G.prism_mesh("Frost_shard", Vector((0, 0, 0)), Vector((0, 1, 0)), ln * 0.2, ln, sides=5, tip=0.55, rng=r, attr="edge")
        add_attr(me, "front", 1.0)
        add_attr(me, "lead", 1.0)
        add_attr(me, "seed", r.random())
        o = child("Frost_shard_%s_%d" % ("L" if s < 0 else "R", i), me, M_CR, flat=True)
        bevel_mod(o, 0.002)
        SHARDS.append({"o": o, "s": s, "q": q, "yaw": r.uniform(-0.4, 0.3), "up": r.uniform(0.2, 0.6)})
CLAWS = {}
for s in (-1, 1):
    me = G.prism_mesh("Thumb_claw", Vector((0, 0, 0)), Vector((0, 1, 0)), 0.026, 0.16, sides=6, tip=0.6, rng=random.Random(9 + s), attr="edge")
    add_attr(me, "front", 1.0)
    add_attr(me, "lead", 0.6)
    add_attr(me, "seed", 0.3)
    CLAWS[s] = child("Thumb_claw_" + ("L" if s < 0 else "R"), me, M_CR, flat=True)
    bevel_mod(CLAWS[s], 0.003)


def lead_pt(K, q):
    """The leading edge S -> E -> W -> finger 1 tip at q 0..1."""
    la = (K["E"] - K["S"]).length + (K["W"] - K["E"]).length
    lf = (K["F"][0] - K["W"]).length
    x = q * (la + lf)
    if x <= la:
        return arm_pt(K, x / la)
    return finger_pt(K, 0, (x - la) / lf)


MEMS, SPARS, TRAILS = {}, {}, {}


def bone_mesh(pts2, rad, Bd, s, name, frost=0.0, lift=0.05, knobs=()):
    pts = [Bd(flat3(p, lift), s) for p in pts2]
    n = len(pts)

    def r(t):
        k = 1.0
        for kt in knobs:
            k += 0.45 * math.exp(-((t - kt) / 0.035) ** 2)
        return rad(t) * k
    return G.sweep(name, pts, r, sides=12, attr_fn=lambda t, a: {"edge": 0.03, "frost": frost, "ray": 0.0}, tip=rad(1.0) * 2.5)


def build_wing(s, P, glitter):
    K = skeleton(P["fold"])
    Bd = Bend(P["th1"], P["th2"])
    sd = "L" if s < 0 else "R"
    # membrane panels
    for p in range(4):
        nu, nv = 20, 10

        def fn(u, v, p=p):
            q = panel_pt(K, p, u, v)
            return Bd(q - Vector((0, 0, 0.006)), s), {"ray": u, "edge": 0.05, "frost": 0.0}
        me = G.grid_mesh("Wing_membrane", nu, nv, fn, wrap_u=False)
        key = (s, p)
        if key not in MEMS:
            me.materials.append(M_MEM)
            MEMS[key] = child("Wing_membrane_%s_%d" % (sd, p), me, None)
            so = MEMS[key].modifiers.new("t", "SOLIDIFY")
            so.thickness = 0.014
            so.offset = 0.0
        else:
            set_mesh(MEMS[key], me, M_MEM)
    # bones: arm (humerus + forearm), four fingers
    bones = [("arm", [arm_pt(K, i / 24) for i in range(25)], lambda t: 0.048 * (1 - 0.3 * t) + 0.012, 1.0,
              ((K["E"] - K["S"]).length / ((K["E"] - K["S"]).length + (K["W"] - K["E"]).length), 1.0))]
    for k in range(4):
        # fingers run past the membrane corner into a bare crystal-tipped point
        bones.append(("finger%d" % k, [finger_pt(K, k, 1.1 * i / 22) for i in range(23)],
                      (lambda t, k=k: (0.034 - 0.005 * k) * (1 - 0.72 * t) + 0.005), 1.0 if k == 0 else 0.0, (0.0, 0.44)))
    for name, pts2, rad, fr, kn in bones:
        me = bone_mesh(pts2, rad, Bd, s, "Wing_bone", fr, knobs=kn)
        key = (s, name)
        if key not in SPARS:
            me.materials.append(M_SH)
            SPARS[key] = child("Wing_%s_%s" % (name, sd), me, None)
            subdiv(SPARS[key], 2)
        else:
            set_mesh(SPARS[key], me, M_SH)
    # plates
    for pl in PLATES:
        if pl["s"] != s:
            continue
        q = panel_pt(K, pl["p"], pl["sv"], pl["w"])
        e = 0.01
        du = panel_pt(K, pl["p"], min(1, pl["sv"] + e), pl["w"]) - panel_pt(K, pl["p"], max(0, pl["sv"] - e), pl["w"])
        dv = panel_pt(K, pl["p"], pl["sv"], min(1, pl["w"] + e)) - panel_pt(K, pl["p"], pl["sv"], max(0, pl["w"] - e))
        a, u, v, n = mapped_frame(Bd, s, q, du.normalized(), dv.normalized())
        yax = -v
        yax = (yax - n * yax.dot(n)).normalized()
        xax = yax.cross(n)
        m = Matrix((xax, yax, n)).transposed().to_4x4()
        m.translation = a + n * 0.008
        pl["o"].matrix_basis = m @ Matrix.Rotation(pl["tilt"], 4, "Z") @ Matrix.Rotation(-pl["pitch"], 4, "X")
    # frost shards on the leading edge, pointing forward and out
    for sh in SHARDS:
        if sh["s"] != s:
            continue
        q2 = lead_pt(K, sh["q"])
        t2 = (lead_pt(K, min(1, sh["q"] + 0.01)) - lead_pt(K, max(0, sh["q"] - 0.01))).normalized()
        fwd2 = Vector((-t2.y, t2.x))
        if fwd2.y < 0:
            fwd2 = -fwd2
        a, u, v, n = mapped_frame(Bd, s, flat3(q2, 0.03), flat3(t2), flat3(fwd2))
        d = (v * math.cos(sh["yaw"]) + u * math.sin(sh["yaw"]) + n * sh["up"]).normalized()
        x = d.cross(n).normalized()
        z = x.cross(d)
        m = Matrix((x, d, z)).transposed().to_4x4()
        m.translation = a
        sh["o"].matrix_basis = m
    # thumb claw at the wrist, forward and out
    a, u, v, n = mapped_frame(Bd, s, flat3(K["W"], 0.03), Vector((1, 0, 0)), Vector((0, 1, 0)))
    d = (v + u * 0.35 + n * 0.25).normalized()
    x = d.cross(n).normalized()
    m = Matrix((x, d, x.cross(d))).transposed().to_4x4()
    m.translation = a
    CLAWS[s].matrix_basis = m
    tip = Bd(flat3(K["F"][0], 0.0), s)
    if s not in TRAILS:
        TRAILS[s] = []
        for i in range(14):
            me = G.grid_mesh("Glitter", 8, 5, lambda u, v: (Vector((math.sin(math.pi * v) * math.cos(2 * math.pi * u),
                                                                    math.sin(math.pi * v) * math.sin(2 * math.pi * u), math.cos(math.pi * v))), {}),
                             cap0=True, cap1=True)
            TRAILS[s].append(child("Glitter", me, M_TR))
    r = random.Random(500 + s)
    for i, o in enumerate(TRAILS[s]):
        f = (i + 1) / 14
        o.location = tip + Vector((r.uniform(-0.06, 0.06) * (1 + 3 * f), -0.10 - 1.0 * f, -0.10 * f + r.uniform(-0.05, 0.05)))
        k = 0.017 * (1 - 0.6 * f) * r.uniform(0.6, 1.3)
        o.scale = (k, k, k)
        o.hide_render = not glitter


# ── cephalic lobes and the segmented tail ──────────────────────────────────
LOBES = {}


def build_lobes(curl):
    for s in (-1, 1):
        b0 = Vector((s * 0.15, 0.38, 0.015))
        pts = G.bezier(b0, b0 + Vector((s * 0.05, 0.12, 0.0)), b0 + Vector((s * (0.02 - 0.05 * curl), 0.21, 0.02 + 0.04 * curl)),
                       b0 + Vector((-s * (0.03 + 0.05 * curl), 0.19 - 0.05 * curl, 0.035 + 0.05 * curl)), 14)
        me = G.sweep("Lobe", pts, lambda t: 0.042 * (1 - 0.62 * t) + 0.006, sides=14,
                     section=lambda t, a: 1.0 - 0.62 * math.sin(a) ** 2,
                     attr_fn=lambda t, a: {"edge": 0.02 + 0.02 * (1 - t), "frost": 0.0, "ray": 0.0})
        if s not in LOBES:
            me.materials.append(M_SH)
            LOBES[s] = child("Cephalic_lobe_" + ("L" if s < 0 else "R"), me, None)
            subdiv(LOBES[s], 2, simple=False)
        else:
            set_mesh(LOBES[s], me, M_SH)


def vertebra_mesh(name, Lseg, r0, r1):
    """A hexagonal crystal-sheathed vertebra along +y, bevelled ends."""
    import bmesh
    bm = bmesh.new()
    rings = []
    vals = []
    for (y, rr, e) in ((0.0, r0 * 0.72, 0.0), (0.18 * Lseg, r0, 0.012), (0.78 * Lseg, r1 * 1.02, 0.012), (Lseg, r1 * 0.7, 0.0)):
        ring = []
        for k in range(6):
            a = math.pi / 6 + k * math.pi / 3
            ring.append(bm.verts.new((rr * math.cos(a), y, rr * math.sin(a) * 0.85)))
            vals.append(e)
        rings.append(ring)
    for i in range(3):
        for k in range(6):
            j = (k + 1) % 6
            bm.faces.new((rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    G.set_attrs(me, {"edge": vals, "frost": [0.0] * len(vals), "ray": [0.0] * len(vals)})
    for p in me.polygons:
        p.use_smooth = False
    return me


TAIL_LEN, NSEG = 1.12, 15
TAIL = []
for i in range(NSEG):
    f0, f1 = i / NSEG, (i + 1) / NSEG
    Ls = TAIL_LEN / NSEG * 0.97
    r0 = 0.046 * (1 - 0.72 * f0) + 0.005
    r1 = 0.046 * (1 - 0.72 * f1) + 0.005
    o = child("Tail_segment_%02d" % i, vertebra_mesh("Tail_seg", Ls, r0, r1), M_SH, flat=True)
    bevel_mod(o, 0.0025)
    subdiv(o, 3)
    spine = None
    if i % 2 == 0 and i < 13:
        me = G.prism_mesh("Tail_spine", Vector((0, 0, 0)), Vector((0, -0.8, 1)), r0 * 0.38, r0 * 1.7, sides=5, tip=0.5, rng=rng, attr="edge")
        add_attr(me, "front", 0.0)
        add_attr(me, "lead", 0.0)
        add_attr(me, "seed", rng.random())
        spine = child("Tail_spine_%02d" % i, me, M_CR, flat=True)
        bevel_mod(spine, 0.0015)
    TAIL.append((o, Ls, r0, spine))
_br = random.Random(5)
BARB = child("Tail_blade", shingle_mesh("Tail_blade", 0.20, 0.085, 0.022, 0.008, _br, lead=0.3), M_CR, flat=True)
bevel_mod(BARB, 0.003)


def tail_points(t, sway, lift):
    pts = []
    for i in range(61):
        f = i / 60
        x = 0.16 * sway * math.sin(2 * math.pi * t - 2.6 * f) * f ** 1.2
        y = Y_TAIL + 0.03 - TAIL_LEN * f
        z = -0.005 - 0.07 * f + lift * f + 0.045 * math.sin(2 * math.pi * t - 2.1 * f) * f
        pts.append(Vector((x, y, z)))
    return pts


def place_along(pts, s_len):
    """Point and tangent at arc length s_len along pts."""
    acc = 0.0
    for i in range(1, len(pts)):
        d = (pts[i] - pts[i - 1]).length
        if acc + d >= s_len or i == len(pts) - 1:
            q = 0.0 if d == 0 else min(1.0, (s_len - acc) / d)
            return pts[i - 1].lerp(pts[i], q), (pts[i] - pts[i - 1]).normalized()
        acc += d


def frame_m(p, t, roll=0.0):
    up = Vector((0, 0, 1))
    n0 = (up - t * up.dot(t)).normalized()
    x = t.cross(n0)
    m = Matrix((x, t, n0)).transposed().to_4x4()
    m.translation = p
    return m @ Matrix.Rotation(roll, 4, "Y")


def build_tail(t, sway, lift):
    pts = tail_points(t, sway, lift)
    L = sum((pts[i] - pts[i - 1]).length for i in range(1, len(pts)))
    step = L / NSEG
    for i, (o, Ls, r0, spine) in enumerate(TAIL):
        p, tg = place_along(pts, i * step)
        o.matrix_basis = frame_m(p, tg)                    # vertebra +y points back along the tail
        if spine:
            ps, _ = place_along(pts, i * step + 0.5 * Ls)
            spine.matrix_basis = Matrix.Translation(ps + Vector((0, 0, r0 * 0.6)))
    p, tg = place_along(pts, L - 0.01)
    m = frame_m(p, -tg)                                     # blade +y (front) toward the body
    BARB.matrix_basis = Matrix.Translation(p) @ m.to_3x3().to_4x4() @ Matrix.Translation((0, -0.08, 0))


# ── corpse: shattered plates on the ground, the broken body ────────────────
CORPSE = []


def build_corpse():
    r = random.Random(77)
    for k in range(36):
        a = r.uniform(0, 2 * math.pi)
        rad = 1.5 * r.uniform(0.15, 0.85) ** 0.8
        me = shingle_mesh("Corpse_shard", r.uniform(0.10, 0.2), r.uniform(0.07, 0.13), 0.022, 0.008, r, lead=r.uniform(0, 1))
        o = child("Corpse_shard", me, M_CR, parent=root, flat=True)
        bevel_mod(o, 0.003)
        o.location = (math.cos(a) * rad, math.sin(a) * rad * 0.85, 0.0)
        o.rotation_euler = (r.uniform(-0.2, 0.2), r.uniform(-0.25, 0.25), r.uniform(0, 2 * math.pi))
        CORPSE.append(o)
    me = G.grid_mesh("Corpse_body", 30, 22, core_fn, wrap_u=True)
    o = child("Corpse_body", me, M_SH, parent=root)
    o.location = (0.05, 0.0, 0.035)
    o.rotation_euler = (0, 0.22, 0.6)
    o.scale = (1.0, 1.0, 0.7)
    CORPSE.append(o)
    for k in range(4):
        me = G.prism_mesh("Corpse_crest", Vector((0, 0, 0)), Vector((r.uniform(-1, 1), r.uniform(-1, 1), 0.3)), 0.02, 0.09, sides=6, tip=0.4, rng=r, attr="edge")
        for nm in ("front", "lead", "seed"):
            add_attr(me, nm, r.random())
        o = child("Corpse_crest", me, M_CR, parent=root, flat=True)
        o.location = (r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), 0.01)
        CORPSE.append(o)
    pts = [Vector((-0.1 + 0.5 * f, -0.25 - 0.5 * f + 0.15 * math.sin(5 * f), 0.02)) for f in [i / 30 for i in range(31)]]
    for i in range(9):
        p, tg = place_along(pts, i * 0.07)
        o = child("Corpse_tail", vertebra_mesh("Corpse_tail", 0.058, 0.03 * (1 - 0.06 * i), 0.03 * (1 - 0.06 * (i + 1))), M_SH, parent=root, flat=True)
        o.matrix_basis = frame_m(p + Vector((0, 0, 0.012)), -tg, r.uniform(-0.4, 0.4))
        CORPSE.append(o)


# ── posing ─────────────────────────────────────────────────────────────────
def set_glow(k):
    if G.STATE["pass"] == "color":
        k = min(k, 0.14)
    for g in GLOW_KNOBS:
        g.node.outputs[0].default_value = k


def live_objects():
    out = [o for o in body.children_recursive]
    return out


def show_live(on):
    for o in live_objects():
        o.hide_render = not on
    for lst in TRAILS.values():
        for o in lst:
            o.hide_render = True
    for o in CORPSE:
        o.hide_render = on


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    if anim == "corpse":
        # the downed harrier: lying on the ice, wings splayed and half folded,
        # a scatter of shed crystal shards around it
        show_live(True)
        for lst in TRAILS.values():
            for o in lst:
                o.hide_render = True
        for o in CORPSE:
            o.hide_render = not o.name.startswith("Corpse_shard")
        P = {"th1": -0.06, "th2": -0.12, "fold": 0.4}
        build_wing(-1, P, False)
        build_wing(1, P, False)
        build_lobes(0.3)
        build_tail(0.3, 1.8, 0.07)
        body.location = (0, 0, 0.1)
        body.rotation_euler = (0.03, 0.12, 0.35)
        set_glow(0.15)
        bpy.context.view_layer.update()
        return
    show_live(True)
    glitter = G.STATE["pass"] == "glow"
    if anim == "run":
        t = f / ANIMS["run"]
        P = run_stroke(t)
        build_wing(-1, P, glitter)
        build_wing(1, P, glitter)
        build_lobes(0.0)
        build_tail(t, 1.0, 0.0)
        ph = 2 * math.pi * t
        body.location = (0, 0, HEIGHT - 0.07 * math.cos(ph))
        body.rotation_euler = (-0.04 * math.sin(ph), 0, 0)
        set_glow(0.85 + 0.15 * math.cos(ph))
    else:
        t = f / ANIMS["attack"]
        th1, fold, dz, pitch = attack_keys(t)
        th1_lag = attack_keys((t - 0.1) % 1.0)[0]
        P = {"th1": th1, "th2": 0.8 * (th1_lag - th1), "fold": fold}
        build_wing(-1, P, glitter)
        build_wing(1, P, glitter)
        build_lobes(G.smoothstep(0.1, 0.4, t) * (1 - G.smoothstep(0.55, 0.8, t)))
        build_tail(t, 1.5, 0.25 * max(0.0, -dz))
        body.location = (0, 0, HEIGHT + dz)
        body.rotation_euler = (pitch, 0, 0)
        set_glow(1.0 + 1.6 * math.exp(-((t - 0.5) / 0.14) ** 2))
    bpy.context.view_layer.update()


def run_stroke(t):
    """One wingbeat over the run cycle: wings high at t = 0, a deep
    downstroke to t = 0.5 (wings spread), then an upstroke with the wing
    partly folded; the outer wing lags the arm by about an eighth of a beat."""
    th = lambda tt: 0.12 + 0.78 * math.cos(2 * math.pi * tt)
    th1 = th(t)
    fold = 0.5 * max(0.0, -math.sin(2 * math.pi * t))
    return {"th1": th1, "th2": 0.85 * (th(t - 0.12) - th1), "fold": fold}


# attack: raise, stoop with folded wings, flare and slash, power downstroke, recover
ATTACK_KEYS = [(0.0, 0.95, 0.25, 0.15, -0.10), (1 / 6, 0.60, 0.80, -0.20, 0.30), (2 / 6, 0.25, 0.85, -0.75, 0.45),
               (3 / 6, 0.35, 0.10, -0.80, 0.15), (4 / 6, -0.55, 0.00, -0.55, 0.00), (5 / 6, 0.30, 0.45, -0.10, -0.10),
               (1.0, 0.95, 0.25, 0.15, -0.10)]


def attack_keys(t):
    for (t0, *a), (t1, *b) in zip(ATTACK_KEYS, ATTACK_KEYS[1:]):
        if t0 <= t <= t1:
            k = G.smoothstep(t0, t1, t)
            return tuple(x + (y - x) * k for x, y in zip(a, b))
    return tuple(ATTACK_KEYS[0][1:])


# first build so every object exists, then the corpse
pose("run", 0)
build_corpse()
show_live(True)

# ── cameras: colour/glow canvas around the flyer, shadow canvas on the ground
CANVAS = {"main": (5.0, 7.1, 2.05, 0.0), "shadow": (7.6, 4.6, 0.0, 1.7)}
CANVAS_CORPSE = {"main": (4.8, 4.6, 0.1, 0.0), "shadow": (4.8, 4.6, 0.1, 0.0)}
CAMS = {}


def make_cam(name, w, h, cy, cx):
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    cam.sensor_fit = "HORIZONTAL"
    cam.ortho_scale = w
    cam.clip_end = 300
    co = bpy.data.objects.new(name, cam)
    sc.collection.objects.link(co)
    co.rotation_euler = (G.T, 0, 0)
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    co.location = up * (cy / G.SQ2) - fwd * 80 + Vector((cx, 0, 0))
    return co


def use_cam(kind, anim):
    cv = (CANVAS_CORPSE if anim == "corpse" else CANVAS)["shadow" if kind == "shadow" else "main"]
    key = (anim == "corpse", kind == "shadow")
    if key not in CAMS:
        CAMS[key] = make_cam("Factorio_camera" + ("_shadow" if key[1] else "") + ("_corpse" if key[0] else ""), *cv)
    sc.camera = CAMS[key]
    rpx = (SFPX if kind == "shadow" else FPX) * SS
    sc.render.resolution_x = int(round(cv[0] * rpx))
    sc.render.resolution_y = int(round(cv[1] / G.SQ2 * rpx))
    return cv, rpx


def write_canvas(anim):
    for kind, suffix in (("main", ""), ("shadow", "-shadow")):
        cv = (CANVAS_CORPSE if anim == "corpse" else CANVAS)[kind]
        rpx = (SFPX if kind == "shadow" else FPX) * SS
        nm = "canvas%s%s.txt" % ("-corpse" if anim == "corpse" else "", suffix)
        with open(os.path.join(OUT, nm), "w") as fh:
            fh.write("%g %g %g %d %g\n" % (cv[0], cv[1], cv[2], rpx, cv[3]))


for a in ("run", "corpse"):
    write_canvas(a)
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))


def shoot(ps, anim, d, f):
    pose(anim, f)
    n = N_DIR if anim != "corpse" else 4
    root.rotation_euler = (0, 0, -2 * math.pi * d / n)
    use_cam(ps, anim)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


def samples_for(ps):
    return SAMPLES if ps == "color" else max(24, SAMPLES // 4)


def run_pass(ps, jobs):
    set_pass(ps)
    sc.cycles.samples = samples_for(ps)
    for anim, d, f in jobs:
        if ps == "glow" and anim == "corpse":
            continue
        shoot(ps, anim, d, f)


if JOB == "look":
    d, anim, f = int(argv[2]), argv[3], int(argv[4])
    for ps in ("color", "glow", "shadow"):
        run_pass(ps, [(anim, d, f)])
elif JOB == "preview":
    jobs = [("run", d, 0) for d in (0, 2, 4, 6, 8, 10, 12, 14)] + [("attack", 3, 3), ("corpse", 0, 0)]
    for ps in ("color", "glow", "shadow"):
        run_pass(ps, jobs)
elif JOB in ANIMS:
    nd = N_DIR if JOB != "corpse" else 4
    nf = ANIMS[JOB] if JOB != "corpse" else 1
    only = os.environ.get("HDIRS")
    dirs = [int(x) for x in only.split(",")] if only else range(nd)
    passes = os.environ.get("HPASSES", "color,glow,shadow").split(",")
    for ps in passes:
        run_pass(ps, [(JOB, d, f) for d in dirs for f in range(nf)])
        print("PASS_DONE", ps, JOB, flush=True)
elif JOB == "review":
    import review
    review.build(sys.modules[__name__], argv[2])
print("ALL_DONE")
