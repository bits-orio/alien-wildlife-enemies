#!/usr/bin/env bash
# film.sh <rig> <region> <daytime> <out.mp4> [settle-secs]: one AWE take on a
# running rig (dev/rig.sh start <rig>): prep the planet, wait for the heat/power
# to settle, run the awe-film timeline (calm 0-7 s, mad 7-17 s, boss 17-33 s),
# record it with game sound and cut the clip to exactly that window.
set -uo pipefail
cd "$(dirname "$0")"
RIG="$1"; REGION="$2"; DAY="$3"; OUT="$4"; SETTLE="${5:-25}"
RUN="$(cd .. && pwd)/.run/rig-$RIG"; LOG="$RUN/client.log"
RAW="${OUT%.mp4}.raw.mp4"
./rig.sh lua "$RIG" "remote.call('awe-film','prep','$REGION',$DAY,1.2)"
sleep "$SETTLE"
./rig.sh lua "$RIG" "remote.call('awe-film','go',3)"
REC0=$(date +%s.%N)
./rig.sh record "$RIG" 44 "$RAW" >/dev/null
START=$(date -d "$(ps -o lstart= -p "$(cat "$RUN/pid")")" +%s)
GO=$(grep -a "AWE_FILM go tick" "$LOG" | tail -1 | awk '{print $1}')
OFF=$(python3 -c "print(max(0, $START + $GO - $REC0 - 0.3))")
echo "go at log $GO s, offset $OFF s into the recording"
taskset -c 2-31 ffmpeg -y -loglevel error -ss "$OFF" -i "$RAW" -t 33 -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$OUT"
ffmpeg -hide_banner -i "$OUT" -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume|Duration"
grep -a "AWE_FILM" "$LOG" | sed 's/^ *//' | tail -8
