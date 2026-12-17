# Opened with Blender's UI (on a private Xvfb display, never the desktop):
#   xvfb-run -a -s "-screen 0 1920x1080x24" blender <file.blend> --python ui_check.py -- <out.png>
# Waits for the viewport to draw (Material Preview compiles shaders), saves a
# screenshot of the whole window, prints the 3D view's shading and view, quits.
import sys, bpy

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/ui_check.png"
state = {"n": 0}


def tick():
    state["n"] += 1
    if state["n"] < 12:
        return 2.0
    win = bpy.context.window_manager.windows[0]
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
