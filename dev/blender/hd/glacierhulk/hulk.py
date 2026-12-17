# Glacier Hulk (Aquilo boss), HD detail round (see ../../HD-SPEC.md and
# ../../DETAIL-METHOD.md). A hunched golem of black frozen rock bound with
# glacier ice. Its back splits along the spine into a rift; the core glows at
# the bottom of it, lighting the rift walls and the crystal that lines them.
# Faceted opal crystals grow out of the ridges (tallest over the left
# shoulder) with frosted roots and inner fracture veils; glacier ice bands with
# trapped bubbles and blue depth bind the forearms, the shins and the waist;
# heavy rock fists with ice-crusted knuckles.
#   blender -b -P hulk.py -- <out_dir> <job> [samples] [args]
# jobs: look      run frame 0 in the directions given (arg: "0,2,6,10"),
#                 colour + glow + shadow
#       preview   run 0 in 4 directions, attack 3 and 4, death 0/4/8
#       review    the review .blend and review renders (arg: blend path)
#       run | attack | death   every direction and frame, all passes
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json.
# Rig: bones are matrices computed per frame in root space (2-bone IK for the
# limbs); every part is a rigid mesh placed by its bone's matrix (as the
# family's round-6 hulk, whose poses and timing are kept).
import bpy, bmesh, math, sys, os, json, random
from mathutils import Vector, Matrix, Euler

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hcommon as G

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/hulk-hd"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 160
ARG = argv[3] if len(argv) > 3 else ""
FPX = 128                 # sheet px per tile (colour); glow and shadow 64
RPX = 320                 # raw px per tile (2.5x the colour sheet)
N_DIR = 16
ANIMS = {"run": 8, "attack": 8, "death": 9}
DEATH_DIRS = 4
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
sc.cycles.max_bounces = 12
sc.cycles.transmission_bounces = 12
sc.cycles.glossy_bounces = 4
sc.cycles.diffuse_bounces = 3
sc.cycles.volume_bounces = 1
sc.cycles.transparent_max_bounces = 12
sc.cycles.adaptive_threshold = 0.015
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.cycles.blur_glossy = 0.5
# crisp (HD-SPEC "Crisp, not soft"): OIDN with albedo + normal, accurate prefilter
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.render.use_motion_blur = False

hx = G.hexc
# Stone palettes (HD-SPEC "Bright colour, never grey"): coloured stone, not
# charcoal; darkness only in cavities. HULK_PALETTE=A|B|C (A recommended).
PALETTES = {
    # A: sapphire basalt: deep blue-violet stone, lilac chipped edges, cyan-teal
    #    mineral veins (the family's cyan and violet, set off by blue glacier ice)
    "A": dict(d="#21135e", m="#36228f", l="#5538c6", strata="#8466ee", chip="#bfa6ff", vein="#30e2ec",
              crack="#0d0830", fleck="#d2c4ff", dirt=(0.012, 0.006, 0.05)),
    # B: teal-black stone with gold mineral veins and jade chips
    "B": dict(d="#0b2c31", m="#11444c", l="#1c646c", strata="#2e8e8e", chip="#7fdcc9", vein="#f0bf48",
              crack="#03181c", fleck="#ffd98a", dirt=(0.002, 0.014, 0.016)),
    # C: iron-red rock under the blue glacier ice, ochre veins, copper chips
    "C": dict(d="#3d130c", m="#622517", l="#903e24", strata="#bc5f31", chip="#eba070", vein="#ffcf6a",
              crack="#1c0604", fleck="#ffc492", dirt=(0.035, 0.007, 0.003)),
}
PAL_NAME = os.environ.get("HULK_PALETTE", "A")
PAL = PALETTES[PAL_NAME]
ROCK_D, ROCK_M, ROCK_L = hx(PAL["d"]), hx(PAL["m"]), hx(PAL["l"])
STRATA_L = hx(PAL["strata"])
CHIP = hx(PAL["chip"])
VEIN = hx(PAL["vein"])
FROST = hx("#c4dff7")          # frost is tinted ice-blue, not white-grey
CRACK = hx(PAL["crack"])
CRACK_ICE = hx("#4fb4ee")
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


def up_facing(b, lo=0.4, hi=0.9):
    geo = b.n("ShaderNodeNewGeometry")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(geo.outputs["Normal"], sep.inputs[0])
    return b.maprange(sep.outputs["Z"], lo, hi)


def cavity(b, dist=0.06, lo=0.5, hi=0.95):
    """1 in crevices, 0 on open surfaces (ray-traced AO in the shader)."""
    ao = b.n("ShaderNodeAmbientOcclusion", Distance=dist)
    ao.samples = 8
    return b.maprange(ao.outputs["AO"], hi, lo)


def volume(b, color, density):
    va = b.n("ShaderNodeVolumeAbsorption")
    va.inputs["Color"].default_value = (*color, 1)
    va.inputs["Density"].default_value = density
    b.l(va.outputs[0], b.out.inputs["Volume"])


