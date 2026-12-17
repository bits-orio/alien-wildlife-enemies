#!/usr/bin/env bash
# evidence.sh: in-game evidence for the HD Rime Crawler (HD-SPEC "Evidence").
# Run under a client slot:  dev/hd-slot.sh client bash dev/blender/hd/rimecrawler/evidence.sh
#   - lineup stills on Aquilo: a snow row and an ice row south of the awe-film
#     base, each: new calm, new mad, old crawler (rig mod awe-hd-oldcrawler),
#     vanilla small biter, vanilla medium biter; zoom 1 and 2, day and dusk;
#     ALT mode on (show_entity_info)
#   - a clip with game sound: calm, turning mad, attacking the base by its wall
# Output: /data/src/mts-promo-media/alien-wildlife-enemies/hd/rimecrawler/ingame/
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MOD="$(cd "$HERE/../../../.." && pwd)"
OUT=/data/src/mts-promo-media/alien-wildlife-enemies/hd/rimecrawler/ingame
RIGMOD=/data/src/mts-promo-media/alien-wildlife-enemies/hd/rimecrawler/rigmod/awe-hd-oldcrawler
NAME=rimecrawler-hd
RIG="$MOD/dev/rig.sh"
SO="$MOD/.run/rig-$NAME/userdata/script-output"
mkdir -p "$OUT"
avail=$(free -m | awk '/^Mem:/{print $7}')
[ "$avail" -gt 10240 ] || { echo "only $avail MB free: not starting a client"; exit 1; }
trap 'bash "$RIG" stop $NAME' EXIT
RIG_MODS="$RIGMOD" bash "$RIG" start $NAME 1280x720 3 || exit 1
# the console takes one line: join the Lua with spaces
lua() { bash "$RIG" lua $NAME "$(printf '%s' "$1" | tr '\n' ' ')"; sleep "${2:-1}"; }

lua 'remote.call("awe-film", "prep", "aquilo", 0, 1)' 3
# the lineup: two rows south of the base, on snow-flat and on ice-smooth
lua 'local s = game.players[1].surface; local c = game.players[1].position
c = {x = math.floor(c.x - 1), y = math.floor(c.y - 2)}
storage.rc = c
for _, e in pairs(s.find_entities_filtered{position = c, radius = 60, force = "enemy"}) do e.destroy() end
local tiles = {}
for x = -14, 14 do for y = 6, 11 do tiles[#tiles+1] = {name = "snow-flat", position = {c.x + x, c.y + y}} end
  for y = 12, 17 do tiles[#tiles+1] = {name = "ice-smooth", position = {c.x + x, c.y + y}} end end
s.set_tiles(tiles)
for _, e in pairs(s.find_entities_filtered{area = {{c.x - 15, c.y + 5}, {c.x + 15, c.y + 18}}, type = {"simple-entity", "tree", "cliff"}}) do e.destroy() end
local names = {"awe-rime-crawler-calm", "awe-rime-crawler", "awe-hd-oldcrawler", "small-biter", "medium-biter"}
for row, y in pairs({8.5, 14.5}) do
  for i, n in pairs(names) do
    local u = s.create_entity{name = n, position = {c.x - 10 + (i - 1) * 5, c.y + y}, force = "enemy", direction = defines.direction.southwest}
    if u and u.commandable then u.commandable.set_command{type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 600} end
    if u then pcall(function() u.orientation = 0.66 end) end
    if not u then log("RC_LINEUP missing " .. n) end
  end
end
game.forces.enemy.set_cease_fire(game.forces.player, true)
game.forces.player.set_cease_fire(game.forces.enemy, true)' 2
for spec in "day 0 1" "day 0 2" "dusk 0.38 1" "dusk 0.38 2"; do
  set -- $spec
  f="lineup-$1-zoom$3.png"; rm -f "$SO/$f"
  if [ "$3" = 1 ]; then w=1280; h=720; dy=9; else w=1440; h=900; dy=11.5; fi
  lua "local c = storage.rc; local s = game.players[1].surface; s.daytime = $2
game.take_screenshot{player = game.players[1], surface = s, position = {c.x, c.y + $dy}, resolution = {$w, $h}, zoom = $3, path = '$f',
  hide_clouds = true, hide_fog = true, force_render = true, show_entity_info = true, daytime = $2, anti_alias = false}" 2
  for _ in $(seq 1 40); do [ -s "$SO/$f" ] && break; sleep 0.5; done
  cp "$SO/$f" "$OUT/" && echo "still $OUT/$f"
done
# the clip: a fresh prep (calm cast by the base), then the timeline: calm, mad at 7 s, attack
lua 'remote.call("awe-film", "prep", "aquilo", 0, 1.3)' 3
lua 'remote.call("awe-film", "go", 0)' 1
sleep 4
bash "$RIG" record $NAME 18 "$OUT/clip-calm-mad-attack.mp4"
lua 'remote.call("awe-film", "report")' 1
grep -E "Error|stack traceback" "$(bash "$RIG" log $NAME)" | head -5
grep -E "AWE_FILM|RC_LINEUP" "$(bash "$RIG" log $NAME)" | tail -8
echo EVIDENCE_DONE
