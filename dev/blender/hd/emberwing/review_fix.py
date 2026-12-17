"""Make a review .blend open ready to look at (HD-SPEC review checkpoint):
Material Preview through the Factorio camera in every 3D view, Cycles
preview at 64 samples with denoising, and a 'HOW TO VIEW' text.
    blender -b <file.blend> -P review_fix.py"""
import bpy

HOW = """HOW TO VIEW (Emberwing HD review)

The file opens in Material Preview through the "Factorio camera" (45 deg
orthographic, as the game). Material Preview is EEVEE and does NOT show the
real displacement (crust plates, crack grooves, knapped glass relief).

To see the real thing:
  - hover the 3D view, press Z and choose Rendered (Cycles, 64 samples, denoised), or
  - press F12 for a full render.

Calm emberwing: left ("Emberwing (calm)"). Mad twin: right, objects named "... (mad)",
its materials "... (mad)" (hotter glow, wider cracks, magma welling in the mouth).
Orbit view: Numpad 0 toggles the camera; the scene also has
"Orbit camera (three-quarter close-up)" (set it active with Ctrl+Numpad 0).
Material knobs: Value nodes named GLOW, HEAT, CRACKW, MOUTH in the materials.
"""


def apply():
    sc = bpy.context.scene
    sc.cycles.preview_samples = 64
    sc.cycles.use_preview_denoising = True
    t = bpy.data.texts.get("HOW TO VIEW") or bpy.data.texts.new("HOW TO VIEW")
    t.clear()
    t.write(HOW)
    # a clean view: small empties, objects hidden in renders hidden in the
    # viewport too, nothing selected
    for o in bpy.data.objects:
        if o.type == "EMPTY":
            o.empty_display_size = 0.05
        if o.hide_render:
            o.hide_viewport = True
        o.select_set(False) if o.name in bpy.context.view_layer.objects else None
    bpy.context.view_layer.objects.active = None
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces[0]
                sp.shading.type = "MATERIAL"
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.region_3d.view_perspective = "CAMERA"
            elif area.type == "TEXT_EDITOR":
                area.spaces[0].text = t


if __name__ == "__main__":
    apply()
    bpy.ops.wm.save_mainfile(compress=True)
