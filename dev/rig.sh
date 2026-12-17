#!/usr/bin/env bash
# Filming rig for AWE: a Space Age client with AWE and the dev-only awe-film mod (no Diggy) on a private X display, its sound routed to a private PulseAudio
# null sink, so recordings carry the game's own audio and nothing plays on
# the desktop. Several rigs can run side by side (one name each).
#
#   rig.sh start <name> [WxH] [seed]   stage mods, create a world, start the client
#   rig.sh lua <name> <code>           run "/c <code>" in the client's console
#   rig.sh snap <name> <x> <y> <w> <h> <out.png> [zoom]   game.take_screenshot
#   rig.sh shot <name> <out.png>       screenshot of the window (GUI included)
#   rig.sh record <name> <secs> <out.mp4>   window video + game audio, realtime
#   rig.sh log <name>                  path of the client log
#   rig.sh stop <name>                 quit the client, its display and its sink
#
# Extra dev-only mods: RIG_MODS="dir1 dir2". AWE is staged as a snapshot.
# Pinned to all cores but two (the user keeps two for browsing).
set -uo pipefail
DEV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../harness-lib.sh
. "$DEV/harness-lib.sh"
# shellcheck source=../../vdisplay.sh
. "$DEV/vdisplay.sh"
CORES="${RIG_CORES:-2-$(( $(nproc) - 1 ))}"
cmd="${1:-}"; name="${2:-}"
[ -n "$name" ] || { sed -n 2,16p "$0"; exit 1; }
RUN="$REPO/.run/rig-$name"
SINK="awe_rig_$name"

client_pid() { cat "$RUN/pid" 2>/dev/null; }
window() {
  local id W=""
  for id in $(xdotool search --pid "$(client_pid)" 2>/dev/null); do
    case "$(xdotool getwindowname "$id" 2>/dev/null)" in Factorio*) W=$id ;; esac
  done
  echo "$W"
}
use_display() { DISPLAY=$(cat "$RUN/display" 2>/dev/null) || { echo "rig $name not running"; exit 1; }; export DISPLAY; }

# This rig's stream (matched by the client's pid) goes to its own sink, whatever
# PipeWire's stream-restore remembers; any other Factorio stream that plays on
# a real output is reported.
audio_check() {
  pactl -f json list sink-inputs 2>/dev/null | RIG_PID="$(client_pid)" RIG_SINK="$SINK" python3 -c '
import json, os, subprocess, sys
sinks = {s["index"]: s["name"] for s in json.loads(subprocess.check_output(["pactl", "-f", "json", "list", "sinks"]))}
for i in json.load(sys.stdin):
    app = i["properties"].get("application.name", "")
    if i["properties"].get("application.process.id") == os.environ["RIG_PID"] and sinks.get(i["sink"]) != os.environ["RIG_SINK"]:
        subprocess.run(["pactl", "move-sink-input", str(i["index"]), os.environ["RIG_SINK"]], check=True)
        print("moved", app, "to", os.environ["RIG_SINK"])
    elif (app.startswith("Factorio") or app.startswith("awe-rig")) and not sinks.get(i["sink"], "").startswith("awe_rig_"):
        print("AUDIO WARNING:", app, "plays on", sinks.get(i["sink"]))
'
}

stop_rig() {
  local pids p
  pids=$(ps -C factorio -o pid=,args= | grep -F -- "--config $RUN/" | awk '{print $1}')
  for p in $pids; do kill "$p" 2>/dev/null; done
  for p in $pids; do
    for _ in $(seq 1 40); do kill -0 "$p" 2>/dev/null || break; sleep 0.25; done
    kill -9 "$p" 2>/dev/null
  done
  [ -f "$RUN/audio-watch.pid" ] && kill "$(cat "$RUN/audio-watch.pid")" 2>/dev/null; rm -f "$RUN/audio-watch.pid"
  rm -f "$RUN/pid" "$RUN"/confirmed-*
  vdisplay_stop "$RUN" 2>/dev/null
  if [ -f "$RUN/sink.module" ]; then pactl unload-module "$(cat "$RUN/sink.module")" 2>/dev/null; rm -f "$RUN/sink.module"; fi
}

