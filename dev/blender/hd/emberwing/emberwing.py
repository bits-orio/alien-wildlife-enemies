# Emberwing (Vulcanus flyer), HD detail pass (see ../../DETAIL-METHOD.md):
# a moth of black volcanic glass with wings of molten rock.
#   body   plated glass thorax (collar, split scutum, scutellum, tegulae over
#          the wing roots), roof-tile abdomen of glass tergites with molten
#          seams, a head with faceted compound eyes, feathered sulphur
#          antennae, palps framing the mouth where the magma wells up, legs
#          folded under it in flight
#   wings  four, each an obsidian vein frame (costa, radius, media, cubitus,
#          anal veins, cross-veins) over a molten membrane under a cracked
#          crust; ragged, torn trailing edges that smoulder
#   blender -b -P emberwing.py -- <out_dir> <job> [samples] [extra]
# jobs: look (run f0, a few directions, all passes) | preview | run | attack |
#       death | review (saves the review .blend and renders review images)
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png + canvas.txt, canvas-shadow.txt.
import bpy, bmesh, math, sys, os, json, random
import numpy as np
from mathutils import Vector, Matrix, noise

sys.dont_write_bytecode = True          # never touch the family folder's __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "cinder"))   # ccommon (family helpers, read only)
import ccommon as G
import detail as D

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/emberwing-hd"
JOB = argv[1] if len(argv) > 1 else "look"
SAMPLES = int(argv[2]) if len(argv) > 2 else 160
EXTRA = argv[3] if len(argv) > 3 else ""
FPX, SS = 128, 2          # colour sheet px per tile, raw supersampling
N_DIR = 16
DEATH_DIRS = 8
ANIMS = {"run": 8, "attack": 6, "death": 4}
# Plain 45 deg orthographic projection (DETAIL-METHOD 1): a point z tiles up
# shows 0.707 z up. H is the on-screen elevation the prototypes use
# (selection box, stream origin, light); the model flies H_Z = H * sqrt 2 up.
H = 1.2
H_Z = H * math.sqrt(2)
SCALE = 1.25              # model units -> tiles (same on-screen size as before)
if JOB == "death":
    OUT = os.path.join(OUT, "death")
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
D.vanilla_rig(G)
# crisp: guided denoising so texture is not smeared (HD-SPEC "Crisp")
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.adaptive_threshold = 0.01
sc.render.film_transparent = True
sc.cycles.max_bounces = 8
rng = random.Random(23)

EMBER = (1.0, 0.26, 0.035)
HOT = (1.0, 0.62, 0.16)
WHITE_HOT = (1.0, 0.86, 0.5)
DEEP = (0.45, 0.035, 0.0)
SULPHUR = G.hexc("#c09a1c")
SULPHUR_PALE = G.hexc("#e8cc66")
# Palettes (HD-SPEC "Bright colour, never grey"): every surface carries a
# saturated hue; darkness only in cavities. EW_PALETTE=A|B|C (A recommended).
PALETTES = {
    # A: bronze and oxblood obsidian, terracotta crust, ochre ash
    "A": {"OBS": "#5a1406", "OBS_HI": "#a8380a", "CHIP": "#ffc050", "ASH": "#e8941e", "CRUST_D": "#7a1c04",
          "CRUST_M": "#c0400a", "CRUST_L": "#f07818", "CHAR": "#440c02", "BANK": "#f0a820"},
    # B: temper steel: violet-blue glass, crust plates in heat-tint colours
    # (steel blue, purple, bronze) like a tempered blade
    "B": {"OBS": "#2a1080", "OBS_HI": "#4a20c0", "CHIP": "#a0c4ff", "ASH": "#d09020", "CRUST_D": "#1a40b0",
          "CRUST_M": "#7a20a0", "CRUST_L": "#d08010", "CHAR": "#140a40", "BANK": "#e8b020"},
    # C: green volcanic glass, rust crust, sulphur ash
    "C": {"OBS": "#06402e", "OBS_HI": "#0e7050", "CHIP": "#b0f0c0", "ASH": "#e0c820", "CRUST_D": "#741e06",
          "CRUST_M": "#a8400c", "CRUST_L": "#d07a1a", "CHAR": "#3a0e02", "BANK": "#e8d030"},
}
PALETTE = os.environ.get("EW_PALETTE", "A")
_P = {k: G.hexc(v) for k, v in PALETTES[PALETTE].items()}
ASH, OBS, OBS_HI, CHIP = _P["ASH"], _P["OBS"], _P["OBS_HI"], _P["CHIP"]
CRUST_D, CRUST_M, CRUST_L, CHAR, BANK = _P["CRUST_D"], _P["CRUST_M"], _P["CRUST_L"], _P["CHAR"], _P["BANK"]
SLAG = (0.025, 0.008, 0.004)

CTRL = {}


def knob(b, name, v):
    n = b.n("ShaderNodeValue")
    n.name = name
    n.label = name
    n.outputs[0].default_value = v
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in CTRL.get(name, []):
        n.outputs[0].default_value = v


def smix(b, fac, a, c):
    return b.math("ADD", b.math("MULTIPLY", fac, b.math("SUBTRACT", c, a)), a)


def magma_col(b, fac, heat):
    cool = b.ramp(fac, [(0.2, DEEP), (0.6, EMBER), (0.95, HOT)])
    hot = b.ramp(fac, [(0.2, EMBER), (0.6, HOT), (0.95, WHITE_HOT)])
    return b.mix(heat, cool, hot)


def disp(b, height, scale=1.0):
    """True displacement (HD-SPEC "Crisp": real relief, bump alone reads
    flat). height in object units; needs adaptive subdivision (adaptive())."""
    d = b.n("ShaderNodeDisplacement")
    d.space = "OBJECT"
    d.inputs["Midlevel"].default_value = 0.0
    d.inputs["Scale"].default_value = scale
    b.l(height, d.inputs["Height"])
    b.l(d.outputs[0], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"
    return d


def adaptive(o, px=1.0):
    """Adaptive subdivision (simple, keeps the shape) diced to about a raw
    pixel, so the material displacement becomes geometry."""
    s = o.modifiers.new("dice", "SUBSURF")
    s.subdivision_type = "SIMPLE"
    s.use_adaptive_subdivision = True
    s.adaptive_space = "PIXEL"
    s.adaptive_pixel_size = px
    s.levels = 0
    return s


def combine(b, x, y, z=0.0):
    c = b.n("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)):
            c.inputs[i].default_value = v
        else:
            b.l(v, c.inputs[i])
    return c.outputs[0]


# ── materials ──────────────────────────────────────────────────────────────
def m_glass(name, film=True, spec_lo=0.5, seam_glow=False):
    """Knapped obsidian plate (as the mite): conchoidal ripples, frosty chips
    and a temper band on the plate border ('edge'), ash in the crevices and
    on top faces, rainbow film only on the clean glass."""
    b = G.NB(name)
    v = b.coords(1.0)
    edge = b.attr("edge")
    near = b.maprange(edge, 0.002, 0.02, 1.0, 0.0)
    rip = b.n("ShaderNodeTexWave")
    rip.wave_type = "RINGS"
    rip.inputs["Scale"].default_value = 13.0
    rip.inputs["Distortion"].default_value = 6.0
    rip.inputs["Detail"].default_value = 4.0
    b.l(v, rip.inputs["Vector"])
    c = b.mix(b.math("MULTIPLY", rip.outputs["Fac"], 0.8), OBS, OBS_HI)
    cn = b.noise(v, 60.0, 4, 0.6)
    chips = b.math("MULTIPLY", near, b.maprange(cn.outputs["Fac"], 0.47, 0.58), clamp=True)
    chips = b.math("MAXIMUM", chips, b.math("MULTIPLY", b.maprange(b.noise(v, 150.0, 2).outputs["Fac"], 0.66, 0.72), 0.6))
    tn = b.noise(v, 8.0, 2)
    band = b.math("MULTIPLY", b.maprange(edge, 0.0, 0.03, 1.0, 0.0), 0.85)
    c = b.mix(band, c, b.mix(0.2, G.temper(b, tn.outputs["Fac"]), OBS))
    c = b.mix(chips, c, CHIP)
    cav = D.cavity(b, 0.03)
    up = D.up_facing(b, 0.35, 0.95)
    dn = b.noise(v, 18.0, 5, 0.65)
    dust = b.math("MAXIMUM", b.math("MULTIPLY", b.maprange(cav, 0.85, 0.45), 0.85),
                  b.math("MULTIPLY", up, b.maprange(dn.outputs["Fac"], 0.62, 0.74, 0.0, 0.45)), clamp=True)
    c = b.mix(dust, c, ASH)
    c = G.ao_dirt(b, c, 0.025, 0.35, (0.001, 0.001, 0.0012), 0.92)
    b.set("Base Color", c)
    rn = b.noise(v, 24.0, 3)
    rough = b.maprange(rn.outputs["Fac"], 0.3, 0.7, 0.07, 0.3)
    rough = smix(b, chips, rough, 0.7)
    rough = smix(b, dust, rough, 0.92)
    b.set("Roughness", rough)
    clean = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, chips), b.math("SUBTRACT", 1.0, dust), clamp=True)
    if film:
        D.film_masked(b, v, clean)
    b.set("Specular IOR Level", b.math("ADD", spec_lo, b.math("MULTIPLY", near, 1.0 - spec_lo)))
    # relief at three scales: conchoidal ripples (large), knapped flake
    # scars (medium, voronoi cells with a raised rim), grain and fine
    # scratches (stretched noise); chips sunk
    flake = b.voronoi(v, 22.0, "F1", 0.9)
    fl = b.maprange(flake.outputs["Distance"], 0.0, 0.5, 0.0, 1.0)
    fl = b.math("POWER", fl, 1.6)
    sv = b.n("ShaderNodeMapping")
    sv.inputs["Scale"].default_value = (1.0, 9.0, 1.0)
    sv.inputs["Rotation"].default_value = (0.3, 0.2, 0.7)
    b.l(v, sv.inputs["Vector"])
    sn = b.noise(sv.outputs[0], 70.0, 2, 0.5)
    scratches = b.maprange(sn.outputs["Fac"], 0.6, 0.66)
    h = b.math("ADD", b.math("MULTIPLY", rip.outputs["Fac"], 0.14), b.math("MULTIPLY", chips, -0.5))
    h = b.math("ADD", h, b.math("MULTIPLY", fl, 0.16))
    h = b.math("ADD", h, b.math("MULTIPLY", b.noise(v, 140.0, 3).outputs["Fac"], 0.06))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", scratches, 0.06))
    c2 = b.mix(b.math("MULTIPLY", scratches, 0.35), c, CHIP)
    b.set("Base Color", c2)
    b.set("Roughness", smix(b, scratches, rough, 0.5))
    b.set("Normal", b.bump(b.math("ADD", b.math("MULTIPLY", b.noise(v, 220.0, 2).outputs["Fac"], 0.15), b.math("MULTIPLY", scratches, -0.5)), 0.3, 0.002))
    # geometry: flake scars (raised rims), ripples, chips bitten out
    hd = b.math("ADD", b.math("MULTIPLY", fl, 0.0008), b.math("MULTIPLY", rip.outputs["Fac"], 0.0006))
    hd = b.math("SUBTRACT", hd, b.math("MULTIPLY", chips, 0.0035))
    hd = b.math("SUBTRACT", hd, b.math("MULTIPLY", scratches, 0.0005))
    disp(b, hd)
    return b.done()


