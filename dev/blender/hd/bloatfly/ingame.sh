#!/usr/bin/env bash
# In-game evidence for the HD Bloat Fly, on a private rig (dev/rig.sh: Xvfb
# display, own write-data and mods, game audio to a private sink). Holds one
# shared client slot (dev/hd-slot.sh client) for the whole session.
#   ingame.sh stills <outdir>   lineup on Gleba ground (zoom 1 and 2, day and
#                               dusk): small + medium strafer, medium spitter,
#                               the old fly (rig-only mod), new calm, new mad
#   ingame.sh clip <outdir>     the awe-film timeline on Gleba (calm, turning
#                               mad, flies attacking a small walled factory)
#                               with game sound, cut to 20 s
# Console lines that read storage.film run in the awe-film mod's context
# ("/c __awe-film__ ..."). ALT mode is on in every capture (take_screenshot show_entity_info=true; the
# player's game view setting for the clip).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
RIG=bloatfly-hd
OLDFLY=/data/src/mts-promo-media/alien-wildlife-enemies/hd/bloatfly/rigmod/awe-hd-oldfly
mode="${1:?mode}"
cd "$REPO/dev"

need_mem() {
  local avail; avail=$(free -m | awk '/^Mem:/{print $7}')
  [ "$avail" -ge 10240 ] || { echo "only $avail MB available: not starting a client"; exit 1; }
}
lua() { ./rig.sh lua "$RIG" "$1" >/dev/null; }
SO="$REPO/.run/rig-$RIG/userdata/script-output"
shoot() {  # shoot <file> <x> <y> <w_tiles> <h_tiles> <zoom> <daytime>
  local f="$1"; rm -f "$SO/$f"
  lua "__awe-film__ local s=game.get_surface(storage.film.si); local c=storage.film.c; game.take_screenshot{surface=s, position={c.x+$2, c.y+$3}, resolution={math.floor($4*32*$6), math.floor($5*32*$6)}, zoom=$6, path='$f', daytime=$7, hide_clouds=true, hide_fog=true, force_render=true, show_entity_info=true, anti_alias=false}"
  for _ in $(seq 1 80); do [ -s "$SO/$f" ] && break; sleep 0.25; done
  sleep 0.5
}

# One Lua line: clear a strip at the film site and lay out the lineup, every
# unit stopped (cease fire both ways), facing south-west-ish (direction 10).
SETUP="__awe-film__ local s=game.get_surface(storage.film.si); local c=storage.film.c; remote.call('awe-dev','stop_all'); \
for _,e in pairs(s.find_entities_filtered{area={{c.x-26,c.y-10},{c.x+26,c.y+8}}}) do if e.valid and e.type~='character' then e.destroy() end end; \
game.forces.enemy.set_cease_fire(game.forces.player,true); game.forces.player.set_cease_fire(game.forces.enemy,true); \
local function u(n,x,y) local e=s.create_entity{name=n,position={c.x+x,c.y+y},force='enemy',direction=defines.direction.southwest}; if e and e.commandable then pcall(function() e.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=60*600} end) end; return e end; \
u('small-strafer-pentapod',-20,1); u('medium-strafer-pentapod',-11,1); u('medium-spitter',-3,1); \
u('awe-hd-oldfly',3,1); u('awe-gleba-bloatfly-calm',9.5,1); u('awe-gleba-bloatfly',16,1); \
log('BLOATFLY_SHOTS setup')"

start_rig() {
  RIG_MODS="$OLDFLY" ./rig.sh start $RIG 1600x900 || exit 1
  trap './rig.sh stop $RIG >/dev/null' EXIT
  lua "game.players[1].game_view_settings.show_entity_info=true"
}

case "$mode" in
  stills|clip)
    need_mem
    exec ./hd-slot.sh client "$HERE/ingame.sh" "_$mode" "${@:2}" ;;
  _stills)
    out="${2:?outdir}"; mkdir -p "$out"
    start_rig
    lua "remote.call('awe-film','prep','gleba',0,1.2)"; sleep 20
    lua "$SETUP"; sleep 8
    for z in 1 2; do for d in day:0 dusk:0.42; do
      n=${d%%:*}; t=${d##*:}
      shoot lineup-z$z-$n.png 0 -0.5 46 9 $z $t; cp "$SO/lineup-z$z-$n.png" "$out/bloatfly-hd-lineup-z$z-$n.png"
    done; done
    # close pair, zoom 2: calm and mad with their shadows
    shoot pair-z2.png 13 -0.5 14 7 2 0; cp "$SO/pair-z2.png" "$out/bloatfly-hd-pair-z2-day.png"
    shoot pair-z2d.png 13 -0.5 14 7 2 0.42; cp "$SO/pair-z2d.png" "$out/bloatfly-hd-pair-z2-dusk.png"
    echo "log errors: $(grep -c 'Error\|stack traceback' "$(./rig.sh log $RIG)")"
    ls -la "$out" | grep lineup ;;
  _clip)
    out="${2:?outdir}"; mkdir -p "$out"
    start_rig
    ./film.sh $RIG gleba 0 "$out/bloatfly-hd-take.mp4" 25
    echo "log errors: $(grep -c 'Error\|stack traceback' "$(./rig.sh log $RIG)")" ;;
  *) sed -n 2,12p "$0"; exit 1 ;;
esac
