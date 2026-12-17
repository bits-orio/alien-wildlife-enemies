# Arc Wraith HD: render rig and helpers (self-contained; borrows the measured
# vanilla light from hd/cinder-mite/detail.py, see DETAIL-METHOD.md).
#
# Units: 1 Blender unit = 1 GAME tile (the model is built at its in-game size,
# no SIZE multiplier), ground z = 0, +Y north. Camera: orthographic, 45 deg
# down, square pixels, NO vertical stretch (DETAIL-METHOD section 1): a point
# at height z and depth y shows 0.707 * (y + z) tiles up on screen. Raw frames
# are downscaled uniformly by SS. The model turns per direction; the light
# never moves.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix, noise as mnoise

PX = 128          # sheet px per game tile (colour); glow/shadow are resampled in post
SS = 2.0          # raw supersampling, both axes
T = math.radians(45)
SQ2 = math.sqrt(2)

# Vanilla light (measured by the pilot from biter/spitter sheets, corrected
# for the unstretched camera): key from the west at 44.4 deg (shadows fall
# due east, 1.02 tiles per tile of height), a near-hard 2 deg sun, a dim
# neutral sky.
KEY_TOWARD = Vector((-1.02, 0.0, 1.0)).normalized()
KEY_ANGLE = math.radians(2.0)
KEY_ENERGY = 5.0
KEY_COLOR = (1.0, 0.975, 0.94)
SKY_COLOR = (0.72, 0.72, 0.74)
SKY_STRENGTH = 0.28
GLOSS_STRENGTH = 0.5   # what glossy rays see (reflections only)

S = {}


def reset(samples=128):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in (() if os.environ.get("WR_CPU") else ("OPTIX", "CUDA")):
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
    c = sc.cycles
    c.samples = samples
    # crisp: OIDN with albedo + normal guides, accurate prefilter, no DOF,
    # no motion blur (HD-SPEC "Crisp, not soft")
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    try:
        c.denoising_use_gpu = True
    except Exception:
        pass
    sc.render.use_motion_blur = False
    c.max_bounces = 16
    c.glossy_bounces = 6
    c.transmission_bounces = 16
    c.transparent_max_bounces = 24
    c.diffuse_bounces = 3
    c.sample_clamp_indirect = 8.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    sc.render.film_transparent = True
    c.film_transparent_glass = True
    c.film_transparent_roughness = 0.2
    sc.render.use_persistent_data = True
    sc.render.filter_size = 1.2
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    world_setup(sc)
    key = bpy.data.lights.new("Key sun (vanilla, from W 44.4 deg)", "SUN")
    key.energy = KEY_ENERGY
    key.angle = KEY_ANGLE
    key.color = KEY_COLOR
    ko = bpy.data.objects.new("Key sun", key)
    sc.collection.objects.link(ko)
    ko.rotation_euler = KEY_TOWARD.to_track_quat("Z", "Y").to_euler()
    b = bpy.data.lights.new("Ground bounce", "SUN")
    b.energy = 0.25
    b.angle = math.radians(60)
    b.color = (0.86, 0.74, 0.7)
    b.use_shadow = False
    bo = bpy.data.objects.new("Ground bounce", b)
    sc.collection.objects.link(bo)
    bo.rotation_euler = Vector((0.3, -0.2, -1.0)).normalized().to_track_quat("Z", "Y").to_euler()
    # a softbox in the key direction, seen only in reflections: the crisp
    # window highlight that makes glass and coats read as glass
    sb = bpy.data.lights.new("Highlight softbox (reflections only)", "AREA")
    sb.shape = "RECTANGLE"
    sb.size, sb.size_y = 5.0, 3.0
    sb.energy = 4200.0
    sb.color = (1.0, 0.98, 0.95)
    sb.use_shadow = False
    so = bpy.data.objects.new("Highlight softbox", sb)
    sc.collection.objects.link(so)
    so.location = KEY_TOWARD * 12 + Vector((0, -1.5, 0))
    so.rotation_euler = (-so.location).to_track_quat("-Z", "Y").to_euler()
    so.visible_diffuse = False
    so.visible_transmission = False
    so.visible_volume_scatter = False
    so.visible_camera = False
    S["key"], S["bounce"], S["softbox"] = ko, bo, so
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30)
    me = bpy.data.meshes.new("Ground")
    bm.to_mesh(me)
    g = bpy.data.objects.new("Ground (shadow catcher)", me)
    sc.collection.objects.link(g)
    g.is_shadow_catcher = True
    S["ground"] = g
    return sc


