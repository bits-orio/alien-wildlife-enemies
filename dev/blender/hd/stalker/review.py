# Mire Stalker HD: the review .blend for the user (HD-SPEC "Review checkpoint").
# Calm stalker and a mad copy side by side on Gleba ground, standing on five
# posed legs; a "Factorio camera" (45 deg orthographic, as the sprites are
# rendered) and an orbit camera; everything packed; quick preview settings.
import bpy, math, os
from mathutils import Vector
import gcommon as G
import detail as D
import model as SM

CALM = {"GLOW": 0.8}
MAD = {"GLOW": 1.7, "RAGE": 1.0}
TERRAIN = "/data/src/mts-promo-media/alien-wildlife-enemies/hd/stalker/work/gleba-ground.png"   # 8 x 4 tiles cut from vanilla midland-turquoise-bark


def ground_material():
    b = G.NB("Ground (Gleba, vanilla terrain texture)")
    img = bpy.data.images.load(TERRAIN)
    tex = b.n("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "REPEAT"
    tc = b.n("ShaderNodeTexCoord")
    mp = b.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / 8.0, 1 / 4.0, 1)
    b.l(tc.outputs["Object"], mp.inputs["Vector"])
    b.l(mp.outputs["Vector"], tex.inputs["Vector"])
    b.set("Base Color", tex.outputs["Color"])
    b.set("Roughness", 0.8)
    return b.done()


def holder(name):
    h = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(h)
    return h


def build_pair(scaled_torso, stand_legs, set_pass):
    """Calm stalker and a mad copy beside it, on Gleba ground."""
    set_pass("color")
    for k, v in CALM.items():
        SM.set_knob(k, v)
    calm = holder("Mire Stalker (calm)")
    root = scaled_torso()
    root.parent = calm
    stand_legs(calm)
    # the mad twin: copy hierarchy, meshes and materials, hotter glow
    mats = {}

    def mad_mat(m):
        if m is None:
            return None
        if m.name not in mats:
            c = m.copy()
            c.name = m.name + " (mad)"
            for n in c.node_tree.nodes:
                if n.name in MAD:
                    n.outputs[0].default_value = MAD[n.name]
            mats[m.name] = c
        return mats[m.name]

    def dup(o, parent):
        c = o.copy()
        if o.data is not None:
            c.data = o.data.copy()
            for i, slot in enumerate(c.material_slots):
                c.material_slots[i].material = mad_mat(slot.material)
        bpy.context.scene.collection.objects.link(c)
        c.parent = parent
        c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        c.name = o.name + " (mad)"
        for ch in o.children:
            dup(ch, c)
        return c
    mad = dup(calm, None)
    mad.name = "Mire Stalker (mad)"
    calm.location = (-5.6, 0, 0)
    mad.location = (5.6, 0, 0)
    mad.rotation_euler = (0, 0, math.radians(-110))      # facing east
    calm.rotation_euler = (0, 0, math.radians(155))      # facing the camera, a little west
    for m in list(bpy.data.materials):
        if m.name in ("shell", "membrane", "chimney", "bone", "barnacle", "fungus", "glowcap", "slime", "mudclump", "eye", "leg"):
            m.name = {"shell": "Shell chitin (jewel beetle)", "membrane": "Membrane (oil slick)", "chimney": "Crown chimney",
                      "bone": "Bone (knobs, mandibles, claws)", "barnacle": "Barnacle", "fungus": "Bracket fungus",
                      "glowcap": "Glow fungus", "slime": "Mire slime", "mudclump": "Mire mud", "eye": "Eye", "leg": "Leg plates"}[m.name]
    bpy.context.view_layer.update()
    # visible ground
    g = G.STATE["ground"]
    g.hide_render = False
    g.is_shadow_catcher = False
    g.name = "Ground (Gleba)"
    g.data.materials.clear()
    g.data.materials.append(ground_material())
    return calm, mad, g


def factorio_camera(sc, name="Factorio camera (45 deg orthographic, as the game sprites)"):
    cam = bpy.data.cameras.new("Factorio camera")
    cam.type = "ORTHO"
    cam.clip_end = 300
    co = bpy.data.objects.new(name, cam)
    sc.collection.objects.link(co)
    co.rotation_euler = (G.T, 0, 0)
    sc.camera = co
    return cam, co


