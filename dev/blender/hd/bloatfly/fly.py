# Bloat Fly (Gleba flyer), HD detail pass (see ../../HD-SPEC.md and
# ../../DETAIL-METHOD.md): a dog-sized mire blowfly gorged on glowing spores.
#   head      faceted copper-red compound eyes, a dark frons with bristles,
#             a golden pollinose face, antennae with aristae, a sponging
#             proboscis that reaches out and fills with acid when it spits
#   thorax    jewel-chitin plates (collar, scutum split by the transverse
#             suture, scutellum, pleural plates) with real gaps for sutures,
#             pruinose dust stripes, rows of macrochaetae
#   abdomen   five jewel tergites spread apart over stretched, translucent,
#             veined skin; spore sacs bulge it and glow through
#   wings     one pair, blowfly venation from wing-col.png / wing-mask.png
#             (wingtex.py), interference colours, motion blur on the beat;
#             calypters and halteres behind them
#   legs      six, segmented, with spines and claws
#   blender -b -P fly.py -- <out_dir> <job> [samples] [dirs]
# jobs: look (fly frame 0 at dirs, all passes), preview (fly 0 at 4 dirs,
#       attack 0..4 at one dir, corpse), review (save the review .blend),
#       fly | attack | corpse (16 directions, every frame, all passes)
# Passes: color, glowcalm, glow (mad), shadow.
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.json, anims.json.
import bpy, bmesh, math, sys, os, json, random
from mathutils import Vector, Matrix, Quaternion, noise

sys.dont_write_bytecode = True          # never touch the family folder's __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "gleba"))     # gcommon (family helpers, read only)
import gcommon as G
import detail as D

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/bloatfly-hd"
JOB = argv[1] if len(argv) > 1 else "look"
SAMPLES = int(argv[2]) if len(argv) > 2 else 160
DIRS = [int(x) for x in argv[3].split(",")] if len(argv) > 3 and argv[3] else [2, 6, 12]
CPX, GPX = 128, 64          # sheet px per tile: colour / glow + shadow
SS = 2.5                    # raw supersampling (horizontal; vertical gets SS / cos 45)
N_DIR = 16
ANIMS = {"fly": 5, "attack": 5, "corpse": 1}
# the old fly hung 2.1 (x SCALE) up in a pipeline that stretched heights x1.414;
# the plain 45 deg camera shows 0.707 z, so it hangs 2.1 * sqrt 2 up to keep
# its on-screen height (selection box, mouth offsets) and size unchanged
SCALE = 1.65                                  # 1.5 x the old 1.1 (the user, colour round)
HOVER = 2.1 * 2 ** 0.5 * 1.1 / SCALE           # body stays 2.31 tiles up on screen
# the shadow pass uses a steeper sun so a flyer's shadow lands ~1.75 tiles
# east of it instead of 3.3 (the user, colour round); the colour pass keeps
# the vanilla-matched key
SHADOW_TOWARD = Vector((-1.75 / (HOVER * SCALE), 0.0, 1.0)).normalized()
FR = 100                    # the scene frame every pose is rendered at (wings keyed around it)
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
D.vanilla_rig(G)
sc.cycles.max_bounces = 8
sc.cycles.transparent_max_bounces = 16
sc.render.use_motion_blur = False          # HD-SPEC: no motion blur in the colour layer
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.render.motion_blur_shutter = 1.0
sc.render.motion_blur_position = "CENTER"
rng = random.Random(7)

ACID = (0.78, 1.0, 0.23)
ACID_DEEP = (0.16, 0.55, 0.03)
ACID_HOT = (0.95, 1.0, 0.62)
# jewel chitin, mid-dark so the key light models the form (DETAIL-METHOD 4)
# Bright palettes (HD-SPEC "Bright colour, never grey"): every surface has a
# saturated hue; darkness only in cavities. PALETTE env picks one; A is the
# recommendation (greenbottle emerald/teal with gold edges, amber wings).
PALETTES = {
    "A": {"ramp": ("#28b862", "#16a89c", "#2f7ee0", "#d69a2a"), "deep": "#08482a", "edge": "#f0c048",
          "mud": "#3c4a0e", "pollen": "#d8c878", "bristle": "#7a4e10", "eye": ("#a0180a", "#ff4a1c", "#ffa040"),
          "wing": (1.0, 0.66, 0.18), "vein": "#9a4a08", "face": "#f0c040", "leg": "#0a5a52", "joint": "#0b3030",
          "tarsus": "#b06a18", "prob": "#6a3a10", "lab": "#a0701c"},
    "B": {"ramp": ("#9a3ae0", "#d0389c", "#e8662a", "#f0b030"), "deep": "#3a0a4a", "edge": "#ffb84a",
          "mud": "#4a1a2a", "pollen": "#f0b8d0", "bristle": "#5a1040", "eye": ("#b05a00", "#ffc020", "#fff080"),
          "wing": (1.0, 0.45, 0.65), "vein": "#8a1050", "face": "#ffb040", "leg": "#5a1a7a", "joint": "#2a0a3a",
          "tarsus": "#e07a20", "prob": "#6a1a3a", "lab": "#c04a6a"},
    "C": {"ramp": ("#1a90f0", "#10c0c8", "#40d070", "#f0d030"), "deep": "#082e5e", "edge": "#ffe060",
          "mud": "#1a3a4a", "pollen": "#b8e0f0", "bristle": "#102a6a", "eye": ("#a0081a", "#ff2a40", "#ff9060"),
          "wing": (0.4, 0.85, 1.0), "vein": "#0a3a9a", "face": "#f0e040", "leg": "#0a3a8a", "joint": "#08204a",
          "tarsus": "#20a0d0", "prob": "#1a3a6a", "lab": "#30a0b0"},
}
PAL_NAME = os.environ.get("PALETTE", "B")         # B approved by the user
PAL = PALETTES[PAL_NAME]
EMERALD, TEAL, VIOLET, COPPER = (G.hexc(c) for c in PAL["ramp"])
CH_DARK = G.hexc(PAL["deep"])
WORN = G.hexc(PAL["edge"])
MUD = G.hexc(PAL["mud"])
SPORE_DUST = G.hexc("#b8d040")
POLLEN = G.hexc(PAL["pollen"])
CTRL = {}
RIM_EMIT = False


def knob(b, name, v):
    n = b.n("ShaderNodeValue")
    n.name = name
    n.outputs[0].default_value = v
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in CTRL.get(name, []):
        n.outputs[0].default_value = v


def smix(b, fac, a, c):
    return b.math("ADD", b.math("MULTIPLY", fac, b.math("SUBTRACT", c, a)), a)


