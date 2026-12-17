# Shared helpers for the "detail pass" (vanilla-level sprites), first used by
# the Cinder Mite pilot (cinder/mite.py). See DETAIL-METHOD.md for the method.
#
#   vanilla_rig()        key sun + sky matched to vanilla biter sprites
#   apply_pass_lights()  call after every set_pass (shadow pass: key light only)
#   shell()              a plate: open param surface -> solidify + bevel
#   edge-aware material helpers: film_on_edges(), chips(), dust(), cavity()
#
# Units: 1 Blender unit = 1 tile (before the creature's root scale), +Y north,
# ground z = 0. The camera and projection are ccommon's (45 deg ortho, a point
# at height z shows z tiles up).
import bpy, math
from mathutils import Vector, noise

# ── vanilla light, measured (see DETAIL-METHOD.md "Lighting") ───────────────
# From __base__ biter-run / spitter-run and their shadow sheets:
#   shadow centroid - body centroid = (1.14, 0.79) tiles (big biter),
#   (0.70, 0.47) tiles (spitter): ratio x/y = 1.44 .. 1.48 in both.
#   shadow bottom edge ~ the feet line (9 px at 64 px/tile lower, overhang),
#   so the light has no north/south component worth modelling.
#   => shadow = 1.44 tiles east per tile of height, straight east:
#      light FROM the west at atan(1/1.44) = 34.8 deg elevation.
#   shadow edge 20-80 % = 1.1 .. 1.4 px at 64 px/tile (a hard sun, ~2 deg),
#   alpha inside ~0.95.
#   luminance gradient over the colour sprites points to the upper left
#   (128 deg biter, 138 deg spitter): the key from the west plus a sky that
#   lights the tops.
KEY_TOWARD = Vector((-1.02, 0.0, 1.0)).normalized()   # direction TO the light (44.4 deg, see DETAIL-METHOD.md)
KEY_ANGLE = math.radians(2.0)
KEY_ENERGY = 5.0
KEY_COLOR = (1.0, 0.975, 0.94)
SKY_COLOR = (0.72, 0.72, 0.74)
SKY_STRENGTH = 0.28

RIG = {"key": None, "sky": None, "bounce": None, "rim": None}


def vanilla_rig(G):
    """Replace ccommon.reset()'s sun and fill with the vanilla-matched rig."""
    for name in ("sun", "fill"):
        o = bpy.data.objects.get(name)
        if o:
            bpy.data.objects.remove(o)
    key = bpy.data.lights.new("key", "SUN")
    key.energy = KEY_ENERGY
    key.angle = KEY_ANGLE
    key.color = KEY_COLOR
    ko = bpy.data.objects.new("key", key)
    bpy.context.scene.collection.objects.link(ko)
    ko.rotation_euler = KEY_TOWARD.to_track_quat("Z", "Y").to_euler()
    # a faint warm bounce from the ground (vanilla undersides are not black)
    b = bpy.data.lights.new("bounce", "SUN")
    b.energy = 0.25
    b.angle = math.radians(60)
    b.color = (0.9, 0.75, 0.62)
    bo = bpy.data.objects.new("bounce", b)
    bpy.context.scene.collection.objects.link(bo)
    bo.rotation_euler = Vector((0.3, -0.2, -1.0)).normalized().to_track_quat("Z", "Y").to_euler()
    # a faint cool rim from behind on the right, so the shadow-side silhouette
    # separates from dark ground (vanilla biters show one)
    r = bpy.data.lights.new("rim", "SUN")
    r.energy = 0.9
    r.angle = math.radians(8)
    r.color = (0.78, 0.86, 1.0)
    ro = bpy.data.objects.new("rim", r)
    bpy.context.scene.collection.objects.link(ro)
    ro.rotation_euler = Vector((0.75, 0.55, 0.38)).normalized().to_track_quat("Z", "Y").to_euler()
    RIG.update(key=key, bounce=b, rim=r, sky=G.STATE["world_bg"])
    G.STATE["world_bg"].inputs[0].default_value = (*SKY_COLOR, 1)


