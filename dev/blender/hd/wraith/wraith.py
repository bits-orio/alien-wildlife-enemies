# Arc Wraith, HD detail round: a storm-glass jelly with lightning for a heart.
#   blender -b -P wraith.py -- <out_dir> <mode> ...
# modes:
#   look            quick look frames (colour + both glows) for iteration
#   closeup gamecloseup   perspective review renders (calm and mad)
#   reviewfile      (alone) the review .blend: calm and mad, game camera
#   body_run body_attack death tend_run     production frames
#
# Layers (see wraith_lua_template.lua): the bell, heart, inner organs and
# oral arms are radially symmetric and the light never turns, so they look
# the same from every direction: the "body" layer is ONE row of frames shared
# by all 16 directions. Only the trailing tendrils depend on the direction:
# the "tend" layer has 8 directions (each serves two game directions).
# Units: game tiles, the model at its in-game size (no SIZE multiplier).
import sys, os, math, random, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, noise as mnoise
import wlib as W

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/wraith-hd"
MODES = argv[1:] or ["look"]

# The heart sits 3.04 tiles up, which the unstretched 45 deg camera shows
# 2.15 tiles up on screen: where the old sprite drew it, so the beam source
# offset, tether and discharge offsets in fulgora.lua stay valid.
HOVER = 2.68           # rim height above the ground
H = 0.86               # bell height above the rim
TH_MAX = math.radians(98)
A = 0.80               # bell radius scale (rim radius ~0.9)
LOBES = 16
NA, NV = 320, 48       # bell mesh: around, apex->rim
HEART_Z = 0.40         # heart centre above the rim (in the bell frame)
N_TENT = 16
TENT_N = 64

TAU = 2 * math.pi
SPECTRUM = [(0.0, (1.0, 0.12, 0.3)), (0.14, (1.0, 0.5, 0.08)), (0.28, (0.95, 0.95, 0.15)), (0.42, (0.2, 1.0, 0.45)),
            (0.56, (0.1, 0.85, 1.0)), (0.7, (0.2, 0.35, 1.0)), (0.84, (0.6, 0.2, 1.0)), (1.0, (1.0, 0.12, 0.3))]

# ── colour palettes (the user: bright colour, never grey) ──────────────────
# Surface colours ("surf") and emission colours per mood. A is the
# recommendation; WR_PALETTE=A|B|C picks one.
PALETTES = {
    "A": {  # storm violet: indigo glass, cyan canals and beads, magenta organs
        "name": "A storm violet",
        "surf": {"bell": ((0.22, 0.10, 0.86), (0.50, 0.28, 1.0)), "cavity": (0.16, 0.04, 0.48),
                 "canal": (0.36, 0.66, 1.0), "memb": ((0.62, 0.06, 0.58), (1.0, 0.34, 0.86)),
                 "manu": (0.46, 0.22, 1.0), "arm": ((0.42, 0.14, 0.92), (1.0, 0.42, 0.9)),
                 "tent": (0.34, 0.10, 0.80), "bead": (0.40, 0.82, 1.0), "pinch": (0.20, 0.03, 0.46),
                 "bulb": (0.62, 0.16, 0.92), "rhop": (0.55, 0.9, 1.0), "core": (0.9, 0.86, 1.0)},
        "calm": {"core": (0.66, 0.40, 1.0), "bolt": (0.68, 0.46, 1.0), "canal": (0.42, 0.30, 1.0),
                 "memb": (0.85, 0.2, 1.0), "rhop": (0.55, 0.7, 1.0), "bead": (0.62, 0.36, 1.0), "arm": (0.75, 0.3, 1.0),
                 "globe": (0.55, 0.32, 1.0), "crackle": (0.7, 0.55, 1.0)},
        "mad": {"core": (0.86, 0.92, 1.0), "bolt": (0.7, 0.88, 1.0), "canal": (0.35, 0.7, 1.0),
                "memb": (0.95, 0.35, 1.0), "rhop": (0.6, 0.95, 1.0), "bead": (0.45, 0.85, 1.0), "arm": (0.85, 0.45, 1.0),
                "globe": (0.6, 0.7, 1.0), "crackle": (0.75, 0.9, 1.0)},
    },
    "B": {  # aurora: teal-cyan glass, magenta canals and beads, violet heart
        "name": "B aurora teal",
        "surf": {"bell": ((0.02, 0.42, 0.62), (0.16, 0.80, 0.92)), "cavity": (0.0, 0.2, 0.36),
                 "canal": (1.0, 0.36, 0.82), "memb": ((0.42, 0.1, 0.8), (0.72, 0.4, 1.0)),
                 "manu": (0.1, 0.6, 0.85), "arm": ((0.06, 0.5, 0.8), (0.75, 0.4, 1.0)),
                 "tent": (0.04, 0.40, 0.62), "bead": (1.0, 0.42, 0.86), "pinch": (0.0, 0.16, 0.3),
                 "bulb": (0.3, 0.7, 0.95), "rhop": (1.0, 0.6, 0.95), "core": (0.92, 0.86, 1.0)},
        "calm": {"core": (0.3, 0.85, 1.0), "bolt": (0.35, 0.85, 1.0), "canal": (0.9, 0.3, 0.85),
                 "memb": (0.6, 0.3, 1.0), "rhop": (0.5, 1.0, 0.95), "bead": (0.3, 0.9, 1.0), "arm": (0.35, 0.75, 1.0),
                 "globe": (0.3, 0.8, 1.0), "crackle": (0.4, 0.9, 1.0)},
        "mad": {"core": (0.86, 0.7, 1.0), "bolt": (0.85, 0.6, 1.0), "canal": (1.0, 0.35, 0.9),
                "memb": (0.75, 0.35, 1.0), "rhop": (1.0, 0.6, 1.0), "bead": (1.0, 0.45, 0.95), "arm": (0.85, 0.45, 1.0),
                "globe": (0.8, 0.55, 1.0), "crackle": (0.9, 0.7, 1.0)},
    },
    "C": {  # plasma: magenta-rose glass, gold canals and beads
        "name": "C plasma magenta-gold",
        "surf": {"bell": ((0.62, 0.04, 0.48), (0.98, 0.34, 0.80)), "cavity": (0.34, 0.0, 0.26),
                 "canal": (1.0, 0.74, 0.18), "memb": ((0.9, 0.36, 0.06), (1.0, 0.68, 0.2)),
                 "manu": (0.8, 0.2, 0.7), "arm": ((0.7, 0.1, 0.6), (1.0, 0.7, 0.3)),
                 "tent": (0.58, 0.06, 0.48), "bead": (1.0, 0.78, 0.22), "pinch": (0.32, 0.0, 0.22),
                 "bulb": (0.95, 0.4, 0.7), "rhop": (1.0, 0.85, 0.4), "core": (1.0, 0.92, 0.8)},
        "calm": {"core": (1.0, 0.5, 0.85), "bolt": (1.0, 0.55, 0.9), "canal": (1.0, 0.6, 0.2),
                 "memb": (1.0, 0.45, 0.15), "rhop": (1.0, 0.75, 0.35), "bead": (1.0, 0.55, 0.85), "arm": (1.0, 0.4, 0.75),
                 "globe": (1.0, 0.45, 0.85), "crackle": (1.0, 0.6, 0.9)},
        "mad": {"core": (1.0, 0.92, 0.7), "bolt": (1.0, 0.88, 0.6), "canal": (1.0, 0.75, 0.2),
                "memb": (1.0, 0.55, 0.15), "rhop": (1.0, 0.9, 0.5), "bead": (1.0, 0.8, 0.3), "arm": (1.0, 0.6, 0.5),
                "globe": (1.0, 0.75, 0.6), "crackle": (1.0, 0.92, 0.65)},
    },
}
PALETTE = PALETTES[os.environ.get("WR_PALETTE", "A")]


def vivid(c, k=float(os.environ.get("WR_VIVID", "1.35"))):
    """Push a surface colour's saturation up (same hue and value): the glass
    picks up white reflections, so the albedo starts beyond the target."""
    import colorsys
    h, sat, v = colorsys.rgb_to_hsv(*c)
    return colorsys.hsv_to_rgb(h, min(1.0, sat * k), v)


SURF = {k: (tuple(vivid(c) for c in v) if isinstance(v[0], tuple) else vivid(v)) for k, v in PALETTE["surf"].items()}

