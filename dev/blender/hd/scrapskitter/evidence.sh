#!/usr/bin/env bash
# In-game evidence for the Scrap Skitter HD (HD-SPEC "Evidence"). Hold a client
# slot around it:  dev/hd-slot.sh client bash dev/blender/hd/scrapskitter/evidence.sh [out_dir]
# One rig (scrapskitter-hd, private display, game sound to a private sink):
# - a lineup on Fulgora ground: new calm, new mad, the old skitter (dev-only
#   rig mod awe-old-skitter), a vanilla small and medium biter, vanilla scrap
#   and a ruin; game screenshots at zoom 1 and 2, by day and at dusk, ALT on;
# - a clip: calm, turning mad, attacking the awe-film base beside its wall.
# The rig is stopped on exit, whatever happens.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DEV="$(cd "$HERE/../../.." && pwd)"
OUT="${1:-/data/src/mts-promo-media/alien-wildlife-enemies/hd/scrapskitter}"
RIG=scrapskitter-hd
RUN="$(cd "$DEV/.." && pwd)/.run/rig-$RIG"
SO="$RUN/userdata/script-output"
cd "$DEV"
mkdir -p "$OUT"
RIG_MODS="$HERE/rig-mods/awe-old-skitter" ./rig.sh start "$RIG" 1920x1080 || exit 1
trap './rig.sh stop "$RIG"' EXIT
lua() { ./rig.sh lua "$RIG" "$1" >/dev/null; }
wait_file() { for _ in $(seq 1 80); do [ -s "$1" ] && return 0; sleep 0.25; done; echo "missing $1"; return 1; }

lua "remote.call('awe-film','prep','fulgora',0,1.2)"
sleep 25
# the lineup, 9 tiles south of the base centre (the player stands at c + (1, 2))
lua "local p=game.player local s=p.surface local c={x=math.floor(p.position.x-1),y=math.floor(p.position.y-2)} storage.sk={x=c.x,y=c.y+9} for _,e in pairs(s.find_entities_filtered{position={c.x,c.y+9},radius=14}) do if e.type~='character' and e.force.name~='player' then e.destroy() end end local L={{'awe-scrap-skitter-calm',-6.5},{'awe-scrap-skitter',-3.5},{'awe-scrap-skitter-old',-0.5},{'small-biter',2.5},{'medium-biter',6}} for _,e in pairs(L) do local pos={c.x+e[2],c.y+9} local u=s.create_entity{name=e[1],position=pos,force='enemy',direction=defines.direction.southwest} if u and u.commandable then u.commandable.set_command{type=defines.command.stop,distraction=defines.distraction.none,ticks_to_wait=60000} end end for i,dx in pairs({-7,-4.5,-2}) do s.create_entity{name='scrap',position={c.x+dx,c.y+11.5},amount=500} end pcall(s.create_entity,s,{name='fulgoran-ruin-small',position={c.x+3.5,c.y+11.8}}) pcall(s.create_entity,s,{name='fulgoran-ruin-tiny',position={c.x+7,c.y+11.6}}) p.game_view_settings.show_entity_info=true"
sleep 4
for day in 0 0.3; do
  for z in 1 2; do
    case $z in 1) W=960; H=416 ;; 2) W=1536; H=640 ;; esac
    f="lineup-z$z-day$day.png"; rm -f "$SO/$f"
    lua "local s=game.player.surface game.take_screenshot{player=game.player,surface=s,position={storage.sk.x,storage.sk.y+0.9},resolution={$W,$H},zoom=$z,path='$f',daytime=$day,hide_clouds=true,hide_fog=true,force_render=true,show_entity_info=true,anti_alias=false}"
    wait_file "$SO/$f" && sleep 0.5 && cp "$SO/$f" "$OUT/$f"
  done
done
# the clip: the awe-film timeline (calm 0-7 s, mad 7-17 s; the mimic boss
# enters at 17 s, so the cut ends at 18 s), ALT mode on
lua "remote.call('awe-film','prep','fulgora',0,1.2) game.player.game_view_settings.show_entity_info=true"
sleep 25
lua "remote.call('awe-film','go',3)"
RAW="$OUT/clip-take1.raw.mp4"
./rig.sh record "$RIG" 30 "$RAW" >/dev/null
OFF=$(python3 -I go-locate.py "$RAW")
echo "go at $OFF s"
taskset -c 2-31 ffmpeg -y -loglevel error -ss "$OFF" -i "$RAW" -t 18 -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$OUT/scrapskitter-clip.mp4"
ffmpeg -hide_banner -i "$OUT/scrapskitter-clip.mp4" -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume|Duration"
grep -a "AWE_FILM\|Error\|stack traceback" "$RUN/client.log" | tail -8
ls -la "$OUT"/lineup-*.png "$OUT"/scrapskitter-clip.mp4
