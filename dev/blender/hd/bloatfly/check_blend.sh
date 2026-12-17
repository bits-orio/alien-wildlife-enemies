#!/usr/bin/env bash
# Opens a review .blend in Blender's UI on a private Xvfb display (never the
# desktop), waits for the viewport to draw, screenshots the window from inside
# Blender and quits: proof the file opens textured (Material Preview).
# Stops what it started.
#   check_blend.sh <file.blend> <out.png> [wait_s]
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
unset FACTORIO_DISPLAY
. "$REPO/dev/vdisplay.sh"
blend="$1"; out="$2"; wait_s="${3:-45}"
run="$REPO/.run/bloatfly-hd/blendcheck"; mkdir -p "$run"
vdisplay_start "$run" 1920x1080 || exit 1
trap 'vdisplay_stop "$run"' EXIT
py="$run/shot.py"
cat > "$py" <<EOF
import bpy
def shot():
    try:
        win = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=win):
            bpy.ops.screen.screenshot(filepath=r"$out")
        print("SHOT_OK", flush=True)
    except Exception as e:
        print("SHOT_FAIL", e, flush=True)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(shot, first_interval=$wait_s)
EOF
timeout $((wait_s + 120)) blender --factory-startup "$blend" --python "$py" > "$run/blender.log" 2>&1
grep -E "SHOT_OK|SHOT_FAIL|Error" "$run/blender.log" | head -5
[ -f "$out" ]