def m_core():
    """Under the plates: slag with glowing veins, the seams between the
    abdominal tergites and the thorax plates show it."""
    b = G.NB("Core")
    v = b.coords(1.0)
    glow, heat = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.4)
    n = b.noise(v, 12.0, 5)
    vor = b.voronoi(b.noise(v, 5.0, 2).outputs["Color"], 9.0, "DISTANCE_TO_EDGE")
    vein = b.maprange(vor.outputs["Distance"], 0.07, 0.0)
    c = b.mix(b.math("MULTIPLY", n.outputs["Fac"], 0.8), CRUST_D, (0.012, 0.01, 0.01))
    c = b.mix(vein, c, SLAG)
    b.set("Base Color", c)
    b.set("Roughness", 0.75)
    col = magma_col(b, n.outputs["Fac"], heat)
    b.emit(col, b.math("MULTIPLY", b.math("ADD", b.math("MULTIPLY", vein, 0.9), 0.22), b.math("MULTIPLY", glow, 3.2)))
    return b.done()


def m_membrane():
    """Molten membrane under a cracked crust. Attributes: rx, ry (rest
    position, units: the crust pattern stays on the wing as it flaps), vd
    (distance to the nearest vein), te (distance to the ragged trailing
    edge), root (1 at the wing root). Crust plates (voronoi cells, each its
    own tone and tilt) with cracks of molten rock between them; cracks
    widen away from the veins; the root is an open molten pool; the
    trailing edge is charred, ashy and smoulders along its rim."""
    b = G.NB("WingMembrane")
    rx, ry, vd, te, root = b.attr("rx"), b.attr("ry"), b.attr("vd"), b.attr("te"), b.attr("root")
    glow, heat, crackw = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.4), knob(b, "CRACKW", 1.0)
    p = combine(b, rx, ry, 0.0)
    warp = b.noise(p, 9.0, 2, 0.5)
    pw = b.n("ShaderNodeVectorMath")
    pw.operation = "MULTIPLY_ADD"
    b.l(warp.outputs["Color"], pw.inputs[0])
    pw.inputs[1].default_value = (0.018, 0.018, 0.0)
    b.l(p, pw.inputs[2])
    pw = pw.outputs[0]
    v1 = b.voronoi(pw, 10.0, "DISTANCE_TO_EDGE")          # crust plates ~0.1 units
    v1c = b.voronoi(pw, 10.0, "F1")                        # same cells: per-plate colour
    v2 = b.voronoi(pw, 30.0, "DISTANCE_TO_EDGE")           # hairline cracks inside plates
    # crack half width (in voronoi distance units, cell ~1): wider far from
    # the veins and toward the root; knob CRACKW scales it (mad: wider)
    away = b.maprange(vd, 0.004, 0.035, 0.45, 1.0)
    w = b.math("MULTIPLY", b.math("MULTIPLY", away, crackw), b.maprange(root, 0.3, 1.0, 0.035, 0.09))
    # many cracks welded shut, some gaping: no even honeycomb
    wn = b.maprange(b.noise(p, 4.5, 2, 0.5).outputs["Fac"], 0.42, 0.6, 0.0, 1.6)
    w = b.math("MAXIMUM", b.math("MULTIPLY", w, wn), 0.002)
    crack = b.math("SUBTRACT", 1.0, b.math("DIVIDE", v1.outputs["Distance"], w), clamp=True)   # 1 in the crack
    crack = b.math("POWER", crack, 0.7)
    hair = b.math("MULTIPLY", b.maprange(v2.outputs["Distance"], 0.035, 0.0), 0.55)
    hair = b.math("MULTIPLY", hair, b.maprange(vd, 0.006, 0.03))
    # open molten pool at the root, broken up
    pn = b.noise(p, 11.0, 4, 0.6)
    pool = b.math("MULTIPLY", b.maprange(root, 0.78, 0.97), b.maprange(pn.outputs["Fac"], 0.35, 0.55), clamp=True)
    # charred ragged edge
    char = b.maprange(te, 0.045, 0.006)
    rimn = b.noise(p, 70.0, 2)
    rim = b.math("MULTIPLY", b.maprange(te, 0.007, 0.0015), b.maprange(rimn.outputs["Fac"], 0.5, 0.62), clamp=True)
    openm = b.math("MAXIMUM", crack, pool)
    openm = b.math("MULTIPLY", openm, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", char, 0.85)), clamp=True)
    # crust colour: per-plate tone, ash on up-facing plates, darker by the veins
    tone = b.ramp(b.noise(pw, 30.0, 3).outputs["Fac"], [(0.25, CRUST_D), (0.55, CRUST_M), (0.8, CRUST_L)])
    cellr = b.n("ShaderNodeSeparateColor")
    b.l(v1c.outputs["Color"], cellr.inputs[0])
    tone = b.mix(b.math("MULTIPLY", cellr.outputs[0], 0.7), tone, CRUST_D)
    up = D.up_facing(b, 0.3, 0.9)
    an = b.noise(p, 26.0, 5, 0.65)
    ashm = b.math("MULTIPLY", up, b.maprange(an.outputs["Fac"], 0.55, 0.7, 0.0, 0.55), clamp=True)
    c = b.mix(ashm, tone, ASH)
    # cooled, ash-dusted crust banks along the veins: the dark glass veins
    # read against them
    bank = b.math("MULTIPLY", b.maprange(vd, 0.016, 0.004, 0.0, 0.75), b.maprange(b.noise(p, 40.0, 3).outputs["Fac"], 0.3, 0.55), clamp=True)
    c = b.mix(bank, c, BANK)
    c = b.mix(char, c, CHAR)
    c = b.mix(hair, c, SLAG)
    c = b.mix(openm, c, (0.30, 0.05, 0.005))
    c = G.ao_dirt(b, c, 0.02, 0.35, (0.004, 0.003, 0.003), 0.6)
    b.set("Base Color", c)
    rough = b.maprange(cellr.outputs[1], 0.0, 1.0, 0.6, 0.88)
    rough = smix(b, openm, rough, 0.3)
    b.set("Roughness", rough)
    b.set("Specular IOR Level", 0.4)
    # emission: cracks and pool hot, hairlines and a faint glow through the
    # thin crust near the root, the smouldering rim
    mn = b.noise(p, 7.0, 6, 0.6, 0.8)
    heatmap = b.math("ADD", b.math("MULTIPLY", root, 0.45), b.math("MULTIPLY", mn.outputs["Fac"], 0.55))
    heatmap = b.math("ADD", heatmap, b.math("MULTIPLY", crack, 0.15))
    col = magma_col(b, heatmap, heat)
    through = b.math("MULTIPLY", b.maprange(root, 0.5, 1.0, 0.0, 0.06), b.math("SUBTRACT", 1.0, char))
    e = b.math("ADD", b.math("MULTIPLY", openm, b.maprange(root, 0.0, 1.0, 0.55, 1.0)), b.math("MULTIPLY", hair, 0.12))
    e = b.math("ADD", e, through)
    e = b.math("MAXIMUM", e, b.math("MULTIPLY", rim, 0.8))
    b.emit(col, b.math("MULTIPLY", e, b.math("MULTIPLY", glow, 3.2)))
    # plates: raised, each tilted its own way; cracks sunk
    tilt = b.math("MULTIPLY", b.math("SUBTRACT", cellr.outputs[2], 0.5), 0.6)
    hgt = b.math("SUBTRACT", b.maprange(v1.outputs["Distance"], 0.0, 0.16, 0.0, 1.0), b.math("MULTIPLY", hair, 0.4))
    hgt = b.math("ADD", hgt, b.math("MULTIPLY", tilt, b.math("SUBTRACT", b.math("MULTIPLY", b.noise(pw, 20.0, 1).outputs["Fac"], 2.0), 1.0)))
    pits = b.maprange(b.voronoi(p, 70.0, "F1").outputs["Distance"], 0.0, 0.22, -1.0, 0.0)
    hgt = b.math("ADD", hgt, b.math("MULTIPLY", pits, 0.25))
    hgt = b.math("ADD", hgt, b.math("MULTIPLY", b.noise(p, 160.0, 3).outputs["Fac"], 0.25))
    b.set("Normal", b.bump(b.math("ADD", b.math("MULTIPLY", b.noise(p, 260.0, 2).outputs["Fac"], 0.6), b.math("MULTIPLY", tilt, b.math("SUBTRACT", b.math("MULTIPLY", b.noise(pw, 20.0, 1).outputs["Fac"], 2.0), 1.0))), 0.5, 0.003))
    # geometry: plates stand proud, cracks are real grooves (their walls lit
    # from the molten floor), pits and grain on the plates
    # flat-topped plates with steep walls (basalt crust, not cobbles); the
    # plates thin out next to the veins so the veins stand proud
    hd = b.math("MULTIPLY", b.maprange(v1.outputs["Distance"], 0.0, 0.035, 0.0, 1.0), 0.0028)
    hd = b.math("MULTIPLY", hd, b.maprange(vd, 0.004, 0.02, 0.35, 1.0))
    hd = b.math("SUBTRACT", hd, b.math("MULTIPLY", hair, 0.0012))
    hd = b.math("ADD", hd, b.math("MULTIPLY", pits, 0.0008))
    hd = b.math("ADD", hd, b.math("MULTIPLY", b.noise(p, 90.0, 3).outputs["Fac"], 0.0006))
    hd = b.math("MULTIPLY", hd, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", pool, 0.8)))
    disp(b, hd)
    return b.done()


def m_vein():
    """Wing veins: obsidian tubes, temper tint from straw at the root to
    steel blue toward the tips, chipped, rainbow film on clean glass."""
    b = G.NB("WingVeins")
    v = b.coords(1.0)
    t = b.attr("t")
    rank = b.attr("rank")        # 0 costa .. 1 cross-vein
    c = b.mix(b.math("MULTIPLY", b.noise(v, 45.0, 3).outputs["Fac"], 0.7), OBS, OBS_HI)
    tn = b.noise(v, 14.0, 2)
    tint = G.temper(b, b.math("ADD", b.math("MULTIPLY", t, 0.8), b.math("MULTIPLY", tn.outputs["Fac"], 0.25)))
    c = b.mix(b.maprange(rank, 0.0, 1.0, 0.6, 0.4), c, tint)
    cn = b.noise(v, 90.0, 3)
    chips = b.maprange(cn.outputs["Fac"], 0.56, 0.64)
    c = b.mix(chips, c, CHIP)
    up = D.up_facing(b, 0.5, 0.95)
    c = b.mix(b.math("MULTIPLY", up, b.maprange(b.noise(v, 30.0, 4).outputs["Fac"], 0.58, 0.7, 0.0, 0.5), clamp=True), c, ASH)
    b.set("Base Color", c)
    b.set("Metallic", 0.35)
    b.set("Roughness", b.maprange(chips, 0.0, 1.0, 0.2, 0.6))
    D.film_masked(b, v, b.math("SUBTRACT", 1.0, chips), scale=6.0)
    b.set("Specular IOR Level", 0.8)
    rings = b.n("ShaderNodeTexWave")
    rings.wave_type = "BANDS"
    rings.bands_direction = "Z"
    rings.inputs["Scale"].default_value = 90.0
    rings.inputs["Distortion"].default_value = 3.0
    b.l(v, rings.inputs["Vector"])
    h = b.math("ADD", b.math("MULTIPLY", chips, -1.0), b.math("MULTIPLY", rings.outputs["Fac"], 0.25))
    h = b.math("ADD", h, b.math("MULTIPLY", b.noise(v, 200.0, 2).outputs["Fac"], 0.3))
    b.set("Normal", b.bump(h, 0.35, 0.002))
    disp(b, b.math("ADD", b.math("MULTIPLY", rings.outputs["Fac"], 0.0007), b.math("MULTIPLY", chips, -0.0012)))
    return b.done()


def m_eye():
    """Compound eye: black glass dome, hexagonal facets (voronoi bump), an
    ember glint deep inside."""
    b = G.NB("Eyes")
    v = b.coords(1.0)
    glow = knob(b, "GLOW", 1.0)
    vor = b.voronoi(v, 700.0, "DISTANCE_TO_EDGE")
    fac = b.maprange(vor.outputs["Distance"], 0.0, 0.2)
    b.set("Base Color", b.mix(b.math("MULTIPLY", fac, 0.5), (0.004, 0.003, 0.004), (0.03, 0.018, 0.012)))
    b.set("Roughness", 0.1)
    b.set("Coat Weight", 0.6)
    b.set("Coat Roughness", 0.05)
    b.set("Specular IOR Level", 0.9)
    b.set("Normal", b.bump(fac, 0.5, 0.0015))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.35)
    deep = b.maprange(lw.outputs["Facing"], 0.0, 0.6, 1.0, 0.0)
    b.emit((1.0, 0.45, 0.08), b.math("MULTIPLY", b.math("MULTIPLY", b.math("POWER", deep, 2.0), fac), b.math("MULTIPLY", glow, 1.2)))
    return b.done()


def m_antenna():
    b = G.NB("Antennae")
    tip = b.attr("tip")
    barb = b.attr("barb")
    v = b.coords(1.0)
    c = b.mix(tip, SULPHUR, SULPHUR_PALE)
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, barb), 0.75), c, b.mix(0.5, OBS_HI, G.temper(b, b.noise(v, 10.0, 2).outputs["Fac"])))
    c = b.mix(b.math("MULTIPLY", b.maprange(b.noise(v, 80.0, 2).outputs["Fac"], 0.5, 0.7), 0.4), c, SLAG)
    b.set("Base Color", c)
    b.set("Roughness", 0.45)
    b.set("Specular IOR Level", 0.6)
    glow = knob(b, "GLOW", 1.0)
    b.emit((1.0, 0.7, 0.2), b.math("MULTIPLY", b.math("MULTIPLY", b.math("POWER", tip, 3.0), barb), b.math("MULTIPLY", glow, 1.1)))
    return b.done()


