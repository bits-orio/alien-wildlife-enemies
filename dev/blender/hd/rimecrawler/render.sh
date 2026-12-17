#!/usr/bin/env bash
# render.sh <out_dir> <job> [samples] [extra]: run crawler_hd.py in Blender
# under a shared GPU slot, pinned off the first two cores.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
mod="$(cd "$here/../../../.." && pwd)"
exec bash "$mod/dev/hd-slot.sh" gpu taskset -c 2-31 blender -b --factory-startup -P "$here/crawler_hd.py" -- "$@"
