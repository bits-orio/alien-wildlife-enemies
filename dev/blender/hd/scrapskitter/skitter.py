# Scrap Skitter (Fulgora wave enemy), HD detail pass (see ../../HD-SPEC.md and
# ../../DETAIL-METHOD.md): one bent sheet of painted Fulgoran scrap (cobalt
# panel with gold-leaf glyphs, a crooked maroon nose plate welded on, a rusty
# patch riveted over a tear) on a gunmetal chassis and six jointed brass
# needle legs with rainbow-anodised joints and bolts, dragging a charged
# capacitor (aluminium can, a glass band over a violet core, screw terminals,
# striped cables up into the chassis).
#
#   blender -b -P skitter.py -- <out_dir> <job> [samples] [dirs]
# jobs: look (run f0, a few directions, colour + glow + shadow)
#       preview (run f0 at 4 directions, attack, corpse; all passes)
#       run | attack | corpse (16 directions, every frame, all passes)
#       review <blend_path> (save the packed review .blend, calm and mad)
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png and canvas.txt (cinder cpost
# convention, here copied as sk_cpost.py). Passes: color, glow (mad),
# glowcalm (calm), shadow.
import sys, os, math, random, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy, bmesh
from mathutils import Vector, Matrix, Quaternion, noise as mnoise
import sk_lib as L

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/skitter-hd"
JOB = argv[1] if len(argv) > 1 else "look"
SAMPLES = int(argv[2]) if len(argv) > 2 and argv[2].isdigit() else 160
FPX, SS = 128, 2            # sheet px per game tile (colour), raw supersampling
SCALE = float(os.environ.get("SK_SCALE", "1.7"))   # model units -> game tiles (old SIZE.skitter 1.35; the user chose "a bit smaller" than 1.9)
N_DIR = 16
ANIMS = {"run": 10, "attack": 8, "corpse": 1}
BODY_Z = 0.215
L1, L2 = 0.18, 0.26
os.makedirs(OUT, exist_ok=True) if JOB != "review" else None
sc = L.reset(SAMPLES)
# crisp: OIDN with albedo + normal guides (prefilter accurate) so texture is
# not smeared; no DOF, motion blur or bloom anywhere in the colour pass
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.render.use_motion_blur = False
S = L.S
rng = random.Random(7)


def lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# Palettes (HD-SPEC "Bright colour, never grey"): every surface carries a
# saturated hue; darkness only in cavities. SK_PAL picks one; A is the
# recommendation (vanilla Fulgoran scrap colours, pushed brighter).
PALETTES = {
    # A: cobalt plate, crimson nose, teal enamel chassis, violet anodised capacitor
    "A": dict(paint=("#1d3f96", "#2c58bc"), nose=("#86161a", "#a82820"), gold="#d09a26", primer="#a8401c",
              bare=("#b88a52", "#ecd2a0"), enamel=("#11605c", "#1c8a80"), dust="#8c5a6c",
              alu=("#4434b0", "#6a56d8", "#b8a8ff"), sleeve=("#a02a8c", "#f0d890"), rubber="#4a1420",
              steel="#c47038", cab=("#e0aa18", "#1a3a90"), cab2=("#2060d0", "#102a60"), brass=("#c08a26", "#f0c050")),
    # B: crimson plate, cobalt nose, bronze chassis, gold anodised capacitor
    "B": dict(paint=("#901c18", "#b8301e"), nose=("#1d3f96", "#2c58bc"), gold="#e0b030", primer="#c06020",
              bare=("#c09050", "#f0d8a8"), enamel=("#6a3c10", "#946018"), dust="#946850",
              alu=("#a87010", "#d89a20", "#ffe090"), sleeve=("#1d3f96", "#f0e0b0"), rubber="#3a1a10",
              steel="#d08a30", cab=("#e0aa18", "#6a1010"), cab2=("#d04010", "#401008"), brass=("#c89a30", "#f8d060")),
    # C: teal plate, orange nose, violet enamel chassis, magenta anodised capacitor
    "C": dict(paint=("#0e6e6a", "#18948a"), nose=("#c0501a", "#e06a20"), gold="#e0b030", primer="#a03018",
              bare=("#b88a52", "#ecd2a0"), enamel=("#3a1e80", "#5230a8"), dust="#7c6070",
              alu=("#901c80", "#b82ca0", "#ffb0f0"), sleeve=("#0e6e6a", "#f0e0a0"), rubber="#3a1040",
              steel="#c47038", cab=("#e0aa18", "#401870"), cab2=("#18a0a0", "#0a4040"), brass=("#c08a26", "#f0c050")),
}
PAL_KEY = os.environ.get("SK_PAL", "A")
PAL = PALETTES[PAL_KEY]
COBALT, COBALT_HI = lin(PAL["paint"][0]), lin(PAL["paint"][1])
MAROON, MAROON_HI = lin(PAL["nose"][0]), lin(PAL["nose"][1])
GOLD = lin(PAL["gold"])
PRIMER = lin(PAL["primer"])
STEEL_D, STEEL_L = lin(PAL["bare"][0]), lin(PAL["bare"][1])     # bare metal in chips: warm, never grey
RUST_D, RUST_L = lin("#5a1e08"), lin("#c05a18")
GUN, GUN_HI = lin(PAL["enamel"][0]), lin(PAL["enamel"][1])     # chassis and head enamel
DUST = lin(PAL["dust"])        # Fulgora's mauve grit, kept coloured
GRIME = lin("#1a0a08")
BRASS, BRASS_HI = lin(PAL["brass"][0]), lin(PAL["brass"][1])
TARNISH = lin("#6a4a14")
ALU_D, ALU_L, ALU_SCUFF = (lin(x) for x in PAL["alu"])
SLEEVE, STRIPE = lin(PAL["sleeve"][0]), lin(PAL["sleeve"][1])
RUBBER = lin(PAL["rubber"])
SMALL_METAL = lin(PAL["steel"])  # rivets, studs, needle tips, cage bars, antenna: copper/brass-toned
VIOLET = (0.55, 0.28, 1.0)
VIOLET_HOT = (0.78, 0.62, 1.0)
ARC_COL = (0.72, 0.8, 1.0)

CTRL = {}


def knob(g, name, v):
    n = g.n("ShaderNodeValue")
    n.name = name
    n.label = name
    n.outputs[0].default_value = v
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in CTRL.get(name, []):
        n.outputs[0].default_value = v


def displace(g, height):
    """Material displacement in object units along the normal; true
    micro-geometry on objects with adaptive subdivision (see ADAPTIVE)."""
    d = g.n("ShaderNodeDisplacement", {"Midlevel": 0.0, "Scale": 1.0})
    g.l(height, d.inputs["Height"])
    g.l(d.outputs[0], g.out.inputs["Displacement"])
    g.m.displacement_method = "BOTH"
    return d


def smix(g, fac, a, c):
    """scalar mix a + fac * (c - a)"""
    return g.math("ADD", g.math("MULTIPLY", fac, g.math("SUBTRACT", c, a)), a)


def clamp01(g, x):
    return g.math("MINIMUM", g.math("MAXIMUM", x, 0.0), 1.0)


def inv(g, x):
    return g.math("SUBTRACT", 1.0, x, clamp=True)


def up_facing(g, lo=0.4, hi=0.9):
    geo = g.n("ShaderNodeNewGeometry")
    sep = g.n("ShaderNodeSeparateXYZ")
    g.l(geo.outputs["Normal"], sep.inputs[0])
    return g.maprange(sep.outputs["Z"], lo, hi)


def voronoi(g, vec, scale, feature="F1"):
    v = g.n("ShaderNodeTexVoronoi", {"Scale": scale}, feature=feature)
    g.l(vec, v.inputs["Vector"])
    return v.outputs["Distance"]


_img = {}


def plate_tex(g):
    if "plate" not in _img:
        im = bpy.data.images.load(os.path.join(HERE, "plate_tex.png"))
        im.colorspace_settings.name = "Non-Color"
        _img["plate"] = im
    t = g.n("ShaderNodeTexImage")
    t.image = _img["plate"]
    t.interpolation = "Cubic"
    uv = g.n("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    g.l(uv.outputs[0], t.inputs[0])
    sep = g.n("ShaderNodeSeparateColor")
    g.l(t.outputs["Color"], sep.inputs[0])
    return sep.outputs[0], sep.outputs[1], sep.outputs[2]


def dirt_dust(g, col, co, cav_dist=0.035, dust_k=1.0):
    """AO grime in crevices, Fulgoran grit settled in cavities and on top
    faces. Returns (colour, dust mask)."""
    cav = g.ao(cav_dist)
    dirt = g.maprange(cav, 0.95, 0.35, 0.0, 1.0)
    col = g.mix(g.math("MULTIPLY", dirt, 0.75), col, GRIME)
    up = up_facing(g, 0.3, 0.95)
    dn = g.noise(18, 5, 0.65, co)
    dust = g.math("MAXIMUM", g.math("MULTIPLY", g.maprange(cav, 0.8, 0.45), 0.55),
                  g.math("MULTIPLY", up, g.maprange(dn, 0.58, 0.72, 0.0, 0.55)), clamp=True)
    dust = g.math("MULTIPLY", dust, dust_k)
    col = g.mix(dust, col, DUST)
    return col, dust


# ── materials ──────────────────────────────────────────────────────────────
def m_paint(name, paint, paint_hi, foil=0.5, rust_amt=0.5):
    """Painted Fulgoran scrap: enamel with gold-leaf glyphs (UV mask), chipped
    through primer to bare steel at the plate border ('edge') and in scattered
    nicks, scratches, rust blooms with pitting, grime and grit in the
    cavities. The holographic foil is an accent on hard edges only: the trim
    strip (UV mask) is holo foil tape and the bevelled plate border carries an
    angle-shifting film; the flat paint stays paint (form first)."""
    foil *= float(os.environ.get("SK_FOIL", "1"))
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    gr, tr, groove = plate_tex(g)
    edge = g.attr("edge")
    near = g.maprange(edge, 0.002, 0.028, 1.0, 0.0)
    var = g.noise(5.0, 4, 0.55, co)
    pc = g.mix(g.maprange(var, 0.3, 0.75), paint, paint_hi)
    # faded sun-bleached patches
    pc = g.mix(g.maprange(g.noise(2.2, 3, 0.5, co), 0.55, 0.8, 0.0, 0.25), pc, g.hsv(pc, 0.5, 0.8, 1.15))
    # gold leaf, worn
    leafw = g.maprange(g.noise(38, 5, 0.65, co), 0.28, 0.42)
    leaf = g.math("MULTIPLY", g.maprange(gr, 0.3, 0.6), leafw, clamp=True)
    tape = g.math("MULTIPLY", g.maprange(tr, 0.3, 0.6), g.maprange(g.noise(30, 5, 0.65, co), 0.25, 0.38), clamp=True)
    pc = g.mix(leaf, pc, GOLD)
    # chips: a primer ring, then bare steel in the middle of the chip
    cn = g.noise(42, 6, 0.65, co)
    border = g.math("MULTIPLY", near, g.maprange(cn, 0.43, 0.52), clamp=True)
    nicks = g.math("MULTIPLY", g.maprange(g.noise(85, 3, 0.5, co), 0.71, 0.75), 0.9)
    # flaking: big irregular patches where the enamel has let go
    flake = g.maprange(g.noise(7.0, 8, 0.7, co, dist=0.8), 0.575, 0.6)
    scr = g.maprange(g.noise(2.4, 12, 0.75, g.coords("Object", False, (1.0, 7.0, 1.0))), 0.536, 0.543, 0.0, 0.6)
    scr = g.math("MULTIPLY", scr, g.maprange(g.noise(3.0, 2, 0.5, co), 0.5, 0.65))
    chips = g.math("MAXIMUM", g.math("MAXIMUM", border, nicks), g.math("MULTIPLY", scr, 0.7), clamp=True)
    chips = g.math("MAXIMUM", chips, flake, clamp=True)
    core = g.math("MAXIMUM", g.math("MULTIPLY", near, g.maprange(cn, 0.46, 0.56)),
                  g.math("MULTIPLY", g.maprange(g.noise(85, 3, 0.5, co), 0.73, 0.76), 0.9), clamp=True)
    core = g.math("MAXIMUM", core, g.maprange(g.noise(7.0, 8, 0.7, co, dist=0.8), 0.595, 0.62), clamp=True)
    core = g.math("MAXIMUM", core, g.math("MULTIPLY", scr, 0.85), clamp=True)
    steel = g.mix(g.noise(30, 4, 0.5, co), STEEL_D, STEEL_L)
    col = g.mix(chips, pc, PRIMER)
    col = g.mix(core, col, steel)
    # rust: blooms out of the chips and in patches, with pits
    rn = g.noise(4.5, 8, 0.66, co, dist=0.4)
    rust = g.maprange(rn, 0.62 - 0.1 * rust_amt, 0.65 - 0.1 * rust_amt)
    rust = g.math("MAXIMUM", rust, g.math("MULTIPLY", core, g.maprange(g.noise(20, 4, 0.6, co), 0.45, 0.6)), clamp=True)
    rust_col = g.mix(g.noise(16, 6, 0.6, co), RUST_D, RUST_L)
    pits = g.maprange(voronoi(g, co, 140.0), 0.0, 0.22, 1.0, 0.0)
    rust_col = g.mix(g.math("MULTIPLY", pits, 0.7), rust_col, lin("#1e0c06"))
    col = g.mix(rust, col, rust_col)
    # a rusty halo staining the paint around the rust
    halo = g.math("SUBTRACT", g.maprange(rn, 0.54 - 0.1 * rust_amt, 0.64 - 0.1 * rust_amt), rust, clamp=True)
    col = g.mix(g.math("MULTIPLY", halo, 0.45), col, lin("#6b3a1e"), "MULTIPLY")
    # grime: mottled darkening, and streaks running down the slopes (across
    # the spine, the plate's fall line) from the rust
    mott = g.maprange(g.noise(3.5, 6, 0.6, co), 0.35, 0.75, 0.0, 0.4)
    col = g.mix(mott, col, g.mix(0.5, col, GRIME), "MIX")
    st = g.maprange(g.noise(4.0, 6, 0.6, g.coords("Object", False, (1.0, 14.0, 1.0))), 0.55, 0.75)
    st = g.math("MULTIPLY", st, g.maprange(rn, 0.45, 0.62))
    col = g.mix(g.math("MULTIPLY", st, 0.6), col, lin("#3a1c0c"), "MULTIPLY")
    col, dust = dirt_dust(g, col, co, 0.035, float(os.environ.get("SK_DUST", "0.35")))
    clean = g.math("MULTIPLY", g.math("MULTIPLY", inv(g, chips), inv(g, rust)), inv(g, g.math("MULTIPLY", dust, 1.6)), clamp=True)
    paint_clean = g.math("MULTIPLY", clean, inv(g, leaf))
    # holographic foil: a hue sweep by angle and direction, only at grazing
    # angles and only on clean paint (an accent, not a coat over the form)
    lip = g.math("MULTIPLY", g.maprange(edge, 0.0015, 0.007, 1.0, 0.0), inv(g, chips), clamp=True)
    holo = g.math("MAXIMUM", g.math("MULTIPLY", tape, inv(g, rust)), g.math("MULTIPLY", lip, foil), clamp=True)
    if foil > 0:
        fac = L.hue_drive(g, 1.2, 0.9, 0.8, 2.0)
        spec = g.ramp(fac, L.SPECTRUM)
        col = g.mix(holo, col, g.hsv(spec, 0.5, 0.95, 0.62))
        g.set("Thin Film Thickness", g.math("MULTIPLY", holo, g.maprange(g.noise(3.0, 3, 0.5, co), 0.3, 0.7, 280.0, 520.0)))
        g.set("Thin Film IOR", 1.6)
    g.set("Base Color", col)
    metal = g.math("MAXIMUM", g.math("MULTIPLY", core, inv(g, rust)), g.math("MULTIPLY", leaf, 0.6))
    metal = g.math("MAXIMUM", metal, g.math("MULTIPLY", holo, 0.95))
    g.set("Metallic", metal)
    rough = g.maprange(g.noise(12, 4, 0.6, co), 0.35, 0.65, 0.52, 0.78)
    rough = smix(g, leaf, rough, 0.3)
    rough = smix(g, holo, rough, 0.16)
    rough = smix(g, core, rough, g.maprange(g.noise(40, 3, 0.5, co), 0.3, 0.7, 0.16, 0.4))
    rough = smix(g, rust, rough, 0.9)
    rough = smix(g, dust, rough, 0.95)
    g.set("Roughness", rough)
    g.set("Specular IOR Level", float(os.environ.get("SK_SPEC", "0.12")))
    g.set("Coat Weight", g.math("MULTIPLY", paint_clean, float(os.environ.get("SK_COAT", "0.06"))))
    g.set("Coat Roughness", 0.22)
    # relief: paint thickness step at chips, raised leaf, pressed groove,
    # rust swelling with pits, hammer dings
    h = g.math("MULTIPLY", chips, -0.35)
    h = g.math("ADD", h, g.math("MULTIPLY", core, -0.25))
    h = g.math("ADD", h, g.math("MULTIPLY", leaf, 0.12))
    h = g.math("ADD", h, g.math("MULTIPLY", g.maprange(groove, 0.1, 0.9), -1.2))
    h = g.math("ADD", h, g.math("MULTIPLY", rust, g.math("ADD", 0.25, g.math("MULTIPLY", pits, -0.5))))
    h = g.math("ADD", h, g.math("MULTIPLY", tape, 0.1))
    h = g.math("ADD", h, g.math("MULTIPLY", g.noise(9, 3, 0.5, co), 0.25))
    # fine: orange-peel enamel and grain (a separate, shorter bump)
    fine = g.math("ADD", g.math("MULTIPLY", g.noise(260, 3, 0.6, co), 0.6), g.math("MULTIPLY", pits, -0.4))
    nrm = g.bump(h, 0.45, 0.004)
    # real relief (adaptive displacement): the enamel's thickness at chips and
    # flakes, the pressed groove, swollen pitted rust, raised leaf and tape
    hd = g.math("ADD", g.math("MULTIPLY", chips, -0.0016), g.math("MULTIPLY", core, -0.0008))
    hd = g.math("ADD", hd, g.math("MULTIPLY", g.maprange(groove, 0.1, 0.9), -0.003))
    hd = g.math("ADD", hd, g.math("MULTIPLY", rust, g.math("ADD", 0.0009, g.math("MULTIPLY", pits, -0.0014))))
    hd = g.math("ADD", hd, g.math("MULTIPLY", g.math("MAXIMUM", leaf, tape), 0.0003))
    displace(g, hd)
    g.set("Normal", g.bump(fine, 0.18, 0.0008, nrm))
    return m


def m_rusty(name):
    """Bare sheet steel gone to rust (vanilla scrap's orange-brown sheets)."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    edge = g.attr("edge")
    near = g.maprange(edge, 0.002, 0.02, 1.0, 0.0)
    rn = g.noise(7, 8, 0.7, co, dist=0.6)
    col = g.ramp(rn, [(0.3, RUST_D), (0.55, lin("#7a3814")), (0.75, RUST_L)])
    steel = g.mix(g.noise(30, 4, 0.5, co), STEEL_D, STEEL_L)
    bare = g.math("MAXIMUM", g.maprange(g.noise(11, 6, 0.6, co), 0.62, 0.68),
                  g.math("MULTIPLY", near, g.maprange(g.noise(40, 4, 0.6, co), 0.45, 0.55)), clamp=True)
    col = g.mix(bare, col, steel)
    pits = g.maprange(voronoi(g, co, 120.0), 0.0, 0.25, 1.0, 0.0)
    col = g.mix(g.math("MULTIPLY", pits, inv(g, bare)), col, lin("#24100a"))
    col, dust = dirt_dust(g, col, co)
    g.set("Base Color", col)
    g.set("Metallic", g.math("MULTIPLY", bare, 0.9))
    g.set("Roughness", smix(g, bare, 0.85, 0.36))
    h = g.math("ADD", g.math("MULTIPLY", rn, 0.4), g.math("MULTIPLY", pits, -0.4))
    g.set("Normal", g.bump(h, 0.4, 0.004))
    displace(g, g.math("ADD", g.math("MULTIPLY", rn, 0.0016), g.math("MULTIPLY", pits, -0.0013)))
    return m


def m_gun(name, col=GUN, hi=GUN_HI, wear=1.0):
    """Chassis enamel (palette colour, never grey), worn to warm bare metal on edges."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    c = g.mix(g.maprange(g.noise(8, 6, 0.6, co), 0.3, 0.7), col, hi)
    e = g.edge(0.006, 0.7, 0.98)
    ew = g.math("MULTIPLY", g.math("MULTIPLY", e, g.maprange(g.noise(40, 4, 0.6, co), 0.38, 0.5)), wear, clamp=True)
    c = g.mix(ew, c, STEEL_L)
    rust = g.maprange(g.noise(6, 8, 0.65, co), 0.66, 0.71)
    c = g.mix(rust, c, g.mix(g.noise(16, 4, 0.6, co), RUST_D, RUST_L))
    c, dust = dirt_dust(g, c, co, 0.03)
    g.set("Base Color", c)
    g.set("Metallic", g.mixf(rust, g.mixf(ew, 0.55, 0.95), 0.1))
    g.set("Roughness", g.mixf(dust, g.mixf(rust, g.mixf(ew, 0.42, 0.28), 0.85), 0.92))
    pits = g.maprange(voronoi(g, co, 110.0), 0.0, 0.2, 1.0, 0.0)
    h = g.math("ADD", g.math("MULTIPLY", g.noise(22, 4, 0.6, co), 0.25), g.math("MULTIPLY", rust, 0.3))
    nrm = g.bump(h, 0.3, 0.004)
    displace(g, g.math("ADD", g.math("MULTIPLY", pits, -0.0009), g.math("MULTIPLY", rust, 0.0007)))
    fine = g.math("ADD", g.math("MULTIPLY", g.noise(240, 3, 0.6, co), 0.5), g.math("MULTIPLY", pits, -0.5))
    g.set("Normal", g.bump(fine, 0.2, 0.0008, nrm))
    return m


def m_brass(name, rings=9.0):
    """Brass tube: machined ring grooves along its length (UV v), scratches
    running along it, tarnish patches that are rougher and slightly raised,
    pitting, bright worn high spots, AO grime at the joints."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    uv = g.n("ShaderNodeUVMap").outputs[0]
    sep = g.n("ShaderNodeSeparateXYZ")
    g.l(uv, sep.inputs[0])
    v = sep.outputs[1]
    c = g.mix(g.maprange(g.noise(10, 4, 0.5, co), 0.3, 0.7), BRASS, BRASS_HI)
    tn = g.maprange(g.noise(7, 6, 0.6, co), 0.45, 0.72, 0.0, 0.8)
    c = g.mix(tn, c, TARNISH)
    # ring grooves: narrow dark bands
    ring = g.maprange(g.math("SINE", g.math("MULTIPLY", v, rings * 6.2832)), 0.9, 0.99)
    if rings == 0:
        ring = g.math("MULTIPLY", v, 0.0)
    c = g.mix(g.math("MULTIPLY", ring, 0.6), c, lin("#2a1c0a"))
    # scratches along the tube
    scr = g.maprange(g.noise(3.0, 10, 0.75, g.coords("Object", False, (30.0, 30.0, 1.0))), 0.535, 0.545, 0.0, 0.8)
    c = g.mix(g.math("MULTIPLY", scr, inv(g, tn)), c, lin("#f0c870"))
    pits = g.maprange(voronoi(g, co, 160.0), 0.0, 0.2, 1.0, 0.0)
    c = g.mix(g.math("MULTIPLY", pits, g.math("ADD", 0.2, tn)), c, lin("#1a1208"))
    cav = g.ao(0.025)
    c = g.mix(g.maprange(cav, 0.95, 0.4, 0.0, 0.85), c, lin("#120d06"))
    g.set("Base Color", c)
    g.set("Metallic", 1.0)
    g.set("Roughness", g.mixf(tn, g.maprange(g.noise(25, 3, 0.5, co), 0.3, 0.7, 0.2, 0.32), 0.55))
    h = g.math("ADD", g.math("MULTIPLY", ring, -0.8), g.math("MULTIPLY", tn, 0.15))
    nrm = g.bump(h, 0.5, 0.002)
    displace(g, g.math("ADD", g.math("MULTIPLY", ring, -0.0011), g.math("MULTIPLY", pits, -0.0005)))
    fine = g.math("ADD", g.math("MULTIPLY", g.noise(300, 3, 0.6, co), 0.5), g.math("MULTIPLY", pits, -0.6))
    fine = g.math("ADD", fine, g.math("MULTIPLY", scr, -0.4))
    g.set("Normal", g.bump(fine, 0.25, 0.0006, nrm))
    return m


def m_neo(name, value=0.8):
    """Rainbow-anodised (neochrome) metal: joints, bolts, sleeves. Hue moves
    with the angle; worn to steel on the edges."""
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    fac = L.hue_drive(g, 0.9, 1.0, 0.5, 1.6)
    neo = g.hsv(g.ramp(fac, L.NEOCHROME), 0.5, 0.9, value)
    e = g.edge(0.004, 0.75, 0.98)
    ew = g.math("MULTIPLY", e, g.maprange(g.noise(50, 4, 0.6, co), 0.4, 0.55), clamp=True)
    c = g.mix(ew, neo, STEEL_L)
    cav = g.ao(0.02)
    c = g.mix(g.maprange(cav, 0.95, 0.4, 0.0, 0.85), c, GRIME)
    g.set("Base Color", c)
    g.set("Metallic", 1.0)
    g.set("Roughness", g.mixf(ew, 0.2, 0.32))
    g.set("Thin Film Thickness", g.maprange(g.noise(2.5, 3, 0.5, co), 0.3, 0.7, 300.0, 650.0))
    g.set("Thin Film IOR", 1.8)
    pits = g.maprange(voronoi(g, co, 180.0), 0.0, 0.2, 1.0, 0.0)
    g.set("Normal", g.bump(g.math("ADD", g.math("MULTIPLY", g.noise(320, 3, 0.6, co), 0.4), g.math("MULTIPLY", pits, -0.5)), 0.25, 0.0006))
    return m


def m_steel(name, col=None, rough=0.3):
    col = col or SMALL_METAL
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    c = g.mix(g.noise(20, 4, 0.5, co), tuple(x * 0.7 for x in col), col)
    c = g.mix(g.maprange(g.ao(0.02), 0.95, 0.4, 0.0, 0.85), c, GRIME)
    g.set("Base Color", c)
    g.set("Metallic", 1.0)
    g.set("Roughness", rough)
    return m


def m_alu(name):
    """Capacitor can: brushed aluminium, scuffed, dented, with grime."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    brushed = g.noise(3.0, 10, 0.7, g.coords("Object", False, (40.0, 1.0, 40.0)))
    c = g.mix(g.maprange(brushed, 0.35, 0.65), ALU_D, ALU_L)
    sc_ = g.maprange(g.noise(60, 3, 0.5, co), 0.66, 0.72)
    c = g.mix(sc_, c, ALU_SCUFF)
    c, dust = dirt_dust(g, c, co, 0.03)
    g.set("Base Color", c)
    g.set("Metallic", 1.0)
    g.set("Roughness", g.mixf(dust, g.maprange(brushed, 0.3, 0.7, 0.26, 0.4), 0.9))
    g.set("Normal", g.bump(g.math("MULTIPLY", brushed, 0.3), 0.2, 0.003))
    return m


def m_sleeve(name):
    """Capacitor sleeve: violet PVC wrap with a pale polarity stripe, torn
    and scuffed to the aluminium."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    sep = g.n("ShaderNodeSeparateXYZ")
    g.l(co, sep.inputs[0])
    stripe = g.maprange(sep.outputs["X"], 0.032, 0.04)       # one side of the can
    c = g.mix(stripe, SLEEVE, STRIPE)
    # printed minus signs on the stripe
    dash = g.math("MULTIPLY", stripe, g.maprange(g.math("SINE", g.math("MULTIPLY", sep.outputs["Y"], 160.0)), 0.6, 0.8))
    c = g.mix(g.math("MULTIPLY", dash, 0.8), c, lin("#2a2430"))
    tear = g.maprange(g.noise(14, 6, 0.65, co), 0.64, 0.68)
    c = g.mix(tear, c, ALU_L)
    c, dust = dirt_dust(g, c, co, 0.03)
    g.set("Base Color", c)
    g.set("Metallic", g.math("MULTIPLY", tear, 0.95))
    g.set("Roughness", g.mixf(tear, 0.32, 0.3))
    g.set("Coat Weight", g.math("MULTIPLY", inv(g, tear), 0.5))
    g.set("Coat Roughness", 0.12)
    g.set("Normal", g.bump(g.math("MULTIPLY", tear, -1.0), 0.3, 0.003))
    return m


def m_glass(name):
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    g.set("Base Color", (0.86, 0.8, 1.0))
    g.set("Transmission Weight", 1.0)
    g.set("IOR", 1.47)
    smudge = g.maprange(g.noise(9, 5, 0.6, co), 0.5, 0.75, 0.04, 0.3)
    g.set("Roughness", smudge)
    return m


def m_core(name):
    """The charge: violet plasma core with brighter striations."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    sep = g.n("ShaderNodeSeparateXYZ")
    g.l(co, sep.inputs[0])
    st = g.maprange(g.noise(30, 4, 0.6, g.coords("Object", False, (1.0, 0.25, 1.0))), 0.35, 0.75, 0.55, 1.4)
    k = knob(g, "CORE", 1.0)
    hot = knob(g, "CORE_HOT", 0.0)
    col = g.mix(hot, VIOLET, VIOLET_HOT)
    g.set("Base Color", (0.05, 0.03, 0.08))
    g.set("Roughness", 0.4)
    g.set("Emission Color", col)
    g.set("Emission Strength", g.math("MULTIPLY", st, k))
    return m


def m_eye(name):
    m, g = L.new_mat(name)
    fr = g.n("ShaderNodeLayerWeight", {"Blend": 0.35})
    core = g.math("SUBTRACT", 1.0, fr.outputs["Facing"], clamp=True)
    k = knob(g, "EYE", 1.0)
    g.set("Base Color", (0.03, 0.02, 0.05))
    g.set("Roughness", 0.06)
    g.set("Coat Weight", 1.0)
    g.set("Emission Color", VIOLET)
    g.set("Emission Strength", g.math("MULTIPLY", g.maprange(core, 0.2, 0.9, 0.3, 1.0), k))
    return m


def m_weld(name):
    """Weld bead: dark steel with heat-tint bands (straw, bronze, blue)."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    n = g.noise(25, 4, 0.6, co)
    temper = g.ramp(n, [(0.25, lin("#6a3a20")), (0.4, lin("#d0a050")), (0.5, lin("#9a4a8a")), (0.6, lin("#3a6ac0")), (0.75, lin("#8a5a30"))])
    c = g.mix(g.maprange(g.ao(0.015), 0.95, 0.4, 0.0, 0.8), temper, GRIME)
    g.set("Base Color", c)
    g.set("Metallic", 0.9)
    g.set("Roughness", 0.42)
    g.set("Normal", g.bump(g.noise(120, 3, 0.5, co), 0.5, 0.002))
    return m


def m_rubber(name):
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    c, _ = dirt_dust(g, RUBBER, co, 0.02)
    g.set("Base Color", c)
    g.set("Roughness", 0.72)
    return m


def m_arc(name):
    m, g = L.new_mat(name)
    k = knob(g, "ARC", 9.0)
    g.set("Base Color", (0.6, 0.65, 0.9))
    g.set("Emission Color", ARC_COL)
    g.set("Emission Strength", k)
    return m


M = {
    "paint": m_paint("Plate_Cobalt", COBALT, COBALT_HI, foil=0.3, rust_amt=0.62),
    "nose": m_paint("Plate_Maroon", MAROON, MAROON_HI, foil=0.32, rust_amt=0.6),
    "patch": m_rusty("Patch_RustySteel"),
    "gun": m_gun("Chassis_Enamel"),
    "brass": m_brass("Legs_Brass", rings=3.0),
    "brass_m": m_brass("Mandibles_Brass", rings=0),
    "neo": m_neo("Joints_Neochrome"),
    "steel": m_steel("SmallParts_Copper"),
    "alu": m_alu("Capacitor_Aluminium"),
    "sleeve": m_sleeve("Capacitor_Sleeve"),
    "glass": m_glass("Capacitor_Glass"),
    "core": m_core("Capacitor_Core"),
    "eye": m_eye("Eye_Lens"),
    "weld": m_weld("Weld_Bead"),
    "rubber": m_rubber("Rubber"),
    "arc": m_arc("Spark_Arc"),
    "cab_y": L.cable("Cable_Striped", lin(PAL["cab"][0]), lin(PAL["cab"][1]), 16.0),
    "cab_b": L.cable("Cable_Plain", lin(PAL["cab2"][0]), lin(PAL["cab2"][1]), 10.0),
}


# ── geometry helpers ───────────────────────────────────────────────────────
def grid_shell(name, nu, nv, fn, mat, parent, thick=0.012, bev=0.0035, uv=(0.0, 0.0, 1.0, 1.0), bev_angle=40):
    """A plate from fn(u, v) -> xyz over [0,1]^2, with UVs in rect `uv` and a
    point attribute 'edge' = distance along the surface to the plate border;
    solidified (thickness below the surface) and bevelled."""
    P = [[Vector(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    INF = 1e9
    D = [[0.0 if i in (0, nu) or j in (0, nv) else INF for i in range(nu + 1)] for j in range(nv + 1)]
    nb = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))
    order = [(i, j) for j in range(nv + 1) for i in range(nu + 1)]
    for _ in range(3):
        for seq in (order, order[::-1]):
            for i, j in seq:
                for di, dj in nb:
                    a, b = i + di, j + dj
                    if 0 <= a <= nu and 0 <= b <= nv:
                        d = D[b][a] + (P[b][a] - P[j][i]).length
                        if d < D[j][i]:
                            D[j][i] = d
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    ef = bm.verts.layers.float.new("edge")
    V = [[None] * (nu + 1) for _ in range(nv + 1)]
    for j in range(nv + 1):
        for i in range(nu + 1):
            v = bm.verts.new(P[j][i])
            v[ef] = D[j][i]
            V[j][i] = v
    u0, v0, u1, v1 = uv
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uvl].uv = (u0 + (u1 - u0) * a / nu, v0 + (v1 - v0) * b / nv)
    o = L.mesh_obj(name, bm, mat, parent)
    if thick:
        s = o.modifiers.new("solid", "SOLIDIFY")
        s.thickness = thick
        s.offset = -1.0
        s.use_even_offset = True
        s.use_quality_normals = True
    if bev:
        L.bevel(o, bev, 2, bev_angle)
    return o


def lathe(name, prof, mat, parent, seg=32, axis_mat=None):
    """Revolve profile [(r, y)] around the local Y axis (UV: u around, v along)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rings = []
    for r, y in prof:
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ring.append(bm.verts.new((r * math.cos(a), y, r * math.sin(a))))
        rings.append(ring)
    n = len(prof)
    for i in range(n - 1):
        for k in range(seg):
            f = bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][(k + 1) % seg], rings[i][(k + 1) % seg]))
            for lp, (a, b) in zip(f.loops, ((k, i), (k, i + 1), (k + 1, i + 1), (k + 1, i))):
                lp[uvl].uv = (a / seg, b / (n - 1))
    if prof[0][0] > 1e-4:
        bm.faces.new(list(reversed(rings[0])))
    if prof[-1][0] > 1e-4:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = L.mesh_obj(name, bm, mat, parent)
    return o