def apply_pass_lights(kind):
    """ccommon.set_pass resets the world strength; set ours per pass. The
    shadow pass keeps only the key sun so the catcher records a crisp cast
    shadow, not sky occlusion."""
    sky = RIG["sky"]
    RIG["key"].energy = KEY_ENERGY
    RIG["bounce"].energy = 0.0 if kind == "shadow" else 0.25
    RIG["rim"].energy = 0.0 if kind == "shadow" else 0.9
    if kind == "glow":
        sky.inputs[1].default_value = 0.0
    elif kind == "shadow":
        sky.inputs[1].default_value = 0.0
    else:
        sky.inputs[1].default_value = SKY_STRENGTH


# ── plates ─────────────────────────────────────────────────────────────────
def shell(G, name, nu, nv, fn, mat, parent, thick=0.012, bevel=0.004, bevel_angle=35, smooth=True):
    """A plate: fn(u, v) -> (xyz, attrs) over u, v in [0, 1] (open patch, no
    wrap). Each vertex also gets 'edge': distance (in units) to the patch
    border, measured along the surface, for chips, temper tint and film."""
    pts = {}
    for j in range(nv + 1):
        for i in range(nu + 1):
            pts[i, j] = fn(i / nu, j / nv)
    # border distance by a few passes of a chamfer distance over the grid
    INF = 1e9
    dist = {k: (0.0 if (k[0] in (0, nu) or k[1] in (0, nv)) else INF) for k in pts}
    nb = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))
    for _ in range(2):
        for order in (sorted(pts), sorted(pts, reverse=True)):
            for (i, j) in order:
                p = pts[i, j][0]
                for di, dj in nb:
                    q = (i + di, j + dj)
                    if q in pts:
                        d = dist[q] + (pts[q][0] - p).length
                        if d < dist[i, j]:
                            dist[i, j] = d

    def f2(u, v):
        i, j = round(u * nu), round(v * nv)
        xyz, at = pts[i, j]
        at = dict(at)
        at["edge"] = dist[i, j]
        return xyz, at

    me = G.grid_mesh(name, nu, nv, f2, wrap_u=False)
    if not smooth:
        for p in me.polygons:
            p.use_smooth = False
    o = G.obj(name, me, mat, parent)
    if thick:
        s = o.modifiers.new("solid", "SOLIDIFY")
        s.thickness = thick
        s.offset = -1.0
        s.use_even_offset = False   # even offset spikes on displaced, cracked plates
        s.use_rim = True
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 3              # small, rounded bevel: a thin bright highlight line
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(bevel_angle)
        b.harden_normals = False
    return o


def adaptive(o, px=1.0):
    """Cycles adaptive subdivision (last modifier) so the material's
    displacement output becomes real micro-geometry: pits, chips, ridges and
    cracks cast their own tiny shadows. px = target micro-polygon edge in
    raw render pixels."""
    m = o.modifiers.new("adaptive", "SUBSURF")
    m.subdivision_type = "SIMPLE"
    m.use_adaptive_subdivision = True
    m.adaptive_space = "PIXEL"
    m.adaptive_pixel_size = px
    m.levels = 0                  # light viewport; Cycles dices it at render
    return m


def merge_meshes(name, meshes):
    """One mesh from several (vertices, faces and FLOAT point attributes),
    so a leg and its spines are one object."""
    import numpy as np
    verts, faces, attrs, off = [], [], {}, 0
    names = set()
    for me in meshes:
        names |= {a.name for a in me.attributes if a.domain == "POINT" and a.data_type == "FLOAT" and not a.name.startswith(".")}
    for me in meshes:
        n = len(me.vertices)
        co = np.zeros(n * 3)
        me.vertices.foreach_get("co", co)
        verts.extend(co.reshape(-1, 3).tolist())
        for poly in me.polygons:
            faces.append([off + i for i in poly.vertices])
        for an in names:
            a = me.attributes.get(an)
            vals = np.zeros(n)
            if a is not None:
                a.data.foreach_get("value", vals)
            attrs.setdefault(an, []).extend(vals.tolist())
        off += n
    out = bpy.data.meshes.new(name)
    out.from_pydata(verts, [], faces)
    for an, vals in attrs.items():
        a = out.attributes.new(an, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)
    for p in out.polygons:
        p.use_smooth = True
    for me in meshes:
        bpy.data.meshes.remove(me)
    return out


