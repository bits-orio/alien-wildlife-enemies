# Reusable scrap-creature parts: palette, plates, lofted limbs, capacitors,
# circuit boards, saw blades, cables, and a planar 2-bone IK.
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
import fl_lib as L

PALETTE = {}


def palette():
    """Fulgoran scrap colours (matches the vanilla scrap ore: cobalt blue and
    oxide red paint with gold glyphs, rust, gunmetal)."""
    if PALETTE:
        return PALETTE
    PALETTE["blue"] = L.painted("p_blue", (0.028, 0.075, 0.25), (0.62, 0.40, 0.08), "rings", 0.55, 0.3, 2.4)
    PALETTE["blue2"] = L.painted("p_blue2", (0.04, 0.11, 0.33), (0.55, 0.46, 0.2), "rings", 0.45, 0.25, 3.2)
    PALETTE["red"] = L.painted("p_red", (0.24, 0.035, 0.03), (0.6, 0.40, 0.09), "stripes", 0.5, 0.35, 3.0)
    PALETTE["maroon"] = L.painted("p_maroon", (0.15, 0.025, 0.035), (0.55, 0.37, 0.08), "rings", 0.5, 0.4, 2.0)
    PALETTE["gun"] = L.painted("p_gun", (0.12, 0.125, 0.135), None, None, 0.75, 0.3)
    PALETTE["rust"] = L.painted("p_rust", (0.26, 0.10, 0.04), None, None, 0.6, 0.9)
    PALETTE["ochre"] = L.painted("p_ochre", (0.34, 0.22, 0.05), (0.04, 0.04, 0.04), "stripes", 0.6, 0.45, 2.6)
    PALETTE["teal"] = L.painted("p_teal", (0.03, 0.15, 0.16), (0.5, 0.48, 0.4), "dots", 0.5, 0.35, 2.5)
    PALETTE["dark"] = L.metal("m_dark", (0.10, 0.10, 0.11), 0.5, 0.6, 0.4, 0.2)
    PALETTE["steel"] = L.metal("m_steel", (0.34, 0.34, 0.36), 0.35, 0.4, 0.3, 0.25)
    PALETTE["chrome"] = L.chrome("m_chrome")
    PALETTE["pcb"] = L.pcb("m_pcb")
    PALETTE["glass"] = L.glass("m_glass", (0.85, 0.97, 1.0))
    PALETTE["rubber"] = L.rubber("m_rubber")
    PALETTE["cab_red"] = L.plastic("c_red", (0.45, 0.04, 0.03))
    PALETTE["cab_yel"] = L.plastic("c_yel", (0.6, 0.45, 0.03))
    PALETTE["cab_blk"] = L.plastic("c_blk", (0.025, 0.025, 0.028))
    PALETTE["cab_blu"] = L.plastic("c_blu", (0.03, 0.10, 0.4))
    PALETTE["copper"] = L.metal("m_copper", (0.6, 0.28, 0.12), 0.3, 0.3, 0.2, 0.05)
    PALETTE["chip"] = L.plastic("m_chip", (0.02, 0.02, 0.022), 0.4)
    return PALETTE


PLATE_WEIGHTS = [("blue", 5), ("blue2", 2), ("red", 3), ("maroon", 2), ("gun", 3), ("rust", 2), ("ochre", 1), ("teal", 1)]


def pick_plate(rng):
    tot = sum(w for _, w in PLATE_WEIGHTS)
    r = rng.random() * tot
    for k, w in PLATE_WEIGHTS:
        r -= w
        if r <= 0:
            return PALETTE[k]
    return PALETTE["gun"]


def ell_point(center, radii, th, ph):
    return Vector((center[0] + radii[0] * math.cos(ph) * math.cos(th),
                   center[1] + radii[1] * math.cos(ph) * math.sin(th),
                   center[2] + radii[2] * math.sin(ph)))


def ell_normal(radii, th, ph):
    n = Vector((math.cos(ph) * math.cos(th) / radii[0], math.cos(ph) * math.sin(th) / radii[1], math.sin(ph) / radii[2]))
    return n.normalized()