def hexbolt(name, loc, normal, mat, parent, r=0.009, h=0.007):
    o = L.add_cyl(name, r, h, (0, 0, 0), mat, seg=6, parent=parent, bev=0.0015)
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized())
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = q
    o.location = Vector(loc) + Vector(normal).normalized() * h * 0.4
    return o


def rivet(name, loc, normal, mat, parent, r=0.0085):
    o = L.add_sphere(name, r, (0, 0, 0), mat, parent, seg=12, rings=6, scale=(1, 1, 0.55))
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized())
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = q
    o.location = Vector(loc)
    return o


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ── the plate ──────────────────────────────────────────────────────────────
DENTS = [(0.085, -0.04, 0.045, -0.011), (-0.11, 0.09, 0.035, -0.008), (0.14, 0.12, 0.05, -0.013),
         (-0.05, -0.15, 0.03, -0.006), (0.03, 0.05, 0.025, -0.005)]


def plate_z(x, y):
    """Bent sheet: a V crease along the spine, flanks rolled down, arched
    along its length, twisted, dented."""
    ax = math.sqrt(x * x + 0.006 ** 2)
    z = 0.105 - 0.62 * ax - 2.2 * max(0.0, ax - 0.12) ** 2
    z -= 0.55 * y * y
    z += 0.22 * x * y                   # twist: one diagonal corner up
    # a bent corner (hard fold): the front right corner is bent down along a
    # diagonal line; softplus keeps the fold crisp but not a knife edge
    for px, py, dx, dy, k in ((0.07, 0.205, 0.7071, -0.7071, -0.5),):
        sd = (x - px) * dy - (y - py) * dx        # < 0 on the corner side
        z += k * 0.5 * (math.sqrt(sd * sd + 0.004 ** 2) - sd)
    for dx, dy, r, dz in DENTS:
        z += dz * math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (r * r))
    return z