def displace(b, height, scale):
    """True displacement (adaptive subdivision, HD-SPEC: bump alone reads flat);
    'BOTH' keeps the residual as bump."""
    dn = b.n("ShaderNodeDisplacement")
    dn.inputs["Midlevel"].default_value = 0.0
    dn.inputs["Scale"].default_value = scale
    b.l(height, dn.inputs["Height"])
    b.l(dn.outputs[0], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"


def adaptive(o, simple=False, px=1.0):
    """Adaptive subdivision as the last modifier (dices to ~px raw pixels)."""
    m = o.modifiers.new("dice", "SUBSURF")
    if simple and hasattr(m, "subdivision_type"):
        m.subdivision_type = "SIMPLE"
    m.use_adaptive_subdivision = True
    m.adaptive_space = "PIXEL"
    m.adaptive_pixel_size = px
    return o


def sepxyz(b, vec):
    s = b.n("ShaderNodeSeparateXYZ")
    b.l(vec, s.inputs[0])
    return s


def shadow_rim(b, strength=0.1, col=(0.55, 0.78, 0.82)):
    """A faint Fresnel rim on the side away from the key light (colour pass
    only: not registered as emission, so the glow pass holds it out). Off:
    detail.py's rim sun does this physically."""
    if not RIM_EMIT:
        return
    geo = b.n("ShaderNodeNewGeometry")
    dot = b.n("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    b.l(geo.outputs["Normal"], dot.inputs[0])
    dot.inputs[1].default_value = tuple(D.KEY_TOWARD)
    away = b.maprange(dot.outputs["Value"], 0.15, -0.45)
    fr = b.n("ShaderNodeLayerWeight", Blend=0.25)
    rim = b.math("MULTIPLY", b.maprange(fr.outputs["Fresnel"], 0.55, 1.0), away)
    b.set("Emission Color", col)
    b.set("Emission Strength", b.math("MULTIPLY", rim, strength))


def structural(b, span=0.9):
    """Jewel-beetle field (gcommon.jewel's idea, darker): noise + facing +
    a gradient fixed to the body, so each direction shows another hue."""
    v = b.coords(1.0)
    nz = b.noise(v, 3.0, 3, 0.5, 0.8)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.45)
    oc = sepxyz(b, b.n("ShaderNodeTexCoord").outputs["Object"])
    g = b.math("ADD", b.math("MULTIPLY", oc.outputs["X"], 0.6 / span), b.math("MULTIPLY", oc.outputs["Y"], 0.9 / span))
    field = b.math("ADD", b.math("ADD", b.math("MULTIPLY", nz.outputs["Fac"], 0.4), b.math("MULTIPLY", lw.outputs["Facing"], 0.95)),
                   b.math("MULTIPLY", g, 0.6))
    sweep = b.maprange(field, -0.05, 1.4)
    col = b.ramp(sweep, [(0.08, EMERALD), (0.36, TEAL), (0.64, VIOLET), (0.92, COPPER)])
    return col, field


# ── materials ──────────────────────────────────────────────────────────────
def m_chitin(name, tone=1.0, metal=0.3, dusty=False, film=True, span=0.9, rim=0.1):
    """Hard plate: structural colour, punctures, chipped worn borders ('edge'
    attr from detail.shell), mud in the crevices, spore dust on top faces,
    thin film only on the clean chitin."""
    b = G.NB(name)
    v = b.coords(1.0)
    edge = b.attr("edge")
    near = b.maprange(edge, 0.002, 0.016, 1.0, 0.0)
    col, field = structural(b, span)
    # relief, three scales (HD-SPEC "textures that feel 3D"): the plates are
    # the large form; medium = punctures + alutaceous ridges; fine = grain
    # and scratches. All of it goes into the bump below.
    pv = b.voronoi(v, 58.0, "F1", rand=0.9)
    pit = b.maprange(pv.outputs["Distance"], 0.32, 0.1)
    pit = b.math("MULTIPLY", pit, b.maprange(b.noise(v, 6.0, 2).outputs["Fac"], 0.35, 0.65, 0.35, 1.0))
    rg = b.n("ShaderNodeTexWave")
    rg.wave_type = "BANDS"
    rg.bands_direction = "Y"
    rg.inputs["Scale"].default_value = 26.0
    rg.inputs["Distortion"].default_value = 9.0
    rg.inputs["Detail"].default_value = 3.0
    rg.inputs["Detail Scale"].default_value = 1.5
    b.l(v, rg.inputs["Vector"])
    ridge = rg.outputs["Fac"]
    an = b.n("ShaderNodeMapping")
    an.inputs["Scale"].default_value = (260.0, 14.0, 260.0)
    an.inputs["Rotation"].default_value = (0.4, 0.0, 0.7)
    b.l(b.n("ShaderNodeTexCoord").outputs["Object"], an.inputs["Vector"])
    scr = b.maprange(b.noise(an.outputs["Vector"], 1.0, 2, 0.5).outputs["Fac"], 0.63, 0.67)
    scr = b.math("MULTIPLY", scr, b.maprange(b.noise(v, 4.0, 2).outputs["Fac"], 0.5, 0.65))
    grain = b.noise(v, 240.0, 2, 0.5).outputs["Fac"]
    c = b.mix(b.math("MULTIPLY", pit, 0.6), col, CH_DARK)
    c = b.mix(b.math("MULTIPLY", ridge, 0.12), c, (0.3, 0.32, 0.3))
    c = b.mix(b.math("MULTIPLY", scr, 0.35), c, WORN)
    mott = b.noise(v, 11.0, 4, 0.6)
    c = b.mix(b.maprange(mott.outputs["Fac"], 0.35, 0.7, 0.0, 0.35), c, CH_DARK)
    cn = b.noise(v, 55.0, 4, 0.6)
    chips = b.math("MULTIPLY", near, b.maprange(cn.outputs["Fac"], 0.46, 0.57), clamp=True)
    c = b.mix(chips, c, WORN)
    if dusty:
        c = b.mix(b.math("MULTIPLY", b.attr("dust"), 0.35), c, POLLEN)
    cav = D.cavity(b, 0.03)
    up = D.up_facing(b, 0.4, 0.95)
    dn = b.noise(v, 18.0, 5, 0.65)
    grime = b.math("MAXIMUM", b.math("MULTIPLY", b.maprange(cav, 0.88, 0.45), 0.85),
                   b.math("MULTIPLY", up, b.maprange(dn.outputs["Fac"], 0.6, 0.72, 0.0, 0.45)), clamp=True)
    c = b.mix(b.math("MULTIPLY", b.maprange(cav, 0.88, 0.45), 0.85), c, MUD)
    c = b.mix(b.math("MULTIPLY", up, b.maprange(dn.outputs["Fac"], 0.6, 0.72, 0.0, 0.45)), c, SPORE_DUST)
    c = G.ao_dirt(b, c, 0.03, 0.35, (0.004, 0.005, 0.003), 0.7)
    if tone != 1.0:
        c = b.mix(1.0 - tone, c, CH_DARK)
    b.set("Base Color", c)
    # reflections take the chitin's hue (bright colour rule: no grey sheen bands)
    b.set("Specular Tint", b.mix(0.12, col, (1.0, 1.0, 1.0)))
    rough = b.maprange(b.noise(v, 25.0, 3).outputs["Fac"], 0.3, 0.7, 0.08, 0.34)
    rough = smix(b, chips, rough, 0.7)
    rough = smix(b, grime, rough, 0.92)
    rough = smix(b, b.math("MULTIPLY", pit, 0.6), rough, 0.55)
    rough = smix(b, scr, rough, 0.5)
    b.set("Roughness", rough)
    clean = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, chips), b.math("SUBTRACT", 1.0, grime), clamp=True)
    b.set("Metallic", b.math("MULTIPLY", clean, metal))
    if film:
        D.film_masked(b, v, clean, lo=200.0, hi=420.0, scale=3.0, ior=1.5)
    b.set("Coat Weight", b.math("MULTIPLY", clean, 0.12))
    b.set("Coat Roughness", 0.06)
    h = b.math("ADD", b.math("MULTIPLY", pit, -0.45), b.math("MULTIPLY", chips, -0.5))
    h = b.math("ADD", h, b.math("MULTIPLY", ridge, 0.18))
    h = b.math("ADD", h, b.math("MULTIPLY", grain, 0.08))
    h = b.math("ADD", h, b.math("MULTIPLY", scr, -0.2))
    displace(b, b.math("ADD", h, 0.5), 0.005)
    b.set("Normal", b.bump(b.math("ADD", b.math("MULTIPLY", grain, 0.6), b.math("MULTIPLY", scr, -0.6)), 0.25, 0.002))
    if rim:
        shadow_rim(b, rim)
    return b.done()


