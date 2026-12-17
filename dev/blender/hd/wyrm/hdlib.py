# Helpers for the HD Magma Wyrm (dev/blender/hd/wyrm/wyrm_hd.py).
# Scene and rig after DETAIL-METHOD.md (vanilla-measured light), meshes
# built in Python with per-vertex attributes the materials read, a small
# node builder for materials.
#
# Units: 1 Blender unit = 1 tile, +Y north (Factorio orientation 0), ground
# z = 0. Camera: orthographic, pitched 45 deg, square pixels, NO stretch (as
# vanilla art, DETAIL-METHOD.md section 1): a point at height z shows 0.707 z
# up, ground depth is x0.707 too. Raw frames are scaled uniformly.
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, noise

# ── vanilla light (DETAIL-METHOD.md section 1) ───────────────────────────────
KEY_TOWARD = Vector((-1.02, 0.0, 1.0)).normalized()   # direction TO the sun: from the west, 44.4 deg
KEY_ANGLE = math.radians(2.0)
KEY_ENERGY = 5.0
KEY_COLOR = (1.0, 0.975, 0.94)
SKY_COLOR = (0.72, 0.72, 0.74)
SKY_STRENGTH = 0.22
BOUNCE = 0.25
RIM_TOWARD = Vector((0.75, 0.55, 0.38)).normalized()  # faint cool rim from behind right
RIM = 0.9
T = math.radians(45)

STATE = {}


def setup_scene(samples=96):
    bpy.ops.wm.read_factory_settings(use_empty=True)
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
    sc.cycles.adaptive_threshold = 0.01
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    sc.cycles.denoising_prefilter = "ACCURATE"
    sc.render.film_transparent = True
    sc.render.use_motion_blur = False
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 3
    sc.cycles.transparent_max_bounces = 4
    sc.render.film_transparent = True
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    world = bpy.data.worlds.new("Sky")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*SKY_COLOR, 1)
    bg.inputs[1].default_value = SKY_STRENGTH
    STATE["sky"] = bg
    key = bpy.data.lights.new("Key sun", "SUN")
    key.energy = KEY_ENERGY
    key.angle = KEY_ANGLE
    key.color = KEY_COLOR
    ko = bpy.data.objects.new("Key sun", key)
    sc.collection.objects.link(ko)
    ko.rotation_euler = KEY_TOWARD.to_track_quat("Z", "Y").to_euler()
    b = bpy.data.lights.new("Ground bounce", "SUN")
    b.energy = BOUNCE
    b.angle = math.radians(60)
    b.color = (0.9, 0.72, 0.6)
    bo = bpy.data.objects.new("Ground bounce", b)
    sc.collection.objects.link(bo)
    bo.rotation_euler = Vector((0.3, -0.2, -1.0)).normalized().to_track_quat("Z", "Y").to_euler()
    rl = bpy.data.lights.new("Rim", "SUN")
    rl.energy = RIM
    rl.angle = math.radians(8)
    rl.color = (0.82, 0.88, 1.0)
    ro = bpy.data.objects.new("Rim", rl)
    sc.collection.objects.link(ro)
    ro.rotation_euler = RIM_TOWARD.to_track_quat("Z", "Y").to_euler()
    STATE.update(key=key, bounce=b, rim=rl, key_obj=ko, bounce_obj=bo)
    me = bpy.data.meshes.new("Ground")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=40)
    bm.to_mesh(me)
    bm.free()
    ground = bpy.data.objects.new("Ground", me)
    sc.collection.objects.link(ground)
    gm = bpy.data.materials.new("Ground (Vulcanus basalt)")
    gm.use_nodes = True
    gp = gm.node_tree.nodes.get("Principled BSDF")
    gp.inputs["Base Color"].default_value = (0.07, 0.062, 0.058, 1)
    gp.inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gm)
    STATE["ground"] = ground
    return sc


def pass_lights(kind):
    """colour: key + bounce + sky; glow: none; shadow: key only."""
    STATE["key"].energy = KEY_ENERGY
    STATE["bounce"].energy = BOUNCE if kind == "colour" else 0.0
    STATE["rim"].energy = RIM if kind == "colour" else 0.0
    STATE["sky"].inputs[1].default_value = SKY_STRENGTH if kind == "colour" else 0.0
    STATE["key_obj"].hide_render = kind == "glow"