def plate_n(x, y):
    e = 0.002
    dzx = (plate_z(x + e, y) - plate_z(x - e, y)) / (2 * e)
    dzy = (plate_z(x, y + e) - plate_z(x, y - e)) / (2 * e)
    return Vector((-dzx, -dzy, 1)).normalized()


def tear_rear(u):
    """Rear edge bitten off at the right corner, jagged."""
    t = smoothstep(0.62, 1.0, u)
    jag = 0.011 * mnoise.noise(Vector((u * 9.0, 0.3, 0.7))) + 0.006 * mnoise.noise(Vector((u * 23.0, 1.3, 0.2)))
    return 0.07 * t + jag * (0.3 + t)


def tear_side(v):
    t = 1 - smoothstep(0.0, 0.42, v)
    jag = 0.008 * mnoise.noise(Vector((2.1, v * 14.0, 0.4)))
    return 0.035 * t * t + jag * t


Y_REAR, Y_FRONT = -0.255, 0.205


def main_plate_fn(u, v):
    hw = 0.215 * (1 - 0.1 * v)
    xl = -hw + 0.004 * mnoise.noise(Vector((0.5, v * 11.0, 2.0)))
    xr = hw - tear_side(v)
    y0 = Y_REAR + tear_rear(u)
    y = y0 + (Y_FRONT - y0) * v
    x = xl + (xr - xl) * u
    z = plate_z(x, y)
    # the rear lip curls up (a bent edge), pulled forward a little
    c = 1 - smoothstep(0.0, 0.16, v)
    z += 0.05 * c * c
    y += 0.012 * c * c
    return (x, y, z)


