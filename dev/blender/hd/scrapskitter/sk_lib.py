# Scrap Skitter HD toolkit: a copy of dev/blender/fulgora/fl3_lib.py (round 3)
# with the vanilla-matched light rig of DETAIL-METHOD.md (key from the west at
# 34.8 deg, 2 deg sun, dim neutral sky, faint warm bounce), a camera with a
# free raw density (cinder ccommon convention: canvas.txt) and an 'edge'
# attribute for plate borders. Original header follows.
# Round-3 Blender toolkit for the Fulgora fauna (Diggy Space Age v2 spike).
# 1 Blender unit = 1 tile, ground at z=0, entity origin at (0,0,0), forward
# (Factorio north, direction 0) = +Y. Orthographic camera tilted 45 deg; the
# frames are rendered squashed and fl3_post.py stretches them back (the
# Factorio oblique look). The model is rotated per direction, never the
# camera, so the key light stays top-left like vanilla.
#
# Passes: color (lit model), shadow (shadow catcher only), glow (lights off,
# world black: only emission and the light it throws on nearby surfaces).
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler, Quaternion, noise as mnoise

PX = 64
SS = 1.5
T = math.radians(45)
SQ2 = math.sqrt(2)
HERE = os.path.dirname(os.path.abspath(__file__))
GLYPHS = os.path.join(HERE, "glyphs.png")


# ── scene ──────────────────────────────────────────────────────────────────
def reset(samples=128):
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
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPTIX"
    except Exception:
        pass
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.cycles.transparent_max_bounces = 16
    sc.cycles.sample_clamp_indirect = 6.0
    sc.render.film_transparent = True
    sc.cycles.film_transparent_glass = True
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = float(os.environ.get("FL_EXPOSURE", "0"))
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*SKY_COLOR, 1)
    bg.inputs[1].default_value = SKY_STRENGTH
    S["world_bg"] = bg
    key = bpy.data.lights.new("key", "SUN")
    key.energy = KEY_ENERGY
    key.angle = KEY_ANGLE
    key.color = KEY_COLOR
    ko = bpy.data.objects.new("key", key)
    sc.collection.objects.link(ko)
    ko.rotation_euler = KEY_TOWARD.to_track_quat("Z", "Y").to_euler()
    b = bpy.data.lights.new("bounce", "SUN")
    b.energy = BOUNCE
    b.angle = math.radians(60)
    b.color = (0.86, 0.74, 0.7)
    b.use_shadow = False
    bo = bpy.data.objects.new("bounce", b)
    sc.collection.objects.link(bo)
    bo.rotation_euler = Vector((0.3, -0.2, -1.0)).normalized().to_track_quat("Z", "Y").to_euler()
    # faint cool rim from behind (north-east), no shadow: separates the
    # shadow-side silhouette from dark ground (HD-SPEC "strongly 3D")
    r = bpy.data.lights.new("rim", "SUN")
    r.energy = RIM
    r.angle = math.radians(10)
    r.color = (0.78, 0.84, 1.0)
    r.use_shadow = False
    ro = bpy.data.objects.new("rim", r)
    sc.collection.objects.link(ro)
    ro.rotation_euler = Vector((0.75, 0.9, 0.45)).normalized().to_track_quat("Z", "Y").to_euler()
    S["lights"] = [ko, bo, ro]
    S["key"], S["bounce"], S["rim"] = key, b, r
    ground = add_box("ground", (40, 40, 0.02), (0, 0, -0.01))
    ground.is_shadow_catcher = True
    return sc


S = {}
# vanilla light, measured by the Cinder Mite pilot (HD-SPEC.md, corrected for
# the unstretched camera: shadows 1.02 tiles east per tile of height)
KEY_TOWARD = Vector((-1.02, 0.0, 1.0)).normalized()   # direction TO the light (44.4 deg, unstretched camera; HD-SPEC)
KEY_ANGLE = math.radians(2.0)
KEY_ENERGY = 5.0
KEY_COLOR = (1.0, 0.975, 0.94)
SKY_COLOR = (0.72, 0.72, 0.74)
SKY_STRENGTH = 0.28
BOUNCE = 0.25
RIM = 0.7


def camera_c(w_tiles, h_tiles, cy, rpx, cx=0.0):
    """Canvas w tiles wide, h/sqrt2 tiles tall on screen (h in the old
    stretched units, as canvas.txt and sk_cpost expect); raw px per tile =
    rpx on both axes (square pixels, a plain 45 deg orthographic view, never
    stretched in post)."""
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
    co.location = up * (cy / SQ2) - fwd * 40 + Vector((cx, 0, 0))
    cam.clip_end = 200
    sc.render.resolution_x = int(round(w_tiles * rpx))
    sc.render.resolution_y = int(round(h_tiles / SQ2 * rpx))
    sc.render.resolution_percentage = 100
    return co


def camera(w_tiles, h_tiles, center_up):
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    co.rotation_euler = (T, 0, 0)
    up = Vector((0, math.cos(T), math.sin(T)))
    fwd = Vector((0, math.sin(T), -math.cos(T)))
    co.location = up * (center_up / SQ2) - fwd * 40
    ry = h_tiles / SQ2
    cam.ortho_scale = max(w_tiles, ry)
    sc.render.resolution_x = int(round(w_tiles * PX * SS))
    sc.render.resolution_y = int(round(ry * PX * SS))
    sc.render.resolution_percentage = 100
    return {"w": w_tiles, "h": h_tiles, "up": center_up}


