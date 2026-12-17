# Magma Wyrm v3: a split-backed basalt wyrm for Diggy's Vulcanus region.
#
#   blender -b -P wyrm.py -- <out_dir> <dirs> <samples> [part ...]
#
# Parts: head body_a body_b tail (default: all). Env WYRM_DIRSET="0,8,16"
# renders only those direction indices (preview rounds); WYRM_NOGLOW=1 and
# WYRM_NOSHADOW=1 skip those passes.
#
# Design sheet: /data/src/mts-promo-media/diggy-space-age-v2/wyrm/v3/design.md
#
# Every part is built in a fresh scene: 1 Blender unit = 1 tile, ground at
# z=0, the segment centre at the origin, facing +Y (north, Factorio
# orientation 0). Direction d of <dirs> turns the model clockwise (seen from
# above) by d/dirs of a turn; the sun stays put (top-left, shadows fall east
# like vanilla). Orthographic camera tilted 45 deg; the raw PNGs are squashed
# by cos 45 and wyrm_post.py stretches them back (ground square, heights 1:1).
#
# Three passes per part, all with the same frame geometry:
#   c_####.png  colour (lit, moderate emission baked in)
#   g_####.png  glow: emission only, everything else black (occluding); the
#               post step blooms it into an additive sprite the script tints
#               (dull red breathing when calm, yellow-white when hunting)
#   s_####.png  shadow only (shadow catcher), one pose
# frame = pose*dirs + d + 1 (pose = mandible pose for the head).
#
# Modelling: plates are UV-mapped param surfaces (u front->back, v split->
# outer rim) with authored outline bites, solidified, bevelled, subdivided
# and displaced; organic masses (skull, flesh, tail club, mandibles) are
# unions of shapes voxel-remeshed into one mesh and smoothed, so no
# primitive seam shows. Materials read the UVs as masks (hot rear lips, a
# sulphur-crusted split, ash on top faces).
import bpy, bmesh, math, sys, os, json, random
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/wyrm"
DIRS = int(argv[1]) if len(argv) > 1 else 64
SAMPLES = int(argv[2]) if len(argv) > 2 else 128
ONLY = set(argv[3:])
DIRSET = [int(x) for x in os.environ.get("WYRM_DIRSET", "").split(",") if x != ""] or list(range(DIRS))
NOGLOW = os.environ.get("WYRM_NOGLOW") == "1"
NOSHADOW = os.environ.get("WYRM_NOSHADOW") == "1"
os.makedirs(OUT, exist_ok=True)
PX = 128          # raw colour pixels per tile (final: 64, hr scale 0.5)
SPX = 48          # raw shadow pixels per tile (final: 32, scale 1)
T = math.radians(45)
SHEEN = os.environ.get("WYRM_SHEEN", "1") == "1"   # round 6: rainbow obsidian + heat-tint thin film
MANDIBLE_POSES = [-6, 28]  # degrees open: closed, wide (bite)
HEAD_SHIFT = -0.6         # head model moved back so its rotation circle (mandibles to horns) is small

# ── scene ──────────────────────────────────────────────────────────────────

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices: d.use = d.type == kind
                sc.cycles.device = "GPU"
                break
        except Exception:
            pass
    sc.cycles.samples = SAMPLES
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = True
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    world = bpy.data.worlds.new("w"); sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    # cool ash-grey sky: the ambient that lifts the tops like vanilla
    bg.inputs[0].default_value = (0.50, 0.50, 0.53, 1); bg.inputs[1].default_value = 0.36
    if SHEEN:
        # a graded sky (dark ground, bright zenith) gives the glassy shells a
        # horizon line to reflect: they read shiny at sprite size
        wn = world.node_tree.nodes; wl = world.node_tree.links
        tc = wn.new("ShaderNodeTexCoord"); sep = wn.new("ShaderNodeSeparateXYZ")
        wl.new(tc.outputs["Generated"], sep.inputs[0])
        ramp = wn.new("ShaderNodeValToRGB"); cr = ramp.color_ramp
        cr.elements[0].position = 0.48; cr.elements[0].color = (0.1, 0.085, 0.08, 1)
        cr.elements[1].position = 0.8; cr.elements[1].color = (0.85, 0.86, 0.92, 1)
        mz = wn.new("ShaderNodeMath"); mz.operation = "MULTIPLY_ADD"
        mz.inputs[1].default_value = 0.5; mz.inputs[2].default_value = 0.5
        wl.new(sep.outputs["Z"], mz.inputs[0])
        wl.new(mz.outputs[0], ramp.inputs["Fac"]); wl.new(ramp.outputs["Color"], bg.inputs[0])
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 4.2; sun.angle = math.radians(6)
    sun.color = (1.0, 0.96, 0.9)
    so = bpy.data.objects.new("sun", sun); sc.collection.objects.link(so)
    # Light travels east, a touch south, and down: shadows fall to the right.
    d = Vector((0.74, -0.10, -0.66)).normalized()
    so.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
    # warm lava bounce: light travelling slightly upward from the south
    # (toward the camera's side), lights flanks and plate undersides
    fill = bpy.data.lights.new("fill", "SUN"); fill.energy = 0.9; fill.color = (1.0, 0.38, 0.12); fill.angle = math.radians(30)
    fo = bpy.data.objects.new("fill", fill); sc.collection.objects.link(fo)
    fd = Vector((-0.2, 0.75, 0.35)).normalized()
    fo.rotation_euler = (-fd).to_track_quat("Z", "Y").to_euler()
    me = bpy.data.meshes.new("ground"); bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30); bm.to_mesh(me); bm.free()
    ground = bpy.data.objects.new("ground", me); sc.collection.objects.link(ground)
    root = bpy.data.objects.new("root", None); sc.collection.objects.link(root)
    return sc, root, ground

def link(o, m=None, parent=None):
    bpy.context.scene.collection.objects.link(o)
    if m is not None: o.data.materials.append(m)
    if parent is not None: o.parent = parent
    return o

def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
    return o

def subsurf(o, lv=1):
    m = o.modifiers.new("ss", "SUBSURF"); m.levels = lv; m.render_levels = lv
    return o

_tex_n = [0]
def displace(o, scale=0.35, strength=0.05, kind="CLOUDS", depth=2, mid=0.5):
    _tex_n[0] += 1
    tex = bpy.data.textures.new("dt%d" % _tex_n[0], kind)
    tex.noise_scale = scale
    if kind == "CLOUDS":
        tex.noise_basis = "IMPROVED_PERLIN"; tex.noise_depth = depth
    elif kind == "VORONOI":
        tex.distance_metric = "DISTANCE"; tex.color_mode = "INTENSITY"
    m = o.modifiers.new("d", "DISPLACE"); m.texture = tex; m.strength = strength; m.mid_level = mid
    m.texture_coords = "GLOBAL"
    return o