def camera(sc, w, h, cu, px, east=0.0, name="Factorio camera"):
    """Ortho camera at the game's tilt framing w x h screen tiles, its centre
    cu screen tiles above the ground origin, east tiles east. Raw image:
    w*px by h*px, square pixels (no stretch)."""
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    co = bpy.data.objects.new(name, cam)
    sc.collection.objects.link(co)
    sc.camera = co
    co.rotation_euler = (T, 0, 0)
    up = Vector((0, math.cos(T), math.sin(T)))
    fwd = Vector((0, math.sin(T), -math.cos(T)))
    co.location = up * cu - fwd * 40 + Vector((east, 0, 0))
    cam.ortho_scale = max(w, h)
    cam.clip_end = 200
    sc.render.resolution_x = int(round(w * px))
    sc.render.resolution_y = int(round(h * px))
    sc.render.resolution_percentage = 100
    return co


# ── meshes ──────────────────────────────────────────────────────────────────
def smoothstep(a, b, x):
    if a == b:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def link(o, mat=None, parent=None, coll=None):
    (coll or bpy.context.scene.collection).objects.link(o)
    if mat is not None:
        o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def set_attrs(me, attrs):
    for name, vals in attrs.items():
        a = me.attributes.get(name) or me.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)


def crack_field(p, freq, seed=0.0, warp=0.25):
    """Voronoi crack distance at p: (edge distance in units, cell hash)."""
    q = Vector(p) * freq + Vector((seed, seed * 1.7, seed * 0.3))
    w = Vector((noise.noise(q * 0.5 + Vector((3.1, 0, 0))), noise.noise(q * 0.5 + Vector((0, 5.3, 0))),
                noise.noise(q * 0.5 + Vector((0, 0, 7.7)))))
    d, pts = noise.voronoi(q + w * warp, distance_metric="DISTANCE")
    c = pts[0]
    h = (math.sin(c.x * 12.9898 + c.y * 78.233 + c.z * 37.719) * 43758.5453) % 1.0
    return (d[1] - d[0]) * 0.5 / freq, h


def patch(name, nu, nv, fn, outward, disp=None, mat=None, parent=None, thick=0.0, bevel=0.0,
          bevel_angle=40, smooth=True):
    """An open surface over u, v in [0, 1]: fn(u, v) -> (Vector, attrs).
    outward(p) gives a rough outward direction (normals are flipped to agree).
    'edge' (distance along the surface to the patch border) is added to the
    attrs before disp(p, n, attrs) -> (offset along n, extra attrs) runs.
    Then solidify inward and bevel."""
    P, A = [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            p, at = fn(i / nu, j / nv)
            P.append(Vector(p))
            A.append(dict(at))
    W = nu + 1
    idx = lambda i, j: j * W + i
    # border distance (chamfer, two sweeps each way)
    INF = 1e9
    dist = [0.0 if (i in (0, nu) or j in (0, nv)) else INF for j in range(nv + 1) for i in range(nu + 1)]
    nb = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))
    order = [(i, j) for j in range(nv + 1) for i in range(nu + 1)]
    for _ in range(2):
        for seq in (order, order[::-1]):
            for (i, j) in seq:
                k = idx(i, j)
                for di, dj in nb:
                    ii, jj = i + di, j + dj
                    if 0 <= ii <= nu and 0 <= jj <= nv:
                        kk = idx(ii, jj)
                        d = dist[kk] + (P[kk] - P[k]).length
                        if d < dist[k]:
                            dist[k] = d
    # normals by central differences
    Nn = []
    flip_votes = 0
    for j in range(nv + 1):
        for i in range(nu + 1):
            du = P[idx(min(i + 1, nu), j)] - P[idx(max(i - 1, 0), j)]
            dv = P[idx(i, min(j + 1, nv))] - P[idx(i, max(j - 1, 0))]
            n = du.cross(dv)
            n = n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))
            Nn.append(n)
    for k in range(0, len(P), max(1, len(P) // 50)):
        flip_votes += 1 if Nn[k].dot(outward(P[k])) < 0 else -1
    flip = flip_votes > 0
    if flip:
        Nn = [-n for n in Nn]
    for k in range(len(P)):
        A[k]["edge"] = dist[k]
    if disp:
        for k in range(len(P)):
            off, extra = disp(P[k], Nn[k], A[k])
            P[k] = P[k] + Nn[k] * off
            A[k].update(extra)
    faces = []
    for j in range(nv):
        for i in range(nu):
            f = (idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1))
            faces.append(f[::-1] if flip else f)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in P], [], faces)
    keys = set()
    for a in A:
        keys.update(a.keys())
    set_attrs(me, {k: [a.get(k, 0.0) for a in A] for k in keys})
    if smooth:
        me.shade_smooth()
    o = link(bpy.data.objects.new(name, me), mat, parent)
    if thick:
        s = o.modifiers.new("Solidify", "SOLIDIFY")
        s.thickness = thick
        s.offset = -1.0
        s.use_even_offset = False
        s.use_quality_normals = True
        s.use_rim = True
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width = bevel
        b.segments = 2
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(bevel_angle)
    return o


