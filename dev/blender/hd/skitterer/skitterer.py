# Mire Skitterer (Gleba wave enemy), HD detail pass (see ../../HD-SPEC.md and
# ../../DETAIL-METHOD.md). A dog-sized jewel beetle of the mire: a punctate,
# bevelled pronotum and scutellum over a low head with serrated hooked
# mandibles and serrate antennae; five roof-tile abdominal tergites with
# sutures, a medial carina and lateral spines; wet oil-slick intersegmental
# membrane in the gaps; six jointed, spined legs; a raised lantern tail: a
# segmented stalk, a chitin cage of ribs over a translucent pink bladder with
# veins and a lobed photophore inside. Mire grime in every crevice.
#   blender -b -P skitterer.py -- <out_dir> <job> [samples] [dirs]
# jobs: look (run frame 0, given dirs, all passes), preview (4 dirs + attack +
#       corpse), run | attack | corpse (16 directions, every frame, all
#       passes), review (save the review .blend; out_dir = the .blend path)
# Passes: color, glow, shadow. Raw: <out>/<pass>-<anim>_<dd>_<ff>.png,
# canvas.txt, anims.json, meta.json.
import bpy, math, sys, os, json, random
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gcom as G
import detail as D

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/skitterer"
JOB = argv[1] if len(argv) > 1 else "look"
SAMPLES = int(argv[2]) if len(argv) > 2 else 256
FPX, SS = 128, 2                 # colour sheets at 128 px/tile, raw at 2x
N_DIR = 16
ANIMS = {"run": 12, "attack": 10, "corpse": 1}
STRIDE = 0.8
SCALE = 1.45
if JOB != "review":
    os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
D.vanilla_rig(G)
sc.cycles.max_bounces = 8
sc.cycles.transmission_bounces = 6
# crisp: no DOF / motion blur / glare; the denoiser guided by albedo + normal
# (accurate prefilter) so it keeps texture; a slightly tighter pixel filter
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.adaptive_threshold = 0.01
sc.cycles.filter_width = 1.0
sc.render.use_motion_blur = False
rng = random.Random(7)

# ── palettes (sRGB hex -> linear). HD-SPEC "Bright colour, never grey": every
# surface carries a saturated family hue; darkness only in cavities, and even
# there it is a deep colour, not black or grey. Pick with PAL=A|B|C.
PALETTES = {
    # A (recommended): emerald jewel beetle, copper-rose legs, sapphire depths
    "A": dict(jewel=("#1fcf78", "#12b4c8", "#8a5cff", "#ff8a3a"), leg=("#e8782a", "#f0b030", "#d04a80", "#8a4ce8"),
              deep="#0b2c52", bevel="#d8ffb8", worn="#ffc860", mud=("#2c5a10", "#5a8c18", "#c0b83c"),
              memb=("#7a1a64", "#b02a86"), mand=("#4a0c34", "#b0283c", "#f0903a", "#ffe6a8"), eye=("#5a0a30", "#ff4a72")),
    # B: violet-magenta-copper-gold body (warmest against green ground), teal legs
    "B": dict(jewel=("#9a4cff", "#e040b8", "#ff7a30", "#ffc830"), leg=("#14b8aa", "#22d890", "#2e86ea", "#14b8aa"),
              deep="#30104e", bevel="#ffe4f4", worn="#ffd070", mud=("#2c5a10", "#5a8c18", "#c0b83c"),
              memb=("#12505c", "#1e8a8a"), mand=("#3a2008", "#b86a10", "#ffc040", "#fff0b8"), eye=("#0a4a24", "#40ff88")),
    # C: turquoise-sky-gold-emerald body, violet-magenta legs
    "C": dict(jewel=("#00c8b4", "#1a84ff", "#ffaa00", "#14d058"), leg=("#7a34e8", "#c428cc", "#f03c8a", "#7a34e8"),
              deep="#04305a", bevel="#5cf0d8", worn="#ffa828", mud=("#2c5a10", "#5a8c18", "#c0b83c"),
              memb=("#7a1a4a", "#b02a6a"), mand=("#4a0a1a", "#c02a2a", "#ff8a30", "#ffe0a0"), eye=("#3a0a5a", "#c060ff")),
}
PAL = os.environ.get("PAL", "A")
PP = {k: (tuple(G.hexc(x) for x in v) if isinstance(v, tuple) else G.hexc(v)) for k, v in PALETTES[PAL].items()}
EMERALD, TEAL, VIOLET, COPPER = PP["jewel"]
CH_DARK = PP["deep"]                 # cavities, grooves, sutures: a deep colour
WORN = PP["worn"]                    # worn edge: the bright under-layer shows
BEVEL = PP["bevel"]
MUD, MUD_MID, MUD_DRY = PP["mud"]    # Gleba mire slime: moss green, lime, ochre where it dries
MEMB, MEMB2 = PP["memb"]
PINK = (1.0, 0.30, 0.62)
PINK_HOT = (1.0, 0.72, 0.88)

CTRL = {}
DISP = 0.006          # displacement depth of the medium relief (units before SCALE)


def dice(o, px=1.0):
    """Adaptive subdivision for true displacement: SIMPLE (keeps bevels hard),
    diced to about one raw pixel. Must stay the last modifier."""
    m = o.modifiers.new("dice", "SUBSURF")
    m.subdivision_type = "SIMPLE"
    m.levels = 0
    m.render_levels = 2
    m.use_adaptive_subdivision = True
    m.adaptive_space = "PIXEL"
    m.adaptive_pixel_size = px
    return o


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


def jewel_field(b, span=0.5):
    """The structural-colour field: noise + viewing angle + a gradient fixed
    to the creature, so each sprite direction shows a different hue."""
    v = b.coords(1.0)
    nz = b.noise(v, 3.2, 3, 0.5, 0.8)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.45)
    field = b.math("ADD", b.math("MULTIPLY", nz.outputs["Fac"], 0.35), b.math("MULTIPLY", lw.outputs["Facing"], 0.8))
    oc = b.n("ShaderNodeSeparateXYZ")
    b.l(b.n("ShaderNodeTexCoord").outputs["Object"], oc.inputs[0])
    g = b.math("ADD", b.math("MULTIPLY", oc.outputs["X"], 0.6 / span), b.math("MULTIPLY", oc.outputs["Y"], 0.9 / span))
    return b.math("ADD", field, b.math("MULTIPLY", g, 0.55))


def jewel_col(b, field, cols=None):
    cols = cols or (EMERALD, TEAL, VIOLET, COPPER)
    sw = b.maprange(field, -0.1, 1.4, 0.0, 1.0)
    return b.ramp(sw, [(0.08, cols[0]), (0.36, cols[1]), (0.64, cols[2]), (0.92, cols[3])])


