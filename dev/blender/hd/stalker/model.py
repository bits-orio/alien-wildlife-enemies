# Mire Stalker, HD detail round: the model and its materials.
#
# A five-legged Gleba walker. The torso (shell, chimney crown, head, rim
# growths) is one rotated sprite; the legs are segment sprites the engine
# stretches between hip, knee and foot (as the vanilla pentapods).
#
# Built for volume (HD-SPEC "They must look strongly 3D"): a high, heavy dome
# of separate-reading scutes (bevelled raised plates, stepped growth rings,
# deep seams), a rolled marginal rim with a dark overhang, crater barnacles,
# bracket fungi and mire mud on the lower parts. Materials are mid-dark with
# real diffuse shading; the jewel-beetle film sits only on clean plate faces.
#
# Frame: 1 unit = 1 tile before the driver's root scale (1.25, as the old
# stalker, so the on-screen size is unchanged). +Y forward (north), body
# centre at (0, 0, HC).
import math, random, os
from mathutils import Vector, noise, kdtree
import gcommon as G
import detail as D

HC = 3.3                      # body centre height (3D, after the 1.3x growth); shows 0.707 HC = 2.33 up on screen (prototype height)
R0 = 1.5                      # shell planform radius
HT, HB = 0.74, 0.46           # dome height above / belly depth below the rim
LEG_O = [0.1, 0.3, 0.5, 0.7, 0.9]   # leg orientations (0 = north, clockwise), as vanilla
PALE = (0.62, 1.0, 0.9)       # emissive tissue in the colour pass (the glow layer adds the hue)
CTRL = {}


def knob(b, name, v):
    n = b.n("ShaderNodeValue")
    n.name = name
    n.outputs[0].default_value = v
    CTRL.setdefault(name, []).append(n)
    return n.outputs[0]


def set_knob(name, v):
    for n in CTRL.get(name, []):
        n.outputs[0].default_value = v


def vivid(b, c, sat=1.35, val=1.0):
    """Push a base-colour socket to brighter jewel colour (HD-SPEC: never grey)."""
    hs = b.n("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = sat
    hs.inputs["Value"].default_value = val
    hs.inputs["Fac"].default_value = 1.0
    b.l(c, hs.inputs["Color"])
    return hs.outputs["Color"]


def smix(b, fac, a, c):
    """Scalar mix a + fac (c - a); a, c sockets or floats."""
    return b.math("ADD", b.math("MULTIPLY", fac, b.math("SUBTRACT", c, a)), a)


def displace(b, height, scale):
    """True displacement, rendered through adaptive subdivision (HD-SPEC: bump
    alone reads flat); 'BOTH' keeps the residual detail as bump."""
    dn = b.n("ShaderNodeDisplacement")
    dn.inputs["Midlevel"].default_value = 0.0
    dn.inputs["Scale"].default_value = scale
    b.l(height, dn.inputs["Height"])
    b.l(dn.outputs[0], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"


def adaptive(o, px=1.0):
    """Adaptive subdivision as the last modifier (dices to ~px raw pixels)."""
    for m in list(o.modifiers):
        if m.type == "SUBSURF":
            o.modifiers.remove(m)
    m = o.modifiers.new("dice", "SUBSURF")
    m.levels = 0             # viewport: the base mesh is dense already (keeps the review file light)
    m.render_levels = 1
    m.use_adaptive_subdivision = True
    m.adaptive_space = "PIXEL"
    m.adaptive_pixel_size = px
    return o


def ori_to_xy(o, r=1.0):
    a = 2 * math.pi * o
    return Vector((math.sin(a) * r, math.cos(a) * r, 0))


H = G.hexc
# palette (sRGB hex -> linear)
# ── palettes (HD-SPEC "Bright colour, never grey") ──────────────────────────
# Every surface carries a saturated hue; darkness only in cavities and shadow,
# and even there it is a deep colour (violet, green), never black or grey.
# STALKER_PALETTE=A|B|C picks one; A is the recommendation.
PALETTES = {
    # A: jewel beetle, the brief's olive-gold / teal-gold / blue-violet sweep,
    # plum membranes, green mire mud, ochre-and-coral fungal chimneys
    "A": dict(c1="#c8ac2c", c2="#22b896", c3="#6a5ef0", c4="#8c3cd0", dark="#2a1a5a", worn="#e2c862", chip="#f2dc8a",
              groove="#1c0c34", riser="#240e3a", tub="#d8b860", lich="#a8d040", lich2="#d8f070",
              belly=("#5a1a4a", "#8a2c6a"), memb=("#4a1048", "#8a2a7a"), dirt=(0.012, 0.004, 0.02),
              stem=("#7a4a10", "#b8761c", "#e0a030"), stemfoot=("#6a1a4a", "#a02c6a"), band="#f0c050", top="#f0b860",
              lip=("#c0503c", "#f08a5c"), pore="#2a0820", inner=("#a05a20", "#4a1a10", "#1a0606"), gill="#e09050",
              bone=("#f0d090", "#c08a40", "#3a1a08"), bone_hi="#fff0b0", barn=("#e0a07a", "#a85a40"), barn_hi="#ffd0a8",
              hole="#2a0a10", fung=("#8a3a10", "#d0741c", "#f0b040"), fung_edge="#fff0a0", fung_under=("#e0a060", "#f8d090"),
              cap_dark="#5a4010", cap="#b8fff0", slime="#8ac020", slime_tip="#d0ff90",
              mud=("#1a3a10", "#3e6a14", "#a8b030"), leg_tint=None, leg_mix=0.0),
    # B: emerald and copper, teal-blue flanks, magenta membranes, olive mud
    "B": dict(c1="#d07a28", c2="#1cc060", c3="#1898c8", c4="#5a4ad8", dark="#0e2a2a", worn="#f0b868", chip="#ffd890",
              groove="#06201c", riser="#082a22", tub="#f0a860", lich="#c0d040", lich2="#f0ff80",
              belly=("#5a1040", "#a0205a"), memb=("#5a0a40", "#c02070"), dirt=(0.004, 0.012, 0.01),
              stem=("#4a1a5a", "#8a3a9a", "#c060c0"), stemfoot=("#2a1060", "#5a2aa0"), band="#f070d0", top="#f8a0e0",
              lip=("#e0a020", "#ffd040"), pore="#3a1a00", inner=("#c07a10", "#5a2a08", "#1a0804"), gill="#ffc060",
              bone=("#ffe0a0", "#d09040", "#401a08"), bone_hi="#fff4c0", barn=("#f0c070", "#b07a30"), barn_hi="#fff0b0",
              hole="#2a1404", fung=("#a02a10", "#e05a1c", "#ffa040"), fung_edge="#ffe090", fung_under=("#f0a060", "#ffd8a0"),
              cap_dark="#4a1a40", cap="#c8fff0", slime="#a0d020", slime_tip="#e8ff90",
              mud=("#2a2a08", "#5a5a10", "#b0a030"), leg_tint=None, leg_mix=0.0),
    # C: oil-slick violet: deep blue-violet and magenta with gold edges,
    # teal-green mud, lime chimneys
    "C": dict(c1="#e0b020", c2="#d03ca0", c3="#4a40e0", c4="#2a80e0", dark="#1a0a4a", worn="#f8d060", chip="#fff0a0",
              groove="#10063a", riser="#180840", tub="#f0c060", lich="#60e0a0", lich2="#b0ffd0",
              belly=("#2a0a5a", "#5a1a9a"), memb=("#0a2a5a", "#1a6aa0"), dirt=(0.008, 0.004, 0.024),
              stem=("#2a5a08", "#5a9a10", "#a0d020"), stemfoot=("#0a3a3a", "#1a6a6a"), band="#e0ff60", top="#f0ff80",
              lip=("#c0d010", "#f8f060"), pore="#1a2a00", inner=("#80a010", "#2a4008", "#0a1404"), gill="#d0f060",
              bone=("#fff0a0", "#e0b040", "#3a2a08"), bone_hi="#ffffd0", barn=("#a0e0e0", "#4a9aa8"), barn_hi="#e0ffff",
              hole="#04202a", fung=("#3a1a8a", "#7a3ad0", "#c080ff"), fung_edge="#f0d0ff", fung_under=("#c0a0f0", "#e8d8ff"),
              cap_dark="#1a3a2a", cap="#c0fff0", slime="#30c0a0", slime_tip="#a0fff0",
              mud=("#062a2a", "#105a4a", "#40a080"), leg_tint=None, leg_mix=0.0),
}
PAL_NAME = os.environ.get("STALKER_PALETTE", "A")
_P = PALETTES[PAL_NAME]


def P(key, i=None):
    v = _P[key]
    if i is not None:
        v = v[i]
    return H(v) if isinstance(v, str) else v


OLIVE_GOLD, TEAL_GOLD, BLUE_VIOLET, VIOLET_DEEP = P("c1"), P("c2"), P("c3"), P("c4")
CHITIN_DARK = P("dark")
WORN = P("worn")
MUD_WET, MUD, MUD_DRY = P("mud", 0), P("mud", 1), P("mud", 2)
SLIME = P("slime")
BARNACLE, BARNACLE_D = P("barn", 0), P("barn", 1)
LICHEN = P("lich")


# ── shared material blocks ─────────────────────────────────────────────────
def hue_field(b, span=1.6):
    """Jewel-beetle chameleon field: fixed to the creature (front olive-gold,
    flanks teal-gold, rear blue-violet) plus view angle and noise, so every
    sprite direction shows a different dominant hue."""
    oc = b.n("ShaderNodeSeparateXYZ")
    b.l(b.n("ShaderNodeTexCoord").outputs["Object"], oc.inputs[0])
    # angle around the body, 0 at the front: a smooth 0..1 via (1 - cos)/2
    ang = b.math("ARCTAN2", oc.outputs["X"], oc.outputs["Y"])
    around = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, b.math("COSINE", ang)), 0.5)
    side = b.math("ABSOLUTE", b.math("SINE", ang))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.45)
    nz = b.noise(b.coords(1.0), 1.4, 3, 0.5, 0.6)
    f = b.math("ADD", b.math("MULTIPLY", around, 0.62), b.math("MULTIPLY", lw.outputs["Facing"], 0.42))
    f = b.math("ADD", f, b.math("MULTIPLY", b.math("SUBTRACT", nz.outputs["Fac"], 0.5), 0.35))
    return f, side


