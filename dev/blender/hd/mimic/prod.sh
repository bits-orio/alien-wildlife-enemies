#!/usr/bin/env bash
# Production renders of the HD Scrap Mimic (option A: every frame, colour at
# 128 px per tile), each job in its own shared GPU slot, then the sheets.
#   dev/blender/hd/mimic/prod.sh <raw_root> [jobs...]
# jobs default: run attack fold dormant death arcs. Each job writes
# <raw_root>/<job>/ and its log; FL-style skip of existing frames is not
# used: a job directory is wiped before it renders.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
mod="$(cd "$here/../../../.." && pwd)"
raw="${1:?raw root}"; shift
jobs=("$@"); [ ${#jobs[@]} -gt 0 ] || jobs=(run attack fold dormant death arcs)
samples="${MIM_SAMPLES:-200}"
mkdir -p "$raw"
pids=()
for j in "${jobs[@]}"; do
  rm -rf "${raw:?}/$j"; mkdir -p "$raw/$j"
  ( taskset -c 2-31 "$mod/dev/hd-slot.sh" gpu blender -b -P "$here/mimic.py" -- "$raw/$j" "$j" "$samples" \
      > "$raw/$j.log" 2>&1; echo "JOB $j exit $?" >> "$raw/$j.log" ) &
  pids+=($!)
done
rc=0
for p in "${pids[@]}"; do wait "$p" || rc=1; done
for j in "${jobs[@]}"; do
  grep -q "Traceback" "$raw/$j.log" && { echo "FAILED $j (see $raw/$j.log)"; rc=1; }
  echo "$j: $(grep -c Saved "$raw/$j.log") frames"
done
exit $rc