def grime(b, c, rough, v, cav, low_z=0.10, amount=1.0):
    """Mire grime: dark wet mud packed into crevices and splashed on the lowest
    parts, a paler dried rim where it thins out, sparse dried flecks on top.
    Returns (colour, roughness, mud mask, dry mask, mud relief)."""
    oc = b.n("ShaderNodeSeparateXYZ")
    b.l(b.n("ShaderNodeNewGeometry").outputs["Position"], oc.inputs[0])     # world z: height off the mire
    gn = b.noise(v, 18.0, 5, 0.65, 0.4)
    gfac = gn.outputs["Fac"]
    crev = b.maprange(cav, 0.86, 0.55)                                   # 1 deep in a crevice
    crev = b.math("MULTIPLY", crev, b.maprange(gfac, 0.35, 0.55, 0.4, 1.0), clamp=True)
    # splashes: thrown up from the mire, densest low down, ragged at the top
    spl = b.noise(v, 26.0, 6, 0.7, 0.6).outputs["Fac"]
    reach = b.math("ADD", low_z, b.math("MULTIPLY", b.math("SUBTRACT", spl, 0.5), 0.12))
    low = b.math("MULTIPLY", b.maprange(b.math("SUBTRACT", reach, oc.outputs["Z"]), -0.01, 0.03), b.maprange(gfac, 0.3, 0.5), clamp=True)
    mud = b.math("MULTIPLY", b.math("MAXIMUM", b.math("MULTIPLY", crev, 0.9), low), amount, clamp=True)
    rimm = b.math("MULTIPLY", b.math("MULTIPLY", mud, b.math("SUBTRACT", 1.0, mud)), 4.0, clamp=True)   # where it thins: dried rim
    up = D.up_facing(b, 0.55, 0.95)
    dry = b.math("MULTIPLY", b.math("MULTIPLY", up, b.maprange(b.noise(v, 60.0, 4, 0.7).outputs["Fac"], 0.67, 0.73, 0.0, 0.6)), amount, clamp=True)
    c = b.mix(dry, c, MUD_DRY)
    c = b.mix(mud, c, b.mix(b.maprange(gfac, 0.45, 0.7, 0.0, 0.5), MUD, MUD_MID))
    c = b.mix(b.math("MULTIPLY", rimm, 0.55), c, MUD_DRY)
    rough = smix(b, dry, rough, 0.85)
    rough = smix(b, mud, rough, b.maprange(b.noise(v, 40.0, 3).outputs["Fac"], 0.35, 0.65, 0.12, 0.4))   # wet mud glistens, unevenly
    relief = b.math("MULTIPLY", mud, b.maprange(b.noise(v, 70.0, 4, 0.7).outputs["Fac"], 0.3, 0.7, 0.3, 1.0))
    return c, rough, mud, dry, relief


def fract_dist(b, x):
    """0 in the middle between integers, 1 on an integer (a groove line)."""
    f = b.math("FRACT", x)
    return b.math("MULTIPLY", b.math("ABSOLUTE", b.math("SUBTRACT", f, 0.5)), 2.0)


def wave(b, v, scale, dist, direction):
    w = b.n("ShaderNodeTexWave")
    w.wave_type = "BANDS"
    w.bands_direction = direction
    w.inputs["Scale"].default_value = scale
    w.inputs["Distortion"].default_value = dist
    w.inputs["Detail"].default_value = 3.0
    w.inputs["Detail Scale"].default_value = 2.0
    b.l(v, w.inputs["Vector"])
    return w.outputs["Fac"]


