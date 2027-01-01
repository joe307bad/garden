#!/bin/sh
# Garden syncs with Sync, a package of github.com/joe307bad/blood that package.lock pins like any other. The programs around
# it aren't packages: the service the tests start, `checks`, which judges benchmarks, and Marrow, for the older hub. This
# fetches the very commit that package.lock pins into target/blood and builds them from there.
# usage: sh garden/parts.sh PART...            for this machine, into target/bin
#        sh garden/parts.sh --linux PART...    static, for Linux on x86-64, where hub.sh and hub.toml look for them
# PART is sync-service, checks, marrow, marrow-init, marrow-net or marrow-machine.
set -eu
cd "$(dirname "$0")/.."
repo=${PARTS_REPO:-https://github.com/joe307bad/blood.git}
commit=$(awk -v url='url: "https://github.com/joe307bad/blood.git"' 'index($0, url) { f = 1 } f && $1 == "commit:" { gsub(/"/, "", $2); print $2; exit }' package.lock)
[ "${#commit}" = 40 ] || { echo "parts: package.lock pins no commit of $repo" >&2; exit 1; }
linux=; [ "${1:-}" != --linux ] || { linux=yes; shift; }
[ $# -gt 0 ] || { sed -n 's/^# usage: /usage: /p' "$0" >&2; exit 2; }
dir=target/blood
if [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null || true)" != "$commit" ]; then
  rm -rf "$dir"; mkdir -p target; git init -q "$dir"
  git -C "$dir" fetch -q --depth 1 "$repo" "$commit"
  git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
fi
mkdir -p target/bin; root=$PWD; cd "$dir"; blood pkg fetch >&2
for p in "$@"; do
  case $p in
    sync-service) entry=sync.server.main ;;
    checks) entry=checks.main ;;
    marrow) entry=marrow.cli.main ;;
    marrow-init|marrow-net|marrow-machine) entry=marrow.${p#marrow-}.main ;;
    *) echo "parts: there is no $p" >&2; exit 2 ;;
  esac
  if [ -z "$linux" ]; then blood build "$entry" -o "$root/target/bin/$p" >&2
  else case $p in marrow) to=bin/marrow ;; *) to=$p ;; esac; blood build "$entry" --target x86_64-unknown-linux-musl -o "$root/target/$to" >&2; fi
done
