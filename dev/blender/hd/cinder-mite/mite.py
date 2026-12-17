# Cinder Mite (Vulcanus wave enemy), HD detail pass (see ../../DETAIL-METHOD.md):
# a dog-sized tick of black volcanic glass. Plated glass head and thorax
# shield with bevelled, chipped, heat-tinted edges; an abdomen of six
# overlapping lava-crust tergites whose tucked front strips are the molten
# fissures; jointed, segmented legs.
#   blender -b -P mite.py -- <out_dir> <job> [samples]
# jobs: preview (run frame 0, 4 directions, attack, death; colour + glow)
#       look (one direction close-up, colour only, quick)
#       run | attack | death (16 directions, every frame, all passes)
# Passes: color, glowcalm (run only), glow (mad), shadow.
# Raw frames: <out>/<pass>-<anim>_<dd>_<ff>.png, canvas.txt, anims.json.
import bpy, math, sys, os, json, random
from mathutils import Vector

sys.dont_write_bytecode = True          # never touch the family folder's __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "cinder"))   # ccommon (family helpers, read only)
import ccommon as G
import detail as D

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/mite"
JOB = argv[1] if len(argv) > 1 else "preview"
SAMPLES = int(argv[2]) if len(argv) > 2 else 192
FPX, SS = 128, 3          # sheet px per tile (colour), raw supersampling (384 px per tile raw)
N_DIR = 16
ANIMS = {"run": 6, "attack": 5, "death": 5}
STRIDE = 0.30
SCALE = 1.85
os.makedirs(OUT, exist_ok=True)
sc = G.reset(SAMPLES)
D.vanilla_rig(G)
sc.cycles.max_bounces = 8
# crisp: a narrow pixel filter, OIDN with albedo + normal guides and the
# accurate prefilter (so it keeps texture), adaptive sampling held tight
sc.cycles.filter_width = 1.0
sc.cycles.adaptive_threshold = 0.008
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.render.use_motion_blur = False
rng = random.Random(11)

EMBER = (1.0, 0.26, 0.035)
HOT = (1.0, 0.62, 0.16)
WHITE_HOT = (1.0, 0.86, 0.5)
DEEP = (0.45, 0.035, 0.0)
SULPHUR = G.hexc("#c09a1c")
SULPHUR_PALE = G.hexc("#e2c35a")
# ── palettes (the user: "grey is a no-go, textures must be bright coloured")
# Every surface carries a saturated family hue; darkness only in cavities.
# Choose with the environment variable MITE_PALETTE (A is the recommendation).
PALETTES = {
    # A  ember garnet: oxblood-garnet obsidian, gold chips, terracotta crust, sulphur-ochre ash
    "A": dict(OBS="#5a1028", OBS_HI="#931c3c", CHIP="#d88a36", CHIP_HI="#ffc850",
              CRUST_D="#6a1c08", CRUST_M="#a84416", CRUST_L="#dc7a28", ASH="#cc8a26", ASH_HI="#f4bc40",
              LIP_WORN="#f0a83c", SOOT="#1e0502", TIP="#300804"),
    # B  petrol and sulphur: deep teal obsidian, copper chips, ochre-sulphur crust
    "B": dict(OBS="#065460", OBS_HI="#0a8090", CHIP="#d0742c", CHIP_HI="#ffa850",
              CRUST_D="#6a4206", CRUST_M="#aa700c", CRUST_L="#dcaa24", ASH="#d4b02a", ASH_HI="#f6d84a",
              LIP_WORN="#f0c040", SOOT="#061408", TIP="#04282e"),
    # C  temper violet: indigo-violet obsidian, straw chips, bronze crust
    "C": dict(OBS="#2c0c6c", OBS_HI="#4e1cb0", CHIP="#d0a434", CHIP_HI="#ffdc5c",
              CRUST_D="#5c2a08", CRUST_M="#985614", CRUST_L="#cc8c26", ASH="#cca232", ASH_HI="#f2d050",
              LIP_WORN="#e8bc40", SOOT="#10041c", TIP="#1c0836"),
}
PAL_NAME = os.environ.get("MITE_PALETTE", "A")
PAL = {k: G.hexc(v) for k, v in PALETTES[PAL_NAME].items()}
OBS, OBS_HI, CHIP, CHIP_HI = PAL["OBS"], PAL["OBS_HI"], PAL["CHIP"], PAL["CHIP_HI"]
CRUST_D, CRUST_M, CRUST_L = PAL["CRUST_D"], PAL["CRUST_M"], PAL["CRUST_L"]
ASH, ASH_HI, LIP_WORN, SOOT, TIP = PAL["ASH"], PAL["ASH_HI"], PAL["LIP_WORN"], PAL["SOOT"], PAL["TIP"]
SLAG = (0.025, 0.008, 0.004)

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


def magma_col(b, fac, heat):
    cool = b.ramp(fac, [(0.2, DEEP), (0.6, EMBER), (0.95, HOT)])
    hot = b.ramp(fac, [(0.2, EMBER), (0.6, HOT), (0.95, WHITE_HOT)])
    return b.mix(heat, cool, hot)


# ── materials ──────────────────────────────────────────────────────────────
def conchoidal(b, v, scale, rings=70.0):
    """Conchoidal fracture: concentric ripples spreading from random strike
    points (voronoi F1 distance -> sine), fading away from each point."""
    vo = b.voronoi(v, scale, "F1")
    d = vo.outputs["Distance"]
    ph = b.math("MULTIPLY", vo.outputs["Color"], 6.0)
    w = b.math("SINE", b.math("ADD", b.math("MULTIPLY", d, rings), ph))
    fade = b.maprange(d, 0.0, 0.35, 1.0, 0.0)
    # only some strike points left ripples, and they break up
    keep = b.maprange(vo.outputs["Color"], 0.55, 0.75)
    brk = b.maprange(b.noise(v, 25.0, 3).outputs["Fac"], 0.35, 0.6)
    return b.math("MULTIPLY", b.math("MULTIPLY", w, fade), b.math("MULTIPLY", keep, brk)), d


