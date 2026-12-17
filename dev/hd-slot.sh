#!/usr/bin/env bash
# hd-slot.sh gpu|client <command...>
# Runs a command while holding one of a few shared slots, so the twelve
# creature agents of the detail round never run more renders or game clients
# at once than the machine can take: 6 GPU (Blender) slots, 3 client slots.
# Fair share: one GPU slot per creature at a time. The creature is
# HD_OWNER, or the hd/<creature>/ folder named in the command; a job with
# neither is not capped. Waits (polling every 15 s) until it may run.
# The exit code is the command's. Hold a client slot for a whole rig
# session, start to stop:
#   dev/hd-slot.sh client bash -c 'dev/rig.sh start mite-hd ...; ...; dev/rig.sh stop mite-hd'
set -u
kind="${1:-}"; shift || true
case "$kind" in gpu) n=6 ;; client) n=3 ;; *) echo "usage: hd-slot.sh gpu|client <command...>" >&2; exit 2 ;; esac
[ $# -gt 0 ] || { echo "no command" >&2; exit 2; }
dir="$(cd "$(dirname "$0")/.." && pwd)/.run/locks"; mkdir -p "$dir"
owner="${HD_OWNER:-}"
if [ -z "$owner" ] && [[ "$*" =~ hd/([a-z0-9-]+)/ ]]; then owner="${BASH_REMATCH[1]}"; fi
while :; do
  ofd=""
  if [ "$kind" = gpu ] && [ -n "$owner" ]; then
    exec {ofd}>"$dir/gpu-owner-$owner.lock"
    if ! flock -n "$ofd"; then exec {ofd}>&-; sleep 15; continue; fi
  fi
  for i in $(seq 1 "$n"); do
    exec {fd}>"$dir/$kind$i.lock"
    if flock -n "$fd"; then
      echo "hd-slot: holding $kind$i${owner:+ for $owner}" >&2
      "$@"; rc=$?
      flock -u "$fd"; exec {fd}>&-
      [ -n "$ofd" ] && { flock -u "$ofd"; exec {ofd}>&-; }
      exit "$rc"
    fi
    exec {fd}>&-
  done
  [ -n "$ofd" ] && { flock -u "$ofd"; exec {ofd}>&-; }
  sleep 15
done