def world_setup(sc):
    """Sky for diffuse light: flat neutral grey (vanilla). Glossy rays see a
    structured sky instead (bright zenith, a soft horizon band, dark floor),
    so the glass carries crisp readable reflections, not a flat grey sheen."""
    w = bpy.data.worlds.new("World (vanilla sky)")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    flat = nt.nodes.new("ShaderNodeBackground")
    flat.inputs[0].default_value = (*SKY_COLOR, 1)
    flat.inputs[1].default_value = SKY_STRENGTH
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.03, 0.03, 0.04, 1)
    els[1].position, els[1].color = 1.0, (2.2, 2.25, 2.4, 1)
    for p, c in ((0.42, (0.10, 0.09, 0.11, 1)), (0.52, (1.3, 1.25, 1.3, 1)), (0.6, (0.45, 0.47, 0.55, 1)), (0.85, (1.1, 1.15, 1.3, 1))):
        e = els.new(p)
        e.color = c
    # Generated z of a world direction is 0.5 + 0.5 * dz; the reflections
    # are a little brighter towards the west, where the key light is
    west = nt.nodes.new("ShaderNodeMath")
    west.operation = "MULTIPLY_ADD"
    nt.links.new(sep.outputs["X"], west.inputs[0])
    west.inputs[1].default_value = -0.25
    west.inputs[2].default_value = 0.125
    zz = nt.nodes.new("ShaderNodeMath")
    zz.operation = "ADD"
    nt.links.new(sep.outputs["Z"], zz.inputs[0])
    nt.links.new(west.outputs[0], zz.inputs[1])
    nt.links.new(zz.outputs[0], ramp.inputs[0])
    gloss = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(ramp.outputs[0], gloss.inputs[0])
    gloss.inputs[1].default_value = GLOSS_STRENGTH
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Glossy Ray"], mix.inputs[0])
    nt.links.new(flat.outputs[0], mix.inputs[1])
    nt.links.new(gloss.outputs[0], mix.inputs[2])
    strength = nt.nodes.new("ShaderNodeAddShader")   # placeholder to keep a handle
    nt.nodes.remove(strength)
    scale = nt.nodes.new("ShaderNodeMixShader")       # mix with black = strength
    black = nt.nodes.new("ShaderNodeBackground")
    black.inputs[0].default_value = (0, 0, 0, 1)
    nt.links.new(black.outputs[0], scale.inputs[1])
    nt.links.new(mix.outputs[0], scale.inputs[2])
    scale.inputs[0].default_value = 1.0
    nt.links.new(scale.outputs[0], out.inputs[0])
    S["sky_mix"] = scale


def set_sky(k):
    S["sky_mix"].inputs[0].default_value = 1.0 if k > 0 else 0.0


def camera(w_tiles, h_tiles, center_up, cx=0.0, name="Factorio camera"):
    """w, h, center_up, cx in SCREEN tiles (h and center_up already include
    the 0.707 factor of the 45 deg view)."""
    sc = bpy.context.scene
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    co = bpy.data.objects.new(name, cam)
    sc.collection.objects.link(co)
    sc.camera = co
    co.rotation_euler = (T, 0, 0)
    up = Vector((0, math.cos(T), math.sin(T)))
    fwd = Vector((0, math.sin(T), -math.cos(T)))
    co.location = up * center_up - fwd * 40 + Vector((cx, 0, 0))
    cam.clip_end = 200
    cam.ortho_scale = max(w_tiles, h_tiles)
    cam.sensor_fit = "AUTO"
    sc.render.resolution_x = int(round(w_tiles * PX * SS))
    sc.render.resolution_y = int(round(h_tiles * PX * SS))
    sc.render.resolution_percentage = 100
    S["cam"] = co
    return {"w": w_tiles, "h": h_tiles, "up": center_up, "cx": cx, "px": PX, "ss": SS}


# ── objects ────────────────────────────────────────────────────────────────
def link(o, m=None, parent=None):
    bpy.context.scene.collection.objects.link(o)
    if m is not None and o.data is not None:
        for mm in (m if isinstance(m, (list, tuple)) else [m]):
            o.data.materials.append(mm)
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Identity(4)
    return o


def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    return link(o, None, parent)


def mesh_obj(name, bm, m=None, parent=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return link(bpy.data.objects.new(name, me), m, parent)


def catmull(pts, n):
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    segs = len(pts) - 1
    for i in range(n):
        u = i / (n - 1) * segs
        k = min(int(u), segs - 1)
        t = u - k
        p0, p1, p2, p3 = P[k], P[k + 1], P[k + 2], P[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    return out


def frames_along(path, up=Vector((0, 0, 1))):
    """Parallel-transport frames (side, normal) along a polyline."""
    out = []
    n = len(path)
    side = None
    for i, p in enumerate(path):
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)])
        if tan.length < 1e-9:
            tan = Vector((0, 0, -1))
        tan.normalize()
        if side is None:
            side = tan.cross(up)
            if side.length < 1e-4:
                side = tan.cross(Vector((0, 1, 0)))
        side = (side - tan * side.dot(tan))
        if side.length < 1e-6:
            side = tan.orthogonal()
        side.normalize()
        out.append((tan, side, side.cross(tan).normalized()))
    return out