# emission strengths per pass (colours come from the palette); the glow was
# toned down a notch after the first review so the glass shading reads by day
K = {
    "color": {"core": 6.0, "globe": 0.3, "bolt": 9.0, "rim": 0.0, "canal": 0.12, "memb": 0.05, "rhop": 4.0,
              "bead": 1.6, "arm": 0.1, "crackle": 0.0},
    "glowcalm": {"core": 4.5, "globe": 0.6, "bolt": 5.0, "rim": 0.55, "canal": 0.17, "memb": 0.1, "rhop": 5.0,
                 "bead": 2.2, "arm": 0.16, "crackle": 0.0},
    "glowmad": {"core": 7.0, "globe": 1.0, "bolt": 9.0, "rim": 0.85, "canal": 0.3, "memb": 0.16, "rhop": 7.5,
                "bead": 3.2, "arm": 0.28, "crackle": 14.0},
}


def _pal(kind, mood):
    out = {}
    for g, k in K[kind].items():
        col = (1, 1, 1) if g == "rim" else PALETTE[mood].get(g, (1, 1, 1))
        if kind == "color" and g == "core":
            col = SURF["core"]
        out[g] = (col, k)
    return out


PAL = {"color": _pal("color", "calm"), "glowcalm": _pal("glowcalm", "calm"), "glowmad": _pal("glowmad", "mad")}
# the tendril glow is rendered once in the mad colours; calm tints it in game
PAL["glowtend"] = PAL["glowmad"]
PAL["shadow"] = PAL["color"]
# beauty (review close-ups): lit like the colour pass, glowing like the game
PAL["beauty_calm"] = {g: (c, k * (1.0 if g == "core" else 0.45)) for g, (c, k) in PAL["glowcalm"].items()}
PAL["beauty_mad"] = {g: (c, k * (1.0 if g == "core" else 0.45)) for g, (c, k) in PAL["glowmad"].items()}


def tend_tint_calm():
    """Calm tint for the (mad-coloured) tendril glow: calm bead / mad bead,
    scaled to the calm strength."""
    c, m = PALETTE["calm"]["bead"], PALETTE["mad"]["bead"]
    r = [min(1.5, ci / max(mi, 0.05)) for ci, mi in zip(c, m)]
    mx = max(r)
    k = K["glowcalm"]["bead"] / K["glowmad"]["bead"]
    return [round(x / mx * k, 3) for x in r]


S = W.S


# ── geometry of the bell ───────────────────────────────────────────────────
def notchness(a):
    """1 in the 16 notches between lappets, 0 at a lappet's centre."""
    return (1 - abs(math.cos(LOBES / 2 * a))) ** 3


def ridge(a):
    return abs(math.cos(LOBES / 2 * a)) ** 0.55


def vmax(a):
    return 1.0 - 0.075 * notchness(a)


def outer(a, v, P):
    """Outer bell surface at angle a, profile v (0 apex .. 1 nominal rim)."""
    th = v * TH_MAX
    lob = 1 + 0.045 * v ** 0.9 * (ridge(a) - 0.62)
    # a raised welt along each crease: real relief that catches a thin highlight
    cr = abs(math.cos(LOBES / 2 * a))
    lob += 0.012 * v ** 0.7 * max(0.0, 1 - cr / 0.3) ** 2
    r = A * math.sin(th) * (1 + 0.15 * v * v) * lob
    z = H * math.cos(th) - 0.05 * v * v
    # the margin turns slightly in (velar curl)
    curl = W.smooth((v - 0.88) / 0.12)
    r -= 0.035 * curl
    z -= 0.02 * curl
    c, fl = P["c"], P["fl"]
    k = 1 - 0.13 * c * v ** 1.6 + 0.17 * fl * v ** 1.6
    r *= k
    z += H * (0.07 * c * v * v - 0.08 * fl * v * v) + 0.04 * c
    p = Vector((r * math.cos(a), r * math.sin(a), z))
    w = P.get("wob", 0.0)
    if w:
        ph = P["t"] * TAU
        q = Vector((math.cos(a) * 1.6, math.sin(a) * 1.6, v * 2.0))
        n = mnoise.noise(q + Vector((math.cos(ph) * 0.6, math.sin(ph) * 0.6, 0))) * w
        p += Vector((math.cos(a), math.sin(a), 0.4)) * n * v
    return p * P.get("s", 1.0)


def thick(v, vm):
    t = 0.026 + 0.09 * max(0.0, 1 - v / vm) ** 1.7
    x = (v / vm - 0.86) / 0.14
    if x > 0:
        t *= math.sqrt(max(0.0, 1 - min(1.0, x) ** 2))
    return t


def surf_frame(a, v, P, e=1e-3):
    p = outer(a, v, P)
    pa = outer(a + e, v, P) - outer(a - e, v, P)
    pv = outer(a, min(v + e, 1.2), P) - outer(a, max(v - e, 0.0), P)
    n = pa.cross(pv)
    if n.length < 1e-9:
        n = Vector((0, 0, 1))
    n.normalize()
    if n.dot(p - Vector((0, 0, 0.25 * H))) < 0:
        n = -n
    return p, n


def mid(a, v, P, depth=0.5):
    """A point inside the bell wall (depth 0 outer .. 1 inner)."""
    vm = vmax(a)
    vv = min(v, vm)
    p, n = surf_frame(a, vv, P)
    return p - n * thick(vv, vm) * depth


def bell_v(j):
    """profile sample spacing: denser at the rim"""
    x = j / NV
    return 1 - (1 - x) ** 1.25


class Bell:
    def __init__(self, name, m, parent):
        bm = bmesh.new()
        lay = {k: bm.verts.layers.float.new(k) for k in ("vv", "inner", "ridge", "ang", "rimd")}
        self.rows = []      # (j, side) per ring
        top = bm.verts.new((0, 0, 1))
        for k in lay:
            top[lay[k]] = 0.0
        rings = []
        for side, js in (("o", range(1, NV + 1)), ("i", range(NV - 1, 0, -1))):
            for j in js:
                ring = []
                for i in range(NA):
                    a = TAU * i / NA
                    vt = bell_v(j) * vmax(a)
                    vx = bm.verts.new((0, 0, 0))
                    vx[lay["vv"]] = vt
                    vx[lay["inner"]] = 1.0 if side == "i" else 0.0
                    vx[lay["ridge"]] = ridge(a)
                    vx[lay["ang"]] = i / NA
                    vx[lay["rimd"]] = (1 - bell_v(j))
                    ring.append(vx)
                rings.append(ring)
                self.rows.append((j, side))
        bot = bm.verts.new((0, 0, 0.5))
        bot[lay["inner"]] = 1.0
        for i in range(NA):
            bm.faces.new((top, rings[0][i], rings[0][(i + 1) % NA]))
        for r in range(len(rings) - 1):
            A0, B0 = rings[r], rings[r + 1]
            for i in range(NA):
                bm.faces.new((A0[(i + 1) % NA], A0[i], B0[i], B0[(i + 1) % NA]))
        last = rings[-1]
        for i in range(NA):
            bm.faces.new((bot, last[(i + 1) % NA], last[i]))
        self.o = W.mesh_obj(name, bm, m, parent)
        me = self.o.data
        for k in lay:   # bmesh float layers -> point attributes
            pass

    def pose(self, P):
        grid = {}
        for j in range(0, NV + 1):
            for i in range(NA):
                a = TAU * i / NA
                vm = vmax(a)
                v = bell_v(j) * vm if j > 0 else 0.0
                grid[i, j] = (outer(a, v, P), v, vm)
        co = []
        apex = grid[0, 0][0]
        co += [apex.x, apex.y, apex.z]
        inner_pts = {}
        for j in range(1, NV + 1):
            for i in range(NA):
                p, v, vm = grid[i, j]
                pa = grid[(i + 1) % NA, j][0] - grid[(i - 1) % NA, j][0]
                pv = grid[i, min(j + 1, NV)][0] - grid[i, j - 1][0]
                n = pa.cross(pv)
                if n.length < 1e-12:
                    n = Vector((0, 0, 1))
                n.normalize()
                if n.dot(p - Vector((0, 0, 0.25 * H))) < 0:
                    n = -n
                inner_pts[i, j] = p - n * thick(v, vm)
        for (j, side) in self.rows:
            for i in range(NA):
                p = grid[i, j][0] if side == "o" else inner_pts[i, j]
                co += [p.x, p.y, p.z]
        ia = apex - Vector((0, 0, thick(0.0, 1.0)))
        co += [ia.x, ia.y, ia.z]
        me = self.o.data
        me.vertices.foreach_set("co", co)
        me.update()


def set_point_attrs(o, attrs):
    me = o.data
    for k, vals in attrs.items():
        at = me.attributes.get(k) or me.attributes.new(k, "FLOAT", "POINT")
        at.data.foreach_set("value", vals)