def m_leg():
    b = G.NB("Legs")
    v = b.coords(1.0)
    jn = b.attr("jn")
    endz = b.attr("endz")
    tip = b.attr("tip")
    c = b.mix(b.math("MULTIPLY", b.noise(v, 45.0, 3).outputs["Fac"], 0.7), OBS, OBS_HI)
    c = b.mix(b.math("MULTIPLY", endz, 0.85), c, b.mix(0.3, G.temper(b, b.noise(v, 9.0, 2).outputs["Fac"]), OBS))
    chips = b.math("MULTIPLY", endz, b.maprange(b.noise(v, 80.0, 3).outputs["Fac"], 0.5, 0.6), clamp=True)
    c = b.mix(chips, c, CHIP)
    c = b.mix(jn, c, (0.006, 0.005, 0.006))
    c = b.mix(tip, c, SULPHUR)
    b.set("Base Color", c)
    rn = b.noise(v, 30.0, 3)
    b.set("Roughness", smix(b, chips, b.maprange(rn.outputs["Fac"], 0.3, 0.7, 0.18, 0.4), 0.6))
    D.film_masked(b, v, b.math("SUBTRACT", 1.0, chips), scale=5.0)
    b.set("Specular IOR Level", 0.7)
    ridge = b.n("ShaderNodeTexWave")
    ridge.wave_type = "RINGS"
    ridge.inputs["Scale"].default_value = 45.0
    ridge.inputs["Distortion"].default_value = 5.0
    b.l(v, ridge.inputs["Vector"])
    h = b.math("ADD", b.math("MULTIPLY", ridge.outputs["Fac"], 0.2), b.math("MULTIPLY", chips, -0.8))
    h = b.math("ADD", h, b.math("MULTIPLY", b.noise(v, 180.0, 2).outputs["Fac"], 0.3))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", jn, 0.8))
    b.set("Normal", b.bump(h, 0.35, 0.002))
    disp(b, b.math("ADD", b.math("MULTIPLY", ridge.outputs["Fac"], 0.0009), b.math("MULTIPLY", chips, -0.0012)))
    return b.done()