def bake(o):
    """Apply all modifiers (so later steps, e.g. remesh, see the result)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    return o

# ── materials ──────────────────────────────────────────────────────────────

def _nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes, nt.links, nt.nodes.get("Principled BSDF"), nt.nodes.get("Material Output")

def _coords(nt, seed, scale=1.0, kind="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    r = random.Random(seed)
    mp.inputs["Location"].default_value = (r.uniform(-50, 50), r.uniform(-50, 50), r.uniform(-50, 50))
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs[kind], mp.inputs["Vector"])
    return mp.outputs["Vector"]

def _ramp(nt, stops, interp="LINEAR"):
    r = nt.nodes.new("ShaderNodeValToRGB"); cr = r.color_ramp; cr.interpolation = interp
    while len(cr.elements) < len(stops): cr.elements.new(0.5)
    for el, (pos, col) in zip(cr.elements, stops):
        el.position = pos; el.color = (*col, 1) if len(col) == 3 else col
    return r

def _mix(nt, a, b, fac, blend="MIX"):
    n = nt.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = blend
    L = nt.links
    if isinstance(fac, (int, float)): n.inputs[0].default_value = fac
    else: L.new(fac, n.inputs[0])
    for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, tuple): sock.default_value = (*v, 1) if len(v) == 3 else v
        else: L.new(v, sock)
    return n.outputs[2]

def _math(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
    for sock, v in ((n.inputs[0], a), (n.inputs[1], b)):
        if v is None: continue
        if isinstance(v, (int, float)): sock.default_value = v
        else: nt.links.new(v, sock)
    return n.outputs[0]

def _maprange(nt, v, a, b, c=0.0, d=1.0):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.inputs["From Min"].default_value = a; n.inputs["From Max"].default_value = b
    n.inputs["To Min"].default_value = c; n.inputs["To Max"].default_value = d
    nt.links.new(v, n.inputs["Value"])
    return n.outputs["Result"]

def _noise(nt, vec, scale, detail=4.0, rough=0.55, distortion=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough; n.inputs["Distortion"].default_value = distortion
    nt.links.new(vec, n.inputs["Vector"])
    return n

def _voronoi(nt, vec, scale, feature="F1"):
    n = nt.nodes.new("ShaderNodeTexVoronoi"); n.feature = feature
    n.inputs["Scale"].default_value = scale
    nt.links.new(vec, n.inputs["Vector"])
    return n

def _uv(nt):
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(uv.outputs["UV"], sep.inputs[0])
    return sep.outputs["X"], sep.outputs["Y"]

def _up(nt):
    """World-space normal z (1 facing up, -1 facing down)."""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    return sep.outputs["Z"], geo

def _warp(nt, vec, scale, amount):
    """Domain-warp a vector with noise (cracks and strata that wander)."""
    n = _noise(nt, vec, scale, 3.0)
    s = nt.nodes.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs["Scale"].default_value = amount
    nt.links.new(n.outputs["Color"], s.inputs[0])
    a = nt.nodes.new("ShaderNodeVectorMath"); a.operation = "ADD"
    nt.links.new(vec, a.inputs[0]); nt.links.new(s.outputs[0], a.inputs[1])
    return a.outputs[0]

EMBER = (1.0, 0.26, 0.035)
HOT = (1.0, 0.62, 0.16)
# Round 7b: neutral seams. The hue of every seam, vein, eye and molten part
# comes from the mood tint on the glow layer (calm amber, hunting crimson),
# not from the sprite: the colour pass renders them as a dimmer neutral hot
# core (white-yellow centre over warm grey), the glow pass as neutral white.
# WYRM_NEUTRAL=0 restores the orange-baked seams of rounds 5-7.
NEUTRAL = os.environ.get("WYRM_NEUTRAL", "1") == "1"
E = 0.1 if NEUTRAL else 1.0           # colour-pass emission scale: a dim neutral core
GLOW_SCALE = 0.55 / E                 # glow pass: as bright as round 6 (now neutral white)
def hot_stops(stops):
    """Emission colour stops: the original ember ramp, or a neutral one with
    the same positions (dim warm grey -> cream -> white core)."""
    if not NEUTRAL: return stops
    n = len(stops)
    out = []
    for k, (pos, col) in enumerate(stops):
        t = k / max(1, n - 1)
        v = 0.35 + 0.65 * t
        out.append((pos, (v, v * (0.9 + 0.08 * t), v * (0.78 + 0.18 * t))))
    return out
CRUST_HOT = (0.09, 0.075, 0.07) if NEUTRAL else (0.3, 0.05, 0.005)
ASH = (0.34, 0.325, 0.31)
SULPHUR = (0.66, 0.5, 0.07)

def scute(name, seed, heat=1.0, ash=0.8, sulphur=1.0, split=True, scale=1.0, uv=True, base_dark=1.0):
    """Armour plate: obsidian-basalt slab, ash on the faces that look up,
    grain streaks along the plate, a few deep cracks, chipped light edges,
    grime in crevices, sulphur crust along the split, and magma glowing out
    of the cracks near the hot edges (rear lip, the split, the underside)."""
    m, nt, N, L, p, out = _nodes(name)
    P = _coords(nt, seed, 1.6 * scale)
    up, geo = _up(nt)
    if uv:
        u, v = _uv(nt)
    else:
        u = v = None
    # base basalt, cool dark grey with warm-brown patches
    n1 = _noise(nt, P, 2.2, 6, 0.6)
    k = base_dark
    col = _ramp(nt, [(0.25, (0.022 * k, 0.021 * k, 0.022 * k)), (0.55, (0.05 * k, 0.046 * k, 0.045 * k)),
                     (0.8, (0.075 * k, 0.058 * k, 0.047 * k))])
    L.new(n1.outputs["Fac"], col.inputs["Fac"])
    c = col.outputs["Color"]
    # grain streaks: wave bands, running along the plate (v bands) when UV'd
    wave = N.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"
    wave.inputs["Scale"].default_value = 9.0; wave.inputs["Distortion"].default_value = 7.0
    wave.inputs["Detail"].default_value = 3.0; wave.inputs["Detail Scale"].default_value = 1.5
    if uv:
        wave.bands_direction = "Y"
        cv = N.new("ShaderNodeCombineXYZ")
        L.new(_math(nt, "MULTIPLY", u, 0.35), cv.inputs[0]); L.new(v, cv.inputs[1])
        L.new(_warp(nt, cv.outputs[0], 3.0, 0.08), wave.inputs["Vector"])
    else:
        wave.bands_direction = "Z"
        L.new(P, wave.inputs["Vector"])
    streak = _maprange(nt, wave.outputs["Fac"], 0.15, 0.55)  # 0 in the grooves
    c = _mix(nt, _mix(nt, c, (0.012, 0.011, 0.011), 0.65), c, streak)
    # ash on top faces, broken up
    an = _noise(nt, P, 5.0, 6, 0.65)
    amask = _math(nt, "MULTIPLY", _maprange(nt, up, 0.25, 0.95), _maprange(nt, an.outputs["Fac"], 0.38, 0.62), clamp=True)
    amask = _math(nt, "MULTIPLY", amask, _math(nt, "ADD", _math(nt, "MULTIPLY", streak, 0.5), 0.5), clamp=True)
    c = _mix(nt, c, ASH, _math(nt, "MULTIPLY", amask, ash, clamp=True))
    # glassy obsidian chips: near black, low roughness
    on = _noise(nt, P, 3.4, 4)
    obs = _maprange(nt, on.outputs["Fac"], 0.62, 0.66)
    c = _mix(nt, c, (0.012, 0.011, 0.014), _math(nt, "MULTIPLY", obs, 0.85))
    # worn light edges
    wear = _maprange(nt, geo.outputs["Pointiness"], 0.53, 0.62)
    wn = _noise(nt, P, 14, 3)
    wear = _math(nt, "MULTIPLY", wear, _maprange(nt, wn.outputs["Fac"], 0.35, 0.6), clamp=True)
    c = _mix(nt, c, (0.25, 0.235, 0.22), wear)
    # deep cracks (domain-warped voronoi edges)
    wv = _warp(nt, P, 0.9, 0.55)
    vor = _voronoi(nt, wv, 1.15, "DISTANCE_TO_EDGE")
    # only some cell edges crack through: break the network up
    cbreak = _maprange(nt, _noise(nt, P, 1.8, 2).outputs["Fac"], 0.45, 0.55)
    crack = _math(nt, "MULTIPLY", _maprange(nt, vor.outputs["Distance"], 0.0, 0.028, 1.0, 0.0), cbreak, clamp=True)
    vor2 = _voronoi(nt, _warp(nt, P, 2.5, 0.3), 3.2, "DISTANCE_TO_EDGE")
    crack2 = _math(nt, "MULTIPLY", _maprange(nt, vor2.outputs["Distance"], 0.0, 0.014, 0.45, 0.0),
                   _maprange(nt, _noise(nt, P, 3.0, 2).outputs["Fac"], 0.5, 0.6), clamp=True)
    cr = _math(nt, "MAXIMUM", crack, crack2)
    c = _mix(nt, c, (0.008, 0.006, 0.006), cr)
    # crevice grime
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.18
    c = _mix(nt, c, (0.0, 0.0, 0.0), _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, ao.outputs["AO"], clamp=True), 0.8))
    # heat mask: rear lip, split edge, underside
    down = _maprange(nt, up, 0.1, -0.6)
    hm = down
    if uv:
        rear = _maprange(nt, u, 0.72, 1.0)
        hm = _math(nt, "MAXIMUM", hm, rear)
        if split:
            hm = _math(nt, "MAXIMUM", hm, _maprange(nt, v, 0.16, 0.0))
    hn = _noise(nt, P, 1.4, 2)
    hm = _math(nt, "MULTIPLY", hm, _maprange(nt, hn.outputs["Fac"], 0.35, 0.6), clamp=True)
    # sulphur crust along the split and in crevices near it
    if sulphur > 0 and uv and split:
        sn = _noise(nt, P, 7.0, 5, 0.7)
        smask = _math(nt, "MULTIPLY", _maprange(nt, v, 0.2, 0.04), _maprange(nt, sn.outputs["Fac"], 0.42, 0.55), clamp=True)
        smask = _math(nt, "MULTIPLY", smask, _maprange(nt, up, -0.2, 0.4), clamp=True)
        sv = _voronoi(nt, P, 38)
        sc_ = _mix(nt, (0.36, 0.25, 0.03), SULPHUR, _maprange(nt, sv.outputs["Distance"], 0.0, 0.5))
        c = _mix(nt, c, sc_, _math(nt, "MULTIPLY", smask, sulphur, clamp=True))
    else:
        smask = None
    # underside: warm reflected lava tint
    c = _mix(nt, c, (0.11, 0.035, 0.015), _math(nt, "MULTIPLY", down, 0.55))
    L.new(c, p.inputs["Base Color"])
    # emission: magma in the cracks where hot
    hotcrack = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _maprange(nt, vor.outputs["Distance"], 0.0, 0.02, 1.0, 0.0), cbreak),
                     _math(nt, "MULTIPLY", hm, heat), clamp=True)
    ecol = _ramp(nt, [(0.0, (0.55, 0.06, 0.0)), (0.6, EMBER), (1.0, HOT)])
    L.new(hotcrack, ecol.inputs["Fac"])
    L.new(ecol.outputs["Color"], p.inputs["Emission Color"])
    L.new(_math(nt, "MULTIPLY", hotcrack, 3.2), p.inputs["Emission Strength"])
    # roughness
    rr = _maprange(nt, n1.outputs["Fac"], 0.3, 0.8, 0.68, 0.9)
    rmix = N.new("ShaderNodeMix"); rmix.data_type = "FLOAT"
    L.new(obs, rmix.inputs[0]); L.new(rr, rmix.inputs[2]); rmix.inputs[3].default_value = 0.2
    L.new(rmix.outputs[0], p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = 0.45
    # bump: grooves, cracks, fine grain, sulphur grit
    fine = _noise(nt, P, 40, 5)
    h = _math(nt, "ADD", _math(nt, "MULTIPLY", streak, 0.35), _math(nt, "MULTIPLY", cr, -1.0))
    h = _math(nt, "ADD", h, _math(nt, "MULTIPLY", fine.outputs["Fac"], 0.25))
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 0.55; b.inputs["Distance"].default_value = 0.03
    L.new(h, b.inputs["Height"]); L.new(b.outputs["Normal"], p.inputs["Normal"])
    return m

def flesh(name, seed, glow=1.0, scale=1.0, crust=0.5):
    """Molten flesh under the armour: dark leathery crust streaked with
    branching glowing veins (distorted marble bands), brighter in folds."""
    m, nt, N, L, p, out = _nodes(name)
    P = _coords(nt, seed, 1.5 * scale)
    wave = N.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 2.2; wave.inputs["Distortion"].default_value = 9.0
    wave.inputs["Detail"].default_value = 4.0; wave.inputs["Detail Roughness"].default_value = 0.6
    L.new(P, wave.inputs["Vector"])
    vein = _maprange(nt, wave.outputs["Fac"], 0.0, 0.08, 1.0, 0.0)
    wave2 = N.new("ShaderNodeTexWave"); wave2.wave_type = "BANDS"; wave2.bands_direction = "X"
    wave2.inputs["Scale"].default_value = 3.5; wave2.inputs["Distortion"].default_value = 12.0
    wave2.inputs["Detail"].default_value = 3.0
    L.new(P, wave2.inputs["Vector"])
    vein = _math(nt, "MAXIMUM", vein, _maprange(nt, wave2.outputs["Fac"], 0.0, 0.05, 0.7, 0.0))
    keep = _maprange(nt, _noise(nt, P, 1.7, 2).outputs["Fac"], 0.42 - 0.15 * crust, 0.55 - 0.15 * crust)
    n = _noise(nt, P, 4.0, 6, 0.6, 0.6)
    cr = _ramp(nt, [(0.3, (0.035, 0.018, 0.014)), (0.7, (0.08, 0.04, 0.026))])
    L.new(n.outputs["Fac"], cr.inputs["Fac"])
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.25
    deep = _math(nt, "SUBTRACT", 1.0, ao.outputs["AO"], clamp=True)
    hot = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", vein, keep), _maprange(nt, deep, 0.25, 0.7, 0.0, 0.8), clamp=True)
    c = _mix(nt, cr.outputs["Color"], CRUST_HOT, hot)
    L.new(c, p.inputs["Base Color"])
    ecol = _ramp(nt, hot_stops([(0.0, (0.5, 0.05, 0.0)), (0.55, EMBER), (1.0, HOT)]))
    L.new(hot, ecol.inputs["Fac"])
    L.new(ecol.outputs["Color"], p.inputs["Emission Color"])
    L.new(_math(nt, "MULTIPLY", hot, 2.0 * glow * E), p.inputs["Emission Strength"])
    p.inputs["Roughness"].default_value = 0.55
    p.inputs["Coat Weight"].default_value = 0.15
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 0.5; b.inputs["Distance"].default_value = 0.03
    L.new(_math(nt, "MULTIPLY", vein, -1.0), b.inputs["Height"]); L.new(b.outputs["Normal"], p.inputs["Normal"])
    return m

def magma_ribbon(name, seed, strength=3.0):
    """The molten line in the split: churning, yellow at the core."""
    m, nt, N, L, p, out = _nodes(name)
    P = _coords(nt, seed, 3.0)
    n = _noise(nt, P, 4.0, 8, 0.6, 1.2)
    col = _ramp(nt, hot_stops([(0.3, (0.6, 0.06, 0.0)), (0.55, EMBER), (0.8, HOT), (1.0, (1.0, 0.85, 0.45))]))
    L.new(n.outputs["Fac"], col.inputs["Fac"])
    em = N.new("ShaderNodeEmission"); L.new(col.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength * E
    L.new(em.outputs[0], out.inputs["Surface"])
    return m

def obsidian(name, seed, tip=None, tip_r=0.35, tip_strength=3.0, tint=(0.014, 0.012, 0.016), ash=0.25):
    """Volcanic glass: near black, glossy, conchoidal ripples; a hot tip
    (object-space point `tip`, glow fading over `tip_r` tiles)."""
    m, nt, N, L, p, out = _nodes(name)
    P = _coords(nt, seed)
    wave = N.new("ShaderNodeTexWave"); wave.wave_type = "RINGS"; wave.inputs["Scale"].default_value = 4
    wave.inputs["Distortion"].default_value = 6; wave.inputs["Detail"].default_value = 3
    L.new(P, wave.inputs["Vector"])
    c = _mix(nt, tint, (0.05, 0.045, 0.05), _maprange(nt, wave.outputs["Fac"], 0.3, 1.0, 0.0, 0.6))
    up, geo = _up(nt)
    an = _noise(nt, P, 6, 4)
    c = _mix(nt, c, ASH, _math(nt, "MULTIPLY", _maprange(nt, up, 0.5, 1.0), _maprange(nt, an.outputs["Fac"], 0.45, 0.7, 0.0, ash), clamp=True))
    rn = _noise(nt, P, 12, 2)
    L.new(_maprange(nt, rn.outputs["Fac"], 0.3, 0.7, 0.3, 0.55), p.inputs["Roughness"])
    p.inputs["Coat Weight"].default_value = 0.12; p.inputs["Coat Roughness"].default_value = 0.25
    p.inputs["Specular IOR Level"].default_value = 0.6
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 0.2
    L.new(wave.outputs["Fac"], b.inputs["Height"]); L.new(b.outputs["Normal"], p.inputs["Normal"])
    if tip is not None:
        tc = N.new("ShaderNodeTexCoord")
        dist = N.new("ShaderNodeVectorMath"); dist.operation = "DISTANCE"
        L.new(tc.outputs["Object"], dist.inputs[0]); dist.inputs[1].default_value = tip
        h = _math(nt, "POWER", _maprange(nt, dist.outputs["Value"], tip_r, 0.0), 1.5)
        g = _ramp(nt, [(0.0, (0.0, 0.0, 0.0))] + hot_stops([(0.4, (0.7, 0.07, 0.0)), (1.0, HOT)]))
        L.new(h, g.inputs["Fac"])
        L.new(g.outputs["Color"], p.inputs["Emission Color"])
        L.new(_math(nt, "MULTIPLY", h, tip_strength * E), p.inputs["Emission Strength"])
        c = _mix(nt, c, CRUST_HOT, h)
    L.new(c, p.inputs["Base Color"])
    if SHEEN:
        rough = p.inputs["Roughness"].links[0].from_socket
        glassm = _math(nt, "SUBTRACT", 1.0, h, clamp=True) if tip is not None else 1.0
        # the ridges (pointy) temper like hot steel, the rest is rainbow glass
        geo2 = N.new("ShaderNodeNewGeometry")
        edge = _math(nt, "MULTIPLY", _maprange(nt, geo2.outputs["Pointiness"], 0.54, 0.64), 0.8)
        if tip is not None:
            edge = _math(nt, "MULTIPLY", edge, glassm, clamp=True)
        sheen(nt, p, c, rough, glassm, edge, seed)
    return m

def ivory(name, seed):
    """Teeth: pale sulphur-ivory, darker and warmer at the root."""
    m, nt, N, L, p, out = _nodes(name)
    P = _coords(nt, seed, 4)
    n = _noise(nt, P, 8, 4)
    c = _mix(nt, (0.62, 0.55, 0.36), (0.8, 0.74, 0.55), n.outputs["Fac"])
    up, geo = _up(nt)
    c = _mix(nt, c, (0.25, 0.12, 0.05), _maprange(nt, up, -0.1, -0.8, 0.0, 0.7))
    L.new(c, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.45
    p.inputs["Coat Weight"].default_value = 0.2
    return m

def sulphur(name, seed):
    m, nt, N, L, p, out = _nodes(name)
    P = _coords(nt, seed, 3)
    v = _voronoi(nt, P, 30)
    n = _noise(nt, P, 6, 5)
    c = _mix(nt, (0.3, 0.22, 0.03), (0.62, 0.5, 0.12), _maprange(nt, v.outputs["Distance"], 0.0, 0.6))
    c = _mix(nt, c, (0.12, 0.08, 0.02), _maprange(nt, n.outputs["Fac"], 0.55, 0.7, 0.0, 0.6))
    L.new(c, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.85
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 0.7
    L.new(v.outputs["Distance"], b.inputs["Height"]); L.new(b.outputs["Normal"], p.inputs["Normal"])
    return m

def emitter(name, color, strength):
    m, nt, N, L, p, out = _nodes(name)
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    L.new(em.outputs[0], out.inputs["Surface"])
    return m

def glow_only_materials(scale=0.55):
    """Glow pass: every surface becomes its own emission (black where it has
    none), scaled down so the 8-bit glow does not clip."""
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        nt = m.node_tree
        for p in [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"]:
            em = nt.nodes.new("ShaderNodeEmission")
            ec, es = p.inputs["Emission Color"], p.inputs["Emission Strength"]
            if ec.is_linked: nt.links.new(ec.links[0].from_socket, em.inputs["Color"])
            else: em.inputs["Color"].default_value = ec.default_value
            mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = scale
            if es.is_linked: nt.links.new(es.links[0].from_socket, mul.inputs[0])
            else: mul.inputs[0].default_value = es.default_value
            nt.links.new(mul.outputs[0], em.inputs["Strength"])
            for l in list(p.outputs["BSDF"].links):
                nt.links.new(em.outputs[0], l.to_socket)
        for e in [n for n in nt.nodes if n.type == "EMISSION" and not n.inputs["Strength"].is_linked]:
            e.inputs["Strength"].default_value *= scale

# ── geometry helpers ───────────────────────────────────────────────────────

def catmull(ctrl, n):
    pts = [Vector(c) for c in ctrl]
    out = []
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(i + 2, len(pts) - 1)]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    out.append(pts[-1])
    return out

def rim_fn(seed, bites=3, amp=0.05, depth=0.12):
    """A 1-D outline offset in [0,1] -> tiles: gentle waviness plus a few
    chipped bites (sharp-ish dips) taken out of a plate's rim."""
    r = random.Random(seed)
    waves = [(r.uniform(2, 7), r.uniform(0, 6.28), r.uniform(0.3, 1.0)) for _ in range(3)]
    bl = [(r.uniform(0.08, 0.92), r.uniform(0.03, 0.08), r.uniform(0.4, 1.0)) for _ in range(bites)]
    def f(s):
        w = sum(a * (0.5 + 0.5 * math.sin(2 * math.pi * fq * s + ph)) for fq, ph, a in waves) / 3 * amp
        for c, wd, a in bl:
            x = abs(s - c) / wd
            if x < 1: w += depth * a * (1 - x) ** 1.5
        return w
    return f

