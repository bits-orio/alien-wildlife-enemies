#!/usr/bin/env bash
# In-game evidence for the Mire Skitterer HD round (HD-SPEC "Evidence").
# Run from the repo root, holding a client slot for the whole session:
#   bash dev/hd-slot.sh client bash dev/blender/hd/skitterer/evidence.sh <out_dir>
# Starts the rig "skitterer-hd" (dev/rig.sh: private X display, high graphics,
# game audio on a private sink), lets the awe-film mod build its little Gleba
# base, then:
#   lineup-z{1,2}-{day,dusk}.png  calm | mad skitterer | small wriggler |
#                                 medium wriggler | small biter, ALT mode on
#   clip.mp4                      ~16 s with game sound: calm skitterers by the
#                                 wall, turning mad, chewing into the factory
# and stops the rig (also on failure).
set -uo pipefail
OUT="${1:?out dir}"; mkdir -p "$OUT"
RIG=skitterer-hd
REPO="$(pwd)"
SO="$REPO/.run/rig-$RIG/userdata/script-output"
R() { bash dev/rig.sh "$@"; }
L() { R lua "$RIG" "$1; remote.call('awe-dev','cinema',1)" >/dev/null; }   # cinema: clears the console (no command text in shots)
trap 'R stop "$RIG" >/dev/null 2>&1' EXIT

avail=$(free -m | awk '/^Mem:/{print $7}')
[ "$avail" -gt 10240 ] || { echo "only $avail MB free: not starting a client (rule: keep 8 GB after ~2 GB for it)"; exit 1; }
R start "$RIG" 1920x1080 || exit 1

# the base (belts, assemblers, furnaces, turrets, a wall on the east side)
L "storage.skc = remote.call('awe-film','prep','gleba',0,1.5)"
sleep 25
L "game.players[1].game_view_settings.show_entity_info = true"   # ALT mode

# lineup: stand everything still on open ground south of the base
LINEUP="local s=game.players[1].surface; local c=storage.skc; game.forces.enemy.set_cease_fire(game.forces.player,true); game.forces.player.set_cease_fire(game.forces.enemy,true);
for _,e in pairs(s.find_entities_filtered{position={c.x,c.y+9},radius=14,force='enemy'}) do e.destroy() end
local A={{c.x-12,c.y+4},{c.x+15,c.y+14}}
for _,e in pairs(s.find_entities_filtered{area=A,type={'tree','plant','simple-entity','simple-entity-with-owner','fish'}}) do e.destroy() end
s.destroy_decoratives{area=A}
local names={'awe-gleba-skitterer','awe-gleba-skitterer-mad','small-wriggler-pentapod','medium-wriggler-pentapod','small-biter'}
storage.skl={}
for i,n in pairs(names) do local p={c.x-8+i*3.2,c.y+9}; p=s.find_non_colliding_position(n,p,2,0.25) or p
 local u=s.create_entity{name=n,position=p,force='enemy',direction=defines.direction.southeast}
 if u and u.commandable then u.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=60*900} end
 storage.skl[i]=u end"
L "$(echo "$LINEUP" | tr '\n' ' ')"
sleep 3
shoot() {  # name daytime zoom w h
  rm -f "$SO/$1"
  L "local c=storage.skc; game.take_screenshot{player=game.players[1],position={c.x+1.6,c.y+8.6},resolution={$4,$5},zoom=$3,path='$1',daytime=$2,hide_clouds=true,hide_fog=true,force_render=true,show_entity_info=true,anti_alias=false}"
  for _ in $(seq 1 40); do [ -s "$SO/$1" ] && break; sleep 0.25; done
  sleep 0.3; cp "$SO/$1" "$OUT/$1" && echo "$OUT/$1"
}
shoot lineup-z1-day.png 0 1 640 220
shoot lineup-z2-day.png 0 2 1240 420
shoot lineup-z1-dusk.png 0.45 1 640 220
shoot lineup-z2-dusk.png 0.45 2 1240 420

# the clip: three calm skitterers outside the wall, then they turn mad and bite
CLIP_SETUP="local s=game.players[1].surface; local c=storage.skc
for _,e in pairs(s.find_entities_filtered{position=c,radius=40,force='enemy'}) do e.destroy() end
for _,t in pairs(s.find_entities_filtered{position=c,radius=30,name='gun-turret'}) do t.get_inventory(defines.inventory.turret_ammo).clear() end
s.daytime=0.3
storage.skm={}
for i=1,3 do local p={c.x+16.5+i*0.7,c.y-1.5+i*1.3}; local u=s.create_entity{name='awe-gleba-skitterer',position=p,force='enemy',direction=defines.direction.west}
 if u then u.commandable.set_command{type=defines.command.wander,radius=2,distraction=defines.distraction.none} end; storage.skm[i]=u end
local p=game.players[1]; p.teleport({c.x+8,c.y+0.5}); remote.call('awe-dev','cinema',1,2.4)"
L "$(echo "$CLIP_SETUP" | tr '\n' ' ')"
sleep 2
R record "$RIG" 16 "$OUT/clip.mp4" &
REC=$!
sleep 5
MAD="local s=game.players[1].surface; local c=storage.skc
game.forces.enemy.set_cease_fire(game.forces.player,false); game.forces.player.set_cease_fire(game.forces.enemy,false)
local tgt=s.find_entities_filtered{position=c,radius=20,type={'assembling-machine','transport-belt','furnace'},force='player'}
for i,u in pairs(storage.skm) do if u.valid then local pos,dir=u.position,u.direction; u.destroy()
 local m=s.create_entity{name='awe-gleba-skitterer-mad',position=pos,force='enemy',direction=dir}
 if m and tgt[i] then m.commandable.set_command{type=defines.command.attack,target=tgt[i*3] or tgt[i],distraction=defines.distraction.by_damage} end end end"
L "$(echo "$MAD" | tr '\n' ' ')"
wait "$REC"
ls -la "$OUT"
grep -E "Error|stack traceback" "$(R log "$RIG")" | head -5
echo EVIDENCE_DONE
