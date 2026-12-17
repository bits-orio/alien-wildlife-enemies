#!/usr/bin/env bash
# stills.sh <rig> <outdir> <region> <daytime> [settle]: the calm still (all three
# creatures of the family) and the mad close-up of one planet, via awe-film.
set -uo pipefail
cd "$(dirname "$0")"
RIG="$1"; OUT="$2"; R="$3"; DAY="$4"; SETTLE="${5:-20}"
SO="$(cd .. && pwd)/.run/rig-$RIG/userdata/script-output"
lua() { ./rig.sh lua "$RIG" "$1" >/dev/null; }
lua "remote.call('awe-film','prep','$R',$DAY,1.75)"; sleep "$SETTLE"
lua "remote.call('awe-film','still','calm',$DAY,1.75,'x')"; sleep "${CALM_WAIT:-7}"
rm -f "$SO/still-$R-calm.png"
lua "remote.call('awe-film','shoot',$DAY,1.75,'still-$R-calm.png',1,3.5,1920,1080)"; sleep 4
cp "$SO/still-$R-calm.png" "$OUT/still-$R-calm.png"
lua "remote.call('awe-film','still','mad',$DAY,2,'x')"; sleep 3
rm -f "$SO/still-$R-mad.png"
lua "remote.call('awe-film','shoot',$DAY,2.0,'still-$R-mad.png',0.5,5.5,1920,1080)"; sleep 4
cp "$SO/still-$R-mad.png" "$OUT/still-$R-mad.png"
ls -la "$OUT"/still-$R-*.png