# ── materials ──────────────────────────────────────────────────────────────
class Mats:
    """All materials of one wraith instance; emission handles per group."""

    def __init__(self, sfx=""):
        self.sfx = sfx
        self.em = {}         # group -> list of (rgb_socket_node, value_node)
        self.lvl = {}        # value nodes driven per frame (pulse etc.)

    def emit(self, g, group, col_in=None, k_in=None):
        """Emission = palette colour x palette strength x optional factor."""
        rgb = g.n("ShaderNodeRGB")
        val = g.n("ShaderNodeValue")
        self.em.setdefault(group, []).append((rgb, val))
        col = rgb.outputs[0] if col_in is None else g.mixc(1.0, rgb.outputs[0], col_in)
        if col_in is not None:
            mx = g.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
            mx.inputs["Factor"].default_value = 1.0
            g.l(rgb.outputs[0], mx.inputs[6])
            g.l(col_in, mx.inputs[7])
            col = mx.outputs[2]
        g.set("Emission Color", col)
        s = val.outputs[0] if k_in is None else g.mul(val.outputs[0], k_in)
        g.set("Emission Strength", s)
        return val

    def shadow_mix(self, g, st):
        """Shadow rays pass through by st (0 opaque .. 1 invisible)."""
        lp = g.n("ShaderNodeLightPath")
        tr = g.n("ShaderNodeBsdfTransparent")
        mix = g.n("ShaderNodeMixShader")
        fac = g.mul(lp.outputs["Is Shadow Ray"], st)
        g.l(fac, mix.inputs[0])
        g.l(g.bsdf.outputs[0], mix.inputs[1])
        g.l(tr.outputs[0], mix.inputs[2])
        g.l(mix.outputs[0], g.out.inputs["Surface"])

    def new(self, name):
        return W.new_mat(name + self.sfx)

    def build(self):
        self.bell = self.bell_glass()
        self.canal = self.canal_mat()
        self.memb = self.membrane()
        self.manu = self.manubrium()
        self.arm = self.oral_arm()
        self.core = self.heart_core()
        self.globe = self.heart_globe()
        self.bolt = self.lightning("Lightning", "bolt")
        self.crackle = self.lightning("Bell crackle (mad)", "crackle")
        self.rhop = self.rhopalia()
        self.tent = self.tendril()
        self.bulb = self.tendril_bulb()
        self.veil = self.veil_mat()
        self.hold = self.holdout_mat()
        self.veil_glow = self.black_mat("Veil (tendril glow pass only)", 0.78)
        self.hold_glow = self.black_mat("Holdout (tendril glow pass only)", 1.0)
        return self

    def spectrum_hue(self, g, k_ang=1.0, k_face=0.8):
        """Hue sweeps with the angle round the bell and with the view angle."""
        ang = g.attr("ang")
        lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.5})
        h = g.add(g.mul(ang, 2.0 * k_ang), g.mul(lw.outputs["Facing"], k_face))
        h = g.math("FRACT", h)
        return g.ramp(h, SPECTRUM)

    def bell_glass(self):
        m, g = self.new("Bell glass")
        vv, ridge_a, inner = g.attr("vv"), g.attr("ridge"), g.attr("inner")
        co = g.coord("Object")
        # mesoglea: clear storm glass with a milky violet body, so the key
        # light still models the dome (lit west side, shadow east side)
        # storm clouds in the glass: wispy (stretched, warped) milky patches
        stretch = g.n("ShaderNodeMapping")
        g.l(co, stretch.inputs["Vector"])
        stretch.inputs["Scale"].default_value = (1.0, 1.0, 2.6)
        milk = g.noise(stretch.outputs[0], 2.4, 5, 0.62, 1.4)
        tint = g.ramp(milk.outputs["Fac"], [(0.35, SURF["bell"][0]), (0.7, SURF["bell"][1])])
        # cavity: creases and the turned-in margin darken (AO in the shader)
        ao = g.n("ShaderNodeAmbientOcclusion", {"Distance": 0.06})
        ao.samples = 8
        cav = g.maprange(ao.outputs["AO"], 0.3, 1.0, 0.45, 1.0)
        tint = g.mixc(1.0, tint, tint)
        mxc = g.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        g.l(g.sub(1.0, cav), mxc.inputs["Factor"])
        g.l(tint, mxc.inputs[6])
        mxc.inputs[7].default_value = (*SURF["cavity"], 1)
        g.set("Base Color", mxc.outputs[2])
        g.set("Transmission Weight", g.maprange(milk.outputs["Fac"], 0.4, 0.72, 0.93, 0.72))
        g.set("Subsurface Weight", 0.12)
        g.set("Subsurface Radius", (0.05, 0.04, 0.09))
        g.set("Subsurface Scale", 0.6)
        g.set("Roughness", g.maprange(g.noise(co, 9.0, 2, 0.5).outputs["Fac"], 0.35, 0.65, 0.05, 0.11))
        g.set("IOR", 1.42)
        try:
            g.set("Dispersion", 0.35)
        except Exception:
            pass
        g.set("Coat Weight", 0.35)
        g.set("Coat Roughness", 0.035)
        g.set("Coat IOR", 1.5)
        # storm-glass crazing: a fine fracture net (bump) that catches glints
        vor = g.n("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        vor.inputs["Scale"].default_value = 26.0
        warp = g.noise(co, 4.0, 2, 0.5)
        wv = g.n("ShaderNodeVectorMath", operation="SCALE")
        g.l(warp.outputs["Color"], wv.inputs[0])
        wv.inputs[3].default_value = 0.12
        cw = g.n("ShaderNodeVectorMath", operation="ADD")
        g.l(co, cw.inputs[0])
        g.l(wv.outputs[0], cw.inputs[1])
        g.l(cw.outputs[0], vor.inputs["Vector"])
        crack = g.maprange(vor.outputs["Distance"], 0.0, 0.045, 1.0, 0.0)
        crack = g.mul(crack, g.maprange(g.noise(co, 2.2, 2, 0.5).outputs["Fac"], 0.42, 0.6))
        # ribs: sharpened lobe ridges; and a low organic wobble
        rib = g.maprange(ridge_a, 0.2, 1.0, 0.0, 1.0)
        # relief at three scales: lobes (mesh), crazing + swell (medium),
        # grain (fine)
        fine = g.noise(co, 95.0, 2, 0.6).outputs["Fac"]
        bump_h = g.add(g.add(g.mul(crack, -0.5), g.mul(g.noise(co, 6.0, 3, 0.6).outputs["Fac"], 0.35)), g.mul(fine, 0.1))
        bmp = g.n("ShaderNodeBump", {"Strength": 0.22, "Distance": 0.004})
        g.l(bump_h, bmp.inputs["Height"])
        g.set("Normal", bmp.outputs[0])
        # the coat stays smooth: a clean window highlight over the crazed glass
        # thin film only on hard edges: the rim lip and the rib crests
        rim = g.maprange(vv, 0.86, 0.975, 0.0, 1.0, smooth=True)
        crest = g.maprange(ridge_a, 0.86, 0.99, 0.0, 0.6, smooth=True)
        mask = g.math("MAXIMUM", rim, g.mul(crest, g.maprange(vv, 0.25, 0.6)))
        tn = g.noise(co, 3.5, 2, 0.5)
        thick = g.mul(g.maprange(tn.outputs["Fac"], 0.3, 0.7, 280.0, 520.0), mask)
        g.set("Thin Film Thickness", thick)
        g.set("Thin Film IOR", 1.6)
        # prismatic rim light + faint glowing ribs (glow passes)
        spec = self.spectrum_hue(g)
        rim_e = g.mul(g.math("POWER", g.maprange(vv, 0.9, 0.985), 2.0), g.maprange(inner, 0.0, 1.0, 1.0, 0.6))
        rib_e = g.mul(g.mul(crest, 0.08), g.maprange(vv, 0.3, 0.8))
        e_col = g.mixc(g.math("MINIMUM", g.mul(rib_e, 3.0), 1.0), spec, (0.5, 0.35, 1.0))
        self.emit(g, "rim", col_in=e_col, k_in=g.add(rim_e, rib_e))
        # shadow: about 0.4 through the whole jelly, darker where grazing
        lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.35})
        st = g.maprange(lw.outputs["Facing"], 0.0, 1.0, 0.95, 0.78)
        self.shadow_mix(g, st)
        return m

    def canal_mat(self):
        m, g = self.new("Radial canals and veins")
        g.set("Base Color", SURF["canal"])
        g.set("Roughness", 0.25)
        g.set("Transmission Weight", 0.55)
        g.set("Subsurface Weight", 0.4)
        g.set("Subsurface Radius", (0.02, 0.015, 0.03))
        uv = g.n("ShaderNodeUVMap").outputs["UV"]
        sep = g.n("ShaderNodeSeparateXYZ")
        g.l(uv, sep.inputs[0])
        k = g.maprange(sep.outputs["Y"], 0.0, 1.0, 1.0, 0.5)
        self.emit(g, "canal", k_in=k)
        self.shadow_mix(g, 0.6)
        return m

    def membrane(self):
        m, g = self.new("Inner membranes")
        co = g.coord("Object")
        n = g.noise(co, 14.0, 4, 0.6)
        g.set("Base Color", g.ramp(n.outputs["Fac"], [(0.35, SURF["memb"][0]), (0.65, SURF["memb"][1])]))
        g.set("Roughness", 0.22)
        g.set("Transmission Weight", 0.3)
        g.set("Subsurface Weight", 0.5)
        g.set("Subsurface Radius", (0.03, 0.015, 0.04))
        g.set("Sheen Weight", 0.6)
        g.set("Sheen Tint", (0.8, 0.7, 1.0))
        bmp = g.n("ShaderNodeBump", {"Strength": 0.4, "Distance": 0.003})
        g.l(n.outputs["Fac"], bmp.inputs["Height"])
        g.set("Normal", bmp.outputs[0])
        self.emit(g, "memb", k_in=g.maprange(n.outputs["Fac"], 0.4, 0.7, 0.3, 1.0))
        self.shadow_mix(g, 0.35)
        return m

    def manubrium(self):
        m, g = self.new("Manubrium glass")
        g.set("Base Color", SURF["manu"])
        g.set("Roughness", 0.06)
        g.set("Transmission Weight", 0.8)
        g.set("IOR", 1.38)
        self.emit(g, "arm", k_in=0.5)
        self.shadow_mix(g, 0.7)
        return m

    def oral_arm(self):
        m, g = self.new("Oral arms (frills)")
        uv = g.n("ShaderNodeUVMap").outputs["UV"]
        sep = g.n("ShaderNodeSeparateXYZ")
        g.l(uv, sep.inputs[0])
        # the ruffled edges (u near 0 and 0.5 of a flat ribbon) are milky
        edge = g.math("ABSOLUTE", g.math("SINE", g.mul(sep.outputs["X"], TAU)))
        edge = g.maprange(edge, 0.55, 0.95)
        g.set("Base Color", g.mixc(edge, SURF["arm"][0], SURF["arm"][1]))
        g.set("Roughness", 0.1)
        g.set("Transmission Weight", g.maprange(edge, 0.0, 1.0, 0.75, 0.35))
        g.set("IOR", 1.38)
        g.set("Thin Film Thickness", g.mul(edge, 380.0))
        bmp = g.n("ShaderNodeBump", {"Strength": 0.4, "Distance": 0.003})
        g.l(g.noise(g.coord("Object"), 40.0, 3, 0.6).outputs["Fac"], bmp.inputs["Height"])
        g.set("Normal", bmp.outputs[0])
        g.set("Thin Film IOR", 1.5)
        self.emit(g, "arm", k_in=g.add(g.mul(edge, 1.5), 0.2))
        self.shadow_mix(g, 0.55)
        return m

    def heart_core(self):
        m, g = self.new("Heart core")
        g.set("Base Color", (0.9, 0.88, 1.0))
        g.set("Roughness", 0.2)
        lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.3})
        # white-hot centre, coloured limb
        col = g.mixc(g.math("POWER", lw.outputs["Facing"], 2.0), (1.0, 1.0, 1.0), (0.55, 0.4, 1.0))
        self.emit(g, "core", col_in=col)
        self.shadow_mix(g, 0.3)
        return m

    def heart_globe(self):
        m, g = self.new("Heart globe (plasma shell)")
        g.set("Base Color", (0.9, 0.86, 1.0))
        g.set("Roughness", 0.01)
        g.set("Transmission Weight", 1.0)
        g.set("IOR", 1.15)
        lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.25})
        self.emit(g, "globe", k_in=g.math("POWER", lw.outputs["Fresnel"], 3.0))
        self.shadow_mix(g, 0.8)
        return m

    def lightning(self, name, group):
        m, g = self.new(name)
        g.set("Base Color", (0.9, 0.9, 1.0))
        g.set("Roughness", 0.3)
        lw = g.n("ShaderNodeLayerWeight", {"Blend": 0.5})
        col = g.mixc(g.math("POWER", lw.outputs["Facing"], 3.0), (1, 1, 1), (0.6, 0.5, 1.0))
        self.emit(g, group, col_in=col)
        self.shadow_mix(g, 1.0)
        return m

    def rhopalia(self):
        m, g = self.new("Rhopalia (rim sense beads)")
        g.set("Base Color", SURF["rhop"])
        g.set("Roughness", 0.08)
        g.set("Coat Weight", 1.0)
        self.emit(g, "rhop")
        self.shadow_mix(g, 0.4)
        return m

    def tendril(self):
        m, g = self.new("Tendrils (beaded)")
        uv = g.n("ShaderNodeUVMap").outputs["UV"]
        sep = g.n("ShaderNodeSeparateXYZ")
        g.l(uv, sep.inputs[0])
        v = sep.outputs["Y"]
        # bead and pinch masks come from per-vertex attributes: each tendril
        # has its own bead count, spacing jitter and bead sizes
        bead = g.attr("beadf")
        pinch = g.attr("pinchf")
        g.set("Base Color", g.mixc(bead, SURF["tent"], SURF["bead"]))
        g.set("Base Color", g.mixc(pinch, g.bsdf.inputs["Base Color"].links[0].from_socket, SURF["pinch"]))
        g.set("Roughness", g.maprange(bead, 0.0, 1.0, 0.18, 0.05))
        g.set("Transmission Weight", g.maprange(bead, 0.0, 1.0, 0.7, 0.45))
        g.set("Coat Weight", 0.5)
        g.set("IOR", 1.4)
        bmp = g.n("ShaderNodeBump", {"Strength": 0.35, "Distance": 0.002})
        g.l(g.add(g.mul(pinch, -1.0), g.mul(g.noise(g.coord("Object"), 70.0, 2, 0.6).outputs["Fac"], 0.3)), bmp.inputs["Height"])
        g.set("Normal", bmp.outputs[0])
        # the charge travels down the tendril: brighter beads in a moving band
        tv = g.n("ShaderNodeValue")
        tv.label = "tendril phase"
        self.tphase = tv
        band = g.math("FRACT", g.sub(g.mul(v, 1.6), tv.outputs[0]))
        band = g.math("POWER", band, 3.0)
        k = g.mul(g.math("POWER", bead, 3.0), g.add(0.35, g.mul(band, 1.6)))
        k = g.add(k, g.mul(g.maprange(v, 0.93, 1.0), 2.0))   # the tip bead
        self.emit(g, "bead", k_in=k)
        self.shadow_mix(g, 0.6)
        return m

    def tendril_bulb(self):
        m, g = self.new("Tendril bulbs")
        g.set("Base Color", SURF["bulb"])
        g.set("Roughness", 0.12)
        g.set("Transmission Weight", 0.4)
        g.set("Subsurface Weight", 0.4)
        self.emit(g, "bead", k_in=0.25)
        self.shadow_mix(g, 0.4)
        return m

    def veil_mat(self):
        """Stand-in for the bell in the tendril layer: tendrils behind the
        glass come through dimmed (the body layer draws the glass itself)."""
        m, g = self.new("Veil (tendril pass only)")
        tr = g.n("ShaderNodeBsdfTransparent")
        ho = g.n("ShaderNodeHoldout")
        mix = g.n("ShaderNodeMixShader")
        mix.inputs[0].default_value = 0.78     # ~5 % left after the two walls (the bell is cloudy)
        g.l(tr.outputs[0], mix.inputs[1])
        g.l(ho.outputs[0], mix.inputs[2])
        g.l(mix.outputs[0], g.out.inputs["Surface"])
        return m

    def black_mat(self, name, k):
        """Glow passes render on an opaque black film, where Holdout does not
        hide anything: block with a black, non-scattering surface instead."""
        m, g = self.new(name)
        tr = g.n("ShaderNodeBsdfTransparent")
        em = g.n("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 0.0
        mix = g.n("ShaderNodeMixShader")
        mix.inputs[0].default_value = k
        g.l(tr.outputs[0], mix.inputs[1])
        g.l(em.outputs[0], mix.inputs[2])
        g.l(mix.outputs[0], g.out.inputs["Surface"])
        return m

    def holdout_mat(self):
        m, g = self.new("Holdout (tendril pass only)")
        ho = g.n("ShaderNodeHoldout")
        g.l(ho.outputs[0], g.out.inputs["Surface"])
        return m

    def set_palette(self, kind, lvl):
        pal = PAL[kind]
        for group, lst in self.em.items():
            col, k = pal.get(group, ((1, 1, 1), 0.0))
            for rgb, val in lst:
                rgb.outputs[0].default_value = (*col, 1)
                val.outputs[0].default_value = k * lvl.get(group, lvl.get("all", 1.0))


TENT_BEADS = 15


# ── the creature ───────────────────────────────────────────────────────────
class Wraith:
    def __init__(self, sfx="", origin=(0, 0, 0)):
        self.M = Mats(sfx).build()
        M = self.M
        self.root = W.empty("Arc Wraith" + sfx, None, origin)
        self.body = W.empty("Body" + sfx, self.root)
        self.bell = Bell("Bell (storm glass)" + sfx, M.bell, self.body)
        self.bell_attrs()
        # inner organs follow the bell pulse through this frame
        self.core = W.empty("Bell core" + sfx, self.body)
        self.heart = self.sphere("Heart core" + sfx, 0.085, M.core, self.core, (0, 0, HEART_Z), 24, 12)
        self.globe = self.sphere("Heart globe" + sfx, 0.19, M.globe, self.core, (0, 0, HEART_Z), 40, 20)
        self.globe.modifiers.new("sol", "SOLIDIFY").thickness = 0.008
        self.membranes = [W.Tube("Inner membrane %d" % k + sfx, 40, 12, M.memb, self.core) for k in range(4)]
        self.manu = W.Tube("Manubrium" + sfx, 24, 24, M.manu, self.core)
        self.arms = [W.Tube("Oral arm %d" % k + sfx, 40, 16, M.arm, self.core) for k in range(4)]
        self.canals = W.Multi("Radial canals" + sfx, 32, 24, 6, M.canal, self.body)
        self.veins = W.Multi("Branching veins" + sfx, 140, 8, 5, M.canal, self.body)
        self.ring = W.Tube("Ring canal" + sfx, NA + 1, 6, M.canal, self.body, cap=False)
        self.bolts = W.Multi("Heart lightning" + sfx, 40, 17, 5, M.bolt, self.body)
        self.crackle = W.Multi("Bell crackle (mad)" + sfx, 72, 17, 5, M.crackle, self.body)
        self.rhop = [self.sphere("Rhopalium %d" % k + sfx, 0.024, M.rhop, self.body, (0, 0, 0), 12, 6) for k in range(8)]
        self.bulbs = [self.sphere("Tendril bulb %d" % k + sfx, 0.032, M.bulb, self.body, (0, 0, 0), 12, 8,
                                  (1, 1, 1.5)) for k in range(N_TENT)]
        self.tents = [W.Tube("Tendril %d" % k + sfx, TENT_N, 8, M.tent, self.root) for k in range(N_TENT)]
        self.tparams = tent_params()
        for tb, tp in zip(self.tents, self.tparams):
            bf, pf = [], []
            for i in range(TENT_N):
                b, pn = bead_profile(i / (TENT_N - 1), tp)
                bf += [b] * 8
                pf += [pn] * 8
            set_point_attrs(tb.o, {"beadf": bf, "pinchf": pf})
        self.light = bpy.data.lights.new("Heart light" + sfx, "POINT")
        self.light.shadow_soft_size = 0.06
        lo = bpy.data.objects.new("Heart light" + sfx, self.light)
        W.link(lo, None, self.core)
        lo.location = (0, 0, HEART_Z)
        self.light_obj = lo
        self.veins_plan = vein_plan()
        self.heart.visible_diffuse = False       # the heart lights the jelly only through its point light
        self.heart.visible_glossy = True
        # face winding: pose once, then let bmesh orient every closed mesh
        # outward; the topology never changes, so it stays right per frame
        self.pose(0, "run", 16)
        for o in self.groups()["body"] + self.groups()["tend"]:
            if o.type != "MESH":
                continue
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()

    def sphere(self, name, r, m, parent, loc, seg, rings, scale=(1, 1, 1)):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
        for v in bm.verts:
            v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
        o = W.mesh_obj(name, bm, m, parent)
        o.location = loc
        return o

    def bell_attrs(self):
        me = self.bell.o.data
        vv, inner, rg, ang = [], [], [], []
        vv.append(0.0); inner.append(0.0); rg.append(0.0); ang.append(0.0)
        for (j, side) in self.bell.rows:
            for i in range(NA):
                a = TAU * i / NA
                vv.append(bell_v(j) * vmax(a))
                inner.append(1.0 if side == "i" else 0.0)
                rg.append(ridge(a))
                ang.append(i / NA)
        vv.append(0.0); inner.append(1.0); rg.append(0.0); ang.append(0.0)
        set_point_attrs(self.bell.o, {"vv": vv, "inner": inner, "ridge": rg, "ang": ang})

    def groups(self):
        body = [self.bell.o, self.heart, self.globe, self.manu.o, self.canals.o, self.veins.o, self.ring.o,
                self.bolts.o, self.crackle.o] + [t.o for t in self.membranes] + [t.o for t in self.arms] + \
            self.rhop + self.bulbs + [self.light_obj]
        tend = [t.o for t in self.tents]
        return {"body": body, "tend": tend}

    # ── posing ──
    def pose(self, f, anim, N, d=0, trail=1.0, seed=0):
        t = f / N
        rng = random.Random(seed * 7919 + {"run": 1, "attack": 2, "death": 3}[anim] * 1009 + f)
        c = (0.5 - 0.5 * math.cos(TAU * t)) ** 1.3       # swim contraction
        fl = flash = charge = 0.0
        if anim == "attack":
            fl = W.smooth(t / 0.42) * (1 if t < 0.58 else 1 - W.smooth((t - 0.58) / 0.42))
            flash = math.exp(-((t - 0.5) / 0.07) ** 2)
            charge = W.smooth((t - 0.08) / 0.38) if t < 0.5 else max(0.0, 1 - (t - 0.5) / 0.16)
            c = 0.25 * (1 - fl) * c
        dk = 0.0
        sc = 1.0
        if anim == "death":
            dk = W.smooth(t / 0.45)
            sc = W.lerp(1.0, 0.12, dk)
            flash = math.exp(-((t - 0.45) / 0.08) ** 2) * 1.6
        self.state = dict(t=t, c=c, fl=fl, flash=flash, charge=charge, dk=dk, anim=anim)
        P = {"c": c, "fl": fl, "t": t, "wob": 0.022, "s": sc}
        bob = 0.05 * math.sin(TAU * t + 0.6) + 0.04 * c
        self.body.location = (0, 0, HOVER + bob)
        self.bell.pose(P)
        # inner organs scale with the bell
        sx = (1 - 0.1 * c + 0.12 * fl) * sc
        sz = (1 + 0.05 * c - 0.06 * fl) * sc
        self.core.matrix_basis = Matrix.Diagonal((sx, sx, sz, 1))
        hs = 1 + 0.35 * charge + 0.6 * min(1.0, flash) + 0.08 * math.sin(TAU * t * 2)
        if anim == "death":
            hs = (1 + 1.2 * flash) * max(0.3, 1 - t)
        self.heart.scale = (hs,) * 3
        self.globe.scale = (1 + 0.12 * charge + 0.2 * min(1.0, flash),) * 3
        self.pose_organs(t, c, fl, P)
        self.pose_canals(P)
        self.pose_bolts(rng, P, t, charge, flash, dk)
        self.pose_margin(P)
        self.pose_tents(t, d, trail, P, fl, dk)
        self.light.energy = 0.0
        lvl = 1.0 + 0.35 * c + 1.4 * fl + 2.2 * flash + 0.8 * charge
        if anim == "death":
            lvl = max(0.0, 1 - dk) * 0.8 + 3.0 * flash
        self.lvl = lvl
        self.M.tphase.outputs[0].default_value = t * 2.0

    def pose_organs(self, t, c, fl, P):
        z0 = HEART_Z
        for k, tb in enumerate(self.membranes):
            a0 = TAU * k / 4 + math.pi / 4
            cen = Vector((0.26 * math.cos(a0), 0.26 * math.sin(a0), z0 - 0.02))
            pts = []
            for i in range(40):
                q = i / 39
                b = a0 + math.pi + (q - 0.5) * math.radians(250)   # horseshoe opening outward
                r = 0.11
                pts.append(cen + Vector((r * math.cos(b), r * math.sin(b), 0.05 * math.sin(math.pi * q) - 0.03)))
            ruff = lambda q, a, k=k: 0.04 * (1 + 0.45 * math.sin(TAU * 7 * q + k + TAU * t) * max(0.0, math.cos(a)))
            tb.pose(pts, ruff, flat=0.28, up=Vector((0, 0, 1)))
        # manubrium: a fluted glass funnel from the heart down through the rim
        pts = [Vector((0, 0, z0 - 0.19 - 0.42 * q)) for q in (i / 23 for i in range(24))]
        self.manu.pose(pts, lambda q, a: (0.075 - 0.03 * q + 0.03 * math.sin(math.pi * q) ** 2) * (1 + 0.25 * math.cos(2 * a) ** 2), flat=1.0)
        # oral arms: four ruffled ribbons hanging below the bell, swaying
        for k, tb in enumerate(self.arms):
            a0 = TAU * k / 4
            base = Vector((0.05 * math.cos(a0), 0.05 * math.sin(a0), z0 - 0.58))
            pts = []
            for i in range(40):
                q = i / 39
                sw = 0.05 * math.sin(TAU * (q * 0.9 - t) + k * 1.3) * q
                out = 0.10 * q + 0.04 * fl * q
                pts.append(base + Vector((math.cos(a0) * out - math.sin(a0) * sw, math.sin(a0) * out + math.cos(a0) * sw,
                                          -0.82 * q * (1 - 0.25 * fl) - 0.04 * c * q)))
            rad = lambda q, a, k=k: (0.075 * (1 - 0.65 * q) + 0.01) * (1 + 0.6 * math.sin(TAU * 11 * q + k * 2 + TAU * t) * abs(math.cos(a)) ** 3)
            tb.pose(pts, rad, flat=0.22, twist=2.2 + k)

    def pose_canals(self, P):
        self.canals.begin()
        for k in range(LOBES):
            a = TAU * (k + 0.5) / LOBES            # in the creases
            pts = [mid(a, 0.1 + 0.85 * q * vmax(a), P, 0.55) for q in (i / 23 for i in range(24))]
            self.canals.add(pts, 0.0045, 0.0075)
            a2 = TAU * k / LOBES                    # shorter ones on the lobes
            pts = [mid(a2, 0.42 + 0.5 * q, P, 0.5) for q in (i / 23 for i in range(24))]
            self.canals.add(pts, 0.0028, 0.005)
        self.canals.end()
        self.veins.begin()
        for (a, v, da, dv, r) in self.veins_plan:
            pts = [mid(a + da * q + 0.01 * math.sin(9 * q), v + dv * q, P, 0.45) for q in (i / 7 for i in range(8))]
            self.veins.add(pts, r, r * 0.4)
        self.veins.end()
        ring = []
        for i in range(NA + 1):
            a = TAU * i / NA
            ring.append(mid(a, vmax(a) * 0.94, P, 0.5))
        self.ring.pose(ring, 0.009)

    def pose_bolts(self, rng, P, t, charge, flash, dk):
        hz = self.body.location.z
        sx = self.core.matrix_basis[0][0]
        sz = self.core.matrix_basis[2][2]
        heart = Vector((0, 0, HEART_Z * sz))
        gr = 0.19 * self.globe.scale[0] * sx
        self.bolts.begin()
        # inner lightning in the globe: core -> shell
        for k in range(7):
            dvec = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1))).normalized()
            self.bolts.add(bolt(rng, heart + dvec * 0.04, heart + dvec * gr * 0.95, 0.018), 0.004, 0.0025)
        # streamers: shell -> inside of the bell, with forks
        nb = 4 + (int(t * 16) % 3) + int(5 * charge)
        if self.state["anim"] == "death":
            nb = int(6 * (1 - dk))
        for k in range(nb):
            a = TAU * (k / max(1, nb)) + rng.uniform(-0.35, 0.35)
            v = rng.uniform(0.3, 0.8)
            tgt = mid(a, v, P, 1.15)
            st = heart + (tgt - heart).normalized() * gr
            path = bolt(rng, st, tgt, 0.045)
            self.bolts.add(path, 0.0055, 0.0028)
            for j in range(2):
                i0 = rng.randint(5, 10)
                p0 = path[i0]
                end = p0 + (tgt - st).normalized() * 0.12 + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.1
                self.bolts.add(bolt(rng, p0, end, 0.025), 0.003, 0.0012)
        self.bolts.end()
        # crackle over the outside of the bell (mad) and the charge corona (attack)
        self.crackle.begin()
        n = 5 if self.state["anim"] == "run" else int(round(4 + 10 * charge + 8 * min(1.0, flash)))
        if self.state["anim"] == "death":
            n = int(8 * (1 - dk))
        a_off = rng.uniform(0, TAU)
        for k in range(n):
            a = a_off + TAU * (k + rng.uniform(-0.3, 0.3)) / max(1, n)
            v = rng.uniform(0.2, 0.85)
            a2 = a + rng.uniform(0.35, 0.8) * (1 if rng.random() < 0.5 else -1)
            v2 = min(0.97, max(0.12, v + rng.uniform(-0.35, 0.35)))
            pts = []
            for i in range(16):
                q = i / 15
                p, nrm = surf_frame(a + (a2 - a) * q, v + (v2 - v) * q, P)
                lift = 0.006 + 0.022 * math.sin(math.pi * q) + rng.uniform(0, 0.008)
                pts.append(p + nrm * lift)
            pts = jag(rng, pts, 0.008)
            self.crackle.add(pts, 0.0038, 0.0016)
            for j in range(1 + (k % 2)):       # forks
                i0 = rng.randint(3, 11)
                p0 = pts[i0]
                _, nrm = surf_frame(a + (a2 - a) * i0 / 15, v + (v2 - v) * i0 / 15, P)
                tdir = (pts[i0 + 1] - pts[i0 - 1]).normalized()
                sdir = tdir.cross(nrm).normalized() * (1 if rng.random() < 0.5 else -1)
                end = p0 + (tdir * 0.5 + sdir).normalized() * rng.uniform(0.06, 0.14) + nrm * 0.01
                self.crackle.add(bolt(rng, p0, end, 0.012), 0.0016, 0.0006)
            if charge > 0.3 and k % 2 == 0:       # corona: arcs leaping off the bell
                p, nrm = surf_frame(a, v, P)
                L = 0.2 + 0.4 * charge * rng.uniform(0.6, 1.0)
                self.crackle.add(bolt(rng, p, p + (nrm + Vector((0, 0, 0.3))).normalized() * L, 0.05), 0.006, 0.002)
        self.crackle.end()

    def pose_margin(self, P):
        for k, o in enumerate(self.rhop):
            a = TAU * (2 * k) / LOBES
            p, n = surf_frame(a, vmax(a) * 0.97, P)
            o.location = p - n * 0.03 + Vector((0, 0, 0.012))
        for k, o in enumerate(self.bulbs):
            a = TAU * (k + 0.5) / LOBES
            p, n = surf_frame(a, vmax(a) * 0.995, P)
            o.location = p - n * 0.012 - Vector((0, 0, 0.02))

    def tent_root(self, k, P):
        a = TAU * (k + 0.5) / LOBES
        p, n = surf_frame(a, vmax(a) * 0.995, P)
        return self.body.location + (p - n * 0.012 - Vector((0, 0, 0.05))) * 1.0

    def pose_tents(self, t, d, trail, P, fl, dk):
        """Direction d (0..15, clockwise from north): the tendrils trail
        behind the way it swims."""
        fwd = Vector((math.sin(TAU * d / 16), math.cos(TAU * d / 16), 0))
        side = Vector((fwd.y, -fwd.x, 0))
        for k, tb in enumerate(self.tents):
            root = self.tent_root(k, P)
            a = TAU * (k + 0.5) / LOBES
            radial = Vector((math.cos(a), math.sin(a), 0))
            tp = self.tparams[k]
            Lt = tp["L"]
            pts = []
            for i in range(TENT_N):
                q = i / (TENT_N - 1)
                wave = math.sin(TAU * (q * tp["wf"] - t) + tp["ph"]) * tp["wa"] * q
                wave2 = math.cos(TAU * (q * 0.8 - t) + tp["ph"] * 0.7) * 0.04 * q
                dz = -Lt * q * (1 - 0.18 * fl) + 0.12 * q * q * trail
                curl = tp["curl"] * W.smooth((q - 0.72) / 0.28)
                p = root + radial * (0.06 * math.sin(math.pi * q * 0.7) + 0.32 * fl * q - 0.1 * q * q + curl * 0.6) \
                    - fwd * (0.34 * trail * tp["drag"] * q ** 1.5) + side * (wave + curl * tp["cs"]) + fwd * wave2 \
                    + Vector((0, 0, dz + curl * 0.5))
                if dk:
                    p = (self.body.location + Vector((0, 0, HEART_Z))).lerp(p, 1 - dk)
                pts.append(p)
            tb.pose(pts, lambda q, a, tp=tp: tent_radius(q, a, tp), flat=1.0)

    def palette(self, kind):
        s = self.state
        lvl = {"all": self.lvl}
        if kind == "glowcalm":
            lvl["crackle"] = 0.0
        lvl["crackle"] = (0.0 if kind in ("glowcalm", "color", "shadow", "beauty_calm") else 1.0) * (1 + 0.6 * s["charge"] + 0.6 * s["flash"])
        if s["anim"] == "attack":
            lvl["crackle"] = 0.6 + 0.8 * s["charge"] + s["flash"]
            if kind == "color":
                lvl["crackle"] = 0.0
        lvl["bead"] = 1.0
        self.M.set_palette(kind, lvl)
        self.crackle.o.hide_render = lvl["crackle"] <= 0.0 or PAL[kind]["crackle"][1] <= 0.0
        self.light.energy = {"color": 0.8, "shadow": 0.0}.get(kind, 0.35) * self.lvl
        self.light.color = PAL.get(kind, PAL["color"])["core"][0]


