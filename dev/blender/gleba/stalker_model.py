# Mire Stalker, round 3: the model. A spider-unit like the vanilla
# pentapods: the torso (shell, chimney crown, head) is one rotated sprite,
# the legs are separate segment sprites the engine stretches between hip,
# knee and foot. Design: v3/design.md in the media folder.
#
# Torso frame: +Y forward (north), body centre at (0, 0, HC).
import math, random
from mathutils import Vector, Matrix, noise
import gcommon as G

HC = 2.0                      # body centre height (tiles)
R0 = 1.5                     # shell planform radius
HT, HB = 0.62, 0.45           # dome height above / belly depth below the rim
LEG_O = [0.1, 0.3, 0.5, 0.7, 0.9]   # leg orientations (0 = north, clockwise), as vanilla
CROWN = [  # chimney (x, y, height, lip radius, lean x, lean y, broken)
    (-0.26, -0.30, 1.40, 0.34, -0.16, -0.36, False),
    (0.30, -0.52, 1.10, 0.30, 0.20, -0.30, False),
    (-0.66, 0.0, 0.92, 0.27, -0.34, -0.08, False),
    (0.44, 0.06, 0.74, 0.24, 0.26, 0.02, False),
    (-0.22, 0.34, 0.58, 0.21, -0.08, 0.12, False),
    (0.0, -0.92, 0.62, 0.25, 0.02, -0.24, True),
]
TEAL = (0.24, 1.0, 0.85)
PALE = (0.55, 1.0, 0.88)       # emissive tissue in the colour pass (the glow layer adds the hue)


def ori_to_xy(o, r=1.0):
    a = 2 * math.pi * o
    return Vector((math.sin(a) * r, math.cos(a) * r, 0))