def plate(name, parent, mat, surf, nu=24, nv=20, thick=0.12, seed=1, rim_front=None, rim_back=None, rim_out=None,
          bevel=0.5, disp=0.035, chips=0.02):
    """A thick armour slab over surf(u, v) -> Vector (u front->back, v inner->
    outer, both 0..1). rim_* are outline offsets (in param units) eaten out
    of the front, back and outer edge. UVs keep (u, v) for the material."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows, uvs = [], {}
    for i in range(nu):
        t = i / (nu - 1)
        row = []
        for j in range(nv):
            s = j / (nv - 1)
            vo = 1.0 - (rim_out(t) if rim_out else 0.0)
            vv = s * vo
            uf = rim_front(vv) if rim_front else 0.0
            ub = 1.0 - (rim_back(vv) if rim_back else 0.0)
            uu = uf + (ub - uf) * t
            vert = bm.verts.new(surf(uu, vv))
            uvs[vert] = (uu, vv)
            row.append(vert)
        rows.append(row)
    for i in range(nu - 1):
        for j in range(nv - 1):
            bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    for fc in bm.faces:
        for lp in fc.loops: lp[uvl].uv = uvs[lp.vert]
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = smooth(link(bpy.data.objects.new(name, me), mat, parent))
    # outward normals: compare with the direction away from the body axis
    me = o.data
    me.update()
    c = me.polygons[len(me.polygons) // 2]
    out_dir = Vector((c.center.x, 0, c.center.z - 0.25))
    if c.normal.dot(out_dir) < 0:
        bm = bmesh.new(); bm.from_mesh(me)
        for f in bm.faces: f.normal_flip()
        bm.to_mesh(me); bm.free()
    so = o.modifiers.new("solid", "SOLIDIFY"); so.thickness = thick; so.offset = -1.0
    bv = o.modifiers.new("bevel", "BEVEL"); bv.width = thick * bevel; bv.segments = 3; bv.limit_method = "ANGLE"
    subsurf(o, 2)
    displace(o, scale=0.45, strength=disp, depth=2)
    if chips: displace(o, scale=0.09, strength=chips, kind="VORONOI")
    return o

def ellipsoid_bm(bm, loc, size, seg=(32, 18)):
    bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=1.0,
                              matrix=Matrix.Translation(loc) @ Matrix.Diagonal((*size, 1)))

def tube_bm(bm, pts, radii, seg=14, flat=1.0, cap=True, uvl=None):
    pts = [Vector(p) for p in pts]
    n = len(pts)
    rings, uvs = [], {}
    nrm = None
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        if nrm is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            nrm = (ref - t * ref.dot(t)).normalized()
        else:
            nrm = (nrm - t * nrm.dot(t)).normalized()
        bi = t.cross(nrm)
        r = radii(i / (n - 1)) if callable(radii) else radii[i]
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            vt = bm.verts.new(pts[i] + r * (math.cos(a) * nrm + flat * math.sin(a) * bi))
            uvs[vt] = (i / (n - 1), k / seg)
            ring.append(vt)
        rings.append(ring)
    faces = []
    for i in range(n - 1):
        for k in range(seg):
            kk = (k + 1) % seg
            faces.append(bm.faces.new((rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k])))
    if cap:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
        faces.append(bm.faces.new(rings[-1]))
    if uvl is not None:
        for fc in faces:
            for lp in fc.loops: lp[uvl].uv = uvs[lp.vert]
    return faces

def tube(name, parent, m, pts, radii, seg=14, flat=1.0, cap=True, sub=1):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    tube_bm(bm, pts, radii, seg, flat, cap, uvl)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = smooth(link(bpy.data.objects.new(name, me), m, parent))
    if sub: subsurf(o, sub)
    return o

def horn_pts(base, direction, length, bend=0.3, up=Vector((0, 0, 1))):
    d = direction.normalized()
    side = d.cross(up)
    if side.length < 1e-3: side = Vector((1, 0, 0))
    curl = side.cross(d).normalized()
    ctrl = [base, base + d * length * 0.35 + curl * length * bend * 0.1,
            base + d * length * 0.7 + curl * length * bend * 0.35, base + d * length + curl * length * bend * 0.8]
    return catmull(ctrl, 5)

def spike(name, parent, m, base, direction, length, r0, bend=0.3, rings=0, sub=1):
    pts = horn_pts(Vector(base), Vector(direction), length, bend)
    def rad(t):
        r = r0 * (1 - t) ** 1.1 + 0.006
        if rings: r *= 1 + 0.08 * math.sin(2 * math.pi * rings * t) * (1 - t)
        return r
    return tube(name, parent, m, pts, rad, seg=12, sub=sub)

def blob(name, parent, mat, build, voxel=0.03, smooth_iter=6, disp=(0.4, 0.04), chips=(0.12, 0.02)):
    """Organic mass: shapes added by build(bm) are voxel-remeshed into one
    watertight mesh (no seams where they meet), smoothed, then displaced."""
    bm = bmesh.new()
    build(bm)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me), mat, parent)
    r = o.modifiers.new("rm", "REMESH"); r.mode = "VOXEL"; r.voxel_size = voxel; r.adaptivity = 0.0
    sm = o.modifiers.new("sm", "SMOOTH"); sm.factor = 0.8; sm.iterations = smooth_iter
    bake(o)
    if disp: displace(o, scale=disp[0], strength=disp[1], depth=3)
    if chips: displace(o, scale=chips[0], strength=chips[1], kind="VORONOI")
    return smooth(o)

# ── rock material (object space, no UVs) ───────────────────────────────────

def sheen(nt, p, base, rough, glass, temper, seed, temper_bias=0.0):
    """Round 6 look (Vulcanus family): rainbow obsidian + heat-tint goniochrome.
    Real thin-film interference on the Principled BSDF, so the hue depends on
    the viewing angle: every sprite direction and every curve of a shell
    shows a different colour.
      glass  (0..1): glassy black obsidian, a dielectric film sheen sweeping
                     gold -> magenta -> blue-violet (film about 250-380 nm, IOR 1.45)
      temper (0..1): heat-tinted metal on hard edges and the brow shield,
                     a dark half-metal with a denser film (215-360 nm, IOR
                     1.9) in bands: straw, bronze, purple, steel blue
    base/rough are the material's colour and roughness sockets; returns
    nothing (links into p)."""
    N, L = nt.nodes, nt.links
    def sock(v):
        if isinstance(v, (int, float)):
            n = N.new("ShaderNodeValue"); n.outputs[0].default_value = v
            return n.outputs[0]
        return v
    glass, temper = sock(glass), sock(temper)
    P = _coords(nt, seed + 900, 0.9)
    geo = N.new("ShaderNodeNewGeometry")
    n1 = _noise(nt, P, 1.1, 3, 0.5)
    n2 = _noise(nt, _coords(nt, seed + 901, 3.0), 3.0, 2, 0.5)
    curv = _maprange(nt, geo.outputs["Pointiness"], 0.44, 0.62)
    # obsidian film thickness: broad bands plus curvature, so colours sweep
    # first-order band only (~250-380 nm at IOR 1.45): gold, magenta,
    # blue-violet; no green
    t_glass = _math(nt, "ADD", _math(nt, "MULTIPLY", n1.outputs["Fac"], 150.0),
                    _math(nt, "ADD", _math(nt, "MULTIPLY", curv, 60.0), _math(nt, "MULTIPLY", n2.outputs["Fac"], 25.0)))
    t_glass = _math(nt, "ADD", t_glass, 168.0)
    # temper film: banded like a heat-tinted blade, hotter (bluer) at edges
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    band = _math(nt, "SINE", _math(nt, "ADD", _math(nt, "MULTIPLY", sep.outputs["Y"], 2.2),
                                    _math(nt, "MULTIPLY", n1.outputs["Fac"], 3.0)))
    t_temper = _math(nt, "ADD", 215.0 + temper_bias, _math(nt, "ADD", _math(nt, "MULTIPLY", band, 75.0),
                                                           _math(nt, "MULTIPLY", curv, 70.0)))
    thick = N.new("ShaderNodeMix"); thick.data_type = "FLOAT"
    L.new(temper, thick.inputs[0]); L.new(t_glass, thick.inputs[2]); L.new(_math(nt, "MULTIPLY", t_temper, 0.35), thick.inputs[3])
    L.new(thick.outputs[0], p.inputs["Thin Film Thickness"])
    # temper colours as a metal whose colour follows the viewing angle
    # (facing ratio) and the heat bands: straw, bronze, purple, steel blue
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.45
    tf = _math(nt, "ADD", _math(nt, "MULTIPLY", lw.outputs["Facing"], 0.75),
               _math(nt, "ADD", _math(nt, "MULTIPLY", band, 0.18), _math(nt, "MULTIPLY", curv, 0.2)))
    tramp = _ramp(nt, [(0.05, (0.78, 0.62, 0.3)), (0.3, (0.6, 0.33, 0.13)), (0.55, (0.42, 0.13, 0.4)),
                       (0.8, (0.16, 0.22, 0.62)), (1.0, (0.3, 0.48, 0.75))])
    L.new(tf, tramp.inputs["Fac"])
    fior = N.new("ShaderNodeMix"); fior.data_type = "FLOAT"
    L.new(temper, fior.inputs[0]); fior.inputs[2].default_value = 1.45; fior.inputs[3].default_value = 1.9
    L.new(fior.outputs[0], p.inputs["Thin Film IOR"])
    # colour: glass goes near black (the film carries the colour), temper
    # goes to bright steel; roughness drops so the sheen reads at sprite size
    c = _mix(nt, base, (0.006, 0.005, 0.008), _math(nt, "MULTIPLY", glass, 0.85, clamp=True))
    c = _mix(nt, c, tramp.outputs["Color"], temper)
    L.new(c, p.inputs["Base Color"])
    L.new(_math(nt, "MULTIPLY", temper, 0.9), p.inputs["Metallic"])
    r = _mix_f(nt, rough, _math(nt, "ADD", 0.07, _math(nt, "MULTIPLY", n2.outputs["Fac"], 0.1)),
               _math(nt, "MAXIMUM", glass, temper))
    L.new(r, p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = 1.0
    p.inputs["IOR"].default_value = 1.55

def _mix_f(nt, a, b, fac):
    n = nt.nodes.new("ShaderNodeMix"); n.data_type = "FLOAT"
    for sock, v in ((n.inputs[0], fac), (n.inputs[2], a), (n.inputs[3], b)):
        if isinstance(v, (int, float)): sock.default_value = v
        else: nt.links.new(v, sock)
    return n.outputs[0]

def rock(name, seed, heat=1.0, ash=0.85, sulphur=0.5, split_glow=1.0, dark=1.0, cavity_glow=1.0, scale=1.0,
         glass=1.0, temper=0.0):
    """Basalt armour for remeshed masses. Masks from the object's own space
    (x = across, z = up) and from the shading: ash on faces that look up,
    grime and magma in cavities (where plates and lumps meet, the split, the
    belly line), sulphur crust beside the split, glassy obsidian patches,
    light worn edges, a few deep cracks, faint horizontal strata."""
    m, nt, N, L, p, out = _nodes(name)
    P = _coords(nt, seed, 1.6 * scale)
    tc = N.new("ShaderNodeTexCoord")
    raw = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], raw.inputs[0])
    ax = _math(nt, "ABSOLUTE", raw.outputs["X"])
    z = raw.outputs["Z"]
    up, geo = _up(nt)
    k = dark
    n1 = _noise(nt, P, 1.3, 5, 0.55)
    n2 = _noise(nt, P, 5.0, 6, 0.6)
    col = _ramp(nt, [(0.2, (0.02 * k, 0.02 * k, 0.022 * k)), (0.5, (0.048 * k, 0.045 * k, 0.045 * k)),
                     (0.78, (0.085 * k, 0.062 * k, 0.046 * k))])
    L.new(_math(nt, "ADD", _math(nt, "MULTIPLY", n1.outputs["Fac"], 0.7), _math(nt, "MULTIPLY", n2.outputs["Fac"], 0.3)), col.inputs["Fac"])
    c = col.outputs["Color"]
    # faint strata (horizontal layering)
    wave = N.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 4.0; wave.inputs["Distortion"].default_value = 5.0
    wave.inputs["Detail"].default_value = 2.0
    L.new(P, wave.inputs["Vector"])
    strata = _maprange(nt, wave.outputs["Fac"], 0.0, 0.3)
    c = _mix(nt, _mix(nt, c, (0.01, 0.01, 0.01), 0.5), c, strata)
    # ash on faces that look up, broken up
    an = _noise(nt, P, 1.8, 4, 0.5)
    amask = _math(nt, "MULTIPLY", _maprange(nt, up, 0.35, 0.95), _maprange(nt, an.outputs["Fac"], 0.35, 0.65), clamp=True)
    c = _mix(nt, c, ASH, _math(nt, "MULTIPLY", amask, ash, clamp=True))
    # glassy obsidian patches
    on = _noise(nt, P, 1.4, 3)
    obs = _maprange(nt, on.outputs["Fac"], 0.66, 0.7)
    c = _mix(nt, c, (0.012, 0.011, 0.014), _math(nt, "MULTIPLY", obs, 0.9))
    # worn light edges
    wear = _maprange(nt, geo.outputs["Pointiness"], 0.52, 0.6)
    wn = _noise(nt, P, 12, 3)
    wear = _math(nt, "MULTIPLY", wear, _maprange(nt, wn.outputs["Fac"], 0.35, 0.6), clamp=True)
    c = _mix(nt, c, (0.24, 0.225, 0.21), _math(nt, "MULTIPLY", wear, 0.8))
    # deep cracks, broken up
    wv = _warp(nt, P, 0.9, 0.55)
    vor = _voronoi(nt, wv, 1.2, "DISTANCE_TO_EDGE")
    cbreak = _maprange(nt, _noise(nt, P, 1.8, 2).outputs["Fac"], 0.47, 0.56)
    crack = _math(nt, "MULTIPLY", _maprange(nt, vor.outputs["Distance"], 0.0, 0.025, 1.0, 0.0), cbreak, clamp=True)
    c = _mix(nt, c, (0.006, 0.005, 0.005), crack)
    # cavities: grime, and magma glowing out of the deepest ones
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.14
    ao.samples = 16
    cav = _math(nt, "SUBTRACT", 1.0, ao.outputs["AO"], clamp=True)
    c = _mix(nt, c, (0.0, 0.0, 0.0), _math(nt, "MULTIPLY", cav, 1.4, clamp=True))
    low = _maprange(nt, z, 0.45, 0.05)                     # near the belly line
    near_split = _maprange(nt, ax, 0.2, 0.04)
    hotcav = _maprange(nt, cav, 0.3, 0.75)
    hn = _noise(nt, P, 1.1, 2)
    patch = _maprange(nt, hn.outputs["Fac"], 0.32, 0.58)
    hm = _math(nt, "MULTIPLY", hotcav, _math(nt, "MAXIMUM", patch, _math(nt, "MULTIPLY", near_split, split_glow)), clamp=True)
    hm = _math(nt, "MULTIPLY", hm, cavity_glow)
    hm = _math(nt, "MAXIMUM", hm, _math(nt, "MULTIPLY", crack, _math(nt, "MULTIPLY", low, patch), clamp=True))
    hm = _math(nt, "MAXIMUM", hm, _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", near_split, crack), split_glow, clamp=True))
    hm = _math(nt, "MULTIPLY", hm, heat, clamp=True)
    # sulphur crust: beside the split on top, patchy
    if sulphur > 0:
        sn = _noise(nt, P, 6.0, 5, 0.7)
        smask = _math(nt, "MULTIPLY", _maprange(nt, ax, 0.42, 0.14), _maprange(nt, sn.outputs["Fac"], 0.5, 0.6), clamp=True)
        smask = _math(nt, "MULTIPLY", smask, _maprange(nt, up, 0.1, 0.6), clamp=True)
        sv = _voronoi(nt, P, 34)
        sc_ = _mix(nt, (0.4, 0.3, 0.05), (0.78, 0.66, 0.2), _maprange(nt, sv.outputs["Distance"], 0.0, 0.5))
        c = _mix(nt, c, sc_, _math(nt, "MULTIPLY", smask, sulphur, clamp=True))
    # underside: warm reflected lava
    c = _mix(nt, c, (0.12, 0.035, 0.012) if not NEUTRAL else (0.07, 0.05, 0.045), _math(nt, "MULTIPLY", _maprange(nt, up, 0.0, -0.7), 0.6))
    c = _mix(nt, c, CRUST_HOT, hm)
    L.new(c, p.inputs["Base Color"])
    ecol = _ramp(nt, hot_stops([(0.0, (0.5, 0.05, 0.0)), (0.55, EMBER), (1.0, HOT)]))
    L.new(hm, ecol.inputs["Fac"])
    L.new(ecol.outputs["Color"], p.inputs["Emission Color"])
    L.new(_math(nt, "MULTIPLY", hm, 2.6 * E), p.inputs["Emission Strength"])
    rr = _maprange(nt, n1.outputs["Fac"], 0.3, 0.8, 0.7, 0.92)
    rmix = N.new("ShaderNodeMix"); rmix.data_type = "FLOAT"
    L.new(obs, rmix.inputs[0]); L.new(rr, rmix.inputs[2]); rmix.inputs[3].default_value = 0.22
    L.new(rmix.outputs[0], p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = 0.4
    if SHEEN:
        # where the sheen goes: hard shell, not ash, not magma, not crevice
        clean = _math(nt, "SUBTRACT", 1.0, _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", amask, ash * 1.3),
                                                 _math(nt, "MAXIMUM", hm, _math(nt, "MULTIPLY", cav, 1.6))), clamp=True)
        if sulphur > 0:
            clean = _math(nt, "MULTIPLY", clean, _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", smask, sulphur), clamp=True))
        tmask = _math(nt, "MULTIPLY", clean, _math(nt, "MAXIMUM", temper, _math(nt, "MULTIPLY", wear, 1.8)), clamp=True)
        gmask = _math(nt, "MULTIPLY", clean, glass, clamp=True)
        sheen(nt, p, c, rmix.outputs[0], gmask, tmask, seed)
    fine = _noise(nt, P, 30, 5)
    h = _math(nt, "ADD", _math(nt, "MULTIPLY", strata, 0.25), _math(nt, "MULTIPLY", crack, -1.0))
    h = _math(nt, "ADD", h, _math(nt, "MULTIPLY", fine.outputs["Fac"], 0.3))
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 0.5; b.inputs["Distance"].default_value = 0.03
    L.new(h, b.inputs["Height"]); L.new(b.outputs["Normal"], p.inputs["Normal"])
    return m

# ── the body ───────────────────────────────────────────────────────────────

def split_cutter(y0, y1, z_top, z_bot, w_top, w_bot, seed, wig=0.05):
    """A jagged V-section wedge along y at x~0, for a boolean that opens
    the dorsal fissure."""
    r = random.Random(seed)
    bm = bmesh.new()
    n = 28
    ph = [r.uniform(0, 6.28) for _ in range(3)]
    rings = []
    for i in range(n):
        t = i / (n - 1)
        y = y0 + (y1 - y0) * t
        x0 = wig * (math.sin(5.3 * t + ph[0]) * 0.6 + math.sin(13.1 * t + ph[1]) * 0.4)
        wt = w_top * (0.75 + 0.5 * r.random())
        wb = w_bot * (0.6 + 0.8 * r.random())
        zb = z_bot + 0.04 * math.sin(7 * t + ph[2])
        ring = [bm.verts.new((x0 - wt, y, z_top)), bm.verts.new((x0 + wt, y, z_top)),
                bm.verts.new((x0 + wb, y, zb)), bm.verts.new((x0 - wb, y, zb))]
        rings.append(ring)
    for i in range(n - 1):
        for k in range(4):
            kk = (k + 1) % 4
            bm.faces.new((rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("cutter"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("cutter", me); bpy.context.scene.collection.objects.link(o)
    o.hide_render = True
    return o

def cut(o, cutter):
    b = o.modifiers.new("cut", "BOOLEAN"); b.operation = "DIFFERENCE"; b.object = cutter
    try: b.solver = "EXACT"
    except Exception: pass
    bake(o)
    return smooth(o)

def lump_dome(name, parent, mat, c, size, seed, lumps=5, lr=(0.3, 0.5), voxel=0.026, disp=(0.45, 0.05),
              chips=(0.16, 0.035), extra=None, split=None, flat=0.42):
    """A sculpted rock carapace: an ellipsoid dome with lumps fused on
    (voxel remesh), smoothed, displaced with broad noise and chip facets,
    optionally split open along the midline (split = (z_top, z_bot, w_top,
    w_bot))."""
    r = random.Random(seed)
    c = Vector(c)
    def build(bm):
        ellipsoid_bm(bm, c, size, (40, 24))
        for k in range(lumps):
            th = r.uniform(0, 2 * math.pi); ph = r.uniform(0.25, 1.25)
            d = Vector((math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph)))
            q = c + Vector((d.x * size[0], d.y * size[1], d.z * size[2])) * 0.86
            rr = r.uniform(*lr)
            ellipsoid_bm(bm, q, (rr * r.uniform(1.0, 1.5), rr * r.uniform(1.0, 1.5), rr * flat), (20, 12))
        if extra: extra(bm, r)
    o = blob(name, parent, mat, build, voxel=voxel, smooth_iter=9, disp=disp, chips=chips)
    if split:
        zt, zb, wt, wb = split
        bake(o)
        cu = split_cutter(c.y + size[1] * 1.3, c.y - size[1] * 1.3, zt, zb, wt, wb, seed + 77)
        cut(o, cu)
        bpy.data.objects.remove(cu)
    return o

def ribbon(parent, mat, y0, y1, z, seed, r0=0.07):
    r = random.Random(seed)
    ph = r.uniform(0, 6.28)
    pts = [Vector((0.03 * math.sin(9 * i / 19 + ph), y0 + (y1 - y0) * i / 19, z - 0.05 * math.sin(math.pi * i / 19) ** 4)) for i in range(20)]
    tube("ribbon", parent, mat, pts, lambda t: r0 * (0.7 + 0.4 * math.sin(11 * t + ph) ** 2) * (0.3 + 0.7 * math.sin(math.pi * t) ** 0.4),
         seg=10, flat=0.9)

class Section:
    """One armour ring between y_front and y_back: half-width W, height H
    over centre height zc. The envelope narrows toward the front (it tucks
    under the ring ahead); rear lips lift (shingles over the next ring)."""
    def __init__(self, y_front, y_back, W, H, zc=0.18, front_tuck=0.28):
        self.yf, self.yb, self.W, self.H, self.zc, self.ft = y_front, y_back, W, H, zc, front_tuck
    def env(self, u):
        return 1.0 - self.ft * (1 - u) ** 2.2 - 0.22 * u ** 3
    def point(self, u, a, lift=0.0, flare=0.0, out=0.0):
        e = self.env(u)
        y = self.yf + (self.yb - self.yf) * u - 0.08 * (self.yf - self.yb) * (1 - math.cos(a))
        x = (self.W * e + out) * math.sin(a) * (1 + flare * u * u)
        hump = 1.0 - 0.45 * (2 * u - 1) ** 2
        z = self.zc + (self.H * e * hump + out) * math.cos(a) + lift * u * u * max(0.0, math.cos(a * 0.7))
        return Vector((x, y, max(z, -0.05)))

def slab(name, parent, mat, surf, nu=24, nv=18, thick=0.2, rim_front=None, rim_back=None, rim_out=None, extra=None,
         voxel=0.022, disp=(0.45, 0.035), chips=(0.15, 0.028), smooth_iter=6):
    """A sculpted armour plate: a thick slab over surf(u, v) with authored
    rim bites, plus fused extras (rolled rims, ridges), voxel-remeshed into
    one mass so rims and plate have no seam, smoothed, then displaced with
    broad noise and chipped facets."""
    bm = bmesh.new()
    rows = []
    for i in range(nu):
        t = i / (nu - 1)
        row = []
        for j in range(nv):
            s = j / (nv - 1)
            vv = s * (1.0 - (rim_out(t) if rim_out else 0.0))
            uf = rim_front(vv) if rim_front else 0.0
            ub = 1.0 - (rim_back(vv) if rim_back else 0.0)
            row.append(bm.verts.new(surf(uf + (ub - uf) * t, vv)))
        rows.append(row)
    for i in range(nu - 1):
        for j in range(nv - 1):
            bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me), mat, parent)
    so = o.modifiers.new("solid", "SOLIDIFY"); so.thickness = thick; so.offset = 0.0
    bake(o)
    if extra:
        bm = bmesh.new(); bm.from_mesh(o.data); extra(bm); bm.to_mesh(o.data); bm.free()
    r = o.modifiers.new("rm", "REMESH"); r.mode = "VOXEL"; r.voxel_size = voxel; r.adaptivity = 0.0
    sm = o.modifiers.new("sm", "SMOOTH"); sm.factor = 0.7; sm.iterations = smooth_iter
    bake(o)
    if disp: displace(o, scale=disp[0], strength=disp[1], depth=3)
    if chips: displace(o, scale=chips[0], strength=chips[1], kind="VORONOI")
    return smooth(o)

def rim_tube(bm, pts, r0, r1=None, seed=0):
    rr = random.Random(seed)
    ph = rr.uniform(0, 6.28)
    r1 = r0 if r1 is None else r1
    tube_bm(bm, pts, lambda t: (r0 + (r1 - r0) * t) * (0.8 + 0.3 * math.sin(9 * t + ph) ** 2), seg=10)

def ring(parent, mats, sec, seed, split=0.07, scute_to=1.42, flank=True, rim=0.07, thick=0.2, ribbon_on=True):
    """One armour ring: two dorsal half-plates (split down the spine, rolled
    rear rims), one flank plate a side under their edges, the molten ribbon
    deep in the split."""
    r = random.Random(seed)
    for s in (-1, 1):
        def surf(u, v, s=s):
            # the plate is shorter at its sides than on top: front and rear
            # edges sweep back and in, so the side outline is rounded
            u0, u1 = 0.22 * v * v, 1.0 - 0.14 * v * v
            return sec.point(u0 + (u1 - u0) * u, s * (split + (scute_to - split) * v), lift=0.18, flare=0.05, out=0.02)
        def extra(bm, s=s, surf=surf):
            # rolled rear rim, thick at the spine, thinner at the flank
            rim_tube(bm, [surf(0.95, 0.03 + 0.95 * k / 15) + Vector((0, 0, 0.02)) for k in range(16)], rim, rim * 0.6, seed + s)
            # raised lip along the split
            rim_tube(bm, [surf(0.06 + 0.86 * k / 13, 0.03) for k in range(14)], rim * 0.65, rim * 0.8, seed + 3 * s)
            # lateral edge: a rolled lip that casts a shadow line onto the flank
            rim_tube(bm, [surf(0.05 + 0.9 * k / 15, 0.97) for k in range(16)], rim * 0.7, rim * 0.9, seed + 5 * s)
        slab("terg", parent, mats["dome"], surf, nu=26, nv=18, thick=thick,
             rim_back=rim_fn(r.randint(0, 9999), 3, 0.04, 0.1), rim_out=rim_fn(r.randint(0, 9999), 2, 0.04, 0.08), extra=extra)
        if flank:
            def fsurf(u, v, s=s):
                uu = 0.08 + 0.12 * v + (0.86 - 0.08 - 0.22 * v) * u
                return sec.point(max(0.0, min(1.0, uu)), s * (scute_to - 0.14 + (1.78 - scute_to + 0.14) * v),
                                 out=0.08 + 0.3 * v * v)
            def fextra(bm, s=s, fsurf=fsurf):
                rim_tube(bm, [fsurf(0.04 + 0.92 * k / 13, 0.97) for k in range(14)], rim * 0.75, rim * 0.6, seed + 7 * s)

            slab("pleur", parent, mats["flank"], fsurf, nu=18, nv=12, thick=thick * 0.85,
                 rim_back=rim_fn(r.randint(0, 9999), 2, 0.05, 0.12), rim_out=rim_fn(r.randint(0, 9999), 3, 0.03, 0.08),
                 extra=fextra)
    if ribbon_on:
        pts = []
        for k in range(18):
            p = sec.point(0.04 + 0.92 * k / 17, 0.0)
            pts.append(p - Vector((0, 0, 0.12)))
        ph = r.uniform(0, 6.28)
        tube("ribbon", parent, mats["ribbon"], pts, lambda t: 0.075 * (0.7 + 0.4 * math.sin(11 * t + ph) ** 2), seg=10, flat=0.9)


def joint(parent, mat, y0, y1, r0, r1, zc, ribs=3):
    """A short ribbed flexible joint (folds glow), tucked under the rings."""
    n = 20
    pts = [Vector((0, y0 + (y1 - y0) * i / (n - 1), zc)) for i in range(n)]
    def rad(t):
        return (r0 + (r1 - r0) * t) * (1 + 0.1 * math.cos(2 * math.pi * ribs * t))
    o = tube("joint", parent, mat, pts, rad, seg=28, flat=1.4, sub=1)
    displace(o, 0.2, 0.02)
    return o

def vent(parent, mats, base, seed, size=1.0, lean=(0.0, -0.12)):
    """A basalt chimney glowing inside, sulphur crust at its foot."""
    r = random.Random(seed)
    base = Vector(base)
    h = 0.32 * size
    top = base + Vector((lean[0], lean[1], h))
    pts = catmull([base - Vector((0, 0, 0.1)), base + Vector((lean[0] * 0.4, lean[1] * 0.4, h * 0.55)), top], 4)
    def rad(t):
        return size * (0.2 - 0.07 * t + 0.035 * max(0.0, (t - 0.8) / 0.2) ** 2)
    o = tube("vent", parent, mats["vent"], pts, rad, seg=18, cap=False, sub=0)
    so = o.modifiers.new("s", "SOLIDIFY"); so.thickness = 0.05 * size; so.offset = -1
    subsurf(o, 2); displace(o, 0.1, 0.025); displace(o, 0.05, 0.012, kind="VORONOI")
    bm = bmesh.new(); ellipsoid_bm(bm, top - Vector((0, 0, 0.07 * size)), (0.11 * size, 0.11 * size, 0.07 * size))
    me = bpy.data.meshes.new("throat"); bm.to_mesh(me); bm.free()
    link(bpy.data.objects.new("throat", me), mats["throat"], parent)
    def build(bm):
        for k in range(6):
            a = r.uniform(0, 6.28); d = r.uniform(0.14, 0.26) * size
            q = base + Vector((math.cos(a) * d, math.sin(a) * d, -0.02))
            ellipsoid_bm(bm, q, (r.uniform(0.04, 0.07) * size, r.uniform(0.04, 0.07) * size, r.uniform(0.025, 0.045) * size), (12, 8))
    blob("crust", parent, mats["sulphur"], build, voxel=0.012, smooth_iter=3, disp=(0.06, 0.012), chips=(0.03, 0.01))
    for k in range(4):
        a = r.uniform(0, 6.28); d = r.uniform(0.16, 0.26) * size
        q = base + Vector((math.cos(a) * d, math.sin(a) * d, 0.0))
        spike("xtal", parent, mats["sulphur"], q, Vector((math.cos(a) * 0.5, math.sin(a) * 0.5, 1.0)), r.uniform(0.08, 0.14) * size, 0.03 * size, bend=0.0, sub=0)

def columns(parent, mat, base, seed, n=5, h=(0.28, 0.55), r0=0.085, lean=0.25, side=1):
    """A cluster of hexagonal basalt columns (Vulcanus's signature rock),
    leaning out from the spine, bevelled, ash on their flat tops."""
    r = random.Random(seed)
    base = Vector(base)
    for k in range(n):
        off = Vector((side * r.uniform(0.0, 0.22), r.uniform(-0.3, 0.3), 0))
        ht = r.uniform(*h)
        rad = r0 * r.uniform(0.8, 1.25)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=rad, radius2=rad * 0.92, depth=ht,
                              matrix=Matrix.Translation((0, 0, ht / 2)))
        me = bpy.data.meshes.new("col"); bm.to_mesh(me); bm.free()
        o = link(bpy.data.objects.new("col", me), mat, parent)
        bv = o.modifiers.new("b", "BEVEL"); bv.width = rad * 0.18; bv.segments = 2
        o.location = base + off - Vector((0, 0, 0.05))
        o.rotation_euler = (r.uniform(-0.15, 0.15), side * lean * r.uniform(0.6, 1.2), r.uniform(0, 1))
        displace(o, 0.15, 0.008)
        smooth(o)

def body_mats(seed):
    return {
        "dome": rock("dome%d" % seed, seed + 1, ash=0.38, dark=0.62),
        "flank": rock("flank%d" % seed, seed + 2, ash=0.15, sulphur=0.0, split_glow=0.0, dark=0.5, heat=1.3),
        "flesh": flesh("flesh%d" % seed, seed + 3, glow=0.8),
        "joint": flesh("joint%d" % seed, seed + 10, glow=0.1, crust=1.0),
        "ribbon": magma_ribbon("ribbon%d" % seed, seed + 4, strength=2.2),
        "vent": rock("vent%d" % seed, seed + 5, ash=0.6, sulphur=0.0, split_glow=0.0),
        "throat": magma_ribbon("throat%d" % seed, seed + 6, strength=3.0),
        "sulphur": sulphur("sul%d" % seed, seed + 7),
        "spur": obsidian("spur%d" % seed, seed + 8, ash=0.5),
        "column": rock("col%d" % seed, seed + 9, ash=0.7, sulphur=0.0, split_glow=0.0, cavity_glow=1.2, dark=0.7),
    }

def body_core(parent, mats, front=0.95, back=-1.0, W=0.8, zc=0.28):
    def build(bm):
        ellipsoid_bm(bm, Vector((0, (front + back) / 2, zc)), (W, (front - back) / 2, 0.5))
    blob("core", parent, mats["flesh"], build, voxel=0.04, disp=(0.3, 0.03), chips=None)

def body_a(parent):
    """The standard segment: two split rings, flank skirts, a vent."""
    mats = body_mats(11)
    body_core(parent, mats)
    joint(parent, mats["flank"], 1.12, 0.75, 0.32, 0.44, 0.26, ribs=2)
    ring(parent, mats, Section(1.05, -1.0, 1.06, 0.66, zc=0.12, front_tuck=0.42), 12, rim=0.08, thick=0.22)
    vent(parent, mats, (0.3, 0.15, 0.78), 14, size=0.85)

def body_b(parent):
    """The crested segment: as body_a with a crest of basalt columns on
    both sides of the split and a smaller vent."""
    mats = body_mats(21)
    body_core(parent, mats)
    joint(parent, mats["flank"], 1.12, 0.75, 0.32, 0.44, 0.26, ribs=2)
    ring(parent, mats, Section(1.05, -1.0, 1.08, 0.68, zc=0.12, front_tuck=0.42), 22, rim=0.08, thick=0.22)
    columns(parent, mats["column"], (0.24, 0.3, 0.72), 24, n=6, h=(0.45, 0.85), r0=0.11, lean=0.35, side=1)
    columns(parent, mats["column"], (-0.24, -0.35, 0.68), 25, n=3, h=(0.3, 0.55), r0=0.1, lean=0.35, side=-1)
    vent(parent, mats, (-0.3, 0.35, 0.76), 26, size=0.6)

def tail(parent):
    """Two shrinking rings, then a knotted club of fused obsidian lumps with
    magma in its cracks, two short spurs."""
    mats = body_mats(41)
    body_core(parent, mats, front=1.1, back=-0.9, W=0.7)
    joint(parent, mats["flesh"], 1.15, 0.6, 0.4, 0.55, 0.3)
    ring(parent, mats, Section(1.02, 0.0, 0.92, 0.64), 42)
    ring(parent, mats, Section(0.15, -0.75, 0.74, 0.54, zc=0.16), 43, rim=0.06, thick=0.18)
    vent(parent, mats, (0.25, 0.4, 0.8), 44, size=0.65)
    club = rock("club", 47, heat=1.4, ash=0.75, sulphur=0.0, split_glow=0.0, cavity_glow=1.3)
    r = random.Random(48)
    def build(bm):
        ellipsoid_bm(bm, Vector((0, -0.85, 0.26)), (0.45, 0.42, 0.3))
        for k in range(7):
            a = r.uniform(-1.3, 1.3) + math.pi
            q = Vector((0.32 * math.sin(a), -1.05 + 0.28 * math.cos(a), 0.3 + r.uniform(-0.06, 0.14)))
            ellipsoid_bm(bm, q, (r.uniform(0.17, 0.27), r.uniform(0.17, 0.27), r.uniform(0.15, 0.22)), (16, 10))
    blob("club", parent, club, build, voxel=0.022, smooth_iter=4, disp=(0.25, 0.05), chips=(0.08, 0.03))
    columns(parent, mats["column"], (0.0, -1.0, 0.5), 49, n=4, h=(0.3, 0.5), r0=0.085, lean=0.7, side=1)

# ── the head ───────────────────────────────────────────────────────────────

def head(parent, pivots):
    """Broad wedge head: a lumpy brow mass with fused back-swept horns and a
    basalt-column crest, ember eyes along the brow's front, a glowing maw
    with ivory teeth, two sickle mandibles on pivots, a split crown ring
    behind."""
    mats = body_mats(51)
    skull_m = flesh("skull", 54, glow=0.6, crust=0.8)
    def build(bm):
        ellipsoid_bm(bm, Vector((0, 0.15, 0.26)), (0.95, 1.05, 0.45))
        ellipsoid_bm(bm, Vector((0, 0.9, 0.2)), (0.7, 0.45, 0.28))
    blob("skull", parent, skull_m, build, voxel=0.035, disp=(0.3, 0.03), chips=None)
    # crown ring behind the brow
    ring(parent, mats, Section(0.2, -1.05, 1.04, 0.7, zc=0.16, front_tuck=0.15), 52)
    # brow shield: a broad wedge plate, front edge drooping over the eyes
    # and maw, a keel and two ridges over the eyes, rear lip lifted
    brow_m = rock("brow", 55, heat=1.0, ash=0.3, sulphur=0.0, split_glow=0.0, dark=0.62, temper=0.85)
    def brow(u, v):
        a = (v * 2 - 1) * 1.32
        y = 1.15 - 1.15 * u - 0.14 * (1 - math.cos(a))
        w = 1.2 * (1 - 0.42 * (1 - u) ** 2.0)
        h = 0.58 * (1 - 0.3 * (1 - u) ** 3)
        x = w * math.sin(a)
        z = 0.3 + h * math.cos(a) + 0.18 * u * u * max(0.0, math.cos(a * 0.6)) - 0.2 * (1 - u) ** 3
        return Vector((x, y, max(z, -0.05)))
    def bextra(bm):
        rim_tube(bm, [brow(0.08 + 0.86 * k / 15, 0.5) + Vector((0, 0, 0.06)) for k in range(16)], 0.07, 0.11, 5)
        for s in (-1, 1):
            rim_tube(bm, [brow(0.1 + 0.25 * k / 7, 0.5 + s * (0.12 + 0.2 * k / 7)) + Vector((0, 0, 0.05)) for k in range(8)], 0.1, 0.07, 6 + s)
        rim_tube(bm, [brow(0.94, 0.05 + 0.9 * k / 19) + Vector((0, 0, 0.03)) for k in range(20)], 0.06, 0.06, 9)
    slab("brow", parent, brow_m, brow, nu=30, nv=30, thick=0.22, rim_front=rim_fn(57, 4, 0.03, 0.1),
         rim_back=rim_fn(58, 3, 0.04, 0.12), extra=bextra)
    columns(parent, mats["column"], (-0.05, -0.05, 0.7), 57, n=3, h=(0.35, 0.55), r0=0.085, lean=0.2, side=1)
    # horns from the brow's rear corners, sweeping back over the crown
    horn_m = obsidian("horn", 60, ash=0.6, tint=(0.035, 0.03, 0.03))
    for s in (-1, 1):
        base = Vector((s * 0.72, 0.1, 0.48))
        pts = horn_pts(base, Vector((s * 0.45, -1.0, 0.45)), 1.35, bend=0.45)
        def build(bm, pts=pts, base=base):
            tube_bm(bm, pts, lambda t: 0.2 * (1 - t) ** 1.0 * (1 + 0.09 * math.sin(2 * math.pi * 5 * t) * (1 - t)) + 0.008, seg=16)
            ellipsoid_bm(bm, base + Vector((0, 0.05, -0.05)), (0.26, 0.26, 0.18), (16, 10))
        blob("horn", parent, horn_m, build, voxel=0.014, smooth_iter=3, disp=(0.15, 0.012), chips=(0.05, 0.01))
        spike("cheek", parent, horn_m, Vector((s * 1.0, 0.62, 0.26)), Vector((s * 1.0, 0.3, 0.12)), 0.42, 0.1, bend=0.2, rings=2)
    # ember eyes: three pairs under the brow ridges, on the front slope
    eye_m = emitter("eye", (1.0, 0.36, 0.04) if not NEUTRAL else (1.0, 0.95, 0.85), 1.5 * E)
    sock_m = obsidian("sock", 61)
    def on_brow(u, v):
        p = brow(u, v)
        nrm = (brow(u, v + 0.01) - brow(u, v - 0.01)).cross(brow(u + 0.01, v) - brow(u - 0.01, v)).normalized()
        if nrm.z < 0: nrm = -nrm
        return p + nrm * 0.1, nrm
    for s in (-1, 1):
        for (eu, ev, rr) in ((0.1, 0.33, 0.062), (0.15, 0.22, 0.045)):
            p, nrm = on_brow(eu, ev if s < 0 else 1 - ev)
            p = p - nrm * 0.07
            bm = bmesh.new(); ellipsoid_bm(bm, p + nrm * 0.0, (rr * 1.6, rr * 1.4, rr * 1.1), (16, 10))
            me = bpy.data.meshes.new("sock"); bm.to_mesh(me); bm.free()
            smooth(link(bpy.data.objects.new("sock", me), sock_m, parent))
            bm = bmesh.new(); ellipsoid_bm(bm, p + nrm * 0.035, (rr, rr, rr * 0.8), (16, 10))
            me = bpy.data.meshes.new("eye"); bm.to_mesh(me); bm.free()
            smooth(link(bpy.data.objects.new("eye", me), eye_m, parent))
    # maw under the brow, ringed with ivory teeth
    bm = bmesh.new(); ellipsoid_bm(bm, Vector((0, 1.12, 0.18)), (0.42, 0.24, 0.15))
    me = bpy.data.meshes.new("maw"); bm.to_mesh(me); bm.free()
    link(bpy.data.objects.new("maw", me), magma_ribbon("maw", 62, strength=3.0), parent)
    tooth_m = ivory("tooth", 63)
    for k in range(9):
        a = math.pi * (0.1 + 0.8 * k / 8)
        b = Vector((0.42 * math.cos(a), 1.12 + 0.12 * math.sin(a), 0.24))
        spike("tooth", parent, tooth_m, b, Vector((-0.3 * math.cos(a), 0.5, -0.75)), 0.15, 0.035, bend=0.15, sub=0)
    for k in range(7):
        a = math.pi * (0.15 + 0.7 * k / 6)
        b = Vector((0.36 * math.cos(a), 1.15 - 0.05 * math.sin(a), 0.05))
        spike("ltooth", parent, tooth_m, b, Vector((-0.2 * math.cos(a), 0.5, 0.8)), 0.12, 0.032, bend=0.1, sub=0)
    # mandibles: sickle blades with an inner serration, fused, hot tips
    for s, piv in ((1, pivots[1]), (-1, pivots[-1])):
        piv.location = Vector((s * 0.5, 1.0, 0.2))
        ctrl = [(0, 0, 0), (s * 0.3, 0.42, 0.04), (s * 0.32, 0.9, 0.07), (s * 0.16, 1.3, 0.06), (-s * 0.04, 1.55, 0.04),
                (-s * 0.14, 1.66, 0.02)]
        pts = catmull(ctrl, 6)
        tipv = Vector(ctrl[-1])
        mm = obsidian("mand%d" % s, 64 + s, tip=tipv, tip_r=0.45, tip_strength=3.0, ash=0.45, tint=(0.03, 0.026, 0.026))
        def build(bm, pts=pts, s=s):
            tube_bm(bm, pts, lambda t: 0.22 * (1 - t) ** 0.8 + 0.014, seg=16, flat=0.6)
            for k in range(4):
                i = 8 + k * 5
                if i >= len(pts) - 3: break
                pp = pts[i]; td = (pts[i + 1] - pts[i - 1]).normalized()
                inward = Vector((0, 0, 1)).cross(td) * s
                tp = horn_pts(pp, inward - td * 0.4, 0.16 - 0.02 * k, 0.1)
                tube_bm(bm, tp, lambda t: 0.05 * (1 - t) + 0.004, seg=8)
            ellipsoid_bm(bm, Vector((s * 0.06, 0.12, 0.02)), (0.24, 0.3, 0.17), (16, 10))
        blob("mand%d" % s, piv, mm, build, voxel=0.012, smooth_iter=3, disp=(0.12, 0.01), chips=(0.05, 0.008))

# ── rendering ──────────────────────────────────────────────────────────────

FRAMES = {
    # w, h: raw camera frame in final tiles (post crops tight); cu: tiles the
    # frame centre sits above the ground origin. Shadows: sw, sh, sx.
    "head":   dict(w=5.5, h=6.0, cu=0.5, sw=7.5, sh=6.0, sx=1.0),
    "body_a": dict(w=5.0, h=5.0, cu=0.6, sw=6.5, sh=5.0, sx=0.9),
    "body_b": dict(w=5.5, h=5.5, cu=0.6, sw=7.0, sh=5.5, sx=0.9),
    "tail":   dict(w=5.5, h=5.5, cu=0.4, sw=7.0, sh=5.5, sx=0.9),
}

def camera(sc, w, h, cu, px, east=0.0):
    cam = bpy.data.cameras.new("cam"); cam.type = "ORTHO"
    co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
    co.rotation_euler = (T, 0, 0)
    up = Vector((0, math.cos(T), math.sin(T))); fwd = Vector((0, math.sin(T), -math.cos(T)))
    co.location = up * (cu / math.sqrt(2)) - fwd * 40 + Vector((east, 0, 0))
    cam.ortho_scale = max(w, h / math.sqrt(2))
    sc.render.resolution_x = int(round(w * px))
    sc.render.resolution_y = int(round(h / math.sqrt(2) * px))
    sc.render.resolution_percentage = 100
    return co

def key_frames(sc, root, pivots, poses, dirset):
    """Keyframe frame pose*DIRS + d + 1 for every d in dirset (constant)."""
    frames = []
    for mi, ang in enumerate(poses):
        for d in dirset:
            f = mi * DIRS + d + 1
            root.rotation_euler = (0, 0, -2 * math.pi * d / DIRS)
            root.keyframe_insert("rotation_euler", frame=f)
            for s, piv in pivots.items():
                piv.rotation_euler = (0, 0, -s * math.radians(ang))
                piv.keyframe_insert("rotation_euler", frame=f)
            frames.append(f)
    for o in [root] + list(pivots.values()):
        if o.animation_data and o.animation_data.action:
            act = o.animation_data.action
            curves = []
            try: curves = list(act.fcurves)
            except AttributeError:
                for layer in act.layers:
                    for strip in layer.strips:
                        for cb in strip.channelbags: curves += list(cb.fcurves)
            for fc in curves:
                for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"
    return frames

def render_frames(sc, frames, pattern):
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = pattern % f
        bpy.ops.render.render(write_still=True)

def render_part(name, build):
    sc, root, ground = reset()
    pivots = {}
    if name == "head":
        for s in (1, -1):
            piv = bpy.data.objects.new("piv%d" % s, None); sc.collection.objects.link(piv); piv.parent = root
            pivots[s] = piv
        build(root, pivots)
        for o in list(sc.objects):
            if o.parent is root:
                o.location.y += HEAD_SHIFT
        poses = MANDIBLE_POSES
    else:
        build(root)
        poses = [0]
    frames = key_frames(sc, root, pivots, poses, DIRSET)
    fr = FRAMES[name]
    d = os.path.join(OUT, name); os.makedirs(d, exist_ok=True)
    # colour pass: the ground is a holdout (hides anything below z=0), casts
    # no shadow and blocks no light
    ground.is_holdout = True
    ground.visible_shadow = False
    co = camera(sc, fr["w"], fr["h"], fr["cu"], PX)
    render_frames(sc, frames, os.path.join(d, "c_%04d.png"))
    # glow pass: emission only, low samples
    if not NOGLOW:
        glow_only_materials(GLOW_SCALE)
        sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
        for o in sc.objects:
            if o.type == "LIGHT": o.hide_render = True
        sc.cycles.samples = max(16, SAMPLES // 4)
        sc.cycles.max_bounces = 1
        render_frames(sc, frames, os.path.join(d, "g_%04d.png"))
    # shadow pass: creature invisible to the camera, catcher visible; pose 0
    if not NOSHADOW:
        bpy.data.objects.remove(co)
        for o in sc.objects:
            if o.type == "LIGHT" and o.name == "sun": o.hide_render = False
        ground.is_holdout = False
        ground.visible_shadow = True
        ground.is_shadow_catcher = True
        for o in sc.objects:
            if o.type == "MESH" and o is not ground: o.visible_camera = False
        sc.cycles.samples = max(16, SAMPLES // 4)
        camera(sc, fr["sw"], fr["sh"], 0.0, SPX, east=fr["sx"])
        render_frames(sc, [f for f in frames if f <= DIRS], os.path.join(d, "s_%04d.png"))
    meta = dict(fr, dirs=DIRS, poses=len(poses), px=PX, spx=SPX, dirset=DIRSET)
    json.dump(meta, open(os.path.join(OUT, name + ".json"), "w"))
    print("RENDERED", name, meta)

PARTS = {"head": head, "body_a": body_a, "body_b": body_b, "tail": tail}
for name, fn in PARTS.items():
    if ONLY and name not in ONLY: continue
    render_part(name, fn)