def m_palp():
    b = G.NB("Palps")
    tip = b.attr("tip")
    glow, heat = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.4)
    v = b.coords(1.0)
    c = b.mix(b.math("MULTIPLY", b.noise(v, 50.0, 3).outputs["Fac"], 0.8), OBS, OBS_HI)
    c = b.mix(tip, c, (0.45, 0.1, 0.01))
    b.set("Base Color", c)
    b.set("Roughness", 0.18)
    D.film_masked(b, v, b.math("SUBTRACT", 1.0, tip), scale=6.0)
    b.emit(b.mix(heat, EMBER, WHITE_HOT), b.math("MULTIPLY", b.math("POWER", tip, 2.0), b.math("MULTIPLY", glow, 3.0)))
    return b.done()


def m_mouth():
    """The spit: magma welling up in the mouth (knob MOUTH), white-hot core."""
    b = G.NB("MouthMagma")
    k = knob(b, "MOUTH", 0.0)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    core = b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.3)
    v = b.coords(1.0)
    sk = b.maprange(b.voronoi(v, 70.0, "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.12)
    b.set("Base Color", b.mix(sk, (0.3, 0.05, 0.0), (0.05, 0.02, 0.01)))
    b.set("Roughness", 0.35)
    hot = b.math("ADD", b.math("MULTIPLY", core, 0.8), b.math("MULTIPLY", b.math("SUBTRACT", 1.0, sk), 0.4))
    b.emit(b.mix(b.maprange(hot, 0.5, 1.0), EMBER, WHITE_HOT), b.math("MULTIPLY", hot, b.math("MULTIPLY", k, 8.0)))
    return b.done()


def m_spark():
    b = G.NB("Sparks")
    b.set("Base Color", (0, 0, 0))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    soft = b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.2)
    b.emit(HOT, b.math("MULTIPLY", soft, 6.0))
    return b.done()


M_GLASS = m_glass("GlassPlates")
M_GLASS_UNDER = m_glass("GlassUnder", film=False, spec_lo=0.4)
M_CORE, M_MEM, M_VEIN, M_EYE = m_core(), m_membrane(), m_vein(), m_eye()
M_ANT, M_LEG, M_PALP, M_MOUTH, M_SPARK = m_antenna(), m_leg(), m_palp(), m_mouth(), m_spark()


# ── mesh accumulator (many tubes in one mesh) ──────────────────────────────
class Acc:
    def __init__(self):
        self.v, self.f, self.at = [], [], {}

    def vert(self, p, at):
        self.v.append(tuple(p))
        for k, val in at.items():
            self.at.setdefault(k, [0.0] * (len(self.v) - 1)).append(val)
        for k, lst in self.at.items():
            if len(lst) < len(self.v):
                lst.append(0.0)
        return len(self.v) - 1

    def tube(self, pts, rad, sides=8, attr=None, tip=None, section=None):
        fr = G.frames_along(pts)
        n = len(pts)
        L = [0.0]
        for i in range(1, n):
            L.append(L[-1] + (pts[i] - pts[i - 1]).length)
        T = L[-1] or 1.0
        rings = []
        for i in range(n):
            t = L[i] / T
            tg, nr, bn = fr[i]
            r = rad(t)
            ring = []
            for s in range(sides):
                a = 2 * math.pi * s / sides
                m = section(t, a) if section else 1.0
                ring.append(self.vert(pts[i] + (nr * math.cos(a) + bn * math.sin(a)) * (r * m), attr(t, a) if attr else {}))
            rings.append(ring)
        for i in range(n - 1):
            a, b = rings[i], rings[i + 1]
            for s in range(sides):
                k = (s + 1) % sides
                self.f.append((a[s], a[k], b[k], b[s]))
        c0 = self.vert(pts[0] - fr[0][0] * rad(0) * 0.4, attr(0.0, 0.0) if attr else {})
        for s in range(sides):
            self.f.append((c0, rings[0][(s + 1) % sides], rings[0][s]))
        c1 = self.vert(pts[-1] + fr[-1][0] * (tip if tip else rad(1) * 0.4), attr(1.0, 0.0) if attr else {})
        for s in range(sides):
            self.f.append((c1, rings[-1][s], rings[-1][(s + 1) % sides]))

    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for k, vals in self.at.items():
            a = me.attributes.new(k, "FLOAT", "POINT")
            a.data.foreach_set("value", vals)
        G.smooth(me)
        return me


def replace_mesh(o, me, m):
    me.materials.append(m)
    old = o.data
    o.data = me
    bpy.data.meshes.remove(old)


# ── body ───────────────────────────────────────────────────────────────────
root = bpy.data.objects.new("Emberwing", None)
G.link(root, creature=False)
body = bpy.data.objects.new("BodyPivot", None)
G.link(body, creature=False)
body.parent = root


def ell_point(C, R, t, phi, m=1.0, prof=None):
    """Point on a body segment: t 0 front .. 1 rear along -Y, phi around the
    long axis (0 = top, +90 deg = +X side). prof(t) -> radius factor."""
    x = 1 - 2 * t
    s = prof(t) if prof else max(0.0, 1 - x * x) ** 0.5
    px = R.x * s * math.sin(phi) * m
    pz = R.z * s * math.cos(phi) * m
    if pz < 0:
        pz *= 0.8
    return C + Vector((px, R.y * x, pz))


# thorax
TH_C, TH_R = Vector((0.0, 0.035, 0.0)), Vector((0.1, 0.115, 0.088))
G.obj("ThoraxCore", G.grid_mesh("thorax", 48, 28, lambda u, v: (ell_point(TH_C, TH_R, v, 2 * math.pi * u, 0.97), {"edge": 1.0}),
                                   cap0=True, cap1=True), M_CORE, body)


def oval_patch(C, R, t0, t1, ph0, ph1, m0, lift_rear=0.0, roundness=0.6, prof=None, bulge=0.0):
    """A plate on an ellipsoid segment, oval outline (rounded corners),
    rising toward a rolled rear lip (roof tile)."""
    tc, pc = (t0 + t1) / 2, (ph0 + ph1) / 2

    def fn(u, v):
        e = max(0.0, 1 - (2 * v - 1) ** 2) ** roundness if roundness else 1.0
        ph = pc + (2 * u - 1) * (ph1 - ph0) / 2 * (0.35 + 0.65 * e)
        t = t0 + (t1 - t0) * v
        m = m0 + lift_rear * v ** 0.8 - 0.3 * lift_rear * G.smoothstep(0.88, 1.0, v)
        m += bulge * math.sin(math.pi * u) * math.sin(math.pi * v)
        p = ell_point(C, R, t, ph, m, prof)
        p += Vector((0, 0, 0.0015 * G.fbm(p * 45, 2)))
        return p, {}
    return fn


PLATES = []


def plate(name, fn, nu, nv, thick=0.009, bevel=0.0035, mat=None):
    o = D.shell(G, name, nu, nv, fn, mat or M_GLASS, body, thick=thick, bevel=bevel)
    adaptive(o)
    PLATES.append(o)
    return o


R90 = math.pi / 2
# collar (pronotum) ring behind the head
plate("Collar", oval_patch(TH_C, TH_R, 0.02, 0.2, -1.95, 1.95, 1.04, 0.06, roundness=0.25), 60, 14)
# scutum: two halves with a medial seam, domed
plate("ScutumL", oval_patch(TH_C, TH_R, 0.17, 0.74, -1.25, -0.05, 1.075, 0.03, roundness=0.35, bulge=0.025), 30, 34)
plate("ScutumR", oval_patch(TH_C, TH_R, 0.17, 0.74, 0.05, 1.25, 1.075, 0.03, roundness=0.35, bulge=0.025), 30, 34)
# scutellum: a raised shield at the rear of the thorax
plate("Scutellum", oval_patch(TH_C, TH_R, 0.66, 0.95, -0.62, 0.62, 1.10, 0.05, roundness=0.9, bulge=0.03), 26, 20, thick=0.011)
# tegulae: shoulder scales over the wing roots
for s, nm in ((-1, "TegulaL"), (1, "TegulaR")):
    plate(nm, oval_patch(TH_C, TH_R, 0.1, 0.62, s * 0.95, s * 1.95, 1.14, 0.06, roundness=0.8, bulge=0.04), 26, 30, thick=0.012)
# side plates (pleura) under the tegulae
for s, nm in ((-1, "PleuronL"), (1, "PleuronR")):
    plate(nm, oval_patch(TH_C, TH_R, 0.2, 0.85, s * 1.75, s * 2.55, 1.03, 0.0, roundness=0.5), 22, 26)

# abdomen: core + roof-tile tergites, last one a pointed tail
AB_C, AB_R = Vector((0.0, -0.265, -0.012)), Vector((0.085, 0.215, 0.074))


def ab_prof(t):
    s = max(0.0, 1 - (2 * t - 1) ** 2) ** 0.5
    s = max(s, 0.62) if t < 0.3 else s
    return s * (1.0 - 0.42 * G.smoothstep(0.2, 1.0, t))


G.obj("AbdomenCore", G.grid_mesh("abd", 48, 44, lambda u, v: (ell_point(AB_C, AB_R, min(0.995, 0.005 + v), 2 * math.pi * u, 0.95, ab_prof),
                                                              {"edge": 1.0}), cap0=True, cap1=True), M_CORE, body)
BANDS = [(1 - math.cos(math.pi * q)) / 2 for q in (0.02, 0.2, 0.35, 0.49, 0.62, 0.75, 0.87, 0.985)]
for k in range(len(BANDS) - 1):
    t0, t1 = BANDS[k], BANDS[k + 1]
    tuck = 0.045 if k > 0 else 0.0
    gap = 0.026

    def fn(u, v, t0=t0, t1=t1, tuck=tuck, k=k):
        ph = (2 * u - 1) * math.radians(140 - 4 * k)
        t = t0 - tuck + v * (t1 - t0 + tuck - gap * (1 + 0.4 * math.cos(ph)))
        m = 1.0 + 0.17 * v ** 0.8 - 0.04 * G.smoothstep(0.86, 1.0, v) + 0.006 * k
        p = ell_point(AB_C, AB_R, t, ph, m, ab_prof)
        p += Vector((0, 0, 0.0015 * G.fbm(p * 50, 2)))
        return p, {}
    plate("Tergite%d" % (k + 1), fn, 56, 18, thick=0.009, bevel=0.0045)
# sternites (belly plates) so side views read segmented too
for k in range(1, len(BANDS) - 2):
    t0, t1 = BANDS[k], BANDS[k + 1]

    def fn(u, v, t0=t0, t1=t1):
        ph = math.pi + (2 * u - 1) * math.radians(45)
        t = t0 - 0.03 + v * (t1 - t0 + 0.012)
        p = ell_point(AB_C, AB_R, t, ph, 1.02 + 0.06 * v, ab_prof)
        return p, {}
    plate("Sternite%d" % k, fn, 20, 10, thick=0.007, bevel=0.0025, mat=M_GLASS_UNDER)

# head
HD_C, HD_R = Vector((0.0, 0.192, -0.012)), Vector((0.058, 0.048, 0.052))
G.obj("HeadCore", G.grid_mesh("head", 32, 20, lambda u, v: (ell_point(HD_C, HD_R, v, 2 * math.pi * u, 1.0), {"edge": 1.0}),
                                 cap0=True, cap1=True), M_GLASS_UNDER, body)
plate("Vertex", oval_patch(HD_C, HD_R, 0.25, 0.9, -0.85, 0.85, 1.08, 0.04, roundness=0.7, bulge=0.02), 22, 18, thick=0.008, bevel=0.003)
plate("Frons", oval_patch(HD_C, HD_R, 0.02, 0.4, -0.75, 0.75, 1.06, 0.03, roundness=0.6), 20, 14, thick=0.008, bevel=0.003)
EYES = []
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.034, segments=32, ring_count=16, location=(s * 0.047, 0.203, -0.006))
    e = bpy.context.active_object
    e.name = "Eye" + ("L" if s < 0 else "R")
    e.scale = (0.9, 1.0, 1.05)
    e.data.materials.append(M_EYE)
    e.parent = body
    G.smooth(e.data)
    G.CREATURE.append(e)
    EYES.append(e)