def tent_params(seed=11):
    """Each tendril its own: length, bead count, spacing jitter, bead sizes,
    thickness, wave, how much it drags, and a tip curl on some."""
    rng = random.Random(seed)
    out = []
    for k in range(N_TENT):
        nb = rng.randint(9, 19)
        out.append({
            "L": rng.uniform(0.72, 1.45), "nb": nb, "jit": rng.uniform(0.15, 0.4), "js": rng.uniform(0, 10),
            "sizes": [rng.uniform(0.55, 1.35) for _ in range(nb + 2)], "r0": rng.uniform(0.010, 0.016),
            "wa": rng.uniform(0.04, 0.10), "wf": rng.uniform(0.9, 1.6), "ph": rng.uniform(0, TAU),
            "drag": rng.uniform(0.75, 1.2), "curl": rng.uniform(0.04, 0.09) if rng.random() < 0.35 else 0.0,
            "cs": rng.choice((-1, 1)), "tip": rng.uniform(0.010, 0.015),
        })
    return out


def bead_phase(q, tp):
    """Bead phase along the tendril with irregular spacing."""
    return tp["nb"] * (q + tp["jit"] / tp["nb"] * math.sin(TAU * (q * 2.7) + tp["js"]))


def bead_profile(q, tp):
    """(bead bulge 0..1, pinch 0..1) at q, with this bead's own size."""
    ph = bead_phase(q, tp)
    c = math.cos(TAU * ph)
    i = int(math.floor(ph + 0.5))
    size = tp["sizes"][max(0, min(len(tp["sizes"]) - 1, i))]
    bead = max(0.0, c) ** 4 * size
    pinch = max(0.0, -c) ** 16
    return min(1.0, bead), pinch