def palette_run(sc, out_dir, tag, scaled_torso, stand_legs, set_pass, samples):
    """Calm and mad at the game camera, 128 px per tile (on screen 1 tile =
    128 px wide and 0.707 x 128 deep, as the sprites): one frame on Gleba
    ground and one transparent (for the saturation measure)."""
    calm, mad, g = build_pair(scaled_torso, stand_legs, set_pass)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = D.SKY_STRENGTH
    cam, co = factorio_camera(sc)
    W_T, H_U = 23.0, 12.0
    cam.ortho_scale = W_T
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    co.location = up * 2.0 - fwd * 80
    sc.render.resolution_x, sc.render.resolution_y = int(W_T * 128), int(H_U * 128)
    sc.render.resolution_percentage = 100
    sc.cycles.samples = samples
    sc.render.film_transparent = False
    G.render_to(os.path.join(out_dir, "palette-%s.png" % tag))
    g.hide_render = True
    sc.render.film_transparent = True
    G.render_to(os.path.join(out_dir, "palette-%s-alpha.png" % tag))
    print("PALETTE_DONE", tag, flush=True)


def run(sc, out_dir, blend_path, scaled_torso, stand_legs, set_pass, samples):
    calm, mad, g = build_pair(scaled_torso, stand_legs, set_pass)
    sc.render.film_transparent = False
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = D.SKY_STRENGTH
    # Factorio camera: 45 deg orthographic, square pixels (the sprites' camera)
    cam = bpy.data.cameras.new("Factorio camera")
    cam.type = "ORTHO"
    cam.ortho_scale = 25.0
    cam.clip_end = 300
    co = bpy.data.objects.new("Factorio camera (45 deg orthographic, as the game sprites)", cam)
    sc.collection.objects.link(co)
    co.rotation_euler = (G.T, 0, 0)
    up = Vector((0, math.cos(G.T), math.sin(G.T)))
    fwd = Vector((0, math.sin(G.T), -math.cos(G.T)))
    co.location = up * 2.2 - fwd * 80
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 2400, 1100
    sc.render.resolution_percentage = 100
    sc.cycles.samples = samples
    G.render_to(os.path.join(out_dir, "_review_factorio.png"))
    # a closer Factorio-camera view of the calm torso
    cam.ortho_scale = 9.0
    co.location = up * 2.6 - fwd * 80 + Vector((-5.6, 0, 0))
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    G.render_to(os.path.join(out_dir, "_review_factorio_close.png"))
    co.location = up * 2.6 - fwd * 80 + Vector((5.6, 0, 0))
    G.render_to(os.path.join(out_dir, "_review_factorio_close_mad.png"))
    # orbit camera: three-quarter close-up
    oc = bpy.data.cameras.new("Orbit camera")
    oc.lens = 70
    oo = bpy.data.objects.new("Orbit camera (three-quarter close-up)", oc)
    sc.collection.objects.link(oo)
    target = Vector((-5.6, 0.0, SM.HC + 0.6))
    oo.location = target + Vector((-6.5, -8.5, 5.0))
    oo.rotation_euler = (target - oo.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = oo
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
    G.render_to(os.path.join(out_dir, "_review_orbit.png"))
    # leave it quick to preview and opened through the Factorio camera
    cam.ortho_scale = 25.0
    co.location = up * 2.2 - fwd * 80
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 1600, 740
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.cycles.preview_samples = 64
    sc.cycles.use_preview_denoising = True
    # open in Material Preview through the Factorio camera (Rendered shading is
    # not kept in a saved file); a note on how to see the real displacement
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces[0]
                sp.shading.type = "MATERIAL"
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.region_3d.view_perspective = "CAMERA"
                sp.overlay.show_relationship_lines = False
    txt = bpy.data.texts.new("HOW TO VIEW")
    txt.write(
        "Mire Stalker HD review file\n\n"
        "The file opens in Material Preview through the Factorio camera.\n"
        "Material Preview does not show the true displacement (the plate relief).\n"
        "To see the real look: hover the 3D view, press Z and choose Rendered,\n"
        "or press F12 for a full render.\n\n"
        "Left: calm stalker. Right: mad stalker (hotter crown glow).\n"
        "Cameras: 'Factorio camera' (45 deg orthographic, as the game sprites) and\n"
        "'Orbit camera (three-quarter close-up)'. Numpad 0 looks through the active camera;\n"
        "Ctrl+Numpad 0 makes the selected camera active.\n")
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    print("REVIEW_SAVED", blend_path)
