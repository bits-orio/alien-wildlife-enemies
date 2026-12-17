"""Review file and review renders for the Mire Skitterer (HD-SPEC "Review
checkpoint"). Called by skitterer.py's `review` job:

    blender -b -P skitterer.py -- <file.blend> review

Builds, from the production model and rig:
- "Calm" and "Mad" collections: the creature posed (run frame 0) twice, side
  by side; the mad copy has its own materials ("... mad"), its glow hotter
  and a few spores around the lantern;
- "Factorio camera" (orthographic, 45 deg, the game's view) framing both, and
  "Closeup 3/4" (perspective) on the calm one; the viewport orbits freely;
- a Gleba ground (game tile texture) so F12 shows them on their planet;
- quick render settings (Cycles, 16 samples, denoised);
then renders review PNGs (more samples) next to the .blend, packs everything
and saves.
"""
import bpy, math, os
from mathutils import Vector

DATA = os.path.expanduser("~/factorio-2.1/data/space-age/graphics/terrain/gleba/")


def _ground_image(dirpath):
    """A 16 x 4 tile strip of the game's Gleba tile (the system python cuts it
    before Blender runs: Blender's python has no PIL)."""
    out = "/data/src/mts-promo-media/alien-wildlife-enemies/hd/skitterer/work/ground-strip.png"   # 64 x 4 tiles
    return out if os.path.exists(out) else None


def _ground(M, dirpath):
    G = M.G
    g = G.STATE["ground"]
    g.is_shadow_catcher = False
    g.hide_render = False
    g.name = "Ground (Gleba)"
    m = bpy.data.materials.new("Ground")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    path = None
    try:
        path = _ground_image(dirpath)
    except Exception:
        path = None
    if path:
        img = bpy.data.images.load(path)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / 64.0, 1 / 4.0, 1)     # the strip is 64 x 4 tiles
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs[0].default_value = 1.0
        mul.inputs[7].default_value = (0.3, 0.3, 0.3, 1)   # the game draws the tile as is; undo the key light
        nt.links.new(tex.outputs["Color"], mul.inputs[6])
        nt.links.new(mul.outputs[2], p.inputs["Base Color"])
    else:
        p.inputs["Base Color"].default_value = (0.03, 0.06, 0.02, 1)
    p.inputs["Roughness"].default_value = 0.8
    g.data.materials.clear()
    g.data.materials.append(m)


def _hierarchy(root):
    return [root] + list(root.children_recursive)


def _duplicate(root, suffix, matmap):
    objs = _hierarchy(root)
    new = {}
    for o in objs:
        n = o.copy()
        if o.data is not None:
            n.data = o.data.copy()
            for i, slot in enumerate(n.data.materials):
                if slot is not None:
                    if slot.name not in matmap:
                        mm = slot.copy()
                        mm.name = slot.name + " mad"
                        matmap[slot.name] = mm
                    n.data.materials[i] = matmap[slot.name]
        n.name = o.name + suffix
        new[o] = n
    for o, n in new.items():
        n.parent = new.get(o.parent)
        if n.parent is not None:
            n.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    return new[root], list(new.values())


def _collect(name, objs):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    return col


def _set_value_nodes(mats, name, v):
    for m in mats:
        if m.node_tree:
            for n in m.node_tree.nodes:
                if n.name == name and n.bl_idname == "ShaderNodeValue":
                    n.outputs[0].default_value = v