def tent_radius(q, a, tp):
    bead, _ = bead_profile(q, tp)
    r = (tp["r0"] * (1 - 0.6 * q) + 0.0035) * (1 + 1.0 * bead)
    x = (q - 0.965) / 0.035
    if x > -1:
        r = max(r, tp["tip"] * math.sqrt(max(0.0, 1 - x * x)))
    return r


def bolt(rng, a, b, jag_=0.04, n=17):
    """Lightning by midpoint displacement: jagged at every scale."""
    pts = [Vector(a), Vector(b)]
    amp = jag_ * 1.6
    while len(pts) < n:
        out = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            d = q - p
            off = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            off -= d.normalized() * off.dot(d.normalized()) if d.length > 1e-9 else Vector()
            out += [(p + q) / 2 + off * amp, q]
        pts = out
        amp *= 0.55
    return W.resample(pts, n) if len(pts) != n else pts


def jag(rng, pts, amt):
    out = [pts[0]]
    for p in pts[1:-1]:
        out.append(p + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * amt)
    out.append(pts[-1])
    return out


def vein_plan(seed=5):
    """Branching veins (Lichtenberg-like) off the radial canals: (a, v, da,
    dv, radius) in bell parameters."""
    rng = random.Random(seed)
    out = []
    for k in range(LOBES):
        a = TAU * (k + 0.5) / LOBES
        v = 0.3
        while v < 0.88 and len(out) < 136:
            for sgn in (-1, 1):
                if rng.random() < 0.75:
                    da = sgn * rng.uniform(0.07, 0.16)
                    dv = rng.uniform(0.07, 0.14)
                    out.append((a, v, da, dv, 0.0042))
                    if rng.random() < 0.55 and len(out) < 136:   # a fork
                        out.append((a + da * 0.6, v + dv * 0.6, da * rng.uniform(-0.2, 0.9), dv * 0.7, 0.0028))
            v += rng.uniform(0.11, 0.17)
    return out[:140]


