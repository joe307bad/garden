#!/bin/sh
# This Mac's part in .github/workflows/systems.yml: waits for the newest run's server, signs in there and hands in a result.
# Garden's own data on this Mac isn't touched. usage: sh .garden/systems.sh   (needs `garden` and robot on PATH, and gh)
set -eu
cd "$(dirname "$0")/.."; work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
run=$(gh run list --workflow systems.yml --branch "$(git branch --show-current)" --limit 1 --json databaseId --jq '.[0].databaseId'); [ -n "$run" ] || { echo "systems: there is no run" >&2; exit 1; }
n=0; until gh run download "$run" -n address -D "$work" 2>/dev/null; do n=$((n+1)); [ $n -lt 180 ] || { echo "systems: run $run has no server" >&2; exit 1; }; sleep 10; done
python3 .garden/tests/steps/systems.py join "$work/address.json" "$work/mac"