def build(M, path):
    sc = bpy.context.scene
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    M.set_pass("color")
    M.pose("run", 0)
    DIR = 3
    M.root.rotation_euler = (0, 0, -2 * math.pi * DIR / M.N_DIR)
    M.set_knob("GLOW", 0.45)
    bpy.context.view_layer.update()
    # name the legs plainly
    for L in M.LEGS:
        L["obj"].name = "Leg %s%d" % ("L" if L["s"] < 0 else "R", L["i"] + 1)
    calm = M.root
    calm.location = (-1.0, 0.0, 0.0)
    calm.name = "Skitterer (calm)"
    bpy.context.view_layer.update()
    matmap = {}
    mad, mad_objs = _duplicate(calm, " (mad)", matmap)
    for o in mad_objs:
        sc.collection.objects.link(o)
    mad.location = (1.0, 0.0, 0.0)
    mad.name = "Skitterer (mad)"
    bpy.context.view_layer.update()
    mad_mats = list(matmap.values())
    _set_value_nodes(mad_mats, "GLOW", 2.0)
    _set_value_nodes(mad_mats, "MADLINES", 1.0)      # the mad sheet: sutures and striae lit pink
    _set_value_nodes(mad_mats, "HOT", 0.55)
    # the mad cue: spores drifting up from the lantern (Gleba: spores + flicker)
    spore = bpy.data.materials.new("Spores mad")
    spore.use_nodes = True
    sp = spore.node_tree.nodes["Principled BSDF"]
    sp.inputs["Base Color"].default_value = (1.0, 0.5, 0.8, 1)
    sp.inputs["Emission Color"].default_value = (1.0, 0.45, 0.8, 1)
    sp.inputs["Emission Strength"].default_value = 1.2
    import random
    rng = random.Random(3)
    lantern_mad = [o for o in mad_objs if o.name.startswith("LanternBladder")][0]
    c0 = lantern_mad.matrix_world.translation.copy()
    spores = []
    for i in range(7):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.006 + 0.005 * rng.random(), subdivisions=2,
                                              location=c0 + Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0.0, 0.5))))
        s = bpy.context.active_object
        s.name = "Spore (mad)"
        s.data.materials.append(spore)
        mw = s.matrix_world.copy()
        s.parent = mad
        s.matrix_world = mw
        spores.append(s)
    calm_objs = _hierarchy(calm)
    _collect("Calm", calm_objs)
    _collect("Mad", mad_objs + spores)
    # cameras
    cam = sc.camera
    cam.name = "Factorio camera"
    cam.data.ortho_scale = 4.4
    T = math.radians(45)
    up = Vector((0, math.cos(T), math.sin(T)))
    fwd = Vector((0, math.sin(T), -math.cos(T)))
    cam.location = up * (0.35 / math.sqrt(2)) - fwd * 80
    sc.render.resolution_x = 1760
    sc.render.resolution_y = 880
    cd = bpy.data.cameras.new("Closeup 3/4")
    cd.lens = 55
    cd.clip_start = 0.05
    co = bpy.data.objects.new("Closeup 3/4", cd)
    sc.collection.objects.link(co)
    tgt = Vector((-1.05, -0.12, 0.3))
    co.location = tgt + Vector((1.9, -2.7, 1.6))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    _ground(M, d)
    # review renders
    base = os.path.splitext(path)[0]
    sc.cycles.samples = 256
    sc.render.film_transparent = False
    sc.render.filepath = base + "-factorio-camera.png"
    bpy.ops.render.render(write_still=True)
    sc.camera = co
    sc.render.resolution_x = 1400
    sc.render.resolution_y = 1050
    sc.render.filepath = base + "-closeup.png"
    bpy.ops.render.render(write_still=True)
    # leave it quick to preview, opened on the Factorio camera
    sc.camera = cam
    sc.render.resolution_x = 1760
    sc.render.resolution_y = 880
    sc.cycles.samples = 16
    sc.cycles.use_adaptive_sampling = True
    sc.render.use_persistent_data = False
    sc.render.filepath = "//render-"
    # open in Material Preview (Rendered shading does not persist in a saved file)
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                for spc in area.spaces:
                    if spc.type == "VIEW_3D":
                        spc.shading.type = "MATERIAL"
    note = bpy.data.texts.new("HOW TO VIEW")
    note.write(
        "Mire Skitterer, HD round (palette C).\n"
        "- The viewport opens in Material Preview (EEVEE): colours and bump.\n"
        "- For the TRUE displacement (striae, pits, mud crusts) switch the viewport to\n"
        "  Rendered shading (Z > Rendered) or press F12: Cycles, 16 samples.\n"
        "- Cameras: 'Factorio camera' (active, the game's 45 deg orthographic view and\n"
        "  the vanilla-matched sun) and 'Closeup 3/4'. Numpad 0 looks through the\n"
        "  active camera; select another camera and Ctrl+Numpad 0 to switch.\n"
        "- Collections 'Calm' (left) and 'Mad' (right: lit sutures, white-hot lantern,\n"
        "  spores). Material names: Plates, Head, Legs, LanternCage, Lantern, Membrane...\n")
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("pack_all:", e)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("REVIEW_SAVED", path)