# ── materials ──────────────────────────────────────────────────────────────
def m_chitin(name, stria=None, n_stria=8.0, pits=True, film_k=1.0, dark=0.0, grime_amt=1.0, low_z=0.32, cols=None, rings=None, n_rings=0.0, setae=False):
    """Jewel-beetle chitin on hard plates, with relief at three scales, all as
    real bump: LARGE the modelled plates; MEDIUM hammered undulation, wavy
    interrupted striae ('stria' attribute x n_stria lines) with rows of
    punctures along them, sutures; FINE grain and hairline scratches.
    Bright polished bevels on plate borders ('edge'), worn bronze chips,
    cavity darkening, mire grime, varied roughness, and the structural film
    only on clean plate."""
    b = G.NB(name)
    v = b.coords(1.0)
    edge = b.attr("edge")
    near = b.maprange(edge, 0.002, 0.02, 1.0, 0.0)
    bevel = b.maprange(edge, 0.0012, 0.0065, 1.0, 0.0)                    # the bevel itself: a bright line
    field = jewel_field(b)
    base = jewel_col(b, field, cols)
    # cavities are a darker shade of the LOCAL hue (a complementary deep colour
    # would grey them out), with a little of the palette's deep colour
    DEEP = b.mix(0.3, b.mix(1.0, base, (0.16, 0.16, 0.16), "MULTIPLY"), CH_DARK)
    LIGHT = b.mix(0.25, b.mix(1.0, base, (1.75, 1.75, 1.75), "MULTIPLY"), BEVEL)   # highlights: a lighter shade of the local hue
    base = b.mix(0.06 + 0.3 * dark, base, DEEP)
    und = b.noise(v, 11.0, 3, 0.5, 0.3).outputs["Fac"]                    # hammered undulation
    base = b.mix(b.maprange(und, 0.3, 0.7, 0.0, 0.18), base, DEEP)
    madk = knob(b, "MADLINES", 0.0)                                        # mad: sutures and striae glow
    groove = b.math("MULTIPLY", 0.0, 0.0)
    near_st = groove
    glowline = groove
    if stria:
        sa = b.attr(stria)
        warp = b.noise(v, 3.5, 2, 0.5).outputs["Fac"]
        dd = fract_dist(b, b.math("ADD", b.math("MULTIPLY", sa, n_stria), b.math("MULTIPLY", b.math("SUBTRACT", warp, 0.5), 0.7)))
        groove = b.maprange(dd, 0.87, 0.97)
        groove = b.math("MULTIPLY", groove, b.maprange(b.noise(v, 13.0, 2).outputs["Fac"], 0.36, 0.52), clamp=True)   # interrupted
        near_st = b.maprange(dd, 0.45, 0.85)
        glowline = b.math("MULTIPLY", b.maprange(dd, 0.8, 0.97), b.maprange(b.noise(v, 13.0, 2).outputs["Fac"], 0.3, 0.5), clamp=True)
        base = b.mix(b.math("MULTIPLY", groove, 0.3), base, DEEP)
    ring = b.math("MULTIPLY", 0.0, 0.0)
    band = ring
    if rings:
        # annulations: thin grooves ringing the segment, a paler band after each
        ra = b.attr(rings)
        rw = b.math("ADD", b.math("MULTIPLY", ra, n_rings), b.math("MULTIPLY", b.math("SUBTRACT", b.noise(v, 4.0, 2).outputs["Fac"], 0.5), 0.25))
        rd = fract_dist(b, rw)
        ring = b.maprange(rd, 0.84, 0.97)
        band = b.math("MULTIPLY", b.maprange(b.math("FRACT", rw), 0.05, 0.3, 1.0, 0.0), b.maprange(b.math("FRACT", rw), 0.0, 0.05), clamp=True)
        base = b.mix(b.math("MULTIPLY", band, 0.4), base, LIGHT)
        base = b.mix(b.math("MULTIPLY", ring, 0.55), base, DEEP)
        groove = b.math("MAXIMUM", groove, ring)
    seta = b.math("MULTIPLY", 0.0, 0.0)
    if setae:
        # short bristles / tubercles: raised pale points
        vs = b.voronoi(v, 120.0, "F1", 1.0)
        seta = b.math("MULTIPLY", b.maprange(vs.outputs["Distance"], 0.16, 0.05), b.maprange(b.noise(v, 9.0, 2).outputs["Fac"], 0.4, 0.6), clamp=True)
        base = b.mix(b.math("MULTIPLY", seta, 0.6), base, LIGHT)
    pit = b.math("MULTIPLY", 0.0, 0.0)
    if pits:
        vp = b.voronoi(v, 70.0, "F1", 1.0)
        pit = b.maprange(vp.outputs["Distance"], 0.3, 0.1)
        bias = b.math("ADD", 0.25, b.math("MULTIPLY", near_st, 0.75)) if stria else 0.7
        pit = b.math("MULTIPLY", pit, bias, clamp=True)
        pit = b.math("MULTIPLY", pit, b.maprange(b.noise(v, 6.0, 2).outputs["Fac"], 0.3, 0.55, 0.35, 1.0), clamp=True)
        base = b.mix(b.math("MULTIPLY", pit, 0.8), base, DEEP)
    sut = b.attr("sut")
    base = b.mix(b.math("MULTIPLY", sut, 0.85), base, DEEP)
    # worn edges: noisy bronze chips on the borders, hairline scratches
    cn = b.noise(v, 55.0, 4, 0.6)
    chips = b.math("MULTIPLY", near, b.maprange(cn.outputs["Fac"], 0.5, 0.6), clamp=True)
    sc1 = b.maprange(wave(b, v, 22.0, 9.0, "X"), 0.94, 0.995)
    sc2 = b.maprange(wave(b, v, 17.0, 11.0, "Z"), 0.95, 0.995)
    scr = b.math("MULTIPLY", b.math("MAXIMUM", sc1, sc2), b.maprange(b.noise(v, 5.0, 2).outputs["Fac"], 0.5, 0.62), clamp=True)
    base = b.mix(b.math("MULTIPLY", bevel, 0.6), base, LIGHT)                # bright bevel in its own hue
    base = b.mix(b.math("MULTIPLY", scr, 0.45), base, LIGHT)
    base = b.mix(chips, base, b.mix(0.35, WORN, COPPER))
    cav = D.cavity(b, 0.03)
    rn = b.noise(v, 20.0, 3)
    rough = b.maprange(rn.outputs["Fac"], 0.3, 0.7, 0.08, 0.42)                      # polished .. satin
    rough = smix(b, chips, rough, 0.6)
    rough = smix(b, pit, rough, 0.6)
    rough = smix(b, scr, rough, 0.5)
    rough = smix(b, bevel, rough, 0.1)
    c, rough, mud, dry, mrel = grime(b, base, rough, v, cav, low_z, grime_amt)
    ao = b.n("ShaderNodeAmbientOcclusion", Distance=0.035)               # cavities go a deep shade of their own colour
    b.l(c, ao.inputs["Color"])
    c = b.mix(b.maprange(ao.outputs["AO"], 0.5, 1.0, 0.1, 1.0), b.mix(1.0, c, (0.14, 0.14, 0.14), "MULTIPLY"), c)
    if os.environ.get("DBG") == "mud":
        c = b.mix(mud, (0, 0, 0.2), (1, 0.5, 0))
        c = b.mix(dry, c, (1, 1, 1))
    b.set("Base Color", c)
    b.set("Roughness", rough)
    clean = b.math("MULTIPLY", b.math("MULTIPLY", b.math("SUBTRACT", 1.0, chips), b.math("SUBTRACT", 1.0, b.math("MAXIMUM", mud, dry))),
                   b.math("SUBTRACT", 1.0, b.math("MULTIPLY", pit, 0.8)), clamp=True)
    b.set("Metallic", b.math("MULTIPLY", clean, 0.45))      # structural colour tints the highlights
    t = b.maprange(field, -0.1, 1.6, 260, 640)
    b.set("Thin Film Thickness", b.math("MULTIPLY", b.math("MULTIPLY", t, clean), film_k))
    b.set("Thin Film IOR", float(os.environ.get("FILM_IOR", "1.13")))   # a weak film: hue shift without washing the jewel colour out
    b.set("Specular IOR Level", 0.38)
    wet = b.maprange(b.noise(v, 5.0, 3).outputs["Fac"], 0.55, 0.65, 0.0, 0.3)
    b.set("Coat Weight", b.math("MAXIMUM", b.math("MAXIMUM", wet, b.math("MULTIPLY", mud, 0.7)), b.math("MULTIPLY", bevel, 0.4)))
    b.set("Coat Roughness", 0.05)
    # medium relief
    hm = b.math("ADD", b.math("MULTIPLY", groove, -0.3), b.math("MULTIPLY", pit, -0.55))
    hm = b.math("ADD", hm, b.math("MULTIPLY", und, 0.12))
    hm = b.math("ADD", hm, b.math("MULTIPLY", sut, -0.7))
    hm = b.math("ADD", hm, b.math("MULTIPLY", chips, -0.4))
    hm = b.math("ADD", hm, b.math("MULTIPLY", mrel, 0.45))
    hm = b.math("ADD", hm, b.math("MULTIPLY", ring, -0.6))
    hm = b.math("ADD", hm, b.math("MULTIPLY", seta, 0.5))
    # the medium relief is TRUE displacement (adaptive dicing, see dice()):
    # groove walls, pit rims and mud crusts are geometry that rakes the light
    disp = b.n("ShaderNodeDisplacement")
    disp.inputs["Midlevel"].default_value = 0.0
    disp.inputs["Scale"].default_value = DISP
    b.l(hm, disp.inputs["Height"])
    b.l(disp.outputs["Displacement"], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"
    # fine relief (grain, scratches) stays bump
    hf = b.math("ADD", b.math("MULTIPLY", b.noise(v, 150.0, 3).outputs["Fac"], 0.5), b.math("MULTIPLY", scr, -0.6))
    b.set("Normal", b.bump(hf, 0.2, 0.0012))
    # mad: a bioluminescent pink seeps along the sutures and striae (glowmad sheet)
    # (wide: the plate seams, the sutures and a band around every stria)
    widesut = b.maprange(sut, 0.03, 0.45)
    seam = b.maprange(edge, 0.0, 0.009, 1.0, 0.0)
    # strengths kept under clipping so the glow stays pink and the plates stay readable
    lines = b.math("ADD", b.math("ADD", b.math("MULTIPLY", widesut, 1.5), b.math("MULTIPLY", glowline, 0.85)), b.math("MULTIPLY", seam, 1.3))
    b.emit(b.mix(b.math("MULTIPLY", widesut, 0.6), PINK, PINK_HOT), b.math("MULTIPLY", madk, lines))
    return b.done()


def m_membrane():
    """Wet intersegmental membrane: dark plum, very glossy, oil-slick film,
    with a row of pink photophores ('spot')."""
    b = G.NB("Membrane")
    v = b.coords(1.0)
    glow = knob(b, "GLOW", 1.0)
    n = b.noise(v, 14.0, 4)
    c = b.mix(b.math("MULTIPLY", n.outputs["Fac"], 0.8), MEMB, MEMB2)
    fold = b.n("ShaderNodeTexWave")
    fold.inputs["Scale"].default_value = 60.0
    fold.inputs["Distortion"].default_value = 3.0
    b.l(v, fold.inputs["Vector"])
    cav = D.cavity(b, 0.025)
    c, rough, mud, dry, _ = grime(b, c, 0.12, v, cav, 0.2, 0.7)
    spot = b.attr("spot")
    c = b.mix(spot, c, (0.8, 0.3, 0.55))
    b.set("Base Color", c)
    b.set("Roughness", rough)
    t = b.maprange(b.noise(v, 2.2, 3, 0.5, 1.2).outputs["Fac"], 0.25, 0.75, 180, 820)
    b.set("Thin Film Thickness", b.math("MULTIPLY", t, b.math("SUBTRACT", 1.0, mud)))
    b.set("Thin Film IOR", 1.4)
    b.set("Coat Weight", 0.8)
    b.set("Coat Roughness", 0.04)
    b.set("Normal", b.bump(fold.outputs["Fac"], 0.15, 0.003))
    b.emit(PINK, b.math("MULTIPLY", b.math("POWER", spot, 1.5), b.math("MULTIPLY", glow, 4.0)))
    return b.done()


def m_lantern():
    """The bladder: translucent pink membrane with darker veins, an oil-slick
    film, subsurface glow; the photophore inside shows through."""
    b = G.NB("Lantern")
    v = b.coords(7.0)
    glow = knob(b, "GLOW", 1.0)
    dead = knob(b, "DEAD", 0.0)
    vn = b.voronoi(b.noise(v, 1.4, 2, 0.5, 1.2).outputs["Color"], 2.4, "DISTANCE_TO_EDGE")
    veins = b.maprange(vn.outputs["Distance"], 0.05, 0.0)
    vn2 = b.voronoi(b.noise(v, 3.0, 2, 0.5, 1.0).outputs["Color"], 6.0, "DISTANCE_TO_EDGE")
    veins = b.math("MAXIMUM", veins, b.math("MULTIPLY", b.maprange(vn2.outputs["Distance"], 0.035, 0.0), 0.6))
    mott = b.noise(v, 2.0, 4, 0.5)
    base = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#b2306e")), (0.7, G.hexc("#e878aa"))])
    alive = b.mix(veins, base, G.hexc("#4a0c2a"))
    b.set("Base Color", b.mix(dead, alive, G.hexc("#4a3a3e")))
    b.set("Subsurface Weight", 0.25)
    b.set("Subsurface Radius", (0.6, 0.15, 0.35))
    b.set("Subsurface Scale", 0.03)
    b.set("Transmission Weight", b.math("MULTIPLY", b.math("SUBTRACT", 1.0, veins), b.math("SUBTRACT", 0.8, b.math("MULTIPLY", dead, 0.8))))
    b.set("Roughness", 0.18)
    b.set("Coat Weight", 1.0)
    b.set("Coat Roughness", 0.04)
    b.set("Thin Film Thickness", b.maprange(b.noise(v, 0.8, 2).outputs["Fac"], 0.3, 0.7, 300, 700))
    b.set("Thin Film IOR", 1.38)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    core = b.maprange(lw.outputs["Facing"], 0.0, 0.85, 1.0, 0.3)
    strength = b.math("MULTIPLY", b.math("MULTIPLY", core, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", veins, 0.75))), glow)
    hot = knob(b, "HOT", 0.0)
    b.emit(b.mix(hot, PINK, PINK_HOT), b.math("MULTIPLY", strength, 0.7))
    b.set("Normal", b.bump(veins, 0.3, 0.004))
    return b.done()


def m_core():
    b = G.NB("Photophore")
    glow = knob(b, "GLOW", 1.0)
    v = b.coords(30.0)
    n = b.noise(v, 1.0, 3)
    b.set("Base Color", PINK_HOT)
    b.set("Roughness", 0.3)
    b.emit(b.mix(n.outputs["Fac"], PINK, PINK_HOT), b.math("MULTIPLY", glow, 9.0))
    return b.done()


def m_bone():
    """Mandibles, spines, claws: dark lacquered chitin to amber-ivory tips."""
    b = G.NB("Mandible")
    tip = b.attr("tip")
    v = b.coords(1.0)
    m = PP["mand"]
    c = b.ramp(tip, [(0.0, m[0]), (0.4, m[1]), (0.78, m[2]), (1.0, m[3])])
    sn = b.noise(v, 90.0, 3)
    c = b.mix(b.math("MULTIPLY", sn.outputs["Fac"], 0.25), c, CH_DARK)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(tip, 0.0, 1.0, 0.18, 0.32))
    b.set("Coat Weight", 0.6)
    b.set("Coat Roughness", 0.08)
    b.set("Thin Film Thickness", b.maprange(tip, 0.0, 0.6, 380, 0))
    b.set("Thin Film IOR", 1.5)
    return b.done()


def m_eye():
    b = G.NB("Eye")
    v = b.coords(1.0)
    vor = b.voronoi(v, 260.0, "DISTANCE_TO_EDGE")
    fac = b.maprange(vor.outputs["Distance"], 0.0, 0.12)
    b.set("Base Color", b.mix(fac, PP["eye"][0], PP["eye"][1]))
    b.set("Roughness", 0.1)
    b.set("Coat Weight", 1.0)
    b.set("Thin Film Thickness", 520)
    b.set("Thin Film IOR", 1.45)
    b.set("Normal", b.bump(fac, 0.25, 0.002))
    return b.done()


M_PLATE = m_chitin("Plates", stria="su", n_stria=11.0)
M_HEAD = m_chitin("Head", stria="su", n_stria=7.0, film_k=0.8)
M_LEG = m_chitin("Legs", stria="ang", n_stria=8.0, pits=True, film_k=0.7, grime_amt=1.0, low_z=0.2,
                 cols=PP["leg"], rings="lt", n_rings=9.0, setae=True)
M_CAGE = m_chitin("LanternCage", stria="ang", n_stria=6.0, pits=False, film_k=1.0, grime_amt=0.5, low_z=0.3, cols=PP["leg"])
M_MEMB, M_LANT, M_CORE, M_BONE, M_EYE = m_membrane(), m_lantern(), m_core(), m_bone(), m_eye()

# ── model ──────────────────────────────────────────────────────────────────
root = bpy.data.objects.new("Skitterer", None)
G.link(root, creature=False)
body = bpy.data.objects.new("Body", None)
G.link(body, creature=False)
body.parent = root


def empty(name, parent, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    G.link(e, creature=False)
    e.parent = parent
    e.location = loc
    return e


# abdomen: an egg under five roof-tile tergites
AB_C = Vector((0.0, -0.10, 0.215))
AB_R = Vector((0.265, 0.27, 0.15))
abd = empty("Abdomen", body, AB_C)


def ab_point(t, phi, m=1.0):
    """t: 0 front .. 1 rear; phi: around the long axis, 0 = top."""
    x = 1 - 2 * t
    s = max(0.0, 1 - x * x) ** 0.5
    s *= 0.92 + 0.08 * G.smoothstep(0.0, 0.6, t)
    s = max(s, 0.42) if t < 0.5 else s
    px = AB_R.x * s * math.sin(phi) * m
    pz = AB_R.z * s * math.cos(phi) * m
    if pz < 0:
        pz *= 0.6
    return Vector((px, AB_R.y * x, pz))


G.obj("AbdomenMembrane", G.grid_mesh("abdcore", 64, 36, lambda u, v: (ab_point(min(0.995, 0.01 + v), 2 * math.pi * u, 0.955),
                                                                      {"spot": 0.0}), wrap_u=True, cap0=True, cap1=True), M_MEMB, abd)

BANDS = [(1 - math.cos(math.pi * q)) / 2 for q in (0.0, 0.22, 0.4, 0.56, 0.71, 0.86, 0.97)]
PHI = math.radians(112)


def band_fn(k):
    t0, t1 = BANDS[k], BANDS[k + 1]
    tuck = 0.045 if k > 0 else 0.0

    def fn(u, v):
        phi = (2 * u - 1) * PHI * (1 - 0.05 * k / 5)
        t = t0 - tuck + v * (t1 - t0 + tuck - 0.014 - 0.008 * max(0.0, math.cos(phi)))
        m = 1.0 + 0.10 * v ** 0.8 - 0.022 * G.smoothstep(0.86, 1.0, v) + 0.004 * k
        # medial carina and two sub-lateral grooves on every tergite
        a = abs(phi)
        m += 0.018 * math.exp(-(a / 0.09) ** 2)
        m -= 0.012 * math.exp(-((a - 0.62) / 0.07) ** 2)
        # lateral flange: the plate margin flares a little at the flank
        m += 0.03 * G.smoothstep(0.75, 1.0, a / PHI)
        if k == len(BANDS) - 2:
            m += 0.016 * v * abs(math.sin(phi * 4.0))
        p = ab_point(t, phi, m)
        sut = math.exp(-((a - 0.62) / 0.035) ** 2) * 0.7 + math.exp(-(a / 0.025) ** 2) * 0.0
        p += Vector((0, 0, 0.0015 * G.fbm(p * 40, 2)))
        return p, {"sut": sut, "su": phi / PHI}
    return fn


TERG = []
for k in range(len(BANDS) - 1):
    TERG.append(dice(D.shell(G, "Tergite%d" % (k + 1), 96, 28, band_fn(k), M_PLATE, abd, thick=0.012, bevel=0.004)))

# lateral spines at each tergite's rear corner, and photophores on the pleura
for k in range(1, len(BANDS) - 2):
    tm = BANDS[k + 1] - 0.03
    for s in (-1, 1):
        phi = s * PHI * (1 - 0.05 * k / 5) * 0.985
        base = ab_point(tm, phi, 1.10)
        d = Vector((s * 1.0, -0.55, -0.25)).normalized()
        ln = 0.06 + 0.012 * k
        pts = [base + d * ln * i / 6 + Vector((0, -0.012 * (i / 6) ** 2, 0)) for i in range(7)]
        G.obj("Spine", G.sweep("spine", pts, lambda t: 0.017 * (1 - t) + 0.002, sides=8,
                               attr_fn=lambda t, a: {"tip": G.smoothstep(0.2, 1.0, t)}, tip=0.012), M_BONE, abd)
for k in range(5):
    tm = 0.5 * (BANDS[k] + BANDS[k + 1])
    for s in (-1, 1):
        p = ab_point(tm, s * math.radians(128), 0.97)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.013, segments=12, ring_count=8, location=p)
        e = bpy.context.active_object
        e.name = "Photophore_dot"
        e.data.materials.append(M_MEMB)
        a = e.data.attributes.new("spot", "FLOAT", "POINT")
        a.data.foreach_set("value", [1.0] * len(e.data.vertices))
        e.parent = abd
        G.CREATURE.append(e)

# thorax core (membrane) and the pronotum + scutellum shields
TH_C = Vector((0.0, 0.22, 0.18))
G.obj("Thorax", G.grid_mesh("thorax", 40, 20, lambda u, v: (
    TH_C + Vector((0.15 * math.sin(math.pi * v) * math.cos(2 * math.pi * u), 0.17 * math.cos(math.pi * v),
                   0.08 * math.sin(math.pi * v) * math.sin(2 * math.pi * u))), {"spot": 0.0}), cap0=True, cap1=True), M_MEMB, body)


def pronotum_fn(u, v):
    """u across (0..1), v front (0) to rear (1). A dome with flared lateral
    margins, a medial line, two basal foveae and a bisinuate rear edge."""
    uu = 2 * u - 1
    y = 0.37 - 0.27 * v
    w = 0.12 + 0.12 * v ** 0.6
    w *= 1 - 0.18 * (1 - G.smoothstep(0.0, 0.3, v)) ** 2
    x = uu * w
    au = abs(uu)
    dome = max(0.0, 1 - au * au) ** 0.75
    z = 0.21 + 0.11 * dome * (0.8 + 0.2 * math.sin(math.pi * v))
    z += 0.02 * G.smoothstep(0.82, 1.0, au)                      # flared, upturned margin
    z -= 0.010 * math.exp(-(uu / 0.05) ** 2)                      # medial groove
    z -= 0.012 * math.exp(-(((au - 0.45) / 0.09) ** 2 + ((v - 0.78) / 0.1) ** 2))   # basal foveae
    y -= 0.03 * math.sin(math.pi * au) * G.smoothstep(0.85, 1.0, v)                 # bisinuate rear lobe
    z += 0.0015 * G.fbm(Vector((x * 50, y * 50, 0)), 2)
    sut = math.exp(-(uu / 0.03) ** 2) * 0.8
    return Vector((x, y, z)), {"sut": sut, "su": uu}


PRONOTUM = dice(D.shell(G, "Pronotum", 56, 30, pronotum_fn, M_PLATE, body, thick=0.014, bevel=0.005))


def scutellum_fn(u, v):
    uu = 2 * u - 1
    y = 0.105 - 0.08 * v
    w = 0.05 * (1 - v) + 0.006
    x = uu * w
    z = 0.335 - 0.04 * v + 0.012 * max(0.0, 1 - uu * uu)
    return Vector((x, y, z)), {"sut": 0.0, "su": uu}


SCUT = dice(D.shell(G, "Scutellum", 16, 12, scutellum_fn, M_PLATE, body, thick=0.01, bevel=0.003))


# head: a low capsule under the pronotum front, frons with a keel
def head_fn(u, v):
    uu = 2 * u - 1
    y = 0.47 - 0.14 * v
    w = 0.085 + 0.025 * v
    x = uu * w
    z = 0.16 + 0.07 * max(0.0, 1 - uu * uu) ** 0.6 * (0.75 + 0.25 * v) - 0.015 * (1 - G.smoothstep(0.0, 0.25, v))
    z += 0.006 * math.exp(-(uu / 0.12) ** 2)
    return Vector((x, y, z)), {"sut": 0.6 * math.exp(-(uu / 0.04) ** 2) * G.smoothstep(0.3, 0.9, v), "su": uu}


HEAD = dice(D.shell(G, "Head", 28, 16, head_fn, M_HEAD, body, thick=0.05, bevel=0.005))
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=20, ring_count=12, location=(s * 0.095, 0.40, 0.19))
    e = bpy.context.active_object
    e.name = "Eye"
    e.scale = (0.03, 0.045, 0.035)
    e.rotation_euler = (0, s * 0.3, s * 0.25)
    e.data.materials.append(M_EYE)
    for p in e.data.polygons:
        p.use_smooth = True
    e.parent = body
    G.CREATURE.append(e)

mands, ants = [], []
for s in (-1, 1):
    mands.append((s, G.obj("Mandible", G.sweep("m", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.02), M_BONE, body)))
    ants.append((s, G.obj("Antenna", G.sweep("a", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.01), M_LEG, body)))

# ── the lantern ────────────────────────────────────────────────────────────
lant = empty("Lantern", body, (0.0, -0.36, 0.25))      # the stalk's root on the last tergite
STALK_END = Vector((0.0, -0.14, 0.10))                  # in lantern space
BULB_C = Vector((0.0, -0.29, 0.17))
BULB_R = (0.158, 0.19, 0.152)                           # x, along, z


def bulb_axis():
    return (BULB_C - STALK_END).normalized()


def bulb_frame():
    ax = bulb_axis()
    side = Vector((1, 0, 0))
    up = ax.cross(side).normalized()
    if up.z < 0:
        up = -up
    return ax, side, up


def bulb_point(u, v, m=1.0, lobes=True):
    """v 0 (stalk end) .. 1 (tip); u around. Pear-ish, six soft lobes."""
    ax, side, up = bulb_frame()
    a = 2 * math.pi * u
    th = math.pi * v
    r = math.sin(th) * (0.92 + 0.12 * math.sin(th) * (v > 0.5))
    if lobes:
        r *= 1 + 0.035 * math.cos(6 * a) * math.sin(th)
    along = -math.cos(th) * BULB_R[1]
    p = BULB_C + ax * along + side * (math.cos(a) * BULB_R[0] * r * m) + up * (math.sin(a) * BULB_R[2] * r * m)
    return p


stalk_pts = G.bezier(Vector((0, 0.02, -0.01)), Vector((0, -0.05, 0.02)), Vector((0, -0.11, 0.08)), STALK_END, 14)


def stalk_r(t):
    r = 0.05 - 0.012 * t
    for j in (0.33, 0.66):
        r *= 1 - 0.28 * math.exp(-((t - j) / 0.035) ** 2)
        r *= 1 + 0.1 * math.exp(-((t - j - 0.06) / 0.04) ** 2)
    return r


dice(G.obj("LanternStalk", G.sweep("stalk", stalk_pts, stalk_r, sides=16,
                              attr_fn=lambda t, a: {"sut": max(math.exp(-((t - j) / 0.025) ** 2) for j in (0.33, 0.66)), "edge": 0.05, "ang": a / (2 * math.pi)}),
      M_CAGE, lant))
bladder = G.obj("LanternBladder", G.grid_mesh("bladder", 48, 28, lambda u, v: (bulb_point(u, v), {}), cap0=True, cap1=True), M_LANT, lant, subsurf=1)
core = G.obj("LanternPhotophore", G.grid_mesh("core", 24, 14, lambda u, v: (
    BULB_C + (bulb_point(u, v, 0.42, False) - BULB_C) * 1.0 + Vector((0, 0, 0.0)) * 0 +
    (bulb_point(u, v, 0.42, False) - BULB_C) * 0.18 * math.cos(5 * 2 * math.pi * u) * math.sin(math.pi * v), {}),
    cap0=True, cap1=True), M_CORE, lant, subsurf=1)
# filament: the photophore hangs on a stalk running in from the collar
G.obj("LanternFilament", G.sweep("fil", [STALK_END.lerp(BULB_C, k / 6) for k in range(7)], lambda t: 0.012 * (1 - 0.4 * t), sides=8), M_CORE, lant)
# collar ring and the chitin cage: six ribs from the collar to the tip cap
ax, side, up = bulb_frame()
collar_c = STALK_END + ax * 0.005
dice(G.obj("LanternCollar", G.sweep("collar", [collar_c + ax * (0.03 * k / 4) for k in range(5)],
                               lambda t: 0.062 + 0.02 * t, sides=24, attr_fn=lambda t, a: {"sut": 0.0, "edge": 0.003 + 0.02 * t, "ang": a / (2 * math.pi)}),
      M_CAGE, lant))
RIBS = []
for i in range(6):
    u = (i + 0.5) / 6

    def rib_r(t):
        return 0.013 * (1.0 - 0.35 * math.sin(math.pi * t)) + 0.003
    pts = [bulb_point(u, 0.12 + 0.86 * k / 18, 1.06, False) for k in range(19)]
    RIBS.append(dice(G.obj("LanternRib", G.sweep("rib", pts, rib_r, sides=8,
                                            attr_fn=lambda t, a: {"edge": 0.004 + 0.01 * math.sin(math.pi * t), "sut": 0.0, "ang": a / (2 * math.pi)}), M_CAGE, lant)))
tipc = bulb_point(0.0, 1.0)
dice(G.obj("LanternTipCap", G.sweep("cap", [tipc - ax * 0.02 + ax * (0.05 * k / 6) for k in range(7)],
                               lambda t: 0.035 * (1 - t) ** 0.7 + 0.004, sides=16, attr_fn=lambda t, a: {"edge": 0.004, "sut": 0.0, "ang": a / (2 * math.pi)}, tip=0.015),
      M_CAGE, lant))

# ── legs ───────────────────────────────────────────────────────────────────
LEGS = []
for s in (-1, 1):
    for i, (hy, fy, fx) in enumerate(((0.27, 0.38, 0.37), (0.15, 0.10, 0.44), (0.03, -0.22, 0.41))):
        LEGS.append({"s": s, "i": i, "hip": Vector((s * 0.12, hy, 0.15)), "rest": Vector((s * fx, fy, 0.0)),
                     "phase": 0.0 if (i % 2 == 0) == (s > 0) else 0.5, "obj": None})


def join(meshes, name):
    import bmesh
    bm = bmesh.new()
    attrs = {}
    names = set()
    for me in meshes:
        names |= set(a.name for a in me.attributes if a.domain == "POINT" and a.data_type == "FLOAT" and not a.name.startswith("."))
    for me in meshes:
        n0 = len(bm.verts)
        tmp = bmesh.new()
        tmp.from_mesh(me)
        for nm in names:
            a = me.attributes.get(nm)
            vals = [0.0] * len(me.vertices)
            if a is not None:
                a.data.foreach_get("value", vals)
            attrs.setdefault(nm, []).extend(vals)
        tmp.to_mesh(me)
        tmp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    G.set_attrs(out, attrs)
    G.smooth(out)
    return out


def build_leg(L, foot, lift=0.0, curl=0.0):
    """Coxa, femur, tibia, tarsus: tapered segments with pinched joint gaps and
    a knob after each joint; a row of spines under the femur and tibia; a
    hooked claw. Rebuilt per frame."""
    hip = body.matrix_basis @ L["hip"]
    d = foot - hip
    flat = Vector((d.x, d.y, 0))
    out = flat.normalized() if flat.length > 1e-4 else Vector((L["s"], 0, 0))
    reach = flat.length
    cox = hip + out * 0.05 - Vector((0, 0, 0.01))
    knee = hip + out * (0.42 * reach) + Vector((0, 0, 0.17 + lift - 0.06 * curl))
    ankle = hip + out * (0.84 * reach) + Vector((0, 0, 0.06 + 0.5 * lift))
    if curl > 0:
        foot = hip.lerp(foot, 1 - 0.7 * curl) + Vector((0, 0, 0.14 * curl))
        ankle = hip.lerp(ankle, 1 - 0.45 * curl) + Vector((0, 0, 0.1 * curl))
        knee = hip.lerp(knee, 1 - 0.2 * curl) + Vector((0, 0, 0.06 * curl))
    pts = (G.bezier(hip, hip.lerp(cox, 0.5), cox, cox, 4)[:-1]
           + G.bezier(cox, cox.lerp(knee, 0.4) + Vector((0, 0, 0.035)), knee - out * 0.02, knee, 10)[:-1]
           + G.bezier(knee, knee + out * 0.05, ankle + Vector((0, 0, 0.03)), ankle, 10)[:-1]
           + G.bezier(ankle, ankle.lerp(foot, 0.45), foot + Vector((0, 0, 0.02)), foot, 8))
    lens = [0.0]
    for a, b in zip(pts, pts[1:]):
        lens.append(lens[-1] + (b - a).length)
    Lt = lens[-1]

    def tat(p):
        best = min(range(len(pts)), key=lambda i: (pts[i] - p).length)
        return lens[best] / Lt
    joints = (tat(cox), tat(knee), tat(ankle))

    def rad(t):
        r = 0.026 * (1 - 0.62 * t) + 0.004
        if joints[0] < t < joints[1]:
            r *= 1 + 0.22 * math.sin(math.pi * (t - joints[0]) / (joints[1] - joints[0]))   # the femur swells
        for j in joints:
            dt = t - j
            r *= 1 - 0.5 * math.exp(-(dt / 0.011) ** 2)
            r *= 1 + 0.16 * math.exp(-((dt - 0.03) / 0.016) ** 2)
        return r

    def attr(t, a):
        jn = max(math.exp(-((t - j) / 0.012) ** 2) for j in joints)
        endz = max(G.smoothstep(0.045, 0.0, abs(t - j - 0.03)) for j in joints)
        return {"sut": jn, "edge": 0.004 + 0.03 * (1 - endz), "tip": 0.0, "ang": a / (2 * math.pi), "lt": t}

    # compressed, ridged section (a dorsal carina, four keels), not a round tube
    sec = lambda t, a: 1.0 - 0.16 * abs(math.sin(a)) + 0.05 * math.cos(4 * a) + 0.06 * math.exp(-(((a + math.pi) % (2 * math.pi) - math.pi) / 0.35) ** 2)
    parts = [G.sweep("leg", pts, rad, sides=18, section=sec, attr_fn=attr, tip=0.02)]
    # spines along the underside of femur and tibia
    fr = G.frames_along(pts)
    for (ja, jb, n_sp, ln) in ((joints[0], joints[1], 3, 0.032), (joints[1], joints[2], 4, 0.026)):
        for k in range(n_sp):
            tt = ja + (jb - ja) * (0.25 + 0.6 * k / max(1, n_sp - 1))
            i = min(range(len(pts)), key=lambda q: abs(lens[q] / Lt - tt))
            tg = fr[i][0]
            down = (Vector((0, 0, -1)) - tg * tg.z).normalized()
            dirv = (down * 0.8 - tg * 0.6 + out * 0.25).normalized()
            b0 = pts[i] + down * rad(tt) * 0.7
            sp = [b0 + dirv * ln * q / 5 for q in range(6)]
            parts.append(G.sweep("sp", sp, lambda t: 0.0075 * (1 - t) + 0.0012, sides=6,
                                 attr_fn=lambda t, a: {"tip": 0.6 + 0.4 * t, "sut": 0.0, "edge": 0.004}, tip=0.006))
    # claw
    tg = fr[-1][0]
    c0 = pts[-1]
    claw = G.bezier(c0, c0 + tg * 0.02, c0 + tg * 0.03 + Vector((0, 0, -0.01)), c0 + tg * 0.026 + Vector((0, 0, -0.025)), 6)
    parts.append(G.sweep("claw", claw, lambda t: 0.006 * (1 - t) + 0.0012, sides=6, attr_fn=lambda t, a: {"tip": 0.7 + 0.3 * t, "sut": 0.0, "edge": 0.004}, tip=0.005))
    me = join(parts, "leg")
    # spines and claw use the mandible material (slot 1)
    me.materials.append(M_LEG)
    me.materials.append(M_BONE)
    tipa = me.attributes.get("tip")
    vals = [0.0] * len(me.vertices)
    tipa.data.foreach_get("value", vals)
    for p in me.polygons:
        p.material_index = 1 if min(vals[vi] for vi in p.vertices) > 0.5 else 0
    if L["obj"] is None:
        L["obj"] = dice(G.obj("Leg", me, None, root))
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
    """Mandibles: flattened sickles, serrated inner edge, amber-ivory tips.
    Antennae: serrate, eleven-segmented, swept back."""
    for s, o in mands:
        b0 = Vector((s * 0.045, 0.46, 0.15))
        tip = b0 + Vector((s * (0.035 + 0.07 * open_m), 0.10, -0.03))
        hook = tip + Vector((-s * (0.06 - 0.025 * open_m), 0.035, -0.012))
        pts = G.bezier(b0, b0 + Vector((s * 0.04, 0.05, 0.01)), tip, hook, 14)
        me = G.sweep("mand", pts, lambda tt: (0.022 * (1 - 0.72 * tt) + 0.003) * (1 + 0.2 * max(0.0, math.sin(tt * 44)) * (tt > 0.25)),
                     sides=10, section=lambda tt, a: 1.0 - 0.5 * abs(math.sin(a)),
                     attr_fn=lambda tt, a: {"tip": G.smoothstep(0.35, 1.0, tt)}, tip=0.014)
        replace(o, me, M_BONE)
    for s, o in ants:
        b0 = Vector((s * 0.07, 0.43, 0.21))
        sw = 0.025 * math.sin(2 * math.pi * t + s)
        pts = G.bezier(b0, b0 + Vector((s * 0.06, 0.08, 0.06)), b0 + Vector((s * 0.17 + sw, 0.1, 0.09)), b0 + Vector((s * 0.25 + sw, 0.02, 0.07)), 24)
        me = G.sweep("ant", pts, lambda tt: (0.009 + 0.006 * G.smoothstep(0.2, 0.5, tt)) * (1 - 0.5 * tt) * (0.75 + 0.45 * ((tt * 11) % 1.0)),
                     sides=8, section=lambda tt, a: 1.0 - 0.35 * abs(math.sin(a)),
                     attr_fn=lambda tt, a: {"sut": 0.5 * (((tt * 11) % 1.0) < 0.15), "edge": 0.004, "ang": a / (2 * math.pi)})
        replace(o, me, M_LEG)


def foot_at(L, t):
    ph = (t + L["phase"]) % 1.0
    duty = 0.5
    if ph < duty:
        return L["rest"] + Vector((0, STRIDE * (0.25 - ph / duty * 0.5), 0))
    u = (ph - duty) / (1 - duty)
    return L["rest"] + Vector((0, STRIDE * (-0.25 + G.smoothstep(0, 1, u) * 0.5), 0.11 * math.sin(math.pi * u)))


CUR = {"pass": "color"}
GLOW_PASS = {"color": 0.4, "glow": 0.85, "glowmad": 2.1, "shadow": 0.0}
MAD_KNOBS = {"glowmad": (1.0, 0.9)}       # pass -> MADLINES, HOT (white-hot lantern)


def set_glow(k):
    set_knob("GLOW", GLOW_PASS[CUR["pass"]] * k)


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, 0)
    lant.rotation_euler = (0, 0, 0)
    lant.scale = (1, 1, 1)
    set_knob("DEAD", 0.0)
    if anim == "run":
        t = f / ANIMS["run"]
        body.location = (0, 0, 0.014 * math.cos(4 * math.pi * t))
        body.rotation_euler = (0.015 * math.sin(4 * math.pi * t), 0.035 * math.sin(2 * math.pi * t), 0)
        # the lantern lags the body: a sway and a bob
        lant.rotation_euler = (0.08 * math.sin(4 * math.pi * t - 1.2), 0, 0.10 * math.sin(2 * math.pi * t - 0.9))
        k = 1 + 0.04 * math.sin(2 * math.pi * t)
        lant.scale = (k, k, k)
        set_glow(0.85 + 0.15 * math.sin(2 * math.pi * t))
        pose_mouth(0.15 + 0.1 * math.sin(4 * math.pi * t), t)
        bpy.context.view_layer.update()
        for L in LEGS:
            build_leg(L, foot_at(L, t))
    elif anim == "attack":
        t = (f + 0.5) / ANIMS["attack"]
        rear = G.smoothstep(0, 0.4, t) * (1 - G.smoothstep(0.4, 0.55, t))
        lunge = G.smoothstep(0.4, 0.55, t) * (1 - G.smoothstep(0.62, 1.0, t))
        body.location = (0, 0.12 * lunge - 0.04 * rear, 0.05 * rear - 0.01 * lunge)
        body.rotation_euler = (-0.3 * rear + 0.12 * lunge, 0, 0)
        lant.rotation_euler = (0.25 * rear - 0.15 * lunge, 0, 0)
        k = 1 + 0.06 * rear + 0.1 * lunge
        lant.scale = (k, k, k)
        set_glow(1.0 + 1.2 * math.exp(-((t - 0.5) / 0.15) ** 2))
        pose_mouth(min(1.0, rear * 1.4 + 0.2) * (1 - G.smoothstep(0.5, 0.6, t)) + 0.05, t)
        bpy.context.view_layer.update()
        for L in LEGS:
            ft = L["rest"].copy()
            lift = 0.0
            if L["i"] == 0:
                ft = ft + Vector((0, 0.1 * lunge, 0.12 * rear))
                lift = 0.07 * rear
            build_leg(L, ft, lift)
    else:   # corpse: keeled over on its side, legs folded up toward the belly,
        # the lantern dark and slack on the ground
        a = math.radians(100)
        body.rotation_euler = (0.05, a, 0.1)
        body.location = (0.0, 0, 0.27)
        lant.rotation_euler = (-0.5, 0.0, 0.35)
        lant.scale = (0.9, 0.9, 0.8)
        set_knob("DEAD", 0.85)
        set_glow(0.06)
        pose_mouth(0.7, 0.3)
        bpy.context.view_layer.update()
        belly = (body.matrix_basis.to_3x3() @ Vector((0, 0, -1))).normalized()
        for L in LEGS:
            hip = body.matrix_basis @ L["hip"]
            ft = hip + belly * (0.2 + 0.03 * L["i"]) + Vector((0, 0.13 * (1 - L["i"]), 0.07 if L["s"] < 0 else 0.0))
            ft.z = max(ft.z, 0.015)
            build_leg(L, ft, 0.0, curl=0.12)
    bpy.context.view_layer.update()


