# Glacier Hulk HD helpers: a copy of the Aquilo family's acommon.py (never
# edit the family file), changed for the detail round (HD-SPEC.md):
#   - the vanilla-matched light rig of DETAIL-METHOD.md (key sun from the
#     west at 34.8 deg, 2 deg disc, dim neutral sky, faint ground bounce);
#   - a glow pass in which the core's own point lights light the rock around
#     it (the rift walls glow with the core, and take the mood tint in game). 1 Blender unit = 1 tile, ground
# at z=0, +Y = north.
# Orthographic camera tilted 45 deg, square pixels, NO vertical stretch
# (DETAIL-METHOD.md 1: a point z up shows 0.707 z up, as in vanilla art). The
# model rotates under a fixed camera and sun (top-left key light, as vanilla).
#
# Three passes per frame (set_pass):
#   color   the creature, lit, no ground
#   glow    emissive parts only: emission on black, everything else a holdout
#           (post.py turns it into a white sprite with luminance alpha, which
#           the prototype tints and draws as glow)
#   shadow  only the shadow the creature casts on a shadow-catcher ground
#
# Meshes are built from functions (param surfaces, sweeps) with per-vertex
# attributes (plate id, wear, crevice, glow masks) that the materials read,
# so colour and glow follow the authored forms instead of world noise.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix, noise

T = math.radians(45)
SQ2 = math.sqrt(2)

CREATURE = []      # objects of the creature (hidden from the camera in the shadow pass)
EMIT = {}          # material name -> (emission colour source, emission strength source)
STATE = {"ground": None, "world_bg": None, "pass": None}
GLOWLIT = {}       # material name -> albedo: in the glow pass a plain diffuse lit only by the core lights
KEY_TOWARD = Vector((-1.02, 0.0, 1.0)).normalized()   # from the west, 44.4 deg (DETAIL-METHOD 1)
KEY_ENERGY = 5.0
BOUNCE = 0.3
RIM = 0.9
TRANS_SKY = 1.2
SKY_COLOR = (0.72, 0.73, 0.76)
SKY_STRENGTH = 0.28


def reset(samples=96):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    CREATURE.clear()
    EMIT.clear()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                sc.cycles.device = "GPU"
                break
        except Exception:
            pass
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 8
    sc.cycles.filter_width = 1.2
    sc.render.use_persistent_data = True
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*SKY_COLOR, 1)
    bg.inputs[1].default_value = SKY_STRENGTH
    STATE["world_bg"] = bg
    # what clear ice and crystal see through themselves: the bright snow and
    # sky of Aquilo, not the dim grey fill (transmission rays only, so the
    # rock's own reflections and the form lighting are untouched)
    nt = world.node_tree
    tr = nt.nodes.new("ShaderNodeBackground")
    tr.inputs[0].default_value = (0.82, 0.9, 1.0, 1)
    tr.inputs[1].default_value = TRANS_SKY
    lp = nt.nodes.new("ShaderNodeLightPath")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Transmission Ray"], mx.inputs[0])
    nt.links.new(bg.outputs[0], mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["World Output"].inputs["Surface"])
    STATE["world_tr"] = tr
    # vanilla light, measured by the pilot (DETAIL-METHOD.md section 1):
    # shadows fall due east, 1.44 tiles per tile of height
    key = bpy.data.lights.new("key", "SUN")
    key.energy = KEY_ENERGY
    key.angle = math.radians(2.0)
    key.color = (1.0, 0.975, 0.94)
    ko = bpy.data.objects.new("key", key)
    sc.collection.objects.link(ko)
    ko.rotation_euler = KEY_TOWARD.to_track_quat("Z", "Y").to_euler()
    b = bpy.data.lights.new("bounce", "SUN")
    b.energy = BOUNCE
    b.angle = math.radians(60)
    b.color = (0.78, 0.86, 0.95)          # snow bounce: cool
    bo = bpy.data.objects.new("bounce", b)
    sc.collection.objects.link(bo)
    bo.rotation_euler = Vector((0.3, -0.2, -1.0)).normalized().to_track_quat("Z", "Y").to_euler()
    # a faint cool rim from behind on the east (shadow) side, so the shadow-side
    # silhouette separates from dark ground (HD-SPEC "strongly 3D")
    r = bpy.data.lights.new("rim", "SUN")
    r.energy = RIM
    r.angle = math.radians(8)
    r.color = (0.75, 0.88, 1.0)
    ro = bpy.data.objects.new("rim", r)
    sc.collection.objects.link(ro)
    ro.rotation_euler = Vector((0.75, 0.55, 0.38)).normalized().to_track_quat("Z", "Y").to_euler()
    me = bpy.data.meshes.new("ground")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    bm.to_mesh(me)
    bm.free()
    g = bpy.data.objects.new("ground", me)
    sc.collection.objects.link(g)
    g.is_shadow_catcher = True
    STATE["ground"] = g
    return sc


