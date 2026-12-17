"""Review scene for the user (HD-SPEC "Review checkpoint"), built by
crawler_hd.py's 'review' job:

    blender -b -P crawler_hd.py -- <out_dir> review <samples> <blend_path>

- the calm crawler at the origin and a mad copy beside it (east), posed in
  the first run frame, glowing in their in-game colours (cyan / pink violet);
- "Factorio camera": orthographic, 45 deg down, as the game's sprites, with
  the vanilla-matched lights (key from the west at 44 deg, sky, rim);
- "Orbit camera": a perspective three-quarter close-up of the calm one;
- a snow-coloured ground that takes the shadows;
- quick settings (Cycles, 32 samples, denoised) so F12 responds fast;
- review renders <out_dir>/review-factorio.png and review-orbit.png.
"""
import bpy, math, os
from mathutils import Vector

CALM = (0.25, 0.85, 1.0)
MAD = (0.80, 0.42, 1.0)


def descendants(o):
    out = [o]
    for c in o.children:
        out += descendants(c)
    return out


def set_mat_knobs(m, glow, col):
    for n in m.node_tree.nodes:
        if n.name.startswith("GLOW") and n.type == "VALUE":
            n.outputs[0].default_value = glow
        if n.name.startswith("ECOL") and n.type == "RGB":
            n.outputs[0].default_value = (*col, 1)


def build(C, blend_path):
    G, D = C.G, C.D
    sc = bpy.context.scene
    # pose: run frame 0, every part visible, colour-pass lights
    C.set_pass("color")
    C.pose("run", 0)
    for g in C.GLINTS:
        bpy.data.objects.remove(g["o"])
    for o in C.SHARDS:
        bpy.data.objects.remove(o)
    root = C.root
    root.rotation_euler = (0, 0, math.radians(-50))
    bpy.context.view_layer.update()
    # calm look on the original materials
    mats = set()
    for o in descendants(root):
        if o.type == "MESH":
            for m in o.data.materials:
                if m:
                    mats.add(m)
    for m in mats:
        set_mat_knobs(m, 0.9, CALM)
    # the mad copy: objects duplicated, materials copied and renamed "(mad)"
    madmat = {}
    for m in mats:
        mm = m.copy()
        mm.name = m.name + " (mad)"
        set_mat_knobs(mm, 1.5, MAD)
        madmat[m.name] = mm
    copies = {}
    for o in descendants(root):
        c = o.copy()
        if o.type == "MESH":
            c.data = o.data.copy()
            for i, m in enumerate(c.data.materials):
                if m:
                    c.data.materials[i] = madmat[m.name]
        sc.collection.objects.link(c)
        copies[o] = c
    for o, c in copies.items():
        if o.parent in copies:
            c.parent = copies[o.parent]
            c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    mad_root = copies[root]
    mad_root.location = (2.6, 0.45, 0)
    # plain names
    root.name = "Rime Crawler (calm)"
    mad_root.name = "Rime Crawler (mad)"
    for o, c in copies.items():
        if o is root:
            continue
        base = o.name.split(".")[0]
        o.name = base + " (calm)"
        c.name = base + " (mad)"
    # every object visible, nothing left as a holdout or catcher
    for o in bpy.data.objects:
        o.hide_render = False
        o.visible_camera = True
    # ground: snow-coloured, receives the shadows
    g = G.STATE["ground"]
    g.is_shadow_catcher = False
    g.hide_render = False
    g.name = "Ground (Aquilo snow)"
    gm = bpy.data.materials.new("Ground snow")
    gm.use_nodes = True
    p = gm.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*G.hexc("#c9d4e6"), 1)
    p.inputs["Roughness"].default_value = 0.85
    g.data.materials.append(gm)
    # lights: name them plainly
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.name = {"key": "Key sun (west, 44 deg, as vanilla)", "bounce": "Ground bounce",
                      "rim": "Rim (faint, back right)"}.get(o.name, o.name)
    # Factorio camera: framing both copies
    cam = sc.camera
    cam.name = "Factorio camera (45 deg orthographic, as the game)"
    cam.data.ortho_scale = 5.4
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    cam.location = Vector((1.3, 0.3, 0.3)) - fwd * 80
    # orbit camera: three-quarter close-up of the calm one
    oc = bpy.data.cameras.new("Orbit camera")
    oc.lens = 70
    oo = bpy.data.objects.new("Orbit camera (three-quarter close-up)", oc)
    sc.collection.objects.link(oo)
    tgt = Vector((0, 0, 0.3))
    head = Vector((math.sin(math.radians(50)), math.cos(math.radians(50)), 0))
    left = Vector((-head.y, head.x, 0))
    oo.location = tgt + head * 3.4 + left * 2.9 + Vector((0, 0, 2.5))
    oo.rotation_euler = (tgt - oo.location).to_track_quat("-Z", "Y").to_euler()
    oc.clip_start = 0.05
    # quick settings
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.film_transparent = False
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = D.SKY_STRENGTH
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.cycles.preview_samples = 16
    sc.cycles.use_preview_denoising = True
    sc.render.use_persistent_data = False
    # review renders at a higher sample count, then save at the quick setting
    out = os.path.dirname(blend_path)
    if C.SAMPLES > 32:
        sc.cycles.samples = C.SAMPLES
        sc.camera = cam
        G.render_to(os.path.join(C.OUT, "review-factorio.png"))
        sc.camera = oo
        sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
        G.render_to(os.path.join(C.OUT, "review-orbit.png"))
        sc.render.resolution_x, sc.render.resolution_y = 1600, 900
        sc.cycles.samples = 32
    sc.camera = cam
    # viewports: rendered shading, looking through the Factorio camera
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                for sp in area.spaces:
                    if sp.type == "VIEW_3D":
                        sp.shading.type = "MATERIAL"
                        sp.region_3d.view_perspective = "CAMERA"
    sc.frame_set(1)
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("pack_all:", e)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print("SAVED", blend_path)
