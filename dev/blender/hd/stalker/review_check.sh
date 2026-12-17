#!/usr/bin/env bash
# Opens the review .blend in Blender's UI on a private Xvfb display (never the
# desktop), waits for the viewport to draw, takes a screenshot of the window
# and quits: proof that the file opens textured (Material Preview).
#   review_check.sh <file.blend> <out.png> [seconds]
set -eu
blend="$1"; out="$2"; wait_s="${3:-40}"
here="$(cd "$(dirname "$0")" && pwd)"
mod="$(cd "$here/../../../.." && pwd)"
run="$mod/.run/stalker-review-check"; mkdir -p "$run"
# shellcheck source=/dev/null
. "$mod/dev/vdisplay.sh"
vdisplay_start "$run" 1920x1080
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
timeout $((wait_s + 300)) blender --factory-startup "$blend" --python "$py" > "$run/blender.log" 2>&1 || true
grep -E "SHOT_OK|SHOT_FAIL|Error" "$run/blender.log" | head -5
[ -f "$out" ]