def nose_fn(u, v):
    """The maroon nose plate, welded on crooked over the front of the main
    plate and bent down over the head."""
    y = 0.165 + 0.15 * v
    hw = 0.17 - 0.075 * v * v
    x = (u - 0.5) * 2 * hw
    a = math.radians(-5)
    x, y = x * math.cos(a) - (y - 0.2) * math.sin(a), 0.2 + x * math.sin(a) + (y - 0.2) * math.cos(a)
    z = plate_z(x * 0.92, min(y, 0.2)) + 0.012 - 1.3 * max(0.0, y - 0.2) ** 2 - 0.12 * max(0.0, y - 0.2)
    # dented front-left corner, bent down
    z -= 0.03 * smoothstep(0.6, 1.0, v) * smoothstep(0.0, -0.12, x)
    return (x, y, z)


def patch_fn(u, v):
    """A rusty patch riveted over a hole at the rear left."""
    a = math.radians(-9)
    lx, ly = (u - 0.5) * 0.15, (v - 0.5) * 0.13
    x = -0.105 + lx * math.cos(a) - ly * math.sin(a)
    y = -0.135 + lx * math.sin(a) + ly * math.cos(a)
    return (x, y, plate_z(x, y) + 0.011 + 0.02 * (1 - smoothstep(0.0, 0.3, v)) ** 2 * 0.0)


