# Shared Blender helpers for the Fulgora enemies (Diggy Space Age v2 spike).
# 1 Blender unit = 1 tile, ground at z=0, entity origin at (0,0,0), forward
# (Factorio north at direction 0) = +Y. Orthographic camera tilted 45 deg;
# frames are rendered squashed by cos 45 and post.py stretches them back, so
# a ground tile is square and one tile of height reads as one tile up (the
# Factorio oblique look, as in the previous round's assets.py). The model is
# rotated for each direction (never the camera) so the light stays fixed.
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler, Quaternion

PX = 64          # final px per tile (high-res, used with scale 0.5)
SS = 1.5         # supersampling of the render
T = math.radians(45)
SQ2 = math.sqrt(2)

# ── scene ──────────────────────────────────────────────────────────────────
def reset(samples=160):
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
    sc.cycles.max_bounces = 10
    sc.cycles.transmission_bounces = 10
    sc.cycles.transparent_max_bounces = 16
    sc.render.film_transparent = True
    sc.cycles.film_transparent_glass = True
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.42, 0.40, 0.42, 1)
    bg.inputs[1].default_value = 0.32
    # Sun from the top-left (north-west, high): light travels east, a little
    # south, and down, so shadows fall to the right like vanilla.
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 3.8
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    sc.collection.objects.link(so)
    d = Vector((0.72, -0.30, -0.63)).normalized()
    if os.environ.get("FL_SUN"):
        # shadow passes: a lower sun, so shadows fall long to the right like vanilla
        d = Vector(tuple(float(v) for v in os.environ["FL_SUN"].split(","))).normalized()
    so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    # Soft cool fill from the front-right keeps the shadow side readable.
    fill = bpy.data.lights.new("fill", "SUN")
    fill.energy = 0.7
    fill.angle = math.radians(25)
    fo = bpy.data.objects.new("fill", fill)
    sc.collection.objects.link(fo)
    fo.rotation_euler = Vector((-0.5, 0.6, -0.6)).normalized().to_track_quat("-Z", "Y").to_euler()
    fill.color = (0.75, 0.85, 1.0)
    fill.use_shadow = False
    ground = add_box("ground", (40, 40, 0.02), (0, 0, -0.01))
    ground.is_shadow_catcher = True
    ground["role"] = "ground"
    return sc


def camera(w_tiles, h_tiles, center_up):
    """Frame of w x h tiles (final, stretched space); its centre is center_up
    tiles above the entity origin on screen."""
    if os.environ.get("FL_CAM"):
        w_tiles, h_tiles, center_up = (float(v) for v in os.environ["FL_CAM"].split(","))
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
        o.data.materials.append(m)
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Identity(4)
    return o


def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    return link(o, None, parent)


