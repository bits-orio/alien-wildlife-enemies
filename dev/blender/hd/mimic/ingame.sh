#!/usr/bin/env bash
# In-game evidence for the HD Scrap Mimic, on a private rig (dev/rig.sh:
# Xvfb display, own write-data and mods, game audio to a private sink).
# Holds one shared client slot (dev/hd-slot.sh client) for the session.
#   ingame.sh stills <tag> <outdir>   lineups (zoom 1 and 2, day and dusk) and
#                                     "spot the mimic" (zoom 1 and 2)
#   ingame.sh clip <outdir>           calm -> mad -> attacking a small walled
#                                     factory, 18 s with game sound
# ALT mode is on in every capture (take_screenshot show_entity_info=true;
# the clip turns it on with the game's own setting).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
RIG=mimic-hd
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
  lua "local s=game.planets.fulgora.surface; local c=storage.mc; game.take_screenshot{surface=s, position={c.x+$2, c.y+$3}, resolution={math.floor($4*32*$6), math.floor($5*32*$6)}, zoom=$6, path='$f', daytime=$7, hide_clouds=true, hide_fog=true, force_render=true, show_entity_info=true, anti_alias=false}"
  for _ in $(seq 1 60); do [ -s "$SO/$f" ] && break; sleep 0.25; done
  sleep 0.5
}

# One Lua line: clear a 40x22 strip at the film site and lay out the lineup:
# big biter, three vanilla scrap piles, the dormant mimic, calm and mad mimic
# (stopped, cease fire), plus the spot-the-mimic quad 14 tiles south.
SETUP="local s=game.planets.fulgora.surface; local c=storage.mc; \
for _,e in pairs(s.find_entities_filtered{area={{c.x-22,c.y-12},{c.x+34,c.y+24}}}) do if e.valid and e.type~='character' then e.destroy() end end; \
game.forces.enemy.set_cease_fire(game.forces.player,true); game.forces.player.set_cease_fire(game.forces.enemy,true); \
local function u(n,x,y) local p=s.find_non_colliding_position(n,{c.x+x,c.y+y},2,0.25) or {c.x+x,c.y+y}; local e=s.create_entity{name=n,position=p,force='enemy',direction=defines.direction.south}; if e and e.commandable then e.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=60*600} end; return e end; \
local function scrap(x,y) s.create_entity{name='scrap',position={c.x+x,c.y+y},amount=60000} end; \
u('big-biter',-15,0); scrap(-10.5,0); scrap(-8,0.5); scrap(-5.5,-0.3); \
s.create_entity{name='awe-scrap-mimic-dormant-2',position={c.x-1,c.y},force='enemy'}; \
u('awe-scrap-mimic-calm',5,0); u('awe-scrap-mimic',12,0); \
if prototypes.entity['awe-mimic-old-v3'] then s.create_entity{name='awe-mimic-old-heap',position={c.x+18.5,c.y}}; s.create_entity{name='awe-mimic-old-v3',position={c.x+25,c.y}} end; \
scrap(-3,14); scrap(0,15.5); scrap(3.5,14.2); s.create_entity{name='awe-scrap-mimic-dormant-3',position={c.x+0.6,c.y+12.6},force='enemy'}; \
log('MIMIC_SHOTS setup')"

start_rig() {
  RIG_MODS="$HERE/awe-mimic-old" ./rig.sh start $RIG 1600x900 || exit 1
  trap './rig.sh stop $RIG >/dev/null' EXIT
  lua "game.players[1].game_view_settings.show_entity_info=true"
}

case "$mode" in
  stills|clip|close)
    need_mem
    exec ./hd-slot.sh client "$HERE/ingame.sh" "_$mode" "${@:2}" ;;
  _stills)
    tag="${2:?tag}"; out="${3:?outdir}"; mkdir -p "$out"
    start_rig
    lua "storage.mc=remote.call('awe-film','prep','fulgora',0,1.2)"; sleep 20
    lua "$SETUP"; sleep 6
    for z in 1 2; do for d in day:0 dusk:0.32; do
      n=${d%%:*}; t=${d##*:}
      shoot lineup-z$z-$n.png 4.5 0.4 46 8 $z $t; cp "$SO/lineup-z$z-$n.png" "$out/$tag-lineup-z$z-$n.png"
    done; done
    for z in 1 2; do shoot spot-z$z.png 0.2 14.3 12 7 $z 0; cp "$SO/spot-z$z.png" "$out/$tag-spot-the-mimic-z$z.png"; done
    echo "log errors: $(grep -c 'Error\|stack traceback' "$(./rig.sh log $RIG)")"
    ls -la "$out" | grep "$tag" ;;
  _clip)
    out="${2:?outdir}"; mkdir -p "$out"
    start_rig
    ./film.sh $RIG fulgora 0 "$out/mimic-hd-take.mp4" 25
    echo "log errors: $(grep -c 'Error\|stack traceback' "$(./rig.sh log $RIG)")" ;;
  _close)
    # the mimic itself, close: a dormant heap beside the walled factory (calm),
    # it unfolds when the cease-fire lifts (turning mad), then attacks
    out="${2:?outdir}"; mkdir -p "$out"
    start_rig
    lua "storage.mc=remote.call('awe-film','prep','fulgora',0,1.2)"; sleep 25
    lua "local s=game.planets.fulgora.surface; local c=storage.mc; for _,e in pairs(s.find_entities_filtered{position=c,radius=60,force='enemy'}) do e.destroy() end; storage.mp={c.x-9,c.y+6}; s.create_entity{name='awe-scrap-mimic-dormant-1',position=storage.mp,force='enemy'}; local p=game.players[1]; p.teleport({c.x-5,c.y+3}); remote.call('awe-dev','cinema',1,2.0); p.teleport({c.x-5,c.y+3})"
    sleep 3
    ( ./rig.sh record $RIG 24 "$out/mimic-hd-close.raw.mp4" >/dev/null ) &
    rec=$!
    sleep 5
    lua "game.forces.enemy.set_cease_fire(game.forces.player,false); game.forces.player.set_cease_fire(game.forces.enemy,false)"
    wait $rec
    taskset -c 2-31 ffmpeg -y -loglevel error -ss 1.5 -i "$out/mimic-hd-close.raw.mp4" -t 20 -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p \
      -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$out/mimic-hd-clip.mp4"
    ffmpeg -hide_banner -i "$out/mimic-hd-clip.mp4" -af volumedetect -f null - 2>&1 | grep -E "Duration|mean_volume|max_volume"
    echo "log errors: $(grep -c 'Error\|stack traceback' "$(./rig.sh log $RIG)")" ;;
  *) sed -n 2,11p "$0"; exit 1 ;;
esac