root = L.empty("Skitter")
body = L.empty("Body", root)
S["root"], S["body"] = root, body

PLATE = grid_shell("Plate", 44, 48, main_plate_fn, M["paint"], body, thick=0.012, bev=0.0035, uv=(0.0, 0.0, 0.5, 1.0))
NOSE = grid_shell("NosePlate", 30, 22, nose_fn, M["nose"], body, thick=0.011, bev=0.0035, uv=(0.5, 0.0, 1.0, 1.0))
PATCH = grid_shell("Patch", 14, 12, patch_fn, M["patch"], body, thick=0.008, bev=0.0025)

# weld bead along the nose plate's rear edge (rippled)
wpts = []
for i in range(13):
    u = i / 12
    p = Vector(nose_fn(u, 0.0))
    wpts.append(p + Vector((0, -0.002, 0.002)))
L.sweep("WeldBead", wpts, lambda t: 0.0055 * (1 + 0.22 * math.sin(t * 190)), M["weld"], body, n=140, sides=8, flat=0.7)
# a short weld on the torn side, tacked
for k, v in enumerate((0.08, 0.2, 0.32)):
    p = Vector(main_plate_fn(1.0, v))
    L.add_sphere("WeldTack%d" % k, 0.007, p + Vector((-0.004, 0, 0.002)), M["weld"], body, seg=10, rings=6, scale=(1.0, 1.6, 0.6))

# rivets along both long edges and across the nose plate
RIVETS = []
for side in (-1, 1):
    for k in range(7):
        y = -0.17 + k * 0.052
        if side > 0 and y < -0.08:
            continue                     # torn away there
        hw = 0.215 * (1 - 0.1 * (y - Y_REAR) / (Y_FRONT - Y_REAR))
        x = side * (hw - 0.024)
        p = Vector((x, y, plate_z(x, y)))
        RIVETS.append(rivet("Rivet_%d_%d" % (side, k), p + plate_n(x, y) * 0.001, plate_n(x, y), M["steel"], body))
for k in range(5):
    u = 0.12 + 0.19 * k
    p = Vector(nose_fn(u, 0.75))
    RIVETS.append(rivet("NoseRivet_%d" % k, p, Vector((0, 0.3, 1)), M["neo"], body, r=0.0075))
for k, (u, v) in enumerate(((0.08, 0.1), (0.92, 0.1), (0.08, 0.9), (0.92, 0.9))):
    p = Vector(patch_fn(u, v))
    RIVETS.append(rivet("PatchRivet_%d" % k, p, plate_n(p.x, p.y), M["steel"], body, r=0.0075))