def chameleon(b, f, side):
    """Diffuse structural base from the hue field: olive-gold -> teal-gold ->
    blue-violet. Mid-dark, so the key light shapes it."""
    c = b.ramp(f, [(0.05, OLIVE_GOLD), (0.38, TEAL_GOLD), (0.7, BLUE_VIOLET), (1.0, VIOLET_DEEP)])
    # the flanks lean teal-gold
    c = b.mix(b.math("MULTIPLY", side, 0.25), c, TEAL_GOLD)
    return c


def film(b, mask, f, lo=250.0, hi=520.0, ior=1.5):
    t = b.maprange(f, 0.0, 1.2, lo, hi)
    b.set("Thin Film Thickness", b.math("MULTIPLY", t, mask))
    b.set("Thin Film IOR", ior)


def mud_layer(b, c, rough, low, cav, v):
    """Mire mud: wet and dark in crevices and on low parts, drier and paler on
    up-facing lumps; slime streaks. Returns colour, roughness, mud mask."""
    n1 = b.noise(v, 6.0, 6, 0.65, 0.4)
    n2 = b.noise(v, 22.0, 4, 0.6)
    crev = b.maprange(cav, 0.55, 0.3)
    m = b.math("MAXIMUM", b.math("MULTIPLY", crev, b.maprange(n1.outputs["Fac"], 0.5, 0.62)),
               b.math("MULTIPLY", low, b.maprange(n1.outputs["Fac"], 0.48, 0.64)), clamp=True)
    up = D.up_facing(b, 0.3, 0.9)
    dry = b.math("MULTIPLY", b.math("MULTIPLY", up, m), b.maprange(n2.outputs["Fac"], 0.45, 0.62), clamp=True)
    mc = b.ramp(n2.outputs["Fac"], [(0.3, MUD_WET), (0.7, MUD)])
    mc = b.mix(dry, mc, MUD_DRY)
    c = b.mix(m, c, mc)
    r = smix(b, m, rough, b.maprange(dry, 0.0, 1.0, 0.24, 0.9))
    return c, r, m


# ── materials ──────────────────────────────────────────────────────────────
def relief(b, v, kind="shell"):
    """Medium and fine relief heights (0..~1) shared by colour, roughness and
    displacement: a raised scale network split by grooves (warped Voronoi,
    two sizes so it never reads as a swatch), tubercles, pits, and grain.
    Returns dict of sockets."""
    warp = b.noise(v, 3.0, 3, 0.5, 0.0).outputs["Color"]
    wv = b.n("ShaderNodeMix")
    wv.data_type = "VECTOR"
    wv.inputs[0].default_value = 0.22
    b.l(v, wv.inputs[4])
    b.l(warp, wv.inputs[5])
    vw = wv.outputs[1]
    big = b.voronoi(vw, 24.0 if kind == "shell" else 19.0, "DISTANCE_TO_EDGE")
    sml = b.voronoi(vw, 61.0 if kind == "shell" else 47.0, "DISTANCE_TO_EDGE")
    mixn = b.maprange(b.noise(v, 2.2, 2).outputs["Fac"], 0.4, 0.6)
    g1 = b.maprange(big.outputs["Distance"], 0.0, 0.16)          # 0 in a groove, 1 on the cell top
    g2 = b.maprange(sml.outputs["Distance"], 0.0, 0.18)
    scales = smix(b, mixn, b.math("POWER", g1, 0.6), b.math("POWER", g2, 0.6))
    groove = b.math("SUBTRACT", 1.0, b.math("MINIMUM", g1, b.math("ADD", g2, 0.35)))
    # breakup: crusty patches and smoother polished patches, so the network
    # never reads as one repeated swatch
    patch = b.maprange(b.noise(v, 1.7, 3, 0.55, 0.4).outputs["Fac"], 0.36, 0.64, 0.2, 1.0)
    scales = b.math("ADD", b.math("MULTIPLY", scales, patch), b.math("MULTIPLY", b.math("SUBTRACT", 1.0, patch), 0.6))
    groove = b.math("MULTIPLY", groove, patch)
    tb = b.voronoi(v, 13.0, "F1")
    tub = b.math("POWER", b.maprange(tb.outputs["Distance"], 0.42, 0.0), 2.0)
    pt = b.voronoi(v, 75.0, "F1", 0.9)
    pit = b.math("MULTIPLY", b.maprange(pt.outputs["Distance"], 0.22, 0.05), b.maprange(b.noise(v, 5.0, 2).outputs["Fac"], 0.45, 0.6))
    grain = b.noise(v, 190.0, 3, 0.6).outputs["Fac"]
    return {"scales": scales, "groove": groove, "tub": tub, "pit": pit, "grain": grain}


def m_shell():
    """Scutes: mid-dark chameleon chitin. Relief at three scales (geometry:
    plates, bevels, growth rings; displacement: scale network, tubercles,
    pits, chips; bump: grain). Values from near-black grooves to bright
    chipped edges; roughness from polished plate tops to dusty mud."""
    b = G.NB("shell")
    v = b.coords(1.0)
    seam = b.attr("seam")       # 1 in the seam groove
    bevel = b.attr("bevel")     # 1 on the raised plate border
    riser = b.attr("riser")     # 1 on a growth-ring step
    areola = b.attr("areola")   # 1 on the plate's rough centre
    under = b.attr("under")     # 1 on the belly
    low = b.attr("low")         # 1 near the rim edge and under it
    plate = b.attr("plate")     # per-plate random
    vein = b.attr("vein")       # glowing veins near the crown
    glow = knob(b, "GLOW", 1.0)
    R = relief(b, v)
    f, side = hue_field(b)
    f = b.math("ADD", f, b.math("MULTIPLY", b.math("SUBTRACT", plate, 0.5), 0.22))
    c = chameleon(b, f, side)
    mott = b.noise(v, 9.0, 6, 0.6, 0.3)
    c = b.mix(b.math("MULTIPLY", b.maprange(mott.outputs["Fac"], 0.35, 0.65), 0.14), c, CHITIN_DARK)
    c = b.mix(b.math("MULTIPLY", plate, 0.12), c, CHITIN_DARK)
    # scale tops a touch lighter, grooves near black
    c = b.mix(b.math("MULTIPLY", R["scales"], 0.15), c, b.mix(0.4, c, WORN))
    c = b.mix(b.math("MULTIPLY", R["groove"], 0.32), c, P("groove"))
    c = b.mix(b.math("MULTIPLY", riser, 0.75), c, P("riser"))
    # worn bevels and chips: bright chitin showing through
    gn = b.noise(v, 40.0, 4, 0.65)
    wear = b.math("MULTIPLY", bevel, b.maprange(gn.outputs["Fac"], 0.36, 0.58, 0.2, 1.0), clamp=True)
    c = b.mix(b.math("MULTIPLY", wear, 0.7), c, WORN)
    cn = b.noise(v, 70.0, 4, 0.7)
    chips = b.math("MULTIPLY", b.math("MAXIMUM", bevel, b.math("MULTIPLY", R["scales"], 0.25)), b.maprange(cn.outputs["Fac"], 0.6, 0.66), clamp=True)
    c = b.mix(chips, c, P("chip"))
    # areola: rough, paler, tubercled
    tubm = b.math("MULTIPLY", R["tub"], areola)
    c = b.mix(b.math("MULTIPLY", areola, 0.45), c, b.mix(0.55, WORN, CHITIN_DARK))
    c = b.mix(b.math("MULTIPLY", tubm, 0.6), c, P("tub"))
    # lichen crusts on some plates (up-facing)
    ln = b.noise(v, 3.2, 5, 0.6)
    lv = b.voronoi(v, 26.0, "F1")
    lich = b.math("MULTIPLY", b.maprange(ln.outputs["Fac"], 0.6, 0.68), b.maprange(lv.outputs["Distance"], 0.5, 0.2), clamp=True)
    lich = b.math("MULTIPLY", lich, D.up_facing(b, 0.4, 0.9))
    c = b.mix(lich, c, b.mix(R["grain"], LICHEN, P("lich2")))
    # belly: dark plum-brown leathery
    bn = b.noise(v, 14.0, 5)
    c = b.mix(under, c, b.ramp(bn.outputs["Fac"], [(0.3, P("belly", 0)), (0.7, P("belly", 1))]))
    # roughness: polished scale tops, satin elsewhere, rough wear and chips
    rough = b.maprange(b.noise(v, 11.0, 3).outputs["Fac"], 0.3, 0.7, 0.22, 0.4)
    rough = smix(b, b.math("MULTIPLY", R["scales"], 0.5), rough, 0.13)
    rough = smix(b, wear, rough, 0.62)
    rough = smix(b, chips, rough, 0.72)
    rough = smix(b, areola, rough, 0.6)
    rough = smix(b, lich, rough, 0.92)
    rough = smix(b, under, rough, 0.55)
    cav = D.cavity(b, 0.05)
    c, rough, mud = mud_layer(b, c, rough, b.math("MAXIMUM", low, b.math("MULTIPLY", seam, 0.8)), cav, v)
    c = G.ao_dirt(b, c, 0.04, 0.2, P("dirt"), 0.3)
    c = vivid(b, c, 1.4)
    b.set("Base Color", c)
    b.set("Roughness", rough)
    clean = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, mud), b.math("SUBTRACT", 1.0, b.math("MAXIMUM", wear, chips)), clamp=True)
    clean = b.math("MULTIPLY", clean, b.math("SUBTRACT", 1.0, b.math("MAXIMUM", areola, b.math("MAXIMUM", lich, under))), clamp=True)
    b.set("Metallic", b.math("MULTIPLY", clean, 0.2))
    film(b, b.math("MULTIPLY", clean, 0.6), f)
    b.set("Specular IOR Level", b.math("ADD", 0.22, b.math("MULTIPLY", clean, 0.3)))
    b.set("Coat Weight", b.math("MULTIPLY", mud, 0.35))
    b.set("Coat Roughness", 0.12)
    # displacement (medium relief), units: tiles before the root scale
    h = b.math("MULTIPLY", R["scales"], b.math("SUBTRACT", 1.0, b.math("MULTIPLY", under, 0.6)))
    h = b.math("ADD", h, b.math("MULTIPLY", tubm, 1.6))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", R["pit"], 0.9))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", chips, 0.9))
    h = b.math("ADD", h, b.math("MULTIPLY", lich, b.math("MULTIPLY", R["grain"], 1.2)))
    h = b.math("ADD", h, b.math("MULTIPLY", mud, b.math("MULTIPLY", b.noise(v, 18.0, 4).outputs["Fac"], 0.8)))
    displace(b, h, 0.011)
    b.set("Normal", b.bump(R["grain"], 0.35, 0.002))
    # mad (RAGE 1, the mad glow sheet only): bioluminescent cracks flare along
    # most plate seams across the whole shell, not just near the crown
    rage = knob(b, "RAGE", 0.0)
    rmask = b.maprange(b.noise(v, 2.6, 3, 0.5, 0.5).outputs["Fac"], 0.38, 0.55)
    rseam = b.math("MULTIPLY", b.math("POWER", seam, 2.0), b.math("MULTIPLY", rmask, b.math("SUBTRACT", 1.0, under)))
    e = b.math("ADD", b.math("MULTIPLY", b.math("POWER", vein, 3.0), b.math("MULTIPLY", glow, 0.7)),
               b.math("MULTIPLY", rseam, b.math("MULTIPLY", rage, 1.5)))
    b.emit(PALE, e)
    return b.done()


