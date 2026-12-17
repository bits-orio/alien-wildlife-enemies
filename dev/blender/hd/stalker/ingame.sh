#!/usr/bin/env bash
# Mire Stalker HD: in-game evidence on the filming rig (dev/rig.sh, private
# display, high graphics, game audio to a private sink). Holds one client slot
# for the whole session and stops the rig at the end, on failure too.
#   ingame.sh stills <tag> <out_dir>   lineup stills: stalker calm and mad, big
#                                      and medium stomper, on Gleba ground, zoom
#                                      1 and 2, day and dusk, ALT mode on
#   ingame.sh clip <out_dir>           ~18 s with game sound: calm, turning mad,
#                                      attacking a small factory beside a wall
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../../.." && pwd)"
mode="$1"; shift
NAME=stalker-hd
RIG="$repo/dev/rig.sh"
OUTS="$repo/.run/rig-$NAME/userdata/script-output"

# the game's console takes one line: newlines become spaces
lua() { bash "$RIG" lua "$NAME" "$(printf '%s' "$1" | tr '\n' ' ')"; }
wait_file() { for _ in $(seq 1 120); do [ -s "$OUTS/$1" ] && return 0; sleep 0.5; done; echo "missing $1"; return 1; }

session() {
  avail=$(free -m | awk '/^Mem:/{print $7}')
  [ "$avail" -gt 10500 ] || { echo "only $avail MB free: not starting a client"; return 1; }
  trap 'bash "$RIG" stop "$NAME" >/dev/null 2>&1' EXIT
  bash "$RIG" start "$NAME" 1920x1080 7 || return 1
  # console commands have their own storage: keep the base centre there
  lua 'storage.c=remote.call("awe-film","prep","gleba",0,1)'
  sleep 3
  "$@"
}

# a lineup row 16 tiles south of the base: stalker calm, stalker mad, big and
# medium stomper; frozen once their legs have settled
SPAWN='local s=game.planets.gleba.surface local c=storage.c
for _,e in pairs(s.find_entities_filtered{position=c,radius=90,force="enemy"}) do e.destroy() end
game.forces.enemy.set_cease_fire(game.forces.player,true) game.forces.player.set_cease_fire(game.forces.enemy,true)
storage.lineup={}
for i,n in pairs({"awe-gleba-stalker-2","awe-gleba-stalker-2-mad","big-stomper-pentapod","medium-stomper-pentapod"}) do
 local x=c.x-24+(i-1)*17 local y=c.y+18
 local u=s.create_entity{name=n,position={x,y},force="enemy",direction=defines.direction.south}
 if u then storage.lineup[#storage.lineup+1]=u if u.commandable then u.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=36000} end end
end'
FREEZE='for _,u in pairs(storage.lineup) do if u.valid then u.active=false end end'

stills() {
  tag="$1"; out="$2"; mkdir -p "$out"
  lua "$SPAWN"; sleep 6; lua "$FREEZE"; sleep 1
  # zoom 1: the whole row; zoom 2: stalkers, then stompers
  for dt in ${DAYTIMES:-0 0.33}; do
    case "$dt" in 0) dn=day ;; 0.33) dn=dusk ;; *) dn="dt$dt" ;; esac
    lua "remote.call('awe-film','shoot',$dt,1,'$tag-z1-$dn.png',1.5,15,2400,1000)"; wait_file "$tag-z1-$dn.png" || return 1
    lua "remote.call('awe-film','shoot',$dt,2,'$tag-z2-stalkers-$dn.png',-15.5,15,2200,1100)"; wait_file "$tag-z2-stalkers-$dn.png" || return 1
    lua "remote.call('awe-film','shoot',$dt,2,'$tag-z2-stompers-$dn.png',18.5,15,2200,1100)"; wait_file "$tag-z2-stompers-$dn.png" || return 1
  done
  sleep 1
  cp "$OUTS/$tag"-*.png "$out/"
  grep -E "Error|stack traceback" "$repo/.run/rig-$NAME/client.log" | head -5
  echo "stills in $out"
}