def mesh_obj(name, bm, m=None, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return link(bpy.data.objects.new(name, me), m, parent)


def bevel(o, w=0.01, seg=2, angle=40):
    b = o.modifiers.new("bev", "BEVEL")
    b.width = w
    b.segments = seg
    b.limit_method = "ANGLE"
    b.angle_limit = math.radians(angle)
    b.harden_normals = False
    return o


def subsurf(o, lv=1):
    s = o.modifiers.new("sub", "SUBSURF")
    s.levels = lv
    s.render_levels = lv
    return o


def add_box(name, size, loc, m=None, rot=(0, 0, 0), parent=None, bev=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    o = mesh_obj(name, bm, m, parent)
    o.location = loc
    o.rotation_euler = rot
    if bev:
        bevel(o, bev)
    return o


def add_cyl(name, r, h, loc, m=None, seg=24, r2=None, rot=(0, 0, 0), parent=None, bev=0.0, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    o = mesh_obj(name, bm, m, parent, smooth=smooth)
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
    o = mesh_obj(name, bm, m, parent, smooth=True)
    o.location = loc
    return o


def add_torus(name, R, r, loc, m=None, parent=None, rot=(0, 0, 0), seg=32, rseg=10):
    bm = bmesh.new()
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        ring = []
        for j in range(rseg):
            b = 2 * math.pi * j / rseg
            x = (R + r * math.cos(b)) * math.cos(a)
            y = (R + r * math.cos(b)) * math.sin(a)
            z = r * math.sin(b)
            ring.append(bm.verts.new((x, y, z)))
        verts.append(ring)
    for i in range(seg):
        for j in range(rseg):
            a, b = verts[i][j], verts[(i + 1) % seg][j]
            c, d = verts[(i + 1) % seg][(j + 1) % rseg], verts[i][(j + 1) % rseg]
            bm.faces.new((a, b, c, d))
    o = mesh_obj(name, bm, m, parent, smooth=True)
    o.location = loc
    o.rotation_euler = rot
    return o


def add_curve(name, pts, r, m=None, parent=None, res=10, taper=None, closed=False):
    """A tube along points (local coords). taper: per-point radius factors."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 3
    cu.resolution_u = res
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS" if len(pts) > 2 else "POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1)
        if taper:
            sp.points[i].radius = taper[i]
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(pts))
    sp.use_cyclic_u = closed
    o = bpy.data.objects.new(name, cu)
    return link(o, m, parent)


def set_curve_points(o, pts, taper=None):
    sp = o.data.splines[0]
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1)
        if taper:
            sp.points[i].radius = taper[i]


def set_matrix(o, M):
    o.matrix_basis = M


def rot_to(vec):
    """Rotation matrix turning +X into vec (keeps +Z roughly up)."""
    v = Vector(vec).normalized()
    return v.to_track_quat("X", "Z").to_matrix().to_4x4()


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
        self.l(fac, r.inputs[0])
        return r.outputs[0]

    def maprange(self, v, a, b, c=0.0, d=1.0, clamp=True):
        mr = self.n("ShaderNodeMapRange", {"From Min": a, "From Max": b, "To Min": c, "To Max": d}, clamp=clamp)
        self.l(v, mr.inputs[0])
        return mr.outputs[0]

    def noise(self, scale, detail=6.0, rough=0.6, vec=None, dist=0.0, w=None):
        nz = self.n("ShaderNodeTexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist})
        if w is not None:
            nz.noise_dimensions = "4D"
            if isinstance(w, (int, float)):
                nz.inputs["W"].default_value = w
            else:
                self.l(w, nz.inputs["W"])
        if vec is not None:
            self.l(vec, nz.inputs["Vector"])
        return nz

    def coords(self, kind="Object", rand_offset=0.0):
        tc = self.n("ShaderNodeTexCoord")
        out = tc.outputs[kind]
        if rand_offset:
            oi = self.n("ShaderNodeObjectInfo")
            sc = self.math("MULTIPLY", oi.outputs["Random"], rand_offset * 37.0)
            add = self.n("ShaderNodeVectorMath", operation="ADD")
            self.l(out, add.inputs[0])
            comb = self.n("ShaderNodeCombineXYZ")
            self.l(sc, comb.inputs[0]); self.l(sc, comb.inputs[1]); self.l(sc, comb.inputs[2])
            self.l(comb.outputs[0], add.inputs[1])
            out = add.outputs[0]
        return out

    def edge(self, radius=0.012, lo=0.55, hi=0.97):
        """1 on sharp edges (bevel-normal trick), 0 on flat faces."""
        bev = self.n("ShaderNodeBevel", {"Radius": radius}, samples=8)
        geo = self.n("ShaderNodeNewGeometry")
        dot = self.n("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        self.l(bev.outputs[0], dot.inputs[0])
        self.l(geo.outputs["Normal"], dot.inputs[1])
        return self.maprange(dot.outputs["Value"], lo, hi, 1.0, 0.0)

    def ao(self, dist=0.12):
        a = self.n("ShaderNodeAmbientOcclusion", {"Distance": dist}, samples=8)
        return a.outputs["AO"]

    def bump(self, height, strength=0.2, dist=0.02, normal=None):
        b = self.n("ShaderNodeBump", {"Strength": strength, "Distance": dist})
        self.l(height, b.inputs["Height"])
        if normal is not None:
            self.l(normal, b.inputs["Normal"])
        return b.outputs[0]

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


def painted(name, paint, accent=None, style="rings", wear=0.5, rust=0.35, glyph_scale=2.2):
    """Fulgoran painted plate: paint (with glyph/stripe accents) over steel,
    chipped at edges and scratches, rusting in patches, dirty in crevices."""
    m, g = new_mat(name)
    co = g.coords("Object", rand_offset=1.0)
    # Paint colour with low-frequency value variation.
    var = g.noise(3.5, 4, 0.5, co)
    paint_col = g.mix(g.maprange(var.outputs["Fac"], 0.3, 0.7, 0.0, 1.0),
                      tuple(c * 0.72 for c in paint), tuple(min(1, c * 1.12) for c in paint))
    if accent is not None and style == "rings":
        wn = g.n("ShaderNodeTexWave", {"Scale": glyph_scale, "Distortion": 5.0, "Detail": 2.0, "Detail Scale": 1.2},
                 wave_type="RINGS")
        g.l(co, wn.inputs["Vector"])
        band = g.ramp(wn.outputs["Fac"], [(0.0, (0, 0, 0)), (0.46, (0, 0, 0)), (0.5, (1, 1, 1)), (0.54, (0, 0, 0))])
        paint_col = g.mix(band, paint_col, accent)
    elif accent is not None and style == "stripes":
        wn = g.n("ShaderNodeTexWave", {"Scale": glyph_scale, "Distortion": 0.6, "Detail": 0.0},
                 wave_type="BANDS", bands_direction="DIAGONAL")
        g.l(co, wn.inputs["Vector"])
        band = g.ramp(wn.outputs["Fac"], [(0.0, (0, 0, 0)), (0.62, (0, 0, 0)), (0.64, (1, 1, 1)), (0.80, (1, 1, 1)), (0.82, (0, 0, 0))])
        paint_col = g.mix(band, paint_col, accent)
    elif accent is not None and style == "dots":
        vor = g.n("ShaderNodeTexVoronoi", {"Scale": glyph_scale * 3})
        g.l(co, vor.inputs["Vector"])
        dots = g.maprange(vor.outputs["Distance"], 0.12, 0.16, 1.0, 0.0)
        paint_col = g.mix(dots, paint_col, accent)
    # Underlying steel and rust.
    rn = g.noise(4.0, 10, 0.7, co, dist=0.4)
    rust_mask = g.maprange(rn.outputs["Fac"], 0.62 - rust * 0.25, 0.70 - rust * 0.25)
    steel = g.mix(g.noise(22, 4, 0.5, co).outputs["Fac"], (0.20, 0.20, 0.21), (0.42, 0.42, 0.43))
    rust_col = g.mix(g.noise(9, 6, 0.6, co).outputs["Fac"], (0.20, 0.07, 0.025), (0.48, 0.20, 0.06))
    under = g.mix(rust_mask, steel, rust_col)
    # Wear: chipped edges + scratches.
    edge = g.edge(0.018)
    sn = g.noise(2.0, 12, 0.75, co)
    scratch = g.maprange(sn.outputs["Fac"], 0.5, 0.56, 0.0, 1.0)
    chip_n = g.noise(14, 8, 0.7, co)
    chip = g.math("MULTIPLY", edge, g.maprange(chip_n.outputs["Fac"], 0.55 - wear * 0.3, 0.6 - wear * 0.3))
    wearm = g.math("MAXIMUM", chip, g.math("MULTIPLY", scratch, wear * 0.6), clamp=True)
    # Rust also eats through the paint in patches.
    rust_through = g.maprange(rn.outputs["Fac"], 0.70 - rust * 0.2, 0.74 - rust * 0.2)
    reveal = g.math("MAXIMUM", wearm, rust_through, clamp=True)
    col = g.mix(reveal, paint_col, under)
    # Dirt in crevices.
    dirt = g.math("SUBTRACT", 1.0, g.ao(0.15), clamp=True)
    col = g.mix(g.math("MULTIPLY", dirt, 0.9), col, (0.03, 0.025, 0.02))
    grime = g.maprange(g.noise(5, 8, 0.65, co).outputs["Fac"], 0.45, 0.7, 0.0, 0.45)
    col = g.mix(grime, col, (0.07, 0.06, 0.05))
    g.set("Base Color", col)
    metal = g.math("MULTIPLY", reveal, g.math("SUBTRACT", 1.0, rust_mask))
    g.set("Metallic", metal)
    g.set("Roughness", g.mixf(reveal, 0.42, g.mixf(rust_mask, 0.35, 0.9)))
    pit = g.noise(60, 4, 0.6, co)
    h = g.math("ADD", g.math("MULTIPLY", pit.outputs["Fac"], 0.4), g.math("MULTIPLY", reveal, -0.6))
    g.set("Normal", g.bump(h, 0.25))
    return m


def metal(name, col=(0.16, 0.16, 0.17), rough=0.45, grime=0.6, edge_light=0.35, rust=0.15):
    m, g = new_mat(name)
    co = g.coords("Object", rand_offset=1.0)
    nz = g.noise(8, 8, 0.6, co)
    base = g.mix(nz.outputs["Fac"], tuple(c * (1 - grime * 0.5) for c in col), col)
    rn = g.noise(5, 8, 0.65, co, dist=0.5)
    rm = g.maprange(rn.outputs["Fac"], 0.68 - rust * 0.3, 0.74 - rust * 0.3)
    base = g.mix(rm, base, (0.30, 0.11, 0.04))
    e = g.edge(0.01)
    base = g.mix(g.math("MULTIPLY", e, edge_light), base, (0.62, 0.62, 0.62))
    dirt = g.math("SUBTRACT", 1.0, g.ao(0.1), clamp=True)
    base = g.mix(g.math("MULTIPLY", dirt, 0.7), base, (0.03, 0.03, 0.03))
    g.set("Base Color", base)
    g.set("Metallic", g.mixf(rm, 0.9, 0.1))
    g.set("Roughness", g.mixf(rm, rough, 0.85))
    g.set("Normal", g.bump(g.noise(45, 4, 0.6, co).outputs["Fac"], 0.15))
    return m


def chrome(name):
    m, g = new_mat(name)
    g.set("Base Color", (0.75, 0.75, 0.76))
    g.set("Metallic", 1.0)
    g.set("Roughness", 0.18)
    return m


def plastic(name, col, rough=0.55):
    m, g = new_mat(name)
    co = g.coords("Object", rand_offset=1.0)
    nz = g.noise(30, 4, 0.5, co)
    g.set("Base Color", g.mix(nz.outputs["Fac"], tuple(c * 0.8 for c in col), col))
    g.set("Roughness", rough)
    g.set("Normal", g.bump(nz.outputs["Fac"], 0.08))
    return m


def pcb(name):
    """Exposed circuit board: dark green solder mask, gold traces and pads."""
    m, g = new_mat(name)
    co = g.coords("Object", rand_offset=1.0)
    v1 = g.n("ShaderNodeTexVoronoi", {"Scale": 9.0}, distance="MANHATTAN", feature="DISTANCE_TO_EDGE")
    g.l(co, v1.inputs["Vector"])
    traces = g.maprange(v1.outputs["Distance"], 0.012, 0.03, 1.0, 0.0)
    v2 = g.n("ShaderNodeTexVoronoi", {"Scale": 26.0}, distance="CHEBYCHEV")
    g.l(co, v2.inputs["Vector"])
    pads = g.maprange(v2.outputs["Distance"], 0.16, 0.2, 1.0, 0.0)
    gold = g.math("MAXIMUM", traces, pads, clamp=True)
    board = g.mix(g.noise(12, 4).outputs["Fac"], (0.01, 0.07, 0.035), (0.03, 0.16, 0.07))
    burn = g.maprange(g.noise(3, 6, 0.6, co).outputs["Fac"], 0.6, 0.72)
    board = g.mix(burn, board, (0.02, 0.02, 0.01))
    col = g.mix(gold, board, (0.85, 0.62, 0.22))
    g.set("Base Color", col)
    g.set("Metallic", gold)
    g.set("Roughness", g.mixf(gold, 0.45, 0.25))
    g.set("Normal", g.bump(gold, 0.3, 0.004))
    return m


def glass(name, tint=(0.8, 0.95, 1.0), rough=0.04):
    m, g = new_mat(name)
    g.set("Base Color", tint)
    g.set("Transmission Weight", 1.0)
    g.set("Roughness", rough)
    g.set("IOR", 1.45)
    return m


def emissive(name, col, strength=12.0, flicker_scale=0.0):
    m, g = new_mat(name)
    g.set("Base Color", (0, 0, 0))
    g.set("Roughness", 0.3)
    g.set("Emission Color", col)
    if flicker_scale:
        nz = g.noise(flicker_scale, 3, 0.5, g.coords("Object", rand_offset=1.0))
        g.set("Emission Strength", g.maprange(nz.outputs["Fac"], 0.3, 0.7, strength * 0.5, strength * 1.4))
    else:
        g.set("Emission Strength", strength)
    return m


def rubber(name, col=(0.03, 0.03, 0.03)):
    m, g = new_mat(name)
    co = g.coords("Object", rand_offset=1.0)
    nz = g.noise(40, 4, 0.6, co)
    dust = g.maprange(g.noise(6, 5, 0.6, co).outputs["Fac"], 0.55, 0.75)
    g.set("Base Color", g.mix(dust, col, (0.16, 0.14, 0.12)))
    g.set("Roughness", 0.75)
    g.set("Normal", g.bump(nz.outputs["Fac"], 0.15))
    return m


# ── rendering ──────────────────────────────────────────────────────────────
def objects_with_role(role):
    return [o for o in bpy.data.objects if o.get("role") == role]


def configure_pass(kind, samples):
    """color: creature only; shadow: only the shadow on the catcher; glow:
    emissive parts only, the rest held out (so occlusion stays right)."""
    sc = bpy.context.scene
    ground = bpy.data.objects["ground"]
    sc.cycles.samples = samples
    for o in bpy.data.objects:
        if o.type in ("CAMERA", "LIGHT") or o is ground:
            continue
        glow = bool(o.get("glow"))
        o.visible_camera = kind != "shadow"
        o.is_holdout = kind == "glow" and not glow
        o.visible_shadow = True
    ground.hide_render = kind != "shadow"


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
        configure_pass(kind, max(8, int(samples[kind] * scale)))
        for fr in frames:
            d, f = fr[0], fr[1]
            pose(*fr)
            p = os.path.join(out_dir, "%s_%s_%02d_%02d.png" % (name, kind, d, f))
            if os.path.exists(p) and os.environ.get("FL_SKIP_EXISTING"):
                continue
            render_to(p)
        print("PASS DONE", name, kind, len(frames))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def merge_static(anim):
    """Bake every mesh/curve that never moves relative to an animated node
    into one mesh per (node, glow) pair: far fewer objects to sync per frame
    (the scene is re-synced for every rendered frame). anim: set of objects
    that are posed per frame (empties or meshes); their own geometry stays."""
    dg = bpy.context.evaluated_depsgraph_get()
    groups = {}
    doomed = []

    def owner(o):
        p = o.parent
        while p is not None and p not in anim:
            p = p.parent
        return p

    for o in list(bpy.data.objects):
        if o in anim or o.type not in ("MESH", "CURVE", "EMPTY") or o.name == "ground":
            continue
        if o.hide_render:
            continue
        n = owner(o)
        if n is None:
            continue
        doomed.append(o)
        if o.type == "EMPTY":
            continue
        key = (n.name, bool(o.get("glow")))
        groups.setdefault(key, []).append(o)
    for (nname, glow), objs in groups.items():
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
        me = bpy.data.meshes.new("merged_%s_%d" % (nname, glow))
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(m)
        mo = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(mo)
        mo.parent = n
        mo.matrix_parent_inverse = Matrix.Identity(4)
        if glow:
            mo["glow"] = True
    for o in doomed:
        bpy.data.objects.remove(o, do_unlink=True)
    print("MERGED", len(doomed), "objects into", len(groups))
