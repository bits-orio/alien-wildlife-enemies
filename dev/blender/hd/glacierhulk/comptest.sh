#!/usr/bin/env bash
# Compression test: the same Aquilo lineup scene and camera, run once per case,
#   none        texture compression off (sprites as RGBA in memory)
#   none-flag   compression off, HD hulk sprites flagged always-compressed
#   hq          the game's default setting (high-quality compression), no flag
# stills at zoom 1, 2, 4 by day and at dusk, the client's resident memory
# after the shots (llvmpipe: textures live in RAM) and Factorio's own VRAM
# estimate line. Holds one client slot for the whole run; stops its client.
#   bash comptest.sh <out_dir> [cases...]
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../../.." && pwd)"
out="$1"; shift
cases=("$@"); [ ${#cases[@]} -gt 0 ] || cases=(none none-flag hq)
mkdir -p "$out"; out="$(cd "$out" && pwd)"
if [ -z "${HULK_SLOT:-}" ]; then exec bash "$repo/dev/hd-slot.sh" client env HULK_SLOT=1 bash "$here/comptest.sh" "$out" "${cases[@]}"; fi
cd "$repo"
RIG=glacierhulk-hd
SO="$repo/.run/rig-$RIG/userdata/script-output"
rig="$here/rigmods/awe-hd-hulk-rig"
flag="$here/rigmods/awe-hd-hulk-compress"
for c in "${cases[@]}"; do
  avail=$(free -m | awk '/^Mem:/{print $7}')
  [ "$avail" -gt 10000 ] || { echo "only $avail MB available: stopping"; exit 1; }
  case "$c" in none) lvl=none; mods=("$rig") ;; none-flag) lvl=none; mods=("$rig" "$flag") ;; hq) lvl=high-quality; mods=("$rig") ;; esac
  bash "$here/compress_rig.sh" start "$RIG" "$lvl" "${mods[@]}" || exit 1
  lua() { dev/rig.sh lua "$RIG" "$1" > /dev/null; }
  lua "log('AWE_HD_RIG hello')"
  lua "remote.call('awe-hd-hulk-rig','prep',0,1.2)"; sleep 25
  lua "remote.call('awe-hd-hulk-rig','lineup',0.625)"; sleep 6
  for day in 0 0.42; do
    dn=$([ "$day" = 0 ] && echo day || echo dusk)
    lua "remote.call('awe-hd-hulk-rig','shoot',$day,1,'$c-$dn-z1.png',1920,640,3)"; sleep 4
    lua "remote.call('awe-hd-hulk-rig','shoot',$day,2,'$c-$dn-z2.png',1920,1080,-4)"; sleep 4
    lua "remote.call('awe-hd-hulk-rig','shoot',$day,4,'$c-$dn-z4.png',1920,1080,-11.5)"; sleep 5
  done
  rss=$(bash "$here/compress_rig.sh" rss "$RIG")
  log=$(dev/rig.sh log "$RIG")
  est=$(grep -h "Estimated VRAM" "$log" | sed 's/^ *[0-9.]* //')
  echo "$c level=$lvl rss_MB=$rss $est" | tee -a "$out/comptest.txt"
  grep -h -E "AWE_HD_COMPRESS|Error|stack traceback" "$log" | head -3
  for f in "$SO"/$c-*.png; do cp "$f" "$out/"; done
  dev/rig.sh stop "$RIG" > /dev/null
done
