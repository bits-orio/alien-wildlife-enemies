#!/usr/bin/env bash
# The Scrap Skitter clip (HD-SPEC "Evidence"): calm skitters below the awe-film
# base on Fulgora, turning mad after 5 s and attacking the base beside its wall,
# with game sound and ALT mode on. The base's turrets are emptied and switched
# off so the take shows the skitters chewing on it rather than dying at once. Hold a client slot around it:
#   dev/hd-slot.sh client bash dev/blender/hd/scrapskitter/clip.sh [out_dir]
# One console command arms a level-script tick handler that clears the console,
# swaps calm for mad and orders the attack, so no command is typed during the take.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DEV="$(cd "$HERE/../../.." && pwd)"
OUT="${1:-/data/src/mts-promo-media/alien-wildlife-enemies/hd/scrapskitter}"
RIG=scrapskitter-hd
RUN="$(cd "$DEV/.." && pwd)/.run/rig-$RIG"
cd "$DEV"
./rig.sh start "$RIG" 1920x1080 || exit 1
trap './rig.sh stop "$RIG"' EXIT
lua() { ./rig.sh lua "$RIG" "$1" >/dev/null; }
lua "remote.call('awe-film','prep','fulgora',0,1.2)"
sleep 25
lua "local p=game.player local s=p.surface local c={x=math.floor(p.position.x-1),y=math.floor(p.position.y-2)} for _,e in pairs(s.find_entities_filtered{position=c,radius=60,force='enemy'}) do e.destroy() end local U={} for i,dx in pairs({-4,-2,0,2,4}) do local u=s.create_entity{name='awe-scrap-skitter-calm',position={c.x+dx,c.y+10+(i%2)},force='enemy'} if u and u.commandable then u.commandable.set_command{type=defines.command.wander,radius=2.5,distraction=defines.distraction.none} end end for _,t in pairs(s.find_entities_filtered{position=c,radius=30,type={'ammo-turret','electric-turret'}}) do local inv=t.get_inventory(defines.inventory.turret_ammo) if inv then inv.clear() end pcall(function() t.disabled_by_script=true end) end p.teleport({c.x+0.5,c.y+6.5}) p.zoom=3 p.game_view_settings.show_entity_info=true local t0=game.tick+90 script.on_event(defines.events.on_tick,function(e) if e.tick==t0 then p.clear_console() end if e.tick==t0+300 then game.forces.enemy.set_cease_fire(game.forces.player,false) game.forces.player.set_cease_fire(game.forces.enemy,false) for _,u in pairs(s.find_entities_filtered{position=c,radius=30,name='awe-scrap-skitter-calm'}) do local pos=u.position u.destroy() local m=s.create_entity{name='awe-scrap-skitter',position=pos,force='enemy'} if m and m.commandable then m.commandable.set_command{type=defines.command.attack_area,destination={c.x+0.5,c.y+4},radius=6,distraction=defines.distraction.by_anything} end end end end)"
RAW="$OUT/clip-take4.raw.mp4"
./rig.sh record "$RIG" 22 "$RAW" >/dev/null
# the take starts 1.5 s in (the tick handler cleared the console then); 18 s
taskset -c 2-31 ffmpeg -y -loglevel error -ss 1.5 -i "$RAW" -t 18 -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$OUT/scrapskitter-clip.mp4"
ffmpeg -hide_banner -i "$OUT/scrapskitter-clip.mp4" -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume|Duration"
grep -a "Error\|stack traceback" "$RUN/client.log" | tail -5
echo CLIP_DONE