# ── chassis, head, mandibles ───────────────────────────────────────────────
L.add_box("Chassis_Spine", (0.12, 0.38, 0.05), (0, -0.01, 0.005), M["gun"], parent=body, bev=0.008)
L.add_sphere("Chassis_Belly", 1.0, (0, -0.02, -0.03), M["gun"], body, seg=24, rings=12, scale=(0.095, 0.17, 0.05))
for side in (-1, 1):
    L.add_box("Chassis_Rail%d" % side, (0.018, 0.34, 0.022), (side * 0.07, -0.01, 0.022), M["gun"], parent=body, bev=0.004)
HIP_Y = (0.12, 0.0, -0.12)
LEGS = []
for side in (-1, 1):
    for k, hy in enumerate(HIP_Y):
        ar = math.radians((40, 90, 140)[k])
        rr = (0.43, 0.47, 0.44)[k]
        base = Vector((side * 0.075, hy, -0.012))
        foot = Vector((side * rr * math.sin(ar), rr * math.cos(ar) * 0.95 - 0.02, 0.0))
        dxy = Vector((foot.x - base.x, foot.y - base.y, 0)).normalized()
        # a fixed coxa runs out under the plate's flank; the femur hinges at its end
        hip = base + dxy * 0.115 + Vector((0, 0, -0.045))
        LEGS.append({"side": side, "k": k, "hip": hip, "foot": foot})
        L.add_box("HipBracket_%d_%d" % (side, k), (0.036, 0.04, 0.034), (side * 0.072, hy, -0.004), M["gun"], parent=body, bev=0.005)
        L.sweep("Coxa_%d_%d" % (side, k), [base, base.lerp(hip, 0.5) + Vector((0, 0, -0.004)), hip], lambda t: 0.016 - 0.003 * t,
                M["gun"], body, n=10, sides=10)
        L.add_torus("Coxa_Ring_%d_%d" % (side, k), 0.0155, 0.004, (0, 0, 0), M["brass"], body, seg=16, rseg=6)
        ring = bpy.data.objects["Coxa_Ring_%d_%d" % (side, k)]
        ring.rotation_mode = "QUATERNION"
        ring.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(hip - base)
        ring.location = base.lerp(hip, 0.35) + Vector((0, 0, -0.002))
for lg in LEGS:
    lg["phase"] = 0.0 if ((lg["k"] % 2 == 0) == (lg["side"] < 0)) else 0.5

HEAD = L.empty("Head", body)
HEAD.location = (0, 0.27, -0.005)
L.add_box("Head_Shell", (0.11, 0.085, 0.066), (0, 0, 0), M["gun"], parent=HEAD, bev=0.006)
L.add_box("Head_Brow", (0.124, 0.03, 0.018), (0, 0.028, 0.034), M["brass"], parent=HEAD, bev=0.004)
L.add_box("Head_Chin", (0.09, 0.03, 0.02), (0, 0.03, -0.035), M["gun"], parent=HEAD, bev=0.004)
for s in (-1, 1):
    for k in range(4):
        L.add_box("Head_Grille%d_%d" % (s, k), (0.004, 0.044, 0.005), (s * 0.0555, -0.006, -0.018 + k * 0.011), M["rubber"], parent=HEAD)
    for k, (yy, zz) in enumerate(((-0.03, 0.026), (0.02, 0.026), (-0.03, -0.026))):
        rivet("Head_Rivet%d_%d" % (s, k), (s * 0.056, yy, zz), (s, 0, 0), M["steel"], HEAD, r=0.0055)
EYE = L.add_sphere("Eye", 0.022, (0, 0.04, 0.004), M["eye"], HEAD, seg=18, rings=10)
L.add_torus("Eye_Bezel", 0.024, 0.0055, (0, 0.044, 0.004), M["brass"], HEAD, rot=(math.pi / 2, 0, 0), seg=20, rseg=8)
for s in (-1, 1):
    L.add_sphere("Eye_Side%d" % s, 0.009, (s * 0.04, 0.034, 0.012), M["eye"], HEAD, seg=10, rings=6)
    hexbolt("Head_Bolt%d" % s, (s * 0.056, 0.03, 0.004), (s, 0, 0), M["neo"], HEAD, r=0.0075)
MAND = []
for s in (-1, 1):
    mo = L.empty("Mandible%d" % s, HEAD)
    mo.location = (s * 0.03, 0.035, -0.03)
    L.sweep("Mandible_Blade%d" % s, [(0, 0, 0), (s * 0.03, 0.05, -0.004), (s * 0.006, 0.1, -0.012), (-s * 0.012, 0.115, -0.012)],
            lambda t: 0.014 * (1 - 0.82 * t), M["brass_m"], mo, n=14, sides=8, flat=0.45)
    MAND.append((mo, s))
# antenna whip from the nose plate (silhouette depth)
L.sweep("Antenna", [(0.06, 0.24, 0.07), (0.075, 0.25, 0.13), (0.1, 0.24, 0.19), (0.13, 0.215, 0.22)],
        lambda t: 0.004 * (1 - 0.6 * t), M["steel"], body, n=16, sides=6)
L.add_sphere("Antenna_Tip", 0.007, (0.13, 0.215, 0.22), M["neo"], body, seg=10, rings=6)
L.add_cyl("Antenna_Base", 0.01, 0.012, (0.06, 0.24, 0.07), M["neo"], seg=6, parent=body, bev=0.002)

# ── legs ───────────────────────────────────────────────────────────────────
for i, lg in enumerate(LEGS):
    fem = L.empty("Femur%d" % i, root)
    tib = L.empty("Tibia%d" % i, root)
    L.sweep("Femur_Tube%d" % i, [(0, 0, 0), (L1 * 0.5, 0, 0.012), (L1, 0, 0)], lambda t: 0.0135 - 0.003 * t, M["brass"], fem, n=12, sides=10)
    L.sweep("Femur_Sleeve%d" % i, [(L1 * 0.58, 0, 0.0085), (L1 * 0.72, 0, 0.0065), (L1 * 0.84, 0, 0.0035)], 0.0138, M["neo"], fem, n=6, sides=10)
    L.add_sphere("Hip_Ball%d" % i, 0.017, (0, 0, 0), M["neo"], fem, seg=14, rings=8)
    L.add_sphere("Knee_Ball%d" % i, 0.015, (L1, 0, 0), M["neo"], fem, seg=14, rings=8)
    for s in (-1, 1):
        L.add_box("Knee_Clevis%d_%d" % (i, s), (0.03, 0.005, 0.022), (L1 - 0.006, s * 0.014, 0), M["brass"], parent=fem, bev=0.002)
        hexbolt("Knee_Bolt%d_%d" % (i, s), (L1, s * 0.017, 0), (0, s, 0), M["neo"], fem, r=0.0065, h=0.005)
    L.sweep("Tibia_Needle%d" % i, [(0, 0, 0), (L2 * 0.45, 0, 0.006), (L2 * 0.86, 0, 0.0)], lambda t: 0.0102 * (1 - 0.72 * t), M["brass"], tib, n=14, sides=10)
    L.add_torus("Tibia_Collar%d" % i, 0.0095, 0.0035, (L2 * 0.22, 0, 0.004), M["neo"], tib, rot=(0, math.pi / 2, 0), seg=14, rseg=6)
    L.sweep("Tibia_Tip%d" % i, [(L2 * 0.85, 0, 0.0), (L2 * 0.93, 0, -0.001), (L2, 0, -0.002)], lambda t: 0.0028 * (1 - 0.85 * t), M["steel"], tib, n=8, sides=8)
    lg["fem"], lg["tib"] = fem, tib

# ── capacitor ──────────────────────────────────────────────────────────────
CAP = L.empty("Capacitor", root)
R0 = 0.062
lathe("Cap_RearCan", [(0.0, -0.1), (R0 - 0.012, -0.1), (R0 - 0.004, -0.098), (R0, -0.092), (R0, -0.07), (R0 - 0.007, -0.064),
                     (R0 - 0.007, -0.058), (R0, -0.052), (R0, -0.044)], M["alu"], CAP)
lathe("Cap_Glass", [(R0 - 0.003, -0.046), (R0 - 0.003, 0.046)], M["glass"], CAP)
lathe("Cap_Core", [(0.0, -0.046), (0.034, -0.046), (0.038, -0.03), (0.038, 0.03), (0.034, 0.046), (0.0, 0.046)], M["core"], CAP, seg=24)
lathe("Cap_FrontCan", [(R0, 0.044), (R0, 0.052), (R0 - 0.007, 0.058), (R0 - 0.007, 0.064), (R0, 0.07), (R0, 0.09),
                      (R0 - 0.004, 0.096), (R0 - 0.012, 0.098), (0.0, 0.098)], M["alu"], CAP)