def m_membrane():
    """Joint and neck membranes: dark wet tissue with an oil-slick film."""
    b = G.NB("membrane")
    v = b.coords(1.0)
    n = b.noise(v, 10.0, 5, 0.6)
    c = b.ramp(n.outputs["Fac"], [(0.3, P("memb", 0)), (0.7, P("memb", 1))])
    cav = D.cavity(b, 0.05)
    c = G.ao_dirt(b, c, 0.05, 0.3, P("dirt"), 0.8)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(n.outputs["Fac"], 0.3, 0.7, 0.14, 0.3))
    t = b.maprange(b.noise(v, 3.0, 3, 0.5, 1.2).outputs["Fac"], 0.25, 0.75, 280.0, 900.0)
    b.set("Thin Film Thickness", t)
    b.set("Thin Film IOR", 1.4)
    b.set("Specular IOR Level", 0.8)
    wr = b.noise(v, 30.0, 4, 0.6, 1.5)
    b.set("Normal", b.bump(wr.outputs["Fac"], 0.35, 0.01))
    return b.done()


def m_chimney():
    """Fungal chimneys: ochre-olive banded stems with an oil-slick wet neck, a
    pale porous rim whose pores glow, and a glowing gilled throat."""
    b = G.NB("chimney")
    v = b.coords(1.0)
    region = b.attr("region")    # 0 outer, 0.5 lip, 1 inner
    depth = b.attr("depth")      # inner depth 0..1
    up = b.attr("up")            # 0 at the foot .. 1 at the lip
    band = b.attr("band")        # 1 on a growth band's lip
    gill = b.attr("gill")        # inner gill ridges
    pore = b.attr("pore")        # 1 in a pore of the rim
    glow = knob(b, "GLOW", 1.0)
    mott = b.noise(v, 7.0, 6, 0.6, 0.4)
    m = mott.outputs["Fac"]
    stem = b.ramp(m, [(0.25, P("stem", 0)), (0.55, P("stem", 1)), (0.85, P("stem", 2))])
    foot = b.ramp(m, [(0.3, P("stemfoot", 0)), (0.7, P("stemfoot", 1))])
    outer = b.mix(b.maprange(up, 0.05, 0.35), foot, stem)
    outer = b.mix(b.math("MULTIPLY", band, 0.6), outer, P("band"))
    outer = b.mix(b.math("MULTIPLY", b.maprange(up, 0.75, 1.0), 0.6), outer, P("top"))
    lipc = b.ramp(b.noise(v, 30.0, 4).outputs["Fac"], [(0.3, P("lip", 0)), (0.7, P("lip", 1))])
    lipc = b.mix(pore, lipc, P("pore"))
    inner = b.ramp(depth, [(0.0, P("inner", 0)), (0.25, P("inner", 1)), (1.0, P("inner", 2))])
    inner = b.mix(b.math("MULTIPLY", gill, 0.5), inner, P("gill"))
    c = b.mix(b.maprange(region, 0.15, 0.4), outer, lipc)
    c = b.mix(b.maprange(region, 0.6, 0.8), c, inner)
    cav = D.cavity(b, 0.05)
    low = b.maprange(up, 0.25, 0.0)
    c, rough0, mud = mud_layer(b, c, b.maprange(m, 0.3, 0.7, 0.42, 0.6), low, cav, v)
    c = G.ao_dirt(b, c, 0.05, 0.3, P("dirt"), 0.85)
    c = vivid(b, c, 1.25)
    b.set("Base Color", c)
    wet = b.math("MULTIPLY", b.maprange(region, 0.3, 0.0), b.math("MULTIPLY", b.maprange(up, 0.15, 0.4), b.maprange(up, 0.95, 0.7)))
    wet = b.math("MULTIPLY", wet, b.maprange(b.noise(v, 2.5, 3).outputs["Fac"], 0.4, 0.6), clamp=True)
    b.set("Roughness", smix(b, wet, smix(b, b.maprange(region, 0.3, 0.5), rough0, 0.85), 0.16))
    b.set("Thin Film Thickness", b.math("MULTIPLY", wet, b.maprange(b.noise(v, 4.0, 3).outputs["Fac"], 0.3, 0.7, 300, 850)))
    b.set("Thin Film IOR", 1.4)
    b.set("Specular IOR Level", b.math("ADD", 0.4, b.math("MULTIPLY", wet, 0.5)))
    b.set("Subsurface Weight", 0.1)
    b.set("Subsurface Radius", (0.4, 0.6, 0.2))
    b.set("Subsurface Scale", 0.03)
    porous = b.voronoi(v, 34.0, "F1")
    fine = b.noise(v, 90.0, 3)
    h = b.math("ADD", b.math("MULTIPLY", fine.outputs["Fac"], 0.3), b.math("MULTIPLY", b.maprange(porous.outputs["Distance"], 0.0, 0.35), 0.4))
    h = b.math("ADD", h, b.math("MULTIPLY", pore, -0.8))
    rl = relief(b, v, "leg")
    hd = b.math("ADD", b.math("MULTIPLY", rl["scales"], b.maprange(region, 0.3, 0.0)), b.math("MULTIPLY", band, 0.8))
    hd = b.math("SUBTRACT", hd, b.math("MULTIPLY", b.maprange(porous.outputs["Distance"], 0.25, 0.05), b.math("MULTIPLY", b.maprange(region, 0.3, 0.5), 1.2)))
    hd = b.math("SUBTRACT", hd, b.math("MULTIPLY", pore, 1.2))
    displace(b, hd, 0.009)
    b.set("Normal", b.bump(h, 0.4, 0.004))
    # glow: deep throat, gill edges, and the pores of the rim
    throat = b.math("MULTIPLY", b.maprange(region, 0.6, 0.9), b.maprange(depth, 0.12, 0.6))
    throat = b.math("ADD", throat, b.math("MULTIPLY", b.math("MULTIPLY", gill, b.maprange(depth, 0.05, 0.5)), 0.6))
    pg = b.math("MULTIPLY", pore, b.math("MULTIPLY", b.maprange(region, 0.3, 0.5), 0.35))
    e = b.math("MAXIMUM", throat, pg)
    rage = knob(b, "RAGE", 0.0)
    # mad: the throats blaze, the rim pores burn and the growth bands glow faintly
    e = b.math("ADD", e, b.math("MULTIPLY", rage, b.math("ADD", b.math("MULTIPLY", pore, 0.6), b.math("MULTIPLY", band, b.math("MULTIPLY", b.maprange(up, 0.3, 0.9), 0.35)))))
    b.emit(PALE, b.math("MULTIPLY", e, b.math("MULTIPLY", glow, 1.25)))
    return b.done()


def m_bone():
    """Ivory knobs, mandibles, claws: chipped bone with a dark tip."""
    b = G.NB("bone")
    tip = b.attr("tip")
    v = b.coords(1.0)
    nz = b.noise(v, 24.0, 5)
    c = b.ramp(tip, [(0.0, P("bone", 0)), (0.55, P("bone", 1)), (1.0, P("bone", 2))])
    c = b.mix(b.math("MULTIPLY", nz.outputs["Fac"], 0.3), c, P("bone_hi"))
    cav = D.cavity(b, 0.04)
    c, r, mud = mud_layer(b, c, 0.4, b.maprange(tip, 0.3, 0.0, 0.0, 0.3), cav, v)
    c = G.ao_dirt(b, c, 0.04, 0.3, P("dirt"), 0.8)
    b.set("Base Color", c)
    b.set("Roughness", r)
    b.set("Coat Weight", 0.25)
    b.set("Coat Roughness", 0.2)
    rings = b.n("ShaderNodeTexWave")
    rings.inputs["Scale"].default_value = 30.0
    rings.inputs["Distortion"].default_value = 3.0
    b.l(v, rings.inputs["Vector"])
    b.set("Normal", b.bump(b.math("ADD", nz.outputs["Fac"], b.math("MULTIPLY", rings.outputs["Fac"], 0.4)), 0.4, 0.008))
    return b.done()


def m_barnacle():
    b = G.NB("barnacle")
    v = b.coords(1.0)
    hole = b.attr("hole")
    rib = b.attr("rib")
    n = b.noise(v, 40.0, 4)
    c = b.ramp(n.outputs["Fac"], [(0.3, BARNACLE_D), (0.7, BARNACLE)])
    c = b.mix(b.math("MULTIPLY", rib, 0.4), c, P("barn_hi"))
    c = b.mix(hole, c, P("hole"))
    cav = D.cavity(b, 0.03)
    c, r, mud = mud_layer(b, c, 0.8, b.val(0.0), cav, v)
    c = G.ao_dirt(b, c, 0.03, 0.3, P("dirt"), 0.85)
    b.set("Base Color", c)
    b.set("Roughness", r)
    b.set("Normal", b.bump(b.math("ADD", n.outputs["Fac"], rib), 0.4, 0.004))
    return b.done()


def m_fungus():
    """Bracket fungi: banded ochre shelves with a pale growing edge, gills
    below."""
    b = G.NB("fungus")
    v = b.coords(1.0)
    zone = b.attr("zone")     # concentric zone 0..1 from the attachment to the edge
    top = b.attr("top")       # 1 top surface, 0 underside
    zw = b.math("FRACT", b.math("MULTIPLY", zone, 5.0))
    zc = b.ramp(zw, [(0.0, P("fung", 0)), (0.5, P("fung", 1)), (1.0, P("fung", 2))])
    zc = b.mix(b.maprange(zone, 0.82, 0.95), zc, P("fung_edge"))
    under = b.ramp(b.noise(v, 60.0, 3).outputs["Fac"], [(0.3, P("fung_under", 0)), (0.7, P("fung_under", 1))])
    c = b.mix(top, under, zc)
    c = G.ao_dirt(b, c, 0.04, 0.3, P("dirt"), 0.85)
    b.set("Base Color", c)
    b.set("Roughness", 0.7)
    b.set("Subsurface Weight", 0.15)
    b.set("Subsurface Radius", (0.5, 0.3, 0.15))
    b.set("Subsurface Scale", 0.02)
    b.set("Normal", b.bump(b.math("ADD", zw, b.math("MULTIPLY", b.noise(v, 80.0, 3).outputs["Fac"], 0.5)), 0.35, 0.005))
    return b.done()