case "$cmd" in
  start)
    SIZE="${3:-1280x720}"; SEED="${4:-1}"
    stop_rig
    mkdir -p "$RUN"; rm -f "$RUN/world.zip" "$RUN/client.log"; rm -rf "$RUN/userdata/script-output"
        harness_config "$RUN" graphics
    # Recording quality: full-resolution sprites; sound on, music off.
    sed -i 's/graphics-quality=medium/graphics-quality=high/; s/video-memory-usage=low/video-memory-usage=high/' "$RUN/config.ini"
    printf '[sound]\nmaster-volume=0.8\nmusic-volume=0\n' >> "$RUN/config.ini"
    extra=(); for m in ${RIG_MODS:-}; do extra+=("$m"); done
    HARNESS_SNAPSHOT=1 harness_stage "$RUN" space-age "$DEV/mods/awe-film" "${extra[@]}" || exit 1
    taskset -c "$CORES" "$FACTORIO" --config "$RUN/config.ini" --create "$RUN/world.zip" --mod-directory "$RUN/mods" \
      --map-gen-seed "$SEED" > "$RUN/create.log" 2>&1 || { tail -20 "$RUN/create.log"; exit 1; }
    mod=$(pactl load-module module-null-sink "sink_name=$SINK" "sink_properties=device.description=$SINK") || { echo "no null sink"; exit 1; }
    echo "$mod" > "$RUN/sink.module"
    vdisplay_start "$RUN" "$SIZE" || exit 1
    SDL_AUDIODRIVER=pulseaudio PULSE_SINK="$SINK" nohup taskset -c "$CORES" "$FACTORIO" --config "$RUN/config.ini" --mod-directory "$RUN/mods" \
      --window-size "$SIZE" --load-game "$RUN/world.zip" > "$RUN/client.log" 2>&1 &
    PID=$!; echo "$PID" > "$RUN/pid"
    for _ in $(seq 1 360); do
      audio_check >/dev/null 2>&1
      grep -q HARNESS_READY "$RUN/client.log" 2>/dev/null && {
        sleep 1; audio_check
        # Watchdog: PipeWire may re-route the stream later (stream-restore);
        # keep it on the rig's sink for the client's whole life.
        ( while kill -0 "$PID" 2>/dev/null; do audio_check >/dev/null 2>&1; sleep 1; done ) >/dev/null 2>&1 &
        echo $! > "$RUN/audio-watch.pid"
        echo "rig $name ready pid=$PID display=$DISPLAY sink=$SINK"; exit 0; }
      kill -0 "$PID" 2>/dev/null || { echo "client exited:"; tail -20 "$RUN/client.log"; stop_rig; exit 1; }
      grep -q "Failed to load mods" "$RUN/client.log" 2>/dev/null && { grep -A5 "Failed to load mods" "$RUN/client.log"; stop_rig; exit 1; }
      sleep 0.5
    done
    echo "client not ready after 180 s"; stop_rig; exit 1 ;;
  lua)
    use_display; W=$(window); [ -n "$W" ] || { echo "window not found"; exit 1; }
    xdotool windowraise "$W"; xdotool windowfocus --sync "$W" 2>/dev/null; sleep 0.2
    printf '%s' "/c $3" | xclip -selection clipboard -i 2>/dev/null
    for _ in 1 2; do
      xdotool key --window "$W" grave; sleep 0.2
      xdotool key --window "$W" ctrl+v; sleep 0.1; xdotool key --window "$W" Return; sleep 1
      [ -f "$RUN/confirmed-$(client_pid)" ] && break
      touch "$RUN/confirmed-$(client_pid)"
    done ;;
  snap)
    OUT_FILE="$RUN/userdata/script-output/rig-snap.png"; rm -f "$OUT_FILE"
    ZOOM="${8:-1}"; WPX=$(python3 -c "print(round($5*32*$ZOOM))"); HPX=$(python3 -c "print(round($6*32*$ZOOM))")
    "$0" lua "$name" "game.take_screenshot{player=game.player, position={$3,$4}, resolution={$WPX,$HPX}, zoom=$ZOOM, path='rig-snap.png', daytime=0, hide_clouds=true, hide_fog=true, force_render=true, show_entity_info=true}"
    for _ in $(seq 1 40); do [ -s "$OUT_FILE" ] && break; sleep 0.25; done
    [ -s "$OUT_FILE" ] || { echo "no screenshot written"; exit 1; }
    sleep 0.3; cp "$OUT_FILE" "$7"; echo "$7" ;;
  shot)
    use_display; W=$(window); import -window "$W" "$3" && echo "$3" ;;
  record)
    use_display; audio_check; SECS="$3"; OUTF="$4"; SIZE=$(xdpyinfo -display "$DISPLAY" | awk '/dimensions/{print $2}')
    taskset -c "$CORES" ffmpeg -y -loglevel error -thread_queue_size 1024 -f x11grab -draw_mouse 0 -framerate 30 -video_size "$SIZE" -i "$DISPLAY" \
      -thread_queue_size 1024 -f pulse -i "$SINK.monitor" -t "$SECS" \
      -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -b:a 160k -ar 48000 -movflags +faststart "$OUTF" \
      && echo "$OUTF" ;;
  log) echo "$RUN/client.log" ;;
  stop) stop_rig; echo "rig $name stopped" ;;
  *) sed -n 2,16p "$0"; exit 1 ;;
esac