lathe("Cap_Sleeve", [(R0 + 0.0015, 0.068), (R0 + 0.0015, 0.091)], M["sleeve"], CAP)
lathe("Cap_SleeveRear", [(R0 + 0.0015, -0.091), (R0 + 0.0015, -0.071)], M["sleeve"], CAP)
lathe("Cap_Seal", [(0.0, 0.099), (0.045, 0.099), (0.045, 0.104), (0.0, 0.104)], M["rubber"], CAP, seg=24)
# helix coil around the core, seen through the glass
coil = []
for i in range(80):
    t = i / 79
    a = t * 2 * math.pi * 7
    coil.append((0.0445 * math.cos(a), -0.042 + 0.084 * t, 0.0445 * math.sin(a)))
L.sweep("Cap_Coil", coil, 0.0026, M["brass"], CAP, n=320, sides=6)
# cage bars over the glass
for k in range(5):
    a = 2 * math.pi * (k + 0.5) / 5
    L.sweep("Cap_Bar%d" % k, [(R0 * math.cos(a), -0.05, R0 * math.sin(a)), (R0 * math.cos(a), 0.05, R0 * math.sin(a))],
            0.0042, M["steel"], CAP, n=4, sides=6)
# terminals: threaded studs, anodised washers, brass nuts
TERM = []
for s in (-1, 1):
    x = s * 0.024
    L.add_cyl("Cap_Stud%d" % s, 0.0065, 0.03, (x, 0.115, 0.008), M["steel"], seg=10, rot=(math.pi / 2, 0, 0), parent=CAP)
    L.add_cyl("Cap_Washer%d" % s, 0.012, 0.003, (x, 0.106, 0.008), M["neo"], seg=16, rot=(math.pi / 2, 0, 0), parent=CAP, bev=0.0008)
    L.add_cyl("Cap_Nut%d" % s, 0.0105, 0.008, (x, 0.112, 0.008), M["brass"], seg=6, rot=(math.pi / 2, 0, 0), parent=CAP, bev=0.0015)
    TERM.append(Vector((x, 0.128, 0.008)))
# rear vent: a K score as two small grooves (bump-free geometry ridges)
for k, a in enumerate((0.0, math.pi / 2)):
    o = L.add_box("Cap_Vent%d" % k, (0.06, 0.003, 0.003), (0, -0.1005, 0), M["alu"], rot=(0, a, 0), parent=CAP)
    o.rotation_euler = (0, a, 0)

# cables (rebuilt per pose): terminal -> chassis rear
CABLES = []
for k, (mat, s) in enumerate(((M["cab_y"], -1), (M["cab_b"], 1))):
    o = L.sweep("Cable%d" % k, [(0, 0, 0), (0.05, 0, 0), (0.1, 0, 0), (0.15, 0, 0), (0.2, 0, 0)], 0.0075, mat, root, n=28, sides=8,
                uv_scale=(1.0, 4.0))
    o["keep"] = True
    CABLES.append((o, s, k))
    L.add_cyl("Cable_Lug%d" % k, 0.009, 0.018, (s * 0.03, -0.198, -0.02), M["brass"], seg=10, rot=(math.pi / 2, 0, 0), parent=body)

# sparks over the plate (mad glow only), rebuilt per pose
ARCS = []
for k in range(5):
    o = L.sweep("Spark%d" % k, [(0, 0, 0), (0.05, 0, 0), (0.1, 0, 0), (0.15, 0, 0)], 0.003, M["arc"], root, n=18, sides=5, cap=False)
    o["keep"] = True
    o.hide_render = True
    ARCS.append(o)

DISPLACED = {M[k] for k in ("paint", "nose", "patch", "gun", "brass", "brass_m")}
for o in list(bpy.data.objects):
    if o.type == "MESH" and not o.get("keep") and any(sl.material in DISPLACED for sl in o.material_slots):
        m = o.modifiers.new("adaptive", "SUBSURF")
        m.subdivision_type = "SIMPLE"
        m.use_adaptive_subdivision = True
        m.adaptive_space = "PIXEL"
        m.adaptive_pixel_size = float(os.environ.get("SK_DICE", "1.5"))
root.scale = (SCALE, SCALE, SCALE)


def ground_shadow_material():
    g = bpy.data.objects["ground"]
    m, nb = L.new_mat("Ground_Fulgora")
    nb.set("Base Color", lin("#2c2426"))
    nb.set("Roughness", 0.9)
    g.data.materials.append(m)


ground_shadow_material()


# ── posing ─────────────────────────────────────────────────────────────────
def ik2(hip, foot, a, b):
    dx, dy = foot[0] - hip[0], foot[1] - hip[1]
    psi = math.atan2(dy, dx)
    Dh = math.hypot(dx, dy)
    H = hip[2] - foot[2]
    r = max(abs(a - b) + 1e-3, min(math.hypot(Dh, H), a + b - 1e-3))
    phi = math.atan2(-H, Dh)
    c = (a * a + r * r - b * b) / (2 * a * r)
    e1 = phi + math.acos(max(-1, min(1, c)))
    kx, kz = a * math.cos(e1), a * math.sin(e1)
    e2 = math.atan2(r * math.sin(phi) - kz, r * math.cos(phi) - kx)
    return psi, e1, e2


def segm(pos, psi, e):
    return Matrix.Translation(pos) @ Matrix.Rotation(psi, 4, "Z") @ Matrix.Rotation(-e, 4, "Y")


def place_leg(lg, Bm, foot):
    hip = Bm @ lg["hip"]
    psi, e1, e2 = ik2(hip, foot, L1, L2)
    lg["fem"].matrix_basis = segm(hip, psi, e1)
    knee = hip + Vector((math.cos(psi) * math.cos(e1), math.sin(psi) * math.cos(e1), math.sin(e1))) * L1
    lg["tib"].matrix_basis = segm(knee, psi, e2)


def set_tube(o, path, radius, sides=None):
    me = o.data
    sides = sides or (8 if o.name.startswith("Cable") else 5)
    n = len(me.vertices) // sides
    pts = L.catmull(path, n)
    prev = None
    for i, p in enumerate(pts):
        tan = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = tan.cross(Vector((0, 0, 1)))
        if side.length < 1e-4:
            side = prev or tan.cross(Vector((0, 1, 0)))
        side.normalize()
        if prev is not None and side.dot(prev) < 0:
            side = -side
        prev = side
        nrm = side.cross(tan).normalized()
        r = radius(i / (n - 1)) if callable(radius) else radius
        for k in range(sides):
            a = 2 * math.pi * k / sides
            me.vertices[i * sides + k].co = p + side * math.cos(a) * r + nrm * math.sin(a) * r
    me.update()


def place_cables(Bm, Cm):
    for o, s, k in CABLES:
        a = Cm @ TERM[0 if s < 0 else 1]
        a_out = Cm @ (TERM[0 if s < 0 else 1] + Vector((0, 0.04, 0.01)))
        b = Bm @ Vector((s * 0.03, -0.205, -0.02))
        b_in = Bm @ Vector((s * 0.03, -0.25, -0.035))
        mid = (a_out + b_in) * 0.5
        mid.z = max(0.012, mid.z - 0.03 - 0.008 * k)
        mid.x += 0.012 * s
        set_tube(o, [a, a_out, mid, b_in, b], 0.0075)


def jag(pts, n, amp, r):
    """Resample a polyline to n points and kick each sideways: a zigzag arc."""
    path = L.catmull(pts, n)
    out = []
    for i, p in enumerate(path):
        k = amp * math.sin(math.pi * i / (n - 1)) ** 0.5
        out.append(p + Vector((r.uniform(-k, k), r.uniform(-k, k), r.uniform(-k, k) * 0.5)))
    return out


def surface_walk(seed, n=5):
    """A crawling arc over the plate: control points in body space."""
    r = random.Random(seed)
    u, v = r.uniform(0.1, 0.9), r.uniform(0.05, 0.9)
    ang = r.uniform(0, 2 * math.pi)
    pts = []
    for i in range(n):
        x, y, z = main_plate_fn(min(0.98, max(0.02, u)), min(0.98, max(0.02, v)))
        pts.append(Vector((x, y, z)) + plate_n(x, y) * (0.005 + r.uniform(0, 0.004)))
        ang += r.uniform(-1.2, 1.2)
        u += 0.09 * math.cos(ang)
        v += 0.075 * math.sin(ang)
    return pts


ARC_N = 18