root.scale = (SCALE, SCALE, SCALE)
W_T, CY = 3.6, 0.5          # room for the raised lantern facing away and the corpse lying south
CX = 0.0
if os.environ.get("CANVAS"):   # "w,cy,cx": the shadow pass renders on a canvas shifted east (shadows fall east)
    W_T, CY, CX = (float(x) for x in os.environ["CANVAS"].split(","))
G.camera(W_T, W_T, CY, FPX * SS, CX)


def set_pass(ps):
    """color | glow (calm sheet) | glowmad (mad sheet: hotter lantern, the
    sutures and striae lit pink) | shadow"""
    CUR["pass"] = ps
    kind = "glow" if ps.startswith("glow") else ps
    G.set_pass(kind)
    D.apply_pass_lights(kind)
    ml, hot = MAD_KNOBS.get(ps, (0.0, 0.0))
    set_knob("MADLINES", ml)
    set_knob("HOT", hot)


def render(ps, anim, d, f):
    pose(anim, f)
    root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


def write_meta():
    with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
        fh.write("%g %g %g %d %g\n" % (W_T, W_T, CY, FPX * SS, CX))
    json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
    dpf = 0.5 * STRIDE * SCALE / (0.5 * ANIMS["run"])
    json.dump({"stride": STRIDE * SCALE, "scale": SCALE, "distance_per_frame": dpf}, open(os.path.join(OUT, "meta.json"), "w"))


if JOB == "review":
    import review
    review.build(sys.modules[__name__], OUT)
elif JOB == "look":
    write_meta()
    dirs = [int(x) for x in (argv[3] if len(argv) > 3 else "2,6").split(",")]
    anim = argv[4] if len(argv) > 4 else "run"
    for ps in ("color", "glow", "glowmad", "shadow"):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else 32
        for d in dirs:
            render(ps, anim, d, 0 if anim != "attack" else 5)
elif JOB == "preview":
    write_meta()
    for ps in ("color", "glow", "shadow"):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in (0, 2, 6, 10):
            render(ps, "run", d, 0)
        render(ps, "attack", 2, 5)
        render(ps, "corpse", 2, 0)
else:
    write_meta()
    anim = JOB
    dirs = [int(x) for x in argv[3].split(",")] if len(argv) > 3 else range(N_DIR)
    for ps in os.environ.get("PASSES", "color,glow,glowmad,shadow").split(","):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in dirs:
            for f in range(ANIMS[anim]):
                render(ps, anim, d, f)
        print("PASS", ps, anim, flush=True)
print("ALL_DONE")