# mouth: a dark lip ring at the front underside and the magma bead in it
MOUTH_P = Vector((0.0, 0.238, -0.038))
lip = Acc()
ring = [MOUTH_P + Vector((0.026 * math.cos(a), 0.008 * math.sin(a) + 0.0, 0.02 * math.sin(a))) for a in
        [2 * math.pi * i / 24 for i in range(25)]]
lip.tube(ring, lambda t: 0.007, sides=6, attr=lambda t, a: {"tip": 0.0})
G.obj("MouthLip", lip.mesh("lip"), M_PALP, body)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.024, segments=20, ring_count=12, location=MOUTH_P + Vector((0, 0.004, 0)))
MOUTH = bpy.context.active_object
MOUTH.name = "MouthMagma"
MOUTH.data.materials.append(M_MOUTH)
MOUTH.parent = body
G.CREATURE.append(MOUTH)
PALPS = G.obj("Palps", G.sweep("p", [Vector((0, 0, 0)), Vector((0, 0.01, 0))], lambda t: 0.01), M_PALP, body)
ANT = G.obj("Antennae", G.sweep("a", [Vector((0, 0, 0)), Vector((0, 0.01, 0))], lambda t: 0.01), M_ANT, body)
LEGS = G.obj("Legs", G.sweep("l", [Vector((0, 0, 0)), Vector((0, 0.01, 0))], lambda t: 0.01), M_LEG, body)
for _o in (LEGS, PALPS):
    adaptive(_o)
adaptive(bpy.data.objects["HeadCore"])


def build_palps(open_m):
    a = Acc()
    for s in (-1, 1):
        b0 = MOUTH_P + Vector((s * 0.022, -0.012, 0.012))
        tip = b0 + Vector((s * (0.012 + 0.03 * open_m), 0.05, -0.012 - 0.01 * open_m))
        pts = G.bezier(b0, b0 + Vector((s * 0.02, 0.02, 0.0)), tip + Vector((s * 0.01, -0.012, 0.0)), tip, 12)
        a.tube(pts, lambda t: 0.0085 * (1 - 0.55 * t) + 0.002, sides=8, attr=lambda t, aa: {"tip": G.smoothstep(0.6, 1.0, t)}, tip=0.008)
    replace_mesh(PALPS, a.mesh("palps"), M_PALP)


def build_antennae(t, alarm=0.0):
    """Bipectinate (feathered) moth antennae: a shaft with comb barbs on
    both sides, longest in the middle."""
    a = Acc()
    for s in (-1, 1):
        b0 = Vector((s * 0.022, 0.222, 0.028))
        sw = 0.015 * math.sin(2 * math.pi * t + s)
        pts = G.bezier(b0, b0 + Vector((s * 0.03, 0.06, 0.05 + 0.03 * alarm)), b0 + Vector((s * 0.11 + sw, 0.13, 0.07)),
                       b0 + Vector((s * 0.17 + sw, 0.15 - 0.04 * alarm, 0.035)), 24)
        a.tube(pts, lambda tt: 0.0055 * (1 - 0.5 * tt) + 0.0015, sides=6, attr=lambda tt, aa: {"tip": G.smoothstep(0.75, 1.0, tt), "barb": 0.0})
        fr = G.frames_along(pts)
        nb = 16
        for i in range(nb):
            k = 2 + int(i * (len(pts) - 4) / nb)
            p, (tg, nr, bn) = pts[k], fr[k]
            tt = k / (len(pts) - 1)
            ln = 0.03 * math.sin(math.pi * min(1.0, 0.15 + tt)) ** 0.7 + 0.004
            side = Vector((tg.y, -tg.x, 0)).normalized()
            for sd in (-1, 1):
                q = p + (side * sd * 0.75 + tg * 0.45 + Vector((0, 0, -0.25))).normalized() * ln
                a.tube([p, p.lerp(q, 0.5) + Vector((0, 0, 0.002)), q], lambda x: 0.0022 * (1 - 0.6 * x), sides=4,
                       attr=lambda x, aa, tt=tt: {"tip": G.smoothstep(0.75, 1.0, tt) * 0.6 + 0.4 * x, "barb": 1.0})
    replace_mesh(ANT, a.mesh("ant"), M_ANT)


LEG_DEF = [  # hip y, foot (x, y, z) folded in flight
    (0.09, (0.07, 0.24, -0.11)),
    (0.035, (0.1, 0.02, -0.14)),
    (-0.02, (0.09, -0.17, -0.12)),
]