def scratches(b, v, scale, rot, density=0.5):
    """Fine straight scratches: stretched noise thresholded to hairlines,
    broken up so they come and go."""
    mp = b.n("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = rot
    mp.inputs["Scale"].default_value = (scale, scale * 0.012, scale * 0.3)   # long, nearly straight
    b.l(v, mp.inputs["Vector"])
    n = b.noise(mp.outputs["Vector"], 1.0, 0, 0.5)
    line = b.maprange(b.math("ABSOLUTE", b.math("SUBTRACT", n.outputs["Fac"], 0.5)), 0.0, 0.012, 1.0, 0.0)
    brk = b.maprange(b.noise(v, 9.0, 2).outputs["Fac"], 0.5 - 0.1 * density, 0.62 - 0.1 * density)
    return b.math("MULTIPLY", line, brk, clamp=True)


def m_glass(name, film=True, spec_lo=0.35):
    """Knapped obsidian plate with relief at three scales: conchoidal fracture
    ripples (medium), scratches and grain (fine), chipped borders that step
    down with a crisp lit edge, varied roughness (smudged, polished,
    scratched, dusty), temper tint along the border ('edge' attribute), ash
    in the crevices, rainbow film only on clean glass."""
    b = G.NB(name)
    v = b.coords(1.0)
    edge = b.attr("edge")
    near = b.maprange(edge, 0.001, 0.009, 1.0, 0.0)           # 1 at the border
    con1, _ = conchoidal(b, v, 6.0, 45.0)
    con2, _ = conchoidal(b, b.coords(1.0), 13.0, 60.0)
    con = b.math("ADD", b.math("MULTIPLY", con1, 0.6), b.math("MULTIPLY", con2, 0.4))
    sc1 = scratches(b, v, 60.0, (0.3, 0.2, 0.7))
    sc2 = scratches(b, v, 90.0, (1.1, 0.4, -0.9), 0.3)
    scr = b.math("MAXIMUM", sc1, sc2)
    base = b.noise(v, 5.0, 3)
    c = b.mix(b.math("MULTIPLY", base.outputs["Fac"], 0.9), OBS, OBS_HI)
    # chips: flakes knocked out of the border, a sharp step (crisp lit edge)
    cn = b.noise(v, 48.0, 5, 0.65)
    chips = b.math("MULTIPLY", near, b.maprange(cn.outputs["Fac"], 0.5, 0.53), clamp=True)
    fl = b.maprange(b.noise(v, 140.0, 3).outputs["Fac"], 0.7, 0.72)
    chips = b.math("MAXIMUM", chips, b.math("MULTIPLY", fl, 0.8))
    # heat tint as on a tempered blade: straw at the very border -> bronze
    # -> purple -> steel blue inward, fading out by 0.016 units
    tg = b.maprange(b.math("ADD", edge, b.math("MULTIPLY", b.noise(v, 30.0, 2).outputs["Fac"], 0.004)), 0.0, 0.016)
    band = b.math("MULTIPLY", b.maprange(edge, 0.0, 0.016, 1.0, 0.0), 0.75)
    c = b.mix(band, c, b.mix(0.35, G.temper(b, tg), OBS))
    c = b.mix(b.math("MULTIPLY", scr, 0.3), c, CHIP)
    c = b.mix(chips, c, CHIP)
    # bright wear on convex edges and ridges (AO inside mode)
    cvx = D.convex(b, 0.008)
    wear = b.math("MULTIPLY", cvx, b.maprange(b.noise(v, 70.0, 3).outputs["Fac"], 0.42, 0.58), clamp=True)
    c = b.mix(wear, c, CHIP_HI)
    cav = D.cavity(b, 0.035)
    up = D.up_facing(b, 0.35, 0.95)
    dn = b.noise(v, 34.0, 5, 0.65)
    dust = b.math("MAXIMUM", b.math("MULTIPLY", b.maprange(cav, 0.8, 0.4), 0.85),
                  b.math("MULTIPLY", up, b.maprange(dn.outputs["Fac"], 0.6, 0.72, 0.0, 0.35)), clamp=True)
    c = b.mix(dust, c, ASH)
    c = G.ao_dirt(b, c, 0.03, 0.45, SOOT, 0.95)
    b.set("Base Color", c)
    smudge = b.noise(v, 6.0, 4, 0.6)
    rough = b.maprange(smudge.outputs["Fac"], 0.35, 0.65, 0.1, 0.34)
    rough = smix(b, b.math("MULTIPLY", near, 0.7), rough, 0.07)       # polished border: thin bright line
    rough = smix(b, scr, rough, 0.45)
    rough = smix(b, chips, rough, 0.58)
    rough = smix(b, dust, rough, 0.92)
    b.set("Roughness", rough)
    clean = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, chips), b.math("SUBTRACT", 1.0, dust), clamp=True)
    if film:
        D.film_masked(b, v, clean)
    b.set("Specular IOR Level", b.math("ADD", spec_lo, b.math("MULTIPLY", near, 1.0 - spec_lo)))
    # real relief (adaptive displacement): flaked chips, fracture ripples
    hd = b.math("ADD", b.math("MULTIPLY", chips, -0.0024), b.math("MULTIPLY", con, 0.0004))
    D.displace(b, hd)
    # bump for what is finer than a micro-polygon: scratches and grain
    grain = b.noise(v, 320.0, 2).outputs["Fac"]
    h = b.math("ADD", b.math("MULTIPLY", scr, -0.5), b.math("MULTIPLY", grain, 0.15))
    b.set("Normal", b.bump(h, 0.6, 0.002))
    return b.done()


def smix(b, fac, a, c):
    """Scalar mix: a + fac * (c - a); a, c sockets or floats."""
    return b.math("ADD", b.math("MULTIPLY", fac, b.math("SUBTRACT", c, a)), a)


def vesicles(b, v, scale, amount=1.0):
    """Gas pits in the crust: voronoi F1 dots of random radius. Returns
    (pit 0..1 inside a pit, rim 0..1 on the pit's lip)."""
    vo = b.voronoi(v, scale, "F1")
    vo.inputs["Randomness"].default_value = 1.0
    r = b.maprange(vo.outputs["Color"], 0.0, 1.0, 0.04, 0.3)         # radius per cell: mostly small, a few large
    keep = b.maprange(b.noise(v, 4.0, 2).outputs["Fac"], 0.45, 0.6, 0.0, amount)
    d = vo.outputs["Distance"]
    pit = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, b.math("DIVIDE", d, r), clamp=True), keep, clamp=True)
    pit = b.maprange(pit, 0.0, 0.25)                                  # steep walls
    return pit