def m_glowcap():
    """Tiny bioluminescent pinhead fungi near the crown."""
    b = G.NB("glowcap")
    cap = b.attr("cap")
    glow = knob(b, "GLOW", 1.0)
    b.set("Base Color", b.mix(cap, P("cap_dark"), P("cap")))
    b.set("Roughness", 0.35)
    b.set("Subsurface Weight", 0.3)
    b.set("Subsurface Radius", (0.2, 0.6, 0.5))
    b.set("Subsurface Scale", 0.02)
    rage = knob(b, "RAGE", 0.0)
    b.emit(PALE, b.math("MULTIPLY", b.math("POWER", cap, 2.0), b.math("MULTIPLY", glow, b.math("ADD", 2.2, b.math("MULTIPLY", rage, 1.5)))))
    return b.done()


def m_slime():
    """Mire slime strands: glossy translucent olive, the drop ends glow faintly."""
    b = G.NB("slime")
    tip = b.attr("tip")
    glow = knob(b, "GLOW", 1.0)
    b.set("Base Color", b.mix(tip, SLIME, P("slime_tip")))
    b.set("Roughness", 0.08)
    b.set("Coat Weight", 1.0)
    b.set("Coat Roughness", 0.05)
    b.set("Subsurface Weight", 0.4)
    b.set("Subsurface Radius", (0.3, 0.6, 0.2))
    b.set("Subsurface Scale", 0.03)
    b.emit(PALE, b.math("MULTIPLY", b.math("POWER", tip, 3.0), b.math("MULTIPLY", glow, 1.2)))
    return b.done()


def m_mudclump():
    b = G.NB("mudclump")
    v = b.coords(1.0)
    n = b.noise(v, 12.0, 6, 0.65)
    c = b.ramp(n.outputs["Fac"], [(0.3, MUD_WET), (0.65, MUD), (0.9, MUD_DRY)])
    up = D.up_facing(b, 0.3, 0.9)
    c = b.mix(b.math("MULTIPLY", up, 0.5), c, MUD_DRY)
    c = G.ao_dirt(b, c, 0.04, 0.3, P("dirt"), 0.85)
    b.set("Base Color", c)
    b.set("Roughness", smix(b, up, 0.22, 0.85))
    b.set("Coat Weight", b.math("MULTIPLY", b.math("SUBTRACT", 1.0, up), 0.5))
    b.set("Normal", b.bump(b.noise(v, 50.0, 4).outputs["Fac"], 0.5, 0.008))
    return b.done()


def m_eye():
    b = G.NB("eye")
    glow = knob(b, "GLOW", 1.0)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.3)
    b.set("Base Color", (0.01, 0.012, 0.012))
    b.set("Roughness", 0.05)
    b.set("Coat Weight", 1.0)
    b.emit(PALE, b.math("MULTIPLY", b.maprange(lw.outputs["Facing"], 0.0, 0.7, 1.4, 0.3), glow))
    return b.done()


def m_leg():
    """Leg plates: chameleon chitin bands with worn, chipped lips, a scale
    network and pits displaced into them, oil-slick membrane in the tucked
    gaps, a pale keel, mud toward the foot."""
    b = G.NB("leg")
    v = b.coords(1.0)
    jn = b.attr("jn")          # 1 in a band gap (membrane)
    lip = b.attr("lip")        # 1 on a band's rolled lip
    keel = b.attr("keel")      # 1 along the dorsal keel
    low = b.attr("low")        # 1 toward the foot (mud)
    R = relief(b, v, "leg")
    f, side = hue_field(b)
    c = chameleon(b, f, side)
    # legs are earthier than the shell: chameleon only as a tint over mauve-brown
    mott = b.noise(v, 14.0, 6, 0.6, 0.3)
    c = b.mix(b.math("MULTIPLY", b.maprange(mott.outputs["Fac"], 0.35, 0.65), 0.2), c, CHITIN_DARK)
    c = b.mix(b.math("MULTIPLY", R["scales"], 0.15), c, b.mix(0.4, c, WORN))
    c = b.mix(b.math("MULTIPLY", R["groove"], 0.18), c, P("groove"))
    # ring folds across the segment (local Z runs along it), strongest near the tucks
    oz = b.n("ShaderNodeSeparateXYZ")
    b.l(b.n("ShaderNodeTexCoord").outputs["Object"], oz.inputs[0])
    wave = b.n("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 3.2
    wave.inputs["Distortion"].default_value = 5.0
    wave.inputs["Detail"].default_value = 3.0
    wave.inputs["Detail Scale"].default_value = 1.5
    b.l(v, wave.inputs["Vector"])
    folds = b.math("MULTIPLY", b.maprange(wave.outputs["Fac"], 0.25, 0.75), b.math("ADD", 0.35, b.math("MULTIPLY", jn, 0.65)))
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, folds), 0.35), c, P("groove"))
    gn = b.noise(v, 50.0, 4, 0.65)
    wear = b.math("MULTIPLY", b.math("MAXIMUM", lip, b.math("MULTIPLY", keel, 0.7)), b.maprange(gn.outputs["Fac"], 0.36, 0.58, 0.25, 1.0), clamp=True)
    c = b.mix(b.math("MULTIPLY", wear, 0.7), c, WORN)
    cn = b.noise(v, 80.0, 4, 0.7)
    chips = b.math("MULTIPLY", b.math("MAXIMUM", lip, b.math("MULTIPLY", keel, 0.6)), b.maprange(cn.outputs["Fac"], 0.58, 0.64), clamp=True)
    c = b.mix(chips, c, P("chip"))
    memb = b.ramp(mott.outputs["Fac"], [(0.3, P("memb", 0)), (0.7, P("memb", 1))])
    c = b.mix(jn, c, memb)
    rough = b.maprange(b.noise(v, 18.0, 3).outputs["Fac"], 0.3, 0.7, 0.2, 0.42)
    rough = smix(b, b.math("MULTIPLY", R["scales"], 0.5), rough, 0.13)
    rough = smix(b, wear, rough, 0.62)
    rough = smix(b, chips, rough, 0.72)
    rough = smix(b, jn, rough, 0.3)
    cav = D.cavity(b, 0.04)
    c, rough, mud = mud_layer(b, c, rough, low, cav, v)
    c = G.ao_dirt(b, c, 0.04, 0.35, P("dirt"), 0.6)
    c = vivid(b, c, 1.35)
    b.set("Base Color", c)
    b.set("Roughness", rough)
    clean = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, mud), b.math("SUBTRACT", 1.0, b.math("MAXIMUM", b.math("MAXIMUM", wear, chips), jn)), clamp=True)
    b.set("Metallic", b.math("MULTIPLY", clean, 0.06))
    t_pl = b.maprange(f, 0.0, 1.2, 250.0, 520.0)
    t_mb = b.maprange(b.noise(v, 2.0, 2, 0.4, 0.5).outputs["Fac"], 0.25, 0.75, 300.0, 700.0)
    t = b.math("ADD", b.math("MULTIPLY", t_pl, clean), b.math("MULTIPLY", t_mb, jn))
    b.set("Thin Film Thickness", t)
    b.set("Thin Film IOR", 1.45)
    b.set("Specular IOR Level", b.math("ADD", 0.22, b.math("MULTIPLY", b.math("MAXIMUM", clean, jn), 0.3)))
    wr = b.noise(v, 45.0, 4, 0.6, 2.0).outputs["Fac"]        # membrane wrinkles
    plate_h = b.math("SUBTRACT", b.math("SUBTRACT", b.math("MULTIPLY", R["scales"], 0.45), b.math("MULTIPLY", R["pit"], 0.9)), b.math("MULTIPLY", chips, 0.9))
    plate_h = b.math("ADD", plate_h, b.math("MULTIPLY", folds, 0.9))
    h = smix(b, jn, plate_h, b.math("MULTIPLY", wr, 0.8))
    h = b.math("ADD", h, b.math("MULTIPLY", mud, b.math("MULTIPLY", b.noise(v, 18.0, 4).outputs["Fac"], 0.8)))
    displace(b, h, 0.008)
    b.set("Normal", b.bump(R["grain"], 0.35, 0.002))
    return b.done()


M = {}


def make_materials():
    M.update(shell=m_shell(), membrane=m_membrane(), chimney=m_chimney(), bone=m_bone(), barnacle=m_barnacle(),
             fungus=m_fungus(), glowcap=m_glowcap(), slime=m_slime(), mud=m_mudclump(), eye=m_eye(), leg=m_leg())


# ── shell ──────────────────────────────────────────────────────────────────
# Tortoise scute layout: vertebral plates down the midline, costal plates
# either side, a ring of marginal plates at the rim (one rim tooth each).
# Plates are nearest-seed cells in planform coordinates (x, y) / R, warped so
# the seams wander.
N_MARG = 24


def _seeds():
    rng = random.Random(7)
    pts, kind = [], []
    for y in (0.6, 0.29, -0.02, -0.33, -0.6):
        pts.append((rng.uniform(-0.03, 0.03), y))
        kind.append(0)
    for sx in (-1, 1):
        for a, r in ((60, 0.62), (24, 0.66), (-12, 0.68), (-50, 0.64)):
            aa = math.radians(a + rng.uniform(-5, 5))
            pts.append((sx * math.cos(aa) * r, math.sin(aa) * r))
            kind.append(1)
    for k in range(N_MARG):
        a = 2 * math.pi * (k + 0.5) / N_MARG + rng.uniform(-0.04, 0.04)
        pts.append((math.cos(a) * 1.02, math.sin(a) * 1.02))
        kind.append(2)
    return pts, kind


SEEDS, KIND = _seeds()
SEED_R = [G.hash01(i, 77) for i in range(len(SEEDS))]
# plate levels: vertebral plates highest, marginal lowest (steps at the seams)
LEVEL = [0.022 if k == 0 else (0.012 if k == 1 else 0.0) for k in KIND]
_KD = kdtree.KDTree(len(SEEDS))
for _i, (_x, _y) in enumerate(SEEDS):
    _KD.insert(Vector((_x, _y, 0)), _i)
_KD.balance()


