#!/bin/sh
# Measures Garden's Mac app against apps Apple ships: the [[benchmark]]s and [[guardrail]]s of garden.toml. Ends
# well only if every limit clearly holds. The record is written to target/records/garden.json.
# usage: sh .garden/bench.sh garden [--only BENCHMARK] [--samples N]
# It takes over the screen: windows of Garden and of Apple's apps open and close in front of yours.
# Not so with `--only "pages on a Mac"` and the others that begin with `pages on`.
set -eu
[ "${1:-}" != garden ] || shift
cd "$(dirname "$0")/.."
mkdir -p target/records
now=$(git rev-parse --short HEAD) record=target/records/garden.json

# Every round kills these to start them fresh, so nobody may be using them. The pages are clicked through in
# a copy of its own, behind everything else.
case " $* " in *" --only pages on "*) ;; *)
  for a in Garden TextEdit Calculator 'Activity Monitor'; do
    ! pgrep -xq "$a" || { echo "quit $a first: measuring kills it and opens it again, many times" >&2; exit 1; }
  done ;;
esac
[ -d target/Garden.app ] || sh .garden/tests/steps/apps.sh
[ -x target/bin/checks ] || sh garden/parts.sh checks
PATH="$PWD/target/plasma/target:$PWD/target:$PATH"; export PATH
exec target/bin/checks .garden/garden.toml "$@" --candidate "$now" --json "$record"