def prism(bm, a, b, r0, r1, sides=6, rot=0.0, jitter=0.0, rng=None, cap_chip=0.0):
    """A hexagonal (sides) column from a to b, radius r0 at a, r1 at b; the
    far cap is chipped (its rim verts pushed along the axis by up to
    cap_chip) so column ends read broken. Returns the new verts."""
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    e1 = ax.cross(ref).normalized()
    e2 = ax.cross(e1).normalized()
    rng = rng or random.Random(0)
    rings = []
    for (c, r, chip) in ((a, r0, 0.0), (b, r1, cap_chip)):
        ring = []
        for k in range(sides):
            t = rot + 2 * math.pi * k / sides
            rr = r * (1 + rng.uniform(-jitter, jitter))
            p = c + (e1 * math.cos(t) + e2 * math.sin(t)) * rr
            if chip:
                p = p - ax * rng.uniform(0, chip)
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for k in range(sides):
        kk = (k + 1) % sides
        bm.faces.new((rings[0][k], rings[0][kk], rings[1][kk], rings[1][k]))
    bm.faces.new(list(reversed(rings[0])))
    cb = bm.verts.new(b - ax * (cap_chip * 0.3 if cap_chip else 0.0))
    for k in range(sides):
        kk = (k + 1) % sides
        bm.faces.new((rings[1][k], rings[1][kk], cb))
    return rings[0] + rings[1] + [cb]


def ellipsoid(bm, c, size, seg=(16, 10)):
    r = bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=1.0)
    for v in r["verts"]:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) + Vector(c)
    return r["verts"]


def ico(bm, c, size, sub=2, rot=None):
    r = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    M = rot or Matrix.Identity(3)
    for v in r["verts"]:
        v.co = M @ Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) + Vector(c)
    return r["verts"]