def build_legs(t, dangle=0.0, curl=0.0):
    a = Acc()
    for s in (-1, 1):
        for i, (hy, (fx, fy, fz)) in enumerate(LEG_DEF):
            hip = Vector((s * 0.045, hy, -0.055))
            sw = 0.012 * math.sin(2 * math.pi * t + i * 1.3 + s)
            foot = Vector((s * fx * (1 - 0.3 * curl), fy + sw, fz - 0.06 * dangle + 0.05 * curl))
            knee = hip + Vector((s * (0.06 + 0.02 * i), (foot.y - hip.y) * 0.25, -0.02 + 0.03 * curl))
            ankle = knee.lerp(foot, 0.62) + Vector((0, 0, -0.015))
            pts = (G.bezier(hip, hip.lerp(knee, 0.4) + Vector((0, 0, 0.01)), knee, knee, 7)[:-1]
                   + G.bezier(knee, knee.lerp(ankle, 0.5) + Vector((0, 0, -0.008)), ankle, ankle, 7)[:-1]
                   + G.bezier(ankle, ankle.lerp(foot, 0.5), foot, foot, 6))
            joints = (6 / (len(pts) - 1), 12 / (len(pts) - 1))

            def rad(tt, joints=joints):
                r = 0.011 * (1 - 0.55 * tt) + 0.003
                for j in joints:
                    r *= 1 - 0.45 * math.exp(-((tt - j) / 0.02) ** 2)
                    r *= 1 + 0.2 * math.exp(-((tt - j - 0.045) / 0.03) ** 2)
                return r
            a.tube(pts, rad, sides=8, tip=0.01, attr=lambda tt, aa, joints=joints: {
                "jn": max(math.exp(-((tt - j) / 0.015) ** 2) for j in joints),
                "endz": max(G.smoothstep(0.07, 0.0, abs(tt - j - 0.05)) for j in joints),
                "tip": G.smoothstep(0.9, 1.0, tt)})
    replace_mesh(LEGS, a.mesh("legs"), M_LEG)


# ── wings ──────────────────────────────────────────────────────────────────
# Param (u, v): u 0 root .. 1 tip, v 0 leading edge .. 1 the ragged trailing
# edge. Built once (topology and attributes); every pose rewrites the vertex
# positions from the rest positions (numpy).
WINGS = []
for s in (-1, 1):
    WINGS.append({"s": s, "fore": True, "span": 1.26, "chord": 0.55, "y0": 0.085, "rx": 0.05, "sweep": 0.2, "seed": 3 + s, "zoff": 0.0})
    # the hindwing tucks under the forewing (a shadowed overlap, not a clash)
    WINGS.append({"s": s, "fore": False, "span": 0.9, "chord": 0.48, "y0": -0.01, "rx": 0.04, "sweep": 0.55, "seed": 11 + s, "zoff": -0.028})


def make_rag(W):
    """Trailing-edge factor per u: jagged noise, bites and narrow tears."""
    rs = random.Random(W["seed"])
    bites = [(rs.uniform(0.25, 0.9), rs.uniform(0.02, 0.05), rs.uniform(0.08, 0.16)) for _ in range(3 if W["fore"] else 2)]
    tears = [(rs.uniform(0.3, 0.85), rs.uniform(0.005, 0.009), rs.uniform(0.2, 0.34)) for _ in range(2 if W["fore"] else 1)]
    off = rs.uniform(0, 50)

    def rag(u):
        r = 1.0 - 0.05 * (1 + noise.noise(Vector((u * 9 + off, 0.5, 0.2))))
        r -= 0.035 * abs(noise.noise(Vector((u * 55 + off, 1.5, 0.7))))
        r -= 0.02 * abs(noise.noise(Vector((u * 130 + off, 2.5, 0.1))))
        for c, w, d in bites:
            r -= d * math.exp(-((u - c) / w) ** 2)
        for c, w, d in tears:
            r -= d * max(0.0, 1 - abs(u - c) / w)
        return max(0.25, r)
    return rag


def planform(W, u, v):
    """Rest position (x, y) in body space of param (u, v) (scalars)."""
    s = W["s"]
    if W["fore"]:
        lead = 0.035 * math.sin(math.pi * u) - W["sweep"] * 0.35 * u * u
        ch = W["chord"] * (0.5 + 0.5 * math.sin(math.pi * min(1.0, u * 1.12 + 0.06))) * (1 - 0.82 * u ** 2.3) + 0.012
    else:
        lead = 0.02 * math.sin(math.pi * u) - W["sweep"] * 0.3 * u * u
        ch = W["chord"] * (0.72 + 0.28 * math.sin(math.pi * u)) * (1 - 0.78 * u ** 2) + 0.012
    x = s * (W["rx"] + W["span"] * u)
    y = W["y0"] + lead - v * ch * W["rag"](u)
    return x, y, ch * W["rag"](u)


def venation(W):
    """Vein polylines in (u, v) and their rank (0 costa .. 1 cross-vein)."""
    def line(*p, n=24):
        out = []
        for k in range(len(p) - 1):
            for i in range(n if k == len(p) - 2 else n - 1):
                f = i / (n - 1)
                f = f * (n - 1) / n if k < len(p) - 2 else f
                out.append((p[k][0] + (p[k + 1][0] - p[k][0]) * f, p[k][1] + (p[k + 1][1] - p[k][1]) * f))
        return out
    V = []
    # a clear fan: the costa spar on the leading edge, then ribs radiating
    # from the wing root to the margin, each forking once before the edge
    if W["fore"]:
        V.append((0.0, 0.014, line((0.0, 0.02), (0.5, 0.0), (1.0, 0.0), n=40)))        # costa
        ends = [(0.97, 0.12), (0.93, 0.42), (0.82, 0.78), (0.62, 1.0), (0.38, 1.0), (0.16, 1.0)]
        r0s = [0.0095, 0.009, 0.0085, 0.008, 0.0075, 0.007]
    else:
        V.append((0.0, 0.012, line((0.0, 0.02), (0.5, 0.0), (1.0, 0.04), n=34)))
        ends = [(0.95, 0.3), (0.8, 0.85), (0.55, 1.0), (0.28, 1.0)]
        r0s = [0.008, 0.0075, 0.007, 0.0065]
    rs = random.Random(W["seed"] * 7)
    for k, ((eu, ev), r0) in enumerate(zip(ends, r0s)):
        root = (0.02, 0.18 + 0.1 * k / len(ends))
        mid = (root[0] + (eu - root[0]) * 0.55, root[1] + (ev - root[1]) * 0.55 + rs.uniform(-0.03, 0.03))
        fork = (root[0] + (eu - root[0]) * 0.75, root[1] + (ev - root[1]) * 0.75)
        V.append((0.3, r0, line(root, mid, fork, (eu, ev), n=12)))
        # the fork: a thinner branch to the margin beside the main end
        du, dv = (0.0, 0.14) if ev < 0.9 else (-0.09, 0.0)
        V.append((0.6, r0 * 0.7, line(fork, ((fork[0] + eu + du) / 2, (fork[1] + ev + dv) / 2), (min(1.0, eu + du), min(1.0, ev + dv)), n=8)))
    return V


NU_F, NV_F = 300, 100


def rest_z(us, vs, d):
    """Membrane rest height: pleated (veins on ridges, membrane sagging
    between them), arched chord (camber), the trailing edge curling down
    toward the tip."""
    return (-0.02 * np.clip(d / 0.035, 0, 1) ** 0.8 + 0.03 * np.sin(np.pi * vs) * (1 - 0.6 * us)
            - 0.035 * vs ** 2 * us)