class Tube:
    """A swept tube with a fixed vertex count, re-posed in place per frame.
    radius(t, a) -> r (a = angle round the section); flat squashes the
    normal axis (ribbons). UV: u round, v along (0..1)."""

    def __init__(self, name, n, sides, m=None, parent=None, cap=True, uv_v=1.0):
        self.n, self.sides = n, sides
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        vs = [[bm.verts.new((0, 0, 0)) for k in range(sides)] for i in range(n)]
        for i in range(n - 1):
            for k in range(sides):
                f = bm.faces.new((vs[i][k], vs[i][(k + 1) % sides], vs[i + 1][(k + 1) % sides], vs[i + 1][k]))
                for lp, (uu, vv) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                    lp[uvl].uv = (uu / sides, vv / (n - 1) * uv_v)
        if cap:
            bm.faces.new(list(reversed(vs[0])))
            bm.faces.new(vs[-1])
        self.o = mesh_obj(name, bm, m, parent)

    def pose(self, path, radius, flat=1.0, twist=0.0, up=Vector((0, 0, 1))):
        me = self.o.data
        fr = frames_along(path, up)
        n, sides = self.n, self.sides
        co = [0.0] * (n * sides * 3)
        for i in range(n):
            p = path[i]
            tan, side, nrm = fr[i]
            t = i / (n - 1)
            for k in range(sides):
                a = 2 * math.pi * k / sides + twist * t
                r = radius(t, a) if callable(radius) else radius
                q = p + side * (math.cos(a) * r) + nrm * (math.sin(a) * r * flat)
                j = (i * sides + k) * 3
                co[j], co[j + 1], co[j + 2] = q.x, q.y, q.z
        me.vertices.foreach_set("co", co)
        me.update()


class Multi:
    """Many thin tubes in one mesh object (bolts, veins): fixed slots, each
    posed per frame or collapsed to nothing when unused."""

    def __init__(self, name, slots, n, sides, m=None, parent=None):
        self.slots, self.n, self.sides = slots, n, sides
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        for s in range(slots):
            vs = [[bm.verts.new((0, 0, 0)) for k in range(sides)] for i in range(n)]
            for i in range(n - 1):
                for k in range(sides):
                    f = bm.faces.new((vs[i][k], vs[i][(k + 1) % sides], vs[i + 1][(k + 1) % sides], vs[i + 1][k]))
                    for lp, (uu, vv) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                        lp[uvl].uv = (uu / sides, vv / (n - 1))
            bm.faces.new(list(reversed(vs[0])))
            bm.faces.new(vs[-1])
        self.o = mesh_obj(name, bm, m, parent)
        self.co = [0.0] * (slots * n * sides * 3)

    def begin(self):
        self.co = [0.0] * (self.slots * self.n * self.sides * 3)
        self.used = 0

    def add(self, path, r0, r1=None):
        """path: n points (resampled if needed); radius tapers r0 -> r1."""
        if self.used >= self.slots:
            return
        if len(path) != self.n:
            path = resample(path, self.n)
        r1 = r0 if r1 is None else r1
        fr = frames_along(path)
        base = self.used * self.n * self.sides * 3
        for i in range(self.n):
            t = i / (self.n - 1)
            r = r0 + (r1 - r0) * t
            tan, side, nrm = fr[i]
            for k in range(self.sides):
                a = 2 * math.pi * k / self.sides
                q = path[i] + side * (math.cos(a) * r) + nrm * (math.sin(a) * r)
                j = base + (i * self.sides + k) * 3
                self.co[j], self.co[j + 1], self.co[j + 2] = q.x, q.y, q.z
        self.used += 1

    def end(self):
        me = self.o.data
        me.vertices.foreach_set("co", self.co)
        me.update()


def resample(path, n):
    """Polyline -> n points evenly spaced by arc length."""
    path = [Vector(p) for p in path]
    d = [0.0]
    for i in range(1, len(path)):
        d.append(d[-1] + (path[i] - path[i - 1]).length)
    L = d[-1] or 1e-9
    out = []
    j = 0
    for i in range(n):
        s = L * i / (n - 1)
        while j < len(path) - 2 and d[j + 1] < s:
            j += 1
        seg = (d[j + 1] - d[j]) or 1e-9
        out.append(path[j].lerp(path[j + 1], (s - d[j]) / seg))
    return out


