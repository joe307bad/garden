#!/bin/sh
# Plasma lives in its own repository, github.com/joe307bad/plasma, and Garden depends on it through
# package.lock like any other package. Its scripts (bundle.sh, photograph.sh, testflight.sh,
# memory.sh, refusals/check.sh) and its window timer aren't packages, so this fetches the same
# commit the lock pins into target/plasma and builds target/bin/plasma-window from it.
# usage: sh garden/plasma.sh   (prints the folder; does nothing if it is already at that commit)
set -eu
repo=https://github.com/joe307bad/plasma.git
commit=$(awk -v url="url: \"$repo\"" 'index($0, url) { f = 1 } f && /commit:/ { gsub(/[",]/, "", $2); print $2; exit }' package.lock)
[ -n "$commit" ] || { echo "plasma.sh: package.lock pins no commit of $repo" >&2; exit 1; }
dir=target/plasma
if [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null || true)" != "$commit" ]; then
  rm -rf "$dir"; mkdir -p target; git init -q "$dir"
  git -C "$dir" fetch -q --depth 1 "$repo" "$commit"
  git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
fi
if [ "$(uname)" = Darwin ] && [ ! -x target/bin/plasma-window -o "$dir/.git/HEAD" -nt target/bin/plasma-window ]; then
  mkdir -p target/bin; (cd "$dir" && blood pkg fetch >&2 && blood build plasma.window.main -o ../bin/plasma-window >&2)
fi
echo "$dir"
