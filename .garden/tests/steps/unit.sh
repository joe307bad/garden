#!/bin/sh
# Every part's unit tests are linked and pass, and none is left out because it can't be built here.
set -u
cd "$(dirname "$0")/../../.."
bad=0
for part in garden/*/; do
  part=${part%/}
  [ -f "$part/package.blood" ] || continue
  grep -q '^test "' "$part"/*.blood || { echo "$part: has none"; continue; }
  said=$(blood test "$part" 2>&1); line=$(printf '%s\n' "$said" | grep 'picked=' | tail -1)
  case "$line" in
    "ok "*" failed=0 "*" refused=0"*) echo "$part: $(echo "$line" | sed 's/.*passed=\([0-9]*\).*/\1/') unit tests pass" ;;
    *) bad=1; echo "$part: NOT ok: $line"; printf '%s\n' "$said" | grep '^refused\|^  fail\|^error' | cut -c1-200 ;;
  esac
done
[ $bad = 0 ] && echo "unit: ok"
exit $bad
