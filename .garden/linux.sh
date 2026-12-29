#!/bin/sh
# Builds what the products' tests and benchmarks run into target/linux, for x86-64, in the toolchain's
# image: the same on a Mac and on Linux. usage: sh .garden/linux.sh [vessel|sync|marrow]...
set -eu
cd "$(dirname "$0")/.."
SRC=${SRC:-$PWD}
[ $# -gt 0 ] || set -- vessel sync marrow
all=checks:checks
for p in "$@"; do
  case $p in
    vessel) all="$all vessel.cli:vessel vessel.runc:vessel-runc" ;;
    sync) all="$all sync.service:sync-service sync.load:sync-load" ;;
    marrow) all="$all vessel.cli:vessel marrow.init:marrow-init marrow.net:marrow-net marrow.watch:marrow-watch" ;;
    *) echo "there is no product $p" >&2; exit 2 ;;
  esac
done
mkdir -p target/linux   # here, so it is yours and not root's
docker build -q --platform linux/amd64 -t blood-toolchain toolchain
docker run --rm --platform linux/amd64 -v "$SRC:/src" -v blood-linux-home:/tmp/home -e HOME=/tmp/home blood-toolchain sh -euc '
  git config --global --replace-all safe.directory /src
  blood pkg fetch
  for p in "$@"; do blood build "${p%:*}.main" --target x86_64-unknown-linux-musl -o "target/linux/${p#*:}"; done
  chown -R "$(stat -c %u:%g /src)" target/linux' sh $all