def m_crust():
    """Lava-crust tergite with relief at three scales: plates raised, sunken
    and tilted with V-cracks between them (geometry: 'crack', 'elev'),
    hairline cracks, vesicles and grain (bump). A glassy obsidian lip on the
    plate border, sulphur at some crack mouths, the tucked front strip
    ('fis') molten."""
    b = G.NB("crust")
    v = b.coords(1.0)
    crack = b.attr("crack")
    crack1 = b.attr("crack1")     # the big cracks only (glow there)
    cell = b.attr("cell")
    elev = b.attr("elev")
    fis = b.attr("fis")
    hotc = b.attr("hotc")
    edge = b.attr("edge")
    glow, heat, seamlo = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.5), knob(b, "SEAMLO", 0.3)
    lip = b.maprange(edge, 0.006, 0.026, 1.0, 0.0)
    n1 = b.noise(v, 9.0, 5, 0.6)
    # colour per plate, raised plates weathered paler, sunken ones darker
    k = b.math("ADD", b.math("MULTIPLY", cell, 0.45), b.math("MULTIPLY", n1.outputs["Fac"], 0.35))
    k = b.math("ADD", k, b.math("MULTIPLY", b.math("SUBTRACT", elev, 0.5), 0.6))
    c = b.ramp(k, [(0.15, CRUST_D), (0.5, CRUST_M), (0.85, CRUST_L)])
    up = D.up_facing(b, 0.45, 0.95)
    an = b.noise(v, 20.0, 5, 0.65)
    ashm = b.math("MULTIPLY", up, b.maprange(an.outputs["Fac"], 0.6, 0.74, 0.0, 0.5), clamp=True)
    c = b.mix(ashm, c, ASH)
    # hairline cracks (fine scale) on the plates
    hv = b.voronoi(b.noise(v, 6.0, 2).outputs["Color"], 70.0, "DISTANCE_TO_EDGE")
    hair = b.math("MULTIPLY", b.maprange(hv.outputs["Distance"], 0.035, 0.0), b.maprange(b.noise(v, 11.0, 2).outputs["Fac"], 0.45, 0.6), clamp=True)
    pit = vesicles(b, v, 80.0, 0.55)
    pit2 = vesicles(b, b.coords(1.7), 150.0, 0.35)
    pits = b.math("MAXIMUM", pit, pit2)
    # crack walls: dark slag, sulphur bloom at the crack mouth in places
    incrack = b.maprange(crack, 0.0035, 0.0012)
    mouth = b.math("MULTIPLY", b.maprange(crack, 0.006, 0.003), b.math("SUBTRACT", 1.0, incrack), clamp=True)
    sn = b.noise(v, 30.0, 3)
    sul = b.math("MULTIPLY", b.math("MULTIPLY", mouth, b.maprange(sn.outputs["Fac"], 0.6, 0.7), clamp=True), 0.6)
    c = b.mix(sul, c, SULPHUR)
    c = b.mix(b.math("MULTIPLY", hair, 0.75), c, SLAG)
    c = b.mix(b.math("MULTIPLY", pits, 0.35), c, SOOT)
    c = b.mix(incrack, c, SLAG)
    # glassy lip
    c = b.mix(lip, c, b.mix(b.math("MULTIPLY", b.maprange(edge, 0.0, 0.012, 1.0, 0.0), 0.6), OBS, G.temper(b, b.noise(v, 6.0, 2).outputs["Fac"])))
    worn = b.math("MULTIPLY", b.math("MULTIPLY", lip, D.up_facing(b, 0.2, 0.8)), b.maprange(b.noise(v, 45.0, 3).outputs["Fac"], 0.42, 0.6), clamp=True)
    c = b.mix(worn, c, LIP_WORN)
    c = b.mix(fis, c, SLAG)
    # pale ash and weathering on the high points, soot in every cavity
    cvx = D.convex(b, 0.006)
    hi = b.math("MAXIMUM", b.math("MULTIPLY", cvx, 0.55), b.math("MULTIPLY", b.maprange(elev, 0.7, 0.98), 0.35))
    hi = b.math("MULTIPLY", hi, b.maprange(b.noise(v, 14.0, 3).outputs["Fac"], 0.4, 0.62), clamp=True)
    hi = b.math("MULTIPLY", hi, b.math("SUBTRACT", 1.0, b.math("MAXIMUM", fis, lip)), clamp=True)
    c = b.mix(hi, c, ASH_HI)
    c = G.ao_dirt(b, c, 0.025, 0.5, SOOT, 0.97)
    b.set("Base Color", c)
    rough = b.maprange(n1.outputs["Fac"], 0.3, 0.7, 0.66, 0.88)
    rough = smix(b, b.maprange(elev, 0.6, 0.9), rough, 0.52)            # abraded high spots
    rough = smix(b, pits, rough, 0.97)
    rough = smix(b, lip, rough, 0.12)
    b.set("Roughness", rough)
    D.film_masked(b, v, lip)
    b.set("Specular IOR Level", b.math("ADD", 0.4, b.math("MULTIPLY", lip, 0.6)))
    mn = b.noise(v, 7.0, 6, 0.6, 0.8)
    col = magma_col(b, mn.outputs["Fac"], heat)
    fl = b.noise(v, 3.0, 2)
    open_f = b.math("MULTIPLY", fis, b.maprange(fl.outputs["Fac"], 0.3, 0.6, 0.35, 1.0))
    bigcrack = b.maprange(crack1, 0.003, 0.001)
    open_c = b.math("MULTIPLY", bigcrack, b.math("MULTIPLY", b.math("DIVIDE", b.math("SUBTRACT", hotc, seamlo), b.math("SUBTRACT", 1.0, seamlo), clamp=True), 0.8))
    e = b.math("MAXIMUM", open_f, open_c)
    b.emit(col, b.math("MULTIPLY", b.math("POWER", e, 1.3), b.math("MULTIPLY", glow, 3.4)))
    # real relief (adaptive displacement): vesicle pits, hairline cracks
    flat = b.math("SUBTRACT", 1.0, b.math("MAXIMUM", lip, fis))
    hd = b.math("ADD", b.math("MULTIPLY", pits, -0.0035), b.math("MULTIPLY", hair, -0.0014))
    hd = b.math("ADD", hd, b.math("MULTIPLY", n1.outputs["Fac"], 0.0012))
    D.displace(b, b.math("MULTIPLY", hd, flat))
    grain = b.noise(v, 380.0, 2).outputs["Fac"]
    b.set("Normal", b.bump(b.math("MULTIPLY", grain, flat), 0.5, 0.002))
    return b.done()


def m_core():
    """Under the tergites and the belly: slag with glowing veins."""
    b = G.NB("core")
    v = b.coords(1.0)
    glow, heat = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.5)
    n = b.noise(v, 10.0, 5)
    vor = b.voronoi(b.noise(v, 4.0, 2).outputs["Color"], 7.0, "DISTANCE_TO_EDGE")
    vein = b.maprange(vor.outputs["Distance"], 0.06, 0.0)
    c = b.mix(b.math("MULTIPLY", n.outputs["Fac"], 0.8), CRUST_D, SOOT)
    c = b.mix(vein, c, SLAG)
    b.set("Base Color", c)
    b.set("Roughness", 0.75)
    col = magma_col(b, n.outputs["Fac"], heat)
    b.emit(col, b.math("MULTIPLY", b.math("ADD", b.math("MULTIPLY", vein, 0.9), 0.08), b.math("MULTIPLY", glow, 3.0)))
    return b.done()


def leg_coords(b):
    """Texture space that travels with a leg (or palp, chelicera) from frame
    to frame: (length along, cos, sin around), from per-vertex attributes,
    so the texture never swims as the mesh is rebuilt each frame."""
    cx = b.n("ShaderNodeCombineXYZ")
    for i, n in enumerate(("lx", "ly", "lz")):
        b.l(b.attr(n), cx.inputs[i])
    return cx.outputs[0]