def sparks(count, seed, Bm, Cm):
    """count arcs: the first feeds from a capacitor terminal up to the plate's
    rear lip, the rest crawl over the plates; every other one is a fork off
    the one before it."""
    r = random.Random(seed)
    prev = None
    for k, o in enumerate(ARCS):
        if k >= count:
            o.hide_render = True
            o["want"] = False
            continue
        if k == 0:
            a = Cm @ TERM[r.randrange(2)]
            b = Bm @ Vector(main_plate_fn(r.uniform(0.2, 0.8), 0.02))
            ctrl = [a.lerp(b, t) + Vector((0, 0, 0.02 * math.sin(math.pi * t))) for t in (0, 0.33, 0.66, 1.0)]
            pts = jag(ctrl, ARC_N, 0.012, r)
        elif k % 2 == 0 and prev is not None:
            start = prev[r.randrange(4, ARC_N - 4)]
            lb = Bm.inverted() @ start
            ctrl = [Bm @ p for p in surface_walk(seed * 17 + k, 3)]
            ctrl[0] = start
            pts = jag(ctrl, ARC_N, 0.008, r)
        else:
            pts = jag([Bm @ p for p in surface_walk(seed * 31 + k, 5)], ARC_N, 0.009, r)
        set_tube(o, pts, lambda t: 0.0019 * (0.5 + 0.8 * math.sin(math.pi * t)))
        prev = pts
        o["want"] = True
        o.hide_render = False


CUR = {"pass": "color", "pulse": 1.0, "attack": 0.0}


def apply_glow():
    """Emission per pass: colour = the creature's own lit look (core dimly
    violet); glowcalm = steady dim charge; glow (mad) = hotter, brighter,
    flickering, sparks over the plates."""
    ps, pulse, atk = CUR["pass"], CUR["pulse"], CUR["attack"]
    if ps == "color":
        set_knob("CORE", 1.2 * pulse)
        set_knob("CORE_HOT", 0.0)
        set_knob("EYE", 1.6)
    elif ps == "glowcalm":
        set_knob("CORE", 1.6 * pulse)
        set_knob("CORE_HOT", 0.0)
        set_knob("EYE", 1.6)
    elif ps == "glow":
        set_knob("CORE", (2.4 + 2.2 * atk) * pulse)
        set_knob("CORE_HOT", min(1.0, 0.45 + 0.5 * atk))
        set_knob("EYE", 4.0 + 3.0 * atk)
    else:
        set_knob("CORE", 0.0)
        set_knob("EYE", 0.0)
    for o in ARCS:
        o.hide_render = not (ps == "glow" and o.get("want"))


def pose(anim, d, f):
    n = ANIMS[anim]
    t = f / n
    ps = CUR["pass"]
    sr = random.Random(1000 * d + f)
    if anim in ("run", "corpse"):
        Bm = Matrix.Translation((0, 0, BODY_Z + 0.014 * math.cos(4 * math.pi * t))) @ Matrix.Rotation(math.radians(3.5) * math.sin(2 * math.pi * t), 4, "Y") \
            @ Matrix.Rotation(math.radians(1.5) * math.sin(4 * math.pi * t), 4, "X")
        yaw = math.radians(7) * math.sin(2 * math.pi * t + 0.8)
        Cm = Matrix.Translation((0.018 * math.sin(2 * math.pi * t + 0.8), -0.43 + 0.008 * math.cos(4 * math.pi * t), R0 + 0.006 * max(0, math.sin(4 * math.pi * t)))) \
            @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(math.radians(5) * math.sin(2 * math.pi * t), 4, "Y")
        if anim == "corpse":
            Bm = Matrix.Translation((0.01, 0, 0.068)) @ Matrix.Rotation(math.radians(-9), 4, "Y") @ Matrix.Rotation(math.radians(4), 4, "X")
            Cm = Matrix.Translation((0.07, -0.41, R0)) @ Matrix.Rotation(math.radians(28), 4, "Z") @ Matrix.Rotation(math.radians(70), 4, "Y")
        body.matrix_basis = Bm
        CAP.matrix_basis = Cm
        for lg in LEGS:
            ph = (t + lg["phase"]) % 1.0
            if anim == "corpse":
                # legs splayed flat, knees buckled
                out = Vector((lg["foot"].x * 1.12, lg["foot"].y * 1.1 + 0.02 * lg["k"], 0.0))
                place_leg(lg, Bm, out)
                continue
            if ph < 0.5:
                off, z = 0.11 * (1 - 4 * ph), 0.0
            else:
                q = (ph - 0.5) / 0.5
                off, z = -0.11 + 0.22 * L.smooth(q), 0.075 * math.sin(math.pi * q)
            place_leg(lg, Bm, lg["foot"] + Vector((0, off, z)))
        for m, s in MAND:
            m.rotation_euler = (0, 0, s * 0.22 * math.sin(2 * math.pi * t * 2))
        if anim == "corpse":
            CUR["pulse"], CUR["attack"] = 0.0, 0.0
        else:
            CUR["pulse"] = 1.0 + (0.12 * math.sin(2 * math.pi * t) if ps != "glow" else 0.3 * (sr.random() - 0.5) + 0.15 * math.sin(4 * math.pi * t))
            CUR["attack"] = 0.0
        sparks((2 + (f % 2)) if anim == "run" else 0, 40 + d * 13 + f, Bm, Cm)
    else:  # attack: rear up, lunge, snap, discharge
        k = math.sin(math.pi * t)
        lunge = 0.12 * L.smooth(t / 0.5) * (1 if t < 0.6 else (1 - L.smooth((t - 0.6) / 0.4)))
        Bm = Matrix.Translation((0, lunge, BODY_Z + 0.06 * k)) @ Matrix.Rotation(math.radians(-22) * k, 4, "X")
        Cm = Matrix.Translation((0, -0.43 + 0.5 * lunge, R0)) @ Matrix.Rotation(math.radians(4) * k, 4, "Z")
        body.matrix_basis = Bm
        CAP.matrix_basis = Cm
        for lg in LEGS:
            fr = lg["k"] == 0
            place_leg(lg, Bm, lg["foot"] + Vector((0, 0.07 * k if fr else 0.02 * k, 0.09 * k if fr else 0)))
        snap = 0.55 if t < 0.5 else -0.18
        for m, s in MAND:
            m.rotation_euler = (0, 0, s * snap)
        flare = math.exp(-((t - 0.55) / 0.14) ** 2)
        CUR["pulse"], CUR["attack"] = 1.0, flare
        sparks(5 if 0.4 < t < 0.75 else 2, 70 + d * 13 + f, Bm, Cm)
    place_cables(body.matrix_basis, CAP.matrix_basis)
    apply_glow()


# ── passes and rendering ───────────────────────────────────────────────────
_k = SCALE / 1.35
W_T, H_T, CY, CX = 2.5 * _k, 2.3 * _k, 0.12 * _k, 0.3 * _k
RPX = FPX * SS
L.camera_c(W_T, H_T, CY, RPX, CX)
if JOB != "review":
    with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
        fh.write("%g %g %g %d %g\n" % (W_T, H_T, CY, RPX, CX))
    json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))


def set_pass(ps):
    CUR["pass"] = ps
    kind = "glow" if ps.startswith("glow") else ps
    L.configure_pass(kind, SAMPLES)
    g = bpy.data.objects["ground"]
    # the ground is always there for light (contact occlusion, a dark warm
    # bounce, no sky from below) but only the shadow pass records it
    g.hide_render = False
    g.visible_camera = kind == "shadow"
    g.is_shadow_catcher = True
    if kind == "glow":
        g.hide_render = True


def render(ps, anim, d, f):
    pose(anim, d, f)
    root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
    bpy.context.view_layer.update()
    L.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


def samples_for(ps):
    return SAMPLES if ps == "color" else max(24, SAMPLES // 4)


if JOB == "look":
    dirs = [int(x) for x in (argv[3] if len(argv) > 3 else "2,6,10,14").split(",")]
    for ps in ("color", "glow", "glowcalm", "shadow"):
        set_pass(ps)
        sc.cycles.samples = samples_for(ps)
        for d in dirs:
            render(ps, "run", d, 0)
elif JOB == "preview":
    for ps in ("color", "glow", "glowcalm", "shadow"):
        set_pass(ps)
        sc.cycles.samples = samples_for(ps)
        for d in (0, 2, 5, 10):
            render(ps, "run", d, 0)
        render(ps, "attack", 2, 4)
        render(ps, "corpse", 2, 0)
elif JOB in ANIMS:
    anim = JOB
    passes = ["color", "shadow"] + (["glow", "glowcalm"] if anim != "corpse" else [])
    dirs = [int(x) for x in argv[3].split(",")] if len(argv) > 3 else range(N_DIR)
    for ps in passes:
        set_pass(ps)
        sc.cycles.samples = samples_for(ps)
        for d in dirs:
            for f in range(ANIMS[anim]):
                p = os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))
                if os.environ.get("SK_SKIP_EXISTING") and os.path.exists(p):
                    continue
                render(ps, anim, d, f)
        print("PASS", ps, anim, flush=True)
elif JOB == "review":
    import review_scene
    review_scene.build(argv[2] if len(argv) > 2 else os.path.join(OUT, "scrapskitter.blend"), globals())
print("ALL_DONE")