# ── materials ──────────────────────────────────────────────────────────────
def m_rock(name="Rock (black frozen basalt)"):
    """Black frozen rock. Relief at three scales, the medium one as true
    displacement (adaptive subdivision): big facets (geometry), then deep
    fracture grooves, a finer crack network, sparse strata ledges and pits,
    then grain and hairline cracks as bump. Value runs from near-black
    crevices to bright chipped edges, frost packed into the crevices and
    cracks, mica glints that sparkle; roughness swings from polished
    fracture faces (with the family's pearl sheen) to frosty dust."""
    b = G.NB(name)
    v = b.coords(1.0)
    rnd = b.attr("seed")       # per chunk, stored on the mesh (stable when copied)
    # per-chunk offset so no two chunks share a pattern
    v = b.n("ShaderNodeVectorMath", _operation="ADD")
    b.l(b.coords(1.0), v.inputs[0])
    cr = b.n("ShaderNodeCombineXYZ")
    b.l(b.math("MULTIPLY", rnd, 37.0), cr.inputs[0])
    b.l(b.math("MULTIPLY", rnd, 71.0), cr.inputs[1])
    b.l(cr.outputs[0], v.inputs[1])
    v = v.outputs[0]
    # strata: a few ledges across each chunk at its own tilt, only in places
    vr = b.n("ShaderNodeVectorRotate")
    vr.rotation_type = "AXIS_ANGLE"
    vr.inputs["Axis"].default_value = (0.8, 0.45, 0.15)
    b.l(v, vr.inputs["Vector"])
    b.l(b.math("SUBTRACT", b.math("MULTIPLY", rnd, 1.3), 0.65), vr.inputs["Angle"])
    wave = b.n("ShaderNodeTexWave", Scale=4.0, Distortion=1.6, Detail=2.0)
    wave.bands_direction = "Z"
    wave.wave_profile = "SAW"
    b.l(vr.outputs[0], wave.inputs["Vector"])
    smask = b.maprange(b.noise(v, 2.2, 2).outputs["Fac"], 0.45, 0.6)
    strata = b.math("MULTIPLY", wave.outputs["Fac"], smask)
    mott = b.noise(v, 3.2, 5, 0.6, 0.3)
    tone = b.math("ADD", b.math("MULTIPLY", mott.outputs["Fac"], 0.7), b.math("MULTIPLY", rnd, 0.3))
    base = b.ramp(tone, [(0.3, ROCK_D), (0.55, ROCK_M), (0.8, ROCK_L)])
    line = b.maprange(strata, 0.86, 0.97)
    base = b.mix(b.math("MULTIPLY", line, 0.7), base, STRATA_L)
    grain = b.noise(v, 70.0, 4, 0.7)
    base = b.mix(b.math("MULTIPLY", b.maprange(grain.outputs["Fac"], 0.55, 0.75), 0.35), base, ROCK_L)
    # mineral veins: thin wandering seams of a second colour, sparse
    w2 = b.noise(v, 1.4, 3, 0.5, 0.0)
    vv = b.voronoi(b.mix(0.6, v, w2.outputs["Color"]), 2.6, "DISTANCE_TO_EDGE")
    vein = b.math("MULTIPLY", b.maprange(vv.outputs["Distance"], 0.03, 0.006), b.maprange(b.noise(v, 1.7, 2, 0.5, 0.3).outputs["Fac"], 0.47, 0.57))
    base = b.mix(b.math("MULTIPLY", vein, 0.95), base, VEIN)
    # fractures: a few deep grooves (coarse), a finer network, hairlines
    warp = b.noise(v, 2.2, 2, 0.5, 0.0)
    vf = b.voronoi(b.mix(0.45, v, warp.outputs["Color"]), 3.2, "DISTANCE_TO_EDGE")
    fopen = b.maprange(b.noise(v, 1.8, 2, 0.5, 0.4).outputs["Fac"], 0.42, 0.52)
    frac = b.math("MULTIPLY", b.maprange(vf.outputs["Distance"], 0.045, 0.0), fopen)
    frac_lip = b.math("MULTIPLY", b.maprange(vf.outputs["Distance"], 0.1, 0.045), fopen)
    vc = b.voronoi(b.mix(0.35, v, warp.outputs["Color"]), 7.5, "DISTANCE_TO_EDGE")
    open_ = b.maprange(b.noise(v, 3.0, 2, 0.5, 0.4).outputs["Fac"], 0.46, 0.56)
    crack = b.math("MULTIPLY", b.maprange(vc.outputs["Distance"], 0.05, 0.0), open_)
    vc2 = b.voronoi(b.mix(0.5, v, warp.outputs["Color"]), 19.0, "DISTANCE_TO_EDGE")
    hair = b.math("MULTIPLY", b.maprange(vc2.outputs["Distance"], 0.035, 0.0),
                  b.maprange(b.noise(v, 6.0, 2).outputs["Fac"], 0.5, 0.62))
    allc = b.math("MAXIMUM", b.math("MAXIMUM", frac, crack), b.math("MULTIPLY", hair, 0.7))
    icefill = b.maprange(b.noise(v, 5.0, 2, 0.5, 1.0).outputs["Fac"], 0.5, 0.6)
    ccol = b.mix(icefill, CRACK, CRACK_ICE)
    base = b.mix(allc, base, ccol)
    # chipped edges: convex (pointiness) and the lips of the big fractures
    geo = b.n("ShaderNodeNewGeometry")
    convex = b.maprange(geo.outputs["Pointiness"], 0.508, 0.545)
    chipn = b.maprange(b.noise(v, 28.0, 4, 0.6).outputs["Fac"], 0.4, 0.56)
    chips = b.math("MULTIPLY", b.math("MAXIMUM", convex, b.math("MULTIPLY", frac_lip, 0.7)), chipn, clamp=True)
    base = b.mix(b.math("MULTIPLY", chips, 0.9), base, CHIP)
    # mica glints: tiny bright flecks with a mirror finish
    fl = b.voronoi(v, 95.0, "F1")
    fls = b.n("ShaderNodeSeparateColor")
    b.l(fl.outputs["Color"], fls.inputs[0])
    fleck = b.math("MULTIPLY", b.maprange(fl.outputs["Distance"], 0.22, 0.12), b.maprange(fls.outputs[0], 0.86, 0.9))
    base = b.mix(fleck, base, hx(PAL["fleck"]))
    # frost: packed into crevices and cracks, dusted on up-facing surfaces
    cav = cavity(b, 0.07, 0.45, 0.92)
    up = up_facing(b, 0.5, 0.95)
    fn = b.noise(v, 11.0, 5, 0.65)
    dust = b.math("MULTIPLY", up, b.maprange(fn.outputs["Fac"], 0.6, 0.7), clamp=True)
    frost = b.math("MAXIMUM", b.math("MULTIPLY", cav, b.maprange(fn.outputs["Fac"], 0.36, 0.5)), b.math("MULTIPLY", dust, 0.7))
    frost = b.math("MAXIMUM", frost, b.math("MULTIPLY", b.math("MULTIPLY", frac, up), 0.9))
    c = b.mix(frost, base, FROST)
    c = G.ao_dirt(b, c, 0.12, 0.3, PAL["dirt"], 0.85)
    # polished fracture facets: clean, glossier, with the pearl sheen
    clean = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, frost), b.math("SUBTRACT", 1.0, b.math("MAXIMUM", allc, chips)), clamp=True)
    polish = b.math("MULTIPLY", b.maprange(b.noise(v, 1.6, 2, 0.5, 0.5).outputs["Fac"], 0.57, 0.67), clean)
    c = G.pearl(b, v, c, b.math("MULTIPLY", polish, 0.22), 1.8, blend=0.35)
    b.set("Base Color", c)
    t = G.thin_film(b, v, 300, 520, 2.0, 1.7)
    b.set("Thin Film Thickness", b.math("MULTIPLY", b.maprange(t.outputs["Fac"], 0.3, 0.7, 300, 520), polish))
    rough = b.maprange(b.noise(v, 9.0, 3).outputs["Fac"], 0.3, 0.7, 0.4, 0.72)
    rough = b.flerp(polish, rough, 0.3)
    rough = b.flerp(frost, rough, 0.93)
    rough = b.flerp(chips, rough, 0.78)
    rough = b.flerp(fleck, rough, 0.08)
    b.set("Roughness", rough)
    b.set("Specular IOR Level", b.flerp(fleck, 0.55, 1.0))
    b.set("Coat Weight", b.math("MULTIPLY", polish, 0.2))
    b.set("Coat Roughness", 0.12)
    pits = b.maprange(b.voronoi(v, 24.0, "F1").outputs["Distance"], 0.0, 0.25, -1.0, 0.0)
    pits = b.math("MULTIPLY", pits, b.maprange(b.noise(v, 5.0, 2).outputs["Fac"], 0.5, 0.65))
    # medium relief is real geometry: Cycles adaptive subdivision displaces
    # the surface by it
    d = b.math("MULTIPLY", b.maprange(strata, 0.8, 1.0), 0.3)
    d = b.math("ADD", d, b.math("MULTIPLY", b.maprange(vf.outputs["Distance"], 0.11, 0.0), b.math("MULTIPLY", fopen, -2.2)))
    d = b.math("ADD", d, b.math("MULTIPLY", b.maprange(vc.outputs["Distance"], 0.07, 0.0), b.math("MULTIPLY", open_, -0.9)))
    d = b.math("ADD", d, b.math("MULTIPLY", pits, 0.5))
    d = b.math("ADD", d, b.math("MULTIPLY", chips, -0.6))
    d = b.math("ADD", d, b.math("MULTIPLY", vein, 0.35))
    d = b.math("ADD", d, b.math("MULTIPLY", b.maprange(b.noise(v, 9.0, 4, 0.6).outputs["Fac"], 0.3, 0.7), 0.12))
    dn = b.n("ShaderNodeDisplacement", Midlevel=0.0, Scale=0.011)
    b.l(d, dn.inputs["Height"])
    b.l(dn.outputs[0], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"
    # fine relief as bump: grain, hairline cracks, frost crust
    h = b.math("MULTIPLY", grain.outputs["Fac"], 0.5)
    h = b.math("ADD", h, b.math("MULTIPLY", hair, -0.6))
    h = b.math("ADD", h, b.math("MULTIPLY", frost, 0.3))
    b.set("Normal", b.bump(h, 0.6, 0.006))
    G.GLOWLIT[b.m.name] = 0.42
    return b.done()


def m_glacier(name="Glacier ice (bands)"):
    """Glacier ice: clear blue ice with real depth (refraction + a blue
    absorbing volume: thicker = deeper blue), thin grey-blue dirt layers,
    frosted white on top, a prismatic edge."""
    b = G.NB(name)
    v = b.coords(1.0)
    up = up_facing(b, 0.7, 0.98)
    fn = b.noise(v, 6.0, 4, 0.55)
    frost = b.math("MULTIPLY", up, b.maprange(fn.outputs["Fac"], 0.42, 0.58), clamp=True)
    cav = cavity(b, 0.04, 0.5, 0.9)
    frost = b.math("MAXIMUM", b.math("MULTIPLY", frost, 0.85), b.math("MULTIPLY", cav, 0.4))
    depth = b.noise(v, 3.5, 4, 0.55)
    base = b.ramp(depth.outputs["Fac"], [(0.25, hx("#2f7fc8")), (0.75, hx("#8fd0f6"))])
    # trapped bubbles near the surface: small white specks of varied size
    bub = b.voronoi(b.mix(0.2, v, b.noise(v, 3.0, 2).outputs["Color"]), 38.0, "F1", 1.0)
    bsz = b.n("ShaderNodeSeparateColor")
    b.l(bub.outputs["Color"], bsz.inputs[0])
    bmask = b.math("MULTIPLY", b.maprange(bub.outputs["Distance"], 0.16, 0.07), b.maprange(bsz.outputs[0], 0.55, 0.6))
    base = b.mix(bmask, base, hx("#f0f9ff"))
    wave = b.n("ShaderNodeTexWave", Scale=5.0, Distortion=4.0, Detail=2.0)
    wave.bands_direction = "Z"
    b.l(b.mix(0.3, v, b.noise(v, 1.5, 2).outputs["Color"]), wave.inputs["Vector"])
    dirt = b.maprange(wave.outputs["Fac"], 0.88, 0.98)
    base = b.mix(b.math("MULTIPLY", dirt, 0.55), base, hx("#5d7e99"))
    # internal fracture planes and stress cracks: thin pale lines
    icr = b.voronoi(b.mix(0.4, v, b.noise(v, 2.0, 2).outputs["Color"]), 8.0, "DISTANCE_TO_EDGE")
    icrack = b.math("MULTIPLY", b.maprange(icr.outputs["Distance"], 0.03, 0.0), b.maprange(b.noise(v, 3.0, 2).outputs["Fac"], 0.45, 0.58))
    base = b.mix(b.math("MULTIPLY", icrack, 0.8), base, hx("#e6f5ff"))
    # frosted, chipped convex edges
    geo = b.n("ShaderNodeNewGeometry")
    edge = b.math("MULTIPLY", b.maprange(geo.outputs["Pointiness"], 0.51, 0.56), b.maprange(b.noise(v, 30.0, 3).outputs["Fac"], 0.4, 0.55))
    frost = b.math("MAXIMUM", frost, b.math("MULTIPLY", edge, 0.0))   # low-poly ice: pointiness is noise here
    c = b.mix(frost, base, hx("#d2eafc"))
    c = G.prism_rim(b, c, 0.3)
    b.set("Base Color", c)
    b.set("Transmission Weight", b.flerp(frost, 0.5, 0.0))
    b.set("Coat Weight", b.flerp(frost, 1.0, 0.0))
    b.set("Coat Roughness", 0.04)
    b.set("IOR", 1.31)
    b.set("Roughness", b.flerp(frost, b.maprange(b.noise(v, 7.0, 3).outputs["Fac"], 0.3, 0.7, 0.03, 0.16), 0.75))
    b.set("Specular IOR Level", 0.7)
    # gentle melt ripples only: strong bump makes the refraction flip between
    # the bright sky and the dark rock behind (a camouflage blotch pattern)
    rip = b.noise(v, 7.0, 3, 0.5)
    h = b.math("ADD", b.math("MULTIPLY", rip.outputs["Fac"], 0.25), b.math("MULTIPLY", frost, 0.6))
    h = b.math("ADD", h, b.math("MULTIPLY", icrack, -0.5))
    b.set("Normal", b.bump(h, 0.18, 0.01))
    volume(b, (0.12, 0.45, 1.0), 8.0)
    G.GLOWLIT[b.m.name] = None
    return b.done()


def m_bubble():
    b = G.NB("Ice bubbles")
    b.set("Base Color", hx("#eef8ff"))
    b.set("Roughness", 0.25)
    b.set("Transmission Weight", 0.35)
    b.set("IOR", 1.0)
    G.GLOWLIT[b.m.name] = None
    return b.done()


def m_crystal(name="Crystal (opal ice)"):
    """Faceted crystal: clear, refractive (IOR 1.45) with a pale blue-violet
    absorbing volume, opal play-of-colour cells tinting the light through
    it, a thin-film sheen on the clean facets, prismatic edges and a frosted
    white root (attribute 'tip' runs 0 at the root to 1 at the point)."""
    b = G.NB(name)
    v = b.coords(1.0)
    tip = b.attr("tip")
    fn = b.noise(v, 34.0, 5, 0.7)
    frosted = b.maprange(b.math("ADD", tip, b.math("MULTIPLY", fn.outputs["Fac"], 0.3)), 0.4, 0.34)
    c = hx("#bdeaff")
    c, flash = G.opal(b, v, c, 0.45, 30.0)
    c = b.mix(frosted, c, hx("#d4ecfb"))
    c = G.prism_rim(b, c, 0.35)
    b.set("Base Color", c)
    b.set("Transmission Weight", b.flerp(frosted, 0.85, 0.08))
    b.set("IOR", 1.45)
    b.set("Roughness", b.flerp(frosted, 0.03, 0.62))
    b.set("Specular IOR Level", 0.9)
    tn = b.noise(v, 3.0, 2, 0.5, 0.5)
    b.set("Thin Film Thickness", b.math("MULTIPLY", b.maprange(tn.outputs["Fac"], 0.3, 0.7, 180, 300), b.math("SUBTRACT", 1.0, frosted)))
    b.set("Thin Film IOR", 1.6)
    b.set("Normal", b.bump(b.math("MULTIPLY", fn.outputs["Fac"], frosted), 0.5, 0.01))
    volume(b, (0.4, 0.8, 1.0), 1.0)
    G.GLOWLIT[b.m.name] = None
    return b.done()


def m_fracture():
    """Inner fracture veils inside the crystals: thin milky planes with a
    strong thin film, seen through the facets: the opal fire."""
    b = G.NB("Crystal fracture veils")
    v = b.coords(1.0)
    b.set("Base Color", hx("#f6fbff"))
    b.set("Transmission Weight", 0.3)
    b.set("IOR", 1.2)
    b.set("Roughness", 0.12)
    n = b.noise(v, 9.0, 3, 0.5, 0.8)
    b.set("Thin Film Thickness", b.maprange(n.outputs["Fac"], 0.25, 0.75, 380, 760))
    b.set("Thin Film IOR", 1.9)
    b.set("Specular IOR Level", 1.0)
    G.GLOWLIT[b.m.name] = None
    return b.done()


def m_core():
    """The core: a faceted cluster of glowing ice. Neutral white-cyan in the
    colour sheet; the glow sheet carries the mood colour."""
    b = G.NB("Core (glowing)")
    v = b.coords(1.0)
    g = knob(b, "GLOW", 1.0)
    vc = b.voronoi(v, 11.0, "DISTANCE_TO_EDGE")
    facet = b.maprange(vc.outputs["Distance"], 0.0, 0.1, 1.0, 0.5)
    b.set("Base Color", hx("#d8f6ff"))
    b.set("Roughness", 0.08)
    b.set("Coat Weight", 1.0)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.5)
    core = b.maprange(lw.outputs["Facing"], 0.0, 0.9, 1.0, 0.4)
    b.emit((0.82, 0.97, 1.0), b.math("MULTIPLY", b.math("MULTIPLY", b.math("MULTIPLY", core, facet), g), 5.0))
    return b.done()