def link(o, m=None, creature=True):
    bpy.context.scene.collection.objects.link(o)
    if m is not None:
        if isinstance(m, (list, tuple)):
            for mm in m:
                o.data.materials.append(mm)
        else:
            o.data.materials.append(m)
    if creature:
        CREATURE.append(o)
    return o


def smooth(me):
    for p in me.polygons:
        p.use_smooth = True


# ── noise helpers (deterministic, mathutils) ───────────────────────────────
def fbm(p, octaves=4, lac=2.0, gain=0.5):
    a, f, s = 1.0, 1.0, 0.0
    for _ in range(octaves):
        s += a * noise.noise(Vector(p) * f)
        a *= gain
        f *= lac
    return s


def hash01(*k):
    h = 2166136261
    for v in k:
        h = (h ^ (int(v) & 0xffffffff)) * 16777619 & 0xffffffff
    h ^= h >> 13
    h = h * 1274126177 & 0xffffffff
    return (h & 0xffffff) / float(0x1000000)


def hexc(h):
    """sRGB hex '#rrggbb' -> linear RGB tuple (materials work in linear)."""
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def smoothstep(a, b, x):
    if b == a:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ── mesh builders ──────────────────────────────────────────────────────────
def set_attrs(me, attrs):
    for name, vals in attrs.items():
        a = me.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)


