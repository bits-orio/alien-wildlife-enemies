# Materials and scrap-piece generators for the HD Scrap Mimic.
# Everything here is matched to vanilla Fulgora scrap (scrap.png): chunky
# pieces that read at sprite size, bold glyphs, worn paint, dark gunmetal.
#
# Knobs (Value nodes shared across materials, set per frame with set_knob):
#   awake  0 dormant .. 1 awake: holographic foil on the paint, neochrome on
#          the legs and claws (asleep it is plain vanilla-looking scrap)
#   heart  emission of the violet heart and its seams
#   eye    emission of the eye lenses
#   arc    emission of the crawling arcs (glow pass only)
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Quaternion, noise as mnoise
import mlib as L

KNOBS = {}
MATS = {}


def knob(g, name, v=0.0):
    n = g.n("ShaderNodeValue")
    n.name = n.label = "knob_" + name
    n.outputs[0].default_value = v
    KNOBS.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in KNOBS.get(name, []):
        n.outputs[0].default_value = v


def hexc(h):
    h = h.lstrip("#")
    s = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in s)


# ── vanilla-matched palette (albedo, linear) ────────────────────────────────
# Palettes (HD-SPEC "Bright colour, never grey"): every hard surface carries
# a saturated hue; darkness only in cavities, joints and shadows.
#   R2: review round 2 (gunmetal and black rubber: rejected as grey)
#   A : Fulgoran enamel (recommended): the dark pieces become teal-green
#       enamel like the teal cast of vanilla scrap's dark parts, the chassis
#       deep teal, rubber oxblood, steel parts gold-anodised, legs bronze
#   B : rust and brass: ochre-orange painted casings, brass chassis,
#       oxblood rubber, bronze legs
#   C : heart violet: violet-anodised casings and chassis (matching the
#       heart), deep-teal rubber, magenta-bronze legs
PALS = {
    "R2": dict(cobalt="#2b4f9e", maroon="#741818", gold="#e6be5c", gun="#4b4845", gun_d="#3b3836", rust="#8e4f26",
               rust_d="#4e2e18", rubber="#2b2927", steel="#9a9c9e", chrome="#c4c6c8", leg="#4c5252", joint="#363a3b",
               dust="#9a705c", wear="#6b6b69", chip="#5c5c5a"),
    "A": dict(cobalt="#2f5fc0", maroon="#8e1c1c", gold="#f0c45a", gun="#2e7d74", gun_d="#1f5e58", rust="#a85a26",
              rust_d="#5e3016", rubber="#5a2220", steel="#c9a24a", chrome="#e0c27a", leg="#8a6534", joint="#6e4a26",
              dust="#a8735a", wear="#8fd0c2", chip="#d2b77a"),
    "B": dict(cobalt="#2f5fc0", maroon="#8e1c1c", gold="#f0c45a", gun="#b0661e", gun_d="#8a6a26", rust="#a85a26",
              rust_d="#5e3016", rubber="#5a2220", steel="#d0a848", chrome="#e6cc88", leg="#8a6534", joint="#6e4a26",
              dust="#a8735a", wear="#f0b060", chip="#e0c080"),
    "C": dict(cobalt="#2f5fc0", maroon="#8e1c1c", gold="#f0c45a", gun="#5b3a96", gun_d="#3c2a78", rust="#a85a26",
              rust_d="#5e3016", rubber="#1f5050", steel="#b9a2e0", chrome="#d8c8f0", leg="#7a3a6a", joint="#5a2a5a",
              dust="#a8735a", wear="#b89ae8", chip="#c8b0f0"),
}
PALETTE = os.environ.get("MIM_PALETTE", "A")
_P = PALS[PALETTE]
COBALT, MAROON, GOLD = hexc(_P["cobalt"]), hexc(_P["maroon"]), hexc(_P["gold"])
GUN, GUN_D = hexc(_P["gun"]), hexc(_P["gun_d"])
RUST, RUST_D = hexc(_P["rust"]), hexc(_P["rust_d"])
RUBBER, STEEL, DUST = hexc(_P["rubber"]), hexc(_P["steel"]), hexc(_P["dust"])
WEAR, CHIP = hexc(_P["wear"]), hexc(_P["chip"])
GUN_METAL = {"R2": 0.62, "A": 0.3, "B": 0.35, "C": 0.5}[PALETTE]
VIOLET = (0.62, 0.30, 1.0)
ARC = (0.78, 0.86, 1.0)