def m_seam():
    """Frost crystals in the joints, lit faintly by the core."""
    b = G.NB("Joint frost (faint glow)")
    v = b.coords(1.0)
    g = knob(b, "GLOW", 1.0)
    n = b.noise(v, 30.0, 4)
    b.set("Base Color", b.ramp(n.outputs["Fac"], [(0.3, hx("#7cc4ee")), (0.7, hx("#e2f8ff"))]))
    b.set("Subsurface Weight", 1.0)
    b.set("Subsurface Radius", (0.2, 0.6, 1.0))
    b.set("Subsurface Scale", 0.05)
    b.set("Roughness", 0.2)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    s = b.maprange(lw.outputs["Facing"], 0.1, 0.9, 1.0, 0.2)
    b.emit((0.6, 0.93, 1.0), b.math("MULTIPLY", b.math("MULTIPLY", s, g), 0.5))
    return b.done()


def m_eye():
    b = G.NB("Eyes (glowing)")
    g = knob(b, "GLOW", 1.0)
    b.set("Base Color", (0.03, 0.08, 0.12))
    # bright enough to read, not so bright it clips to a white bar
    b.emit((0.45, 0.9, 1.0), b.math("MULTIPLY", g, 2.2))
    return b.done()


M_ROCK, M_ICE, M_BUB, M_CRY, M_FRAC = m_rock(), m_glacier(), m_bubble(), m_crystal(), m_fracture()
M_CORE, M_SEAM, M_EYE = m_core(), m_seam(), m_eye()

root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
ATT = []          # [obj, bone, local matrix]
BONES = {}
LIGHTS = []       # [light obj, reference obj, local offset]


def attach(o, bone, local=None):
    o.parent = root
    ATT.append([o, bone, local if local is not None else Matrix.Identity(4)])
    return o