def shell_plate(name, rng, center, radii, th0, th1, ph0, ph1, lift, m, parent, thick=0.028, bolts=True):
    """A dented curved plate covering an ellipsoid patch; the object origin is
    the patch centre (so it can splay about it). Returns (obj, centre, normal)."""
    thc, phc = (th0 + th1) / 2, (ph0 + ph1) / 2
    c = ell_point(center, radii, thc, phc)
    n = ell_normal(radii, thc, phc)
    bm = bmesh.new()
    nu, nv = 7, 6
    grid = []
    jit = [[(rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)) for _ in range(nv)] for _ in range(nu)]
    for i in range(nu):
        row = []
        for j in range(nv):
            u, v = i / (nu - 1), j / (nv - 1)
            ju, jv = (jit[i][j] if (i in (0, nu - 1) or j in (0, nv - 1)) else (0, 0))
            th = th0 + (th1 - th0) * (u + ju * 0.15)
            ph = ph0 + (ph1 - ph0) * (v + jv * 0.15)
            p = ell_point(center, radii, th, ph)
            nn = ell_normal(radii, th, ph)
            dent = 0.012 * math.sin(u * 7.1 + rng.random()) * math.sin(v * 5.3 + rng.random())
            p = p + nn * (lift + dent)
            row.append(bm.verts.new(p - c))
        grid.append(row)
    for i in range(nu - 1):
        for j in range(nv - 1):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    o = L.mesh_obj(name, bm, m, parent, smooth=True)
    o.location = c
    s = o.modifiers.new("sol", "SOLIDIFY")
    s.thickness = thick
    s.offset = -1
    L.bevel(o, 0.006, 2, 35)
    o["rest"] = [c.x, c.y, c.z]
    o["n"] = [n.x, n.y, n.z]
    if bolts:
        for k, (uu, vv) in enumerate(((0.12, 0.15), (0.88, 0.15), (0.12, 0.85), (0.88, 0.85), (0.5, 0.1))):
            if rng.random() < 0.25:
                continue
            th = th0 + (th1 - th0) * uu
            ph = ph0 + (ph1 - ph0) * vv
            p = ell_point(center, radii, th, ph) + ell_normal(radii, th, ph) * (lift + 0.004)
            nn = ell_normal(radii, th, ph)
            b = L.add_cyl(name + "_b%d" % k, 0.016, 0.014, (0, 0, 0), PALETTE["steel"], seg=6, parent=o)
            b.matrix_basis = Matrix.Translation(p - c) @ nn.to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o, c, n


def loft(name, path, wid, hei, m, parent=None, sides=8, cap=True, up=(0, 0, 1), smooth=True):
    """Tube along a polyline (local coords) with per-point width/height."""
    bm = bmesh.new()
    rings = []
    upv = Vector(up)
    for i, p in enumerate(path):
        p = Vector(p)
        if i == 0:
            t = Vector(path[1]) - p
        elif i == len(path) - 1:
            t = p - Vector(path[i - 1])
        else:
            t = Vector(path[i + 1]) - Vector(path[i - 1])
        t.normalize()
        side = t.cross(upv)
        if side.length < 1e-4:
            side = t.cross(Vector((0, 1, 0)))
        side.normalize()
        nrm = side.cross(t).normalized()
        ring = []
        for k in range(sides):
            a = 2 * math.pi * (k + 0.5) / sides
            off = side * (math.cos(a) * wid[i]) + nrm * (math.sin(a) * hei[i])
            ring.append(bm.verts.new(p + off))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(sides):
            a, b = rings[i][k], rings[i][(k + 1) % sides]
            c, d = rings[i + 1][(k + 1) % sides], rings[i + 1][k]
            bm.faces.new((a, b, c, d))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return L.mesh_obj(name, bm, m, parent, smooth=smooth)


def capacitor(name, parent, loc, rot, length=0.34, r=0.075, core_mat=None):
    """Glass capacitor: emissive core, ribbed metal end caps, cage rods,
    terminals. Returns the holder empty."""
    P = PALETTE
    h = L.empty(name, parent)
    h.matrix_basis = Matrix.Translation(loc) @ rot
    g = L.add_cyl(name + "_glass", r, length, (0, 0, 0), P["glass"], seg=28, parent=h)
    core = L.add_cyl(name + "_core", r * 0.55, length * 0.9, (0, 0, 0), core_mat, seg=20, parent=h)
    core["glow"] = True
    coil = L.add_torus(name + "_coil", r * 0.62, 0.006, (0, 0, 0), P["copper"], parent=h, seg=24, rseg=6)
    coil.scale = (1, 1, 1)
    for k in range(5):
        L.add_torus(name + "_c%d" % k, r * 0.6, 0.005, (0, 0, -length * 0.35 + k * length * 0.17), P["copper"], parent=h, seg=20, rseg=5)
    for s in (-1, 1):
        cap = L.add_cyl(name + "_cap%d" % s, r * 1.15, 0.05, (0, 0, s * (length / 2 + 0.02)), P["dark"], seg=24, parent=h, bev=0.008)
        for k in range(3):
            L.add_torus(name + "_rib%d%d" % (s, k), r * 1.17, 0.006, (0, 0, s * (length / 2 + 0.002 + k * 0.016)), P["steel"], parent=h, seg=24, rseg=5)
        L.add_cyl(name + "_term%d" % s, 0.012, 0.05, (r * 0.4, 0, s * (length / 2 + 0.065)), P["copper"], seg=8, parent=h)
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        L.add_cyl(name + "_rod%d" % k, 0.007, length, (math.cos(a) * r * 1.08, math.sin(a) * r * 1.08, 0), P["steel"], seg=6, parent=h)
    return h


