#!/usr/bin/env bash
# The compression test's client: dev/rig.sh's "start" (same run folder, so
# dev/rig.sh lua/stop/log work on it), but with the texture compression
# setting chosen here, no game audio, and the client's resident memory
# logged (llvmpipe keeps textures in system RAM, so RSS is the honest
# measure of what the sprites cost). Private Xvfb display only.
#   bash compress_rig.sh start <name> <none|low-quality|high-quality> [extra mod dirs...]
#   bash compress_rig.sh rss <name>        resident memory of the client, MB
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
DEV="$(cd "$here/../../.." && pwd)"
. "$DEV/harness-lib.sh"
. "$DEV/vdisplay.sh"
CORES="2-$(( $(nproc) - 1 ))"
cmd="$1"; name="$2"
RUN="$REPO/.run/rig-$name"
case "$cmd" in
  start)
    level="$3"; shift 3
    "$DEV/rig.sh" stop "$name" >/dev/null 2>&1
    mkdir -p "$RUN"; rm -f "$RUN/world.zip" "$RUN/client.log"; rm -rf "$RUN/userdata/script-output"
    harness_config "$RUN" graphics
    sed -i "s/graphics-quality=medium/graphics-quality=high/; s/video-memory-usage=low/video-memory-usage=high/; s/texture-compression-level=.*/texture-compression-level=$level/" "$RUN/config.ini"
    printf '[sound]\nmaster-volume=0\nmusic-volume=0\n' >> "$RUN/config.ini"
    HARNESS_SNAPSHOT=1 harness_stage "$RUN" space-age "$DEV/mods/awe-film" "$@" || exit 1
    taskset -c "$CORES" "$FACTORIO" --config "$RUN/config.ini" --create "$RUN/world.zip" --mod-directory "$RUN/mods" \
      --map-gen-seed 1 > "$RUN/create.log" 2>&1 || { tail -20 "$RUN/create.log"; exit 1; }
    vdisplay_start "$RUN" 1920x1080 || exit 1
    SDL_AUDIODRIVER=dummy nohup taskset -c "$CORES" "$FACTORIO" --config "$RUN/config.ini" --mod-directory "$RUN/mods" \
      --window-size 1920x1080 --load-game "$RUN/world.zip" > "$RUN/client.log" 2>&1 &
    PID=$!; echo "$PID" > "$RUN/pid"
    for _ in $(seq 1 360); do
      grep -q HARNESS_READY "$RUN/client.log" 2>/dev/null && { echo "client ready pid=$PID level=$level"; exit 0; }
      kill -0 "$PID" 2>/dev/null || { echo "client exited:"; tail -20 "$RUN/client.log"; "$DEV/rig.sh" stop "$name"; exit 1; }
      sleep 0.5
    done
    echo "client not ready"; "$DEV/rig.sh" stop "$name"; exit 1 ;;
  rss)
    ps -o rss= -p "$(cat "$RUN/pid")" | awk '{printf "%.0f\n", $1/1024}' ;;
esac