# ── materials ──────────────────────────────────────────────────────────────
def m_shell():
    b = G.NB("shell")
    v = b.coords(1.0)
    pr = b.attr("plate")
    wear = b.attr("wear")
    tuck = b.attr("tuck")
    seam = b.attr("seam")
    moss = b.attr("moss")
    under = b.attr("under")
    mott = b.noise(v, 4.5, 8, 0.6, 0.3)
    fac = b.math("ADD", b.math("MULTIPLY", pr, 0.5), b.math("MULTIPLY", mott.outputs["Fac"], 0.85))
    plum = b.ramp(b.math("SUBTRACT", fac, 0.12), [(0.2, G.hexc("#1e0e22")), (0.5, G.hexc("#3c1d3a")), (0.8, G.hexc("#5e3150"))])
    # worn free edges go dusty mauve-ivory
    grit = b.noise(v, 30.0, 6, 0.7)
    wearn = b.math("MULTIPLY", wear, b.maprange(grit.outputs["Fac"], 0.3, 0.7, 0.45, 1.0))
    edge = b.mix(b.math("MULTIPLY", wearn, 0.7), plum, G.hexc("#8c6868"))
    edge = b.mix(b.math("MULTIPLY", b.attr("ring"), 0.45), edge, G.hexc("#140812"))
    # crevices: wet moss green in patches, dark dirt elsewhere
    mn = b.noise(v, 3.0, 5, 0.6, 0.5)
    mossmask = b.math("MULTIPLY", b.maprange(mn.outputs["Fac"], 0.42, 0.62), b.math("MAXIMUM", moss, b.math("MULTIPLY", tuck, 0.8)), clamp=True)
    moss_col = b.ramp(b.noise(v, 18.0, 4).outputs["Fac"], [(0.35, G.hexc("#2c4216")), (0.7, G.hexc("#6f8c30"))])
    c = b.mix(mossmask, edge, moss_col)
    # pale crusty lichen in patches, bruise-pink in the crevices
    lich = b.voronoi(b.coords(1.0), 7.0, "F1")
    lmask = b.math("MULTIPLY", b.maprange(lich.outputs["Distance"], 0.45, 0.15), b.maprange(b.noise(v, 1.6, 4, 0.6).outputs["Fac"], 0.42, 0.56), clamp=True)
    c = b.mix(b.math("MULTIPLY", lmask, 0.85), c, b.ramp(b.noise(v, 40.0, 4).outputs["Fac"], [(0.3, G.hexc("#8a8a6a")), (0.7, G.hexc("#c4bc98"))]))
    c = b.mix(b.math("MULTIPLY", tuck, 0.55), c, G.hexc("#7a2a48"))
    c = b.mix(b.math("MULTIPLY", tuck, 0.6), c, G.hexc("#120810"))
    belly = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#4a2434")), (0.7, G.hexc("#7a4c58"))])
    c = b.mix(under, c, belly)
    # darker toward the rim, a warmer bruise toward the crown
    zz = b.n("ShaderNodeSeparateXYZ")
    b.l(b.n("ShaderNodeTexCoord").outputs["Object"], zz.inputs[0])
    c = b.mix(b.maprange(zz.outputs["Z"], HC + 0.35, HC - 0.1, 0.0, 0.55), c, G.hexc("#120612"))
    c = b.mix(b.math("MULTIPLY", b.maprange(zz.outputs["Z"], HC + 0.3, HC + 0.7), 0.35), c, G.hexc("#8a3a56"))
    c = G.ao_dirt(b, c, 0.25, 0.2, (0.02, 0.01, 0.02), 1.0)
    b.set("Base Color", c)
    rn = b.noise(v, 9.0, 4)
    rough = b.maprange(rn.outputs["Fac"], 0.35, 0.65, 0.55, 0.82)
    b.set("Roughness", rough)
    b.set("Coat Weight", b.math("MULTIPLY", mossmask, 0.5))
    b.set("Coat Roughness", 0.15)
    b.set("Specular IOR Level", 0.3)
    # round 6: jewel-beetle structural colour on the plates (not on moss,
    # lichen, crevices, worn edges or the belly), oil-slick patches over it
    keep = b.math("MULTIPLY", b.math("SUBTRACT", 1.0, mossmask), b.math("SUBTRACT", 1.0, lmask))
    keep = b.math("MULTIPLY", keep, b.math("SUBTRACT", 1.0, under))
    keep = b.math("MULTIPLY", keep, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", tuck, 0.8)))
    keep = b.math("MULTIPLY", keep, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", wearn, 0.5)), clamp=True)
    oil = b.maprange(b.noise(v, 1.8, 3, 0.5).outputs["Fac"], 0.48, 0.62)
    G.jewel(b, keep, c, rough, thick=(220, 760), scale=0.9, metal=0.85, oil=oil, span=1.6)
    pores = b.voronoi(b.coords(1.0), 46.0, "F1")
    pit = b.maprange(pores.outputs["Distance"], 0.0, 0.22, 0.0, 1.0)
    fine = b.noise(v, 55.0, 4, 0.6)
    h = b.math("ADD", b.math("MULTIPLY", pit, 0.5), b.math("MULTIPLY", fine.outputs["Fac"], 0.5))
    wr = b.noise(b.coords(1.0), 14.0, 8, 0.7, 2.0)
    h = b.math("ADD", h, b.math("MULTIPLY", wr.outputs["Fac"], 0.6))
    h = b.math("ADD", h, b.math("MULTIPLY", lmask, 1.2))
    b.set("Normal", b.bump(h, 0.75, 0.02))
    b.emit(PALE, b.math("MULTIPLY", seam, 0.6))
    return b.done()


def m_chimney():
    b = G.NB("chimney")
    v = b.coords(1.0)
    rib = b.attr("rib")
    region = b.attr("region")    # 0 outer, 0.5 lip, 1 inner
    depth = b.attr("depth")      # inner depth 0..1
    base = b.attr("base")        # 1 at the base collar
    mott = b.noise(v, 6.0, 6, 0.6, 0.4)
    up = b.attr("up")            # 0 at the base .. 1 at the lip
    shade = b.math("ADD", b.math("MULTIPLY", rib, 0.45), b.math("MULTIPLY", mott.outputs["Fac"], 0.55))
    green = b.ramp(shade, [(0.2, G.hexc("#24340e")), (0.55, G.hexc("#4c6820")), (0.9, G.hexc("#8aa640"))])
    plum = b.ramp(shade, [(0.2, G.hexc("#1e0e20")), (0.8, G.hexc("#4a2444"))])
    outer = b.mix(b.maprange(up, 0.05, 0.45), plum, green)
    outer = b.mix(b.math("MULTIPLY", b.maprange(up, 0.7, 1.0), 0.5), outer, G.hexc("#a8b85a"))
    lip = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#5a2e3e")), (0.7, G.hexc("#8a5862"))])
    inner = b.ramp(depth, [(0.0, G.hexc("#6a4a3a")), (0.3, G.hexc("#2a1a1e")), (1.0, G.hexc("#0e0808"))])
    c = b.mix(b.maprange(region, 0.2, 0.45), outer, lip)
    c = b.mix(b.maprange(region, 0.6, 0.8), c, inner)
    c = G.ao_dirt(b, c, 0.25, 0.25, (0.02, 0.02, 0.01), 0.8)
    b.set("Base Color", c)
    b.set("Roughness", b.maprange(rib, 0.0, 1.0, 0.45, 0.28))
    # round 6: an oil-slick sheen on the wet outer walls
    b.set("Thin Film Thickness", b.math("MULTIPLY", b.maprange(b.noise(v, 3.0, 3).outputs["Fac"], 0.3, 0.7, 300, 820), b.maprange(region, 0.3, 0.0)))
    b.set("Thin Film IOR", 1.4)
    b.set("Coat Weight", 0.3)
    b.set("Coat Roughness", 0.12)
    b.set("Subsurface Weight", 0.15)
    b.set("Subsurface Radius", (0.4, 0.6, 0.2))
    b.set("Subsurface Scale", 0.05)
    fine = b.noise(v, 40.0, 4)
    b.set("Normal", b.bump(b.math("ADD", b.math("MULTIPLY", rib, 0.6), b.math("MULTIPLY", fine.outputs["Fac"], 0.4)), 0.35, 0.03))
    # glowing throat: strongest deep inside, a faint glow on the inner lip
    glow = b.math("MULTIPLY", b.maprange(region, 0.6, 0.9), b.maprange(depth, 0.2, 0.7, 0.0, 1.0))
    b.emit(PALE, b.math("MULTIPLY", glow, 0.5))
    return b.done()


def m_leg():
    b = G.NB("leg")
    v = b.coords(1.0)
    band = b.attr("band")       # 1 on the ivory joint bands
    keel = b.attr("keel")       # 1 along the dorsal keel
    mott = b.noise(v, 7.0, 6, 0.6, 0.4)
    c = b.ramp(mott.outputs["Fac"], [(0.3, G.hexc("#160a18")), (0.62, G.hexc("#2e1630")), (0.85, G.hexc("#4e2a48"))])
    c = b.mix(b.math("MULTIPLY", keel, 0.6), c, G.hexc("#7a5a68"))
    c = b.mix(band, c, G.hexc("#c8b496"))
    c = G.ao_dirt(b, c, 0.2, 0.25, (0.01, 0.005, 0.01), 0.8)
    b.set("Base Color", c)
    b.set("Roughness", 0.32)
    b.set("Coat Weight", 0.5)
    b.set("Coat Roughness", 0.08)
    G.jewel(b, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, band), 0.95), c, b.val(0.32), thick=(220, 760), scale=1.5, metal=0.85, span=1.5)
    fine = b.noise(v, 45.0, 5)
    cr = b.voronoi(b.coords(1.0), 16.0, "DISTANCE_TO_EDGE")
    h = b.math("ADD", b.math("MULTIPLY", b.maprange(cr.outputs["Distance"], 0.0, 0.06), 0.5), b.math("MULTIPLY", fine.outputs["Fac"], 0.4))
    b.set("Normal", b.bump(h, 0.4, 0.02))
    return b.done()