# ── geometry builders ──────────────────────────────────────────────────────
def mesh_from_bm(name, bm, attrs=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if attrs:
        G.set_attrs(me, attrs)
    for p in me.polygons:
        p.use_smooth = smooth
    return me


def rock(name, center, size, n=18, seed=0, bev=0.02, disp=0.007, cuts=2):
    """A faceted boulder: the hull of a few points on a lumpy ellipsoid (big
    fracture facets), cut flat by a couple of random planes, bevelled so each
    edge catches a highlight line, then lightly roughened."""
    r = random.Random(seed)
    pts = G.blob_points((0, 0, 0), size, n, r)
    for _ in range(cuts):
        nrm = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))).normalized()
        ext = max(p.dot(nrm) for p in pts)
        cut = ext * r.uniform(0.72, 0.86)
        pts = [p - nrm * max(0.0, p.dot(nrm) - cut) for p in pts]
    pts = [p + Vector(center) for p in pts]
    me = G.hull_mesh(name, pts)
    G.set_attrs(me, {"seed": [r.random()] * len(me.vertices)})
    for p in me.polygons:
        p.use_smooth = True
    o = G.obj(name, me, M_ROCK, None)
    bv = o.modifiers.new("bevel", "BEVEL")
    bv.width = bev
    bv.segments = 3
    bv.limit_method = "ANGLE"
    bv.angle_limit = math.radians(25)
    bv.harden_normals = False
    s = o.modifiers.new("sub", "SUBSURF")
    s.levels = s.render_levels = 2
    s.subdivision_type = "SIMPLE"
    t = bpy.data.textures.new(name + "_d", "CLOUDS")
    t.noise_scale = 0.12
    t.noise_depth = 2
    d = o.modifiers.new("disp", "DISPLACE")
    d.texture = t
    d.strength = disp
    d.texture_coords = "OBJECT"
    # last: adaptive subdivision for the material's true displacement
    a = o.modifiers.new("adaptive", "SUBSURF")
    a.subdivision_type = "SIMPLE"
    a.levels = 0
    a.render_levels = 1
    a.use_adaptive_subdivision = True
    a.adaptive_space = "PIXEL"
    a.adaptive_pixel_size = 1.0
    return o


def crystal(name, base, axis, radius, length, seed, sides=6, veil=True, mat=None):
    """A faceted crystal: an irregular prism (facets of unequal width), a
    slight taper, a termination with an off-centre apex; flat-shaded facets
    with a fine bevel. 'tip' runs 0 (root) to 1 (point). Returns [crystal,
    fracture veil]."""
    r = random.Random(seed)
    axis = Vector(axis).normalized()
    side = axis.orthogonal().normalized()
    other = axis.cross(side)
    base = Vector(base)
    bm = bmesh.new()
    tipv = []
    angs = sorted(2 * math.pi * (k + r.uniform(-0.3, 0.3)) / sides for k in range(sides))
    radii = [radius * r.uniform(0.8, 1.15) for _ in range(sides)]
    body = length * r.uniform(0.62, 0.74)
    rings = []
    for h, rr in ((-radius * 0.5, 1.0), (body * 0.5, 0.98), (body, 0.9)):
        ring = []
        for a, rad in zip(angs, radii):
            p = base + axis * h + (side * math.cos(a) + other * math.sin(a)) * rad * rr
            ring.append(bm.verts.new(p))
            tipv.append(max(0.0, h) / length)
        rings.append(ring)
    off = (side * r.uniform(-0.35, 0.35) + other * r.uniform(-0.35, 0.35)) * radius
    apex = bm.verts.new(base + axis * length + off)
    tipv.append(1.0)
    for k in range(2):
        a, b_ = rings[k], rings[k + 1]
        for s in range(sides):
            q = (s + 1) % sides
            bm.faces.new((a[s], a[q], b_[q], b_[s]))
    for s in range(sides):
        bm.faces.new((rings[2][s], rings[2][(s + 1) % sides], apex))
    bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = mesh_from_bm(name, bm, {"tip": tipv}, smooth=False)
    o = G.obj(name, me, mat or M_CRY, None)
    bv = o.modifiers.new("bevel", "BEVEL")
    bv.width = radius * 0.06
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bv.angle_limit = math.radians(20)
    out = [o]
    if veil and radius > 0.03:
        # one or two fracture veils inside: irregular polygons at a slant
        for k in range(r.choice((1, 1, 2))):
            c = base + axis * body * r.uniform(0.3, 0.7)
            nv = (axis * r.uniform(0.3, 1.0) + side * r.uniform(-1, 1) + other * r.uniform(-1, 1)).normalized()
            u = nv.orthogonal().normalized()
            w = nv.cross(u)
            bm = bmesh.new()
            vs = []
            for j in range(7):
                a = 2 * math.pi * j / 7 + r.uniform(-0.2, 0.2)
                rr = radius * r.uniform(0.35, 0.7)
                vs.append(bm.verts.new(c + (u * math.cos(a) + w * math.sin(a)) * rr))
            bm.faces.new(vs)
            fo = G.obj(name + "_veil", mesh_from_bm(name + "_veil", bm), M_FRAC, None)
            out.append(fo)
    return out


def cluster(name, center, up, n, size, seed, spread=0.7, bone=None, local=None):
    """Crystals sprouting from one root: the biggest near the middle."""
    r = random.Random(seed)
    up = Vector(up).normalized()
    out = []
    for k in range(n):
        big = 1.0 - 0.55 * (k / max(1, n - 1))
        ax = (up + Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))) * spread * (1.15 - big)).normalized()
        b0 = Vector(center) + Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.4, 0.4))) * size * 0.28 * (1.2 - big)
        for o in crystal(name, b0, ax, size * 0.2 * big * r.uniform(0.8, 1.1), size * big * r.uniform(0.85, 1.15), seed * 31 + k):
            out.append(o)
            if bone:
                attach(o, bone, local)
    return out


def strap(name, pts, outs, w, t, seed, closed=False, bubbles=40):
    """A band of glacier ice following pts, outs = the outward direction at
    each point (the band lies on the surface: w across it, t thick). Lumpy,
    faceted, closed into a ring or capped. Trapped bubbles inside."""
    r = random.Random(seed)
    n = len(pts)
    bm = bmesh.new()
    rings = []
    prof = [(1.0, 0.1), (0.45, 1.0), (-1.0, 0.8), (-1.0, -0.7), (0.4, -1.0)]
    frames = []
    for i in range(n):
        tg = (pts[(i + 1) % n] - pts[i - 1]) if closed else (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)])
        tg.normalize()
        o = Vector(outs[i])
        o = (o - tg * o.dot(tg)).normalized()
        s = tg.cross(o)
        frames.append((tg, o, s))
        lump = r.uniform(0.85, 1.2)
        ww = w * r.uniform(0.85, 1.15)
        ring = []
        for (pu, pv) in prof:
            ring.append(bm.verts.new(pts[i] + o * (pu * t * lump * r.uniform(0.75, 1.2)) + s * (pv * ww * r.uniform(0.75, 1.2))))
        rings.append(ring)
    m = len(prof)
    for i in range(n if closed else n - 1):
        a, b_ = rings[i], rings[(i + 1) % n]
        for k in range(m):
            q = (k + 1) % m
            bm.faces.new((a[k], a[q], b_[q], b_[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = mesh_from_bm(name, bm, smooth=False)
    o = G.obj(name, me, M_ICE, None)
    bv = o.modifiers.new("bevel", "BEVEL")
    bv.width = t * 0.12
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bv.angle_limit = math.radians(25)
    out = [o]
    if bubbles:
        bm = bmesh.new()
        for _ in range(bubbles):
            i = r.randrange(n if closed else n - 1)
            f = r.random()
            j = (i + 1) % n
            p = pts[i].lerp(pts[j], f)
            tg, oo, s = frames[i]
            p = p + oo * r.uniform(-0.5, 0.5) * t + s * r.uniform(-0.7, 0.7) * w
            rad = t * r.choice((0.05, 0.07, 0.07, 0.1, 0.14))
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad)
            bmesh.ops.translate(bm, verts=res["verts"], vec=p)
        out.append(G.obj(name + "_bubbles", mesh_from_bm(name + "_bubbles", bm), M_BUB, None))
    return out


def ice_block(name, center, size, seed, cuts=3):
    """A faceted lump of glacier ice (a crust over a knuckle or a shoulder)."""
    r = random.Random(seed)
    pts = G.blob_points((0, 0, 0), size, 16, r)
    for _ in range(cuts):
        nrm = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))).normalized()
        ext = max(p.dot(nrm) for p in pts)
        pts = [p - nrm * max(0.0, p.dot(nrm) - ext * 0.8) for p in pts]
    me = G.hull_mesh(name, [p + Vector(center) for p in pts])
    for p in me.polygons:
        p.use_smooth = False
    o = G.obj(name, me, M_ICE, None)
    bv = o.modifiers.new("bevel", "BEVEL")
    bv.width = min(size) * 0.12
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bv.angle_limit = math.radians(25)
    return o


def seams(name, at, n, size, seed, bone):
    r = random.Random(seed)
    for k in range(n):
        ax = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.3, 1)))
        b0 = Vector(at) + Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))) * size * 0.4
        for o in crystal(name, b0, ax, size * r.uniform(0.12, 0.2), size * r.uniform(0.5, 0.9), seed * 7 + k, sides=5, veil=False, mat=M_SEAM):
            attach(o, bone)


def ring_pts(cz, rx, ry, n=12, phase=0.0, wob=0.0, seed=0, tilt=(0.0, 0.0)):
    """Points of a ring around the local Z axis at height cz (for bands round
    a limb), with outward directions."""
    r = random.Random(seed)
    pts, outs = [], []
    for k in range(n):
        a = 2 * math.pi * k / n + phase
        d = Vector((math.cos(a), math.sin(a), 0))
        z = cz + tilt[0] * math.cos(a) + tilt[1] * math.sin(a) + r.uniform(-wob, wob)
        pts.append(Vector((d.x * rx, d.y * ry, z)))
        outs.append(d)
    return pts, outs