def m_leg():
    """Leg segments with relief at three scales: segment plates with dark,
    ash-filled joint gaps and heat-tinted ends (large), six longitudinal
    ridges and annular growth rings (medium), chips, scratches and grain
    (fine). Polished ridges, dusty valleys; an ember band at the knee."""
    b = G.NB("leg")
    v = leg_coords(b)
    jn = b.attr("jn")          # 1 at a joint gap
    endz = b.attr("endz")      # 1 near a segment end (plate border)
    band = b.attr("band")
    tip = b.attr("tip")
    ridge = b.attr("ridge")    # 1 on a ridge crest, 0 in the valley
    glow = knob(b, "GLOW", 1.0)
    lx = b.attr("lx")
    rings = b.math("SINE", b.math("MULTIPLY", b.math("ADD", lx, b.math("MULTIPLY", b.noise(v, 12.0, 2).outputs["Fac"], 0.03)), 170.0))
    rings = b.math("MULTIPLY", b.maprange(rings, 0.75, 1.0), b.maprange(b.noise(v, 20.0, 2).outputs["Fac"], 0.4, 0.6), clamp=True)
    c = b.mix(b.math("MULTIPLY", b.noise(v, 18.0, 4).outputs["Fac"], 0.9), OBS, OBS_HI)
    c = b.mix(b.math("MULTIPLY", ridge, 0.35), c, OBS_HI)
    c = b.mix(b.math("MULTIPLY", endz, 0.8), c, b.mix(0.3, G.temper(b, b.math("SUBTRACT", 1.0, endz)), OBS))
    cn = b.noise(v, 90.0, 4, 0.6)
    chips = b.math("MULTIPLY", b.math("MAXIMUM", endz, b.math("MULTIPLY", ridge, 0.6)), b.maprange(cn.outputs["Fac"], 0.56, 0.6), clamp=True)
    scr = scratches(b, v, 110.0, (0.0, 0.0, 0.15), 0.6)
    c = b.mix(b.math("MULTIPLY", scr, 0.45), c, CHIP)
    c = b.mix(chips, c, CHIP)
    # joints: ash packed into the gap, black at its core
    c = b.mix(b.maprange(jn, 0.15, 0.6), c, ASH)
    c = b.mix(b.maprange(jn, 0.75, 1.0), c, SOOT)
    c = b.mix(band, c, (0.5, 0.18, 0.04))
    c = b.mix(tip, c, TIP)
    up = D.up_facing(b, 0.5, 0.95)
    valley = b.math("SUBTRACT", 1.0, ridge)
    dust = b.math("MULTIPLY", b.math("MULTIPLY", up, valley), b.maprange(b.noise(v, 40.0, 4).outputs["Fac"], 0.5, 0.65, 0.0, 0.7), clamp=True)
    c = b.mix(dust, c, ASH)
    cvx = D.convex(b, 0.005)
    wear = b.math("MULTIPLY", cvx, b.maprange(b.noise(v, 60.0, 3).outputs["Fac"], 0.4, 0.58), clamp=True)
    c = b.mix(wear, c, CHIP_HI)
    c = G.ao_dirt(b, c, 0.02, 0.45, SOOT, 0.95)
    b.set("Base Color", c)
    rough = smix(b, ridge, 0.36, 0.14)
    rough = smix(b, scr, rough, 0.45)
    rough = smix(b, chips, rough, 0.6)
    rough = smix(b, b.math("MAXIMUM", dust, b.maprange(jn, 0.15, 0.6)), rough, 0.92)
    b.set("Roughness", rough)
    D.film_masked(b, v, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, chips), b.math("SUBTRACT", 1.0, dust), clamp=True), scale=5.0)
    b.set("Specular IOR Level", b.math("ADD", 0.45, b.math("MULTIPLY", ridge, 0.5)))
    b.emit((1.0, 0.36, 0.06), b.math("MULTIPLY", b.math("POWER", band, 1.5), b.math("MULTIPLY", glow, 2.4)))
    hd = b.math("ADD", b.math("MULTIPLY", rings, 0.0007), b.math("MULTIPLY", chips, -0.0016))
    D.displace(b, hd)
    h = b.math("ADD", b.math("MULTIPLY", scr, -0.5), b.math("MULTIPLY", b.noise(v, 400.0, 2).outputs["Fac"], 0.15))
    b.set("Normal", b.bump(h, 0.6, 0.002))
    return b.done()


def m_fang():
    """Chelicerae: ridged, scratched obsidian blades; white-hot tips."""
    b = G.NB("fang")
    tip = b.attr("tip")
    ridge = b.attr("ridge")
    glow, heat = knob(b, "GLOW", 1.0), knob(b, "HEAT", 0.5)
    v = leg_coords(b)
    c = b.mix(b.math("MULTIPLY", b.noise(v, 50.0, 3).outputs["Fac"], 0.8), OBS, OBS_HI)
    c = b.mix(b.math("MULTIPLY", ridge, 0.4), c, OBS_HI)
    scr = scratches(b, v, 140.0, (0.0, 0.0, 0.2), 0.7)
    c = b.mix(b.math("MULTIPLY", scr, 0.5), c, CHIP)
    c = b.mix(tip, c, (0.45, 0.1, 0.01))
    b.set("Base Color", c)
    b.set("Roughness", smix(b, scr, smix(b, ridge, 0.3, 0.1), 0.45))
    D.film_masked(b, v, b.math("SUBTRACT", 1.0, tip), scale=6.0)
    col = b.mix(heat, EMBER, WHITE_HOT)
    b.emit(col, b.math("MULTIPLY", b.math("POWER", tip, 2.0), b.math("MULTIPLY", glow, 4.0)))
    h = b.math("ADD", b.math("MULTIPLY", scr, -0.5), b.math("MULTIPLY", b.noise(v, 300.0, 2).outputs["Fac"], 0.15))
    b.set("Normal", b.bump(h, 0.6, 0.002))
    return b.done()


def m_eye():
    b = G.NB("eye")
    glow = knob(b, "GLOW", 1.0)
    b.set("Base Color", SULPHUR_PALE)
    b.set("Roughness", 0.08)
    b.set("Coat Weight", 1.0)
    b.emit((1.0, 0.75, 0.2), b.math("MULTIPLY", glow, 1.8))
    return b.done()


def m_spark():
    b = G.NB("spark")
    k = knob(b, "SPARK", 1.0)
    b.set("Base Color", (0, 0, 0))
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    soft = b.maprange(lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.2)
    b.emit(HOT, b.math("MULTIPLY", soft, b.math("MULTIPLY", k, 6.0)))
    return b.done()


M_GLASS = m_glass("glass")
M_GLASS_DARK = m_glass("glass_under", film=False, spec_lo=0.4)
M_CRUST, M_CORE, M_LEG, M_FANG, M_EYE, M_SPARK = m_crust(), m_core(), m_leg(), m_fang(), m_eye(), m_spark()

# ── model ──────────────────────────────────────────────────────────────────
root = bpy.data.objects.new("root", None)
G.link(root, creature=False)
body = bpy.data.objects.new("body", None)
G.link(body, creature=False)
body.parent = root
BODY_Z = 0.2

# abdomen: six overlapping lava-crust tergites over a glowing core
AB_C = Vector((0.0, -0.16, 0.215))
AB_R = Vector((0.245, 0.285, 0.155))
abd = bpy.data.objects.new("abd", None)
G.link(abd, creature=False)
abd.parent = body
abd.location = AB_C


def ab_point(t, phi, m=1.0):
    """t: 0 front .. 1 rear; phi: angle around the long axis, 0 = top.
    A superellipse profile (full shoulders, blunt rear), a flatter belly."""
    x = 1 - 2 * t
    s = max(0.0, 1 - x * x) ** 0.5
    s *= 0.9 + 0.1 * G.smoothstep(0.0, 0.7, t)    # egg: fuller toward the rear
    s = max(s, 0.3) if t < 0.5 else s             # front stays open under the thorax
    px = AB_R.x * s * math.sin(phi) * m
    pz = AB_R.z * s * math.cos(phi) * m
    if pz < 0:
        pz *= 0.62
    return Vector((px, AB_R.y * x * (1 + 0.02 * (m - 1)), pz))


core_me = G.grid_mesh("core", 72, 40, lambda u, v: (ab_point(min(0.995, 0.01 + v), 2 * math.pi * u, 0.965), {"edge": 1.0}),
                      wrap_u=True, cap0=True, cap1=True)
core = G.obj("core", core_me, M_CORE, abd)

# band borders equal in arc length (angle from the front pole), not in t
BANDS = [(1 - math.cos(math.pi * q)) / 2 for q in (0.0, 0.2, 0.36, 0.51, 0.65, 0.79, 0.995)]
PHI = math.radians(118)


