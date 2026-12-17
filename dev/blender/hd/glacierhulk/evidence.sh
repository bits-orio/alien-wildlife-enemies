#!/usr/bin/env bash
# In-game evidence for the Glacier Hulk HD round, on a private display
# (dev/rig.sh: high graphics, game audio to a private sink). Holds one shared
# client slot for the whole session; stops the client when done.
#   bash evidence.sh lineup <out_dir> [compress]   stills: zoom 1, 2, 4 x day, dusk
#   bash evidence.sh clip <out_dir>                18 s clip with game sound
# The lineup row: new hulk calm, new hulk mad, old hulk (round 6), vanilla
# behemoth biter, vanilla big stomper pentapod, on Aquilo snow, ALT mode on.
# "compress" adds the dev mod that flags every HD hulk sprite always-compressed.
# The client log's "Estimated VRAM usage for textures" line is copied out.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../../.." && pwd)"
mode="$1"; out="$2"; variant="${3:-}"
mkdir -p "$out"; out="$(cd "$out" && pwd)"
cd "$repo"
RIG=glacierhulk-hd
SO="$repo/.run/rig-$RIG/userdata/script-output"
mods="$here/rigmods/awe-hd-hulk-rig"
[ "$variant" = compress ] && mods="$mods $here/rigmods/awe-hd-hulk-compress"
avail=$(free -m | awk '/^Mem:/{print $7}')
[ "$avail" -gt 10000 ] || { echo "only $avail MB available: not starting a client"; exit 1; }
session() {
  RIG_MODS="$mods" dev/rig.sh start "$RIG" 1920x1080 || return 1
  trap 'dev/rig.sh stop "$RIG" >/dev/null' RETURN
  lua() { dev/rig.sh lua "$RIG" "$1" > /dev/null; }
  lua "log('AWE_HD_RIG hello')"
  lua "remote.call('awe-hd-hulk-rig','prep',0,1.2)"; sleep 25
  if [ "$mode" = lineup ]; then
    lua "remote.call('awe-hd-hulk-rig','lineup',0.625)"; sleep 6
    tag="${variant:-plain}"
    for day in 0 0.42; do
      dn=$([ "$day" = 0 ] && echo day || echo dusk)
      lua "remote.call('awe-hd-hulk-rig','shoot',$day,1,'$tag-$dn-z1.png',1920,640,3)"; sleep 4
      lua "remote.call('awe-hd-hulk-rig','shoot',$day,2,'$tag-$dn-z2.png',1920,1080,-4)"; sleep 4
      lua "remote.call('awe-hd-hulk-rig','shoot',$day,4,'$tag-$dn-z4.png',1920,1080,-11.5)"; sleep 5
    done
    for f in "$SO"/$tag-*.png; do cp "$f" "$out/"; done
  else
    lua "remote.call('awe-hd-hulk-rig','clip_setup',1.9)"; sleep 4
    dev/rig.sh record "$RIG" 18 "$out/glacierhulk-clip.mp4" &
    rec=$!
    sleep 1; lua "remote.call('awe-hd-hulk-rig','clip_walk')"
    sleep 5; lua "remote.call('awe-hd-hulk-rig','clip_mad')"
    wait "$rec"
  fi
  log=$(dev/rig.sh log "$RIG")
  grep -E "Estimated VRAM|AWE_HD|Created an atlas bitmap.*compress" "$log" > "$out/rig-${mode}-${variant:-plain}.log.txt"
  grep -E "Error|stack traceback" "$log" | head -5
  cat "$out/rig-${mode}-${variant:-plain}.log.txt" | head -12
}
# hold one client slot for the whole session
if [ -z "${HULK_SLOT:-}" ]; then HULK_SLOT=1 exec bash dev/hd-slot.sh client env HULK_SLOT=1 bash "$here/evidence.sh" "$@"; fi
session