def m_bone():
    b = G.NB("bone")
    tip = b.attr("tip")
    nz = b.noise(b.coords(1.0), 20.0, 5)
    c = b.ramp(tip, [(0.0, G.hexc("#d8c5a0")), (0.55, G.hexc("#a88f6c")), (1.0, G.hexc("#2a1c18"))])
    c = b.mix(b.math("MULTIPLY", nz.outputs["Fac"], 0.2), c, G.hexc("#e8dcc0"))
    b.set("Base Color", c)
    b.set("Roughness", 0.3)
    b.set("Coat Weight", 0.6)
    b.set("Coat Roughness", 0.1)
    b.set("Normal", b.bump(nz.outputs["Fac"], 0.3, 0.02))
    return b.done()


def m_eye():
    b = G.NB("eye")
    lw = b.n("ShaderNodeLayerWeight", Blend=0.3)
    b.set("Base Color", (0.01, 0.0, 0.01))
    b.set("Roughness", 0.05)
    b.set("Coat Weight", 1.0)
    b.emit(PALE, b.maprange(lw.outputs["Facing"], 0.0, 0.7, 1.3, 0.2))
    return b.done()


def m_filament():
    b = G.NB("filament")
    tip = b.attr("tip")
    nz = b.noise(b.coords(3.0), 8.0, 4)
    c = b.ramp(nz.outputs["Fac"], [(0.3, G.hexc("#5a2a40")), (0.7, G.hexc("#8a4e62"))])
    b.set("Base Color", b.mix(tip, c, (0.7, 0.95, 0.9)))
    b.set("Subsurface Weight", 0.5)
    b.set("Subsurface Radius", (0.5, 0.2, 0.3))
    b.set("Subsurface Scale", 0.05)
    b.set("Roughness", 0.3)
    b.set("Coat Weight", 0.8)
    b.emit(PALE, b.math("MULTIPLY", b.maprange(tip, 0.7, 1.0), 6.0))
    return b.done()


# ── shell ──────────────────────────────────────────────────────────────────
# Tortoise layout: a row of vertebral plates down the midline, costal plates
# either side, a serrated ring of marginal plates at the rim. Plates are
# nearest-seed cells in planform coordinates (x, y) / R, with a noise warp so
# the seams wander. Each plate is domed, terraced by growth rings parallel to
# its edge, worn pale at its centre.
def _seeds():
    import random as _r
    rng = _r.Random(7)
    pts = [(0.0, 0.58), (0.04, 0.22), (-0.03, -0.14), (0.02, -0.52)]
    for sx in (-1, 1):
        for k, (a, r) in enumerate(((62, 0.66), (24, 0.72), (-16, 0.74), (-56, 0.68))):
            aa = math.radians(a + rng.uniform(-6, 6))
            pts.append((sx * math.cos(aa) * r, math.sin(aa) * r))
    # front and rear rim plates
    pts += [(0.0, 0.95), (-0.02, -0.92)]
    return pts


SEEDS = _seeds()
SEED_R = [G.hash01(i, 77) for i in range(len(SEEDS))]
N_MARG = 26


def planform(alpha):
    """Shell radius at math angle alpha (0 = +X, ccw): a rounded pentagon with
    notches where the legs come out, a serrated rim (one tooth per marginal
    plate), a little longer at the front."""
    r = 1.0
    for o in LEG_O:
        la = math.pi / 2 - 2 * math.pi * o
        d = math.atan2(math.sin(alpha - la), math.cos(alpha - la))
        r -= 0.06 * math.exp(-(d / 0.22) ** 2)
    q = (alpha / (2 * math.pi) * N_MARG) % 1.0
    r += 0.035 * (1 - abs(2 * q - 1)) ** 2
    r *= 1.0 + 0.06 * math.sin(alpha) - 0.03 * math.cos(2 * alpha)
    return R0 * r


def cells(px, py):
    """Nearest and second-nearest plate seeds of planform point (px, py)."""
    wx = px + 0.045 * noise.noise(Vector((px * 3.0, py * 3.0, 1.3)))
    wy = py + 0.045 * noise.noise(Vector((px * 3.0, py * 3.0, 7.9)))
    d1 = d2 = 9.0
    i1 = 0
    for i, (sx, sy) in enumerate(SEEDS):
        d = math.hypot(wx - sx, wy - sy)
        if d < d1:
            d2, d1, i1 = d1, d, i
        elif d < d2:
            d2 = d
    return i1, d1, d2


CROWN_C = (-0.12, -0.32)


