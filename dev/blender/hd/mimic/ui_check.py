# Opened with Blender's UI (on a private Xvfb display, never the desktop):
#   xvfb-run -a -s "-screen 0 1920x1080x24" blender <file.blend> --python ui_check.py -- <out.png>
# Waits for the viewport to draw (Material Preview compiles shaders), saves a
# screenshot of the whole window, prints the 3D view's shading and view, quits.
# With UI_FIX=1 it first sets every 3D view to look through the scene camera
# in Material Preview and saves the file (region data only exists with a UI).
import os, sys, bpy

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/ui_check.png"
state = {"n": 0}


def tick():
    state["n"] += 1
    if state["n"] < 12 or (state["n"] == 13 and False):
        return 2.0
    win = bpy.context.window_manager.windows[0]
    if os.environ.get("UI_FIX") == "1" and state["n"] == 12:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces[0]
                sp.shading.type = "MATERIAL"
                sp.region_3d.view_perspective = "CAMERA"
                sp.region_3d.view_camera_zoom = 28
                sp.overlay.show_floor = False
                sp.overlay.show_axis_x = False
                sp.overlay.show_axis_y = False
        bpy.ops.wm.save_mainfile()
        print("UI_CHECK fixed and saved", bpy.data.filepath, flush=True)
        state["n"] = 13
        return 3.0
    for area in win.screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces[0]
            print("UI_CHECK view3d shading=%s perspective=%s camera=%s" % (sp.shading.type, sp.region_3d.view_perspective,
                                                                          sp.camera.name if sp.camera else None), flush=True)
    print("UI_CHECK texts", [t.name for t in bpy.data.texts], flush=True)
    with bpy.context.temp_override(window=win, area=win.screen.areas[0]):
        bpy.ops.screen.screenshot(filepath=OUT)
    print("UI_CHECK saved", OUT, flush=True)
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(tick, first_interval=2.0)
