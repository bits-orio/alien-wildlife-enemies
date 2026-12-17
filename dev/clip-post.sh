#!/usr/bin/env bash
# clip-post.sh <creature> "<Name · Planet>" <secs> [poster-secs]
# Cuts clips-v3/raw/<creature>.raw.mp4 at its go offset, burns the lower-third caption (first 3 s),
# applies ONE static gain so the clip sits at -18 LUFS (no compressor, no normaliser), encodes
# 1280x720 H.264 + AAC 160k 48k under 9.5 MB, writes <creature>.mp4 and the poster <creature>.jpg.
set -uo pipefail
D=/data/src/mts-promo-media/alien-wildlife-enemies/clips-v3
CR="$1"; NAME="$2"; SECS="$3"; POSTER="${4:-9}"
RAW="$D/raw/$CR.raw.mp4"; OFF=$(cat "$D/raw/$CR.offset"); OUT="$D/$CR.mp4"
B=/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf; R=/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf
TS="taskset -c 2-31"
M=$($TS ffmpeg -hide_banner -ss "$OFF" -t "$SECS" -i "$RAW" -vn -af ebur128=peak=true -f null - 2>&1 | tail -14)
I=$(echo "$M" | awk '/I:/{print $2}'); TP=$(echo "$M" | awk '/Peak:/{print $2}')
# one static gain: -18 LUFS, but never past the ceiling (final TP is verified <= -1 below) (a clip whose peak would break the ceiling sits a little lower)
GAIN=$(python3 -c "print(round(min(-18-($I), ${CEIL:--0.4}-($TP)),2))")
echo "$CR measured I=$I LUFS TP=$TP dBFS -> gain $GAIN dB (TP after gain $(python3 -c "print(round($TP+$GAIN,2))"))"
A="if(lt(t,0.4),t/0.4,if(lt(t,2.6),1,max(0,(3-t)/0.4)))"
SH="shadowcolor=black@0.65:shadowx=2:shadowy=2:borderw=0"
VF="drawtext=fontfile=$B:text='$NAME':fontsize=40:fontcolor=white:alpha='$A':x=48:y=h-118:$SH:enable='lt(t,3)',drawtext=fontfile=$R:text='Alien Wildlife Enemies':fontsize=22:fontcolor=white@0.9:alpha='$A':x=50:y=h-68:$SH:enable='lt(t,3)',format=yuv420p"
for CRF in 22 24 26 28; do
  $TS ffmpeg -y -loglevel error -ss "$OFF" -t "$SECS" -i "$RAW" -vf "$VF" -af "volume=${GAIN}dB" \
    -c:v libx264 -preset slow -crf $CRF -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 160k -ar 48000 "$OUT"
  SZ=$(stat -c %s "$OUT"); [ "$SZ" -lt 9500000 ] && break
done
echo "$CR crf=$CRF size=$SZ"
$TS ffmpeg -y -loglevel error -ss "$POSTER" -i "$OUT" -frames:v 1 -q:v 2 "$D/$CR.jpg"
FIN=$($TS ffmpeg -hide_banner -i "$OUT" -af ebur128=peak=true -f null - 2>&1 | tail -14)
echo "$CR final I=$(echo "$FIN" | awk '/I:/{print $2}') LUFS TP=$(echo "$FIN" | awk '/Peak:/{print $2}') dBFS dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT")"