def build_wing_base(W):
    W["rag"] = make_rag(W)
    nu, nv = (NU_F, NV_F) if W["fore"] else (230, 84)
    V = venation(W)
    W["veins"] = V
    # vein polylines in rest xy for the distance field
    segs = []
    for rank, r0, pts in V:
        xy = [planform(W, u, v)[:2] for u, v in pts]
        for a, b in zip(xy, xy[1:]):
            segs.append((a, b))
    A = np.array([s[0] for s in segs])
    B = np.array([s[1] for s in segs])
    us, vs, X, Y, CH = [], [], [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv
            x, y, ch = planform(W, u, v)
            us.append(u); vs.append(v); X.append(x); Y.append(y); CH.append(ch)
    us, vs, X, Y, CH = map(np.array, (us, vs, X, Y, CH))
    P = np.stack([X, Y], 1)
    d = np.full(len(P), 1e9)
    for a, b in zip(A, B):
        ab = b - a
        L2 = max(1e-12, ab @ ab)
        t = np.clip(((P - a) @ ab) / L2, 0, 1)
        q = a + t[:, None] * ab
        d = np.minimum(d, np.hypot(*(P - q).T))
    te = (1 - vs) * CH                       # to the trailing edge
    te = np.minimum(te, (1 - us) * W["span"] * 0.5 + 0.0)   # and the tip
    # membrane rest z: sags between the veins, slight camber
    # pleated: veins on ridges, membrane sagging between them; arched chord
    # (camber), the trailing edge curling down toward the tip
    Z = rest_z(us, vs, d) + W["zoff"]
    W.update(us=us, vs=vs, X=X, Y=Y, Z=Z)
    bm = bmesh.new()
    vv = [bm.verts.new((x, y, z)) for x, y, z in zip(X, Y, Z)]
    row = nu + 1
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((vv[j * row + i], vv[j * row + i + 1], vv[(j + 1) * row + i + 1], vv[(j + 1) * row + i]))
    me = bpy.data.meshes.new("wing")
    bm.to_mesh(me)
    bm.free()
    for k, vals in (("rx", X), ("ry", Y), ("vd", d), ("te", te), ("root", 1 - us)):
        a = me.attributes.new(k, "FLOAT", "POINT")
        a.data.foreach_set("value", vals.astype(np.float32))
    G.smooth(me)
    me.materials.append(M_MEM)
    nm = ("Fore" if W["fore"] else "Hind") + "wing" + ("L" if W["s"] < 0 else "R")
    o = G.obj(nm, me, None, body)
    sol = o.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.007
    sol.offset = 0.0
    W["obj"] = o
    W["vobj"] = G.obj(nm + "Veins", G.sweep("v", [Vector((0, 0, 0)), Vector((0, 0.01, 0))], lambda t: 0.01), M_VEIN, body)
    adaptive(o)
    adaptive(W["vobj"])


def deform(W, us, X, Y, Z, flap, fold, crumple):
    """Rest positions -> posed: sweep back about the root (fold), then flap
    about the body axis with the tip lagging (bends more)."""
    s, rx, y0 = W["s"], W["rx"], W["y0"]
    fa = s * fold * 0.9
    dx, dy = X - s * rx, Y - y0
    X1 = s * rx + dx * math.cos(fa) + dy * math.sin(fa)
    Y1 = y0 - dx * math.sin(fa) + dy * math.cos(fa)
    ang = flap * (0.72 + 0.5 * us) - crumple * us * 1.3
    dx = X1 - s * rx
    ca, sa = np.cos(ang), np.sin(ang)
    X2 = s * rx + dx * ca - s * Z * sa
    Z2 = s * dx * sa + Z * ca
    # a little spanwise twist: the trailing edge lags on the downstroke
    Z2 = Z2 + 0.0
    return X2, Y1, Z2


def pose_wing(W, flap, fold=0.0, crumple=0.0):
    X, Y, Z = deform(W, W["us"], W["X"], W["Y"], W["Z"], flap, fold, crumple)
    co = np.stack([X, Y, Z], 1).astype(np.float32).ravel()
    W["obj"].data.vertices.foreach_set("co", co)
    W["obj"].data.update()
    a = Acc()
    for rank, r0, pts in W["veins"]:
        uv = np.array(pts)
        xs, ys, chs = zip(*[planform(W, u, v) for u, v in pts])
        X, Y, Z = deform(W, uv[:, 0], np.array(xs), np.array(ys), rest_z(uv[:, 0], uv[:, 1], 0.0) + W["zoff"] + 0.0042, flap, fold, crumple)
        P = [Vector((x, y, z)) for x, y, z in zip(X, Y, Z)]
        a.tube(P, lambda t, r0=r0, rank=rank: 1.2 * r0 * (1 - (0.55 if rank < 0.9 else 0.2) * t) + 0.0018, sides=8,
               section=lambda t, aa: 1.0 - 0.4 * abs(math.sin(aa)),
               attr=lambda t, aa, rank=rank: {"t": t, "rank": rank})
    replace_mesh(W["vobj"], a.mesh("veins"), M_VEIN)


for W in WINGS:
    build_wing_base(W)

# ember sparks behind (mad glow pass only)
SPARKS = []
for i in range(18):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.013, subdivisions=1)
    o = bpy.context.active_object
    o.name = "Spark"
    o.data.materials.append(M_SPARK)
    o.parent = root
    o.visible_shadow = False
    SPARKS.append({"o": o, "x": rng.uniform(-0.6, 0.6), "ph": rng.random(), "sz": rng.uniform(0.6, 1.4), "z": rng.uniform(-0.1, 0.1)})
    G.CREATURE.append(o)

# ── states and poses ───────────────────────────────────────────────────────
STATE_KNOBS = {   # pass -> GLOW, HEAT, CRACKW, sparks
    "color": (0.22, 0.0, 1.0, 0),
    "glowcalm": (0.32, 0.0, 0.85, 0),
    "glow": (0.5, 0.3, 1.25, 12),
    "shadow": (0.0, 0.0, 1.0, 0),
}
CUR = {"pass": "color"}


def knobs(extra=1.0, heat_add=0.0):
    g, h, w, k = STATE_KNOBS[CUR["pass"]]
    set_knob("GLOW", g * extra)
    set_knob("HEAT", min(1.0, h + heat_add))
    set_knob("CRACKW", w)
    return k


def place_sparks(t, k, height):
    for i, s in enumerate(SPARKS):
        show = CUR["pass"] == "glow" and i < k
        s["o"].hide_render = not show
        if not show:
            continue
        life = (t + s["ph"]) % 1.0
        s["o"].location = Vector((s["x"] * (1 + 0.5 * life), -0.25 - life * 0.7, height + s["z"] - life * 0.45))
        sz = s["sz"] * (1 - life) ** 0.6
        s["o"].scale = (sz, sz, sz)


HB = H_Z / SCALE


def pose(anim, f):
    MOUTH.hide_render = False
    set_knob("MOUTH", 0.12)
    MOUTH.scale = (0.7, 0.7, 0.7)
    root.rotation_euler = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, HB)
    if anim == "run":
        t = f / ANIMS["run"]
        flap = 0.12 + 0.55 * math.cos(2 * math.pi * t)           # wings up at f0, down at f4
        flap_h = 0.06 + 0.45 * math.cos(2 * math.pi * t - 0.6)
        body.location = (0, 0, HB - 0.05 * math.cos(2 * math.pi * t))
        body.rotation_euler = (0.06 * math.sin(2 * math.pi * t), 0, 0)
        k = knobs(1.0 + 0.15 * math.sin(2 * math.pi * t) * (CUR["pass"] == "glow"))
        for W in WINGS:
            pose_wing(W, flap if W["fore"] else flap_h)
        build_antennae(t)
        build_palps(0.1)
        build_legs(t)
        place_sparks(t, k, HB)
    elif anim == "attack":
        t = f / ANIMS["attack"]
        rear = G.smoothstep(0, 0.4, t) * (1 - G.smoothstep(0.45, 0.6, t))
        spit = math.exp(-((t - 0.5) / 0.1) ** 2)
        body.location = (0, 0.16 * spit - 0.09 * rear, HB + 0.1 * rear - 0.08 * spit)
        body.rotation_euler = (0.45 * rear - 0.45 * spit, 0, 0)
        well = G.smoothstep(0.0, 0.45, t) * (1 - G.smoothstep(0.5, 0.62, t))
        set_knob("MOUTH", 0.3 + 1.3 * well + 0.6 * spit)
        sz = 0.7 + 0.9 * well
        MOUTH.scale = (sz, sz, sz)
        flap = 0.95 * rear - 0.5 * spit + 0.2 * math.cos(2 * math.pi * t)
        k = knobs(1.0 + 0.9 * spit, 0.4 * spit)
        for W in WINGS:
            pose_wing(W, flap if W["fore"] else flap * 0.8, fold=0.25 * spit)
        build_antennae(t, rear)
        build_palps(0.2 + 0.8 * max(rear, spit))
        build_legs(t, dangle=0.3 * rear)
        place_sparks(t * 2, k, HB)
    else:   # death: wings crumple, it falls and smashes on the floor
        t = f / (ANIMS["death"] - 1)
        fall = G.smoothstep(0.05, 0.75, t) ** 1.6
        body.location = (0.15 * fall, -0.1 * fall, HB * (1 - fall) + 0.06)
        body.rotation_euler = (-0.6 * fall, 0.9 * fall, 0.3 * fall)
        cool = 1 - G.smoothstep(0.3, 1.0, t)
        knobs(cool * (1 + 0.8 * math.exp(-((t - 0.8) / 0.1) ** 2)) + 0.02)
        set_knob("MOUTH", 0.1 * cool)
        for W in WINGS:
            pose_wing(W, 0.4 - 0.9 * fall if W["fore"] else 0.3 - 0.8 * fall, fold=0.6 * fall, crumple=0.8 * fall)
        build_antennae(0.3, 0)
        build_palps(0.6 * fall)
        build_legs(0.0, curl=fall)
        place_sparks(t, 0, HB)
    bpy.context.view_layer.update()


root.scale = (SCALE, SCALE, SCALE)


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