def planform(alpha):
    """Shell radius at math angle alpha (0 = +X, ccw): a rounded pentagon with
    shallow notches where the legs come out, one blunt tooth per marginal
    plate, a little longer at the front."""
    r = 1.0
    for o in LEG_O:
        la = math.pi / 2 - 2 * math.pi * o
        d = math.atan2(math.sin(alpha - la), math.cos(alpha - la))
        r -= 0.05 * math.exp(-(d / 0.2) ** 2)
    q = (alpha / (2 * math.pi) * N_MARG) % 1.0
    r += 0.03 * math.sin(math.pi * q) ** 2
    r *= 1.0 + 0.05 * math.sin(alpha) - 0.025 * math.cos(2 * alpha)
    return R0 * r


def cells(px, py):
    wx = px + 0.04 * noise.noise(Vector((px * 3.0, py * 3.0, 1.3)))
    wy = py + 0.04 * noise.noise(Vector((px * 3.0, py * 3.0, 7.9)))
    (c1, i1, d1), (c2, i2, d2) = _KD.find_n(Vector((wx, wy, 0)), 2)
    return i1, i2, d1, d2


CROWN_C = (-0.1, -0.28)


def scute(px, py):
    """Height offset and attributes of the shell top at planform (px, py)."""
    i, i2, d1, d2 = cells(px, py)
    e = (d2 - d1)                                  # ~2x the distance to the seam
    pr = SEED_R[i]
    kind = KIND[i]
    # bevelled raised plate: a deep narrow seam, a rounded bevel that catches the light
    prof = 1 - math.exp(-e / 0.028)
    h = 0.05 * prof + LEVEL[i] * G.smoothstep(0.0, 0.03, e)
    # stepped growth rings parallel to the plate edge; the areola is the centre
    rw = 0.05 if kind != 2 else 0.04
    q = (e - 0.03) / rw
    nring = 4 if kind != 2 else 2
    riser = 0.0
    if q > 0:
        k = min(nring, math.floor(q))
        fr = q - math.floor(q)
        st = k + (G.smoothstep(0.78, 1.0, fr) if k < nring else 0.0)
        h += 0.0075 * st
        riser = (1 - abs(2 * G.smoothstep(0.7, 1.0, fr) - 1)) * (1.0 if k < nring else 0.0)
    areola = G.smoothstep(nring * rw + 0.01, nring * rw + 0.05, e - 0.03)
    # domed areola with tubercles
    h += 0.02 * areola * (0.5 + pr)
    vd, vp = noise.voronoi(Vector((px * 18.0, py * 18.0, 0.3)), distance_metric="DISTANCE")
    tub = max(0.0, 1.0 - vd[0] / 0.38) ** 1.6
    h += 0.024 * tub * areola * (0.4 + 0.6 * G.hash01(int(vp[0].x * 97), int(vp[0].y * 89), 5))
    # big lumps and crust
    h += 0.03 * G.fbm(Vector((px, py, 0.5)) * 2.4 + Vector((0, i * 0.37, 0)), 2)
    h += 0.008 * G.fbm(Vector((px, py, 1.7)) * 14.0, 3) * G.smoothstep(0.01, 0.04, e)
    # the crown sits on a fleshy mound
    cd = math.hypot(px - CROWN_C[0], py - CROWN_C[1])
    h += 0.11 * math.exp(-cd * cd / 0.1)
    seam = 1.0 - G.smoothstep(0.004, 0.022, e)
    bevel = G.smoothstep(0.01, 0.025, e) * (1.0 - G.smoothstep(0.035, 0.06, e))
    vein = seam * (1.0 - G.smoothstep(0.28, 0.6, cd)) * G.smoothstep(-0.1, 0.25, noise.noise(Vector((px * 5, py * 5, 3.3))))
    return h, {"seam": seam, "bevel": bevel, "riser": riser * (1 - areola), "areola": areola, "plate": pr, "vein": vein}


V_TOP, V_RIM = 0.58, 0.66       # param split: top dome | rolled rim | underside
RHO_MAX = 1.06


def top_z(rho):
    return HT * (1 - min(1.0, rho) ** 2.3) - 0.08 * G.smoothstep(0.88, RHO_MAX, rho)


def shell_point(u, v):
    alpha = 2 * math.pi * u
    R = planform(alpha)
    ca, sa = math.cos(alpha), math.sin(alpha)
    if v <= V_TOP:
        rho = RHO_MAX * (v / V_TOP) ** 0.85
        r = R * (rho if rho <= 1 else 1 + (rho - 1) * 1.5)
        z = top_z(rho)
        slope = HT * 2.3 * min(1.0, rho) ** 1.3 / R
        nrm = Vector((slope * ca, slope * sa, 1.0)).normalized()
        px, py = ca * min(rho, 1.04), sa * min(rho, 1.04)
        h, at = scute(px, py)
        h *= 1.0 - 0.4 * G.smoothstep(1.0, RHO_MAX, rho)
        at["under"] = 0.0
        at["low"] = G.smoothstep(0.86, 1.04, rho) * 0.6
    elif v <= V_RIM:
        # the rolled marginal edge: thick, curling down and in
        k = (v - V_TOP) / (V_RIM - V_TOP)
        th = math.pi * k
        r0 = R * (1 + (RHO_MAX - 1) * 1.5)
        z0 = top_z(RHO_MAX)
        r = r0 + 0.05 * math.sin(th)
        z = z0 - 0.11 * (1 - math.cos(th)) / 2
        nrm = Vector((ca * math.sin(th + 0.3), sa * math.sin(th + 0.3), math.cos(th))).normalized()
        px, py = ca * 1.04, sa * 1.04
        h, at = scute(px, py)
        h *= 0.35
        at["under"] = 0.0
        at["low"] = 0.6 + 0.4 * k
        at["bevel"] = max(at["bevel"], 0.7 * math.sin(th) ** 2)
    else:
        w = (v - V_RIM) / (1 - V_RIM)
        r0 = R * (1 + (RHO_MAX - 1) * 1.5)
        r = r0 * (1 - w) ** 0.7 * (1 - 0.08 * math.sin(math.pi * w)) - 0.04 * math.sin(math.pi * min(1, w * 3))
        z = top_z(RHO_MAX) - 0.11 - HB * math.sin(w * math.pi / 2) ** 0.8
        nrm = Vector((ca * (1 - w), sa * (1 - w), -1.0)).normalized()
        p = Vector((ca, sa, w)) * 4.0
        # belly: transverse leathery folds
        h = 0.014 * math.sin(alpha * 20 + 7 * w) + 0.012 * G.fbm(p, 3) + 0.01 * math.sin(w * 40)
        at = {"seam": 0.0, "bevel": 0.0, "riser": 0.0, "areola": 0.0, "plate": 0.5, "vein": 0.0,
              "under": G.smoothstep(0.0, 0.12, w), "low": 1.0}
    pos = Vector((r * ca, r * sa, z)) + nrm * h + Vector((0, 0, HC))
    return pos, at


def build_shell(parent):
    me = G.grid_mesh("shell", 760, 300, shell_point, wrap_u=True, cap0=True, cap1=True)
    return adaptive(G.obj("Shell", me, M["shell"], parent))


def shell_surface(x, y):
    """Height of the shell top at (x, y) (approximate, for placing details)."""
    alpha = math.atan2(y, x)
    R = planform(alpha)
    px, py = x / R, y / R
    cd = math.hypot(px - CROWN_C[0], py - CROWN_C[1])
    return HC + top_z(min(1.0, math.hypot(x, y) / R)) + 0.11 * math.exp(-cd * cd / 0.1) + 0.04


def shell_normal(x, y):
    e = 0.02
    zx = (shell_surface(x + e, y) - shell_surface(x - e, y)) / (2 * e)
    zy = (shell_surface(x, y + e) - shell_surface(x, y - e)) / (2 * e)
    return Vector((-zx, -zy, 1.0)).normalized()


# ── chimneys ───────────────────────────────────────────────────────────────
CROWN = [  # (x, y, height, lip radius, lean x, lean y, broken)
    (-0.22, -0.3, 1.28, 0.3, -0.14, -0.3, False),
    (0.26, -0.5, 1.0, 0.27, 0.2, -0.26, False),
    (-0.6, -0.02, 0.86, 0.25, -0.3, -0.06, False),
    (0.4, 0.04, 0.68, 0.22, 0.24, 0.04, False),
    (-0.2, 0.3, 0.54, 0.2, -0.08, 0.12, False),
    (0.02, -0.88, 0.5, 0.22, 0.02, -0.22, True),
    (-0.62, -0.5, 0.34, 0.14, -0.12, -0.14, False),
    (0.12, 0.38, 0.3, 0.12, 0.08, 0.1, False),
]