# ── objects ────────────────────────────────────────────────────────────────
def link(o, m=None, parent=None):
    bpy.context.scene.collection.objects.link(o)
    if m is not None and o.data is not None:
        if isinstance(m, (list, tuple)):
            for mm in m:
                o.data.materials.append(mm)
        else:
            o.data.materials.append(m)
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


def bevel(o, w=0.01, seg=2, angle=35, harden=False):
    b = o.modifiers.new("bev", "BEVEL")
    b.width = w
    b.segments = seg
    b.limit_method = "ANGLE"
    b.angle_limit = math.radians(angle)
    b.harden_normals = harden
    return o


def subsurf(o, lv=1):
    s = o.modifiers.new("sub", "SUBSURF")
    s.levels = lv
    s.render_levels = lv
    return o


def solidify(o, t, offset=-1.0):
    s = o.modifiers.new("sol", "SOLIDIFY")
    s.thickness = t
    s.offset = offset
    s.use_even_offset = False
    s.use_quality_normals = True
    return o


def weighted_normals(o):
    try:
        o.modifiers.new("wn", "WEIGHTED_NORMAL").keep_sharp = True
    except Exception:
        pass
    return o


def add_box(name, size, loc, m=None, rot=(0, 0, 0), parent=None, bev=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    o = mesh_obj(name, bm, m, parent, smooth=False)
    o.location = loc
    o.rotation_euler = rot
    if bev:
        bevel(o, bev, 2, 40)
    return o


def add_cyl(name, r, h, loc, m=None, seg=24, r2=None, rot=(0, 0, 0), parent=None, bev=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    o = mesh_obj(name, bm, m, parent)
    o.location = loc
    o.rotation_euler = rot
    if bev:
        bevel(o, bev, 2, 50)
    return o


def add_sphere(name, r, loc, m=None, parent=None, seg=24, rings=12, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    o = mesh_obj(name, bm, m, parent)
    o.location = loc
    return o


def add_torus(name, R, r, loc, m=None, parent=None, rot=(0, 0, 0), seg=32, rseg=10):
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        ring = []
        for j in range(rseg):
            b = 2 * math.pi * j / rseg
            ring.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        rings.append(ring)
    for i in range(seg):
        for j in range(rseg):
            bm.faces.new((rings[i][j], rings[(i + 1) % seg][j], rings[(i + 1) % seg][(j + 1) % rseg], rings[i][(j + 1) % rseg]))
    o = mesh_obj(name, bm, m, parent)
    o.location = loc
    o.rotation_euler = rot
    return o


def catmull(pts, n):
    """Catmull-Rom through pts, n samples total."""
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


def sweep(name, pts, radius, m=None, parent=None, n=24, sides=12, flat=1.0, power=2.0, up=(0, 0, 1),
          cap=True, twist=0.0, bulge=None, uv_scale=(1.0, 1.0)):
    """A smooth tube along a Catmull-Rom path. radius(t) -> r; flat squashes
    the 'up' axis; power > 2 gives a squarer (superellipse) section. bulge(t,
    a) -> extra radius factor for sculpted swellings. UV: u around, v along."""
    path = catmull(pts, n)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    upv = Vector(up).normalized()
    rings = []
    prev_side = None
    for i, p in enumerate(path):
        t = i / (n - 1)
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        side = tan.cross(upv)
        if side.length < 1e-4:
            side = prev_side if prev_side is not None else tan.cross(Vector((0, 1, 0)))
        side.normalize()
        if prev_side is not None and side.dot(prev_side) < 0:
            side = -side
        prev_side = side
        nrm = side.cross(tan).normalized()
        r = radius(t) if callable(radius) else radius
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides + twist * t
            c, s = math.cos(a), math.sin(a)
            e = 2.0 / power
            cx = math.copysign(abs(c) ** e, c)
            sy = math.copysign(abs(s) ** e, s)
            rr = r * (bulge(t, a) if bulge else 1.0)
            ring.append(bm.verts.new(p + side * (cx * rr) + nrm * (sy * rr * flat)))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(sides):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
            for lp, (uu, vv) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                lp[uvl].uv = (uu / sides * uv_scale[0], vv / (n - 1) * uv_scale[1])
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return mesh_obj(name, bm, m, parent)


def ellipsoid_fn(center, radii, lump=0.0, seed=0.0):
    """Surface of a lumpy ellipsoid: f(dir) -> point, and its outward normal."""
    c = Vector(center)

    def f(d):
        d = Vector(d).normalized()
        # radius of the ellipsoid along d
        k = 1.0 / math.sqrt((d.x / radii[0]) ** 2 + (d.y / radii[1]) ** 2 + (d.z / radii[2]) ** 2)
        if lump:
            k *= 1.0 + lump * mnoise.noise(d * 1.7 + Vector((seed, seed * 0.7, 0)))
        return c + d * k
    return f


def surface_panel(name, surf, center, dir0, size, rot, m, parent=None, lift=0.0, thick=0.03, nx=10, ny=8,
                  curl=0.0, tilt=0.0, taper=0.0, chamfer=0.0, cell=0, bev=0.006, rng=None):
    """A painted plate lying on surface surf (from ellipsoid_fn) around
    direction dir0. size (w, h) in tiles; rot spins it in the tangent plane;
    lift raises it off the surface; curl bends its edges up; tilt lifts its
    lower (+t) edge like a shingle; taper narrows the top; chamfer cuts the
    corners. UVs map the plate onto glyph-atlas cell `cell` (4 x 4)."""
    c = Vector(center)
    p0 = surf(dir0)
    n0 = (p0 - c).normalized()
    t1 = Vector((0, 0, 1)).cross(n0)
    if t1.length < 1e-3:
        t1 = Vector((1, 0, 0))
    t1.normalize()
    t2 = n0.cross(t1).normalized()
    q = Quaternion(n0, rot)
    t1, t2 = q @ t1, q @ t2
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    verts = []
    cu, cv = cell % 4, cell // 4
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            s, t = i / nx, j / ny
            x = (s - 0.5) * size[0] * (1 - taper * t)
            y = (t - 0.5) * size[1]
            # corner chamfer: pull corner rows in
            if chamfer:
                ex = abs(s - 0.5) * 2
                ey = abs(t - 0.5) * 2
                k = max(0.0, ex + ey - (2 - chamfer)) / chamfer if chamfer else 0
                x *= 1 - 0.35 * k
                y *= 1 - 0.35 * k
            qp = p0 + t1 * x + t2 * y
            d = (qp - c).normalized()
            pos = surf(d)
            nn = (pos - c).normalized()
            off = lift + curl * ((s - 0.5) ** 2 + (t - 0.5) ** 2) * 2 + tilt * t
            row.append((bm.verts.new(pos + nn * off), (s, t)))
        verts.append(row)
    for j in range(ny):
        for i in range(nx):
            vs = (verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i])
            f = bm.faces.new([v for v, _ in vs])
            for lp, (_, (s, t)) in zip(f.loops, vs):
                lp[uvl].uv = ((cu + 0.03 + s * 0.94) / 4, (cv + 0.03 + t * 0.94) / 4)
    o = mesh_obj(name, bm, m, parent)
    solidify(o, thick, 1.0)
    if bev:
        bevel(o, bev, 2, 30)
    o["n"] = tuple(n0)
    o["p0"] = tuple(p0)
    return o


# ── materials ──────────────────────────────────────────────────────────────
class N:
    """Tiny node-graph builder."""
    def __init__(self, m):
        self.m = m
        self.nt = m.node_tree
        self.bsdf = self.nt.nodes.get("Principled BSDF")
        self.out = self.nt.nodes.get("Material Output")

    def n(self, kind, inputs=None, **attrs):
        node = self.nt.nodes.new(kind)
        for k, v in attrs.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            node.inputs[k].default_value = v
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)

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

    def mix(self, fac, a, b, blend="MIX"):
        node = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        ins = {s.identifier: s for s in node.inputs}
        for sock, x in ((ins["Factor_Float"], fac), (ins["A_Color"], a), (ins["B_Color"], b)):
            if isinstance(x, (int, float)):
                sock.default_value = x
            elif isinstance(x, tuple):
                sock.default_value = x if len(x) == 4 else (*x, 1)
            else:
                self.l(x, sock)
        return {s.identifier: s for s in node.outputs}["Result_Color"]

    def mixf(self, fac, a, b):
        node = self.n("ShaderNodeMix", data_type="FLOAT")
        ins = {s.identifier: s for s in node.inputs}
        for sock, x in ((ins["Factor_Float"], fac), (ins["A_Float"], a), (ins["B_Float"], b)):
            if isinstance(x, (int, float)):
                sock.default_value = x
            else:
                self.l(x, sock)
        return {s.identifier: s for s in node.outputs}["Result_Float"]

    def ramp(self, fac, stops, interp="LINEAR"):
        r = self.n("ShaderNodeValToRGB")
        r.color_ramp.interpolation = interp
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (pos, col) in zip(els, stops):
            e.position = pos
            e.color = col if len(col) == 4 else (*col, 1)
        if isinstance(fac, (int, float)):
            r.inputs[0].default_value = fac
        else:
            self.l(fac, r.inputs[0])
        return r.outputs[0]

    def maprange(self, v, a, b, c=0.0, d=1.0, clamp=True):
        mr = self.n("ShaderNodeMapRange", {"From Min": a, "From Max": b, "To Min": c, "To Max": d}, clamp=clamp)
        self.l(v, mr.inputs[0])
        return mr.outputs[0]

    def noise(self, scale, detail=6.0, rough=0.6, vec=None, dist=0.0):
        nz = self.n("ShaderNodeTexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist})
        if vec is not None:
            self.l(vec, nz.inputs["Vector"])
        return nz.outputs["Fac"]

    def coords(self, kind="Object", rand=True, stretch=None):
        tc = self.n("ShaderNodeTexCoord")
        out = tc.outputs[kind]
        if rand:
            oi = self.n("ShaderNodeObjectInfo")
            add = self.n("ShaderNodeVectorMath", operation="ADD")
            self.l(out, add.inputs[0])
            sc = self.math("MULTIPLY", oi.outputs["Random"], 53.0)
            comb = self.n("ShaderNodeCombineXYZ")
            for i in range(3):
                self.l(sc, comb.inputs[i])
            self.l(comb.outputs[0], add.inputs[1])
            out = add.outputs[0]
        if stretch:
            mul = self.n("ShaderNodeVectorMath", operation="MULTIPLY")
            self.l(out, mul.inputs[0])
            mul.inputs[1].default_value = stretch
            out = mul.outputs[0]
        return out

    def attr(self, name):
        a = self.n("ShaderNodeAttribute", attribute_name=name)
        return a.outputs["Fac"]

    def rand(self):
        return self.n("ShaderNodeObjectInfo").outputs["Random"]

    def edge(self, radius=0.012, lo=0.55, hi=0.97):
        bev = self.n("ShaderNodeBevel", {"Radius": radius}, samples=8)
        geo = self.n("ShaderNodeNewGeometry")
        dot = self.n("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        self.l(bev.outputs[0], dot.inputs[0])
        self.l(geo.outputs["Normal"], dot.inputs[1])
        return self.maprange(dot.outputs["Value"], lo, hi, 1.0, 0.0)

    def ao(self, dist=0.12):
        return self.n("ShaderNodeAmbientOcclusion", {"Distance": dist}, samples=8).outputs["AO"]

    def bump(self, height, strength=0.2, dist=0.02, normal=None):
        b = self.n("ShaderNodeBump", {"Strength": strength, "Distance": dist})
        self.l(height, b.inputs["Height"])
        if normal is not None:
            self.l(normal, b.inputs["Normal"])
        return b.outputs[0]

    def hsv(self, col, h=0.5, s=1.0, v=1.0):
        node = self.n("ShaderNodeHueSaturation")
        for k, x in (("Hue", h), ("Saturation", s), ("Value", v)):
            if isinstance(x, (int, float)):
                node.inputs[k].default_value = x
            else:
                self.l(x, node.inputs[k])
        if isinstance(col, tuple):
            node.inputs["Color"].default_value = col if len(col) == 4 else (*col, 1)
        else:
            self.l(col, node.inputs["Color"])
        return node.outputs[0]

    def set(self, name, x):
        sock = self.bsdf.inputs[name]
        if isinstance(x, (int, float)):
            sock.default_value = x
        elif isinstance(x, tuple):
            sock.default_value = x if len(x) == 4 else (*x, 1)
        else:
            self.l(x, sock)


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, N(m)


_glyph_img = {}


def glyph_tex(g):
    if "img" not in _glyph_img:
        img = bpy.data.images.load(GLYPHS)
        img.colorspace_settings.name = "Non-Color"
        _glyph_img["img"] = img
    t = g.n("ShaderNodeTexImage")
    t.image = _glyph_img["img"]
    t.interpolation = "Cubic"
    uv = g.n("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    g.l(uv.outputs[0], t.inputs[0])
    sep = g.n("ShaderNodeSeparateColor")
    g.l(t.outputs["Color"], sep.inputs[0])
    return sep.outputs[0], sep.outputs[1], sep.outputs[2]


def wear_layers(g, co, wear, rust):
    """Shared wear masks: chipped edges, scratches, rust patches, streaks."""
    edge = g.edge(0.006, 0.7, 0.98)
    chip_n = g.noise(16, 8, 0.7, co)
    chip = g.math("MULTIPLY", edge, g.maprange(chip_n, 0.62 - wear * 0.35, 0.68 - wear * 0.35))
    sc = g.noise(1.6, 14, 0.78, g.coords("Object", True, (1.0, 1.0, 6.0)))
    scratch = g.math("MULTIPLY", g.maprange(sc, 0.535, 0.55, 0.0, 1.0), wear * 0.35)
    rn = g.noise(3.2, 10, 0.68, co, dist=0.5)
    rust_mask = g.maprange(rn, 0.66 - rust * 0.25, 0.72 - rust * 0.25)
    # streaks running down from rust patches (noise stretched in z)
    st = g.noise(3.0, 6, 0.6, g.coords("Object", True, (9.0, 9.0, 0.8)))
    streak = g.math("MULTIPLY", g.maprange(st, 0.58, 0.72), rust * 0.6)
    return chip, scratch, rust_mask, streak


# ── round 6: shiny, angle-shifting colour (holographic foil, neochrome) ─────
# FL_SHINY=0 renders the round-5 finish.
SHINY = os.environ.get("FL_SHINY", "1") == "1"
SPECTRUM = [(0.0, (1.0, 0.18, 0.25)), (0.16, (1.0, 0.62, 0.12)), (0.33, (0.92, 1.0, 0.25)), (0.5, (0.2, 1.0, 0.6)),
            (0.66, (0.15, 0.72, 1.0)), (0.83, (0.6, 0.3, 1.0)), (1.0, (1.0, 0.18, 0.25))]
NEOCHROME = [(0.0, (0.95, 0.68, 0.2)), (0.25, (0.92, 0.22, 0.55)), (0.5, (0.45, 0.22, 0.98)), (0.75, (0.12, 0.6, 1.0)),
             (1.0, (0.95, 0.68, 0.2))]


def hue_drive(g, k_face=1.0, k_dir=0.7, k_noise=0.6, scale=2.5):
    """A cyclic 0..1 hue index that genuinely depends on the viewing angle:
    facing ratio (Layer Weight), the world-space normal against a fixed axis
    (the model turns per sprite direction, so each direction shifts it) and
    a noise sweep across the surface."""
    lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.5}).outputs["Facing"]
    geo = g.n("ShaderNodeNewGeometry")
    dot = g.n("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    g.l(geo.outputs["Normal"], dot.inputs[0])
    dot.inputs[1].default_value = (0.62, 0.78, 0.12)
    nz = g.noise(scale, 3, 0.5, g.coords("Object", True))
    s = g.math("ADD", g.math("MULTIPLY", lw, k_face), g.math("MULTIPLY", dot.outputs["Value"], k_dir))
    s = g.math("ADD", s, g.math("MULTIPLY", nz, k_noise))
    return g.math("FRACT", s)


def thin_film(g, lo=250.0, hi=700.0, scale=4.0, ior=1.6, mask=None):
    """Thin-film interference; mask (0..1) limits it (0 nm = no film)."""
    co = g.coords("Object", True)
    t = g.maprange(g.noise(scale, 4, 0.5, co), 0.25, 0.75, lo, hi)
    if mask is not None:
        t = g.math("MULTIPLY", t, g.maprange(mask, 0.15, 0.5))
    g.set("Thin Film Thickness", t)
    g.set("Thin Film IOR", ior)


def holo_foil(g, col, keep, strength=0.42):
    """Holographic foil over paint: a full-spectrum sweep by angle, applied
    where `keep` (0..1, no rust or chips) allows; a glossy clear coat on top."""
    fac = hue_drive(g, 1.3, 0.8, 0.9, 2.2)
    spec = g.ramp(fac, SPECTRUM)
    foil = g.math("MULTIPLY", g.maprange(g.noise(5, 4, 0.5, g.coords("Object", True)), 0.25, 0.75, 0.55, 1.0), keep)
    # the paint stays readable face-on; the foil flares towards grazing angles
    graze = g.math("POWER", g.n("ShaderNodeLayerWeight", {"Blend": 0.4}).outputs["Facing"], 1.4)
    amt = g.math("MULTIPLY", foil, g.math("ADD", 0.1, g.math("MULTIPLY", graze, 0.75)))
    k = g.math("MINIMUM", g.math("MULTIPLY", amt, strength / 0.42 * 0.9), 0.85)
    out = g.mix(k, g.hsv(col, 0.5, 1.25, 1.0), spec)
    g.set("Coat Weight", g.math("MULTIPLY", k, 0.6))
    g.set("Coat Roughness", 0.06)
    g.set("Coat IOR", 1.5)
    thin_film(g, 280, 720, 3.5, mask=k)
    S["foil_metal"] = k        # painted() makes the foil areas metallic and glossy
    S["foil_k"] = k
    return out


def neochrome(g, col, keep, strength=0.75, value=0.8):
    """Rainbow-anodised metal (gold, magenta, violet, blue, teal by angle)."""
    fac = hue_drive(g, 0.9, 1.0, 0.5, 1.6)
    neo = g.hsv(g.ramp(fac, NEOCHROME), 0.5, 1.0, value)
    out = g.mix(g.math("MULTIPLY", keep, strength), col, neo)
    thin_film(g, 320, 820, 2.5, 1.8)
    return out


def painted(name, paint, glyph_col=(0.85, 0.58, 0.18), trim=None, wear=0.5, rust=0.35, glyphs=True, sat_var=0.08):
    """Fulgoran painted panel (vanilla scrap): paint with gold-leaf glyphs and
    trim from the UV glyph atlas, chipped to steel at edges and scratches,
    rust eating through in patches and streaking down, grime in crevices."""
    m, g = new_mat(name)
    co = g.coords("Object", True)
    r = g.rand()
    var = g.noise(2.5, 4, 0.5, co)
    pc = g.mix(g.maprange(var, 0.3, 0.7), tuple(c * 0.78 for c in paint), tuple(min(1, c * 1.1) for c in paint))
    # per-panel variation: value and a touch of hue
    pc = g.hsv(pc, g.maprange(r, 0, 1, 0.5 - sat_var * 0.25, 0.5 + sat_var * 0.25), 1.0, g.maprange(r, 0, 1, 0.82, 1.1))
    gold_m = None
    if glyphs:
        gr, tr, rv = glyph_tex(g)
        # glyph leaf is worn too (paint flakes under it)
        gl = g.math("MULTIPLY", g.maprange(gr, 0.35, 0.6), g.maprange(g.noise(30, 4, 0.6, co), 0.25, 0.4))
        pc = g.mix(gl, pc, glyph_col)
        trim_col = trim if trim is not None else tuple(c * 0.45 for c in paint)
        tm = g.maprange(tr, 0.35, 0.6)
        pc = g.mix(tm, pc, trim_col)
        gold_m = g.math("MAXIMUM", gl, g.math("MULTIPLY", tm, 1.0 if trim is not None and sum(trim) > 1.2 else 0.0))
    chip, scratch, rust_mask, streak = wear_layers(g, co, wear, rust)
    steel = g.mix(g.noise(24, 4, 0.5, co), (0.22, 0.23, 0.24), (0.46, 0.47, 0.48))
    rust_col = g.mix(g.noise(9, 6, 0.6, co), (0.18, 0.06, 0.02), (0.46, 0.19, 0.06))
    wearm = g.math("MAXIMUM", chip, scratch, clamp=True)
    col = g.mix(wearm, pc, steel)
    through = g.maprange(g.noise(3.2, 10, 0.68, co, dist=0.5), 0.72 - rust * 0.2, 0.76 - rust * 0.2)
    rmask = g.math("MAXIMUM", rust_mask, through, clamp=True)
    col = g.mix(g.math("MULTIPLY", rmask, 0.9), col, rust_col)
    col = g.mix(streak, col, (0.24, 0.09, 0.03), "MULTIPLY")
    dirt = g.math("SUBTRACT", 1.0, g.ao(0.18), clamp=True)
    col = g.mix(g.math("MULTIPLY", dirt, 0.85), col, (0.025, 0.02, 0.018))
    grime = g.maprange(g.noise(4, 8, 0.65, co), 0.45, 0.72, 0.0, 0.35)
    col = g.mix(grime, col, (0.06, 0.05, 0.045))
    if SHINY:
        keep = g.math("MULTIPLY", g.math("SUBTRACT", 1.0, rmask), g.math("SUBTRACT", 1.0, wearm), clamp=True)
        col = holo_foil(g, col, keep)
    g.set("Base Color", col)
    metal = g.math("MULTIPLY", wearm, g.math("SUBTRACT", 1.0, rmask))
    if SHINY:
        metal = g.math("MAXIMUM", metal, g.math("MULTIPLY", S.pop("foil_metal"), 0.9))
    if gold_m is not None:
        metal = g.math("MAXIMUM", metal, g.math("MULTIPLY", gold_m, 0.9))
    g.set("Metallic", metal)
    g.set("Specular IOR Level", 0.32)
    rough = g.mixf(wearm, 0.6, 0.34)
    if SHINY:
        rough = g.mixf(S["foil_k"], rough, 0.18)
    rough = g.mixf(rmask, rough, 0.88)
    if gold_m is not None:
        rough = g.mixf(gold_m, rough, 0.3)
    g.set("Roughness", rough)
    h = g.math("ADD", g.math("MULTIPLY", g.noise(70, 4, 0.6, co), 0.25), g.math("MULTIPLY", wearm, -0.5))
    h = g.math("ADD", h, g.math("MULTIPLY", rmask, 0.35))
    if glyphs:
        h = g.math("ADD", h, g.math("MULTIPLY", rv, 0.8))
        h = g.math("ADD", h, g.math("MULTIPLY", gr, 0.12))
    g.set("Normal", g.bump(h, 0.32, 0.01))
    return m


def metal(name, col=(0.12, 0.16, 0.17), rough=0.42, rust=0.2, edge_light=0.45, grime=0.5, neo=True):
    """Bare or dark-coated steel (vanilla scrap's teal-black)."""
    m, g = new_mat(name)
    co = g.coords("Object", True)
    base = g.mix(g.noise(7, 8, 0.6, co), tuple(c * 0.7 for c in col), col)
    base = g.hsv(base, 0.5, 1.0, g.maprange(g.rand(), 0, 1, 0.85, 1.12))
    chip, scratch, rust_mask, streak = wear_layers(g, co, 0.6, rust)
    e = g.math("MAXIMUM", g.math("MULTIPLY", chip, edge_light * 2), scratch, clamp=True)
    base = g.mix(e, base, (0.55, 0.56, 0.56))
    base = g.mix(rust_mask, base, g.mix(g.noise(9, 6, 0.6, co), (0.20, 0.07, 0.025), (0.45, 0.18, 0.06)))
    base = g.mix(streak, base, (0.25, 0.1, 0.04), "MULTIPLY")
    dirt = g.math("SUBTRACT", 1.0, g.ao(0.12), clamp=True)
    base = g.mix(g.math("MULTIPLY", dirt, 0.8 * grime + 0.2), base, (0.02, 0.02, 0.02))
    if SHINY and neo:
        base = neochrome(g, base, g.math("SUBTRACT", 1.0, rust_mask, clamp=True), 0.7, 0.62)
        rough = min(rough, 0.26)
    g.set("Base Color", base)
    g.set("Metallic", g.mixf(rust_mask, 0.95 if SHINY and neo else 0.85, 0.1))
    g.set("Roughness", g.mixf(rust_mask, g.mixf(e, rough, 0.3), 0.85))
    h = g.math("ADD", g.math("MULTIPLY", g.noise(55, 4, 0.6, co), 0.3), g.math("MULTIPLY", rust_mask, 0.3))
    g.set("Normal", g.bump(h, 0.22, 0.01))
    return m


def brass(name, col=(0.72, 0.50, 0.20), tarnish=0.5):
    m, g = new_mat(name)
    co = g.coords("Object", True)
    tn = g.maprange(g.noise(6, 6, 0.6, co), 0.4, 0.7, 0.0, tarnish)
    dirt = g.math("SUBTRACT", 1.0, g.ao(0.08), clamp=True)
    c = g.mix(tn, col, (0.22, 0.20, 0.10))
    e = g.edge(0.01)
    c = g.mix(g.math("MULTIPLY", e, 0.6), c, (0.95, 0.78, 0.45))
    c = g.mix(g.math("MULTIPLY", dirt, 0.8), c, (0.04, 0.03, 0.015))
    if SHINY:
        c = neochrome(g, c, 1.0, 0.6, 0.95)
    g.set("Base Color", c)
    g.set("Metallic", 1.0)
    g.set("Roughness", g.mixf(tn, 0.2 if SHINY else 0.28, 0.45 if SHINY else 0.6))
    g.set("Normal", g.bump(g.noise(60, 4, 0.6, co), 0.12, 0.01))
    return m


def cable(name, c1, c2, bands=14.0):
    """Striped insulated cable (vanilla scrap's blue/yellow hoses): UV v."""
    m, g = new_mat(name)
    uv = g.n("ShaderNodeUVMap").outputs[0]
    sep = g.n("ShaderNodeSeparateXYZ")
    g.l(uv, sep.inputs[0])
    w = g.math("FRACT", g.math("MULTIPLY", sep.outputs[1], bands))
    st = g.maprange(w, 0.45, 0.5)
    c = g.mix(st, c1, c2)
    co = g.coords("Object", True)
    dirt = g.math("SUBTRACT", 1.0, g.ao(0.08), clamp=True)
    c = g.mix(g.math("MULTIPLY", dirt, 0.7), c, (0.02, 0.02, 0.02))
    c = g.mix(g.maprange(g.noise(8, 6, 0.6, co), 0.5, 0.75, 0, 0.5), c, (0.08, 0.07, 0.06))
    g.set("Base Color", c)
    g.set("Roughness", 0.55)
    ribs = g.math("SINE", g.math("MULTIPLY", sep.outputs[1], bands * 12.0))
    g.set("Normal", g.bump(ribs, 0.15, 0.005))
    return m


def emissive(name, col, strength=8.0, base=(0.02, 0.02, 0.03)):
    m, g = new_mat(name)
    g.set("Base Color", base)
    g.set("Roughness", 0.35)
    g.set("Emission Color", col)
    g.set("Emission Strength", strength)
    return m


def lens(name, col, strength=10.0):
    """Glowing glass lens: emissive core seen through a glossy dome."""
    m, g = new_mat(name)
    fr = g.n("ShaderNodeLayerWeight", {"Blend": 0.35})
    core = g.math("SUBTRACT", 1.0, fr.outputs["Facing"], clamp=True)
    g.set("Base Color", (0.02, 0.02, 0.03))
    g.set("Roughness", 0.08)
    g.set("Coat Weight", 1.0)
    g.set("Emission Color", col)
    g.set("Emission Strength", g.math("MULTIPLY", g.maprange(core, 0.2, 0.9, 0.35, 1.0), strength))
    return m


def seam_glow(name, col, strength=6.0, veins=True):
    """The heart-flesh between the plates: dark, with emissive veins."""
    m, g = new_mat(name)
    co = g.coords("Object", False)
    v = g.n("ShaderNodeTexVoronoi", {"Scale": 7.0}, feature="DISTANCE_TO_EDGE")
    g.l(co, v.inputs["Vector"])
    vein = g.maprange(v.outputs["Distance"], 0.0, 0.06, 1.0, 0.0)
    nz = g.maprange(g.noise(3.0, 4, 0.5, co), 0.35, 0.65, 0.4, 1.0)
    e = g.math("MULTIPLY", g.math("MAXIMUM", vein, 0.35), nz)
    g.set("Base Color", (0.03, 0.025, 0.04))
    g.set("Roughness", 0.5)
    g.set("Emission Color", col)
    g.set("Emission Strength", g.math("MULTIPLY", e, strength))
    S.setdefault("glow_mats", {})[name] = (m, strength)
    return m


def set_strength(m, s):
    nt = m.node_tree
    sock = nt.nodes["Principled BSDF"].inputs["Emission Strength"]
    if sock.is_linked:
        # scaled graph: the last multiply feeds the socket
        node = sock.links[0].from_node
        if node.bl_idname == "ShaderNodeMath":
            node.inputs[1].default_value = s
            return
    sock.default_value = s


# ── passes and rendering ───────────────────────────────────────────────────
def configure_pass(kind, samples):
    sc = bpy.context.scene
    ground = bpy.data.objects["ground"]
    sc.cycles.samples = samples
    for o in bpy.data.objects:
        if o.type in ("CAMERA", "LIGHT") or o is ground:
            continue
        o.visible_camera = kind != "shadow"
        o.is_holdout = False
        o.visible_shadow = True
    ground.hide_render = kind != "shadow"
    glow = kind.startswith("glow")
    S["key"].energy = KEY_ENERGY
    S["bounce"].energy = 0.0 if kind == "shadow" else BOUNCE
    S["rim"].energy = 0.0 if kind == "shadow" else RIM
    for lo in S["lights"]:
        lo.hide_render = glow
    S["world_bg"].inputs[1].default_value = 0.0 if (glow or kind == "shadow") else SKY_STRENGTH


def render_to(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def run_sheet(out_dir, name, frames, pose, passes, samples):
    """frames: list of (dir_index, frame_index, args...); pose(*args) poses
    the model. Writes <name>_<pass>_<dd>_<ff>.png for each pass."""
    os.makedirs(out_dir, exist_ok=True)
    scale = float(os.environ.get("FL_SAMPLES_SCALE", "1"))
    only = os.environ.get("FL_DIRS")
    if only:
        keep = {int(x) for x in only.split(",")}
        frames = [fr for fr in frames if fr[0] in keep]
    if os.environ.get("FL_PASSES"):
        passes = [p for p in passes if p in os.environ["FL_PASSES"].split(",")]
    for kind in passes:
        configure_pass(kind, max(8, int(samples.get(kind, samples.get("glow", 48)) * scale)))
        for fr in frames:
            d, f = fr[0], fr[1]
            p = os.path.join(out_dir, "%s_%s_%02d_%02d.png" % (name, kind, d, f))
            if os.path.exists(p) and os.environ.get("FL_SKIP_EXISTING"):
                continue
            pose(*fr)
            S["pass"] = kind
            if "on_pass" in S:
                S["on_pass"](kind)
            render_to(p)
        print("PASS DONE", name, kind, len(frames), flush=True)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def merge_static(anim):
    """Bake every mesh that never moves relative to an animated node into one
    mesh per (node, material set): far fewer objects to sync per frame."""
    dg = bpy.context.evaluated_depsgraph_get()
    groups = {}
    doomed = []

    def owner(o):
        p = o.parent
        while p is not None and p not in anim:
            p = p.parent
        return p

    for o in list(bpy.data.objects):
        if o in anim or o.type not in ("MESH", "CURVE", "EMPTY") or o.name == "ground" or o.get("keep"):
            continue
        if o.hide_render:
            continue
        n = owner(o)
        if n is None:
            continue
        doomed.append(o)
        if o.type == "EMPTY":
            continue
        groups.setdefault(n.name, []).append(o)
    for nname, objs in groups.items():
        n = bpy.data.objects[nname]
        inv = n.matrix_world.inverted()
        bm = bmesh.new()
        mats = []
        for o in objs:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            me.transform(inv @ o.matrix_world)
            remap = []
            for slot in o.material_slots:
                m = slot.material
                if m not in mats:
                    mats.append(m)
                remap.append(mats.index(m))
            tmp = bmesh.new()
            tmp.from_mesh(me)
            for f in tmp.faces:
                f.material_index = remap[f.material_index] if remap else 0
            me2 = bpy.data.meshes.new("tmp")
            tmp.to_mesh(me2)
            tmp.free()
            bm.from_mesh(me2)
            bpy.data.meshes.remove(me2)
            ev.to_mesh_clear()
        me = bpy.data.meshes.new("merged_%s" % nname)
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(m)
        mo = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(mo)
        mo.parent = n
        mo.matrix_parent_inverse = Matrix.Identity(4)
    for o in doomed:
        bpy.data.objects.remove(o, do_unlink=True)
    print("MERGED", len(doomed), "objects into", len(groups), flush=True)


def voronoi_plates(prefix, surf, center, seeds, mats_for, parent, zmin=-0.25, gap=0.05, thick=0.035, res=(144, 72),
                   lift_for=None, bev=0.008, smooth_iter=4):
    """A cracked shell: the surface (ellipsoid_fn) cut into Voronoi cells
    around seed directions, each cell a separate thick plate inset by `gap`
    (so whatever lies below shows through the cracks), with smoothed edges and
    planar UVs onto one glyph-atlas cell. mats_for(i) -> (material, atlas
    cell); lift_for(i) -> (lift, tilt_axis, tilt_angle). Returns the plates."""
    c = Vector(center)
    nu, nv = res
    grid = []
    for j in range(nv + 1):
        ph = -math.pi / 2 + math.pi * j / nv
        row = []
        for i in range(nu):
            th = 2 * math.pi * i / nu
            d = Vector((math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), math.sin(ph)))
            row.append(d)
        grid.append(row)
    sp = [surf(Vector(s)) for s in seeds]

    def owner(p):
        best, bd, sd = -1, 1e9, 1e9
        for k, q in enumerate(sp):
            dd = (p - q).length_squared
            if dd < bd:
                best, sd, bd = k, bd, dd
            elif dd < sd:
                sd = dd
        return best
    faces = {}
    for j in range(nv):
        for i in range(nu):
            ds = [grid[j][i], grid[j][(i + 1) % nu], grid[j + 1][(i + 1) % nu], grid[j + 1][i]]
            dc = (ds[0] + ds[1] + ds[2] + ds[3]).normalized()
            if dc.z < zmin:
                continue
            faces.setdefault(owner(surf(dc)), []).append(((j, i), (j, (i + 1) % nu), (j + 1, (i + 1) % nu), (j + 1, i)))
    plates = []
    for k, fl in faces.items():
        if len(fl) < 6:
            continue
        bm = bmesh.new()
        vmap = {}
        for f in fl:
            vs = []
            for key in f:
                if key not in vmap:
                    vmap[key] = bm.verts.new(surf(grid[key[0]][key[1]]))
                vs.append(vmap[key])
            try:
                bm.faces.new(vs)
            except ValueError:
                pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        # relax the stair-stepped border, re-projected onto the surface
        for _ in range(smooth_iter):
            bnd = [v for v in bm.verts if v.is_boundary]
            new = {}
            for v in bnd:
                nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
                if len(nb) == 2:
                    new[v] = (v.co * 0.4 + nb[0].co * 0.3 + nb[1].co * 0.3)
            for v, p in new.items():
                v.co = surf((p - c).normalized())
        ins = bmesh.ops.inset_region(bm, faces=list(bm.faces), thickness=gap / 2, use_even_offset=True, use_boundary=True)
        bmesh.ops.delete(bm, geom=ins["faces"], context="FACES")
        if not bm.faces:
            bm.free()
            continue
        # planar UV in the cell's tangent frame, then the atlas cell
        cen = Vector((0, 0, 0))
        for v in bm.verts:
            cen += v.co
        cen /= max(1, len(bm.verts))
        n0 = (cen - c).normalized()
        t1 = Vector((0, 0, 1)).cross(n0)
        if t1.length < 1e-3:
            t1 = Vector((1, 0, 0))
        t1.normalize()
        t2 = n0.cross(t1)
        xs = [(v.co - cen).dot(t1) for v in bm.verts]
        ys = [(v.co - cen).dot(t2) for v in bm.verts]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-3)
        m, cell = mats_for(k)
        cu, cv = cell % 4, cell // 4
        uvl = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            for lp in f.loops:
                x = ((lp.vert.co - cen).dot(t1) - min(xs)) / span
                y = ((lp.vert.co - cen).dot(t2) - min(ys)) / span
                lp[uvl].uv = ((cu + 0.04 + x * 0.92) / 4, (cv + 0.04 + y * 0.92) / 4)
        for v in bm.verts:
            v.co -= cen
        o = mesh_obj("%s%d" % (prefix, k), bm, m, parent)
        o.location = cen
        if lift_for:
            lift, ax, ang = lift_for(k)
            o.location = cen + n0 * lift
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = Quaternion(Vector(ax), ang)
        solidify(o, thick, -1.0)
        if bev:
            bevel(o, bev, 2, 30)
        o["n"] = tuple(n0)
        o["p0"] = tuple(o.location)
        o["base_q"] = tuple(o.rotation_quaternion) if o.rotation_mode == "QUATERNION" else (1, 0, 0, 0)
        plates.append(o)
    return plates