SPECTRUM = [(0.0, (1.0, 0.25, 0.3)), (0.16, (1.0, 0.65, 0.2)), (0.33, (0.85, 1.0, 0.3)), (0.5, (0.25, 1.0, 0.65)),
            (0.66, (0.2, 0.72, 1.0)), (0.83, (0.62, 0.35, 1.0)), (1.0, (1.0, 0.25, 0.3))]


def common_wear(g, co, edge_r=0.008, chip_amt=0.5):
    """Edge chips (bevel-normal mask x noise), scratches, grime in cavities,
    dust on up-facing cavities. Returns (chip, scratch, cav, up)."""
    e = g.edge(max(edge_r, 0.016), 0.55, 0.95)
    cn = g.noise(22, 6, 0.65, co)
    chip = g.math("MULTIPLY", e, g.maprange(cn, 0.62 - chip_amt * 0.3, 0.66 - chip_amt * 0.3), clamp=True)
    sc = g.noise(2.2, 12, 0.78, g.coords("Object", True, (1.0, 1.0, 7.0)))
    scratch = g.math("MULTIPLY", g.maprange(sc, 0.56, 0.57), 0.45)
    cav = g.ao(0.06)
    geo = g.n("ShaderNodeNewGeometry")
    sep = g.n("ShaderNodeSeparateXYZ")
    g.l(geo.outputs["Normal"], sep.inputs[0])
    up = g.maprange(sep.outputs["Z"], 0.35, 0.9)
    return chip, scratch, cav, up


def dust_grime(g, col, co, cav, up, grime=0.8, dust=0.5):
    """Dark grime in cavities (occlusion baked into the albedo, as vanilla
    does: keeps the 3D contrast) and light Fulgora dust on exposed,
    up-facing high points."""
    occl = g.math("SUBTRACT", 1.0, cav, clamp=True)
    col = g.mix(g.math("MULTIPLY", occl, grime), col, (0.012, 0.011, 0.010))
    dn = g.maprange(g.noise(14, 6, 0.7, co), 0.55, 0.75)
    dm = g.math("MULTIPLY", g.math("MULTIPLY", up, dn), dust * 0.7)
    dm = g.math("MULTIPLY", dm, cav, clamp=True)
    return g.mix(dm, col, DUST), dm


def displace(m, g, co, dent=0.004, ham=0.0, pit=0.0, seed=0.0):
    """True displacement (rendered with adaptive subdivision): broad dents
    and buckles, hammered dimples, corrosion pits. Height in tiles; at 128 px
    per tile 0.006 is ~0.8 px of real relief, enough for light to rake."""
    h = g.maprange(g.noise(3.5, 2, 0.5, co), 0.3, 0.7, -dent, dent)
    if ham:
        vor = g.n("ShaderNodeTexVoronoi", {"Scale": 28.0}, feature="F1")
        g.l(co, vor.inputs["Vector"])
        h = g.math("ADD", h, g.maprange(vor.outputs["Distance"], 0.0, 0.6, -ham, ham))
    if pit:
        h = g.math("ADD", h, g.maprange(g.noise(55, 3, 0.6, co), 0.62, 0.72, 0.0, -pit))
    dn = g.n("ShaderNodeDisplacement", {"Midlevel": 0.0, "Scale": 1.0})
    g.l(h, dn.inputs["Height"])
    g.l(dn.outputs[0], g.out.inputs["Displacement"])
    m.displacement_method = "BOTH"
    return h


