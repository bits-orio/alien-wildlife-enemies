#!/usr/bin/env bash
# clip.sh <rig> <creature> [secs] : one per-creature take on a running rig (clips-v3).
# solo_prep builds the scene, solo_go starts the timeline 6 s later; the raw recording and its
# go offset are kept in clips-v3/raw/. Cutting, caption and gain: clip-post.sh.
set -uo pipefail
cd "$(dirname "$0")"
RIG="$1"; CR="$2"; SECS="${3:-26}"
OUTD=/data/src/mts-promo-media/alien-wildlife-enemies/clips-v3
RAW="$OUTD/raw/$CR.raw.mp4"; LOG="$(./rig.sh log "$RIG")"
./rig.sh lua "$RIG" "remote.call('awe-film','solo_prep','$CR')"
sleep "${SETTLE:-20}"
# Aquilo's heating tower holds one stack of solid fuel: top it up so it lasts the whole take
./rig.sh lua "$RIG" "for _, s in pairs(game.surfaces) do for _, e in pairs(s.find_entities_filtered{name='heating-tower'}) do e.insert{name='solid-fuel',count=50} end end"
./rig.sh lua "$RIG" "remote.call('awe-film','solo_go')"
./rig.sh record "$RIG" $((SECS + 12)) "$RAW" >/dev/null
OFF=$(python3 -I go-locate.py "$RAW")
echo "$OFF" > "$OUTD/raw/$CR.offset"
echo "$CR go at $OFF s"
grep -a "AWE_FILM" "$LOG" | sed 's/^ *//' | tail -6