def tube_bm(bm, pts, radius, seg=12, flat=1.0, cap=True, up=Vector((0, 0, 1)), twist=0.0):
    """A swept tube; radius(t) -> r, flat squashes the section vertically."""
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        t = i / (n - 1)
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(up)
        side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
        nup = side.cross(d).normalized()
        r = radius(t)
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg + twist
            ring.append(bm.verts.new(p + side * (math.cos(a) * r) + nup * (math.sin(a) * r * flat)))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(seg):
            kk = (k + 1) % seg
            bm.faces.new((rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        tip = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * radius(1.0) * 0.5)
        for k in range(seg):
            bm.faces.new((rings[-1][k], rings[-1][(k + 1) % seg], tip))
    return rings


def bm_object(name, bm, mat=None, parent=None, smooth=True, attrs=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if attrs:
        set_attrs(me, attrs(me))
    if smooth:
        me.shade_smooth()
    return link(bpy.data.objects.new(name, me), mat, parent)


def catmull(ctrl, n):
    ctrl = [Vector(c) for c in ctrl]
    pts = []
    for i in range(len(ctrl) - 1):
        p0 = ctrl[max(i - 1, 0)]; p1 = ctrl[i]; p2 = ctrl[i + 1]; p3 = ctrl[min(i + 2, len(ctrl) - 1)]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            pts.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    pts.append(ctrl[-1])
    return pts


def bake(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    return o


def displace_mod(o, scale, strength, kind="CLOUDS", depth=2):
    tex = bpy.data.textures.new(o.name + " disp", kind)
    tex.noise_scale = scale
    if kind == "CLOUDS":
        tex.noise_basis = "IMPROVED_PERLIN"
        tex.noise_depth = depth
    m = o.modifiers.new("Displace", "DISPLACE")
    m.texture = tex
    m.strength = strength
    m.mid_level = 0.5
    m.texture_coords = "GLOBAL"
    return m


# ── node builder ────────────────────────────────────────────────────────────
class NB:
    def __init__(self, name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        self.m = m
        self.nt = m.node_tree
        self.N, self.L = self.nt.nodes, self.nt.links
        self.p = self.N.get("Principled BSDF")
        self.out = self.N.get("Material Output")

    def n(self, kind, **inputs):
        node = self.N.new(kind)
        for k, v in inputs.items():
            self.put(node.inputs[k], v)
        return node

    def put(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = (*v, 1.0) if len(v) == 3 and len(sock.default_value) == 4 else v
        else:
            self.L.new(v, sock)

    def set(self, name, v):
        self.put(self.p.inputs[name], v)

    def math(self, op, a, b=None, clamp=False):
        node = self.N.new("ShaderNodeMath")
        node.operation = op
        node.use_clamp = clamp
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return node.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def mul(self, a, b, clamp=False): return self.math("MULTIPLY", a, b, clamp)
    def sub(self, a, b, clamp=False): return self.math("SUBTRACT", a, b, clamp)
    def mx(self, a, b): return self.math("MAXIMUM", a, b)
    def mn(self, a, b): return self.math("MINIMUM", a, b)
    def inv(self, a): return self.math("SUBTRACT", 1.0, a, True)

    def mr(self, v, a, b, c=0.0, d=1.0, smooth=False):
        node = self.N.new("ShaderNodeMapRange")
        if smooth:
            node.interpolation_type = "SMOOTHSTEP"
        node.clamp = True
        node.inputs["From Min"].default_value = a
        node.inputs["From Max"].default_value = b
        node.inputs["To Min"].default_value = c
        node.inputs["To Max"].default_value = d
        self.put(node.inputs["Value"], v)
        return node.outputs["Result"]

    def mix(self, a, b, fac):
        node = self.N.new("ShaderNodeMix")
        node.data_type = "RGBA"
        node.clamp_factor = True
        self.put(node.inputs[0], fac)
        self.put(node.inputs[6], a)
        self.put(node.inputs[7], b)
        return node.outputs[2]

    def fmix(self, a, b, fac):
        node = self.N.new("ShaderNodeMix")
        node.data_type = "FLOAT"
        node.clamp_factor = True
        self.put(node.inputs[0], fac)
        self.put(node.inputs[2], a)
        self.put(node.inputs[3], b)
        return node.outputs[0]

    def cmul(self, a, b):
        node = self.N.new("ShaderNodeMix")
        node.data_type = "RGBA"
        node.blend_type = "MULTIPLY"
        node.inputs[0].default_value = 1.0
        self.put(node.inputs[6], a)
        self.put(node.inputs[7], b)
        return node.outputs[2]

    def ramp(self, fac, stops):
        r = self.N.new("ShaderNodeValToRGB")
        cr = r.color_ramp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for el, (pos, col) in zip(cr.elements, stops):
            el.position = pos
            el.color = (*col, 1)
        self.put(r.inputs["Fac"], fac)
        return r.outputs["Color"]

    def coords(self, seed, scale=1.0, kind="Object"):
        tc = self.N.new("ShaderNodeTexCoord")
        mp = self.N.new("ShaderNodeMapping")
        r = random.Random(seed)
        mp.inputs["Location"].default_value = (r.uniform(-50, 50), r.uniform(-50, 50), r.uniform(-50, 50))
        mp.inputs["Scale"].default_value = (scale, scale, scale)
        self.L.new(tc.outputs[kind], mp.inputs["Vector"])
        return mp.outputs["Vector"]

    def noise(self, vec, scale, detail=3.0, rough=0.55, distortion=0.0):
        node = self.n("ShaderNodeTexNoise", Scale=scale, Detail=detail, Roughness=rough, Distortion=distortion)
        self.L.new(vec, node.inputs["Vector"])
        return node.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1", out="Distance", randomness=1.0):
        node = self.N.new("ShaderNodeTexVoronoi")
        node.feature = feature
        node.inputs["Scale"].default_value = scale
        node.inputs["Randomness"].default_value = randomness
        self.L.new(vec, node.inputs["Vector"])
        return node.outputs[out]

    def attr(self, name, kind="GEOMETRY", out="Fac"):
        node = self.N.new("ShaderNodeAttribute")
        node.attribute_type = kind
        node.attribute_name = name
        return node.outputs[out]

    def up(self):
        geo = self.N.new("ShaderNodeNewGeometry")
        sep = self.N.new("ShaderNodeSeparateXYZ")
        self.L.new(geo.outputs["Normal"], sep.inputs[0])
        return sep.outputs["Z"]

    def ao(self, dist, inside=False, samples=8):
        node = self.N.new("ShaderNodeAmbientOcclusion")
        node.samples = samples
        node.inside = inside
        node.inputs["Distance"].default_value = dist
        return node.outputs["AO"]

    def bevel_edge(self, radius=0.02, samples=6):
        """0 on flat faces, toward 1 on hard edges (Bevel node normal against
        the true normal); also returns the bevelled normal."""
        bv = self.N.new("ShaderNodeBevel")
        bv.samples = samples
        bv.inputs["Radius"].default_value = radius
        geo = self.N.new("ShaderNodeNewGeometry")
        dot = self.N.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        self.L.new(bv.outputs["Normal"], dot.inputs[0])
        self.L.new(geo.outputs["Normal"], dot.inputs[1])
        return self.mr(dot.outputs["Value"], 0.985, 0.8), bv

    def bump(self, height, strength, distance, normal=None):
        b = self.n("ShaderNodeBump", Strength=strength, Distance=distance)
        self.put(b.inputs["Height"], height)
        if normal is not None:
            self.L.new(normal, b.inputs["Normal"])
        return b.outputs["Normal"]
