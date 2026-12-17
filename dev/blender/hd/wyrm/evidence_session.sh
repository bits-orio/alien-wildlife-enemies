#!/usr/bin/env bash
# In-game evidence for the HD Magma Wyrm, on a private rig (high graphics,
# game audio to a private sink). Run inside a client slot:
#   dev/hd-slot.sh client dev/blender/hd/wyrm/evidence_session.sh <out_dir>
# Writes lineup stills (zoom 1 and 2, day and dusk, ALT on), arch-in-motion
# stills, a clip with game sound, and the client log's relevant lines.
set -u
cd "$(dirname "$0")/../../../.."
OUT=${1:?out dir}; mkdir -p "$OUT"
R=dev/rig.sh; N=wyrm-hd
RIG_MODS="$PWD/dev/blender/hd/wyrm/awe-wyrm-hd-evidence" $R start $N 1920x1080 || exit 1
trap '$R stop $N' EXIT
LOG=$($R log $N)
L() { $R lua $N "$1"; }
L "remote.call('awe-film','prep','vulcanus',0,1); game.player.game_view_settings.show_entity_info = true"
sleep 6
# ── lineup: clear the little base, lay out old / HD calm / HD hunting / demolishers
L "local p = game.player; local s = p.surface; local c = p.position; \
for _, e in pairs(s.find_entities_filtered{position = c, radius = 40, force = {'player','enemy','neutral'}}) do if e.type ~= 'character' then e.destroy() end end; \
log('WYRM_EV centre '..c.x..','..c.y); \
local I = 'awe-wyrm-hd'; \
remote.call(I,'pose', s.index, c.x + 6, c.y - 9, 0.25, 'calm', {old = true, curve = 0.25}); \
remote.call(I,'pose', s.index, c.x + 6, c.y - 3.5, 0.25, 'calm', {curve = 0.25, emerged = 1.5}); \
remote.call(I,'pose', s.index, c.x + 6, c.y + 2, 0.25, 'hunt', {curve = 0.25, emerged = 1.5}); \
remote.call(I,'demolishers', s.index, c.x, c.y)"
sleep 6
CX=$(grep -o "WYRM_EV centre [-0-9.]*,[-0-9.]*" "$LOG" | tail -1 | awk '{print $3}')
X=${CX%,*}; Y=${CX#*,}
$R snap $N "$(python3 -c "print($X-2)")" "$(python3 -c "print($Y+3)")" 60 34 "$OUT/lineup-z1-day.png" 1 >/dev/null
$R snap $N "$(python3 -c "print($X+3)")" "$(python3 -c "print($Y-1)")" 30 17 "$OUT/lineup-z2-day.png" 2 >/dev/null
# the snap helper renders at daytime 0; dusk stills set daytime explicitly
L "local p = game.player; game.take_screenshot{player = p, position = {p.position.x - 2, p.position.y + 3}, resolution = {1920, 1088}, zoom = 1, path = 'wyrm-dusk-z1.png', daytime = 0.33, hide_clouds = true, hide_fog = true, force_render = true, show_entity_info = true}; \
game.take_screenshot{player = p, position = {p.position.x + 3, p.position.y - 1}, resolution = {1920, 1088}, zoom = 2, path = 'wyrm-dusk-z2.png', daytime = 0.33, hide_clouds = true, hide_fog = true, force_render = true, show_entity_info = true}"
sleep 3
RUN=$(dirname "$LOG")
cp "$RUN"/userdata/script-output/wyrm-dusk-z1.png "$OUT/lineup-z1-dusk.png" 2>/dev/null
cp "$RUN"/userdata/script-output/wyrm-dusk-z2.png "$OUT/lineup-z2-dusk.png" 2>/dev/null
L "remote.call('awe-wyrm-hd','clear')"
# ── the crossing: arch in motion and the clip with game sound
L "remote.call('awe-dev','stop_all'); game.player.zoom = 1.15; local r = remote.call('awe-dev','demo','wyrm',1,'default'); log('WYRM_EV demo '..serpent.line(r))"
sleep 0.5
$R record $N 19 "$OUT/wyrm-crossing.mp4" > /dev/null &
REC=$!
# arch stills while it crosses: 10 shots, every 30 ticks, from the end of the warning
sleep 3.3
L "remote.call('awe-wyrm-hd','shots', 10, 30, 'arch', 1.15)"
wait $REC
cp "$RUN"/userdata/script-output/arch-*.png "$OUT/" 2>/dev/null
sleep 6
grep -E "WYRM_|Error|error|AWE wyrm|AWE crosser" "$LOG" > "$OUT/evidence-log.txt"
grep -cE "Error|stack traceback" "$LOG" | sed 's/^/errors in client log: /'
ls -la "$OUT"
