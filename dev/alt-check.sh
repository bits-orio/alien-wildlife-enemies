#!/usr/bin/env bash
# alt-check.sh <rig> <creature>: the once-per-window ALT-mode proof: build the creature's scene, put the camera over the
# assemblers (recipe icons) and save a window screenshot as clips-v3/alt-<rig>.png. Call once per window, before the takes.
set -uo pipefail
cd "$(dirname "$0")"
RIG="$1"; CR="$2"; LOG="$(./rig.sh log "$RIG")"
./rig.sh lua "$RIG" "remote.call('awe-film','solo_prep','$CR')"; sleep 6
read -r X Y < <(grep -a "solo prep $CR" "$LOG" | tail -1 | sed -E 's/.* at (-?[0-9]+),(-?[0-9]+) .*/\1 \2/')
./rig.sh lua "$RIG" "game.player.teleport({$X-1,$Y-2}); game.player.zoom=1.5"; sleep 3
./rig.sh shot "$RIG" /data/src/mts-promo-media/alien-wildlife-enemies/clips-v3/alt-$RIG.png