def scute(px, py, s, seed=11):
    i, d1, d2 = cells(px, py)
    e = (d2 - d1)                     # ~ twice the distance to the seam
    pr = SEED_R[i]
    marginal = i >= 12
    amp = 0.035 if marginal else 0.05
    h = amp * (1 - math.exp(-e / 0.035))                   # crisp bevelled plate edge
    h += 0.012 * (1 - min(1.0, d1 / 0.35)) * (0.5 + pr)    # low domed centre
    terr = (e / 0.045) % 1.0
    h += 0.007 * G.smoothstep(0.0, 0.2, terr) * G.smoothstep(0.015, 0.05, e)  # growth terraces
    h += 0.008 * G.fbm(Vector((px, py, s)) * 6.0 + Vector((seed, 0, 0)), 3)
    h += 0.035 * G.fbm(Vector((px, py, 0.5)) * 2.2 + Vector((0, seed, 0)), 2)     # big lumps
    vd, vp = noise.voronoi(Vector((px * 15.0, py * 15.0, 0.3)), distance_metric="DISTANCE", exponent=2.5)
    pz = max(0.0, 1.0 - vd[0] / 0.45) ** 1.5 * G.smoothstep(0.02, 0.06, e)
    h += 0.03 * pz * (0.4 + 0.6 * G.hash01(int(vp[0].x * 97), int(vp[0].y * 89), 5))     # pustules
    h += 0.012 * G.fbm(Vector((px, py, 1.7)) * 16.0, 2)                                    # crust
    h += 0.09 * math.exp(-((px - CROWN_C[0]) ** 2 + (py - CROWN_C[1]) ** 2) / 0.12)   # the crown hump
    seam_d = math.hypot(px - CROWN_C[0], py - CROWN_C[1])
    crack = 1.0 - G.smoothstep(0.003, 0.012, e)
    seam = crack * (1.0 - G.smoothstep(0.35, 0.75, seam_d)) * G.smoothstep(0.0, 0.3, noise.noise(Vector((px * 4, py * 4, 3.3))) + 0.2)
    wear = G.smoothstep(0.08, 0.3, e) * (0.4 + 0.6 * pr)
    ring = 1.0 - G.smoothstep(0.0, 0.3, terr)
    tuck = 1.0 - G.smoothstep(0.0, 0.05, e)
    moss = (1.0 - G.smoothstep(0.25, 0.55, seam_d)) * 0.9
    return h, {"plate": pr, "wear": wear, "tuck": tuck, "seam": seam, "moss": moss, "ring": ring * G.smoothstep(0.02, 0.06, e)}


V_TOP, V_RIM = 0.56, 0.63        # param split: top dome | rim curl | underside
RHO_MAX = 1.07


def top_z(rho):
    return HT * (1 - min(1.0, rho) ** 2.6) - 0.07 * G.smoothstep(0.9, RHO_MAX, rho)


def shell_point(u, v, seed=11):
    """u around (0..1), v from the top pole (0) to the bottom pole (1): a low
    dome, a flared serrated rim skirt with a rolled edge, a darker belly."""
    alpha = 2 * math.pi * u
    R = planform(alpha)
    ca, sa = math.cos(alpha), math.sin(alpha)
    if v <= V_TOP:
        rho = RHO_MAX * (v / V_TOP) ** 0.9
        r = R * (rho if rho <= 1 else 1 + (rho - 1) * 1.5)
        z = top_z(rho)
        slope = HT * 2.6 * min(1.0, rho) ** 1.6 / R
        nrm = Vector((slope * ca, slope * sa, 1.0)).normalized()
        px, py = ca * min(rho, 1.04), sa * min(rho, 1.04)
        h, at = scute(px, py, rho, seed)
        h *= 1.0 - 0.5 * G.smoothstep(1.0, RHO_MAX, rho)
        h += 0.015 * math.sin(alpha * N_MARG) * G.smoothstep(0.9, 1.0, rho)
        at["under"] = 0.0
    elif v <= V_RIM:
        k = (v - V_TOP) / (V_RIM - V_TOP)
        th = math.pi * k
        r0 = R * (1 + (RHO_MAX - 1) * 1.5)
        z0 = top_z(RHO_MAX)
        r = r0 + 0.035 * math.sin(th)
        z = z0 - 0.07 * (1 - math.cos(th)) / 2
        nrm = Vector((ca * math.sin(th + 0.3), sa * math.sin(th + 0.3), math.cos(th))).normalized()
        px, py = ca * 1.04, sa * 1.04
        h, at = scute(px, py, 1.04, seed)
        h *= 0.3
        at["under"] = 0.0
        at["wear"] = max(at["wear"], 0.6 * math.sin(th))
    else:
        w = (v - V_RIM) / (1 - V_RIM)
        r0 = R * (1 + (RHO_MAX - 1) * 1.5)
        r = r0 * (1 - w) ** 0.75 * (1 - 0.1 * math.sin(math.pi * w))
        z = top_z(RHO_MAX) - 0.07 - HB * math.sin(w * math.pi / 2) ** 0.8
        nrm = Vector((ca * (1 - w), sa * (1 - w), -1.0)).normalized()
        p = Vector((ca, sa, w)) * 4.0
        h = 0.012 * math.sin(alpha * 22 + 6 * w) + 0.01 * G.fbm(p, 3)
        at = {"plate": 0.5, "wear": 0.0, "tuck": 0.3, "seam": 0.0, "moss": 0.0, "ring": 0.0, "under": G.smoothstep(0.0, 0.15, w)}
    pos = Vector((r * ca, r * sa, z)) + nrm * h + Vector((0, 0, HC))
    return pos, at


def build_shell(parent):
    me = G.grid_mesh("shell", 400, 220, shell_point, wrap_u=True, cap0=True, cap1=True)
    return G.obj("shell", me, M["shell"], parent, subsurf=1)


def shell_surface(x, y):
    """Height of the shell top at (x, y) (approximate, for placing details)."""
    alpha = math.atan2(y, x)
    R = planform(alpha)
    px, py = x / R, y / R
    hump = 0.09 * math.exp(-((px - CROWN_C[0]) ** 2 + (py - CROWN_C[1]) ** 2) / 0.12)
    return HC + top_z(min(1.0, math.hypot(x, y) / R)) + hump