def funnel(name, base, height, r_lip, lean, broken, seed):
    """A fungal chimney: buttressed foot grown out of the shell, a neck of
    stacked growth bands (each with a small lip), a bell opening into a thick
    rolled porous rim, and a gilled glowing throat inside."""
    import bmesh, bpy
    rng = random.Random(seed)
    top = base + Vector((lean[0], lean[1], height))
    spine = G.bezier(base, base + Vector((0, 0, height * 0.45)), base + Vector((lean[0] * 0.45, lean[1] * 0.45, height * 0.85)), top, 40)
    fr = G.frames_along(spine)
    r_neck = r_lip * rng.uniform(0.48, 0.56)
    r_foot = r_lip * 1.3
    n_but = rng.choice([4, 5, 6])
    but_ph = rng.random() * 6.28
    n_band = rng.choice([4, 5, 6])
    frill_n = rng.choice([7, 8, 9])
    n_gill = 18
    t_end = 0.62 if broken else 1.0

    def rout(t):
        neck = r_neck * (1 + 0.06 * math.sin(t * 9 + seed))
        r = neck + (r_foot - neck) * math.exp(-(t / 0.17) ** 1.5)
        return r + (r_lip - r_neck) * max(0.0, (t - 0.5) / 0.5) ** 2.2

    prof = []   # (t, radius, region, depth, up)
    N_OUT = 60
    for i in range(N_OUT + 1):
        t = t_end * i / N_OUT
        prof.append((t, rout(t), 0.0, 0.0, t))
    rl = prof[-1][1]
    if broken:
        for i in range(1, 6):
            prof.append((t_end + 0.008 * i, rl * (1 - 0.05 * i), 0.5, 0.0, 1.0))
        inner_r = rl * 0.72
    else:
        # thick rolled lip: out, over and down, then back in
        for i in range(1, 13):
            a = math.pi * 1.25 * i / 12
            prof.append((1.0 + 0.05 * math.sin(a), rl + 0.07 * math.sin(a * 0.5) + 0.035 * (1 - math.cos(a)) * 0.5, 0.5, 0.0, 1.0))
        inner_r = prof[-1][1] - 0.045
    N_IN = 24
    lip_t = prof[-1][0]
    for i in range(1, N_IN + 1):
        d = i / N_IN
        t = lip_t - d * (0.55 if not broken else 0.35)
        r = min(inner_r * (1 - 0.72 * d ** 1.2), rout(max(0.0, min(t_end, t))) * 0.74)
        prof.append((t, r, 1.0, d, 1.0))
    sides = 64
    bm = bmesh.new()
    attrs = {"region": [], "depth": [], "up": [], "band": [], "gill": [], "pore": []}
    rows = []
    L = len(spine) - 1
    for (t, r, region, depth, up) in prof:
        tt = min(1.0, max(0.0, t))
        idx = tt * L
        i0 = int(math.floor(idx))
        i1 = min(L, i0 + 1)
        f = idx - i0
        p = spine[i0].lerp(spine[i1], f)
        tg, nr, bn = fr[min(i0, L)]
        if t > 1.0:
            p = p + tg * (t - 1.0) * height
        row = []
        for s_ in range(sides):
            a = 2 * math.pi * s_ / sides
            rm = 1.0
            band = gill = pore = 0.0
            if region == 0.0:
                # buttresses at the foot
                rm += 0.28 * max(0.0, math.cos(n_but * a + but_ph)) ** 3 * math.exp(-(t / 0.14) ** 2)
                # stacked growth bands up the neck: each band flares at its top
                bq = (t * n_band + 0.3 * noise.noise(Vector((math.cos(a), math.sin(a), seed)))) % 1.0
                inband = G.smoothstep(0.12, 0.85, t)
                rm += inband * (0.1 * G.smoothstep(0.55, 0.95, bq) - 0.08 * G.smoothstep(0.95, 1.0, bq))
                band = inband * G.smoothstep(0.75, 0.95, bq) * (1 - G.smoothstep(0.95, 1.0, bq))
                rm += 0.035 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, t * 6 + seed)))
                rm += 0.05 * math.sin(frill_n * a + seed) * G.smoothstep(0.86, 1.0, t)
            elif region == 0.5:
                rm += 0.07 * math.sin(frill_n * a + seed) + 0.03 * math.sin(2 * frill_n * a + 1.3 * seed)
                # pores: pits in the rim
                pv = noise.voronoi(Vector((math.cos(a) * 3.6, math.sin(a) * 3.6, t * 16 + seed)), distance_metric="DISTANCE")[0][0]
                pore = 1.0 - G.smoothstep(0.18, 0.4, pv)
                rm -= 0.05 * pore
            else:
                rm += 0.09 * math.sin(frill_n * a + seed) * (1 - G.smoothstep(0.0, 0.3, depth))
                gill = max(0.0, math.cos(n_gill * a)) ** 4 * (1 - G.smoothstep(0.6, 1.0, depth))
                rm -= 0.09 * gill
            d = nr * math.cos(a) + bn * math.sin(a)
            row.append(bm.verts.new(p + d * r * rm))
            attrs["region"].append(region)
            attrs["depth"].append(depth)
            attrs["up"].append(up)
            attrs["band"].append(band)
            attrs["gill"].append(gill)
            attrs["pore"].append(pore)
        rows.append(row)
    for a_, b2 in zip(rows, rows[1:]):
        for s_ in range(sides):
            k = (s_ + 1) % sides
            bm.faces.new((a_[s_], a_[k], b2[k], b2[s_]))
    c = bm.verts.new(spine[0])
    for k, v in (("region", 1.0), ("depth", 1.0), ("up", 1.0), ("band", 0.0), ("gill", 0.0), ("pore", 0.0)):
        attrs[k].append(v)
    last = rows[-1]
    for s_ in range(sides):
        bm.faces.new((c, last[s_], last[(s_ + 1) % sides]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    G.set_attrs(me, attrs)
    G.smooth(me)
    return me


def build_crown(parent):
    out = []
    for i, (x, y, h, rl, lx, ly, broken) in enumerate(CROWN):
        z = shell_surface(x, y) - 0.14
        me = funnel("chimney%d" % i, Vector((x, y, z)), h, rl, (lx, ly), broken, 100 + i)
        out.append(adaptive(G.obj("Chimney %d" % (i + 1), me, M["chimney"], parent)))
    return out


# ── head ───────────────────────────────────────────────────────────────────
HEAD_C = Vector((0, R0 * 0.86, HC - 0.3))


def head_point(u, v):
    alpha = 2 * math.pi * u
    phi = math.pi * v
    rx, ry, rz = 0.6, 0.5, 0.4
    x = rx * math.sin(phi) * math.cos(alpha)
    y = ry * math.sin(phi) * math.sin(alpha)
    z = rz * math.cos(phi)
    if z < 0:
        z *= 0.65
    y += 0.12 * max(0.0, z / rz)
    s = phi / (math.pi / 2)
    at = {"seam": 0.0, "bevel": 0.0, "riser": 0.0, "areola": 0.0, "plate": 0.5, "vein": 0.0, "under": 0.0, "low": 0.3}
    h = 0.0
    if s < 1.05:
        # two rows of bevelled plates over the brow
        ring = 0 if s < 0.5 else 1
        n = 5 if ring == 0 else 8
        q = alpha / (2 * math.pi) * n + 0.5 * ring
        w = q - math.floor(q)
        vv = s / 0.5 if ring == 0 else (s - 0.5) / 0.55
        vv = max(0, min(1, vv))
        ed = min(w, 1 - w)
        h = 0.045 * (0.25 + 0.75 * G.smoothstep(0, 0.9, vv)) * (1 - math.exp(-ed / 0.06)) + 0.006 * math.sin(vv * 18)
        at.update({"plate": G.hash01(ring, math.floor(q), 5), "bevel": G.smoothstep(0.75, 0.95, vv) + (1 - G.smoothstep(0.03, 0.08, ed)) * 0.6,
                   "seam": 1 - G.smoothstep(0.0, 0.04, ed), "riser": 0.0})
    else:
        at["under"] = 0.7
        at["low"] = 1.0
    nn = Vector((x / rx ** 2, y / ry ** 2, z / rz ** 2)).normalized()
    return HEAD_C + Vector((x, y, z)) + nn * h, at


def build_head(parent):
    me = G.grid_mesh("head", 160, 80, head_point, wrap_u=True, cap0=True, cap1=True)
    out = [adaptive(G.obj("Head", me, M["shell"], parent))]
    for i, (x, z, s) in enumerate([(-0.2, 0.06, 0.07), (0.2, 0.06, 0.07), (-0.34, 0.0, 0.05), (0.34, 0.0, 0.05),
                                   (-0.09, 0.14, 0.045), (0.09, 0.14, 0.045)]):
        p = HEAD_C + Vector((x, 0.5 - abs(x) * 0.35, z))
        me = G.grid_mesh("eye", 20, 10, lambda u, v, s=s, p=p: (p + Vector((s * math.sin(math.pi * v) * math.cos(2 * math.pi * u), s * math.sin(math.pi * v) * math.sin(2 * math.pi * u), s * math.cos(math.pi * v))), {}), cap0=True, cap1=True)
        out.append(G.obj("Eye", me, M["eye"], parent))
    for side in (-1, 1):
        b0 = HEAD_C + Vector((side * 0.24, 0.42, -0.12))
        pts = G.bezier(b0, b0 + Vector((side * 0.24, 0.2, -0.02)), b0 + Vector((side * 0.22, 0.5, -0.12)), b0 + Vector((side * 0.04, 0.6, -0.2)), 24)
        me = G.sweep("mand", pts, lambda t: 0.075 * (1 - t) ** 0.8 + 0.01, sides=14,
                     section=lambda t, a: 1.0 + 0.35 * max(0, math.cos(a)) * (1 - t),
                     attr_fn=lambda t, a: {"tip": G.smoothstep(0.55, 1.0, t)}, tip=0.06)
        out.append(G.obj("Mandible " + ("L" if side < 0 else "R"), me, M["bone"], parent, subsurf=1))
        for k in range(4):
            t = 0.3 + 0.15 * k
            p = pts[int(t * 23)]
            d = (Vector((-side, 0.2, -0.3))).normalized()
            me = G.sweep("serr", [p, p + d * (0.06 - 0.008 * k)], lambda tt: 0.022 * (1 - tt) + 0.003, sides=8, attr_fn=lambda tt, a: {"tip": tt}, tip=0.02)
            out.append(G.obj("Mandible tooth", me, M["bone"], parent))
    for side in (-1, 1):
        b0 = HEAD_C + Vector((side * 0.42, 0.25, -0.18))
        pts = G.bezier(b0, b0 + Vector((side * 0.18, 0.15, -0.1)), b0 + Vector((side * 0.25, 0.35, -0.3)), b0 + Vector((side * 0.2, 0.42, -0.5)), 14)
        me = G.sweep("palp", pts, lambda t: 0.045 * (1 - 0.6 * t), sides=12,
                     attr_fn=lambda t, a: {"jn": 1 - G.smoothstep(0.0, 0.06, abs(((t * 3) % 1) - 0.5) - 0.38), "lip": 0.0, "keel": 0.0, "low": 0.3})
        out.append(adaptive(G.obj("Palp " + ("L" if side < 0 else "R"), me, M["leg"], parent)))
    return out


# ── growths, mud, slime, sockets ───────────────────────────────────────────
def barnacle_mesh(name, p, nrm, r, h, rng):
    """A crater barnacle: six wall plates rising to an open orifice."""
    n_pl = 6
    ph = rng.random() * 6.28
    side = nrm.orthogonal().normalized()
    side2 = nrm.cross(side)

    def fn(u, v):
        a = 2 * math.pi * u
        rib = max(0.0, math.cos(n_pl * a + ph)) ** 2
        if v < 0.7:
            k = v / 0.7
            rr = r * (1.0 - 0.55 * k) * (1 + 0.08 * rib)
            z = h * math.sin(k * math.pi / 2)
            hole = 0.0
        else:
            k = (v - 0.7) / 0.3
            rr = r * 0.45 * (1 - 0.6 * k)
            z = h * (1 - 0.6 * k)
            hole = G.smoothstep(0.2, 0.6, k)
        d = side * math.cos(a) + side2 * math.sin(a)
        return p + d * rr + nrm * (z - 0.01), {"hole": hole, "rib": rib * (1 if v < 0.7 else 0)}
    return G.grid_mesh(name, 36, 14, fn, wrap_u=True, cap1=True)


def bracket_mesh(name, p, out_dir, size, tilt, rng):
    """A shelf fungus: a half disc growing out of a surface, a thick rounded
    edge, a zoned top and a pale gilled underside."""
    up = Vector((0, 0, 1))
    od = (out_dir - up * out_dir.dot(up)).normalized()
    sd = up.cross(od).normalized()

    def fn(u, v):
        # u across the half disc (-90..90 deg), v from attachment to the rim and back under
        a = math.pi * (u - 0.5) * 0.95
        if v <= 0.5:
            k = v / 0.5
            top = 1.0
            z = 0.25 * size * (1 - k ** 2) + 0.04 * size * math.sin(k * 30) * k
        else:
            k = (1 - v) / 0.5
            top = 0.0
            z = -0.1 * size * (1 - k ** 1.5)
        rr = size * k * (1 + 0.08 * math.sin(a * 5 + size * 30))
        q = p + od * (math.cos(a) * rr) + sd * (math.sin(a) * rr * 1.2) + up * (z - math.cos(a) * rr * tilt)
        return q, {"zone": k, "top": top}
    return G.grid_mesh(name, 28, 24, fn, wrap_u=False)


def blob_mesh(name, p, r, flat, seed):
    def fn(u, v):
        a = 2 * math.pi * u
        ph = math.pi * v
        d = Vector((math.sin(ph) * math.cos(a), math.sin(ph) * math.sin(a), math.cos(ph) * flat))
        n = 1 + 0.35 * G.fbm(d * 2.5 + Vector((seed, 0, 0)), 3)
        return p + d * r * n, {}
    return G.grid_mesh(name, 24, 12, fn, wrap_u=True, cap0=True, cap1=True)


def build_growths(parent, rng):
    out = []
    # crater barnacles in clusters on the marginal plates and the flanks
    for (ang, rho, n) in ((32, 0.86, 12), (205, 0.84, 9), (140, 0.8, 7), (300, 0.88, 8), (75, 0.6, 5)):
        for i in range(n):
            a = math.radians(ang) + rng.uniform(-0.16, 0.16)
            rr = rho + rng.uniform(-0.08, 0.06)
            R = planform(a)
            x, y = math.cos(a) * R * rr, math.sin(a) * R * rr
            z = shell_surface(x, y) - 0.03
            nn = shell_normal(x, y)
            r = rng.uniform(0.03, 0.065)
            me = barnacle_mesh("barn", Vector((x, y, z)), nn, r, r * rng.uniform(0.8, 1.3), rng)
            out.append(G.obj("Barnacle", me, M["barnacle"], parent, subsurf=1))
    # bracket fungi stacked on the rim and on a seam near the crown
    for (ang, n, s0) in ((118, 3, 0.2), (262, 2, 0.17), (338, 2, 0.13), (180, 2, 0.15)):
        a = math.radians(ang)
        R = planform(a)
        for k in range(n):
            aa = a + rng.uniform(-0.08, 0.08)
            rr = R * (1.02 + 0.02 * k)
            x, y = math.cos(aa) * rr, math.sin(aa) * rr
            z = HC + top_z(1.0) - 0.04 - 0.09 * k
            me = bracket_mesh("brk", Vector((x, y, z)), Vector((math.cos(aa), math.sin(aa), 0)), s0 * (1 - 0.22 * k), 0.12, rng)
            out.append(G.obj("Bracket fungus", me, M["fungus"], parent, subsurf=1))
    # pinhead glow fungi clustered around the chimney feet
    for i in range(26):
        cx, cy = CROWN_C[0] * R0 + rng.uniform(-0.6, 0.6), CROWN_C[1] * R0 + rng.uniform(-0.55, 0.6)
        base = Vector((cx, cy, shell_surface(cx, cy) - 0.03))
        hgt = rng.uniform(0.04, 0.12)
        capr = rng.uniform(0.014, 0.028)
        lean = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 1)).normalized()
        pts = [base + lean * hgt * k / 6 for k in range(7)]
        me = G.sweep("pin", pts, lambda t, c=capr: 0.006 + c * 1.6 * G.smoothstep(0.75, 0.9, t) * (1 - G.smoothstep(0.92, 1.0, t)),
                     sides=10, attr_fn=lambda t, a: {"cap": G.smoothstep(0.7, 0.85, t)}, tip=capr * 0.6)
        out.append(G.obj("Glow fungus", me, M["glowcap"], parent))
    # mud clumps caked on the lower rim
    for i in range(16):
        a = rng.uniform(0, 2 * math.pi)
        R = planform(a)
        r0 = R * (1 + (RHO_MAX - 1) * 1.5)
        p = Vector((math.cos(a) * (r0 - 0.04), math.sin(a) * (r0 - 0.04), HC + top_z(RHO_MAX) - 0.14))
        me = blob_mesh("mud", p, rng.uniform(0.05, 0.1), 0.6, i * 3.1)
        out.append(G.obj("Mud clump", me, M["mud"], parent, subsurf=1))
    # slime strands hanging off the rim, drops at the ends
    for i in range(14):
        a = rng.uniform(0, 2 * math.pi)
        if any(abs(math.atan2(math.sin(a - (math.pi / 2 - 2 * math.pi * o)), math.cos(a - (math.pi / 2 - 2 * math.pi * o)))) < 0.25 for o in LEG_O):
            continue
        R = planform(a)
        r0 = R * (1 + (RHO_MAX - 1) * 1.5)
        base = Vector((math.cos(a) * (r0 - 0.1), math.sin(a) * (r0 - 0.1), HC + top_z(RHO_MAX) - 0.18))
        L = rng.uniform(0.18, 0.55)
        sway = Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0))
        pts = G.bezier(base, base + Vector((0, 0, -L * 0.4)), base + sway + Vector((0, 0, -L * 0.75)), base + sway * 1.5 + Vector((0, 0, -L)), 16)
        me = G.sweep("slime", pts, lambda t: 0.016 * (1 - 0.6 * t) + 0.024 * math.exp(-((t - 0.95) / 0.05) ** 2), sides=10,
                     attr_fn=lambda t, a: {"tip": G.smoothstep(0.82, 0.95, t)})
        out.append(G.obj("Slime strand", me, M["slime"], parent, subsurf=1))
    # ivory tubercle knobs on some costal areolae, a row down the vertebrals
    for i, (sx, sy) in enumerate(SEEDS):
        if KIND[i] == 2 or rng.random() < 0.35:
            continue
        a = math.atan2(sy, sx)
        R = planform(a)
        x, y = sx * R * 0.97, sy * R * 0.97
        if math.hypot(sx - CROWN_C[0], sy - CROWN_C[1]) < 0.42:
            continue
        z = shell_surface(x, y) + 0.02
        nn = (shell_normal(x, y) + Vector((0, 0, 0.6))).normalized()
        L = 0.12 + 0.08 * rng.random()
        pts = [Vector((x, y, z)) - nn * 0.04 + nn * L * t / 7 for t in range(8)]
        me = G.sweep("knob", pts, lambda t: 0.075 * (1 - t) ** 0.7 + 0.01, sides=14, attr_fn=lambda t, a: {"tip": G.smoothstep(0.5, 1.0, t) * 0.7}, tip=0.02)
        out.append(G.obj("Tubercle", me, M["bone"], parent, subsurf=1))
    # rim spurs: short blunt ivory spurs off some marginal teeth
    for k in range(N_MARG):
        if rng.random() < 0.55:
            continue
        sx, sy = SEEDS[len(SEEDS) - N_MARG + k]
        a = math.atan2(sy, sx)
        if any(abs(math.atan2(math.sin(a - (math.pi / 2 - 2 * math.pi * o)), math.cos(a - (math.pi / 2 - 2 * math.pi * o)))) < 0.22 for o in LEG_O):
            continue
        R = planform(a)
        r0 = R * (1 + (RHO_MAX - 1) * 1.5)
        base = Vector((math.cos(a) * (r0 - 0.06), math.sin(a) * (r0 - 0.06), HC + top_z(RHO_MAX) - 0.05))
        d = Vector((math.cos(a), math.sin(a), -0.25)).normalized()
        L = 0.12 + 0.12 * rng.random()
        pts = G.bezier(base - d * 0.06, base + d * L * 0.4, base + d * L * 0.8, base + d * L + Vector((0, 0, -0.05)), 10)
        me = G.sweep("spur", pts, lambda t: 0.05 * (1 - t) ** 0.8 + 0.006, sides=12, attr_fn=lambda t, a: {"tip": G.smoothstep(0.5, 1.0, t)}, tip=0.03)
        out.append(G.obj("Rim spur", me, M["bone"], parent, subsurf=1))
    return out


