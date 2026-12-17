#!/usr/bin/env bash
# In-game evidence for the HD Shard Harrier (HD-SPEC "Evidence"), on a private
# rig (dev/rig.sh: private X display, private audio sink, own write-data).
# Run it under a client slot, which it holds for the whole session:
#   dev/hd-slot.sh client bash dev/blender/hd/shardharrier/ingame.sh <tag> <outdir> [clip]
# <tag> names the files (old = the sprites in the mod now, new = after the
# HD sheets are wired in). Stills: calm harrier, hunting harrier, a vanilla
# medium spitter and a destroyer robot on Aquilo ice at zoom 1 and 2, by
# day and at dusk, ALT mode on. With "clip": a wingbeat close-up and an
# 18 s clip with game sound (calm, turning mad, attacking a walled factory).
set -uo pipefail
DEV="$(cd "$(dirname "$0")/../../.." && pwd)"
TAG="$1"; OUT="$2"; CLIP="${3:-}"
RIG=shardharrier-hd
RUN="$(cd "$DEV/.." && pwd)/.run/rig-$RIG"
SO="$RUN/userdata/script-output"
mkdir -p "$OUT"
avail=$(free -m | awk '/Mem:/{print $7}')
[ "$avail" -gt 10240 ] || { echo "only $avail MB free: not starting a client"; exit 1; }
trap '"$DEV/rig.sh" stop "$RIG" >/dev/null 2>&1' EXIT
"$DEV/rig.sh" start "$RIG" 1600x900 || exit 1
# every command runs under pcall and logs HH_LUA ok|false <error> to the client log
lua() { "$DEV/rig.sh" lua "$RIG" "local ok,err=pcall(function() $(printf '%s' "$1" | tr '\n' ' ') end) log('HH_LUA '..tostring(ok)..' '..tostring(err))" >/dev/null; }
lua "remote.call('awe-film','prep','aquilo',0,1.5)"; sleep 30
# awe-film keeps its state in its own storage: read the base centre off its log line
CXY=$(grep -a -o "AWE_FILM prep aquilo at [-0-9.]*,[-0-9.]*" "$RUN/client.log" | tail -1 | awk '{print $5}')
[ -n "$CXY" ] || { echo "no prep line in the client log"; exit 1; }
PRE="local s=game.get_surface('aquilo') local c={x=${CXY%,*},y=${CXY#*,}} local f={si=s.index,c=c}"

# the lineup: harrier calm, harrier hunting, medium spitter, destroyer; all facing NE (direction 2)
LINEUP="$PRE
for _,e in pairs(s.find_entities_filtered{position=c,radius=60,force='enemy'}) do e.destroy() end
for _,e in pairs(s.find_entities_filtered{position=c,radius=60,name='destroyer'}) do e.destroy() end
game.forces.enemy.set_cease_fire(game.forces.player,true) game.forces.player.set_cease_fire(game.forces.enemy,true)
local function put(n,x,y,force) local u=s.create_entity{name=n,position={c.x+x,c.y+y},force=force or 'enemy'}
 if u then pcall(function() u.orientation=0.125 end) if u.commandable then u.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=36000} end end return u end
put('awe-shard-harrier-calm',-10,8) put('awe-shard-harrier',-3.5,8) put('medium-spitter',3,8) put('destroyer',8,7.5,'player')"
lua "$LINEUP"; sleep 3

shoot() {   # shoot <file> <zoom> <daytime> <w> <h>
  rm -f "$SO/$1"
  lua "$PRE game.take_screenshot{player=game.players[1],surface=game.get_surface(f.si),position={f.c.x-1,f.c.y+6.3},resolution={$4,$5},zoom=$2,path='$1',hide_clouds=true,hide_fog=true,force_render=true,show_entity_info=true,daytime=$3,anti_alias=false}"
  for _ in $(seq 1 60); do [ -s "$SO/$1" ] && break; sleep 0.5; done
  sleep 0.5; cp "$SO/$1" "$OUT/$1" && echo "$OUT/$1"
}
if [ "$CLIP" != only ]; then
shoot "lineup-$TAG-z1-day.png" 1 0 1600 560
shoot "lineup-$TAG-z2-day.png" 2 0 1700 760
shoot "lineup-$TAG-z1-dusk.png" 1 0.33 1600 560
shoot "lineup-$TAG-z2-dusk.png" 2 0.33 1700 760
fi

if [ -n "$CLIP" ]; then
  # ALT mode on in the player's view too; every clip command clears the console it echoes into
  lua "game.players[1].game_view_settings.show_entity_info=true game.players[1].clear_console()"
  # the wingbeat in motion: one harrier flying a straight line, the camera following it at zoom 2.5
  for mood in calm hunt; do
    name=awe-shard-harrier-calm; [ "$mood" = hunt ] && name=awe-shard-harrier
    lua "$PRE
for _,e in pairs(s.find_entities_filtered{position=c,radius=90,force='enemy'}) do e.destroy() end
for _,e in pairs(s.find_entities_filtered{position=c,radius=60,name='destroyer'}) do e.destroy() end
game.forces.enemy.set_cease_fire(game.forces.player,true) game.forces.player.set_cease_fire(game.forces.enemy,true)
local p=game.players[1] s.daytime=0 p.zoom=2.5
local u=s.create_entity{name='$name',position={c.x-40,c.y+14},force='enemy'}
if u and u.commandable then u.commandable.set_command{type=defines.command.go_to_location,destination={c.x+60,c.y+14},distraction=defines.distraction.none,radius=1} end
storage.hu=u
script.on_nth_tick(1,function() if storage.hu and storage.hu.valid then p.teleport({storage.hu.position.x,storage.hu.position.y-1.2},s) end end)
p.clear_console()"
    sleep 1
    "$DEV/rig.sh" record "$RIG" 7 "$OUT/wingbeat-$mood.mp4"
  done
  lua "script.on_nth_tick(nil) game.players[1].clear_console()"
  # the attack clip: calm harriers drift near the walled base, turn mad and attack it
  lua "$PRE
for _,e in pairs(s.find_entities_filtered{position=c,radius=90,force='enemy'}) do e.destroy() end
local p=game.players[1] p.teleport({c.x+2,c.y+3},s) p.zoom=1.3 s.daytime=0.2
storage.hh={}
for i,x in pairs({-6,1,7}) do local u=s.create_entity{name='awe-shard-harrier-calm',position={c.x+x,c.y+11},force='enemy'}
 if u and u.commandable then u.commandable.set_command{type=defines.command.wander,radius=4,distraction=defines.distraction.none} end storage.hh[i]=u end
p.clear_console()"
  ( sleep 6; lua "$PRE
game.forces.enemy.set_cease_fire(game.forces.player,false) game.forces.player.set_cease_fire(game.forces.enemy,false)
for i,u in pairs(storage.hh) do if u.valid then local pos=u.position u.destroy()
 local m=s.create_entity{name='awe-shard-harrier',position=pos,force='enemy'}
 if m and m.commandable then m.commandable.set_command{type=defines.command.attack_area,destination={c.x+2,c.y-1},radius=12,distraction=defines.distraction.by_anything} end end end
game.players[1].clear_console()" ) &
  "$DEV/rig.sh" record "$RIG" 18 "$OUT/clip-$TAG.mp4"
  wait
fi
grep -a -E "HH_LUA|Error|stack traceback" "$RUN/client.log" | head -20
"$DEV/rig.sh" stop "$RIG"
trap - EXIT
