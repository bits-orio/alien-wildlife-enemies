#!/usr/bin/env bash
# In-game evidence for the Emberwing HD round, on a private rig (dev/rig.sh):
# lineup stills (new calm, new mad, old, medium spitter, destroyer, defender)
# at zoom 1 and 2, by day and at dusk, then the awe-film clip with game sound.
# Run from the repo root, inside a client slot:
#   dev/hd-slot.sh client bash dev/blender/hd/emberwing/ingame.sh <out_dir>
set -uo pipefail
OUT="$1"; RIG=emberwing-hd
REPO="$(pwd)"; SO="$REPO/.run/rig-$RIG/userdata/script-output"
mkdir -p "$OUT"
trap 'dev/rig.sh stop $RIG' EXIT
RIG_MODS="$REPO/dev/blender/hd/emberwing/awe-ew-lineup" dev/rig.sh start "$RIG" 1920x1080 || exit 1
lua() { dev/rig.sh lua "$RIG" "$1" >/dev/null; }
lua "remote.call('ew-lineup','setup',0)"
sleep 12
for spec in "1 0 day 900 420" "2 0 day 1700 760" "1 0.36 dusk 900 420" "2 0.36 dusk 1700 760"; do
  set -- $spec
  f="lineup-z$1-$3.png"; rm -f "$SO/$f"
  lua "remote.call('ew-lineup','shoot',$1,$2,'$f',$4,$5)"
  for _ in $(seq 1 40); do [ -s "$SO/$f" ] && break; sleep 0.5; done
  sleep 1; cp "$SO/$f" "$OUT/$f" && echo "$OUT/$f"
done
grep -a "EW_LINEUP" "$(dev/rig.sh log $RIG)" | tail -8
dev/film.sh "$RIG" vulcanus 0 "$OUT/clip-calm-mad-attack.mp4" 25