def m_membrane():
    """Stretched abdominal skin: pale and wet, an oil-slick film on it,
    tracheae over it, spore sacs (python 'sac' / 'sacv' attrs, bulging the
    mesh too) glowing through it."""
    b = G.NB("Membrane")
    v = b.coords(1.0)
    glow, hot, dead = knob(b, "GLOW", 0.6), knob(b, "HOT", 0.0), knob(b, "DEAD", 0.0)
    glow_base = knob(b, "GLOWBASE", 1.0)
    sac = b.attr("sac")
    sacv = b.attr("sacv")
    tr1 = b.voronoi(b.noise(v, 2.5, 2, 0.5, 1.4).outputs["Color"], 5.0, "DISTANCE_TO_EDGE")
    tr2 = b.voronoi(b.noise(v, 5.0, 2, 0.5, 1.0).outputs["Color"], 11.0, "DISTANCE_TO_EDGE")
    trach = b.math("MAXIMUM", b.maprange(tr1.outputs["Distance"], 0.03, 0.0), b.math("MULTIPLY", b.maprange(tr2.outputs["Distance"], 0.025, 0.0), 0.7))
    c = b.ramp(sac, [(0.0, G.hexc("#2a5a0c")), (0.25, G.hexc("#4e8a14")), (0.7, G.hexc("#9cd030")), (1.0, G.hexc("#d8f060"))])
    c = b.mix(b.maprange(b.noise(v, 9.0, 4, 0.6).outputs["Fac"], 0.35, 0.7, 0.0, 0.4), c, G.hexc("#7a6a3a"))
    c = b.mix(b.math("MULTIPLY", trach, 0.85), c, G.hexc("#1e4008"))
    c = b.mix(dead, c, G.hexc("#6a6a24"))
    cav = D.cavity(b, 0.04)
    c = b.mix(b.math("MULTIPLY", b.maprange(cav, 0.85, 0.4), 0.8), c, MUD)
    b.set("Base Color", c)
    b.set("Subsurface Weight", 0.35)
    b.set("Subsurface Radius", (0.6, 0.9, 0.2))
    b.set("Subsurface Scale", 0.03)
    b.set("Roughness", b.maprange(b.noise(v, 14.0, 3).outputs["Fac"], 0.3, 0.7, 0.16, 0.32))
    b.set("Coat Weight", 0.6)
    b.set("Coat Roughness", 0.05)
    t = b.maprange(b.noise(v, 2.2, 3, 0.5, 0.9).outputs["Fac"], 0.3, 0.7, 220.0, 820.0)
    b.set("Thin Film Thickness", t)
    b.set("Thin Film IOR", 1.4)
    # glow: sac centres bright, walls and tracheae dark, a little everywhere
    s = b.math("ADD", b.math("MULTIPLY", sac, 0.45), b.math("MULTIPLY", b.math("POWER", sac, 4.0), 0.75))
    e = b.math("MULTIPLY", s, b.math("ADD", 0.25, b.math("MULTIPLY", sacv, 0.75)))
    e = b.math("MULTIPLY", e, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", trach, 0.85)))
    e = b.math("ADD", e, b.math("MULTIPLY", glow_base, b.math("MULTIPLY", b.math("ADD", 0.5, b.math("MULTIPLY", sac, 0.5)), 0.2)))   # the skin glows softly from within
    e = b.math("MULTIPLY", e, b.math("SUBTRACT", 1.0, dead))
    ecol = b.mix(hot, b.ramp(s, [(0.0, ACID_DEEP), (0.6, ACID), (1.0, (0.85, 1.0, 0.4))]), b.ramp(s, [(0.0, ACID), (0.6, (0.88, 1.0, 0.45)), (1.0, ACID_HOT)]))
    b.emit(ecol, b.math("MULTIPLY", e, glow))
    # skin relief: tracheae ridges, stretch wrinkles, fine pores
    wr = b.n("ShaderNodeTexWave")
    wr.wave_type = "BANDS"
    wr.bands_direction = "Y"
    wr.inputs["Scale"].default_value = 30.0
    wr.inputs["Distortion"].default_value = 6.0
    wr.inputs["Detail"].default_value = 2.0
    b.l(v, wr.inputs["Vector"])
    wrink = b.math("MULTIPLY", wr.outputs["Fac"], b.math("SUBTRACT", 1.0, sac))
    pores = b.maprange(b.voronoi(v, 90.0, "F1").outputs["Distance"], 0.2, 0.05)
    h = b.math("ADD", b.math("MULTIPLY", trach, 0.6), b.math("MULTIPLY", wrink, 0.25))
    h = b.math("ADD", h, b.math("MULTIPLY", pores, -0.15))
    displace(b, b.math("ADD", h, 0.3), 0.004)
    return b.done()


def m_eye():
    """Compound eye: ~2-3 px facets, each a tiny dome that catches the key
    light; garnet to copper-red with a darker pseudopupil facing the view."""
    b = G.NB("Eyes")
    v = b.coords(1.0)
    vo = b.voronoi(v, 66.0, "F1", rand=0.12)
    ve = b.voronoi(v, 66.0, "DISTANCE_TO_EDGE", rand=0.12)
    lines = b.maprange(ve.outputs["Distance"], 0.06, 0.0)
    dome = b.maprange(vo.outputs["Distance"], 0.0, 0.62, 1.0, 0.0)
    bands = b.noise(b.coords(1.0), 7.0, 2, 0.5)
    c = b.ramp(bands.outputs["Fac"], [(0.3, G.hexc(PAL["eye"][0])), (0.7, G.hexc(PAL["eye"][1]))])
    lw = b.n("ShaderNodeLayerWeight", Blend=0.35)
    c = b.mix(b.maprange(lw.outputs["Facing"], 0.0, 0.5, 0.45, 0.0), c, G.hexc(PAL["eye"][0]))
    c = b.mix(b.math("MULTIPLY", lines, 0.5), c, G.hexc("#3a0804"))
    rc = sepxyz(b, vo.outputs["Color"])
    c = b.mix(b.math("MULTIPLY", rc.outputs["X"], 0.25), c, G.hexc(PAL["eye"][2]))
    b.set("Base Color", c)
    b.set("Roughness", 0.3)
    b.set("Coat Weight", 1.0)
    b.set("Coat Roughness", 0.03)
    displace(b, b.math("SUBTRACT", b.math("POWER", dome, 0.5), b.math("MULTIPLY", lines, 0.3)), 0.0035)
    shadow_rim(b, 0.08)
    return b.done()


def m_simple(name, col, rough=0.4, metal=0.0, sss=0.0, coat=0.0, sheen=0.0, rim=0.06, emit=None, alpha=None, relief=None):
    b = G.NB(name)
    v = b.coords(1.0)
    if relief:
        # (wave scale, displacement): fine rings/grooves plus grain, as real relief
        wr = b.n("ShaderNodeTexWave")
        wr.wave_type = "RINGS"
        wr.inputs["Scale"].default_value = relief[0]
        wr.inputs["Distortion"].default_value = 3.0
        wr.inputs["Detail"].default_value = 2.0
        b.l(v, wr.inputs["Vector"])
        h = b.math("ADD", b.math("MULTIPLY", wr.outputs["Fac"], 0.6), b.math("MULTIPLY", b.noise(v, 140.0, 3).outputs["Fac"], 0.4))
        displace(b, h, relief[1])
    c = b.mix(b.maprange(b.noise(v, 40.0, 3).outputs["Fac"], 0.3, 0.7, 0.0, 0.3), G.hexc(col), CH_DARK)
    c = G.ao_dirt(b, c, 0.02, 0.35, (0.004, 0.004, 0.003), 0.6)
    b.set("Base Color", c)
    b.set("Roughness", rough)
    b.set("Metallic", metal)
    if sss:
        b.set("Subsurface Weight", sss)
        b.set("Subsurface Radius", (0.8, 0.6, 0.3))
        b.set("Subsurface Scale", 0.02)
    if coat:
        b.set("Coat Weight", coat)
        b.set("Coat Roughness", 0.05)
    if sheen:
        b.set("Sheen Weight", sheen)
        b.set("Sheen Tint", (1.0, 0.95, 0.8))
    if alpha is not None:
        b.set("Alpha", alpha)
    if emit:
        k = knob(b, emit[0], emit[1])
        b.emit(emit[2], b.math("MULTIPLY", k, emit[3]))
    elif rim:
        shadow_rim(b, rim)
    return b.done()


def m_leg():
    b = G.NB("Legs")
    v = b.coords(1.0)
    jn = b.attr("jn")
    tip = b.attr("tip")
    col, _ = structural(b, 1.2)
    c = b.mix(0.45, col, G.hexc(PAL["leg"]))
    c = b.mix(b.maprange(b.noise(v, 50.0, 3).outputs["Fac"], 0.35, 0.7, 0.0, 0.4), c, CH_DARK)
    c = b.mix(jn, c, G.hexc(PAL["joint"]))
    c = b.mix(b.math("MULTIPLY", tip, 0.8), c, G.hexc(PAL["tarsus"]))
    up = D.up_facing(b, 0.5, 0.95)
    c = b.mix(b.math("MULTIPLY", up, b.maprange(b.noise(v, 30.0, 4).outputs["Fac"], 0.58, 0.72, 0.0, 0.5), clamp=True), c, SPORE_DUST)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(b.noise(v, 30.0, 3).outputs["Fac"], 0.3, 0.7, 0.25, 0.45))
    b.set("Metallic", 0.3)
    b.set("Specular Tint", b.mix(0.12, col, (1.0, 1.0, 1.0)))
    b.set("Coat Weight", 0.12)
    b.set("Coat Roughness", 0.08)
    lp = b.maprange(b.voronoi(v, 70.0, "F1", rand=0.9).outputs["Distance"], 0.3, 0.1)
    h = b.math("ADD", b.math("MULTIPLY", lp, -0.6), b.math("MULTIPLY", b.noise(v, 160.0, 3).outputs["Fac"], 0.3))
    displace(b, b.math("ADD", h, 0.5), 0.0025)
    b.set("Roughness", b.math("ADD", b.maprange(b.noise(v, 30.0, 3).outputs["Fac"], 0.3, 0.7, 0.12, 0.42), b.math("MULTIPLY", lp, 0.3)))
    shadow_rim(b, 0.08)
    return b.done()


def m_wing():
    """Wing membrane from the venation textures; interference colours (WIPs)
    on the clear membrane, an oil-slick film on its specular. Two outputs:
    colour (principled) and glow (holdout weighted by the wing's opacity,
    so the abdomen's glow shows through the membrane)."""
    b = G.NB("Wings")
    nt = b.nt
    wu, wv = b.attr("wu"), b.attr("wv")
    cmb = b.n("ShaderNodeCombineXYZ")
    b.l(wu, cmb.inputs["X"])
    b.l(b.math("SUBTRACT", 1.0, wv), cmb.inputs["Y"])
    ic = b.n("ShaderNodeTexImage")
    ic.image = bpy.data.images.load(os.path.join(HERE, "wing-col.png"), check_existing=True)
    ic.interpolation = "Cubic"
    b.l(cmb.outputs[0], ic.inputs["Vector"])
    im = b.n("ShaderNodeTexImage")
    im.image = bpy.data.images.load(os.path.join(HERE, "wing-mask.png"), check_existing=True)
    im.image.colorspace_settings.name = "Non-Color"
    b.l(cmb.outputs[0], im.inputs["Vector"])
    ms = sepxyz(b, im.outputs["Color"])
    vein, smoke, thick = ms.outputs["X"], ms.outputs["Y"], ms.outputs["Z"]
    clear = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, vein), b.math("SUBTRACT", 1.0, b.math("MULTIPLY", smoke, 0.8)), clamp=True)
    # WIP colour bands: magenta, gold, green, blue as the membrane thins
    wn = b.noise(b.coords(3.0), 2.0, 2)
    tf = b.math("ADD", b.math("MULTIPLY", thick, 2.2), b.math("MULTIPLY", wn.outputs["Fac"], 0.6))
    tf = b.math("FRACT", tf)
    wip = b.ramp(tf, [(0.0, (0.55, 0.12, 0.5)), (0.3, (0.75, 0.62, 0.12)), (0.55, (0.15, 0.6, 0.35)), (0.8, (0.22, 0.3, 0.75)), (1.0, (0.55, 0.12, 0.5))])
    tint = b.mix(vein, (*PAL["wing"],), G.hexc(PAL["vein"]))
    base = b.mix(1.0, ic.outputs["Color"], tint, blend="MULTIPLY")
    base = b.mix(b.math("MULTIPLY", clear, 0.6), base, (*PAL["wing"],))
    c = b.mix(b.math("MULTIPLY", clear, 0.25), base, wip)
    b.set("Base Color", c)
    b.set("Roughness", smix(b, vein, 0.1, 0.35))
    b.set("Specular IOR Level", 1.0)
    b.set("Thin Film Thickness", b.math("MULTIPLY", b.math("ADD", 260.0, b.math("MULTIPLY", thick, 520.0)), clear))
    b.set("Thin Film IOR", 1.5)
    alpha = b.math("MULTIPLY", ic.outputs["Alpha"], 0.95)
    b.set("Alpha", alpha)
    # glow output
    hold = b.n("ShaderNodeHoldout")
    tr = b.n("ShaderNodeBsdfTransparent")
    mx = b.n("ShaderNodeMixShader")
    b.l(alpha, mx.inputs[0])
    b.l(tr.outputs[0], mx.inputs[1])
    b.l(hold.outputs[0], mx.inputs[2])
    WING_OUT["principled"] = b.p.outputs[0]
    WING_OUT["glow"] = mx.outputs[0]
    WING_OUT["mat"] = b.m
    return b.m