def band_fn(k):
    t0, t1 = BANDS[k], BANDS[k + 1]
    tuck = 0.05 if k > 0 else 0.0         # front strip tucked under the band ahead
    seed = 13.1 * k

    def fn(u, v):
        phi = (2 * u - 1) * PHI * (1 - 0.06 * k / 5)
        # gap to the next band varies: open fissures on top, closed on the flanks
        gn = G.fbm(Vector((math.sin(phi) * 2.1, k * 1.7, 0.3)), 2)
        t = t0 - tuck + v * (t1 - t0 + tuck - 0.016 * (1 + gn) - 0.012 * max(0.0, math.cos(phi)))
        tl = v
        # roof tile: low at the tucked front, rising to a rolled lip at the rear
        m = 1.0 + 0.10 * tl ** 0.8 - 0.025 * G.smoothstep(0.88, 1.0, tl) + 0.004 * k
        if k == len(BANDS) - 2:              # festoons: scalloped rear margin
            m += 0.02 * tl * abs(math.sin(phi * 4.5)) - 0.01 * tl
        p = ab_point(t, phi, m)
        d = Vector((p.x / AB_R.x, p.y / AB_R.y, p.z / AB_R.z)).normalized()
        nrm = Vector((d.x / AB_R.x, d.y / AB_R.y, d.z / AB_R.z)).normalized()
        # crust relief at three scales. Large: plates of varied size (two
        # voronoi layers, the finer one only in some regions), each raised or
        # sunken and tilted on its own. Medium: V-shaped cracks, deep between
        # the big plates, shallow between the small ones. Fine (shader):
        # hairline cracks, vesicles, grain.
        cA, hA, oA = D.crack_field(p, 11.0, seed)
        cB, hB, oB = D.crack_field(p, 26.0, seed + 5)
        region = G.smoothstep(-0.15, 0.3, G.fbm(p * 6.0 + Vector((seed, 2.0, 0)), 2))
        cminor = cB + (1 - region) * 0.03
        ta = 2 * math.pi * hA
        tilt = oA.dot(Vector((math.cos(ta), math.sin(ta), 0.4 * math.cos(3 * ta)))) * 0.07
        tb = 2 * math.pi * hB
        tilt += region * oB.dot(Vector((math.cos(tb), math.sin(tb), 0))) * 0.04
        elev = (hA - 0.5) * 2 * 0.0035 + region * (hB - 0.5) * 2 * 0.0018
        # continuous at every crack (no cliffs, no solidify spikes): plate
        # offsets fade to zero at the crack line; upturned rims just inside
        fa = G.smoothstep(0.0, 0.007, cA)
        fb = G.smoothstep(0.0, 0.004, cminor)
        tilt *= fa * fb
        elev *= fa * fb
        elev += 0.0016 * math.exp(-((cA - 0.0055) / 0.0018) ** 2)
        vmaj = 1 - G.smoothstep(0.0, 0.0045, cA)
        vmin = 1 - G.smoothstep(0.0, 0.0025, cminor)
        # the fissure: open in stretches, bridged by crust elsewhere
        br = 0.25 + 0.75 * G.smoothstep(-0.35, 0.05, G.fbm(Vector((math.sin(phi) * 3.3 + k * 5.1, math.cos(phi) * 3.3, k * 1.3)), 3))
        fis = (1 - G.smoothstep(0.16, 0.3, v)) * br if k > 0 else 0.0
        lipz = G.smoothstep(0.85, 0.97, v)            # the glass lip stays smooth
        disp = (elev + tilt - 0.0055 * vmaj - 0.0025 * vmin + 0.0008 * G.fbm(p * 90, 2)) * (1 - lipz) * (1 - 0.7 * fis)
        p = p + nrm * disp
        crack = min(cA, cminor * 1.4)
        h = hA * 0.65 + hB * 0.35 * region
        return p, {"crack": crack, "crack1": cA, "cell": h, "fis": fis, "hotc": G.hash01(int(hA * 997), k, 5),
                   "elev": 0.5 + (elev + tilt) / 0.012}

    return fn


TERG = []
for k in range(len(BANDS) - 1):
    o = D.shell(G, "terg%d" % k, 260, 72, band_fn(k), M_CRUST, abd, thick=0.012, bevel=0.0025)
    D.adaptive(o, 1.5)
    TERG.append(o)
abd.location = AB_C

# thorax: a dark core with a three-plate glass shield over it
TH_C = Vector((0.0, 0.2, 0.16))
tc = G.obj("thorax", G.grid_mesh("thorax", 40, 20, lambda u, v: (
    TH_C + Vector((0.135 * math.sin(math.pi * v) * math.cos(2 * math.pi * u), 0.2 * math.cos(math.pi * v),
                   0.075 * math.sin(math.pi * v) * math.sin(2 * math.pi * u))), {"edge": 1.0}), cap0=True, cap1=True), M_GLASS_DARK, body)


def scutum_h(x, y):
    """Shield surface height at (x, y): a dome peaking behind the middle,
    a medial keel, two cervical grooves."""
    v = (0.42 - y) / 0.38                 # 0 front .. 1 rear
    w = 0.095 + 0.105 * min(1.0, max(0.0, v)) ** 0.55
    u = x / w
    dome = max(0.0, 1 - u * u) ** 0.9
    z = 0.18 + 0.13 * dome * (0.75 + 0.25 * math.sin(math.pi * min(1, max(0, v)) * 0.9))
    z += 0.01 * max(0.0, 1 - abs(u) / 0.14)
    if v < 0.65:
        z -= 0.009 * math.exp(-((abs(u) - (0.22 + 0.45 * v)) / 0.07) ** 2)
    return z, w, u, v


def scutum_fn(u0, u1, drop, v0=0.0, v1=1.0):
    def fn(u, v):
        uu = u0 + (u1 - u0) * u
        vv = v0 + (v1 - v0) * v
        y = 0.42 - 0.38 * vv
        w = 0.095 + 0.105 * vv ** 0.55
        # rounded front and rear outline
        w *= 1 - 0.25 * (1 - G.smoothstep(0.0, 0.25, vv)) ** 2 - 0.12 * G.smoothstep(0.85, 1.0, vv)
        x = uu * w
        z, _, _, _ = scutum_h(x, y)
        z -= drop * (0.4 + 0.6 * G.smoothstep(0.3, 0.5, abs(uu))) + 0.03 * G.smoothstep(0.75, 1.0, abs(uu))
        if v0 > 0:     # the rear plate rises behind the front plate's lip
            z += 0.012 * G.smoothstep(0.44, 0.6, vv) - 0.0 
        return Vector((x, y, z)), {}
    return fn


SC_F = D.shell(G, "scutum_f", 92, 44, scutum_fn(-0.5, 0.5, 0.0, 0.0, 0.5), M_GLASS, body, thick=0.014, bevel=0.003)
SC_B = D.shell(G, "scutum_b", 92, 52, scutum_fn(-0.5, 0.5, 0.012, 0.44, 1.0), M_GLASS, body, thick=0.014, bevel=0.003)
SC_L = D.shell(G, "scutum_l", 52, 80, scutum_fn(-1.0, -0.42, 0.016), M_GLASS, body, thick=0.012, bevel=0.0028)
SC_R = D.shell(G, "scutum_r", 52, 80, scutum_fn(0.42, 1.0, 0.016), M_GLASS, body, thick=0.012, bevel=0.0028)


# capitulum (head): a bevelled glass block that juts forward under the shield
def head_fn(u, v):
    uu = 2 * u - 1
    y = 0.52 - 0.17 * v
    w = 0.072 + 0.022 * v
    x = uu * w
    z = 0.135 + 0.06 * max(0.0, 1 - uu * uu) ** 0.5 * (0.7 + 0.3 * v) - 0.012 * (1 - G.smoothstep(0.0, 0.2, v))
    z += 0.006 * max(0.0, 1 - abs(uu) / 0.2)
    return Vector((x, y, z)), {}


HEAD = D.shell(G, "head", 48, 32, head_fn, M_GLASS, body, thick=0.04, bevel=0.003)
for o in (SC_F, SC_B, SC_L, SC_R, HEAD):
    D.adaptive(o, 1.5)

