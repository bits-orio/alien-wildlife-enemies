#!/usr/bin/env bash
# seam-check.sh: AWE stays host-agnostic. Fails (exit 1, violations listed) if
#   * any runtime or data file names a particular host mod ("diggy", any case);
#   * a require reaches outside AWE (only its own modules, util, and the
#     base, core and space-age prototype libraries), or names a missing file;
#   * anything but scripts/host.lua talks to the "awe-host" interface;
#   * creature code requires the dev and filming scenes;
#   * a prototype uses an engine chain trigger (its jumps ignore trigger
#     target masks, so protected walls would be hit: script the hops).
set -uo pipefail
cd "$(dirname "$0")/.."

mapfile -t CODE < <(ls control.lua data.lua data-final-fixes.lua settings.lua 2>/dev/null; find scripts prototypes -name "*.lua" | sort)
mapfile -t PROTOS < <(find prototypes -name "*.lua" | sort)
bad=0
say() { echo "SEAM $*"; bad=1; }

for f in "${CODE[@]}" $(find locale -type f); do
  grep -niH "diggy" "$f" | sed 's/^/SEAM host name: /' && bad=1
done
for f in "${CODE[@]}"; do
  while IFS= read -r mod; do
    case "$mod" in
      util|__base__.*|__core__.*|__space-age__.*|__base__/*|__core__/*|__space-age__/*) continue ;;
    esac
    [ -f "${mod//.//}.lua" ] || say "$f requires $mod (not an AWE module)"
  done < <(grep -oE 'require\(\s*"[^"]+"\s*\)' "$f" | sed -E 's/require\(\s*"([^"]+)"\s*\)/\1/')
done
grep -rln '"awe-host"' scripts | grep -v '^scripts/host.lua$' | sed 's/^/SEAM awe-host outside scripts\/host.lua: /' && bad=1
grep -rlnE 'require\("scripts\.scenes\.' scripts/creatures scripts/crosser*.lua scripts/director scripts/host* scripts/registry.lua scripts/edges.lua 2>/dev/null \
  | sed 's/^/SEAM creature code requires dev scenes: /' && bad=1
for f in "${PROTOS[@]}"; do
  grep -nE 'type *= *"chain"|chain-active-trigger' "$f" | grep -vE '^[0-9]+:\s*--' | sed "s|^|SEAM $f: engine chain trigger (ignores masks): |" && bad=1
done
[ $bad -eq 0 ] && echo "seam clean: ${#CODE[@]} code files, ${#PROTOS[@]} prototype files"
exit $bad