def build_sockets(parent):
    """Hip sockets: banded stubs under the rim where the engine's legs start,
    wrapped in a membrane collar."""
    out = []
    for o in LEG_O:
        u = ori_to_xy(o)
        a = math.pi / 2 - 2 * math.pi * o
        R = planform(a)
        p0 = Vector((u.x * R * 0.45, u.y * R * 0.45, HC - 0.3))
        p1 = Vector((u.x * (R + 0.08), u.y * (R + 0.08), HC - 0.3))
        pts = [p0.lerp(p1, i / 15) for i in range(16)]
        me = G.sweep("coxa", pts, lambda t: 0.27 - 0.07 * t, sides=24, section=leg_section(0.3, 0.06),
                     attr_fn=lambda t, a: band_attrs(t, a, 3, 0.0))
        out.append(adaptive(G.obj("Hip socket", me, M["leg"], parent)))
        me = G.sweep("collar", [p0.lerp(p1, 0.15 + 0.02 * i) for i in range(6)], lambda t: 0.3, sides=24)
        out.append(G.obj("Hip membrane", me, M["membrane"], parent, subsurf=1))
    return out


def build_torso():
    import bpy
    rng = random.Random(31)
    root = bpy.data.objects.new("Mire Stalker", None)
    G.link(root, creature=False)
    build_shell(root)
    build_crown(root)
    build_head(root)
    build_growths(root, rng)
    build_sockets(root)
    return root


# ── legs: segment meshes for the engine's spider legs ──────────────────────
# Built along local +Z from 0 to the length, dorsal keel on local +X.
def leg_section(keel_w=0.24, tri=0.08):
    def f(t, a):
        aa = math.atan2(math.sin(a), math.cos(a))
        return 1.0 + tri * math.cos(3 * a) + 0.22 * math.exp(-(aa / keel_w) ** 2)
    return f