def displace(b, height, scale=1.0, mid=0.0):
    """Material displacement (object units, along the normal); with
    adaptive() on the object it is true geometry, otherwise bump."""
    d = b.n("ShaderNodeDisplacement")
    d.inputs["Midlevel"].default_value = mid
    d.inputs["Scale"].default_value = scale
    b.l(height, d.inputs["Height"])
    b.l(d.outputs[0], b.out.inputs["Displacement"])
    b.m.displacement_method = "BOTH"
    return d


def convex(b, dist=0.01):
    """1 on convex edges and ridges (AO 'inside' mode), for bright wear."""
    ao = b.n("ShaderNodeAmbientOcclusion", Distance=dist)
    ao.inside = True
    ao.samples = 8
    return b.maprange(ao.outputs["AO"], 0.85, 0.45)


# ── material helpers (all take a ccommon.NB builder) ───────────────────────
def edge_mask(b, edge_attr, near=0.004, far=0.03):
    """1 on a plate's border, 0 inside it."""
    return b.maprange(b.attr(edge_attr) if isinstance(edge_attr, str) else edge_attr, near, far, 1.0, 0.0)


def up_facing(b, lo=0.4, hi=0.9):
    geo = b.n("ShaderNodeNewGeometry")
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(geo.outputs["Normal"], sep.inputs[0])
    return b.maprange(sep.outputs["Z"], lo, hi)


def cavity(b, dist=0.05):
    """0 in crevices, 1 on open surfaces (ray-traced AO inside the shader)."""
    ao = b.n("ShaderNodeAmbientOcclusion", Distance=dist)
    ao.samples = 8
    return ao.outputs["AO"]


def film_masked(b, vec, mask, lo=250.0, hi=370.0, scale=2.6, ior=1.55):
    """Thin film only where mask > 0: thickness = mask * (lo..hi + grazing).
    Where the mask fades the film thins through ~40..150 nm, which is where
    real oxide films show the temper colours (straw, bronze, purple, blue),
    so a soft mask edge tints the plate borders by itself."""
    n = b.noise(vec, scale, 3, 0.5, 0.6)
    t = b.maprange(n.outputs["Fac"], 0.3, 0.7, lo, hi)
    lw = b.n("ShaderNodeLayerWeight", Blend=0.5)
    t = b.math("ADD", t, b.math("MULTIPLY", lw.outputs["Facing"], 40.0))
    t = b.math("MULTIPLY", t, mask)
    b.set("Thin Film Thickness", t)
    b.set("Thin Film IOR", ior)
    return t


def crack_field(p, freq, seed=0.0):
    """Voronoi crack field at point p (mathutils), domain-warped so cells are
    irregular polygons, not round bubbles. Returns (edge_distance in units,
    cell_hash 0..1, offset of p from its cell's seed in units)."""
    q = Vector(p) * freq + Vector((seed, seed * 1.7, seed * 0.3))
    w = Vector((noise.noise(q * 0.5 + Vector((3.1, 0, 0))), noise.noise(q * 0.5 + Vector((0, 5.3, 0))), noise.noise(q * 0.5 + Vector((0, 0, 7.7)))))
    qq = q + w * 0.35
    d, pts = noise.voronoi(qq, distance_metric="DISTANCE")
    c = pts[0]
    h = (math.sin(c.x * 12.9898 + c.y * 78.233 + c.z * 37.719) * 43758.5453) % 1.0
    return (d[1] - d[0]) * 0.5 / freq, h, (qq - c) / freq