WING_OUT = {}
M_PLATE = m_chitin("Plates")                                  # thorax + abdomen tergites
M_SCUTUM = m_chitin("Scutum", dusty=True)
M_HEAD = m_chitin("HeadCapsule", tone=0.85, metal=0.25)
M_CORE = m_chitin("BodyCore", tone=0.7, metal=0.2, film=False, rim=0.06)  # the dark body under the plates
M_STERN = m_chitin("Sternites", tone=0.85, metal=0.25)
M_MEMB = m_membrane()
M_EYE = m_eye()
M_LEG = m_leg()
M_BRISTLE = m_simple("Bristles", PAL["bristle"], rough=0.32, rim=0.05, coat=0.4)
M_FACE = m_simple("Face", PAL["face"], rough=0.55, sheen=0.9, rim=0.0, relief=(90.0, 0.0015))
M_HALT = m_simple("Halteres", "#c4b064", rough=0.4, sss=0.4)
M_CALYP = m_simple("Calypters", "#d6ccb0", rough=0.5, sss=0.3, alpha=0.85)
M_PROB = m_simple("Proboscis", PAL["prob"], rough=0.4, sss=0.2, coat=0.3, emit=("MOUTH", 0.0, ACID, 1.6), relief=(60.0, 0.003))
M_LABELLUM = m_simple("Labellum", PAL["lab"], rough=0.3, sss=0.4, coat=0.6, emit=("MOUTH", 0.0, ACID, 2.2), relief=(110.0, 0.0025))
M_ACID = m_simple("AcidBead", "#c8f060", rough=0.08, coat=1.0, emit=("BEAD", 0.0, ACID, 3.0))
M_OCELLI = m_simple("Ocelli", "#c8e070", rough=0.1, coat=1.0, emit=("GLOW", 0.6, ACID, 0.8))
M_WING = m_wing()

DICED = {M_HEAD, M_CORE, M_EYE, M_FACE}      # materials whose ellipsoids get adaptive subdivision


def shell(*a, **k):
    return adaptive(D.shell(G, *a, **k), simple=True)