def paint(name, color, glyphs=True, wear=0.5, rust=0.3, gold=GOLD):
    """A vanilla Fulgoran painted panel. UV 0..1 -> one glyph atlas cell.
    Awake: a holographic foil sweep on the clear paint (grazing angles,
    per-direction hue), never on chips, rust or dust."""
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    r = g.rand()
    grain = g.noise(60, 4, 0.6, co)
    pc = g.mix(g.maprange(g.noise(3, 4, 0.5, co), 0.3, 0.7), tuple(c * 0.8 for c in color), tuple(min(1, c * 1.15) for c in color))
    pc = g.hsv(pc, g.maprange(r, 0, 1, 0.485, 0.515), 1.0, g.maprange(r, 0, 1, 0.85, 1.12))
    pc = g.mix(g.maprange(grain, 0.3, 0.7, 0.0, 0.25), pc, tuple(c * 0.6 for c in color))
    chip, scratch, cav, up = common_wear(g, co, 0.010, wear)
    goldm = None
    if glyphs:
        gr, band, flake = L.glyph_tex(g)
        gl = g.math("MULTIPLY", g.maprange(gr, 0.4, 0.6), g.math("SUBTRACT", 1.0, g.maprange(flake, 0.45, 0.7, 0.0, 0.75)))
        bnd = g.maprange(band, 0.4, 0.6)
        pc = g.mix(bnd, pc, tuple(c * 0.45 for c in color))
        pc = g.mix(gl, pc, gold)
        goldm = gl
    steel = g.mix(g.noise(30, 4, 0.5, co), tuple(c * 0.35 for c in CHIP), CHIP)
    wearm = g.math("MAXIMUM", chip, scratch, clamp=True)
    col = g.mix(wearm, pc, steel)
    rm = g.maprange(g.noise(4.5, 10, 0.7, co, dist=0.4), 0.68 - rust * 0.15, 0.72 - rust * 0.15)
    col = g.mix(g.math("MULTIPLY", rm, 0.9), col, g.mix(g.noise(12, 4, 0.6, co), RUST_D, RUST))
    col, dm = dust_grime(g, col, co, cav, up, 0.8, 0.45)
    keep = g.math("MULTIPLY", g.math("SUBTRACT", 1.0, g.math("MAXIMUM", wearm, g.math("MAXIMUM", rm, dm))), 1.0, clamp=True)
    awake = knob(g, "awake")
    # holographic foil (awake only): thin-film interference on the specular
    # of the clean paint (each direction a different hue) and a faint
    # spectral tint at grazing angles; never on chips, rust, dust or leaf.
    lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.45}).outputs["Facing"]
    geo = g.n("ShaderNodeNewGeometry")
    dot = g.n("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    g.l(geo.outputs["Normal"], dot.inputs[0])
    dot.inputs[1].default_value = (0.62, 0.78, 0.12)
    hue = g.math("FRACT", g.math("ADD", g.math("ADD", g.math("MULTIPLY", lw, 1.2), g.math("MULTIPLY", dot.outputs["Value"], 0.8)),
                                 g.math("MULTIPLY", g.noise(2.5, 3, 0.5, co), 0.7)))
    spec = g.ramp(hue, SPECTRUM)
    foilk = g.math("MULTIPLY", keep, awake)
    if goldm is not None:
        foilk = g.math("MULTIPLY", foilk, g.math("SUBTRACT", 1.0, goldm))
    tint = g.math("MULTIPLY", foilk, g.math("MULTIPLY", g.math("POWER", lw, 2.5), 0.22))
    col = g.mix(tint, col, g.hsv(spec, 0.5, 0.8, 0.45))
    g.set("Base Color", col)
    metal = g.math("MULTIPLY", wearm, g.math("SUBTRACT", 1.0, rm), clamp=True)
    if goldm is not None:
        metal = g.math("MAXIMUM", metal, g.math("MULTIPLY", goldm, 0.85))
    g.set("Metallic", metal)
    g.set("Specular IOR Level", 0.28)
    rough = g.mixf(g.maprange(g.noise(8, 4, 0.6, co), 0.3, 0.7), 0.48, 0.66)
    rough = g.mixf(wearm, rough, 0.26)
    if goldm is not None:
        rough = g.mixf(goldm, rough, 0.34)
    rough = g.mixf(rm, rough, 0.9)
    rough = g.mixf(dm, rough, 0.95)
    g.set("Roughness", rough)
    g.set("Coat Weight", g.math("MULTIPLY", foilk, 0.35))
    g.set("Coat Roughness", 0.12)
    graze = g.maprange(lw, 0.35, 0.8)
    g.set("Thin Film Thickness", g.math("MULTIPLY", g.math("MULTIPLY", foilk, graze), g.maprange(g.noise(3, 3, 0.5, co), 0.3, 0.7, 300, 520)))
    g.set("Thin Film IOR", 1.55)
    h = g.math("ADD", g.math("MULTIPLY", grain, 0.15), g.math("MULTIPLY", wearm, -0.6))
    h = g.math("ADD", h, g.math("MULTIPLY", rm, 0.4))
    if goldm is not None:
        h = g.math("ADD", h, g.math("MULTIPLY", goldm, 0.15))
    g.set("Normal", g.bump(h, 0.35, 0.01))
    displace(m, g, co)
    MATS[name] = m
    return m


def gunmetal(name, col=GUN, rough=0.5, rust=0.25, neo=False, edge=0.6):
    """Vanilla scrap's dark teal-black steel: bright worn edges, scratches,
    rust spots, grime. neo: rainbow-anodised (thin film on the metal) when
    awake: legs, claws, bolts."""
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    base = g.mix(g.noise(6, 8, 0.6, co), tuple(c * 0.72 for c in col), col)
    base = g.hsv(base, 0.5, 1.0, g.maprange(g.rand(), 0, 1, 0.82, 1.15))
    chip, scratch, cav, up = common_wear(g, co, 0.012, 0.6)
    wearm = g.math("MAXIMUM", g.math("MULTIPLY", chip, edge * 1.6), g.math("MULTIPLY", scratch, 0.7), clamp=True)
    base = g.mix(wearm, base, WEAR)
    rm = g.maprange(g.noise(4, 10, 0.7, co, dist=0.4), 0.69 - rust * 0.15, 0.73 - rust * 0.15)
    base = g.mix(rm, base, g.mix(g.noise(12, 4, 0.6, co), RUST_D, RUST))
    base, dm = dust_grime(g, base, co, cav, up, 0.65, 0.45)
    g.set("Base Color", base)
    g.set("Metallic", g.mixf(g.math("MAXIMUM", rm, dm), 0.72 if neo else GUN_METAL, 0.05))
    g.set("Coat Weight", g.mixf(g.math("MAXIMUM", rm, dm), 0.35, 0.0))
    g.set("Coat Roughness", 0.28)
    r = g.mixf(g.maprange(g.noise(9, 4, 0.6, co), 0.3, 0.7), rough - 0.08, rough + 0.1)
    r = g.mixf(wearm, r, 0.22)
    r = g.mixf(g.math("MAXIMUM", rm, dm), r, 0.9)
    g.set("Roughness", r)
    if neo:
        awake = knob(g, "awake")
        clean = g.math("SUBTRACT", 1.0, g.math("MAXIMUM", rm, dm), clamp=True)
        t = g.maprange(g.noise(1.6, 2, 0.5, co), 0.25, 0.75, 140, 340)
        patch = g.maprange(g.noise(2.5, 2, 0.5, co), 0.35, 0.65, 0.35, 0.85)
        g.set("Thin Film Thickness", g.math("MULTIPLY", t, g.math("MULTIPLY", g.math("MULTIPLY", awake, clean), patch)))
        g.set("Thin Film IOR", 1.9)
    h = g.math("ADD", g.math("MULTIPLY", g.noise(50, 4, 0.6, co), 0.25), g.math("MULTIPLY", rm, 0.4))
    h = g.math("ADD", h, g.math("MULTIPLY", wearm, -0.3))
    g.set("Normal", g.bump(h, 0.3, 0.01))
    displace(m, g, co, 0.003, 0.0, 0.0012)
    MATS[name] = m
    return m


def rusty(name):
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    n1 = g.noise(7, 10, 0.7, co, dist=0.3)
    c = g.ramp(n1, [(0.3, RUST_D), (0.55, hexc("#8a4a24")), (0.8, hexc("#b06a34"))])
    pits = g.maprange(g.noise(40, 4, 0.7, co), 0.55, 0.7)
    c = g.mix(g.math("MULTIPLY", pits, 0.6), c, RUST_D)
    chip, scratch, cav, up = common_wear(g, co, 0.01, 0.4)
    c = g.mix(g.math("MULTIPLY", chip, 0.6), c, hexc("#7a5a40"))
    c, dm = dust_grime(g, c, co, cav, up, 0.85, 0.35)
    g.set("Base Color", c)
    g.set("Metallic", g.math("MULTIPLY", chip, 0.6))
    g.set("Roughness", g.mixf(chip, 0.82, 0.45))
    g.set("Normal", g.bump(g.math("ADD", n1, g.math("MULTIPLY", pits, 0.6)), 0.4, 0.01))
    displace(m, g, co, 0.006, 0.0012, 0.004)
    MATS[name] = m
    return m


def rubber(name):
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    chip, scratch, cav, up = common_wear(g, co, 0.01, 0.2)
    c = g.mix(g.noise(10, 4, 0.6, co), tuple(x * 0.8 for x in RUBBER), tuple(x * 1.5 for x in RUBBER))
    c = g.mix(g.math("MULTIPLY", chip, 0.5), c, (0.07, 0.068, 0.065))
    c, dm = dust_grime(g, c, co, cav, up, 0.6, 0.6)
    g.set("Base Color", c)
    g.set("Roughness", 0.72)
    g.set("Normal", g.bump(g.noise(45, 4, 0.6, co), 0.25, 0.01))
    displace(m, g, co, 0.002, 0.0, 0.0)
    MATS[name] = m
    return m


def steel(name, col=STEEL, rough=0.32):
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    chip, scratch, cav, up = common_wear(g, co, 0.01, 0.3)
    c = g.mix(g.noise(12, 6, 0.6, co), tuple(x * 0.7 for x in col), col)
    c, dm = dust_grime(g, c, co, cav, up, 0.85, 0.3)
    g.set("Base Color", c)
    g.set("Metallic", g.mixf(dm, 1.0, 0.1))
    g.set("Roughness", g.mixf(g.maprange(g.noise(20, 4, 0.6, co), 0.3, 0.7), rough - 0.08, rough + 0.12))
    g.set("Normal", g.bump(g.noise(60, 4, 0.6, co), 0.15, 0.01))
    MATS[name] = m
    return m


def goldm(name):
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    chip, scratch, cav, up = common_wear(g, co, 0.006, 0.3)
    c = g.mix(g.noise(10, 4, 0.6, co), tuple(x * 0.7 for x in GOLD), GOLD)
    c, dm = dust_grime(g, c, co, cav, up, 0.7, 0.2)
    g.set("Base Color", c)
    g.set("Metallic", 0.9)
    g.set("Roughness", 0.36)
    MATS[name] = m
    return m


def hole(name):
    m, g = L.new_mat(name)
    g.set("Base Color", (0.006, 0.006, 0.006))
    g.set("Roughness", 0.9)
    MATS[name] = m
    return m


def heart(name):
    """Heart flesh under the heap: dark, with violet veins (knob 'heart')."""
    m, g = L.new_mat(name)
    co = g.coords("Object", False)
    v = g.n("ShaderNodeTexVoronoi", {"Scale": 9.0}, feature="DISTANCE_TO_EDGE")
    g.l(co, v.inputs["Vector"])
    vein = g.maprange(v.outputs["Distance"], 0.0, 0.07, 1.0, 0.0)
    nz = g.maprange(g.noise(3.0, 4, 0.5, co), 0.35, 0.65, 0.45, 1.0)
    e = g.math("MULTIPLY", g.math("MAXIMUM", vein, 0.4), nz)
    g.set("Base Color", (0.025, 0.018, 0.035))
    g.set("Roughness", 0.45)
    g.set("Emission Color", VIOLET)
    g.set("Emission Strength", g.math("MULTIPLY", e, knob(g, "heart")))
    MATS[name] = m
    return m


def lens(name):
    m, g = L.new_mat(name)
    fr = g.n("ShaderNodeLayerWeight", {"Blend": 0.35})
    core = g.math("SUBTRACT", 1.0, fr.outputs["Facing"], clamp=True)
    g.set("Base Color", (0.02, 0.015, 0.03))
    g.set("Roughness", 0.06)
    g.set("Coat Weight", 1.0)
    g.set("Emission Color", VIOLET)
    g.set("Emission Strength", g.math("MULTIPLY", g.maprange(core, 0.2, 0.9, 0.3, 1.0), knob(g, "eye")))
    MATS[name] = m
    return m


def arcmat(name):
    m, g = L.new_mat(name)
    g.set("Base Color", (0.5, 0.55, 0.7))
    g.set("Emission Color", ARC)
    g.set("Emission Strength", knob(g, "arc"))
    MATS[name] = m
    return m


def gravel(name):
    m, g = L.new_mat(name)
    co = g.coords("Object", True)
    c = g.mix(g.noise(8, 4, 0.6, co), hexc("#2a2320"), hexc("#5a4038"))
    g.set("Base Color", c)
    g.set("Roughness", 0.9)
    MATS[name] = m
    return m


def palette():
    P = {}
    P["blue"] = paint("PaintBlue", COBALT)
    P["blue2"] = paint("PaintBlueWorn", tuple(c * 0.85 for c in COBALT), wear=0.8, rust=0.45)
    P["red"] = paint("PaintMaroon", MAROON)
    P["red2"] = paint("PaintMaroonPlain", tuple(c * 0.9 for c in MAROON), glyphs=False, wear=0.7, rust=0.5)
    P["gun"] = gunmetal("Gunmetal")
    P["gun_d"] = gunmetal("GunmetalDark", GUN_D, rough=0.55)
    P["neo"] = gunmetal("LegMetal", hexc(_P["leg"]), rough=0.36, rust=0.12, neo=True, edge=0.8)
    P["neo_d"] = gunmetal("JointMetal", hexc(_P["joint"]), rough=0.3, rust=0.05, neo=True, edge=0.9)
    P["rust"] = rusty("Rust")
    P["rubber"] = rubber("Rubber")
    P["steel"] = steel("Steel")
    P["chrome"] = steel("PistonChrome", hexc(_P["chrome"]), 0.18)
    P["gold"] = goldm("GoldBolts")
    P["hole"] = hole("Hole")
    P["heart"] = heart("Heart")
    P["lens"] = lens("EyeLens")
    P["arc"] = arcmat("Arcs")
    P["gravel"] = gravel("Gravel")
    return P


# ── geometry helpers ──────────────────────────────────────────────────────
def adaptive(o, px=1.5):
    """Render-time adaptive subdivision (Cycles) so the material
    displacement becomes real geometry: ~px raw pixels per micro-polygon."""
    if o.type != "MESH" or any(md.type == "SUBSURF" for md in o.modifiers):
        return o
    md = o.modifiers.new("adaptive", "SUBSURF")
    md.subdivision_type = "SIMPLE"
    md.levels = 0
    md.render_levels = 1
    md.use_adaptive_subdivision = True
    md.adaptive_pixel_size = px
    md.show_viewport = False
    return o

def frame_from(n, along=(1, 0, 0)):
    n = Vector(n).normalized()
    x = Vector(along) - n * Vector(along).dot(n)
    if x.length < 1e-4:
        x = Vector((0, 1, 0)) - n * n.y
    x.normalize()
    y = n.cross(x)
    return Matrix((x, y, n)).transposed()


def place(o, pos, rot3):
    o.matrix_basis = Matrix.Translation(pos) @ rot3.to_4x4()
    return o


def panel(name, w, h, m, parent=None, thick=0.035, bend=0.0, fold=None, torn=0.25, cell=0, seed=0, nx=18, ny=14, bev=0.007,
          rivet_mat=None, rivets=4):
    """A painted scrap panel: w x h, cylindrical bend (1/radius), optional
    crease fold=(u position 0..1, angle rad), torn border (fraction of the
    smaller side), UV onto glyph cell. Local: centred, normal +Z."""
    rng = random.Random(seed)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    cu, cv = cell % 4, cell // 4
    ph = rng.uniform(0, 100)
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            s, t = i / nx, j / ny
            # torn outline: pull the border in by noise along the perimeter
            border = min(s, 1 - s, t, 1 - t)
            per = (s + t * 1.7 + (s * t) * 3.1)
            k = torn * min(w, h) * max(0.0, 0.35 + 0.65 * mnoise.noise(Vector((per * 2.2 + ph, ph, 0))))
            # corner bites
            cb = max(0.0, 1.0 - (min(s, 1 - s) + min(t, 1 - t)) * 3.0) * torn * min(w, h) * 0.8 if border < 0.34 else 0
            pull = (k + cb) * max(0.0, 1.0 - border * 4.0)
            x, y = (s - 0.5) * w, (t - 0.5) * h
            ln = math.hypot(x, y) or 1.0
            x -= x / ln * pull * 0.8
            y -= y / ln * pull * 0.8
            z = 0.0
            if bend:
                a = x * bend
                x, z = math.sin(a) / bend, (math.cos(a) - 1) / bend
            if fold and s > fold[0]:
                fx = (fold[0] - 0.5) * w
                if bend:
                    fx = math.sin(fx * bend) / bend
                dx = x - fx
                x, z = fx + dx * math.cos(fold[1]), z - dx * math.sin(fold[1])
            row.append((bm.verts.new((x, y, z)), (s, t)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            vs = (grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
            f = bm.faces.new([v for v, _ in vs])
            for lp, (_, (s, t)) in zip(f.loops, vs):
                lp[uvl].uv = ((cu + 0.02 + s * 0.96) / 4, (cv + 0.02 + t * 0.96) / 4)
    o = L.mesh_obj(name, bm, m, parent)
    L.solidify(o, thick, -1.0)
    if bev:
        L.bevel(o, bev, 2, 30)
    if rivet_mat is not None and rivets:
        # domed rivets near the corners (real geometry: they cast 1 px shadows)
        r = min(w, h) * 0.055
        spots = [(0.16, 0.18), (0.84, 0.18), (0.84, 0.82), (0.16, 0.82), (0.5, 0.15), (0.5, 0.85)]
        rng.shuffle(spots)
        for i, (s_, t_) in enumerate(spots[:rivets]):
            x, y, z = (s_ - 0.5) * w, (t_ - 0.5) * h, 0.0
            a0 = x * bend
            if bend:
                x, z = math.sin(a0) / bend, (math.cos(a0) - 1) / bend
            if fold and s_ > fold[0]:
                continue
            nrm = Vector((-math.sin(a0), 0, math.cos(a0)))
            b = L.add_sphere(name + "_rivet%d" % i, r, (0, 0, 0), rivet_mat, o, seg=10, rings=6, scale=(1, 1, 0.55))
            b.matrix_basis = Matrix.Translation(Vector((x, y, z)) + nrm * 0.002) @ frame_from(nrm).to_4x4()
    return o


def shell_piece(name, r, span_a, span_b, m, parent=None, thick=0.04, seed=0, squash=(1, 1, 1), n=16, ridge_mat=None):
    """A curved armour piece (a patch of a sphere, squashed): dark gunmetal
    pauldrons and guards. Local: patch centred on +Z, apex at z=r."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rng = random.Random(seed)
    ph = rng.uniform(0, 50)
    grid = []
    for j in range(n + 1):
        row = []
        for i in range(n + 1):
            a = (i / n - 0.5) * span_a
            b = (j / n - 0.5) * span_b
            rr = r * (1 + 0.04 * mnoise.noise(Vector((a * 3 + ph, b * 3, 0))))
            p = Vector((math.sin(a) * math.cos(b), math.sin(b), math.cos(a) * math.cos(b))) * rr
            p = Vector((p.x * squash[0], p.y * squash[1], (p.z - r) * squash[2]))
            row.append(bm.verts.new(p))
        grid.append(row)
    for j in range(n):
        for i in range(n):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for lp, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uvl].uv = (u / n, v / n)
    o = L.mesh_obj(name, bm, m, parent)
    L.solidify(o, thick, -1.0)
    L.bevel(o, 0.008, 2, 30)
    if ridge_mat is not None:
        # a welded seam across the casing with a rivet row: medium relief
        def at(a, b, out):
            rr = r + out
            p = Vector((math.sin(a) * math.cos(b), math.sin(b), math.cos(a) * math.cos(b))) * rr
            return Vector((p.x * squash[0], p.y * squash[1], (p.z - r) * squash[2]))
        b0 = rng.uniform(-0.25, 0.25) * span_b
        pts = [at((i / 8 - 0.5) * span_a * 0.92, b0, 0.004) for i in range(9)]
        L.sweep(name + "_seam", pts, 0.011, ridge_mat, o, n=24, sides=8, flat=0.6)
        for i in range(5):
            a = (i / 4 - 0.5) * span_a * 0.8
            q = at(a, b0 + 0.09 * (1 if seed % 2 else -1), 0.003)
            L.add_sphere(name + "_rv%d" % i, 0.012, q, ridge_mat, o, seg=8, rings=5, scale=(1, 1, 0.6))
    return o


def rbox(name, size, m, parent=None, bev=0.03, seg=3):
    o = L.add_box(name, size, (0, 0, 0), m, parent=parent)
    b = o.modifiers.new("bev", "BEVEL")
    b.width = bev
    b.segments = seg
    b.limit_method = "ANGLE"
    for p in o.data.polygons:
        p.use_smooth = True
    try:
        o.data.set_sharp_from_angle(angle=math.radians(40))
    except Exception:
        pass
    return o


def tyre(name, R, r, m, parent=None, width=None):
    """A chunky tyre: squarish section torus."""
    o = L.sweep(name, [(R * math.cos(a), R * math.sin(a), 0) for a in [2 * math.pi * k / 24 for k in range(25)]],
                r, m, parent, n=64, sides=16, power=3.2, flat=(width or r) / r, cap=False)
    return o


def drum(name, r, length, P, parent=None, fins=7):
    e = L.empty(name, parent)
    L.add_cyl(name + "_body", r, length, (0, 0, 0), P["gun"], seg=32, parent=e, bev=0.012)
    for k in range(fins):
        L.add_torus(name + "_fin%d" % k, r + 0.004, 0.018, (0, 0, -length * 0.36 + k * length * 0.72 / (fins - 1)),
                    P["gun"], e, seg=32, rseg=8)
    L.add_cyl(name + "_cap", r * 0.72, 0.05, (0, 0, length / 2 + 0.01), P["steel"], seg=28, parent=e, bev=0.008)
    L.add_cyl(name + "_hub", r * 0.25, 0.05, (0, 0, length / 2 + 0.03), P["hole"], seg=16, parent=e)
    return e


def drill(name, r, length, m, parent=None):
    """Silver auger bit (vanilla scrap's drill): fluted cone, helical."""
    def rad(t):
        return r * (1 - 0.92 * t ** 1.3)
    o = L.sweep(name, [(0, 0, 0), (0, 0, length * 0.5), (0, 0, length)], rad, m, parent, n=40, sides=24, power=2.0,
                bulge=lambda t, a: 0.78 + 0.22 * abs(math.sin(1.5 * a + t * 9.0)), up=(1, 0, 0))
    return o


def hose(name, pts, r, m, parent=None, ribs=40):
    return L.sweep(name, pts, lambda t: r * (1 + 0.12 * math.sin(t * ribs * 2 * math.pi)), m, parent, n=ribs * 4, sides=12)


def bolt(name, r, m, parent=None):
    """Vanilla's gold capsule nub."""
    return L.add_sphere(name, r, (0, 0, 0), m, parent, seg=12, rings=8, scale=(1, 1, 0.7))


def pebble(name, r, m, parent, seed):
    o = L.add_sphere(name, r, (0, 0, 0), m, parent, seg=8, rings=5)
    rng = random.Random(seed)
    for v in o.data.vertices:
        v.co *= rng.uniform(0.7, 1.2)
        v.co.z *= 0.55
    return o