def pcb_panel(name, parent, loc, rot, size, rng, led_mats):
    """Circuit board with chips, cans and a couple of LEDs (on +Z face)."""
    P = PALETTE
    h = L.empty(name, parent)
    h.matrix_basis = Matrix.Translation(loc) @ rot
    L.add_box(name + "_b", (size[0], size[1], 0.012), (0, 0, 0), P["pcb"], parent=h, bev=0.002)
    for k in range(rng.randint(3, 5)):
        w, d = rng.uniform(0.04, 0.09), rng.uniform(0.04, 0.08)
        x, y = rng.uniform(-size[0] / 2 + w, size[0] / 2 - w), rng.uniform(-size[1] / 2 + d, size[1] / 2 - d)
        L.add_box(name + "_chip%d" % k, (w, d, 0.012), (x, y, 0.012), P["chip"], parent=h, bev=0.002)
        for q in range(4):
            L.add_box(name + "_pin%d%d" % (k, q), (0.006, 0.012, 0.004), (x - w / 2 + (q + 0.5) * w / 4, y + d / 2 + 0.004, 0.008), P["steel"], parent=h)
    for k in range(rng.randint(2, 4)):
        x, y = rng.uniform(-size[0] / 2 + 0.03, size[0] / 2 - 0.03), rng.uniform(-size[1] / 2 + 0.03, size[1] / 2 - 0.03)
        can = L.add_cyl(name + "_can%d" % k, 0.016, 0.04, (x, y, 0.026), P["cab_blu"], seg=12, parent=h)
        L.add_cyl(name + "_cantop%d" % k, 0.0165, 0.003, (x, y, 0.047), P["steel"], seg=12, parent=h)
    for k, lm in enumerate(led_mats):
        x, y = rng.uniform(-size[0] / 2 + 0.02, size[0] / 2 - 0.02), rng.uniform(-size[1] / 2 + 0.02, size[1] / 2 - 0.02)
        led = L.add_sphere(name + "_led%d" % k, 0.009, (x, y, 0.01), lm, parent=h, seg=8, rings=5)
        led["glow"] = True
    return h


def saw_blade(name, parent, r=0.11, teeth=18):
    P = PALETTE
    h = L.empty(name, parent)
    bm = bmesh.new()
    pts = []
    for k in range(teeth * 2):
        a = 2 * math.pi * k / (teeth * 2)
        rr = r if k % 2 == 0 else r * 0.84
        a2 = a + (0.08 if k % 2 == 0 else 0)
        pts.append((rr * math.cos(a2), rr * math.sin(a2)))
    top = [bm.verts.new((x, y, 0.007)) for x, y in pts]
    bot = [bm.verts.new((x, y, -0.007)) for x, y in pts]
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    n = len(pts)
    for k in range(n):
        bm.faces.new((bot[k], bot[(k + 1) % n], top[(k + 1) % n], top[k]))
    L.mesh_obj(name + "_disc", bm, P["steel"], h)
    L.add_cyl(name + "_hub", r * 0.3, 0.03, (0, 0, 0), P["dark"], seg=16, parent=h, bev=0.004)
    for k in range(5):
        a = 2 * math.pi * k / 5
        L.add_cyl(name + "_hole%d" % k, r * 0.08, 0.018, (r * 0.55 * math.cos(a), r * 0.55 * math.sin(a), 0), PALETTE["chip"], seg=8, parent=h)
    return h


def gear(name, parent, r=0.1, teeth=12, th=0.03, m=None):
    bm = bmesh.new()
    pts = []
    for k in range(teeth * 4):
        a = 2 * math.pi * k / (teeth * 4)
        rr = r if (k % 4) in (1, 2) else r * 0.82
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    top = [bm.verts.new((x, y, th / 2)) for x, y in pts]
    bot = [bm.verts.new((x, y, -th / 2)) for x, y in pts]
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    n = len(pts)
    for k in range(n):
        bm.faces.new((bot[k], bot[(k + 1) % n], top[(k + 1) % n], top[k]))
    o = L.mesh_obj(name, bm, m or PALETTE["rust"], parent)
    L.bevel(o, 0.003, 1, 40)
    L.add_cyl(name + "_hub", r * 0.35, th * 1.4, (0, 0, 0), PALETTE["dark"], seg=12, parent=o)
    return o


def ik2(hip, foot, L1, L2):
    """Planar 2-bone IK, knee up. Returns yaw, femur elevation, tibia angle."""
    dx, dy = foot[0] - hip[0], foot[1] - hip[1]
    psi = math.atan2(dy, dx)
    D = math.hypot(dx, dy)
    H = hip[2] - foot[2]
    r = math.hypot(D, H)
    r = max(abs(L1 - L2) + 1e-3, min(r, L1 + L2 - 1e-3))
    phi = math.atan2(-H, D)
    c = (L1 * L1 + r * r - L2 * L2) / (2 * L1 * r)
    a1 = math.acos(max(-1, min(1, c)))
    e1 = phi + a1
    kx, kz = L1 * math.cos(e1), L1 * math.sin(e1)
    tx, tz = r * math.cos(phi), r * math.sin(phi)
    e2 = math.atan2(tz - kz, tx - kx)
    return psi, e1, e2


def seg_matrix(pos, psi, e):
    return Matrix.Translation(pos) @ Matrix.Rotation(psi, 4, "Z") @ Matrix.Rotation(-e, 4, "Y")


def knee_pos(hip, psi, e1, L1):
    return Vector(hip) + Vector((math.cos(psi) * math.cos(e1) * L1, math.sin(psi) * math.cos(e1) * L1, math.sin(e1) * L1))