# ── body (built in bone-local space) ───────────────────────────────────────
from mathutils.bvhtree import BVHTree


def hug(objs, pts, outs, lift):
    """Move band points onto the surface of the given rocks: cast from
    outside along -out, land on the surface, lift by `lift` (the band sits
    half sunk into the rock, as if it froze around it)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(o, dg) for o in objs]
    res = []
    for p, o in zip(pts, outs):
        o = Vector(o).normalized()
        best = None
        for t in trees:
            hit = t.ray_cast(p + o * 1.5, -o, 3.0)
            if hit[0] is not None and (best is None or hit[3] < best[3]):
                best = hit
        res.append((best[0] + o * lift) if best else p)
    return res


def ring_around(objs, z, n, seed, w, t, name, bone, tilt=(0.0, 0.0), bubbles=30):
    pts, outs = ring_pts(z, 0.1, 0.1, n, seed * 0.37, 0.0, seed, tilt)
    pts = hug(objs, pts, outs, t * 0.05)
    for o in strap(name, pts, outs, w, t, seed, closed=True, bubbles=bubbles):
        attach(o, bone)


# chest bone: origin at the chest centre; +Y forward, +Z up. The back splits
# along the spine into a rift; the core lies at the bottom of it. Few big
# masses (they carry the light and shadow), then the smaller chunks.
CH = "chest"
chest_rocks = []
attach(rock("torso", (0, 0.0, -0.02), (0.78, 0.62, 0.55), 20, 1, 0.025), CH)
for s in (-1, 1):
    # the rift walls: two great slabs along the spine, flat-topped
    o = rock("ridge", (s * 0.44, -0.12, 0.33), (0.4, 0.66, 0.32), 18, 2 + s, 0.025, cuts=3)
    attach(o, CH)
    chest_rocks.append(o)
    # chest slabs, split over the chest window
    o = rock("pec", (s * 0.38, 0.44, 0.02), (0.32, 0.22, 0.38), 16, 3 + s, 0.022)
    attach(o, CH)
    chest_rocks.append(o)
    attach(rock("pecl", (s * 0.3, 0.34, -0.36), (0.32, 0.24, 0.2), 14, 7 + s, 0.018), CH)
    # shoulder masses, capped with glacier ice
    o = rock("shoulder", (s * 0.86, 0.06, 0.14), (0.46, 0.46, 0.42), 18, 5 + s, 0.025)
    attach(o, CH)
    chest_rocks.append(o)
    attach(ice_block("shouldercap", (s * 0.92, -0.02, 0.44), (0.28, 0.3, 0.12), 150 + s), CH)
# the rift floor and the core in it
attach(rock("riftfloor", (0, -0.12, 0.1), (0.26, 0.55, 0.18), 14, 12, 0.018), CH)
core = G.obj("core", G.hull_mesh("core", G.blob_points((0, 0, 0), (0.12, 0.42, 0.11), 40, random.Random(19))), M_CORE, None)
attach(core, CH, Matrix.Translation((0, -0.12, 0.27)))
for k, (y, ax) in enumerate(((-0.4, (0.2, -0.3, 1)), (-0.15, (-0.25, 0.1, 1)), (0.1, (0.15, 0.3, 1)))):
    for o in crystal("coreshard", (0, y, 0.26), ax, 0.045, 0.2, 900 + k, sides=5, veil=False, mat=M_CORE):
        attach(o, CH)
# crystal lining the rift walls, pointing in and up
for s in (-1, 1):
    for k in range(4):
        r = random.Random(60 + k + 10 * s)
        y = -0.5 + 0.26 * k + r.uniform(-0.05, 0.05)
        for o in crystal("riftcrystal", (s * 0.15, y, 0.34 + r.uniform(-0.03, 0.03)), (-s * 0.8, r.uniform(-0.3, 0.3), 1.0),
                         0.035 + 0.015 * r.random(), 0.16 + 0.07 * r.random(), 70 + k + 10 * s, sides=5):
            attach(o, CH)
# crystal growths on the rift walls: a tall cluster over the left shoulder
cluster("backcrystal", (-0.5, -0.05, 0.6), (-0.35, -0.4, 1), 6, 1.05, 101, 0.5, CH)
cluster("backcrystal", (0.52, -0.25, 0.58), (0.4, -0.55, 1), 4, 0.66, 102, 0.55, CH)
cluster("backcrystal", (0.95, 0.0, 0.5), (0.6, -0.2, 1), 3, 0.38, 104, 0.6, CH)
# the chest window: a glimpse of the core in front
core2 = G.obj("chestcore", G.hull_mesh("chestcore", G.blob_points((0, 0, 0), (0.15, 0.12, 0.22), 30, random.Random(9))), M_CORE, None)
attach(core2, CH, Matrix.Translation((0, 0.48, 0.0)))
for o in cluster("chestcrystal", (0, 0.56, 0.02), (0, 1, 0.4), 4, 0.22, 41):
    attach(o, CH)
# glacier ice band across the chest: from the left shoulder down to the right flank
bp = [Vector((-0.86, 0.32, 0.42)), Vector((-0.6, 0.5, 0.3)), Vector((-0.3, 0.6, 0.16)), Vector((0.3, 0.6, -0.14)),
      Vector((0.6, 0.48, -0.3)), Vector((0.86, 0.3, -0.36))]
bo = [Vector((-0.3, 0.3, 1)), Vector((-0.2, 0.8, 0.5)), Vector((0, 1, 0.2)), Vector((0.1, 1, 0)), Vector((0.4, 0.8, -0.2)), Vector((0.8, 0.4, -0.3))]
bp = hug(chest_rocks, bp, bo, 0.02)
for o in strap("chestband", bp, bo, 0.1, 0.065, 170, bubbles=50):
    attach(o, CH)

# head bone: small, sunk forward; a heavy brow over two glowing slits
HD = "head"
attach(rock("skull", (0, 0.05, 0), (0.3, 0.32, 0.26), 16, 12, 0.018), HD)
attach(rock("brow", (0, 0.22, 0.1), (0.33, 0.13, 0.09), 12, 13, 0.012), HD)
attach(rock("jaw", (0, 0.18, -0.16), (0.25, 0.19, 0.11), 12, 14, 0.012), HD)
for s in (-1, 1):
    e = G.obj("eye", G.hull_mesh("eye", [Vector((s * 0.1 + dx, 0.27 + dy, 0.03 + dz)) for dx in (-0.045, 0.045) for dy in (-0.02, 0.01) for dz in (-0.009, 0.009)]), M_EYE, None)
    attach(e, HD)
    for o in crystal("horn", (s * 0.2, 0.0, 0.12), (s * 0.6, -0.5, 1), 0.05, 0.3, 400 + s, sides=5):
        attach(o, HD)

# pelvis bone, with a glacier-ice belt
PV = "pelvis"
pv = [rock("pelvis", (0, 0, 0), (0.55, 0.45, 0.38), 18, 20, 0.022), rock("belly", (0, 0.3, 0.12), (0.5, 0.35, 0.35), 16, 21, 0.022)]
for o in pv:
    attach(o, PV)
# the waist is bound to the chest by glacier ice: blocks frozen over the
# gap on the flanks and the belly
for k, (c, sz) in enumerate((((-0.48, 0.12, 0.3), (0.2, 0.3, 0.2)), ((0.48, 0.1, 0.32), (0.2, 0.28, 0.2)), ((0.0, 0.5, 0.3), (0.34, 0.14, 0.2)))):
    attach(ice_block("waistice", c, sz, 230 + k), PV)

# limbs: parts modelled along +Z from 0 to their length
L_UP, L_FORE, L_THIGH, L_SHIN = 0.78, 0.82, 0.45, 0.42
for s, side in ((-1, "L"), (1, "R")):
    U, F, K, T, S, FT = "uarm" + side, "fore" + side, "fist" + side, "thigh" + side, "shin" + side, "foot" + side
    attach(rock("uarm" + side, (0, 0, L_UP * 0.5), (0.29, 0.27, L_UP * 0.6), 16, 30 + s, 0.022), U)
    # forearm: a rock core bound by two glacier-ice bands, a thick ice cuff
    # at the wrist, shards jutting back
    fr = rock("forerock" + side, (0, 0, L_FORE * 0.5), (0.28, 0.26, L_FORE * 0.62), 16, 42 + s, 0.022)
    attach(fr, F)
    for k, z in enumerate((0.3,)):
        ring_around([fr], z, 12, 44 + k + 5 * (s + 1), 0.1, 0.055, "foreband" + side, F, tilt=(0.04 * s, 0.06))
    # the elbow frozen solid: ice over the joint
    attach(ice_block("elbowice" + side, (0, 0, 0.02), (0.26, 0.24, 0.2), 49 + s), F)
    attach(ice_block("cuff" + side, (0, 0, L_FORE * 0.8), (0.34, 0.32, 0.16), 48 + s), F)
    for k in range(3):
        r = random.Random(90 + k + 7 * s)
        for o in crystal("foreshard" + side, (s * 0.12, -0.17, 0.25 + 0.2 * k), (s * 0.5, -1.0, 0.6), 0.05, r.uniform(0.22, 0.34), 95 + k + 7 * s, sides=5):
            attach(o, F)
    # the fist: a heavy block, four squared knuckles, ice crusted over them
    attach(rock("fist" + side, (0, 0, 0), (0.44, 0.46, 0.37), 16, 60 + s, 0.025, cuts=3), K)
    for k in range(4):
        attach(rock("knuckle" + side, (-0.25 + 0.165 * k, 0.33, 0.02), (0.11, 0.11, 0.12), 10, 70 + k + 10 * s, 0.012, 0.008, cuts=2), K)
    attach(ice_block("knuckleice" + side, (0.0, 0.34, 0.11), (0.36, 0.12, 0.1), 80 + s), K)
    for o in cluster("fistcrystal" + side, (s * 0.12, -0.1, 0.3), (s * 0.4, -0.6, 1), 3, 0.3, 85 + s):
        attach(o, K)
    # legs: short pillars, an ice band round the shin
    attach(rock("thigh" + side, (0, 0, L_THIGH * 0.5), (0.33, 0.31, L_THIGH * 0.72), 14, 80 + s, 0.02), T)
    attach(ice_block("hipice" + side, (0, 0, 0.04), (0.27, 0.25, 0.17), 82 + s), T)
    attach(ice_block("kneeice" + side, (0, 0, 0.02), (0.24, 0.24, 0.16), 83 + s), S)
    sh = rock("shin" + side, (0, 0, L_SHIN * 0.5), (0.3, 0.29, L_SHIN * 0.72), 14, 85 + s, 0.02)
    attach(sh, S)
    ring_around([sh], L_SHIN * 0.62, 12, 86 + s, 0.075, 0.05, "shinband" + side, S, tilt=(0.0, -0.04), bubbles=20)
    attach(rock("foot" + side, (0, 0.08, 0.0), (0.31, 0.38, 0.15), 14, 90 + s, 0.015), FT)
    # glowing frost seams at the joints
    for j, (bone, at, n) in enumerate(((U, (0, 0, 0.02), 3), (F, (0, 0, 0.0), 3), (K, (0, -0.18, 0.12), 2), (T, (0, 0, 0.0), 3), (S, (0, 0, 0.0), 2))):
        seams("seam", at, n, 0.17, 300 + 10 * j + (s + 1), bone)


def core_light(name, ref, offset, energy, radius=0.06):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld["on"] = energy
    ld.shadow_soft_size = radius
    ld.color = (1, 1, 1)
    lo = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(lo)
    lo.parent = root
    LIGHTS.append([lo, ref, Matrix.Translation(offset)])


for k, y in enumerate((-0.42, -0.12, 0.18)):
    core_light("core%d" % k, core, (0, y, 0.12), 0.25)
core_light("corechest", core2, (0, 0.1, 0.0), 0.2)


# ── rig ────────────────────────────────────────────────────────────────────
def trs(pos, rx=0.0, ry=0.0, rz=0.0):
    return Matrix.Translation(pos) @ Euler((rx, ry, rz), "ZXY").to_matrix().to_4x4()


def seg(a, b, pole):
    z = (b - a).normalized()
    y = (pole - z * pole.dot(z))
    if y.length < 1e-6:
        y = z.orthogonal()
    y.normalize()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = a
    return m


def ik(a, target, l1, l2, pole):
    d = target - a
    dist = max(0.05, min(d.length, (l1 + l2) * 0.999))
    dn = d.normalized()
    cos_a = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
    ang = math.acos(max(-1.0, min(1.0, cos_a)))
    p = (pole - dn * pole.dot(dn)).normalized()
    elbow = a + (dn * math.cos(ang) + p * math.sin(ang)) * l1
    return elbow, a + dn * dist


SHOULDER = {"L": Vector((-0.97, 0.12, 0.05)), "R": Vector((0.97, 0.12, 0.05))}
HIP = {"L": Vector((-0.42, -0.05, -0.15)), "R": Vector((0.42, -0.05, -0.15))}


def solve(chest, head, pelvis, fists, feet, fist_rot=None):
    BONES.clear()
    BONES["chest"], BONES["head"], BONES["pelvis"] = chest, head, pelvis
    for side, s in (("L", -1), ("R", 1)):
        sh = chest @ SHOULDER[side]
        f = fists[side]
        pole = Vector((s * 0.8, -0.7, 0.3))
        elbow, wrist = ik(sh, f + Vector((0, 0, 0.36)), L_UP, L_FORE, pole)
        BONES["uarm" + side] = seg(sh, elbow, Vector((0, 1, 0)))
        BONES["fore" + side] = seg(elbow, wrist, Vector((0, 1, 0)))
        fr = fist_rot[side] if fist_rot else 0.0
        BONES["fist" + side] = trs(wrist - Vector((0, 0, 0.2)), fr, 0, s * 0.15)
        hip = pelvis @ HIP[side]
        ft = feet[side]
        knee, ankle = ik(hip, ft + Vector((0, 0, 0.12)), L_THIGH, L_SHIN, Vector((0, 1, 0.2)))
        BONES["thigh" + side] = seg(hip, knee, Vector((0, 1, 0)))
        BONES["shin" + side] = seg(knee, ankle, Vector((0, 1, 0)))
        BONES["foot" + side] = trs(ft + Vector((0, 0, 0.1)), 0, 0, s * 0.1)


def apply_bones():
    for o, bone, local in ATT:
        o.matrix_basis = BONES[bone] @ local


def place_lights():
    for lo, ref, off in LIGHTS:
        lo.matrix_basis = ref.matrix_basis @ off


def set_glow(k):
    if G.STATE["pass"] == "color":
        k = min(k, 0.45)
    set_knob("GLOW", k)
    for lo, _, _ in LIGHTS:
        lo.data["on"] = lo.data.get("base", lo.data["on"]) * k
    if G.STATE["pass"] == "glow":
        for lo, _, _ in LIGHTS:
            lo.data.energy = lo.data["on"]


for lo, _, _ in LIGHTS:
    lo.data["base"] = lo.data["on"]

# ── poses (kept from the family hulk: the prototype's frame sequences rely on them)
FIST_REST = {"L": Vector((-1.08, 0.6, 0.0)), "R": Vector((1.08, 0.6, 0.0))}
FOOT_REST = {"L": Vector((-0.5, -0.5, 0.0)), "R": Vector((0.5, -0.5, 0.0))}
STRIDE = 0.75


def stance(t=0.0, bob=0.0):
    pelvis = trs(Vector((0, -0.45, 0.78 + bob)), -0.25, 0.0, 0.0)
    chest = trs(Vector((0, 0.15, 1.32 + bob)), -0.42, 0.0, 0.0)
    head = chest @ trs(Vector((0, 0.72, 0.3)), 0.3, 0, 0)
    return pelvis, chest, head


def walk_target(rest, t, phase, lift):
    ph = (t + phase) % 1.0
    duty = 0.6
    if ph < duty:
        return rest + Vector((0, STRIDE * (0.5 - ph / duty), 0))
    u = (ph - duty) / (1 - duty)
    return rest + Vector((0, STRIDE * (-0.5 + G.smoothstep(0, 1, u)), lift * math.sin(math.pi * u)))


def pose_run(f):
    t = f / ANIMS["run"]
    bob = 0.05 * math.cos(4 * math.pi * t)
    sway = 0.07 * math.sin(2 * math.pi * t)
    yaw = 0.1 * math.sin(2 * math.pi * t)
    pelvis = trs(Vector((sway * 0.5, -0.45, 0.78 + bob)), -0.25, sway * 0.6, -yaw * 0.6)
    chest = trs(Vector((sway, 0.15, 1.32 + bob)), -0.42 - 0.03 * math.cos(4 * math.pi * t), -sway * 1.2, yaw)
    head = chest @ trs(Vector((0, 0.72, 0.3)), 0.3 + 0.06 * math.cos(4 * math.pi * t), 0, -yaw * 0.5)
    fists = {"L": walk_target(FIST_REST["L"], t, 0.0, 0.35), "R": walk_target(FIST_REST["R"], t, 0.5, 0.35)}
    feet = {"L": walk_target(FOOT_REST["L"], t, 0.5, 0.18), "R": walk_target(FOOT_REST["R"], t, 0.0, 0.18)}
    solve(chest, head, pelvis, fists, feet)
    set_glow(0.85 + 0.15 * math.cos(2 * math.pi * t))


# ground-pound keys: (rise, back tilt, fist height, fist forward)
POUND = [(-0.08, 0.05, 0.0, 0.85),     # 0 crouch
         (0.12, -0.05, 0.9, 0.7),      # 1 rising
         (0.32, -0.3, 2.0, 0.35),      # 2 fists up
         (0.38, -0.38, 2.35, 0.25),    # 3 peak (end of warmup)
         (-0.18, 0.75, 0.0, 1.45),     # 4 SLAM
         (-0.22, 0.8, 0.0, 1.5),       # 5 follow-through
         (-0.08, 0.55, 0.05, 1.2),     # 6 recover
         (0.0, 0.25, 0.0, 0.95)]       # 7 back to stance


def pose_attack(f):
    rise, tilt, fz, fy = POUND[f]
    pelvis = trs(Vector((0, -0.5, 0.78 + rise * 0.6)), -(0.25 + tilt * 0.3), 0, 0)
    chest = trs(Vector((0, 0.15 + tilt * 0.25, 1.32 + rise)), -(0.42 + tilt * 0.6), 0, 0)
    head = chest @ trs(Vector((0, 0.72, 0.3)), 0.3 + tilt * 0.3, 0, 0)
    spread = 0.5 if fz > 1.0 else (0.55 if f in (4, 5) else 1.0)
    fists = {s: Vector((sx * 1.08 * spread, fy, fz)) for s, sx in (("L", -1), ("R", 1))}
    feet = {"L": FOOT_REST["L"] + Vector((0, 0.1 if f >= 4 else 0, 0)), "R": FOOT_REST["R"] + Vector((0, 0.1 if f >= 4 else 0, 0))}
    rot = {"L": -1.2 if fz > 1.0 else 0.0, "R": -1.2 if fz > 1.0 else 0.0}
    solve(chest, head, pelvis, fists, feet, rot)
    set_glow([0.9, 1.1, 1.5, 1.9, 2.6, 2.0, 1.3, 1.0][f])


DEATH = {}


def death_plan():
    pelvis, chest, head = stance()
    solve(chest, head, pelvis, dict(FIST_REST), dict(FOOT_REST))
    r = random.Random(500)
    for i, (o, bone, local) in enumerate(ATT):
        m0 = BONES[bone] @ local
        p0 = m0.to_translation()
        ang = math.atan2(p0.y + 0.4, p0.x) + r.uniform(-0.4, 0.4)
        out = 0.25 + 0.55 * min(1.0, p0.z / 2.2) + r.uniform(0, 0.25)
        p1 = Vector((p0.x * 0.75 + math.cos(ang) * out * 0.6, p0.y * 0.7 + 0.35 + math.sin(ang) * out * 0.5, 0.0))
        p1.z = 0.12 + 0.25 * min(o.dimensions) * 0.5
        rot = Euler((r.uniform(-1.4, 1.4), r.uniform(-1.4, 1.4), r.uniform(-0.8, 0.8))).to_matrix().to_4x4()
        delay = max(0.0, 0.18 + 0.22 * (1.0 - p0.z / 2.4) + r.uniform(-0.05, 0.08))
        if bone.startswith(("foot", "shin")):
            delay = 0.45
        DEATH[i] = (m0, p1, rot, delay)


def pose_death(f):
    t = f / (ANIMS["death"] - 1)
    for i, (o, bone, local) in enumerate(ATT):
        m0, p1, rot, delay = DEATH[i]
        u = G.smoothstep(delay, min(1.0, delay + 0.45), t)
        p0 = m0.to_translation()
        pos = p0.lerp(p1, u)
        pos.z = p0.z + (p1.z - p0.z) * u * u + 0.05 * math.sin(math.pi * u) * (1 - u)
        shake = 0.02 * math.sin(37 * i + 9 * t) * (1 - u) * G.smoothstep(0.0, 0.15, t)
        q = m0.to_quaternion().slerp((rot @ m0).to_quaternion(), u)
        o.matrix_basis = Matrix.Translation(pos + Vector((shake, 0, 0))) @ q.to_matrix().to_4x4()
    set_glow(max(0.0, 2.5 * math.exp(-((t - 0.05) / 0.1) ** 2) + 0.9 * (1 - G.smoothstep(0.1, 0.45, t)) - 0.05))


def pose(anim, f):
    if anim == "run":
        pose_run(f)
        apply_bones()
    elif anim == "attack":
        pose_attack(f)
        apply_bones()
    else:
        pose_death(f)
    place_lights()
    bpy.context.view_layer.update()


SCALE = 1.45
root.scale = (SCALE, SCALE, SCALE)
W_T, H_T, CY = 5.2 * SCALE, 5.9 * SCALE, 0.95 * SCALE
G.camera(W_T, H_T, CY, RPX)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, H_T, CY, RPX, 0.0))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
pose_run(0)
apply_bones()
place_lights()
bpy.context.view_layer.update()
death_plan()


def set_pass(ps):
    G.set_pass(ps)
    if ps == "shadow":
        SW, SCX = W_T + 4.2 * SCALE, 2.1 * SCALE
        G.camera(SW, H_T, CY, RPX // 2, SCX)
        with open(os.path.join(OUT, "canvas-shadow.txt"), "w") as fh:
            fh.write("%g %g %g %d %g\n" % (SW, H_T, CY, RPX // 2, SCX))
    else:
        G.camera(W_T, H_T, CY, RPX if ps == "color" else RPX // 2)
        if ps == "glow":
            with open(os.path.join(OUT, "canvas-glow.txt"), "w") as fh:
                fh.write("%g %g %g %d %g\n" % (W_T, H_T, CY, RPX // 2, 0.0))
    sc.cycles.samples = SAMPLES if ps == "color" else max(32, SAMPLES // 3)


def shoot(ps, anim, d, f):
    path = os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f))
    if os.environ.get("HULK_RESUME") and os.path.exists(path):
        return
    pose(anim, f)
    n = N_DIR if anim != "death" else DEATH_DIRS
    root.rotation_euler = (0, 0, -2 * math.pi * d / n)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


def plain_names():
    names = {"torso": "Torso", "ridge": "Rift wall", "ridgeb": "Rift wall (rear)", "pec": "Chest slab", "pecl": "Chest slab (low)",
             "shoulder": "Shoulder", "shouldercap": "Shoulder ice cap", "keel": "Breastbone", "riftfloor": "Rift floor",
             "core": "Core (in the back rift)", "coreshard": "Core shard", "riftcrystal": "Rift crystal",
             "backcrystal": "Back crystal", "backcrystal_veil": "Back crystal fracture veil", "chestcore": "Chest core",
             "chestcrystal": "Chest crystal", "chestband": "Chest ice band", "chestband_bubbles": "Chest ice band bubbles",
             "skull": "Head", "brow": "Brow", "jaw": "Jaw", "eye": "Eye", "horn": "Horn crystal", "pelvis": "Pelvis",
             "belly": "Belly", "belt": "Waist ice band", "belt_bubbles": "Waist ice band bubbles", "seam": "Joint frost"}
    pre = {"uarm": "Upper arm", "forerock": "Forearm", "foreband": "Forearm ice band", "cuff": "Wrist ice cuff",
           "foreshard": "Forearm crystal", "fist": "Fist", "knuckle": "Knuckle", "knuckleice": "Knuckle ice",
           "fistcrystal": "Fist crystal", "thigh": "Thigh", "shin": "Shin", "shinband": "Shin ice band", "foot": "Foot"}
    for o in list(bpy.data.objects):
        n = o.name.split(".")[0]
        if n in names:
            o.name = names[n]
            continue
        for p, label in sorted(pre.items(), key=lambda kv: -len(kv[0])):
            if n.startswith(p) and len(n) > len(p) and n[len(p)] in "LR":
                rest = n[len(p) + 1:]
                o.name = "%s %s%s" % (label, n[len(p)], " " + rest.replace("_", " ").strip() if rest else "")
                break


def review(out_blend, out_dir):
    """Calm hulk and a mad copy beside it on Aquilo snow, a Factorio camera
    (45 deg orthographic, square pixels, as the game) and an orbit camera."""
    set_pass("color")
    pose("attack", 0)
    set_knob("GLOW", 0.9)
    # in the game the glow layer is tinted per mood; here the emission is
    # coloured instead: cyan calm, violet mad
    for m in (M_CORE, M_SEAM, M_EYE):
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Emission Color"].default_value = (0.3, 0.86, 1.0, 1)
    plain_names()
    mats = {}

    def mad_mat(m):
        if m is None:
            return None
        if not m.name.startswith(("Core", "Eyes", "Joint")):
            return m              # rock, ice and crystal are shared by both moods
        if m.name not in mats:
            c = m.copy()
            c.name = m.name + " (mad)"
            for n in c.node_tree.nodes:
                if n.name == "GLOW":
                    n.outputs[0].default_value = 1.4
            if c.name.startswith(("Core", "Eyes", "Joint")):
                for n in c.node_tree.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        n.inputs["Emission Color"].default_value = (0.62, 0.32, 1.0, 1)
            mats[m.name] = c
        return mats[m.name]

    def dup(o, parent):
        c = o.copy()
        if o.data is not None and o.type == "MESH":
            # the same mesh (identical surface); glowing parts get the mad
            # material through an object-level slot
            for i, slot in enumerate(o.material_slots):
                mm = mad_mat(slot.material)
                if mm is not slot.material:
                    c.material_slots[i].link = "OBJECT"
                    c.material_slots[i].material = mm
        elif o.type == "LIGHT":
            c.data = o.data.copy()
            c.data.color = (0.7, 0.45, 1.0)
        bpy.context.scene.collection.objects.link(c)
        c.parent = parent
        c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        c.name = o.name + " (mad)"
        for ch in o.children:
            dup(ch, c)
        return c
    root.name = "Glacier Hulk (calm)"
    mad_root = dup(root, None)
    mad_root.name = "Glacier Hulk (mad)"
    root.location = (-2.1, 0, 0)
    mad_root.location = (2.1, 0, 0)
    root.rotation_euler = mad_root.rotation_euler = (0, 0, -2 * math.pi * 9.5 / N_DIR)
    for lo in [o for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith("core")]:
        lo.data.energy = lo.data.get("on", 4.0) * 0.6
    # the core lights on in the review (the game adds them as the glow layer)
    bpy.context.view_layer.update()
    g = G.STATE["ground"]
    g.hide_render = False
    g.is_shadow_catcher = False
    g.name = "Ground (Aquilo snow)"
    gb = G.NB("Ground snow")
    gv = gb.coords(1.0)
    gn = gb.noise(gv, 2.0, 6, 0.6)
    gb.set("Base Color", gb.ramp(gn.outputs["Fac"], [(0.3, hx("#b9c7d4")), (0.7, hx("#dfe8f0"))]))
    gb.set("Roughness", 0.8)
    gb.set("Normal", gb.bump(gb.noise(gv, 20.0, 5).outputs["Fac"], 0.3, 0.02))
    g.data.materials.clear()
    g.data.materials.append(gb.done())
    sc.render.film_transparent = False
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = G.SKY_STRENGTH
    for l in bpy.data.lights:
        if l.name in ("key", "bounce", "rim"):
            l.energy = {"key": G.KEY_ENERGY, "bounce": G.BOUNCE, "rim": G.RIM}[l.name]
    cam = sc.camera
    cam.name = "Factorio camera (45 deg orthographic, as the game)"
    cam.data.ortho_scale = 11.0
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1100
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    cam.location = up * (1.6 / G.SQ2) - fwd * 80
    oc = bpy.data.cameras.new("Orbit camera")
    oc.lens = 60
    oo = bpy.data.objects.new("Orbit camera (three-quarter close-up)", oc)
    sc.collection.objects.link(oo)
    target = Vector((-2.1, 0.2, 1.5))
    oo.location = target + Vector((-5.6, -7.4, 3.6))
    oo.rotation_euler = (target - oo.location).to_track_quat("-Z", "Y").to_euler()
    sc.cycles.samples = 256
    G.render_to(os.path.join(out_dir, "_review_factorio.png"))
    sc.camera = oo
    sc.render.resolution_x, sc.render.resolution_y = 1400, 1400
    G.render_to(os.path.join(out_dir, "_review_orbit.png"))
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1100
    sc.cycles.samples = 64
    sc.cycles.preview_samples = 64
    sc.cycles.use_preview_denoising = True
    txt = bpy.data.texts.new("HOW TO VIEW")
    txt.write("Glacier Hulk HD review file\n\n"
              "The file opens in Material Preview through the Factorio camera (calm hulk left, mad right).\n"
              "Material Preview is EEVEE: it cannot show the rock's true displacement, its pointiness chips\n"
              "or the crystals' refraction exactly. To see the real thing:\n"
              "  - hover the 3D view, press Z and choose Rendered (Cycles, 64 samples, denoised), or\n"
              "  - press F12 for a full render through the Factorio camera.\n"
              "Orbit freely with the middle mouse button; Numpad 0 returns to the Factorio camera.\n"
              "The second camera, 'Orbit camera (three-quarter close-up)', frames the calm hulk:\n"
              "select it and press Ctrl+Numpad 0.\n"
              "In the game the glow is a separate additive layer tinted per mood; here the core lights\n"
              "are switched on so the rift glows in the render.\n")
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces[0]
                sp.shading.type = "MATERIAL"
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.region_3d.view_perspective = "CAMERA"
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)


def bbox_report():
    """Sheet frame sizes and video memory per animation, from the posed
    meshes' bounding boxes (no render): colour box in screen tiles (x, and
    0.707 (y + z) up), shadow box on the ground (cast 1.02 tiles east per
    tile of height)."""
    rep = {}
    total = 0
    for anim, nf in ANIMS.items():
        n = N_DIR if anim != "death" else DEATH_DIRS
        pick = {"attack": [0, 1, 2, 3, 4, 5, 7], "death": [0, 1, 2, 3, 5, 7, 8]}.get(anim, list(range(nf)))
        cb = [1e9, 1e9, -1e9, -1e9]
        sb = [1e9, 1e9, -1e9, -1e9]
        for d in range(n):
            for f in pick:
                pose(anim, f)
                root.rotation_euler = (0, 0, -2 * math.pi * d / n)
                bpy.context.view_layer.update()
                for o in G.CREATURE:
                    if o.type != "MESH":
                        continue
                    mw = o.matrix_world
                    for c in o.bound_box:
                        w = mw @ Vector(c)
                        sx, sy = w.x, -0.7071 * (w.y + w.z)
                        cb = [min(cb[0], sx), min(cb[1], sy), max(cb[2], sx), max(cb[3], sy)]
                        gx, gy = w.x + 1.02 * w.z, -0.7071 * w.y
                        sb = [min(sb[0], gx), min(sb[1], gy), max(sb[2], gx), max(sb[3], gy)]
        cw, ch = (cb[2] - cb[0]), (cb[3] - cb[1])
        sw, sh = (sb[2] - sb[0]), (sb[3] - sb[1])
        k = n * len(pick)
        col = cw * 128 * ch * 128 * 4 * k
        glow = cw * 64 * ch * 64 * 4 * k * (0 if anim == "death" else 1)
        shd = sw * 64 * sh * 64 * 4 * k
        rep[anim] = dict(frames=k, colour_tiles=(round(cw, 2), round(ch, 2)), shadow_tiles=(round(sw, 2), round(sh, 2)),
                         colour_MB=round(col / 1e6, 1), glow_MB_max=round(glow / 1e6, 1), shadow_MB=round(shd / 1e6, 1))
        total += col + glow + shd
    rep["total_MB_upper_bound"] = round(total / 1e6, 1)
    print("BBOX", json.dumps(rep))
    json.dump(rep, open(os.path.join(OUT, "bbox.json"), "w"), indent=1)


if JOB == "bbox":
    bbox_report()
elif JOB == "review":
    review(ARG, OUT)
elif JOB == "look":
    dirs = [int(x) for x in (ARG or "2,6").split(",")]
    for ps in ("color", "glow", "shadow"):
        set_pass(ps)
        for d in dirs:
            shoot(ps, "run", d, 0)
elif JOB == "preview":
    for ps in ("color", "glow", "shadow"):
        set_pass(ps)
        for d in (0, 2, 6, 10):
            shoot(ps, "run", d, 0)
        shoot(ps, "attack", 2, 3)
        shoot(ps, "attack", 2, 4)
        if ps != "glow":
            for f in (0, 4, 8):
                shoot(ps, "death", 1, f)
else:
    anim = JOB
    n = N_DIR if anim != "death" else DEATH_DIRS
    frames = [int(x) for x in ARG.split(",")] if ARG else list(range(ANIMS[anim]))
    dirs = [int(x) for x in os.environ["HULK_DIRS"].split(",")] if os.environ.get("HULK_DIRS") else list(range(n))
    for ps in ("color", "glow", "shadow"):
        if anim == "death" and ps == "glow":
            continue
        set_pass(ps)
        for d in dirs:
            for f in frames:
                shoot(ps, anim, d, f)
        print("PASS", ps, anim, flush=True)
print("ALL_DONE")