# ── node builder ───────────────────────────────────────────────────────────
class NB:
    def __init__(self, m):
        self.m = m
        self.nt = m.node_tree
        self.bsdf = self.nt.nodes["Principled BSDF"]
        self.out = self.nt.nodes["Material Output"]

    def n(self, kind, inputs=None, **props):
        node = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            if hasattr(v, "is_output") or hasattr(v, "links"):
                self.l(v, node.inputs[k])
            else:
                node.inputs[k].default_value = v
        return node

    def l(self, a, b):
        if hasattr(a, "outputs"):
            a = a.outputs[0]
        self.nt.links.new(a, b)

    def val(self, v):
        node = self.n("ShaderNodeValue")
        node.outputs[0].default_value = v
        return node.outputs[0]

    def math(self, op, a, b=None, clamp=False):
        node = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                node.inputs[i].default_value = x
            else:
                self.l(x, node.inputs[i])
        return node.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)

    def lerp(self, f, a, b):
        return self.add(a, self.mul(f, self.sub(b, a)) if not isinstance(b, (int, float)) or not isinstance(a, (int, float)) else self.mul(f, b - a))

    def maprange(self, v, a, b, c=0.0, d=1.0, clamp=True, smooth=False):
        node = self.n("ShaderNodeMapRange", clamp=clamp)
        if smooth:
            node.interpolation_type = "SMOOTHSTEP"
        self.l(v, node.inputs["Value"])
        node.inputs["From Min"].default_value = a
        node.inputs["From Max"].default_value = b
        node.inputs["To Min"].default_value = c
        node.inputs["To Max"].default_value = d
        return node.outputs["Result"]

    def rgb(self, c):
        node = self.n("ShaderNodeRGB")
        node.outputs[0].default_value = (*c[:3], 1)
        return node.outputs[0]

    def mixc(self, f, a, b):
        node = self.n("ShaderNodeMix", data_type="RGBA")
        self.l(f, node.inputs["Factor"]) if not isinstance(f, (int, float)) else None
        if isinstance(f, (int, float)):
            node.inputs["Factor"].default_value = f
        for sock, x in ((node.inputs[6], a), (node.inputs[7], b)):
            if isinstance(x, (tuple, list)):
                sock.default_value = (*x[:3], 1)
            else:
                self.l(x, sock)
        return node.outputs[2]

    def ramp(self, fac, stops):
        node = self.n("ShaderNodeValToRGB")
        self.l(fac, node.inputs[0])
        els = node.color_ramp.elements
        els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1)
        els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1)
        for p, c in stops[1:-1]:
            e = els.new(p)
            e.color = (*c, 1)
        return node.outputs[0]

    def noise(self, vec, scale, detail=3.0, rough=0.5, distort=0.0):
        node = self.n("ShaderNodeTexNoise")
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = rough
        node.inputs["Distortion"].default_value = distort
        if vec is not None:
            self.l(vec, node.inputs["Vector"])
        return node

    def coord(self, kind="Object"):
        return self.n("ShaderNodeTexCoord").outputs[kind]

    def attr(self, name):
        return self.n("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]

    def set(self, name, x):
        sock = self.bsdf.inputs[name]
        if isinstance(x, (int, float)):
            sock.default_value = x
        elif isinstance(x, (tuple, list)):
            sock.default_value = (*x[:3], 1) if len(sock.default_value) == 4 else tuple(x)
        else:
            self.l(x, sock)


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, NB(m)


# ── passes ─────────────────────────────────────────────────────────────────
def configure_pass(kind, samples, camera_objs, shadow_objs):
    """kind: color | shadow | glowcalm | glowmad. camera_objs: objects the
    camera sees in this layer; shadow_objs: objects that cast the shadow."""
    sc = bpy.context.scene
    sc.cycles.samples = samples
    S["pass"] = kind
    ground = S["ground"]
    glow = kind.startswith("glow")
    for o in bpy.data.objects:
        if o.type in ("CAMERA", "LIGHT") or o is ground:
            continue
        if kind == "shadow":
            o.hide_render = o not in shadow_objs
            o.visible_camera = False
        else:
            o.hide_render = o not in camera_objs and o not in S.get("holdouts", ())
            o.visible_camera = True
    ground.hide_render = kind != "shadow"
    S["key"].hide_render = glow
    S["bounce"].hide_render = glow or kind == "shadow"
    S["softbox"].hide_render = glow or kind == "shadow"
    set_sky(0.0 if (glow or kind == "shadow") else SKY_STRENGTH)
    sc.render.film_transparent = not glow


def render_to(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t