# ── model (+Y forward; root at the ground point; the body hangs at HOVER) ───
root = bpy.data.objects.new("Root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("Body", None)
G.link(body, creature=False)
body.parent = root
Z = HOVER


def ell(C, R, yn, phi, m=1.0):
    """Point and normal on an ellipsoid (centre C, radii R) at yn (-1 rear ..
    1 front) and phi (angle around the long axis, 0 = top)."""
    s = max(0.0, 1 - yn * yn) ** 0.5
    p = Vector((R.x * s * math.sin(phi) * m, R.y * yn * m, R.z * s * math.cos(phi) * m))
    n = Vector((p.x / R.x ** 2, p.y / R.y ** 2, p.z / R.z ** 2)).normalized()
    return C + p, n


def ellipsoid(name, C, R, mat, parent, nu=64, nv=32, local=False, attrs=None, squash=None):
    def fn(u, v):
        yn = math.cos(math.pi * v)
        p, n = ell(Vector((0, 0, 0)) if local else C, R, yn, 2 * math.pi * u)
        if squash:
            p = squash(p, u, v)
        return p, (attrs(u, v, p) if attrs else {"edge": 1.0})
    o = G.obj(name, G.grid_mesh(name, nu, nv, fn, cap0=True, cap1=True), mat, parent)
    if mat in DICED:
        adaptive(o)
    if local:
        o.location = C
    return o


def merge(name, meshes, mat, parent):
    bm = bmesh.new()
    for me in meshes:
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return G.obj(name, me, mat, parent)


def bristle(p, d, ln, r0=0.0065, curve=Vector((0, -1, 0)), bend=0.25):
    """A tapering bristle from p along d, curving toward 'curve'."""
    d = d.normalized()
    q = (d + curve.normalized() * bend).normalized()
    pts = G.bezier(p - d * 0.006, p + d * ln * 0.4, p + (d * 0.6 + q * 0.4).normalized() * ln * 0.8, p + q * ln, 6)
    return G.sweep("br", pts, lambda t: r0 * (1 - 0.8 * t) + 0.0008, sides=5, cap0=False, tip=0.004)


BR_BODY, BR_HEAD, BR_ABD = [], [], []

# thorax: a dark core under the plates
TC = Vector((0.0, 0.12, Z + 0.04))
TR = Vector((0.2, 0.27, 0.2))
ellipsoid("ThoraxCore", TC, TR * 0.985, M_CORE, body, 64, 40)


def th_plate(y0, y1, p0, p1, m0, mfn=None, dust=False):
    def fn(u, v):
        yn = y1 + (y0 - y1) * v          # v: front .. rear
        phi = p0 + (p1 - p0) * u
        m = m0 + (mfn(u, v) if mfn else 0.0)
        p, n = ell(TC, TR, yn, phi, m)
        p = p + n * 0.0015 * G.fbm(p * 35, 2)
        at = {}
        if dust:
            x = abs(p.x - TC.x)
            at["dust"] = max(G.smoothstep(0.012, 0.0, abs(x - 0.035)), 0.8 * G.smoothstep(0.016, 0.0, abs(x - 0.115)))
        return p, at
    return fn


lift = lambda u, v: 0.035 * G.smoothstep(0.0, 0.25, v)                    # rear lip of a plate rises over the next
PLATES = [
    shell("Collar", 48, 10, th_plate(0.74, 0.93, -1.75, 1.75, 1.02, lambda u, v: 0.02 * v), M_PLATE, body, 0.012, 0.004),
    shell("ScutumFront", 56, 26, th_plate(0.24, 0.76, -1.25, 1.25, 1.045, lambda u, v: 0.02 * (1 - v) - 0.03 * G.smoothstep(0.75, 1.0, abs(2 * u - 1)), True), M_SCUTUM, body, 0.014, 0.005),
    shell("ScutumRear", 56, 30, th_plate(-0.42, 0.21, -1.3, 1.3, 1.05, lambda u, v: 0.03 * (1 - v) * 0.5 - 0.03 * G.smoothstep(0.75, 1.0, abs(2 * u - 1)), True), M_SCUTUM, body, 0.014, 0.005),
]
for s in (-1, 1):
    a0, a1 = (1.42, 2.15) if s > 0 else (-2.15, -1.42)
    PLATES.append(shell("Pleuron", 24, 26, th_plate(-0.25, 0.62, a0, a1, 1.03), M_PLATE, body, 0.012, 0.004))
    a0, a1 = (2.22, 2.75) if s > 0 else (-2.75, -2.22)
    PLATES.append(shell("Sternopleuron", 20, 22, th_plate(-0.3, 0.45, a0, a1, 1.02), M_PLATE, body, 0.012, 0.004))


# scutellum: a rounded shield behind the scutum, its rim lifted
def scutellum(u, v):
    a = math.pi * (u - 0.5) * 1.0
    r = 0.125 * (0.35 + 0.65 * v)
    x = r * math.sin(a) * 1.25
    yb = -0.28 * TR.y + TC.y - 0.02
    y = yb - r * math.cos(a) * 0.95
    z = TC.z + TR.z * 0.86 - 0.02 - 0.05 * (r / 0.125) ** 2 + 0.02 * (1 - v)
    return Vector((x, y, z)), {}


PLATES.append(shell("Scutellum", 40, 14, scutellum, M_PLATE, body, 0.016, 0.005))

# thorax bristles: dorsocentral and acrostichal rows, notopleurals,
# supra- and post-alars, a fan of long scutellar marginals
for s in (-1, 1):
    for k in range(8):
        yn = 0.62 - k * 0.135
        if abs(yn - 0.225) < 0.05:
            continue
        for xo, ln in ((0.38, 0.085), (0.12, 0.05)):
            phi = s * xo * (1.0 + 0.15 * k / 8)
            p, n = ell(TC, TR, yn, phi, 1.07)
            BR_BODY.append(bristle(p, n + Vector((0, -0.9, 0)), ln * (0.8 + 0.4 * rng.random())))
    for yn, phi, ln in ((0.55, 1.2, 0.08), (0.35, 1.3, 0.09), (0.0, 1.25, 0.09), (-0.2, 1.15, 0.08), (0.2, 1.5, 0.07)):
        p, n = ell(TC, TR, yn, s * phi, 1.05)
        BR_BODY.append(bristle(p, n + Vector((s * 0.4, -0.6, 0.2)), ln))
for k in range(6):
    a = math.pi * (k / 5 - 0.5) * 0.9
    r = 0.125
    p = Vector((r * math.sin(a) * 1.25, -0.28 * TR.y + TC.y - 0.02 - r * math.cos(a) * 0.95, TC.z + TR.z * 0.86 - 0.07))
    d = Vector((math.sin(a) * 0.6, -1.0, 0.45))
    BR_BODY.append(bristle(p, d, 0.11 if k in (1, 4) else 0.075, r0=0.007, curve=Vector((0, -1, -0.2))))

# ── head ─────────────────────────────────────────────────────────────────
HC = Vector((0.0, 0.43, Z + 0.035))
head = bpy.data.objects.new("HeadPivot", None)
G.link(head, creature=False)
head.parent = body
head.location = HC
ellipsoid("Head", Vector((0, 0, 0)), Vector((0.135, 0.1, 0.13)), M_HEAD, head, 48, 28)
ellipsoid("Neck", Vector((0, -0.09, -0.01)), Vector((0.07, 0.06, 0.065)), M_CORE, head, 24, 12)
EYES = []
for s in (-1, 1):
    C = Vector((s * 0.088, 0.03, 0.03))

    def eye_sq(p, u, v, s=s):
        # flatten the inner face where the eyes meet the frons
        if p.x * s < -0.03:
            p.x = s * -0.03 + (p.x * s + 0.03) * 0.35 * s
        return p
    e = ellipsoid("Eye", C, Vector((0.095, 0.1, 0.118)), M_EYE, head, 64, 40, local=True, squash=eye_sq)
    e.rotation_euler = (0.15, s * -0.12, s * 0.25)
    EYES.append(e)
# face: golden pollinose plate below the eyes, the antennae in it
ellipsoid("Face", Vector((0, 0.075, -0.04)), Vector((0.065, 0.045, 0.075)), M_FACE, head, 32, 16)
for s in (-1, 1):
    b0 = Vector((s * 0.022, 0.1, 0.0))
    pts = G.bezier(b0, b0 + Vector((s * 0.005, 0.02, -0.02)), b0 + Vector((s * 0.01, 0.03, -0.05)), b0 + Vector((s * 0.012, 0.028, -0.075)), 8)
    G.obj("Antenna", G.sweep("ant", pts, lambda t: 0.011 * (1 - 0.3 * t), sides=8, attr_fn=lambda t, a: {"jn": 0.0, "tip": 0.0}), M_LEG, head)
    ap = pts[-3]
    BR_HEAD.append(bristle(ap, Vector((s * 0.5, 0.6, 0.3)), 0.06, r0=0.003, curve=Vector((s, 0.3, -0.2))))
# ocelli and vertex bristles
for k, (x, y) in enumerate(((0.0, 0.005), (-0.016, -0.018), (0.016, -0.018))):
    o = G.obj("Ocellus", G.grid_mesh("oc", 10, 6, lambda u, v: (Vector((0.008 * math.sin(math.pi * v) * math.cos(2 * math.pi * u), 0.008 * math.sin(math.pi * v) * math.sin(2 * math.pi * u), 0.006 * math.cos(math.pi * v))), {}), cap0=True, cap1=True), M_OCELLI, head)
    o.location = (x, y, 0.128)
for s in (-1, 1):
    for k in range(5):
        a = 0.35 + k * 0.28
        p = Vector((s * (0.05 + 0.1 * math.sin(a * 0.9)), -0.04 - 0.03 * k, 0.12 - 0.035 * k))
        BR_HEAD.append(bristle(p, Vector((s * 0.3, -0.6, 0.8)), 0.05 + 0.015 * (k < 2), r0=0.005))
    for k in range(3):
        p = Vector((s * 0.022, 0.05 - 0.03 * k, 0.126))
        BR_HEAD.append(bristle(p, Vector((s * 0.5, 0.5, 0.8)), 0.05, r0=0.0045, curve=Vector((0, 1, 0))))

# proboscis (rebuilt per pose)
PROB = {"stem": None, "lab": [], "bead": None}

# ── abdomen ──────────────────────────────────────────────────────────────
J = Vector((0.0, -0.09, Z + 0.0))          # petiole joint: the abdomen curls about it
abd = bpy.data.objects.new("AbdomenPivot", None)
G.link(abd, creature=False)
abd.parent = body
abd.location = J
AC = Vector((0.0, -0.42, -0.02))            # abdomen centre, relative to J
AR = Vector((0.33, 0.5, 0.285))


def ab_point(t, phi, m=1.0):
    x = 1 - 2 * t
    s = max(0.0, 1 - x * x) ** 0.5
    s *= 0.78 + 0.22 * G.smoothstep(0.0, 0.55, t)
    s *= 1 - 0.18 * G.smoothstep(0.7, 1.0, t)
    s = max(s, 0.28) if t < 0.5 else s
    px = AR.x * s * math.sin(phi) * m
    pz = AR.z * s * math.cos(phi) * m
    if pz < 0:
        pz *= 0.9
    p = AC + Vector((px, AR.y * x, pz))
    d = Vector((px / AR.x, 0.0, pz / AR.z))
    nrm = Vector((d.x / AR.x, (x / AR.y) * 0.3, d.z / AR.z)).normalized()
    return p, nrm


def _blob(q, freq, off, rmin, rmax, keep=1.0):
    d, pts = noise.voronoi(q * freq + off, distance_metric="DISTANCE")
    c = pts[0]
    h = G.hash01(int(c.x * 131 + 7), int(c.y * 77 + 3), int(c.z * 53 + 11))
    h2 = G.hash01(int(c.x * 31 + 1), int(c.y * 97 + 5), int(c.z * 13 + 2))
    if h2 > keep:
        return 0.0, h
    r = rmin + (rmax - rmin) * h2 / keep
    return G.smoothstep(r, r * 0.15, d[0]), h


def sac_at(p):
    """Spore sacs: round blobs of varied size under the skin (two sizes, a
    warped lattice), not packed cells."""
    w = Vector((noise.noise(p * 5 + Vector((1.3, 0, 0))), noise.noise(p * 5 + Vector((0, 2.1, 0))), noise.noise(p * 5 + Vector((0, 0, 3.7)))))
    q = p + w * 0.035
    b1, h1 = _blob(q, 6.5, Vector((3.3, 1.7, 0.4)), 0.42, 0.72, 0.9)
    b2, h2 = _blob(q, 13.0, Vector((0.7, 5.1, 2.2)), 0.3, 0.55, 0.75)
    if b1 >= b2 * 0.8:
        return b1, h1
    return b2 * 0.8, h2 * 0.7


def memb_fn(u, v):
    t = min(0.995, 0.005 + v * 0.99)
    phi = 2 * math.pi * u
    p, n = ab_point(t, phi)
    prof, h = sac_at(p)
    bulge = 0.016 * prof ** 0.6 * (0.6 + 0.4 * h) - 0.003
    p = p + n * bulge
    return p, {"sac": prof, "sacv": h, "edge": 1.0}


memb = adaptive(G.obj("Membrane", G.grid_mesh("memb", 288, 170, memb_fn, cap0=True, cap1=True), M_MEMB, abd))

BANDS = [(1 - math.cos(math.pi * q)) / 2 for q in (0.1, 0.27, 0.43, 0.58, 0.72, 0.86)]
TERG = []
for k in range(len(BANDS) - 1):
    t0, t1 = BANDS[k], BANDS[k + 1]
    PH = math.radians(54 - 5 * k)

    def tfn(u, v, t0=t0, t1=t1, PH=PH, k=k):
        uu = 2 * u - 1
        phi = uu * PH
        gap = 0.075 + 0.012 * k
        t = t0 + v * (t1 - t0 - gap) - 0.02 * (1 - abs(uu)) ** 2 * (k == 0)
        # roof tile: tucked front, rolled rear lip; edges sink toward the skin
        m = 1.03 + 0.075 * v ** 0.7 - 0.02 * G.smoothstep(0.85, 1.0, v) - 0.05 * G.smoothstep(0.72, 1.0, abs(uu))
        # the rear margin is a little ragged
        t += 0.006 * math.sin(uu * 17 + k) * G.smoothstep(0.8, 1.0, v)
        p, n = ab_point(t, phi, m)
        p = p + n * 0.002 * G.fbm(p * 30, 2)
        return p, {}
    o = shell("Tergite", 72, 26, tfn, M_PLATE, abd, 0.02, 0.005)
    TERG.append(o)
    # bristles along the rear margin
    for i in range(9):
        uu = (i / 8) * 2 - 1
        phi = uu * PH * 0.85
        p, n = ab_point(t1 - 0.075 - 0.012 * k, phi, 1.11)
        BR_ABD.append(bristle(p, n * 0.5 + Vector((0, -1, 0.1)), 0.05 + 0.025 * rng.random(), r0=0.0055))
# sternites under the belly
for k in range(4):
    t0, t1 = BANDS[k + 1], BANDS[k + 2]

    def sfn(u, v, t0=t0, t1=t1):
        phi = math.pi + (2 * u - 1) * math.radians(34)
        t = t0 + v * (t1 - t0 - 0.06)
        m = 1.06 + 0.03 * v
        p, n = ab_point(t, phi, m)
        return p, {}
    shell("Sternite", 28, 12, sfn, M_STERN, abd, 0.01, 0.004)
# terminalia: a short dark tip
tp = [AC + Vector((0, -AR.y * 0.96 - 0.03 * i, -0.02 - 0.012 * i)) for i in range(6)]
G.obj("Tail", G.sweep("tail", tp, lambda t: 0.05 * (1 - t) ** 0.8 + 0.006, sides=12, attr_fn=lambda t, a: {"edge": 1.0}, tip=0.03), M_CORE, abd)

# bristle meshes merged per parent
merge("ThoraxBristles", BR_BODY, M_BRISTLE, body)
merge("HeadBristles", BR_HEAD, M_BRISTLE, head)
merge("AbdomenBristles", BR_ABD, M_BRISTLE, abd)

# ── wings, calypters, halteres ─────────────────────────────────────────────
L_W = 1.02


def chord(u):
    if u < 0.55:
        c = 0.36 * (0.2 + 0.8 * (u / 0.55) ** 0.6)
    else:
        c = 0.36 * max(0.0, 1 - ((u - 0.55) / 0.46) ** 2) ** 0.5
    return max(c, 0.02)


def wing_mesh(s):
    def fn(u, v):
        c = chord(u)
        y = 0.03 * math.sin(math.pi * u) + 0.02 - v * c
        z = 0.004 * math.sin(v * math.pi * 4) * u + 0.012 * u * u
        return Vector((s * u * L_W, y, z)), {"wu": u, "wv": v}
    return G.grid_mesh("wing", 56, 22, fn, wrap_u=False)


WINGS = []
for s in (-1, 1):
    o = G.obj("Wing", wing_mesh(s), M_WING, body)
    o.rotation_mode = "QUATERNION"
    try:
        o.cycles.motion_steps = 3
    except Exception:
        pass
    WINGS.append({"o": o, "s": s, "root": Vector((s * 0.15, 0.17, Z + 0.15))})
    ellipsoid("Calypter", Vector((s * 0.13, 0.03, Z + 0.11)), Vector((0.055, 0.045, 0.012)), M_CALYP, body, 24, 10)
    hp = [Vector((s * 0.13, -0.0, Z + 0.07)), Vector((s * 0.16, -0.04, Z + 0.065)), Vector((s * 0.18, -0.07, Z + 0.06))]
    G.obj("Haltere", G.sweep("hal", hp, lambda t: 0.007, sides=6), M_HALT, body)
    ellipsoid("HaltereKnob", hp[-1], Vector((0.022, 0.026, 0.02)), M_HALT, body, 16, 8)


def wing_matrix(w, p, beat=1.0, rest=None):
    s = w["s"]
    if rest is not None:
        flap, sweep, feather = rest
    else:
        flap = (0.05 - 0.8 * math.cos(2 * math.pi * p)) * beat
        sweep = 0.42 - 0.22 * math.sin(2 * math.pi * p) * beat
        feather = 0.45 * math.sin(2 * math.pi * p) * beat
    return (Matrix.Translation(w["root"]) @ Matrix.Rotation(-s * sweep, 4, "Z") @ Matrix.Rotation(s * flap, 4, "Y")
            @ Matrix.Rotation(feather, 4, "X"))


def key_wings(p, dp, beat=1.0, rest=None):
    """Keyframe each wing at FR-0.5, FR, FR+0.5 (stroke phase p-dp, p, p+dp):
    Cycles' motion blur smears the wing along its stroke."""
    for w in WINGS:
        o = w["o"]
        o.animation_data_clear()
        prev = None
        for fr, pp in ((FR - 0.5, p - dp), (FR, p), (FR + 0.5, p + dp)):
            loc, rot, _ = wing_matrix(w, pp, beat, rest).decompose()
            if prev is not None and prev.dot(rot) < 0:
                rot.negate()
            prev = rot
            o.location = loc
            o.rotation_quaternion = rot
            o.keyframe_insert("location", frame=fr)
            o.keyframe_insert("rotation_quaternion", frame=fr)
    sc.frame_set(FR)


# ── legs ───────────────────────────────────────────────────────────────────
HIPS = [(0.25, 0.055), (0.14, 0.085), (0.03, 0.075)]
LEGS = []
for s in (-1, 1):
    for i, (hy, hx) in enumerate(HIPS):
        LEGS.append({"s": s, "i": i, "hip": Vector((s * hx, hy, Z - 0.12)), "obj": None, "sp": None})


def replace(o, me, m):
    me.materials.clear()
    me.materials.append(m)
    old = o.data
    o.data = me
    bpy.data.meshes.remove(old)


def build_leg(L, knee, ankle, foot):
    """Coxa, a stout femur, tibia, five tarsomeres and claws; a dark pinched
    gap at each joint; spines on femur and tibia (a merged mesh)."""
    hip = L["hip"]
    s = L["s"]
    out = Vector((s, 0, 0))
    cox = hip + (knee - hip).normalized() * 0.07 + Vector((0, 0, -0.02))
    pts = (G.bezier(hip, hip.lerp(cox, 0.5), cox, cox, 4)[:-1]
           + G.bezier(cox, cox.lerp(knee, 0.4) + Vector((0, 0, 0.025)), knee - (knee - cox).normalized() * 0.03, knee, 11)[:-1]
           + G.bezier(knee, knee + (ankle - knee) * 0.35 + out * 0.01, ankle - (ankle - knee).normalized() * 0.03, ankle, 11)[:-1]
           + G.bezier(ankle, ankle.lerp(foot, 0.4), foot + Vector((0, 0, 0.015)), foot, 10))
    lens = [0.0]
    for a, b in zip(pts, pts[1:]):
        lens.append(lens[-1] + (b - a).length)
    Lt = lens[-1]

    def tat(p):
        k = min(range(len(pts)), key=lambda i: (pts[i] - p).length)
        return lens[k] / Lt
    jc, jk, ja = tat(cox), tat(knee), tat(ankle)
    tars = [ja + (1 - ja) * q for q in (0.3, 0.5, 0.67, 0.82)]
    joints = (jc, jk, ja)

    def rad(t):
        if t < jc:
            r = 0.03
        elif t < jk:
            q = (t - jc) / (jk - jc)
            r = 0.022 + 0.01 * math.sin(math.pi * q ** 0.8)
        elif t < ja:
            r = 0.018 - 0.004 * (t - jk) / (ja - jk)
        else:
            r = 0.012 - 0.005 * (t - ja) / (1 - ja)
        for j in joints:
            dt = t - j
            r *= 1 - 0.45 * math.exp(-(dt / 0.012) ** 2)
            r *= 1 + 0.15 * math.exp(-((dt - 0.03) / 0.018) ** 2)
        for j in tars:
            r *= 1 - 0.3 * math.exp(-((t - j) / 0.008) ** 2)
        return r

    def attr(t, a):
        jn = max(math.exp(-((t - j) / 0.01) ** 2) for j in joints + tuple(tars))
        return {"jn": jn, "tip": G.smoothstep(ja, 1.0, t)}
    me = G.sweep("leg", pts, rad, sides=10, attr_fn=attr, tip=0.012)
    # spines: a ventral row on the femur, a few rings on the tibia
    fr = G.frames_along(pts)
    spines = []
    for k, p in enumerate(pts):
        t = lens[k] / Lt
        if not (jc + 0.04 < t < ja - 0.02) or k % 2:
            continue
        tg, nr, bn = fr[k]
        for a in ((2.2, 3.6) if t < jk else (1.0, 2.6, 4.4)):
            if G.hash01(k, int(a * 10), L["i"], s + 2) < 0.35:
                continue
            d = (nr * math.cos(a) + bn * math.sin(a))
            spines.append(bristle(p + d * rad(t) * 0.8, d * 0.8 + tg * 0.6, 0.03 + 0.02 * G.hash01(k, L["i"]), r0=0.0045, curve=tg, bend=0.4))
    tg = fr[-1][0]
    for sd in (-1, 1):
        side = tg.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
        spines.append(bristle(pts[-1] + tg * 0.008, tg + side * sd * 0.6 + Vector((0, 0, -0.5)), 0.025, r0=0.004, curve=Vector((0, 0, -1)), bend=0.6))
    bm = bmesh.new()
    bm.from_mesh(me)
    nleg = len(bm.verts)
    for sp in spines:
        bm.from_mesh(sp)
        bpy.data.meshes.remove(sp)
    # spines/claws: mark them dark tips (attrs filled for the new verts)
    me2 = bpy.data.meshes.new("leg")
    bm.to_mesh(me2)
    bm.free()
    bpy.data.meshes.remove(me)
    for p in me2.polygons:
        p.use_smooth = True
    if L["obj"] is None:
        L["obj"] = adaptive(G.obj("Leg", me2, M_LEG, body))
    else:
        replace(L["obj"], me2, M_LEG)


def leg_pose(L, t, raise_=0.0, curl=0.0):
    s, i, hip = L["s"], L["i"], L["hip"]
    sw = 0.025 * math.sin(2 * math.pi * t + i * 1.3 + (s > 0))
    if i == 0:
        knee = hip + Vector((s * 0.12, 0.1, -0.06))
        ankle = knee + Vector((s * 0.03, 0.04 + sw, -0.2))
        foot = ankle + Vector((s * 0.02, 0.06, -0.08))
        if raise_:
            knee += Vector((0, 0.06, 0.08)) * raise_
            ankle = ankle.lerp(knee + Vector((s * 0.03, 0.2, -0.05)), raise_)
            foot = foot.lerp(ankle + Vector((s * 0.0, 0.1, 0.02)), raise_)
    elif i == 1:
        knee = hip + Vector((s * 0.17, 0.0, -0.05))
        ankle = knee + Vector((s * 0.04, -0.06 + sw, -0.21))
        foot = ankle + Vector((s * 0.02, -0.04, -0.1))
    else:
        knee = hip + Vector((s * 0.15, -0.1, -0.04))
        ankle = knee + Vector((s * 0.02, -0.12 + sw, -0.21))
        foot = ankle + Vector((0, -0.08, -0.08))
    if curl:
        # dead: legs fold in over the belly, tarsi hooked
        knee = hip.lerp(knee, 1 - 0.3 * curl) + Vector((0, 0, -0.02 * curl))
        ankle = knee.lerp(ankle, 1 - 0.25 * curl) + (hip - knee) * 0.0
        ankle = ankle + Vector((-s * 0.12, 0, 0.05)) * curl
        foot = ankle + (Vector((-s * 0.06, 0, 0.06)) * curl + (foot - ankle) * (1 - curl))
    build_leg(L, knee, ankle, foot)


# ── proboscis and acid bead ───────────────────────────────────────────────
PROB = {"stem": None, "lab": None, "bead": None}


def build_mouth(ext, bead):
    b0 = Vector((0, 0.07, -0.085))
    tip = b0.lerp(b0 + Vector((0, 0.17, -0.13)), ext) + Vector((0, 0.035, -0.1)) * (1 - ext)
    mid = b0.lerp(tip, 0.5) + Vector((0, -0.02 + 0.03 * ext, -0.02))
    pts = G.bezier(b0, mid, mid.lerp(tip, 0.6), tip, 10)
    # rostrum: wide, membranous, ringed; haustellum: narrower, hard
    me = G.sweep("prob", pts, lambda t: (0.03 - 0.012 * G.smoothstep(0.35, 0.55, t)) * (1 + 0.07 * math.sin(t * 48) * (1 - G.smoothstep(0.3, 0.5, t))), sides=14)
    if PROB["stem"] is None:
        PROB["stem"] = adaptive(G.obj("Proboscis", me, M_PROB, head))
    else:
        replace(PROB["stem"], me, M_PROB)
    lab = []
    for sd in (-1, 1):
        # a fleshy sponging lobe, flattened and splayed outward
        C = tip + Vector((sd * 0.024, 0.014, -0.014))
        R = Matrix.Rotation(sd * 0.5, 3, "Y")
        lab.append(G.grid_mesh("lab", 24, 14, lambda u, v, C=C, R=R: (C + R @ Vector((0.036 * math.sin(math.pi * v) * math.cos(2 * math.pi * u), 0.034 * math.sin(math.pi * v) * math.sin(2 * math.pi * u), 0.014 * math.cos(math.pi * v))), {}), cap0=True, cap1=True))
    bm = bmesh.new()
    for m in lab:
        bm.from_mesh(m)
        bpy.data.meshes.remove(m)
    me = bpy.data.meshes.new("labellum")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    if PROB["lab"] is None:
        PROB["lab"] = adaptive(G.obj("Labellum", me, M_LABELLUM, head))
    else:
        replace(PROB["lab"], me, M_LABELLUM)
    r = 0.068 * bead
    C = tip + Vector((0, 0.03, -0.035)) * (0.5 + bead)
    me = G.grid_mesh("bead", 20, 12, lambda u, v: (C + Vector((r * math.sin(math.pi * v) * math.cos(2 * math.pi * u), r * math.sin(math.pi * v) * math.sin(2 * math.pi * u), r * 1.1 * math.cos(math.pi * v))), {}), cap0=True, cap1=True)
    if PROB["bead"] is None:
        PROB["bead"] = G.obj("AcidBead", me, M_ACID, head)
    else:
        replace(PROB["bead"], me, M_ACID)
    PROB["bead"].hide_render = bead < 0.05


# ── poses ──────────────────────────────────────────────────────────────────
PASS_KNOBS = {          # GLOW, HOT
    "color": (0.8, 0.0),
    "glowcalm": (0.6, 0.0),
    "glow": (2.4, 1.0),          # mad: "stronger still" (the user, approval)
    "shadow": (0.0, 0.0),
}
CUR = {"pass": "color"}
P = Vector((0, 0, Z))


def knobs(gk=1.0, mouth=0.0, bead=0.0, dead=0.0):
    g, h = PASS_KNOBS[CUR["pass"]]
    if CUR["pass"] == "color":
        gk = min(gk, 1.6)
    set_knob("GLOW", g * gk)
    set_knob("HOT", min(1.0, h + 0.25 * max(0.0, gk - 1.0)))
    set_knob("MOUTH", mouth * (0.6 if CUR["pass"] == "color" else 1.0))
    set_knob("BEAD", bead * (0.3 if CUR["pass"] == "color" else 1.0))      # acid green, not clipped white
    set_knob("DEAD", dead)
    set_knob("GLOWBASE", 1.0 if CUR["pass"] == "color" else 0.8)


def pivot(rot, extra=Vector((0, 0, 0))):
    body.rotation_euler = rot
    R = body.rotation_euler.to_matrix()
    body.location = P - R @ P + extra


def pose(anim, f):
    body.location = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    abd.rotation_euler = (0, 0, 0)
    abd.scale = (1, 1, 1)
    head.rotation_euler = (0, 0, 0)
    if anim == "fly":
        t = f / ANIMS["fly"]
        pivot((0.06, 0, 0), Vector((0, 0, 0.012 * math.sin(2 * math.pi * t))))
        abd.rotation_euler = (0.07, 0, 0)
        k = 1 + 0.02 * math.sin(2 * math.pi * t)
        abd.scale = (k, 1, k)
        knobs(1.0 + 0.1 * math.sin(2 * math.pi * t))
        key_wings(t, 0.07, 1.0)
        for L in LEGS:
            leg_pose(L, t)
        build_mouth(0.0, 0.0)
    elif anim == "attack":
        # wind-up (0-1): rear back, abdomen pumps forward under the body, the
        # sacs flare, the proboscis reaches out and an acid bead swells;
        # spit (2): pitch down at the target; recoil (3-4)
        rear = (0.55, 1.0, 0.15, 0.0, 0.0)[f]
        thrust = (0.0, 0.1, 1.0, 0.45, 0.1)[f]
        bead = (0.35, 0.8, 1.0, 0.0, 0.0)[f]
        ext = (0.35, 0.75, 1.0, 0.6, 0.25)[f]
        gk = (1.35, 2.0, 2.6, 1.5, 1.1)[f]
        pivot((0.3 * rear - 0.42 * thrust, 0, 0), Vector((0, -0.08 * rear + 0.16 * thrust, 0.06 * rear - 0.08 * thrust)))
        abd.rotation_euler = (0.08 + 0.5 * rear + 0.22 * thrust, 0, 0)
        k = 1 + 0.07 * rear - 0.05 * thrust
        abd.scale = (k, 1 - 0.03 * rear, k)
        head.rotation_euler = (-0.22 * thrust + 0.1 * rear, 0, 0)
        knobs(gk, mouth=0.4 * rear + thrust * 0.9 + 0.2, bead=bead)
        key_wings((0.05, 0.45, 0.6, 0.15, 0.35)[f], 0.0, 1.15)       # no edge-on wing on the spit frame
        for L in LEGS:
            leg_pose(L, f / 5, raise_=rear * (L["i"] == 0) + 0.5 * thrust * (L["i"] == 0))
        build_mouth(ext, bead)
    else:   # corpse: on its back on the floor, legs curled up, wings splayed
        pivot((0, math.radians(158), 0.0), Vector((0, 0, -Z + 0.2)))
        abd.rotation_euler = (-0.1, 0.05, 0)
        abd.scale = (1.0, 0.97, 0.8)
        head.rotation_euler = (0.3, 0, 0.15)
        knobs(0.18, dead=0.75)
        key_wings(0, 0.0, 0.0, rest=(-0.05, 0.75, 0.1))
        for L in LEGS:
            leg_pose(L, 0.3, curl=1.0)
        build_mouth(0.15, 0.0)
    bpy.context.view_layer.update()


# ── camera, passes, rendering ──────────────────────────────────────────────
root.scale = (SCALE,) * 3
# (w, h, cy, cx) in gcommon.camera units: h and cy are heights (screen = x 0.707)
CAN = {"fly": (5.4, 4.8, 3.2, 0.0), "attack": (5.4, 4.8, 3.2, 0.0), "corpse": (4.4, 3.8, 0.35, 0.0)}
SHADOW_CAN = {"fly": (5.6, 4.6, -0.05, 1.75), "attack": (5.6, 4.6, -0.05, 1.75), "corpse": (4.6, 3.8, 0.0, 0.4)}
cam = bpy.data.cameras.new("FactorioCamera")
cam.type = "ORTHO"
cam.sensor_fit = "HORIZONTAL"
cam.clip_end = 300
camo = bpy.data.objects.new("FactorioCamera", cam)
sc.collection.objects.link(camo)
sc.camera = camo
camo.rotation_euler = (G.T, 0, 0)
CANVAS = {}
cpath = os.path.join(OUT, "canvas.json")
if os.path.exists(cpath):
    CANVAS = json.load(open(cpath))


def set_canvas(ps, anim, d=None, f=None):
    kind = "shadow" if ps == "shadow" else "body"
    w, h, cy, cx = (SHADOW_CAN if kind == "shadow" else CAN)[anim]
    hk = float(os.environ.get("CAN_H_SCALE", "1"))      # re-render of clipped frames: a taller canvas
    if hk != 1.0:
        h *= hk
    rpx = (CPX if ps == "color" else GPX) * SS
    cam.ortho_scale = w
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    camo.location = up * (cy / G.SQ2) - fwd * 80 + Vector((cx, 0, 0))
    sc.render.resolution_x = int(round(w * rpx))
    sc.render.resolution_y = int(round(h / G.SQ2 * rpx))
    sc.render.resolution_percentage = 100
    key = "%s-%s" % (ps, anim) if hk == 1.0 else "%s-%s_%02d_%02d" % (ps, anim, d, f)
    CANVAS[key] = [w, h, cy, rpx, cx]


def set_pass(ps):
    CUR["pass"] = ps
    kind = "glow" if ps.startswith("glow") else ps
    G.set_pass(kind)
    D.apply_pass_lights(kind)
    ko = bpy.data.objects["key"]
    ko.rotation_euler = (SHADOW_TOWARD if kind == "shadow" else D.KEY_TOWARD).to_track_quat("Z", "Y").to_euler()
    nt = WING_OUT["mat"].node_tree
    out = nt.nodes.get("Material Output")
    nt.links.new(WING_OUT["glow"] if kind == "glow" else WING_OUT["principled"], out.inputs["Surface"])
    sc.cycles.samples = SAMPLES if ps == "color" else max(24, SAMPLES // 4)


def render(ps, anim, d, f):
    set_canvas(ps, anim, d, f)
    pose(anim, f)
    root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))
    json.dump(CANVAS, open(cpath, "w"), indent=0)