# shadows fall 1.02 tiles east per tile of height (vanilla, measured): the
# flyer's shadow lies ~1.7 tiles east of the unit, on the floor.
# make_camera(w, h, cy, cx): canvas w x h (h in ground units: h / sqrt 2 on
# screen), centred on the point cy tiles up, cx east.
SHX = 1.02 * H_Z
CAMS = {
    "air": make_camera("cam_air", 4.4, 4.8, H_Z + 0.3, 0.0),
    "shadow": make_camera("cam_sh", 4.8, 3.4, 0.0, SHX),
    "death": make_camera("cam_death", 4.4, H_Z + 4.8, H_Z * 0.5 + 0.3, 0.0),
    "death_shadow": make_camera("cam_dsh", 4.8 + SHX, 3.4, 0.0, SHX * 0.5),
}


def use_cam(c):
    sc.camera = c["obj"]
    sc.render.resolution_x = int(round(c["w"] * FPX * SS))
    sc.render.resolution_y = int(round(c["h"] / G.SQ2 * FPX * SS))
    sc.render.resolution_percentage = 100


def write_canvas(fname, c):
    with open(os.path.join(OUT, fname), "w") as fh:
        fh.write("%g %g %g %d %g\n" % (c["w"], c["h"], c["cy"], FPX * SS, c["cx"]))


json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
json.dump({"height": H, "height_z": H_Z, "death_dirs": DEATH_DIRS, "scale": SCALE}, open(os.path.join(OUT, "meta.json"), "w"))


def set_pass(ps):
    CUR["pass"] = ps
    kind = "glow" if ps.startswith("glow") else ps
    G.set_pass(kind)
    D.apply_pass_lights(kind)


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
        sc.cycles.samples = SAMPLES if ps == "color" else max(24, SAMPLES // 4)
        for d in dirs(n_dir):
            for f in frames(anim):
                render(ps, anim, d, f, n_dir)
        print("PASS", ps, anim, flush=True)




def plain_names():
    for o in bpy.data.objects:
        n = o.name
        if n.startswith("Sphere") or n.startswith("Icosphere"):
            o.name = "Spark"
    for o in (bpy.data.objects.get("key"), bpy.data.objects.get("bounce"), bpy.data.objects.get("rim")):
        if o:
            o.name = {"key": "Sun (vanilla-matched, from the west, 44 deg)", "bounce": "Ground bounce",
                      "rim": "Rim (faint, behind right)"}.get(o.name, o.name)


def review(out_blend, out_dir):
    """Calm emberwing and a mad copy beside it, flying over Vulcanus basalt
    with their shadows on the ground, a Factorio camera (45 deg orthographic,
    as vanilla) and an orbit camera; packed .blend plus review renders."""
    set_pass("color")
    pose("run", 1)
    for sp in SPARKS:
        sp["o"].hide_render = True
    CALM = {"GLOW": 0.5, "HEAT": 0.0, "CRACKW": 0.9, "MOUTH": 0.15}
    MAD = {"GLOW": 0.95, "HEAT": 0.35, "CRACKW": 1.25, "MOUTH": 1.1}
    for k, v_ in CALM.items():
        set_knob(k, v_)
    plain_names()
    mats = {}

    def mad_mat(m):
        if m is None:
            return None
        if m.name not in mats:
            c = m.copy()
            c.name = m.name + " (mad)"
            for n in c.node_tree.nodes:
                if n.name in MAD:
                    n.outputs[0].default_value = MAD[n.name]
            mats[m.name] = c
        return mats[m.name]
    copies = {}

    def dup(o, parent):
        c = o.copy()
        if o.data is not None:
            c.data = o.data.copy()
            for i, slot in enumerate(c.material_slots):
                c.material_slots[i].material = mad_mat(slot.material)
        bpy.context.scene.collection.objects.link(c)
        c.parent = parent
        c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        c.name = o.name + " (mad)"
        copies[o] = c
        for ch in o.children:
            dup(ch, c)
        return c
    mad_root = dup(root, None)
    root.name = "Emberwing (calm)"
    root.location = (-1.9, 0.5, 0)
    mad_root.location = (1.9, -0.5, 0)
    root.rotation_euler = mad_root.rotation_euler = (0, 0, -2 * math.pi * 10 / N_DIR)
    for sp in SPARKS[:12]:
        c = copies.get(sp["o"])
        if c:
            c.hide_render = False
            c.hide_viewport = False
            life = sp["ph"]
            c.location = Vector((sp["x"] * (1 + 0.5 * life), -0.25 - life * 0.7, HB + sp["z"] - life * 0.45))
    bpy.context.view_layer.update()
    g = G.STATE["ground"]
    g.hide_render = False
    g.is_shadow_catcher = False
    g.name = "Ground (Vulcanus basalt)"
    gb = G.NB("Ground basalt")
    gv = gb.coords(1.0)
    gn = gb.noise(gv, 3.0, 6, 0.6)
    gb.set("Base Color", gb.ramp(gn.outputs["Fac"], [(0.3, G.hexc("#2a2421")), (0.7, G.hexc("#3d3430"))]))
    gb.set("Roughness", 0.85)
    gb.set("Normal", gb.bump(gb.noise(gv, 25.0, 5).outputs["Fac"], 0.4, 0.02))
    g.data.materials.clear()
    g.data.materials.append(gb.done())
    sc.render.film_transparent = False
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = D.SKY_STRENGTH
    D.RIG["rim"].energy = 0.9
    cam = CAMS["air"]["obj"]
    sc.camera = cam
    cam.name = "Factorio camera (45 deg orthographic, as vanilla)"
    cam.data.ortho_scale = 9.0
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1000
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    cam.location = up * (0.85 / G.SQ2) - fwd * 80 + Vector((1.2, 0, 0))
    for k in ("shadow", "death", "death_shadow"):
        bpy.data.objects.remove(CAMS[k]["obj"])
    oc = bpy.data.cameras.new("Orbit camera")
    oc.lens = 85
    oo = bpy.data.objects.new("Orbit camera (three-quarter close-up)", oc)
    sc.collection.objects.link(oo)
    target = Vector((-1.9, 0.5, H_Z + 0.05))
    oo.location = target + Vector((3.2, -2.7, 3.2))
    oo.rotation_euler = (target - oo.location).to_track_quat("-Z", "Y").to_euler()
    sc.cycles.samples = 192
    G.render_to(os.path.join(out_dir, "_review_factorio.png"))
    sc.camera = oo
    sc.render.resolution_x, sc.render.resolution_y = 1400, 1100
    G.render_to(os.path.join(out_dir, "_review_orbit.png"))
    # the mad one close up too
    target = Vector((1.9, -0.5, H_Z + 0.05))
    oo.location = target + Vector((3.2, -2.7, 3.2))
    oo.rotation_euler = (target - oo.location).to_track_quat("-Z", "Y").to_euler()
    G.render_to(os.path.join(out_dir, "_review_orbit_mad.png"))
    target = Vector((-1.9, 0.5, H_Z + 0.05))
    oo.location = target + Vector((3.2, -2.7, 3.2))
    oo.rotation_euler = (target - oo.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1000
    sc.cycles.samples = 24
    import review_fix
    review_fix.apply()
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)

if JOB != "death":
    write_canvas("canvas.txt", CAMS["air"])
    write_canvas("canvas-shadow.txt", CAMS["shadow"])
else:
    write_canvas("canvas.txt", CAMS["death"])
    write_canvas("canvas-shadow.txt", CAMS["death_shadow"])

if JOB == "look":
    # EXTRA: "dirs[:frames[:passes[:anim]]]", e.g. "0,4:0,4:color"
    ex = (EXTRA or "2,6").split(":")
    dirs = [int(x) for x in ex[0].split(",")]
    frs = [int(x) for x in ex[1].split(",")] if len(ex) > 1 and ex[1] else [0]
    pss = ex[2].split(",") if len(ex) > 2 and ex[2] else ["color", "glow", "glowcalm", "shadow"]
    an = ex[3] if len(ex) > 3 else "run"
    run_job(an, pss, lambda n: dirs, lambda a: frs)
elif JOB == "preview":
    run_job("run", ["color", "glow", "glowcalm", "shadow"], lambda n: (0, 2, 5, 10), lambda a: (0, 4))
    run_job("attack", ["color", "glow", "shadow"], lambda n: (2,), lambda a: (2, 3))
elif JOB == "death":
    run_job("death", ["color", "glow", "shadow"], lambda n: range(n), lambda a: range(ANIMS[a]))
elif JOB in ("run", "attack"):
    passes = ["color", "glow", "shadow"] + (["glowcalm"] if JOB == "run" else [])
    sel = [int(x) for x in EXTRA.split(",")] if EXTRA else None
    run_job(JOB, passes, (lambda n: sel) if sel else (lambda n: range(n)), lambda a: range(ANIMS[a]))
elif JOB == "review":
    review(EXTRA, OUT)
print("ALL_DONE")