EYES = []
for sx in (-1, 1):
    for k, (ex, ey) in enumerate(((0.065, 0.385), (0.105, 0.345))):
        z, _, _, _ = scutum_h(sx * ex, ey)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.016 - 0.003 * k, segments=14, ring_count=8, location=(sx * ex, ey, z - 0.004))
        e = bpy.context.active_object
        e.data.materials.append(M_EYE)
        e.parent = body
        G.CREATURE.append(e)

fangs, palps = [], []
for s in (-1, 1):
    fangs.append((s, G.obj("fang", G.sweep("f", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.02), M_FANG, body)))
    palps.append((s, G.obj("palp", G.sweep("p", [Vector((0, 0, 0)), Vector((0, 0.1, 0))], lambda t: 0.02), M_LEG, body)))
    D.adaptive(fangs[-1][1], 1.5)
    D.adaptive(palps[-1][1], 1.5)

SPARKS = []
for i in range(14):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.012, subdivisions=1, location=(0, 0, 0))
    o = bpy.context.active_object
    o.data.materials.append(M_SPARK)
    o.parent = root
    SPARKS.append({"o": o, "a": rng.uniform(0, 2 * math.pi), "r": rng.uniform(0.04, 0.24), "ph": rng.random(),
                   "sz": rng.uniform(0.6, 1.4), "y": rng.uniform(-0.3, 0.0)})
    G.CREATURE.append(o)

LEGS = []
HIPS = [(0.31, (0.40, 0.46)), (0.23, (0.49, 0.19)), (0.15, (0.49, -0.07)), (0.07, (0.42, -0.31))]
for s in (-1, 1):
    for i, (hy, (fx, fy)) in enumerate(HIPS):
        grp = (i % 2 == 0) == (s < 0)
        LEGS.append({"s": s, "i": i, "hip": Vector((s * 0.11, hy, BODY_Z - 0.05)), "rest": Vector((s * fx, fy, 0.0)),
                     "phase": 0.0 if grp else 0.5, "obj": None})


def ridged(t, a):
    """Leg cross-section: slightly taller than wide, six sharp-crested
    longitudinal ridges."""
    r = max(0.0, math.cos(3 * a)) ** 3 * 0.075 + max(0.0, -math.cos(3 * a)) ** 3 * 0.03
    return 0.93 + r + 0.05 * math.cos(a) ** 2


def leg_tex(lx, a, r=0.02):
    return {"lx": lx, "ly": math.cos(a) * r, "lz": math.sin(a) * r, "ridge": max(0.0, math.cos(3 * a)) ** 2}


def build_leg(L, foot, lift=0.0, curl=0.0):
    """Coxa, femur, patella+tibia, tarsus: separate tapered segments, a dark
    pinched gap at each joint, a knob after it, an ember band at the knee."""
    hip = body.matrix_basis @ L["hip"]
    d = foot - hip
    flat = Vector((d.x, d.y, 0))
    out = flat.normalized() if flat.length > 1e-4 else Vector((L["s"], 0, 0))
    reach = flat.length
    cox = hip + out * 0.05 + Vector((0, 0, 0.012))
    knee = hip + out * (0.46 * reach) + Vector((0, 0, 0.165 + lift - 0.05 * curl))
    ankle = hip + out * (0.86 * reach) + Vector((0, 0, 0.075 + 0.5 * lift - 0.02 * curl))
    if curl > 0:
        foot = hip.lerp(foot, 1 - 0.65 * curl) + Vector((0, 0, 0.12 * curl))
        ankle = hip.lerp(ankle, 1 - 0.4 * curl) + Vector((0, 0, 0.05 * curl))
        knee = hip.lerp(knee, 1 - 0.2 * curl) + Vector((0, 0, 0.03 * curl))
    pts = (G.bezier(hip, hip.lerp(cox, 0.5) + Vector((0, 0, 0.006)), cox, cox, 4)[:-1]
           + G.bezier(cox, cox.lerp(knee, 0.4) + Vector((0, 0, 0.03)), knee - out * 0.02, knee, 9)[:-1]
           + G.bezier(knee, knee + out * 0.06, ankle + Vector((0, 0, 0.03)), ankle, 9)[:-1]
           + G.bezier(ankle, ankle.lerp(foot, 0.4), foot + Vector((0, 0, 0.02)), foot, 8))
    lens = [0.0]
    for a, b in zip(pts, pts[1:]):
        lens.append(lens[-1] + (b - a).length)
    Ltot = lens[-1]

    def tat(p):
        best = min(range(len(pts)), key=lambda i: (pts[i] - p).length)
        return lens[best] / Ltot
    joints = (tat(cox), tat(knee), tat(ankle))

    def rad(t):
        r = 0.021 * (1 - 0.6 * t) + 0.004
        ks = (0.0,) + joints + (1.0,)
        for a_, b_ in zip(ks, ks[1:]):
            if a_ <= t <= b_ and b_ > a_:
                r *= 0.88 + 0.2 * max(0.0, math.sin(math.pi * (t - a_) / (b_ - a_))) ** 0.7
        for j in joints:
            dt = t - j
            r *= 1 - 0.45 * math.exp(-(dt / 0.012) ** 2)            # pinched gap
            r *= 1 + 0.18 * math.exp(-((dt - 0.03) / 0.018) ** 2)   # knob after the joint
        return r

    seedx = 3.7 * (L["i"] + 4 * (L["s"] > 0))

    def attr(t, a):
        jn = max(math.exp(-((t - j) / 0.01) ** 2) for j in joints)
        endz = max(G.smoothstep(0.035, 0.0, abs(t - j - 0.02)) for j in joints)
        band = 0.9 * G.smoothstep(0.02, 0.0, abs(t - joints[1] - 0.012))
        at = dict(leg_tex(t * Ltot + seedx, a))
        at.update({"jn": jn, "endz": endz, "band": band, "tip": G.smoothstep(0.92, 1.0, t)})
        return at

    me = G.sweep("leg", pts, rad, sides=30, section=ridged, attr_fn=attr, tip=0.025)
    # spines: short glass thorns along the femur and tibia, pointing out,
    # down and toward the foot
    parts = [me]
    rs = random.Random(int(seedx * 100))
    for (ta, tb, n) in ((joints[0] + 0.05, joints[1] - 0.04, 3), (joints[1] + 0.06, joints[2] - 0.03, 4)):
        for kk in range(n):
            tt = ta + (tb - ta) * (kk + 0.5 + rs.uniform(-0.25, 0.25)) / n
            i = min(range(len(pts)), key=lambda q: abs(lens[q] / Ltot - tt))
            T = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            side = (out * rs.uniform(0.3, 0.9) + Vector((0, 0, rs.choice((-0.5, 0.6))))).normalized()
            dvec = (side - T * side.dot(T)).normalized() * 0.75 + T * 0.55
            dvec.normalize()
            base = pts[i] + dvec * rad(tt) * 0.7
            ln = rs.uniform(0.018, 0.03)
            sp = G.sweep("spine", [base, base + dvec * ln * 0.5, base + dvec * ln], lambda u: 0.0042 * (1 - 0.8 * u), sides=6,
                         attr_fn=lambda u, aa: dict(leg_tex(tt * Ltot + seedx, aa, 0.004), jn=0.0, endz=0.0, band=0.0, tip=G.smoothstep(0.4, 1.0, u)),
                         tip=0.006)
            parts.append(sp)
    me = D.merge_meshes("leg", parts)
    me.materials.append(M_LEG)
    if L["obj"] is None:
        L["obj"] = G.obj("leg", me, None, root)
        D.adaptive(L["obj"], 1.5)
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
    """Chelicerae: flattened, serrated blades with white-hot tips; palps:
    three-segment clubs beside them."""
    for s, o in fangs:
        b0 = Vector((s * 0.03, 0.50, 0.15))
        tip = b0 + Vector((s * (0.02 + 0.05 * open_m), 0.1, -0.035))
        hook = tip + Vector((-s * (0.045 - 0.02 * open_m), 0.028, -0.02))
        pts = G.bezier(b0, b0 + Vector((s * 0.03, 0.05, 0.01)), tip, hook, 12)
        me = G.sweep("fang", pts, lambda tt: (0.021 * (1 - 0.75 * tt) + 0.003) * (1 + 0.15 * max(0.0, math.sin(tt * 40))),
                     sides=20, section=lambda tt, a: (1.0 - 0.45 * abs(math.sin(a))) * (1 + 0.08 * max(0.0, math.cos(4 * a)) ** 3),
                     attr_fn=lambda tt, a: dict(leg_tex(tt * 0.14 + 7 * s, a, 0.015), tip=G.smoothstep(0.5, 1.0, tt)), tip=0.012)
        replace(o, me, M_FANG)
    for s, o in palps:
        b0 = Vector((s * 0.07, 0.48, 0.16))
        sw = 0.015 * math.sin(2 * math.pi * t + s)
        pts = G.bezier(b0, b0 + Vector((s * 0.04, 0.04, 0.03)), b0 + Vector((s * 0.06 + sw, 0.08, 0.02)), b0 + Vector((s * 0.055 + sw, 0.11, -0.03)), 12)
        joints = (0.35, 0.68)
        me = G.sweep("palp", pts, lambda tt: (0.015 + 0.008 * G.smoothstep(0.6, 1.0, tt) * (1 - G.smoothstep(0.92, 1.0, tt)))
                     * (1 - 0.4 * max(math.exp(-((tt - j) / 0.03) ** 2) for j in joints)), sides=24, section=ridged,
                     attr_fn=lambda tt, a: dict(leg_tex(tt * 0.14 + 9 * s, a, 0.012),
                                                jn=max(math.exp(-((tt - j) / 0.025) ** 2) for j in joints),
                                                endz=max(G.smoothstep(0.08, 0.0, abs(tt - j - 0.05)) for j in joints),
                                                band=0.0, tip=0.0))
        replace(o, me, M_LEG)