def grid_mesh(name, nu, nv, fn, wrap_u=True, cap0=False, cap1=False):
    """Surface from fn(i/nu, j/nv) -> (xyz, {attr: value}); rows j = 0..nv.
    wrap_u closes the surface around u. cap0/cap1 put a pole vertex (fn at
    v = 0 / 1 is evaluated once with u = 0) instead of row 0 / row nv."""
    bm = bmesh.new()
    attrs = {}
    rows = []

    def add(xyz, at):
        v = bm.verts.new(xyz)
        for k, val in at.items():
            attrs.setdefault(k, []).append(val)
        return v

    j0 = 1 if cap0 else 0
    j1 = nv - 1 if cap1 else nv
    pole0 = add(*fn(0.0, 0.0)) if cap0 else None
    for j in range(j0, j1 + 1):
        cols = nu if wrap_u else nu + 1
        rows.append([add(*fn(i / nu, j / nv)) for i in range(cols)])
    pole1 = add(*fn(0.0, 1.0)) if cap1 else None
    n = len(rows[0])
    span = n if wrap_u else n - 1
    for r in range(len(rows) - 1):
        a, b = rows[r], rows[r + 1]
        for i in range(span):
            k = (i + 1) % n
            bm.faces.new((a[i], a[k], b[k], b[i]))
    if pole0:
        r = rows[0]
        for i in range(span):
            bm.faces.new((pole0, r[(i + 1) % n], r[i]))
    if pole1:
        r = rows[-1]
        for i in range(span):
            bm.faces.new((pole1, r[i], r[(i + 1) % n]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    # attribute order follows vertex creation order
    set_attrs(me, attrs)
    smooth(me)
    return me


def frames_along(pts):
    """Parallel-transport frames (tangent, normal, binormal) along a polyline."""
    n = len(pts)
    tans = []
    for i in range(n):
        a = pts[max(0, i - 1)]
        b = pts[min(n - 1, i + 1)]
        tans.append((b - a).normalized())
    up = Vector((0, 0, 1))
    nrm = up.cross(tans[0])
    if nrm.length < 1e-4:
        nrm = Vector((1, 0, 0)).cross(tans[0])
    nrm.normalize()
    out = []
    for i in range(n):
        t = tans[i]
        nrm = (nrm - t * nrm.dot(t))
        if nrm.length < 1e-6:
            nrm = t.orthogonal()
        nrm.normalize()
        out.append((t, nrm, t.cross(nrm)))
    return out


def sweep(name, pts, radius_fn, sides=16, section=None, attr_fn=None, cap0=True, cap1=True, tip=None):
    """Tube along polyline pts (list of Vector). radius_fn(t) -> r; section(t, a)
    -> radial multiplier (a = angle around, 0 = frame normal); attr_fn(t, a)
    -> {attr: value}. tip: extra length for a pointed end cap at pts[-1]."""
    fr = frames_along(pts)
    n = len(pts)
    lens = [0.0]
    for i in range(1, n):
        lens.append(lens[-1] + (pts[i] - pts[i - 1]).length)
    L = lens[-1] or 1.0
    bm = bmesh.new()
    attrs = {}
    rings = []

    def add(xyz, at):
        v = bm.verts.new(xyz)
        for k, val in (at or {}).items():
            attrs.setdefault(k, []).append(val)
        return v

    for i in range(n):
        t = lens[i] / L
        tg, nr, bn = fr[i]
        r = radius_fn(t)
        ring = []
        for s in range(sides):
            a = 2 * math.pi * s / sides
            m = section(t, a) if section else 1.0
            d = nr * math.cos(a) + bn * math.sin(a)
            ring.append(add(pts[i] + d * (r * m), attr_fn(t, a) if attr_fn else None))
        rings.append(ring)
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(sides):
            k = (s + 1) % sides
            bm.faces.new((a[s], a[k], b[k], b[s]))
    if cap0:
        c = add(pts[0] - fr[0][0] * radius_fn(0) * 0.3, attr_fn(0.0, 0.0) if attr_fn else None)
        r = rings[0]
        for s in range(sides):
            bm.faces.new((c, r[(s + 1) % sides], r[s]))
    if cap1:
        c = add(pts[-1] + fr[-1][0] * (tip if tip else radius_fn(1) * 0.3), attr_fn(1.0, 0.0) if attr_fn else None)
        r = rings[-1]
        for s in range(sides):
            bm.faces.new((c, r[s], r[(s + 1) % sides]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if attrs:
        set_attrs(me, attrs)
    smooth(me)
    return me


def bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n):
        t = i / (n - 1)
        u = 1 - t
        out.append(p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3)
    return out


def obj(name, me, m, parent=None, subsurf=0, creature=True):
    o = bpy.data.objects.new(name, me)
    link(o, m, creature)
    if parent is not None:
        o.parent = parent
    if subsurf:
        s = o.modifiers.new("s", "SUBSURF")
        s.levels = s.render_levels = subsurf
    return o


def frame_matrix(a, b, side):
    """Matrix placing a +Z segment from point a to b, local +X roughly up."""
    z = (b - a).normalized()
    x = side.cross(z)
    if x.length < 1e-6:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = a
    return m


# ── node / material helpers ────────────────────────────────────────────────
class NB:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.p = self.nt.nodes.get("Principled BSDF")
        self.out = self.nt.nodes.get("Material Output")

    def n(self, kind, **inputs):
        node = self.nt.nodes.new(kind)
        for k, v in inputs.items():
            if k.startswith("_"):
                setattr(node, k[1:], v)
            else:
                node.inputs[k].default_value = v
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)

    def attr(self, name):
        a = self.n("ShaderNodeAttribute")
        a.attribute_name = name
        return a.outputs["Fac"]

    def coords(self, scale=1.0, kind="Object"):
        tc = self.n("ShaderNodeTexCoord")
        mp = self.n("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale, scale, scale)
        self.l(tc.outputs[kind], mp.inputs["Vector"])
        return mp.outputs["Vector"]

    def val(self, v):
        if isinstance(v, (int, float)):
            node = self.n("ShaderNodeValue")
            node.outputs[0].default_value = v
            return node.outputs[0]
        return v

    def ramp(self, fac, stops):
        r = self.n("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (pos, col) in zip(els, stops):
            e.position = pos
            e.color = (*col, 1) if len(col) == 3 else col
        self.l(fac, r.inputs["Fac"])
        return r.outputs["Color"]

    def maprange(self, val, a, b, c=0.0, d=1.0, clamp=True):
        mr = self.n("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = a
        mr.inputs["From Max"].default_value = b
        mr.inputs["To Min"].default_value = c
        mr.inputs["To Max"].default_value = d
        mr.clamp = clamp
        self.l(val, mr.inputs["Value"])
        return mr.outputs["Result"]

    def math(self, op, a, b=None, clamp=False):
        mt = self.n("ShaderNodeMath")
        mt.operation = op
        mt.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                mt.inputs[i].default_value = v
            else:
                self.l(v, mt.inputs[i])
        return mt.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        mx = self.n("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = blend
        for sock, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, (int, float)):
                mx.inputs[sock].default_value = v
            elif isinstance(v, tuple):
                mx.inputs[sock].default_value = (*v, 1) if len(v) == 3 else v
            else:
                self.l(v, mx.inputs[sock])
        return mx.outputs[2]

    def flerp(self, fac, a, b):
        """Float lerp a + fac * (b - a) (a, b sockets or numbers)."""
        return self.math("ADD", a, self.math("MULTIPLY", fac, self.math("SUBTRACT", b, a)))

    def noise(self, vec, scale, detail=6, rough=0.55, dist=0.0):
        nz = self.n("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = detail
        nz.inputs["Roughness"].default_value = rough
        nz.inputs["Distortion"].default_value = dist
        self.l(vec, nz.inputs["Vector"])
        return nz

    def voronoi(self, vec, scale, feature="F1", rand=1.0):
        v = self.n("ShaderNodeTexVoronoi")
        v.feature = feature
        v.inputs["Scale"].default_value = scale
        v.inputs["Randomness"].default_value = rand
        self.l(vec, v.inputs["Vector"])
        return v

    def bump(self, height, strength, dist=0.1, normal=None):
        b = self.n("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = dist
        self.l(height, b.inputs["Height"])
        if normal is not None:
            self.l(normal, b.inputs["Normal"])
        return b.outputs["Normal"]

    def set(self, name, v):
        if isinstance(v, (int, float)):
            self.p.inputs[name].default_value = v
        elif isinstance(v, tuple):
            sock = self.p.inputs[name]
            n = len(sock.default_value)
            sock.default_value = (*v, 1) if len(v) == 3 and n == 4 else v
        else:
            self.l(v, self.p.inputs[name])

    def emit(self, color, strength):
        """Emission for both the colour pass and the glow pass."""
        self.set("Emission Color", color)
        self.set("Emission Strength", strength)
        EMIT[self.m.name] = (color, strength)

    def done(self):
        if self.m.name not in EMIT:
            EMIT[self.m.name] = None
        return self.m


def ao_dirt(b, col, dist=0.3, lo=0.25, dirt=(0.02, 0.015, 0.012), amount=1.0):
    ao = b.n("ShaderNodeAmbientOcclusion", Distance=dist)
    b.l(col, ao.inputs["Color"])
    f = b.maprange(ao.outputs["AO"], lo, 1.0, 1.0 - amount, 1.0)
    return b.mix(f, dirt, ao.outputs["Color"])


# ── passes ─────────────────────────────────────────────────────────────────
_saved_links = {}


def _surface_input(m):
    out = m.node_tree.nodes.get("Material Output")
    return out.inputs["Surface"]


def set_pass(kind):
    """Switch every material and object between the color, glow and shadow passes."""
    if STATE["pass"] == kind:
        return
    sc = bpy.context.scene
    g = STATE["ground"]
    # restore colour wiring first
    for m in bpy.data.materials:
        if m.name in _saved_links:
            nt = m.node_tree
            src = _saved_links.pop(m.name)
            nt.links.new(src, _surface_input(m))
    for o in CREATURE:
        o.visible_camera = True
    g.hide_render = True
    STATE["world_bg"].inputs[1].default_value = SKY_STRENGTH
    STATE["world_tr"].inputs[1].default_value = TRANS_SKY if kind == "color" else 0.0
    for l in bpy.data.lights:
        if l.name.startswith("core"):
            l["on"] = l.get("on", l.energy if l.energy else 1.0)
        l.energy = {"key": KEY_ENERGY, "bounce": BOUNCE, "rim": RIM}.get(l.name, 0.0)
    if kind == "shadow":
        # only the key light casts the sprite's shadow (no sky occlusion halo)
        g.hide_render = False
        STATE["world_bg"].inputs[1].default_value = 0.0
        for l in bpy.data.lights:
            if l.name in ("bounce", "rim"):
                l.energy = 0.0
        for o in CREATURE:
            o.visible_camera = False
    elif kind == "glow":
        # only the core lights: what they light (rift walls, crystals) is glow
        STATE["world_bg"].inputs[1].default_value = 0.0
        for l in bpy.data.lights:
            l.energy = l["on"] if l.name.startswith("core") else 0.0
        for m in bpy.data.materials:
            if not m.use_nodes or m.name not in EMIT:
                continue
            nt = m.node_tree
            surf = _surface_input(m)
            _saved_links[m.name] = surf.links[0].from_socket
            hold = nt.nodes.new("ShaderNodeHoldout")
            e = EMIT[m.name]
            if m.name in GLOWLIT:
                if GLOWLIT[m.name] is None:          # keep its own shading
                    _saved_links.pop(m.name)
                    continue
                dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
                a = GLOWLIT[m.name]
                dif.inputs["Color"].default_value = (a, a, a, 1)
                nt.links.new(dif.outputs[0], surf)
                continue
            if e is None:
                nt.links.new(hold.outputs[0], surf)
                continue
            col, stren = e
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (1, 1, 1, 1)
            if isinstance(col, tuple):
                em.inputs["Color"].default_value = (*col, 1) if len(col) == 3 else col
            else:
                nt.links.new(col, em.inputs["Color"])
            mixn = nt.nodes.new("ShaderNodeMixShader")
            fac = nt.nodes.new("ShaderNodeMath")
            fac.operation = "MULTIPLY"
            fac.use_clamp = True
            fac.inputs[1].default_value = 1.5
            if isinstance(stren, (int, float)):
                fac.inputs[0].default_value = stren
                em.inputs["Strength"].default_value = stren
            else:
                nt.links.new(stren, fac.inputs[0])
                nt.links.new(stren, em.inputs["Strength"])
            nt.links.new(fac.outputs[0], mixn.inputs[0])
            nt.links.new(hold.outputs[0], mixn.inputs[1])
            nt.links.new(em.outputs[0], mixn.inputs[2])
            nt.links.new(mixn.outputs[0], surf)
    STATE["pass"] = kind


# ── camera / render ────────────────────────────────────────────────────────
def camera(w_tiles, h_tiles, cy, rpx, cx=0.0):
    """Canvas of w x h final tiles whose centre is cy tiles above the origin
    on screen (a point at height z appears z tiles up). Raw px per tile
    horizontally = rpx (vertical is squashed by cos 45)."""
    sc = bpy.context.scene
    co = bpy.data.objects.get("cam")
    if co is None:
        cam = bpy.data.cameras.new("cam")
        co = bpy.data.objects.new("cam", cam)
        sc.collection.objects.link(co)
    cam = co.data
    cam.type = "ORTHO"
    cam.sensor_fit = "HORIZONTAL"
    cam.ortho_scale = w_tiles
    sc.camera = co
    co.rotation_euler = (T, 0, 0)
    up = Vector((0, math.cos(T), math.sin(T)))
    fwd = Vector((0, math.sin(T), -math.cos(T)))
    co.location = up * (cy / SQ2) - fwd * 80 + Vector((cx, 0, 0))
    cam.clip_end = 300
    sc.render.resolution_x = int(round(w_tiles * rpx))
    sc.render.resolution_y = int(round(h_tiles / SQ2 * rpx))
    sc.render.resolution_percentage = 100
    return co


def screen_of(p):
    """Screen offset in tiles (x right, y down) of world point p, the
    Factorio projection: x, and y - z (ground y is south-positive in Factorio,
    Blender +Y is north)."""
    return (p.x, -p.y - p.z)


def render_to(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


# ── Aquilo additions: hulls, crystals, displaced chunks ────────────────────
def hull_mesh(name, pts, attrs_fn=None):
    """Convex hull of points (faceted rock or ice block). attrs_fn(co) -> {attr: v}."""
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if attrs_fn:
        vals = {}
        for v in me.vertices:
            for k, x in attrs_fn(v.co).items():
                vals.setdefault(k, []).append(x)
        set_attrs(me, vals)
    return me


def blob_points(center, size, n, rng, flat=0.0):
    """n points on a lumpy ellipsoid (size = (sx, sy, sz)) for hull_mesh."""
    out = []
    for i in range(n):
        u = rng.uniform(-1, 1)
        a = rng.uniform(0, 2 * math.pi)
        r = math.sqrt(1 - u * u)
        d = Vector((r * math.cos(a), r * math.sin(a), u))
        k = rng.uniform(0.82, 1.0)
        p = Vector((d.x * size[0], d.y * size[1], d.z * size[2])) * k
        if flat and p.z < -size[2] * (1 - flat):
            p.z = -size[2] * (1 - flat)
        out.append(Vector(center) + p)
    return out


def prism_mesh(name, base, axis, radius, length, sides=6, tip=0.35, rng=None, attr=None):
    """A crystal: hexagonal prism from base along axis with a pointed tip
    (tip = share of the length that is the point). attr: name of a 0..1
    attribute running base -> tip."""
    axis = Vector(axis).normalized()
    side = axis.orthogonal().normalized()
    other = axis.cross(side)
    bm = bmesh.new()
    vals = []
    rings = []
    body = length * (1 - tip)
    for k, (h, rr) in enumerate(((0.0, 1.0), (body * 0.5, 1.02), (body, 0.96))):
        ring = []
        for s in range(sides):
            a = 2 * math.pi * s / sides + (0.2 if rng is None else rng.uniform(-0.1, 0.1))
            jit = 1.0 if rng is None else rng.uniform(0.9, 1.1)
            p = Vector(base) + axis * h + (side * math.cos(a) + other * math.sin(a)) * radius * rr * jit
            ring.append(bm.verts.new(p))
            vals.append(h / length)
        rings.append(ring)
    apex = bm.verts.new(Vector(base) + axis * length)
    vals.append(1.0)
    bottom = bm.verts.new(Vector(base) - axis * radius * 0.3)
    vals.append(0.0)
    for r in range(2):
        a, b = rings[r], rings[r + 1]
        for s in range(sides):
            k = (s + 1) % sides
            bm.faces.new((a[s], a[k], b[k], b[s]))
    for s in range(sides):
        bm.faces.new((rings[2][s], rings[2][(s + 1) % sides], apex))
        bm.faces.new((rings[0][(s + 1) % sides], rings[0][s], bottom))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if attr:
        set_attrs(me, {attr: vals})
    return me


def displace(o, tex_kind="VORONOI", size=0.3, strength=0.08, levels=2, mid=0.5, seed_off=(0, 0, 0), simple=False):
    """Subdivide then displace by a procedural texture (faceted rock detail)."""
    if levels:
        s = o.modifiers.new("sub", "SUBSURF")
        s.levels = s.render_levels = levels
        if simple:
            s.subdivision_type = "SIMPLE"
    t = bpy.data.textures.new(o.name + "_d", tex_kind)
    if tex_kind == "VORONOI":
        t.distance_metric = "DISTANCE"
        t.noise_scale = size
        t.weight_1, t.weight_2 = -1.0, 1.0
    else:
        t.noise_scale = size
        if hasattr(t, "noise_depth"):
            t.noise_depth = 3
    d = o.modifiers.new("disp", "DISPLACE")
    d.texture = t
    d.strength = strength
    d.mid_level = mid
    d.texture_coords = "OBJECT"
    return d


def bevel(o, w=0.02, seg=2):
    b = o.modifiers.new("bev", "BEVEL")
    b.width = w
    b.segments = seg
    b.limit_method = "ANGLE"
    return b


# ── Round 6: pearlescent + opal (angle-shifting colour) ────────────────────
# Real view-dependent shading: thin-film interference on the specular (its
# thickness swept by a noise mask so curved surfaces show a sweep of hues),
# and Layer Weight driven ramps (pearl colours that change with the angle
# between the surface and the camera). Every sprite direction is a different
# view, so each facing shows different colours.
PEARL = ("#ff86c0", "#5cf2c6", "#a98cff", "#ffe08a")   # pink, mint, lavender, cream (saturated: they mix over dark)
SPECTRUM = ("#ff5fa8", "#ffd35c", "#6dffb0", "#5fd0ff", "#a77bff")


def fract(b, x):
    return b.math("FRACT", x)


def thin_film(b, v, lo=280.0, hi=720.0, scale=3.0, ior=1.85, distort=1.0):
    """Thin-film interference on the specular; thickness swept by noise."""
    n = b.noise(v, scale, 3, 0.5, distort)
    b.set("Thin Film Thickness", b.maprange(n.outputs["Fac"], 0.3, 0.7, lo, hi))
    b.set("Thin Film IOR", ior)
    return n


def view_x(b):
    """The view direction in the model's own space (x and y summed): the model
    turns under a fixed camera, so this differs per sprite direction even on
    faces seen head-on."""
    geo = b.n("ShaderNodeNewGeometry")
    vt = b.n("ShaderNodeVectorTransform")
    vt.vector_type = "VECTOR"
    vt.convert_from = "WORLD"
    vt.convert_to = "OBJECT"
    b.l(geo.outputs["Incoming"], vt.inputs[0])
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(vt.outputs[0], sep.inputs[0])
    return b.math("ADD", sep.outputs["X"], b.math("MULTIPLY", sep.outputs["Y"], 0.6))


def pearl(b, v, base, strength=0.4, scale=2.5, colours=PEARL, blend=0.45, floor=0.0, view=0.0):
    """Mother-of-pearl: a facing-driven ramp of soft pink / mint / lavender
    (offset by a noise so the bands curve over the shell) mixed over `base`,
    strongest toward grazing angles."""
    lw = b.n("ShaderNodeLayerWeight", Blend=blend)
    facing = lw.outputs["Facing"]
    n = b.noise(v, scale, 2, 0.5, 0.8)
    h = b.math("ADD", b.math("MULTIPLY", facing, 1.7), b.math("MULTIPLY", n.outputs["Fac"], 0.9))
    if view:
        h = b.math("ADD", h, b.math("MULTIPLY", view_x(b), view))
    h = fract(b, h)
    stops = []
    for i, c in enumerate(list(colours) + [colours[0]]):
        stops.append((i / len(colours), hexc(c)))
    ramp = b.ramp(h, stops)
    # the centre of each surface keeps its own (dark) colour; the sheen
    # rises toward grazing angles, like nacre
    # floor: a share of nacre even head-on (surfaces facing the camera)
    edge = b.math("POWER", b.maprange(facing, 0.15, 0.95), 1.3)
    fac = b.math("MULTIPLY", b.math("ADD", floor, b.math("MULTIPLY", edge, 1.0 - floor)), strength)
    return b.mix(fac, base, ramp)


def opal(b, v, base, strength=0.55, scale=9.0):
    """Opal play-of-colour: cells of saturated spectral colour that flash
    with the view angle (cell hue offset by Fresnel) inside the material."""
    vo = b.voronoi(b.mix(0.3, v, b.noise(v, 2.0, 2, 0.5, 1.0).outputs["Color"]), scale, "F1")
    cell = b.n("ShaderNodeSeparateColor")
    b.l(vo.outputs["Color"], cell.inputs[0])
    fr = b.n("ShaderNodeFresnel", IOR=1.45)
    h = fract(b, b.math("ADD", cell.outputs[0], b.math("MULTIPLY", fr.outputs["Fac"], 2.2)))
    stops = [(i / len(SPECTRUM), hexc(c)) for i, c in enumerate(SPECTRUM)] + [(1.0, hexc(SPECTRUM[0]))]
    spec = b.ramp(h, stops)
    # only some cells flash at any angle: a window on (cell value + facing)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.4)
    win = fract(b, b.math("ADD", cell.outputs[1], b.math("MULTIPLY", lw.outputs["Facing"], 1.3)))
    flash = b.math("MULTIPLY", b.maprange(win, 0.45, 0.72), b.maprange(win, 1.0, 0.82))
    flash = b.math("MULTIPLY", b.math("MINIMUM", b.math("MULTIPLY", flash, 4.0), 1.0), strength)
    return b.mix(flash, base, spec), flash


def prism_rim(b, base, strength=0.6, ior=1.5):
    """Prismatic dispersion on edges: a spectral ramp driven by Fresnel, only
    where the surface turns away (silhouettes and bevels)."""
    fr = b.n("ShaderNodeFresnel", IOR=ior)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.15)
    edge = b.maprange(lw.outputs["Fresnel"], 0.35, 0.85)
    h = fract(b, b.math("MULTIPLY", fr.outputs["Fac"], 3.0))
    stops = [(i / len(SPECTRUM), hexc(c)) for i, c in enumerate(SPECTRUM)] + [(1.0, hexc(SPECTRUM[0]))]
    spec = b.ramp(h, stops)
    return b.mix(b.math("MULTIPLY", edge, strength), base, spec)
