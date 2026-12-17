# Copy of dev/blender/gleba/gcommon.py for the Mire Skitterer HD pass (the
# family file stays untouched; edit this copy only).
# Shared Blender helpers for the Gleba cave fauna, round 3 (Mire Stalker,
# Mire Skitterer). 1 Blender unit = 1 tile, ground at z=0, +Y = north.
# Orthographic camera tilted 45 deg; raw renders are squashed by cos 45
# vertically and post.py stretches them back (Factorio's oblique look). The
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
    bg.inputs[0].default_value = (0.50, 0.50, 0.52, 1)
    bg.inputs[1].default_value = 0.3
    STATE["world_bg"] = bg
    # key: vanilla light comes from the top-left (shadows fall east, a little south)
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.3
    sun.angle = math.radians(6)
    sun.color = (1.0, 0.97, 0.92)
    so = bpy.data.objects.new("sun", sun)
    sc.collection.objects.link(so)
    light_dir = Vector((0.72, -0.16, -0.68)).normalized()
    so.rotation_euler = (-light_dir).to_track_quat("Z", "Y").to_euler()
    # cool rim from the back-right keeps the shadow side readable
    fill = bpy.data.lights.new("fill", "SUN")
    fill.energy = 1.5
    fill.angle = math.radians(25)
    fill.color = (0.65, 0.8, 1.0)
    fo = bpy.data.objects.new("fill", fill)
    sc.collection.objects.link(fo)
    fo.rotation_euler = (-Vector((-0.5, -0.6, -0.62)).normalized()).to_track_quat("Z", "Y").to_euler()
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
        """Emission for both the colour pass and the glow pass (plus the jewel
        rim, if the material has one)."""
        rim = getattr(self, "rim", None)
        if rim is not None:
            strength = self.math("ADD", self.val(strength), rim)
        self.set("Emission Color", color)
        self.set("Emission Strength", strength)
        EMIT[self.m.name] = (color, strength)

    def done(self):
        if self.m.name not in EMIT:
            if getattr(self, "rim", None) is not None:
                self.emit((1.0, 1.0, 1.0), 0.0)
            else:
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
    STATE["world_bg"].inputs[1].default_value = 0.3
    for l in bpy.data.lights:
        l.energy = {"sun": 4.3, "fill": 1.5}.get(l.name, l.energy)
    if kind == "shadow":
        g.hide_render = False
        for o in CREATURE:
            o.visible_camera = False
    elif kind == "glow":
        STATE["world_bg"].inputs[1].default_value = 0.0
        for m in bpy.data.materials:
            if not m.use_nodes or m.name not in EMIT:
                continue
            nt = m.node_tree
            surf = _surface_input(m)
            _saved_links[m.name] = surf.links[0].from_socket
            hold = nt.nodes.new("ShaderNodeHoldout")
            e = EMIT[m.name]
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
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.sensor_fit = "HORIZONTAL"
    cam.ortho_scale = w_tiles
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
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


# ── round 6: structural colour (jewel-beetle chameleon, oil slick) ─────────
def jewel(b, mask, color, rough, thick=(240, 620), scale=2.6, metal=0.8, film_ior=1.45, base=None, oil=None, span=1.5, centre=(0.0, 0.0)):
    """Thin-film structural colour on hard chitin. The film thickness varies
    with a noise field and with the viewing angle (Layer Weight facing), so
    colours sweep emerald -> teal -> violet -> copper over curved shells and
    differ per sprite direction. `mask` (0..1) limits it to the plates;
    `color` and `rough` are the material's existing sockets, mixed toward a
    dark structural base and a glossier finish under the mask. `oil` (a mask)
    widens the film range there: an oil-slick sheen on wet patches.
    Returns the new base colour socket (already set)."""
    v = b.coords(1.0)
    nz = b.noise(v, scale, 3, 0.5, 0.8)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.45)
    field = b.math("ADD", b.math("MULTIPLY", nz.outputs["Fac"], 0.4), b.math("MULTIPLY", lw.outputs["Facing"], 0.95))
    # a gradient fixed to the creature (front copper, rear violet, flanks
    # teal): as it turns, a different part faces the camera, so every sprite
    # direction shows a different hue, not just a different sweep
    oc = b.n("ShaderNodeSeparateXYZ")
    b.l(b.n("ShaderNodeTexCoord").outputs["Object"], oc.inputs[0])
    gx = b.math("MULTIPLY", b.math("SUBTRACT", oc.outputs["X"], centre[0]), 0.6 / span)
    gy = b.math("MULTIPLY", b.math("SUBTRACT", oc.outputs["Y"], centre[1]), 0.9 / span)
    field = b.math("ADD", field, b.math("MULTIPLY", b.math("ADD", gx, gy), 0.6))
    t = b.maprange(field, -0.1, 1.7, thick[0], thick[1])
    if oil is not None:
        t_oil = b.maprange(field, 0.2, 1.2, 180, 900)
        t = b.mix(oil, t, t_oil) if False else b.math("ADD", b.math("MULTIPLY", t, b.math("SUBTRACT", 1.0, oil)), b.math("MULTIPLY", t_oil, oil))
    b.set("Thin Film Thickness", b.math("MULTIPLY", t, mask))
    b.set("Thin Film IOR", film_ior)
    b.set("Metallic", b.math("MULTIPLY", mask, metal))
    # the structural base follows the same field: emerald -> teal -> violet ->
    # copper with angle, place on the body and noise; the film adds the sheen
    sweep = b.maprange(field, -0.05, 1.4, 0.0, 1.0)
    base_col = b.ramp(sweep, [(0.08, hexc("#2fae66")), (0.36, hexc("#27a6ae")), (0.64, hexc("#7a5cd6")), (0.92, hexc("#cc7a3c"))])
    c = b.mix(mask, color, base_col)
    b.set("Base Color", c)
    b.set("Roughness", b.mix(mask, rough, b.maprange(nz.outputs["Fac"], 0.2, 0.8, 0.07, 0.17)))
    b.set("Specular IOR Level", 1.0)
    # rim: a faint Fresnel edge glow (lifts the silhouette; in the glow pass it
    # outlines the creature in its own glow colour at dusk)
    fr = b.n("ShaderNodeLayerWeight", Blend=0.3)
    b.rim = b.math("MULTIPLY", b.maprange(fr.outputs["Fresnel"], 0.45, 1.0, 0.0, 0.3), mask)
    return c