# ── frames and passes ──────────────────────────────────────────────────────
CAMS = {
    # name: (w, h, centre-up, centre-x) in SCREEN tiles (0.707 * (y + z) up)
    "body": (3.4, 2.4, 2.0, 0.0),
    "tend": (3.2, 2.9, 1.28, 0.0),
    "full": (3.4, 2.9, 1.65, 0.0),
    "shadow": (5.4, 2.3, 0.0, 2.6),
}


def setup_camera(kind):
    old = S.get("cam")
    if old:
        bpy.data.objects.remove(old)
    return W.camera(*CAMS[kind])


def run_frames(wr, out, name, frames, passes, layer, samples):
    """frames: list of (dir, frame, anim, N). Writes <name>_<pass>_<dd>_<ff>.png."""
    os.makedirs(out, exist_ok=True)
    gr = wr.groups()
    only = os.environ.get("WR_DIRS")
    if only:
        keep = {int(x) for x in only.split(",")}
        frames = [fr for fr in frames if fr[0] in keep]
    for kind in passes:
        ckind = "shadow" if kind == "shadow" else ("full" if layer == "full" else layer)
        cam = setup_camera(ckind)
        json.dump(cam, open(os.path.join(out, "%s_%s_camera.json" % (name, kind)), "w"))
        if layer == "body":
            cam_objs = set(gr["body"])
            holds = []
        elif layer == "tend":
            cam_objs = set(gr["tend"])
            holds = [wr.bell.o, wr.manu.o] + [t.o for t in wr.arms]
        else:
            cam_objs = set(gr["body"] + gr["tend"])
            holds = []
        S["holdouts"] = holds
        swap(wr, holds, True, kind.startswith("glow"))
        shadow_objs = set(gr["body"] + gr["tend"])
        W.configure_pass(kind if kind != "glowtend" else "glowmad", int(samples[kind] * float(os.environ.get("WR_SAMPLES", "1"))),
                         cam_objs, shadow_objs)
        for fr in frames:
            d, f, anim, N = fr
            p = os.path.join(out, "%s_%s_%02d_%02d.png" % (name, kind, d, f))
            if os.path.exists(p) and os.environ.get("WR_SKIP_EXISTING"):
                continue
            trail = 1.0 if (layer == "tend" and kind != "shadow") else 0.0
            wr.pose(f, anim, N, d=d, trail=trail)
            wr.palette(kind)
            if layer == "tend":
                wr.crackle.o.hide_render = True
            W.render_to(p)
        swap(wr, holds, False)
        print("PASS DONE", name, kind, len(frames), flush=True)


