#!/usr/bin/env bash
# Open a review .blend in Blender's own UI on a private Xvfb display (never
# the desktop), wait for the viewport to draw (Material Preview compiles its
# shaders), screenshot the window from inside Blender, report the 3D view's
# shading and camera, quit. Stops what it started.
#   bash uicheck.sh <file.blend> <out.png> [wait_s]
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../../.." && pwd)"
blend="$1"; out="$2"; wait_s="${3:-60}"
run="$repo/.run/glacierhulk-hd/uicheck"; mkdir -p "$run"
unset FACTORIO_DISPLAY
. "$repo/dev/vdisplay.sh"
vdisplay_start "$run" 1920x1080 || exit 1
trap 'vdisplay_stop "$run"' EXIT
py="$run/shot.py"
cat > "$py" <<EOF
import bpy
def shot():
    try:
        win = bpy.context.window_manager.windows[0]
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces[0]
                print("UI_CHECK shading=%s view=%s" % (sp.shading.type, sp.region_3d.view_perspective), flush=True)
        print("UI_CHECK texts", [t.name for t in bpy.data.texts], flush=True)
        with bpy.context.temp_override(window=win):
            bpy.ops.screen.screenshot(filepath=r"$out")
        print("SHOT_OK", flush=True)
    except Exception as e:
        print("SHOT_FAIL", e, flush=True)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(shot, first_interval=$wait_s)
EOF
timeout $((wait_s + 180)) blender --factory-startup "$blend" --python "$py" > "$run/blender.log" 2>&1
grep -E "UI_CHECK|SHOT_OK|SHOT_FAIL|Error" "$run/blender.log" | head -8
[ -f "$out" ]