clip() {
  out="$1"; mkdir -p "$out"
  # the calm stalker beside the base's east wall; a timer in the console's
  # level script turns it mad 6 s into the recording, and it attacks
  lua 'local s=game.planets.gleba.surface local c=storage.c
for _,e in pairs(s.find_entities_filtered{position=c,radius=90,force="enemy"}) do e.destroy() end
game.forces.enemy.set_cease_fire(game.forces.player,true) game.forces.player.set_cease_fire(game.forces.enemy,true)
local u=s.create_entity{name="awe-gleba-stalker-2",position={c.x+21,c.y+4},force="enemy",direction=defines.direction.west}
if u.commandable then u.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=36000} end
storage.clipu=u game.players[1].teleport({c.x+11,c.y+2},s) s.daytime=0.22'
  sleep 2
  lua 'storage.t0=game.tick+60*7 script.on_event(defines.events.on_tick, function(ev)
if ev.tick < storage.t0 then return end
local s=game.planets.gleba.surface local c=storage.c local u=storage.clipu
if u and u.valid then local pos=u.position u.destroy()
local m=s.create_entity{name="awe-gleba-stalker-2-mad",position=pos,force="enemy",direction=defines.direction.west}
game.forces.enemy.set_cease_fire(game.forces.player,false) game.forces.player.set_cease_fire(game.forces.enemy,false)
if m and m.commandable then m.commandable.set_command{type=defines.command.attack_area,destination={c.x+6,c.y-1},radius=12,distraction=defines.distraction.by_anything} end end
script.on_event(defines.events.on_tick, nil) end) game.players[1].clear_console()'
  sleep 0.5
  bash "$RIG" record "$NAME" 19 "$out/stalker-hd-clip.mp4"
  grep -E "Error|stack traceback" "$repo/.run/rig-$NAME/client.log" | head -5
  echo "clip in $out"
}

# the torso shadow's placement on a plain concrete floor (engine-placed leg
# shadows beside it), zoom 2, day
shadowcheck() {
  out="$1"; mkdir -p "$out"
  lua 'local s=game.planets.gleba.surface local c=storage.c local t={}
for x=-14,14 do for y=20,40 do t[#t+1]={name="refined-concrete",position={c.x+x,c.y+y}} end end s.set_tiles(t)
for _,e in pairs(s.find_entities_filtered{area={{c.x-14,c.y+20},{c.x+14,c.y+40}}}) do if e.type~="character" then e.destroy() end end
game.forces.enemy.set_cease_fire(game.forces.player,true) game.forces.player.set_cease_fire(game.forces.enemy,true)
storage.sc=s.create_entity{name="awe-gleba-stalker-2",position={c.x-3,c.y+28},force="enemy",direction=defines.direction.south}
if storage.sc.commandable then storage.sc.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=36000} end'
  sleep 6; lua 'if storage.sc.valid then storage.sc.active=false end'; sleep 1
  lua 'local e=storage.sc local s=e.surface s.daytime=0 game.take_screenshot{player=game.players[1],surface=s,position={e.position.x+2,e.position.y},resolution={1600,1000},zoom=2,path="shadowcheck-z2.png",hide_clouds=true,hide_fog=true,force_render=true,show_entity_info=true,daytime=0,anti_alias=false} log("SC at "..e.position.x..","..e.position.y)'
  wait_file shadowcheck-z2.png || return 1
  cp "$OUTS/shadowcheck-z2.png" "$out/"
  echo "shadowcheck in $out"
}

case "$mode" in
  shadowcheck) session shadowcheck "$@" ;;
  stills) session stills "$@" ;;
  clip) session clip "$@" ;;
  *) sed -n 2,10p "$0"; exit 1 ;;
esac