json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))


def build_review(path):
    """The review file: calm fly at the origin, a mad copy 4.5 tiles east,
    Gleba ground, the Factorio camera (game angle, vanilla-matched light)
    and a perspective orbit camera; quick Cycles settings; packed."""
    set_pass("color")
    CUR["pass"] = "glow"          # mad knob values for the copy's materials
    pose("fly", 1)
    mad_vals = {"GLOW": 2.0, "HOT": 0.75}
    CUR["pass"] = "color"
    pose("fly", 1)
    # mad materials: copies of every material that has a GLOW/HOT knob
    mad = {}
    for m in list(bpy.data.materials):
        if m.node_tree and any(n.name in mad_vals for n in m.node_tree.nodes):
            mc = m.copy()
            mc.name = m.name + "_Mad"
            for n in mc.node_tree.nodes:
                if n.name in mad_vals:
                    n.outputs[0].default_value = mad_vals[n.name]
            mad[m.name] = mc
    # duplicate the hierarchy under a second root
    copies = {}

    def dup(o, parent):
        c = o.copy()
        if c.data is not None and o.type == "MESH":
            c.data = o.data           # shared mesh
        sc.collection.objects.link(c)
        c.parent = parent
        c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        if o.type == "MESH":
            for i, slot in enumerate(c.material_slots):
                if slot.material and slot.material.name in mad:
                    mm = mad[slot.material.name]
                    slot.link = "OBJECT"
                    slot.material = mm
        copies[o] = c
        for ch in o.children:
            dup(ch, c)
        return c
    root_mad = dup(root, None)
    root.name = "Bloatfly_Calm"
    root_mad.name = "Bloatfly_Mad"
    root_mad.location = (5.5, 0, 0)
    root.rotation_euler = (0, 0, -2 * math.pi * 6 / N_DIR)
    root_mad.rotation_euler = (0, 0, -2 * math.pi * 6 / N_DIR)
    # ground: Gleba lowland texture (packed), not a shadow catcher here
    g = G.STATE["ground"]
    g.is_shadow_catcher = False
    g.hide_render = False
    gm = bpy.data.materials.new("GlebaGround")
    gm.use_nodes = True
    nt = gm.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(os.path.join(HERE, "ground-gleba.png"))
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (64 / 1024, 64 / 256, 1)     # 64 px per tile
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], tx.inputs["Vector"])
    nt.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    g.data.materials.clear()
    g.data.materials.append(gm)
    D.apply_pass_lights("color")
    # Factorio camera framing both flies and their shadows
    cam.ortho_scale = 11.0
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    camo.location = up * (2.0) - fwd * 80 + Vector((4.2, 0, 0))
    sc.render.resolution_x = 1760
    sc.render.resolution_y = 1000
    # orbit camera: three-quarter close-up of the calm fly
    oc = bpy.data.cameras.new("OrbitCamera")
    oc.lens = 85
    oo = bpy.data.objects.new("OrbitCamera", oc)
    sc.collection.objects.link(oo)
    tgt = Vector((0, 0, HOVER * SCALE))
    oo.location = tgt + Vector((3.7, 1.3, 1.9)) * (SCALE / 1.1)
    oo.rotation_euler = (tgt - oo.location).to_track_quat("-Z", "Y").to_euler()
    oc.dof.use_dof = False
    sc.render.film_transparent = False
    G.STATE["world_bg"].inputs[0].default_value = (0.32, 0.34, 0.3, 1)
    # close-up render to the review folder
    rdir = os.path.dirname(path)
    sc.camera = oo
    sc.cycles.samples = SAMPLES
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    G.render_to(os.path.join(rdir, "bloatfly-closeup.png"))
    # game-angle frame of both
    sc.camera = camo
    sc.render.resolution_x, sc.render.resolution_y = 1760, 1000
    G.render_to(os.path.join(rdir, "bloatfly-gamecam.png"))
    # quick preview settings; the file opens in Material Preview through the
    # Factorio camera (Rendered shading is not kept in a saved file)
    sc.cycles.samples = 32
    sc.cycles.preview_samples = 64
    sc.cycles.use_preview_denoising = True
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type != "VIEW_3D":
                continue
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "MATERIAL"
                    sp.region_3d.view_perspective = "CAMERA"
                    sp.clip_end = 400
    txt = bpy.data.texts.new("HOW TO VIEW")
    txt.write("Bloat Fly HD review\n\n"
              "The file opens in Material Preview through the Factorio camera (game angle,\n"
              "vanilla-matched sun from the west at 44 deg). Left: calm. Right: mad\n"
              "(glow hotter and brighter).\n\n"
              "To see the real displacement (pits, ridges, facets) and the final shading:\n"
              "  hover the 3D view, press Z and choose Rendered, or press F12.\n\n"
              "Cameras: FactorioCamera (orthographic, 45 deg down, as the sprites are rendered)\n"
              "and OrbitCamera (three-quarter close-up). Numpad 0 = active camera; set the\n"
              "other one active with Ctrl+Numpad 0 after selecting it.\n"
              "Free orbit: middle mouse drag in the viewport.\n")
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "TEXT_EDITOR":
                area.spaces[0].text = txt
    sc.frame_current = FR
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("REVIEW_SAVED", path)
json.dump({"scale": SCALE, "hover": HOVER, "cpx": CPX, "gpx": GPX}, open(os.path.join(OUT, "meta.json"), "w"))