def foot_at(L, t):
    ph = (t + L["phase"]) % 1.0
    duty = 0.55
    if ph < duty:
        return L["rest"] + Vector((0, STRIDE * (0.25 - ph / duty * 0.5), 0))
    u = (ph - duty) / (1 - duty)
    return L["rest"] + Vector((0, STRIDE * (-0.25 + G.smoothstep(0, 1, u) * 0.5), 0.1 * math.sin(math.pi * u)))


def place_sparks(t, k):
    for i, s in enumerate(SPARKS):
        life = (t * 1.0 + s["ph"]) % 1.0
        show = G.STATE["pass"] == "glow" and i < k
        s["o"].hide_render = not show
        if not show:
            continue
        a = s["a"] + life * 1.5
        p = AB_C + Vector((math.cos(a) * s["r"], s["y"] + math.sin(a) * s["r"] * 0.6, 0.12 + life * 0.55))
        s["o"].location = p
        sz = s["sz"] * (1 - life) ** 0.7
        s["o"].scale = (sz, sz, sz)


STATE_KNOBS = {
    # pass -> GLOW, HEAT, SEAMLO, sparks   (calm: dull, few cracks; mad: hot, many)
    "color": (0.15, 0.0, 0.85, 0),
    "glowcalm": (0.4, 0.0, 0.9, 0),
    "glow": (0.95, 0.3, 0.62, 10),
    "shadow": (0.0, 0.0, 1.0, 0),
}
CUR = {"pass": "color"}


def knobs(extra=1.0, heat_add=0.0):
    g, h, lo, k = STATE_KNOBS[CUR["pass"]]
    set_knob("GLOW", g * extra)
    set_knob("HEAT", min(1.0, h + heat_add))
    set_knob("SEAMLO", lo)
    return k


def pose(anim, f):
    root.rotation_euler = (0, 0, 0)
    body.rotation_euler = (0, 0, 0)
    body.location = (0, 0, 0)
    abd.scale = (1, 1, 1)
    if anim == "run":
        t = f / ANIMS["run"]
        body.location = (0, 0, 0.012 * math.cos(4 * math.pi * t))
        body.rotation_euler = (0.02 * math.sin(4 * math.pi * t), 0.035 * math.sin(2 * math.pi * t), 0)
        k = 1 + 0.03 * math.sin(2 * math.pi * t)
        abd.scale = (k, 1, k)
        flick = 1.0 + 0.18 * math.sin(2 * math.pi * t * 2 + 0.7) * (CUR["pass"] == "glow")
        n = knobs(flick)
        place_sparks(t, n)
        pose_mouth(0.15 + 0.1 * math.sin(4 * math.pi * t), t)
        bpy.context.view_layer.update()
        for L in LEGS:
            build_leg(L, foot_at(L, t))
    elif anim == "attack":
        t = (f + 0.5) / ANIMS["attack"]
        rear = G.smoothstep(0, 0.38, t) * (1 - G.smoothstep(0.38, 0.55, t))
        lunge = G.smoothstep(0.38, 0.55, t) * (1 - G.smoothstep(0.62, 1.0, t))
        body.location = (0, 0.13 * lunge - 0.05 * rear, 0.05 * rear - 0.02 * lunge)
        body.rotation_euler = (-0.32 * rear + 0.14 * lunge, 0, 0)
        k = 1 + 0.08 * rear + 0.12 * lunge
        abd.scale = (k, k, k)
        flare = math.exp(-((t - 0.5) / 0.16) ** 2)
        n = knobs(1.0 + 1.1 * flare, 0.35 * flare)
        place_sparks(t * 2, int(n * (0.6 + 0.4 * flare)) if n else 0)
        pose_mouth(min(1.0, rear * 1.3 + 0.2) * (1 - G.smoothstep(0.5, 0.6, t)) + 0.1, t)
        bpy.context.view_layer.update()
        for L in LEGS:
            ft = L["rest"].copy()
            lift = 0.0
            if L["i"] == 0:
                ft = ft + Vector((0, 0.08 * lunge, 0.06 * rear))
                lift = 0.08 * rear
            build_leg(L, ft, lift)
    else:   # death: legs fold under, the body sinks, the abdomen ruptures and cools
        t = f / (ANIMS["death"] - 1)
        sink = G.smoothstep(0.0, 0.6, t)
        body.location = (0, 0, -0.09 * sink)
        body.rotation_euler = (0.1 * sink, -0.2 * sink, 0)
        abd.scale = (1 + 0.1 * math.exp(-((t - 0.15) / 0.12) ** 2) - 0.1 * sink, 1.0 - 0.05 * sink, 1.0 - 0.35 * sink)
        burst = math.exp(-((t - 0.2) / 0.16) ** 2)
        cool = 1 - G.smoothstep(0.15, 1.0, t)
        knobs(cool * (1 + 1.4 * burst) + 0.02, 0.5 * burst)
        place_sparks(t, int(8 * burst) if CUR["pass"] == "glow" else 0)
        pose_mouth(0.8 * sink, 0.3)
        bpy.context.view_layer.update()
        for L in LEGS:
            build_leg(L, L["rest"].copy(), 0.0, curl=sink)
    bpy.context.view_layer.update()


