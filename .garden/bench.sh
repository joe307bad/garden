#!/bin/sh
# Measures a product against its rivals: the [[benchmark]]s and [[guardrail]]s of its garden.toml. Ends
# well only if every limit clearly holds. The record is written to target/records/PRODUCT.json.
# usage: sh .garden/bench.sh vessel|sync|marrow|garden [--only BENCHMARK] [--samples N]
# The first three need Docker and target/linux (sh .garden/linux.sh). `garden` measures the Mac app,
# which takes over the screen: windows of it and of Apple's apps open and close in front of yours.
# Not so with `--only "pages on a Mac"` and the others that begin with `pages on`.
set -eu
product=$1; shift
cd "$(dirname "$0")/.."
mkdir -p target/records
now=$(git rev-parse --short HEAD) record=target/records/$product.json
quoted=; for a in "$@"; do quoted="$quoted '$(printf %s "$a" | sed "s/'/'\\\\''/g")'"; done

if [ "$product" = garden ]; then
  # Every round kills these to start them fresh, so nobody may be using them. The pages are clicked through in
  # a copy of its own, behind everything else.
  case " $* " in *" --only pages on "*) ;; *)
    for a in Garden TextEdit Calculator 'Activity Monitor'; do
      ! pgrep -xq "$a" || { echo "quit $a first: measuring kills it and opens it again, many times" >&2; exit 1; }
    done ;;
  esac
  [ -d target/Garden.app ] || sh .garden/tests/steps/apps.sh
  mkdir -p target/bin; blood build checks.main -o target/bin/checks
  PATH="$PWD/target/plasma/target:$PWD/target:$PATH"; export PATH
  exec target/bin/checks .garden/garden.toml "$@" --candidate "$now" --json "$record"
fi

place=.garden/$product/place.sh
trap 'sh $place close' EXIT
out=$(sh $place open); echo "$out"
case $out in *": skipped"*) exit 1 ;; esac
[ "$product" != marrow ] || sh $place rival
code=0; sh $place run "checks .garden/$product/garden.toml$quoted --candidate $now --json $record" || code=$?
sh $place run "chmod a+rw $record"
exit $code