if JOB == "look":
    anim = os.environ.get("ANIM", "fly")
    frame = int(os.environ.get("FRAME", "0"))
    for ps in os.environ.get("PASSES", "color,glow,shadow").split(","):
        set_pass(ps)
        for d in DIRS:
            render(ps, anim, d, frame)
elif JOB == "preview":
    for ps in ("color", "glow", "shadow"):
        set_pass(ps)
        for d in (0, 2, 6, 10):
            render(ps, "fly", d, 0)
        for f in range(ANIMS["attack"]):
            render(ps, "attack", 2, f)
        render(ps, "corpse", 2, 0)
elif JOB == "frames":
    # FRAMES="color-attack_02_03 ..." (re-render listed frames)
    todo = os.environ["FRAMES"].split()
    for ps in ("color", "glow", "glowcalm", "shadow"):
        mine = [k for k in todo if k.startswith(ps + "-")]
        if not mine:
            continue
        set_pass(ps)
        for k in mine:
            name, d, f = k.split("-", 1)[1].rsplit("_", 2)
            render(ps, name, int(d), int(f))
elif JOB == "palette":
    for ps in ("color", "glow", "glowcalm", "shadow"):
        set_pass(ps)
        for d in (6, 10):
            render(ps, "fly", d, 0)
        render(ps, "attack", 6, 1)
elif JOB == "reviewset":
    for ps in ("color", "glow", "glowcalm", "shadow"):
        set_pass(ps)
        for d in range(0, 16, 2):
            render(ps, "fly", d, 0)
        for f in range(ANIMS["attack"]):
            render(ps, "attack", 6, f)
        if ps != "glowcalm":
            render(ps, "corpse", 6, 0)
elif JOB == "review":
    build_review(argv[4] if len(argv) > 4 else os.path.join(OUT, "bloatfly.blend"))
elif JOB in ANIMS:
    anim = JOB
    passes = os.environ.get("PASSES", "color,glow,glowcalm,shadow").split(",")
    if anim == "corpse":
        passes = [p for p in passes if p != "glowcalm"]
    for ps in passes:
        set_pass(ps)
        for d in range(N_DIR):
            for f in range(ANIMS[anim]):
                render(ps, anim, d, f)
        print("PASS", ps, anim, flush=True)
print("ALL_DONE")