def swap(wr, objs, on, glow=False):
    M = wr.M
    for o in objs:
        if on:
            o["mat0"] = o.material_slots[0].material.name
            if glow:
                o.material_slots[0].material = M.veil_glow if o is wr.bell.o else M.hold_glow
            else:
                o.material_slots[0].material = M.veil if o is wr.bell.o else M.hold
            o.visible_shadow = False
        elif "mat0" in o:
            o.material_slots[0].material = bpy.data.materials[o["mat0"]]
            o.visible_shadow = True


SAMPLES = {"color": 256, "shadow": 48, "glowcalm": 96, "glowmad": 96, "glowtend": 96}


def closeup(wr, out, name, mood, d=5, f=0, anim="run", N=16, loc=(-1.5, -3.3, 1.5), lens=55, res=(1100, 1100)):
    """A perspective three-quarter close-up (review), full creature."""
    sc = bpy.context.scene
    old = S.get("cam")
    if old:
        bpy.data.objects.remove(old)
    cam = bpy.data.cameras.new("Orbit camera")
    cam.lens = lens
    co = bpy.data.objects.new("Orbit camera", cam)
    sc.collection.objects.link(co)
    S["cam"] = co
    sc.camera = co
    tgt = Vector((0, 0, HOVER + 0.05))
    co.location = tgt + Vector(loc)
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    gr = wr.groups()
    S["holdouts"] = []
    kind = "beauty_" + mood
    W.configure_pass("color", 256, set(gr["body"] + gr["tend"]), set(gr["body"] + gr["tend"]))
    W.S["ground"].hide_render = False
    wr.pose(f, anim, N, d=d, trail=1.0)
    wr.palette(kind)
    p = os.path.join(out, "%s_%s.png" % (name, mood))
    W.render_to(p)
    W.S["ground"].hide_render = True
    return p


