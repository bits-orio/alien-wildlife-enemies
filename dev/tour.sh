#!/usr/bin/env bash
# tour.sh <v1 dir>: the 36 s tour cut from the four takes (ffmpeg only, no
# voiceover). Per planet: 4.5 s of calm -> mad, then 4.5 s of the boss. One
# static gain per planet (aims the take's mean at -21 dB), 0.12 s fades on every cut.
set -euo pipefail
D="$1"
# planet:gain_dB:startA:startB
SEG=("vulcanus:0.3:5.5:19.5" "gleba:-0.8:5.5:24" "fulgora:-1.6:5.5:22" "aquilo:-1.0:5.5:27.5")
IN=(); FC=""; i=0; n=0
for s in "${SEG[@]}"; do
  IFS=: read -r p g a b <<<"$s"
  IN+=(-i "$D/take-$p.mp4")
  for st in "$a" "$b"; do
    FC+="[$i:v]trim=start=$st:duration=4.5,setpts=PTS-STARTPTS[v$n];"
    FC+="[$i:a]atrim=start=$st:duration=4.5,asetpts=PTS-STARTPTS,volume=${g}dB,afade=t=in:d=0.12,afade=t=out:st=4.38:d=0.12[a$n];"
    n=$((n+1))
  done
  i=$((i+1))
done
for k in $(seq 0 $((n-1))); do FC+="[v$k][a$k]"; done
FC+="concat=n=$n:v=1:a=1[v][a]"
taskset -c 2-31 ffmpeg -y -loglevel error "${IN[@]}" -filter_complex "$FC" -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$D/tour.mp4"
ffmpeg -hide_banner -i "$D/tour.mp4" -af volumedetect -f null - 2>&1 | grep -E "Duration|mean_volume|max_volume"