root.scale = (SCALE, SCALE, SCALE)
W_T = 3.3
G.camera(W_T, W_T, 0.3, FPX * SS)
with open(os.path.join(OUT, "canvas.txt"), "w") as fh:
    fh.write("%g %g %g %d %g\n" % (W_T, W_T, 0.3, FPX * SS, 0.0))
json.dump(ANIMS, open(os.path.join(OUT, "anims.json"), "w"))
json.dump({"stride": STRIDE * SCALE, "scale": SCALE}, open(os.path.join(OUT, "meta.json"), "w"))


def set_pass(ps):
    CUR["pass"] = ps
    kind = "glow" if ps.startswith("glow") else ps
    G.set_pass(kind)
    D.apply_pass_lights(kind)


def render(ps, anim, d, f):
    pose(anim, f)
    root.rotation_euler = (0, 0, -2 * math.pi * d / N_DIR)
    bpy.context.view_layer.update()
    G.render_to(os.path.join(OUT, "%s-%s_%02d_%02d.png" % (ps, anim, d, f)))


def plain_names():
    """Readable object and material names for the review file."""
    ren = {"glass": "Obsidian glass (plates)", "glass_under": "Obsidian glass (under thorax)", "crust": "Lava crust (abdomen plates)",
           "core": "Magma core", "leg": "Leg glass", "fang": "Chelicera glass", "eye": "Eye", "spark": "Ember spark"}
    for m in bpy.data.materials:
        if m.name in ren:
            m.name = ren[m.name]
    names = {"core": "Abdomen core", "thorax": "Thorax body", "scutum_f": "Thorax plate front", "scutum_b": "Thorax plate rear",
             "scutum_l": "Thorax plate left", "scutum_r": "Thorax plate right", "head": "Head (capitulum)", "root": "Cinder Mite",
             "body": "Body", "abd": "Abdomen"}
    for o in list(bpy.data.objects):
        n = o.name.split(".")[0]
        if n in names:
            o.name = names[n]
        elif n.startswith("terg"):
            o.name = "Abdomen plate %d" % (int(n[4:]) + 1)
    for i, L in enumerate(LEGS):
        L["obj"].name = "Leg %s%d" % ("L" if L["s"] < 0 else "R", L["i"] + 1)
    for s_, o in fangs:
        o.name = "Chelicera " + ("L" if s_ < 0 else "R")
    for s_, o in palps:
        o.name = "Palp " + ("L" if s_ < 0 else "R")
    for o in bpy.data.objects:
        if o.name.startswith("Sphere"):
            o.name = "Eye"
        if o.name.startswith("Icosphere"):
            o.name = "Ember spark"


def review(out_blend, out_dir):
    """Calm mite and a mad copy beside it on a basalt ground, a Factorio
    camera (45 deg orthographic, as vanilla) and an orbit camera; packed
    .blend plus review renders."""
    set_pass("color")
    pose("run", 0)
    for sp in SPARKS:
        sp["o"].hide_render = True
    CALM = {"GLOW": 0.45, "HEAT": 0.0, "SEAMLO": 0.88}
    MAD = {"GLOW": 1.35, "HEAT": 0.3, "SEAMLO": 0.62}
    for k, v_ in CALM.items():
        set_knob(k, v_)
    plain_names()
    # the mad twin: copy the hierarchy, its meshes and its materials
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
    root.location = (-1.25, 0, 0)
    mad_root.location = (1.25, 0, 0)
    root.rotation_euler = mad_root.rotation_euler = (0, 0, -2 * math.pi * 10 / N_DIR)
    for sp in SPARKS[:10]:
        c = copies.get(sp["o"])
        if c:
            c.hide_render = False
            c.hide_viewport = False
    bpy.context.view_layer.update()
    # ground: visible basalt, not a shadow catcher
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
    # cameras
    cam = sc.camera
    cam.name = "Factorio camera (45 deg orthographic, as vanilla)"
    cam.data.ortho_scale = 5.2
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    cam.location = up * (0.55 / G.SQ2) - fwd * 80
    oc = bpy.data.cameras.new("Orbit camera")
    oc.lens = 70
    oo = bpy.data.objects.new("Orbit camera (three-quarter close-up)", oc)
    sc.collection.objects.link(oo)
    target = Vector((-1.25, -0.05, 0.3))
    oo.location = target + Vector((-2.4, -3.0, 2.2))
    oo.rotation_euler = (target - oo.location).to_track_quat("-Z", "Y").to_euler()
    sc.cycles.samples = 384
    # renders for the review sheet
    G.render_to(os.path.join(out_dir, "_review_factorio.png"))
    sc.camera = oo
    sc.render.resolution_x, sc.render.resolution_y = 1200, 1000
    G.render_to(os.path.join(out_dir, "_review_orbit.png"))
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.cycles.samples = 48          # quick F12 in the review file
    sc.cycles.preview_samples = 64
    sc.cycles.use_denoising = True
    sc.cycles.use_preview_denoising = True
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces[0]
                sp.shading.type = "MATERIAL"   # persists in the file; Rendered does not
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.region_3d.view_perspective = "CAMERA"
    txt = bpy.data.texts.new("HOW TO VIEW")
    txt.write("Cinder Mite HD review (palette %s)\n\n"
              "The file opens in Material Preview through the Factorio camera.\n"
              "Material Preview (EEVEE) shows colours but NOT the real relief.\n"
              "To see the true displacement and texture: hover the 3D view, press Z and choose Rendered,\n"
              "or press F12 for a full render (Cycles).\n\n"
              "Left: calm. Right: mad. Cameras: 'Factorio camera' (game view, 45 deg orthographic)\n"
              "and 'Orbit camera (three-quarter close-up)' (Numpad 0 / set active camera).\n" % PAL_NAME)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)


if JOB == "review":
    review(argv[3], OUT)
elif JOB == "look":
    dirs = [int(x) for x in (argv[3] if len(argv) > 3 else "2,6").split(",")]
    for ps in ("color", "shadow", "glow", "glowcalm"):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else 48
        for d in dirs:
            render(ps, "run", d, 0)
elif JOB == "preview":
    for ps in ("color", "glow", "glowcalm", "shadow"):
        set_pass(ps)
        sc.cycles.samples = SAMPLES if ps == "color" else max(16, SAMPLES // 4)
        for d in (0, 2, 5, 10):
            render(ps, "run", d, 0)
        render(ps, "attack", 2, 2)
        render(ps, "death", 2, 4)
else:
    # production: <anim> [passes] ; colour at 3x its 128 px/tile sheet, glow
    # and shadow at ~2x their 64 px/tile sheets (own canvas-<pass>.txt)
    anim = JOB
    passes = (argv[3].split(",") if len(argv) > 3 else
              ["color", "glow", "shadow"] + (["glowcalm"] if anim == "run" else []))
    for ps in passes:
        set_pass(ps)
        pct = 100 if ps == "color" else 34
        sc.render.resolution_percentage = pct
        if ps != "color":
            with open(os.path.join(OUT, "canvas-%s.txt" % ps), "w") as fh:
                fh.write("%g %g %g %d %g\n" % (W_T, W_T, 0.3, round(FPX * SS * pct / 100), 0.0))
        sc.cycles.samples = SAMPLES if ps == "color" else max(32, SAMPLES // 4)
        for d in range(N_DIR):
            for f in range(ANIMS[anim]):
                render(ps, anim, d, f)
            print("DIR", ps, anim, d, flush=True)
        print("PASS", ps, anim, flush=True)
print("ALL_DONE")