def review_file(path):
    """The review .blend: calm and mad side by side on Fulgora sand, a
    Factorio camera at the game's angle with the matched light, an orbit
    camera, everything packed."""
    sc = bpy.context.scene
    made = {}
    for mood, x in (("calm", 0.0), ("mad", 3.0)):
        before = set(bpy.data.objects)
        wr = Wraith(" (%s)" % mood, (x, 0, 0))
        wr.pose(0, "run", 16, d=4, trail=1.0)
        wr.palette("beauty_" + mood)
        # the mad crackle hides itself in calm; keep the review copy static
        new = [o for o in bpy.data.objects if o not in before]
        col = bpy.data.collections.new("Arc Wraith (%s)" % mood)
        sc.collection.children.link(col)
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
        made[mood] = wr
    # tendrils are posed in world space: shift the mad copy's
    for t in made["mad"].tents:
        t.o.location = (0, 0, 0)
    # Fulgora sand under them (the shadow catcher stays, hidden)
    W.S["ground"].hide_render = True
    W.S["ground"].hide_viewport = True
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6)
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uvl].uv = ((lp.vert.co.x + 6) / 12 * 3, (lp.vert.co.y + 6) / 12 * 3)
    gnd = W.mesh_obj("Fulgora sand", bm, None, None)
    gnd.location = (1.5, 0, 0)
    m, g = W.new_mat("Fulgora sand")
    tex = g.n("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.expanduser("~/factorio-2.1/data/space-age/graphics/terrain/fulgoran-sand.png"))
    g.l(tex.outputs["Color"], g.bsdf.inputs["Base Color"])
    g.set("Roughness", 0.9)
    gnd.data.materials.append(m)
    # cameras: the game's (orthographic, 45 deg) and a free orbit one
    W.camera(6.2, 3.6, 1.6, 1.5, name="Factorio camera (game angle)")
    fc = W.S["cam"]
    cam = bpy.data.cameras.new("Orbit camera")
    cam.lens = 45
    oc = bpy.data.objects.new("Orbit camera", cam)
    sc.collection.objects.link(oc)
    tgt = Vector((1.5, 0, HOVER))
    oc.location = tgt + Vector((-2.6, -5.2, 2.0))
    oc.rotation_euler = (tgt - oc.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = fc
    sc.render.resolution_x, sc.render.resolution_y = 1600, 930
    sc.cycles.samples = 48
    sc.render.film_transparent = False
    W.set_sky(1.0)
    for o in bpy.data.objects:
        o.hide_render = False
    W.S["ground"].hide_render = True
    for wr in made.values():
        wr.crackle.o.hide_render = wr is made["calm"]
        wr.crackle.o.hide_viewport = wr is made["calm"]
    # viewports: Material Preview (it persists in the file; Rendered does
    # not), looking through the Factorio camera; Cycles preview ready
    sc.cycles.preview_samples = 64
    sc.cycles.use_preview_denoising = True
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                for sp in area.spaces:
                    if sp.type == "VIEW_3D":
                        sp.shading.type = "MATERIAL"
                        sp.camera = fc
                        r3 = sp.region_3d
                        r3.view_location = tgt
                        r3.view_distance = 7.0
                        r3.view_rotation = (oc.location - tgt).to_track_quat("Z", "Y")
                        r3.view_perspective = "CAMERA"
    txt = bpy.data.texts.new("HOW TO VIEW")
    txt.write("""Arc Wraith HD review (calm left, mad right).

The file opens in Material Preview through the Factorio camera (game angle,
orthographic, 45 deg; key sun from the west at 44 deg like vanilla).
For the real look: press Z and choose Rendered (Cycles, 64 preview samples,
denoised), or press F12 for a full render.
Orbit freely with the middle mouse button; Numpad 0 returns to the camera.
Second camera: "Orbit camera" (three-quarter, perspective): select it,
Ctrl+Numpad 0.
The mad copy's surface crackle is the "Bell crackle (mad)" object.
Collections: "Arc Wraith (calm)", "Arc Wraith (mad)".
""")
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("pack failed", e)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("SAVED", path)


def main():
    sc = W.reset(128)
    if MODES == ["reviewfile"]:
        review_file(os.path.join(OUT, "wraith.blend"))
        return
    wr = Wraith()
    os.makedirs(OUT, exist_ok=True)
    json.dump({"palette": PALETTE["name"], "tend_tint_calm": tend_tint_calm()}, open(os.path.join(OUT, "palette.json"), "w"))
    for mode in MODES:
        if mode == "look":
            fr = [(0, 0, "run", 16), (0, 8, "run", 16)]
            run_frames(wr, OUT, "wraith_body_run", fr, ["color", "glowcalm", "glowmad", "shadow"], "body", SAMPLES)
            run_frames(wr, OUT, "wraith_tend_run", [(d, 0, "run", 16) for d in (0, 4)], ["color", "glowtend"], "tend", SAMPLES)
            run_frames(wr, OUT, "wraith_body_attack", [(0, 6, "attack", 12)], ["color", "glowmad"], "body", SAMPLES)
        elif mode == "pal":            # one palette's game-camera frames
            run_frames(wr, OUT, "wraith_body_run", [(0, 0, "run", 16)], ["color", "glowcalm", "glowmad", "shadow"], "body", SAMPLES)
            run_frames(wr, OUT, "wraith_tend_run", [(4, 0, "run", 16)], ["color", "glowtend"], "tend", SAMPLES)
        elif mode == "satcheck":       # colour layers only, for the saturation numbers
            run_frames(wr, OUT, "wraith_body_run", [(0, 0, "run", 16)], ["color"], "body", SAMPLES)
            run_frames(wr, OUT, "wraith_tend_run", [(4, 0, "run", 16)], ["color"], "tend", SAMPLES)
        elif mode == "looktend":
            run_frames(wr, OUT, "wraith_tend_run", [(d, 0, "run", 16) for d in (0, 4)], ["color", "glowtend"], "tend", SAMPLES)
        elif mode == "closeup":
            for mood in ("calm", "mad"):
                closeup(wr, OUT, "wraith_closeup", mood)
        elif mode == "gamecloseup":       # the game's view angle, magnified
            for mood in ("calm", "mad"):
                closeup(wr, OUT, "wraith_gameview", mood, d=4, loc=(0, -3.6, 3.6), lens=60)
        elif mode == "body_run":
            run_frames(wr, OUT, "wraith_body_run", [(0, f, "run", 16) for f in range(16)],
                       ["color", "glowcalm", "glowmad", "shadow"], "body", SAMPLES)
        elif mode == "body_attack":
            run_frames(wr, OUT, "wraith_body_attack", [(0, f, "attack", 12) for f in range(12)],
                       ["color", "glowcalm", "glowmad", "shadow"], "body", SAMPLES)
        elif mode == "tend_run":
            run_frames(wr, OUT, "wraith_tend_run", [(d, f, "run", 16) for d in range(16) for f in range(16)],
                       ["color", "glowtend"], "tend", SAMPLES)
        elif mode == "tend_attack":
            run_frames(wr, OUT, "wraith_tend_attack", [(d, f, "attack", 12) for d in range(16) for f in range(12)],
                       ["color", "glowtend"], "tend", SAMPLES)
        elif mode == "death":
            run_frames(wr, OUT, "wraith_full_death", [(0, f, "death", 18) for f in range(18)],
                       ["color", "glowmad"], "full", SAMPLES)


if __name__ == "__main__":
    main()