def band_profile(t, n, t0=0.0, t1=1.0, seed=0.0, a=None):
    """Roof-tile armour bands along a segment: each band tucked deep at its
    proximal end and rising to a rolled lip at its distal end, so each lip
    overhangs the next band with a shadowed step. Band lengths wander."""
    if t < t0 or t > t1:
        return 1.0, 0.0, 0.0
    tw = (t - t0) / (t1 - t0)
    tw = tw + 0.035 * math.sin(tw * 9.0 + seed) / n
    if a is not None:
        # chevron lips: the plate edge sweeps toward the distal end over the
        # back, and wanders, so the bands never read as turned rings
        tw += (0.28 * math.cos(a) + 0.08 * math.sin(2 * a + seed + math.floor(tw * n) * 1.7)) / n
    q = max(0.0, tw) * n
    k = q - math.floor(q)
    m = 0.9 + 0.17 * k ** 0.8 - 0.07 * G.smoothstep(0.9, 1.0, k)
    lip = G.smoothstep(0.78, 0.94, k) * (1 - G.smoothstep(0.97, 1.0, k))
    jn = 1.0 - G.smoothstep(0.0, 0.09, k)
    return m, lip, jn


def band_attrs(t, a, n, low):
    m, lip, jn = band_profile(t, n)
    aa = math.atan2(math.sin(a), math.cos(a))
    return {"jn": jn, "lip": lip, "keel": math.exp(-(aa / 0.3) ** 2), "low": low}


def segment_mesh(name, L, r0, r1, n_band, bulge, bow, sides=64, low0=0.0, low1=0.0, seed=1.0, flutes=7):
    """An armoured leg segment: a tapered, lumpy limb with a muscle bulge;
    overlapping armour plates over its back and flanks (the keel side, +X),
    each with a worn lip over the next; a wrinkled membrane underneath."""
    def r(t):
        base = r0 * (1 - t) + r1 * t + bulge * math.sin(math.pi * min(1, t * 1.5))
        end = math.sqrt(max(0.0, 1 - (1 - min(1.0, t / 0.05)) ** 2)) * math.sqrt(max(0.0, 1 - (1 - min(1.0, (1 - t) / 0.05)) ** 2))
        return base * (0.55 + 0.45 * end)

    def armour(a):
        aa = math.atan2(math.sin(a), math.cos(a))
        return G.smoothstep(2.0, 1.55, abs(aa))          # 1 over the back and flanks, 0 underneath

    def sec(t, a):
        aa = math.atan2(math.sin(a), math.cos(a))
        w = armour(a)
        m, lip, jn = band_profile(t, n_band, 0.04, 0.96, seed, a)
        k = 1.0 + 0.05 * math.cos(3 * a) + 0.14 * math.exp(-(aa / 0.24) ** 2)
        k *= 1.0 + w * (m - 1.0) + 0.02 * w                         # plates stand proud of the membrane
        k += 0.05 * w * lip * noise.noise(Vector((math.cos(a) * 2.5, math.sin(a) * 2.5, math.floor(t * n_band) * 7.3 + seed)))
        k += 0.025 * w * math.cos(flutes * a + 3.0 * t + seed)
        k += 0.09 * noise.noise(Vector((math.cos(a) * 1.1, math.sin(a) * 1.1, t * 3.2 + seed * 3.1)))   # organic lumps
        k -= (1 - w) * 0.05 * (0.5 + 0.5 * math.sin(t * L * 26 + 2.0 * math.sin(a * 3 + seed)))      # ventral wrinkles
        return k
    pts = [Vector((bow * math.sin(math.pi * i / 179), 0, L * i / 179)) for i in range(180)]

    def attr(t, a):
        m, lip, jn = band_profile(t, n_band, 0.04, 0.96, seed, a)
        w = armour(a)
        aa = math.atan2(math.sin(a), math.cos(a))
        return {"jn": max(1 - w, jn * w), "lip": lip * w, "keel": math.exp(-(aa / 0.3) ** 2), "low": low0 + (low1 - low0) * t}
    return G.sweep(name, pts, r, sides=sides, section=sec, attr_fn=attr)


def thigh_mesh(L=3.0):
    return segment_mesh("thigh", L, 0.44, 0.27, 3, 0.07, 0.05, seed=1.3)


def shin_mesh(L=3.4):
    return segment_mesh("shin", L, 0.32, 0.13, 4, 0.03, -0.06, low0=0.0, low1=0.85, seed=4.1, flutes=6)


def leg_spines(L, n, r0, r1, t0, t1, length, rake, seed):
    """Short ivory spines along the keel (+X), raked toward -Z."""
    out = []
    rng = random.Random(seed)
    for i in range(n):
        t = t0 + (t1 - t0) * (i + 0.5) / n + rng.uniform(-0.02, 0.02)
        r = r0 + (r1 - r0) * t
        base = Vector((r * 1.15, 0, L * t))
        d = Vector((1.0, rng.uniform(-0.2, 0.2), -rake)).normalized()
        ln = length * rng.uniform(0.7, 1.2)
        pts = [base - d * 0.02 + d * ln * k / 6 for k in range(7)]
        out.append(G.sweep("lsp", pts, lambda tt: 0.028 * (1 - tt) + 0.004, sides=8, attr_fn=lambda tt, a: {"tip": G.smoothstep(0.3, 1.0, tt)}, tip=0.02))
    return out


def knee_meshes():
    """The knee: a big ball joint under a domed, ridged two-plate cap with a
    short thick spur, membrane folds around it."""
    out = []

    def cap(u, v, sx, rr, seed):
        a = 2 * math.pi * u
        ph = math.pi * v * 0.64
        bump = 1 + 0.07 * math.cos(5 * a + seed) * math.sin(ph) + 0.1 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, v * 3 + seed)))
        ridge = 0.04 * math.exp(-((math.atan2(math.sin(a - 1.57), math.cos(a - 1.57))) / 0.3) ** 2) * math.sin(ph)
        p = Vector((0.5 * math.sin(ph) * math.cos(a), 0.46 * math.sin(ph) * math.sin(a), 0.44 * math.cos(ph))) * rr * (bump + ridge)
        return p + Vector((0, sx, 0)), {"jn": 0.0, "lip": G.smoothstep(0.78, 0.96, v), "keel": ridge * 20, "low": 0.0}
    out.append(("leg", G.grid_mesh("kneecap", 96, 40, lambda u, v: cap(u, v, 0.0, 1.0, 1.0), wrap_u=True, cap0=True)))
    out.append(("leg", G.grid_mesh("kneecap2", 80, 32, lambda u, v: cap(u, v, 0.14, 0.84, 2.3), wrap_u=True, cap0=True)))
    ball = G.grid_mesh("kneeball", 64, 32, lambda u, v: (Vector((0.4 * math.sin(math.pi * v) * math.cos(2 * math.pi * u), 0.4 * math.sin(math.pi * v) * math.sin(2 * math.pi * u), 0.36 * math.cos(math.pi * v) - 0.1)) * (1 + 0.05 * math.sin(14 * math.pi * v)), {}), cap0=True, cap1=True)
    out.append(("membrane", ball))
    b0 = Vector((0, 0.1, 0.3))
    pts = G.bezier(b0, b0 + Vector((0, 0.08, 0.14)), b0 + Vector((0, 0.2, 0.24)), b0 + Vector((0, 0.32, 0.26)), 16)
    out.append(("bone", G.sweep("spur", pts, lambda t: 0.1 * (1 - t) ** 0.9 + 0.012, sides=16,
                                section=lambda t, a: 1.0 + 0.4 * abs(math.sin(a)) * (1 - t),
                                attr_fn=lambda t, a: {"tip": G.smoothstep(0.5, 1.0, t)}, tip=0.04)))
    return out


def foot_meshes():
    """Foot: an armoured tarsus rising toward the shin, a heavy pad and three
    hooked claws splayed forward plus a dewclaw behind, mud caked round the
    claw bases; ground point at the origin, outward = +Y."""
    out = []
    top = Vector((0, -0.12, 0.55))
    ank = Vector((0, -0.06, 0.32))
    base = Vector((0, 0.0, 0.12))
    pts = G.bezier(base, base.lerp(ank, 0.5), ank.lerp(top, 0.4), top, 40)     # base -> top, domed top

    def r(t):
        m, _, _ = band_profile(1 - t, 2, 0.1, 1.0, 2.0)
        return (0.15 * t ** 0.5 * 0 + 0.17 - 0.05 * t) * m
    out.append(("leg", G.sweep("tarsus", pts, r, sides=40, section=leg_section(0.22, 0.06), tip=0.1,
                               attr_fn=lambda t, a: dict(band_attrs(min(0.99, 1 - t), a, 2, 1.0 - 0.6 * t)))))
    pad = G.grid_mesh("pad", 48, 20, lambda u, v: (Vector((0.24 * math.sin(math.pi * v) * math.cos(2 * math.pi * u), 0.27 * math.sin(math.pi * v) * math.sin(2 * math.pi * u) + 0.04, 0.12 * math.cos(math.pi * v) + 0.1)) * (1 + 0.06 * noise.noise(Vector((math.cos(2 * math.pi * u) * 2, math.sin(2 * math.pi * u) * 2, v * 3)))),
                                                     {"jn": 0.0, "lip": G.smoothstep(0.4, 0.6, v) * 0.6, "keel": 0.0, "low": 0.9}), cap0=True, cap1=True)
    out.append(("leg", pad))
    for ang, ln, w in ((-0.55, 0.36, 0.055), (0.0, 0.42, 0.06), (0.55, 0.36, 0.055), (math.pi, 0.22, 0.045)):
        d = Vector((math.sin(ang), math.cos(ang), 0))
        c0 = Vector((0, 0.04, 0.1)) + d * 0.16
        pts = G.bezier(c0, c0 + d * ln * 0.4 + Vector((0, 0, 0.06)), c0 + d * ln * 0.85 + Vector((0, 0, 0.0)), c0 + d * ln + Vector((0, 0, -0.1)), 16)
        out.append(("bone", G.sweep("claw", pts, lambda t, w=w: w * (1 - t) ** 0.8 + 0.006, sides=14,
                                    section=lambda t, a: 1.0 + 0.3 * max(0.0, math.cos(a)),
                                    attr_fn=lambda t, a: {"tip": 0.35 + 0.65 * t}, tip=0.03)))
    out.append(("mud", blob_mesh("footmud", Vector((0.06, 0.08, 0.07)), 0.12, 0.45, 4.2)))
    out.append(("mud", blob_mesh("footmud2", Vector((-0.1, -0.06, 0.06)), 0.09, 0.45, 7.7)))
    return out
