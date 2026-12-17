"""Review .blend for the user (HD-SPEC "Review checkpoint"), called from
skitter.py's `review` job after the model is built:

    blender -b -P skitter.py -- <img_dir> review <blend_path>

Scene: the calm skitter (run pose, a three-quarter direction) on a Fulgora
ground plane, the mad twin beside it (own emission materials, sparks on),
"Factorio Camera" (orthographic, 45 deg, the vanilla-matched key light) and
"Orbit Camera" (perspective close-up). Everything packed; Cycles at a few
samples so F12 is quick. Also renders review stills into <img_dir>."""
import math, os
import bpy
from mathutils import Vector, Matrix


def copy_tree(o, parent, suffix, mat_map):
    c = o.copy()
    if o.data is not None and o.type == "MESH":
        c.data = o.data.copy()
        for i, sl in enumerate(c.material_slots):
            if sl.material in mat_map:
                c.data.materials[i] = mat_map[sl.material]
    c.name = o.name + suffix
    bpy.context.scene.collection.objects.link(c)
    c.parent = parent
    c.matrix_parent_inverse = Matrix.Identity(4)
    c.matrix_basis = o.matrix_basis.copy()
    for ch in o.children:
        copy_tree(ch, c, suffix, mat_map)
    return c


def build(blend_path, G):
    L, root, sc = G["L"], G["root"], G["sc"]
    k = G["SCALE"] / 1.35            # framing follows the creature size
    out_dir = G["OUT"]
    os.makedirs(out_dir, exist_ok=True)
    # calm look on the original, posed mid-stride, facing south-west-ish
    G["CUR"]["pass"] = "glowcalm"
    G["pose"]("run", 10, 2)
    root.rotation_euler = (0, 0, -2 * math.pi * 10 / 16)
    G["set_knob"]("CORE", 1.4)
    G["set_knob"]("EYE", 1.6)
    for o in G["ARCS"]:
        o.hide_render = True
        o.hide_viewport = True
    G["sparks"](5, 123, G["body"].matrix_basis, G["CAP"].matrix_basis)
    for o in G["ARCS"]:
        o.hide_render = True
        o.hide_viewport = True
    # mad twin: its own emission materials (knob nodes are per material)
    mat_map = {}
    for name in ("Capacitor_Core", "Eye_Lens", "Spark_Arc"):
        m = bpy.data.materials[name]
        mm = m.copy()
        mm.name = name + "_Mad"
        mat_map[m] = mm
    mad = copy_tree(root, None, "_Mad", mat_map)
    mad.location = (1.75 * k, 0, 0)
    for mm in mat_map.values():
        for n in mm.node_tree.nodes:
            if n.bl_idname == "ShaderNodeValue":
                n.outputs[0].default_value = {"CORE": 3.2, "CORE_HOT": 0.6, "EYE": 4.0, "ARC": 9.0}.get(n.name, n.outputs[0].default_value)
    for o in mad.children_recursive:
        if o.name.startswith("Spark"):
            o.hide_render = not o.get("want", False)
            o.hide_viewport = o.hide_render
    root.name, mad.name = "Skitter_Calm", "Skitter_Mad"
    # ground: visible, Fulgoran dark mauve sand (the shadow catcher is off)
    g = bpy.data.objects["ground"]
    g.name = "Ground"
    g.is_shadow_catcher = False
    g.hide_render = False
    g.visible_camera = True
    gm = g.data.materials[0]
    nt = gm.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 14.0
    nz.inputs["Detail"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.035, 0.026, 0.03, 1)
    ramp.color_ramp.elements[1].color = (0.075, 0.058, 0.06, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bsdf.inputs["Base Color"])
    # lights: all on, as in the colour pass
    S = L.S
    S["key"].energy, S["bounce"].energy, S["rim"].energy = L.KEY_ENERGY, L.BOUNCE, L.RIM
    S["world_bg"].inputs[1].default_value = L.SKY_STRENGTH
    for lo in S["lights"]:
        lo.hide_render = False
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name != "Ground" and not o.name.startswith("Spark"):
            o.visible_camera = True
    # Factorio camera: both creatures, 45 deg orthographic, square pixels
    cam = bpy.data.objects["cam"]
    cam.name = "Factorio Camera"
    cam.data.name = "Factorio Camera"
    cam.data.ortho_scale = 3.6 * k
    up = Vector((0, math.cos(L.T), math.sin(L.T)))
    fwd = Vector((0, math.sin(L.T), -math.cos(L.T)))
    cam.location = up * 0.12 * k - fwd * 40 + Vector((0.88 * k, 0, 0))
    sc.render.resolution_x = 1440
    sc.render.resolution_y = 720
    # orbit camera: perspective three-quarter close-up of the calm one
    oc = bpy.data.cameras.new("Orbit Camera")
    oc.lens = 70
    oco = bpy.data.objects.new("Orbit Camera", oc)
    sc.collection.objects.link(oco)
    target = Vector((0, 0, 0.2 * k))
    oco.location = target + Vector((-1.15, -1.6, 1.05)) * k
    oco.rotation_euler = (target - oco.location).to_track_quat("-Z", "Y").to_euler()
    # quick previews: Cycles, few samples, denoised
    sc.cycles.samples = 64
    sc.render.use_persistent_data = False
    # stills for the review sheet (higher samples, then reset to quick)
    sc.cycles.samples = 384
    sc.camera = cam
    sc.render.filepath = os.path.join(out_dir, "rv_factorio.png")
    bpy.ops.render.render(write_still=True)
    sc.camera = oco
    sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
    sc.render.filepath = os.path.join(out_dir, "rv_orbit.png")
    bpy.ops.render.render(write_still=True)
    # mad close-up from the same orbit
    oco.location += Vector((1.75 * k, 0, 0))
    sc.render.filepath = os.path.join(out_dir, "rv_orbit_mad.png")
    bpy.ops.render.render(write_still=True)
    oco.location -= Vector((1.75 * k, 0, 0))
    sc.render.resolution_x, sc.render.resolution_y = 1440, 720
    sc.camera = cam
    sc.cycles.samples = 48
    sc.render.film_transparent = False
    sc.render.filepath = "//render_"
    # viewport: material preview, through the Factorio camera
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                for sp in area.spaces:
                    if sp.type == "VIEW_3D":
                        sp.shading.type = "MATERIAL"
                        sp.region_3d.view_perspective = "CAMERA"
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print("SAVED", blend_path)
