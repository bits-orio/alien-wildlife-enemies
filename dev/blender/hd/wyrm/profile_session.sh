#!/usr/bin/env bash
# Bus profile of the wyrm (HD round): one wyrm crossing while a player watches,
# then nothing out. Run inside a client slot:
#   dev/hd-slot.sh client dev/blender/hd/wyrm/profile_session.sh <out_dir>
set -u
cd "$(dirname "$0")/../../../.."
OUT=${1:?out dir}; mkdir -p "$OUT"
R=dev/rig.sh; N=wyrm-hd
RIG_MODS="$PWD/dev/blender/hd/wyrm/awe-wyrm-hd-evidence" $R start $N 1280x720 || exit 1
trap '$R stop $N' EXIT
LOG=$($R log $N)
$R lua $N "remote.call('awe-film','prep','vulcanus',0.2,1)"
sleep 8
$R lua $N "local r = remote.call('awe-dev','demo','wyrm',1,'calm'); log('WYRM_DEMO '..serpent.line(r))"
sleep 7     # the warning (240 ticks), then it breaks out
$R lua $N "remote.call('awe-dev','bus_profile',600); log('WYRM_PROF watched start '..game.tick..' '..serpent.line(remote.call('awe-dev','wyrm_state')))"
sleep 14
$R lua $N "log('WYRM_PROF watched end '..game.tick..' '..serpent.line(remote.call('awe-dev','wyrm_state')))"
$R lua $N "remote.call('awe-dev','stop_all'); remote.call('awe-dev','bus_profile',600); log('WYRM_PROF idle start '..game.tick)"
sleep 14
$R lua $N "log('WYRM_PROF idle end '..game.tick)"
sleep 1
grep -E "WYRM_|BUS_PROF|Error|error" "$LOG" > "$OUT/profile.txt"
cat "$OUT/profile.txt"
