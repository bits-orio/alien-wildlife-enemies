#!/usr/bin/env bash
# Production renders of the Glacier Hulk, split over a few GPU slots
# (dev/hd-slot.sh). Resumable: frames already on disk are skipped.
#   bash produce.sh <raw_dir> [samples]
set -u
raw="$1"; spp="${2:-160}"
repo="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$repo"
mkdir -p "$raw/logs"
B=(taskset -c 2-31 blender -b -P dev/blender/hd/glacierhulk/hulk.py -- "$raw")
job() {  # <tag> <anim> <dirs>
  bash dev/hd-slot.sh gpu env HULK_RESUME=1 HULK_PALETTE=A HULK_DIRS="$3" "${B[@]}" "$2" "$spp" > "$raw/logs/$1.log" 2>&1
}
( job run-a run 0,1,2,3,4,5,6,7; job death death 0,1,2,3 ) &
job run-b run 8,9,10,11,12,13,14,15 &
job attack-a attack 0,1,2,3,4,5,6,7 &
job attack-b attack 8,9,10,11,12,13,14,15 &
wait
echo PRODUCE_DONE
