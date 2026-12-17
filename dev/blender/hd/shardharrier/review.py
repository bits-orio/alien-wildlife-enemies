"""Review file for the user (HD-SPEC "Review checkpoint"): the Shard Harrier
posed in its calm look, a hunting copy beside it, on Aquilo ice, lit by the
vanilla-matched rig, with a "Factorio camera" at the game's view angle and an
"Orbit camera" for a three-quarter close-up. Everything is procedural; the
file is packed anyway so it opens on its own. Called by harrier.py:
    blender -b -P harrier.py -- <out_dir> review <blend_path>
It also renders <out_dir>/review-game.png and review-orbit.png."""
import bpy, math, os
from mathutils import Vector

REVIEW_FRAME = 1          # early downstroke: wings spread and slightly raised


def ice_material():
    m = bpy.data.materials.new("Ground_ice")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.6
    nz.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = (0.055, 0.09, 0.14, 1)    # Aquilo ice-smooth, about sRGB #455c73
    rp.color_ramp.elements[1].color = (0.12, 0.17, 0.24, 1)
    nt.links.new(nz.outputs["Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.55
    return m


def copy_tree(src, parent, objs):
    """Copy src and its children (meshes shared, modifiers kept)."""
    c = src.copy()
    bpy.context.scene.collection.objects.link(c)
    c.parent = parent
    objs.append(c)
    for ch in src.children:
        copy_tree(ch, c, objs)
    return c


def build(H, blend_path):
    G, sc = H.G, H.sc
    out_dir = H.OUT
    H.set_pass("color")
    H.pose("run", REVIEW_FRAME)
    for lst in H.TRAILS.values():
        for o in lst:
            o.hide_render = o.hide_viewport = True
    for o in H.CORPSE:
        bpy.data.objects.remove(o)
    for g in H.GLOW_KNOBS:
        g.node.outputs[0].default_value = 0.3
    # the shadow catcher of the sprite passes becomes a visible ice floor
    g = G.STATE["ground"]
    g.is_shadow_catcher = False
    g.hide_render = False
    g.name = "Ground"
    g.data.materials.append(ice_material())
    # calm creature at the origin, hunting copy 3 tiles east
    calm_root = H.root
    calm_root.name = "Harrier_calm"
    for o in [calm_root] + list(calm_root.children_recursive):
        o["calm"] = 1.0
    objs = []
    hunt_root = copy_tree(calm_root, None, objs)
    hunt_root.name = "Harrier_hunting"
    hunt_root.location = (4.8, 0.0, 0.0)
    for o in objs:
        if "calm" in o:
            del o["calm"]
        o["hunt"] = 1.0
        o.name = o.name.split(".")[0] + "_hunt" if o is not hunt_root else o.name
    for o in [calm_root] + list(calm_root.children_recursive):
        o.rotation_mode = o.rotation_mode
    calm_root.rotation_euler = (0, 0, -2 * math.pi * 2 / 16)
    hunt_root.rotation_euler = (0, 0, -2 * math.pi * 2 / 16)
    # Factorio camera: the game's 45 deg orthographic view over both
    cam = bpy.data.cameras.new("Factorio_camera")
    cam.type = "ORTHO"
    cam.ortho_scale = 10.4
    fc = bpy.data.objects.new("Factorio_camera", cam)
    sc.collection.objects.link(fc)
    fc.rotation_euler = (G.T, 0, 0)
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    fc.location = up * 1.0 - fwd * 60 + Vector((3.2, 0, 0))
    cam.clip_end = 200
    # orbit camera: a three-quarter close-up of the calm one
    oc_d = bpy.data.cameras.new("Orbit_camera")
    oc_d.lens = 50
    oc = bpy.data.objects.new("Orbit_camera", oc_d)
    sc.collection.objects.link(oc)
    target = Vector((0, 0, H.HEIGHT))
    oc.location = target + Vector((3.4, -5.8, 3.9))
    oc.rotation_euler = (target - oc.location).to_track_quat("-Z", "Y").to_euler()
    tgt = bpy.data.objects.new("Orbit_target", None)
    sc.collection.objects.link(tgt)
    tgt.location = target
    tc = oc.constraints.new("TRACK_TO")
    tc.target = tgt
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"
    sc.cycles.filter_width = 1.0
    sc.render.film_transparent = False
    # renders for the review sheet (production quality), then quick settings
    sc.cycles.samples = 512
    sc.camera = fc
    sc.render.resolution_x, sc.render.resolution_y = 2400, 820
    G.render_to(os.path.join(out_dir, "review-game.png"))
    sc.camera = oc
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
    G.render_to(os.path.join(out_dir, "review-orbit.png"))
    sc.camera = fc
    sc.render.resolution_x, sc.render.resolution_y = 1280, 480
    sc.cycles.samples = 32
    sc.cycles.use_adaptive_sampling = True
    sc.render.use_persistent_data = False
    # a viewport looking through the orbit camera's angle, in material preview
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                for sp in area.spaces:
                    if sp.type == "VIEW_3D":
                        sp.shading.type = "MATERIAL"
                        r3 = sp.region_3d
                        r3.view_location = target
                        r3.view_distance = 6.0
                        r3.view_rotation = oc.matrix_world.to_quaternion()
    txt = bpy.data.texts.new("HOW TO VIEW")
    txt.write(
        "Shard Harrier, review round 2 (dragon-wing frame, ~1.9x the old span)\n\n"
        "The file opens in Material Preview (EEVEE): quick, but it does not show the true\n"
        "displacement on the shell (body, bones, tail) or Cycles' crisp glints.\n"
        "To see the real look: hover the 3D view, press Z and choose Rendered,\n"
        "or press F12 to render through the active camera.\n\n"
        "Cameras: Factorio_camera (the game's 45 deg orthographic view and vanilla light;\n"
        "  Numpad 0 to look through it), Orbit_camera (three-quarter close-up).\n"
        "  To switch: select the camera, Ctrl+Numpad 0.\n"
        "Objects: Harrier_calm (cyan, as the calm prototype tints it) and Harrier_hunting\n"
        "  (violet-magenta), each with Body, Wing_arm/finger bones, Plate_* shingles,\n"
        "  Wing_membrane_*, Frost_shard_*, Thumb_claw_*, Tail_segment_*.\n"
        "Materials: Crystal (plates, crest, claws, shards, tail blade), Shell (body, bones,\n"
        "  tail), Membrane, Eyes. The mood comes from the object properties 'calm'/'hunt'.\n"
        "Pose: run frame %d of %d (the wingbeat).\n" % (REVIEW_FRAME, H.ANIMS["run"]))
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print("REVIEW_SAVED", blend_path)