# ── chimneys ───────────────────────────────────────────────────────────────
def funnel(name, base, height, r_lip, lean, broken, seed):
    """A fungal trumpet-chimney: a flared foot grown out of the shell, a
    slender ribbed neck, a bell that opens into a frilled, rolled lip, and
    the glowing throat going down inside. One revolved profile around a bent
    spine; attributes rib/region/depth/up drive the material."""
    import bmesh, bpy
    rng = random.Random(seed)
    top = base + Vector((lean[0], lean[1], height))
    spine = G.bezier(base, base + Vector((0, 0, height * 0.45)), base + Vector((lean[0] * 0.45, lean[1] * 0.45, height * 0.85)), top, 32)
    fr = G.frames_along(spine)
    r_neck = r_lip * rng.uniform(0.46, 0.55)
    r_foot = r_lip * 1.15
    ribs = rng.choice([8, 9, 10, 11])
    rib_phase = rng.random() * 6.28
    frill_n = rng.choice([7, 8, 9])
    prof = []   # (t along spine, radius, region, depth, up)
    N_OUT = 40
    t_end = 0.62 if broken else 1.0
    def rout(t):
        neck = r_neck * (1 + 0.08 * math.sin(t * 9 + seed))
        r = neck + (r_foot - neck) * math.exp(-(t / 0.16) ** 1.6)
        return r + (r_lip - r_neck) * max(0.0, (t - 0.5) / 0.5) ** 2.3

    for i in range(N_OUT + 1):
        t = t_end * i / N_OUT
        prof.append((t, rout(t), 0.0, 0.0, t))
    rl = prof[-1][1]
    if broken:
        for i in range(1, 5):
            prof.append((t_end + 0.008 * i, rl * (1 - 0.06 * i), 0.5, 0.0, 1.0))
        inner_r = rl * 0.7
    else:
        # rolled lip: curls out and down
        for i in range(1, 9):
            a = math.pi * 1.15 * i / 8
            prof.append((1.0 + 0.04 * math.sin(a), rl + 0.06 * math.sin(a * 0.5) + 0.03 * (1 - math.cos(a)) * 0.5, 0.5, 0.0, 1.0))
        inner_r = prof[-1][1] - 0.035
    N_IN = 16
    lip_t = prof[-1][0]
    for i in range(1, N_IN + 1):
        d = i / N_IN
        t = lip_t - d * (0.5 if not broken else 0.35)
        r = min(inner_r * (1 - 0.7 * d ** 1.2), rout(max(0.0, min(t_end, t))) * 0.72)
        prof.append((t, r, 1.0, d, 1.0))
    sides = 48
    bm = bmesh.new()
    attrs = {"rib": [], "region": [], "depth": [], "base": [], "up": []}
    rows = []
    L = len(spine) - 1
    for (t, r, region, depth, up) in prof:
        tt = min(1.0, max(0.0, t))
        idx = tt * L
        i0 = int(math.floor(idx))
        i1 = min(L, i0 + 1)
        f = idx - i0
        p = spine[i0].lerp(spine[i1], f)
        tg, nr, bn = fr[min(i0, L)]
        if t > 1.0:
            p = p + tg * (t - 1.0) * height
        row = []
        for s_ in range(sides):
            a = 2 * math.pi * s_ / sides
            ribv = 0.5 + 0.5 * math.cos(ribs * a + rib_phase + 0.7 * math.sin(3 * a + seed))
            rm = 1.0
            if region == 0.0:
                rm += 0.11 * (ribv - 0.5) * G.smoothstep(0.1, 0.35, t) * (1 - 0.5 * G.smoothstep(0.7, 1.0, t))
                rm += 0.04 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, t * 5 + seed)))
                rm += 0.12 * math.sin(frill_n * a + seed) * G.smoothstep(0.82, 1.0, t)
            elif region == 0.5:
                rm += 0.14 * math.sin(frill_n * a + seed) + 0.04 * math.sin(2 * frill_n * a + 1.3 * seed)
            else:
                rm += 0.10 * math.sin(frill_n * a + seed) * (1 - G.smoothstep(0.0, 0.3, depth))
            d = nr * math.cos(a) + bn * math.sin(a)
            row.append(bm.verts.new(p + d * r * rm))
            attrs["rib"].append(ribv if region == 0.0 else 0.5)
            attrs["region"].append(region)
            attrs["depth"].append(depth)
            attrs["base"].append(1.0 - G.smoothstep(0.0, 0.25, t) if region == 0.0 else 0.0)
            attrs["up"].append(up)
        rows.append(row)
    for a_, b2 in zip(rows, rows[1:]):
        for s_ in range(sides):
            k = (s_ + 1) % sides
            bm.faces.new((a_[s_], a_[k], b2[k], b2[s_]))
    c = bm.verts.new(spine[0])
    for k, v in (("rib", 0.5), ("region", 1.0), ("depth", 1.0), ("base", 0.0), ("up", 1.0)):
        attrs[k].append(v)
    last = rows[-1]
    for s_ in range(sides):
        bm.faces.new((c, last[s_], last[(s_ + 1) % sides]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    G.set_attrs(me, attrs)
    G.smooth(me)
    return me


def build_crown(parent):
    out = []
    for i, (x, y, h, rl, lx, ly, broken) in enumerate(CROWN):
        z = shell_surface(x, y) - 0.12
        me = funnel("chimney%d" % i, Vector((x, y, z)), h, rl, (lx, ly), broken, 100 + i)
        out.append(G.obj("chimney%d" % i, me, M["chimney"], parent, subsurf=1))
    return out


# ── head ───────────────────────────────────────────────────────────────────
HEAD_C = Vector((0, R0 * 0.86, HC - 0.28))


def head_point(u, v):
    alpha = 2 * math.pi * u
    phi = math.pi * v
    rx, ry, rz = 0.62, 0.52, 0.40
    x = rx * math.sin(phi) * math.cos(alpha)
    y = ry * math.sin(phi) * math.sin(alpha)
    z = rz * math.cos(phi)
    # wedge: flatter bottom, pushed forward
    if z < 0:
        z *= 0.65
    y += 0.12 * max(0.0, z / rz)
    s = phi / (math.pi / 2)
    at = {"plate": 0.5, "wear": 0.0, "tuck": 0.0, "seam": 0.0, "moss": 0.0, "under": 0.0, "ring": 0.0}
    h = 0.0
    if s < 1.05:
        # two rows of small plates over the brow
        ring = 0 if s < 0.5 else 1
        n = 5 if ring == 0 else 8
        q = alpha / (2 * math.pi) * n + 0.5 * ring
        w = q - math.floor(q)
        vv = (s - (0 if ring == 0 else 0.5)) / 0.5 if ring == 0 else (s - 0.5) / 0.55
        vv = max(0, min(1, vv))
        h = 0.04 * (0.2 + 0.8 * G.smoothstep(0, 0.9, vv)) * (0.7 + 0.3 * math.sin(math.pi * w)) - 0.015 * math.exp(-(min(w, 1 - w) / 0.05) ** 2)
        at.update({"plate": G.hash01(ring, math.floor(q), 5), "wear": G.smoothstep(0.75, 1.0, vv), "tuck": 1 - G.smoothstep(0, 0.2, vv)})
    else:
        at["under"] = 0.7
    n = Vector((x / rx ** 2, y / ry ** 2, z / rz ** 2)).normalized()
    return HEAD_C + Vector((x, y, z)) + n * h, at


def build_head(parent):
    me = G.grid_mesh("head", 96, 48, head_point, wrap_u=True, cap0=True, cap1=True)
    out = [G.obj("head", me, M["shell"], parent, subsurf=1)]
    # eye cluster: two arcs of glowing beads under the brow
    for i, (x, z, s) in enumerate([(-0.2, 0.06, 0.07), (0.2, 0.06, 0.07), (-0.34, 0.0, 0.05), (0.34, 0.0, 0.05),
                                   (-0.09, 0.14, 0.045), (0.09, 0.14, 0.045)]):
        p = HEAD_C + Vector((x, 0.5 - abs(x) * 0.35, z))
        me = G.grid_mesh("eye", 16, 8, lambda u, v, s=s, p=p: (p + Vector((s * math.sin(math.pi * v) * math.cos(2 * math.pi * u), s * math.sin(math.pi * v) * math.sin(2 * math.pi * u), s * math.cos(math.pi * v))), {}), cap0=True, cap1=True)
        out.append(G.obj("eye%d" % i, me, M["eye"], parent))
    # mandibles: hooked, serrated ivory horns
    for side in (-1, 1):
        b0 = HEAD_C + Vector((side * 0.24, 0.42, -0.12))
        pts = G.bezier(b0, b0 + Vector((side * 0.32, 0.30, -0.02)), b0 + Vector((side * 0.30, 0.78, -0.18)), b0 + Vector((side * 0.04, 0.95, -0.30)), 20)
        me = G.sweep("mand", pts, lambda t: 0.065 * (1 - t) ** 0.8 + 0.008, sides=12,
                     section=lambda t, a: 1.0 + 0.35 * max(0, math.cos(a)) * (1 - t),
                     attr_fn=lambda t, a: {"tip": G.smoothstep(0.55, 1.0, t)}, tip=0.06)
        out.append(G.obj("mand", me, M["bone"], parent, subsurf=1))
        for k in range(4):
            t = 0.3 + 0.15 * k
            i = int(t * 19)
            p = pts[i]
            d = (Vector((-side, 0.2, -0.3))).normalized()
            sp = [p, p + d * (0.09 - 0.012 * k)]
            me = G.sweep("serr", sp, lambda tt: 0.022 * (1 - tt) + 0.003, sides=6, attr_fn=lambda tt, a: {"tip": tt}, tip=0.02)
            out.append(G.obj("serr", me, M["bone"], parent))
    # palps: short feelers either side of the mouth
    for side in (-1, 1):
        b0 = HEAD_C + Vector((side * 0.42, 0.25, -0.18))
        pts = G.bezier(b0, b0 + Vector((side * 0.18, 0.15, -0.1)), b0 + Vector((side * 0.25, 0.35, -0.3)), b0 + Vector((side * 0.2, 0.42, -0.5)), 12)
        me = G.sweep("palp", pts, lambda t: 0.045 * (1 - 0.6 * t), sides=10, attr_fn=lambda t, a: {"tip": G.smoothstep(0.6, 1, t) * 0.6})
        out.append(G.obj("palp", me, M["leg"], parent, subsurf=1))
    return out


# ── rim details ────────────────────────────────────────────────────────────
def build_rim(parent, rng):
    out = []
    # ivory spikes off the rim scute edges, in uneven groups
    for k in range(22):
        o = (k / 22 + 0.013 * rng.random()) % 1.0
        if any(abs(((o - lo + 0.5) % 1) - 0.5) < 0.04 for lo in LEG_O):
            continue
        if rng.random() < 0.3:
            continue
        a = math.pi / 2 - 2 * math.pi * o
        R = planform(a)
        base = Vector((math.cos(a) * R * 0.98, math.sin(a) * R * 0.98, HC - 0.06))
        d = Vector((math.cos(a), math.sin(a), -0.35 + 0.3 * rng.random())).normalized()
        L = 0.18 + 0.22 * rng.random()
        pts = G.bezier(base - d * 0.08, base + d * L * 0.4, base + d * L * 0.8 + Vector((0, 0, -0.04)), base + d * L + Vector((0, 0, -0.1)), 10)
        me = G.sweep("rspike", pts, lambda t: 0.055 * (1 - t) ** 0.9 + 0.004, sides=10, attr_fn=lambda t, a: {"tip": G.smoothstep(0.5, 1.0, t)}, tip=0.03)
        out.append(G.obj("rspike", me, M["bone"], parent, subsurf=1))
    # hip sockets: plated stubs under the rim where the engine's legs start
    for o in LEG_O:
        u = ori_to_xy(o)
        a = math.pi / 2 - 2 * math.pi * o
        R = planform(a)
        p0 = Vector((u.x * R * 0.5, u.y * R * 0.5, HC - 0.3))
        p1 = Vector((u.x * (R + 0.05), u.y * (R + 0.05), HC - 0.26))
        pts = [p0.lerp(p1, i / 9) for i in range(10)]
        me = G.sweep("coxa", pts, lambda t: 0.26 - 0.08 * t + 0.03 * math.sin(t * math.pi * 3), sides=18,
                     attr_fn=lambda t, a: {"band": 0.0, "keel": max(0.0, math.cos(a)) ** 6})
        out.append(G.obj("coxa", me, M["leg"], parent, subsurf=1))
    # glowing filaments under the rear overhang
    for k in range(9):
        a = math.pi * 1.5 + (k - 4) * 0.22 + 0.08 * rng.random()
        R = planform(a)
        base = Vector((math.cos(a) * R * 0.75, math.sin(a) * R * 0.75, HC - 0.35))
        L = 0.5 + 0.45 * rng.random()
        sway = Vector((0.08 * rng.uniform(-1, 1), -0.12, 0))
        pts = G.bezier(base, base + Vector((0, 0, -L * 0.4)), base + sway + Vector((0, 0, -L * 0.75)), base + sway * 1.6 + Vector((0, 0, -L)), 14)
        me = G.sweep("fil", pts, lambda t: 0.028 * (1 - 0.5 * t) + 0.03 * math.exp(-((t - 0.97) / 0.04) ** 2), sides=8,
                     attr_fn=lambda t, a: {"tip": G.smoothstep(0.85, 0.97, t)})
        out.append(G.obj("fil", me, M["filament"], parent, subsurf=1))
    # an ivory knob near the centre of each side plate, spikes down the midline
    for i, (sx, sy) in enumerate(SEEDS[4:12]):
        a = math.atan2(sy, sx)
        R = planform(a)
        x, y = sx * R * 0.97, sy * R * 0.97
        if math.hypot(sx - CROWN_C[0], sy - CROWN_C[1]) < 0.45:
            continue
        z = shell_surface(x, y) + 0.01
        nrm = Vector((x * 0.6, y * 0.6, 1.4)).normalized()
        L = 0.2 + 0.1 * rng.random()
        pts = [Vector((x, y, z)) - nrm * 0.04 + nrm * L * t / 7 for t in range(8)]
        me = G.sweep("knob", pts, lambda t: 0.09 * (1 - t) ** 0.8 + 0.008, sides=12, attr_fn=lambda t, a: {"tip": G.smoothstep(0.4, 1.0, t) * 0.8}, tip=0.02)
        out.append(G.obj("knob", me, M["bone"], parent, subsurf=1))
    for k in range(5):
        y = R0 * (0.82 - k * 0.16)
        x = 0.02 * math.sin(k * 2.1)
        if abs(y - CROWN_C[1] * R0) < 0.45:
            continue
        z = shell_surface(x, y)
        d = Vector((0, 0.35, 1)).normalized()
        L = 0.16 - 0.015 * k
        pts = [Vector((x, y, z - 0.03)) + d * L * t / 7 for t in range(8)]
        me = G.sweep("dspike", pts, lambda t: 0.05 * (1 - t) + 0.006, sides=10, attr_fn=lambda t, a: {"tip": G.smoothstep(0.3, 1.0, t)}, tip=0.03)
        out.append(G.obj("dspike", me, M["bone"], parent, subsurf=1))
    # barnacle cluster on two plates, uneven
    for (cx, cy, n) in ((0.7, 0.55, 9), (-0.95, -0.55, 7), (0.25, 0.95, 5)):
        for i in range(n):
            x = cx + rng.uniform(-0.18, 0.18)
            y = cy + rng.uniform(-0.18, 0.18)
            z = shell_surface(x, y) - 0.02
            r = rng.uniform(0.035, 0.07)
            p = Vector((x, y, z))
            me = G.grid_mesh("barn", 14, 7, lambda u, v, p=p, r=r: (p + Vector((r * math.sin(math.pi * v * 0.6) * math.cos(2 * math.pi * u), r * math.sin(math.pi * v * 0.6) * math.sin(2 * math.pi * u), r * 0.9 * math.cos(math.pi * v * 0.6))), {"tip": 0.0}), cap0=True)
            out.append(G.obj("barn", me, M["bone"], parent))
    return out


M = {}


def build_torso():
    import bpy
    M.update(shell=m_shell(), chimney=m_chimney(), leg=m_leg(), bone=m_bone(), eye=m_eye(), filament=m_filament())
    rng = random.Random(31)
    root = bpy.data.objects.new("root", None)
    G.link(root, creature=False)
    build_shell(root)
    build_crown(root)
    build_head(root)
    build_rim(root, rng)
    return root


# ── legs: segment meshes for the engine's spider legs ──────────────────────
# Each is built along local +Z from 0 to its length, dorsal keel on local +X.
def _leg_section(keel_w=0.22, tri=0.1):
    def f(t, a):
        m = 1.0 + tri * math.cos(3 * a) + 0.28 * math.exp(-((math.atan2(math.sin(a), math.cos(a))) / keel_w) ** 2)
        return m
    return f


def thigh_mesh(L):
    def r(t):
        base = 0.30 * (1 - t) + 0.19 * t + 0.06 * math.sin(math.pi * min(1, t * 1.6))
        k = (t * 4.0 + 0.3) % 1.0
        return base * (1.0 + 0.13 * G.smoothstep(0.6, 0.97, k) - 0.1 * G.smoothstep(0.97, 1.0, k))
    pts = [Vector((0.03 * math.sin(math.pi * i / 47), 0, L * i / 47)) for i in range(48)]
    return G.sweep("thigh", pts, r, sides=20, section=_leg_section(),
                   attr_fn=lambda t, a: {"band": max(G.smoothstep(0.9, 0.96, t), 0.45 * G.smoothstep(0.8, 0.97, (t * 4.0 + 0.3) % 1.0)), "keel": math.exp(-(math.atan2(math.sin(a), math.cos(a)) / 0.3) ** 2)})


def shin_mesh(L):
    def r(t):
        base = 0.21 * (1 - t) + 0.085 * t
        k = (t * 5.0 + 0.2) % 1.0
        return base * (1.0 + 0.14 * G.smoothstep(0.6, 0.97, k) - 0.1 * G.smoothstep(0.97, 1.0, k))
    pts = [Vector((-0.04 * math.sin(math.pi * i / 55), 0, L * i / 55)) for i in range(56)]
    return G.sweep("shin", pts, r, sides=16, section=_leg_section(0.18, 0.08),
                   attr_fn=lambda t, a: {"band": max(G.smoothstep(0.0, 0.04, 0.06 - t), 0.4 * G.smoothstep(0.8, 0.97, (t * 5.0 + 0.2) % 1.0)), "keel": math.exp(-(math.atan2(math.sin(a), math.cos(a)) / 0.3) ** 2)})


def leg_spines(L, n, r0, r1, t0, t1, length, rake, seed):
    """Small ivory spines along the keel (+X), raked toward -Z."""
    out = []
    rng = random.Random(seed)
    for i in range(n):
        t = t0 + (t1 - t0) * (i + 0.5) / n + rng.uniform(-0.02, 0.02)
        r = r0 + (r1 - r0) * t
        base = Vector((r * 1.15, 0, L * t))
        d = Vector((1.0, rng.uniform(-0.2, 0.2), -rake)).normalized()
        ln = length * rng.uniform(0.7, 1.2)
        pts = [base - d * 0.02 + d * ln * k / 6 for k in range(7)]
        out.append(G.sweep("lsp", pts, lambda tt, ln=ln: 0.03 * (1 - tt) + 0.004, sides=8, attr_fn=lambda tt, a: {"tip": G.smoothstep(0.3, 1.0, tt)}, tip=0.02))
    return out


def knee_meshes():
    """The knee knob with its knife: a curved ivory blade rising up and out."""
    out = []
    knob = G.grid_mesh("knee", 40, 20, lambda u, v: (Vector((0.29 * math.sin(math.pi * v) * math.cos(2 * math.pi * u) * (1 + 0.08 * math.cos(6 * math.pi * u)),
                                                           0.26 * math.sin(math.pi * v) * math.sin(2 * math.pi * u) * (1 + 0.08 * math.cos(6 * math.pi * u)),
                                                           0.27 * math.cos(math.pi * v))),
                                                  {"band": G.smoothstep(0.55, 0.75, v) * 0.7, "keel": G.smoothstep(0.5, 0.0, v) * 0.6}), cap0=True, cap1=True)
    out.append(("leg", knob))
    # knife: from the top of the knee, up and outward (+Y outward, +Z up)
    b0 = Vector((0, 0.03, 0.18))
    pts = G.bezier(b0, b0 + Vector((0, 0.1, 0.36)), b0 + Vector((0, 0.42, 0.64)), b0 + Vector((0, 0.72, 0.72)), 20)
    out.append(("bone", G.sweep("knife", pts, lambda t: 0.11 * (1 - t) ** 0.9 + 0.008, sides=12,
                                section=lambda t, a: 1.0 + 0.6 * abs(math.sin(a)) * (1 - t),
                                attr_fn=lambda t, a: {"tip": G.smoothstep(0.5, 1.0, t)}, tip=0.05)))
    # two small barbs
    for (zz, yy, ln) in ((0.0, 0.22, 0.24), (-0.12, 0.18, 0.18)):
        b = Vector((0, yy, zz))
        pts = [b + Vector((0, 0.8, 0.25)).normalized() * ln * k / 6 for k in range(7)]
        out.append(("bone", G.sweep("barb", pts, lambda t: 0.03 * (1 - t) + 0.004, sides=8, attr_fn=lambda t, a: {"tip": t}, tip=0.02)))
    return out


def foot_meshes():
    """Foot: the shin's last segment ending in a hooked claw with two side
    hooks; tip at the origin, rising toward -Y (inward) and +Z."""
    out = []
    top = Vector((0, -0.26, 0.9))
    ank = Vector((0, -0.12, 0.42))
    tip = Vector((0, 0.02, 0.0))
    pts = G.bezier(top, top.lerp(ank, 0.6), ank.lerp(tip, 0.5), tip, 24)
    out.append(("leg", G.sweep("tarsus", pts, lambda t: 0.12 * (1 - t) ** 0.6 + 0.018, sides=14, section=_leg_section(0.2, 0.06),
                               attr_fn=lambda t, a: {"band": G.smoothstep(0.25, 0.32, t) * (1 - G.smoothstep(0.38, 0.45, t)), "keel": 0.3})))
    for s in (-1, 1):
        b = Vector((0, -0.04, 0.12))
        pts = G.bezier(b, b + Vector((s * 0.08, 0.04, -0.02)), b + Vector((s * 0.12, 0.08, -0.08)), b + Vector((s * 0.1, 0.1, -0.12)), 10)
        out.append(("bone", G.sweep("hook", pts, lambda t: 0.025 * (1 - t) + 0.004, sides=8, attr_fn=lambda t, a: {"tip": t}, tip=0.015)))
    return out
