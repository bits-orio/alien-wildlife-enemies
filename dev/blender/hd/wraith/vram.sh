#!/usr/bin/env bash
# Measured video memory of the Arc Wraith: the engine's own "Estimated VRAM
# usage for textures" line, read from a graphical client (private Xvfb,
# graphics-quality=high, video-memory-usage=high, like dev/rig.sh; texture
# compression VRAM_COMPRESSION, default none = raw RGBA) in three
# variants of the same mod snapshot:
#   new   as the tree is (prototypes/hd/wraith.lua)
#   old   the wraith's animations rebuilt from the round-3 sheets
#   none  the wraith's animations replaced by a 64 px icon (baseline)
# new - none and old - none are the wraith's own video memory.
# Run it under a client slot:  dev/hd-slot.sh client dev/blender/hd/wraith/vram.sh
set -uo pipefail
DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
. "$DEV/harness-lib.sh"
. "$DEV/vdisplay.sh"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN="$REPO/.run/wraith-vram"
CORES="2-$(( $(nproc) - 1 ))"
mkdir -p "$RUN"
results=()

shim() { # <variant> <lua file>
  case "$1" in
    new) return ;;
    none) cat > "$2" <<'EOF'
local I = "__alien-wildlife-enemies__/graphics/hd/wraith/wraith-icon.png"
local function a() return { layers = { { filename = I, size = 64, frame_count = 1, direction_count = 1 } } } end
return { vram_mb = 0, icon = I, run_animation = a, attack_animation = a,
    death_layers = function() return { { filename = I, size = 64, frame_count = 1, repeat_count = 18 } } end }
EOF
    ;;
    old) cat > "$2" <<'EOF'
-- the round-3 wraith sheets, as prototypes/fulgora.lua drew them before the HD round
local SP = require("prototypes.fulgora_sprites")
local G = "__alien-wildlife-enemies__/graphics/fulgora/"
local k = 1.3
local function rot(e, extra)
    local f = {}
    for i, n in pairs(e.files) do f[i] = G .. n end
    local l = { filenames = f, lines_per_file = e.lines_per_file, line_length = e.line_length, width = e.width, height = e.height,
        shift = { e.shift[1] * k, e.shift[2] * k }, frame_count = e.frame_count, direction_count = e.direction_count, scale = e.scale * k }
    for a, b in pairs(extra or {}) do l[a] = b end
    return l
end
local function anim(set, glow)
    return { layers = { rot(set.color), rot(set.shadow, { draw_as_shadow = true }),
        rot(set[glow], { draw_as_glow = true, blend_mode = "additive" }), rot(set.light, { draw_as_light = true }) } }
end
return { vram_mb = 0, icon = G .. "v3-wraith-icon.png",
    run_animation = function(calm) return anim(SP.wraith_run, calm and "glowcalm" or "glow") end,
    attack_animation = function() return anim(SP.wraith_attack, "glow") end,
    death_layers = function()
        local d, out = SP.wraith_death, {}
        for _, key in pairs({ "color", "glow" }) do
            local e = d[key]
            out[#out + 1] = { filename = G .. e.files[1], width = e.width, height = e.height, frame_count = e.frame_count,
                line_length = e.line_length, shift = { e.shift[1] * k, e.shift[2] * k }, scale = e.scale * k }
        end
        return out
    end }
EOF
    ;;
  esac
}

for v in new old none; do
  R="$RUN/$v"; rm -rf "$R"; mkdir -p "$R"
  harness_config "$R" graphics
  sed -i "s/graphics-quality=medium/graphics-quality=high/; s/video-memory-usage=low/video-memory-usage=high/; s/texture-compression-level=low-quality/texture-compression-level=${VRAM_COMPRESSION:-none}/" "$R/config.ini"
  HARNESS_SNAPSHOT=1 harness_stage "$R" space-age || exit 1
  shim "$v" "$R/mods/$MOD/prototypes/hd/wraith.lua"
  vdisplay_start "$R" 1280x720 || exit 1
  SDL_AUDIODRIVER=dummy taskset -c "$CORES" "$FACTORIO" --config "$R/config.ini" --mod-directory "$R/mods" --window-size 1280x720 > "$R/client.log" 2>&1 &
  pid=$!
  for _ in $(seq 1 600); do
    grep -q "Estimated VRAM usage" "$R/client.log" 2>/dev/null && break
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.5
  done
  kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
  vdisplay_stop "$R" 2>/dev/null
  line=$(grep -o "Estimated VRAM usage.*" "$R/client.log" | head -1)
  grep -E "Error|Failed to load mods" "$R/client.log" | head -3
  echo "$v: ${line:-NO VRAM LINE}"
  results+=("$v $(echo "$line" | grep -o '[0-9.]* MB' | head -1)")
done
printf '%s\n' "${results[@]}" > "$RUN/results.txt"
python3 - "$RUN/results.txt" <<'PY'
import sys
v = {l.split()[0]: float(l.split()[1]) for l in open(sys.argv[1]) if len(l.split()) > 1}
if all(k in v for k in ("new", "old", "none")):
    print("WRAITH VRAM new %.1f MB, old %.1f MB (engine estimate, high quality, compression %s; baseline %.1f MB)" % (
        v["new"] - v["none"], v["old"] - v["none"], __import__("os").environ.get("VRAM_COMPRESSION", "none"), v["none"]))
PY
