#!/bin/sh
# Garden is built with a release of Plasma, github.com/joe307bad/plasma/releases, which package.lock
# pins like any other package. Its scripts (bundle.sh, photograph.sh, testflight.sh, memory.sh) and
# its window timer aren't packages, so this fetches the same release into target/plasma and builds
# target/bin/plasma-window from it. A tag that no longer leads to the pinned commit is refused.
# While a change to Plasma waits for its release, package.lock may pin a commit alone;
# tools/release.sh doesn't release Garden like that.
# usage: sh garden/plasma.sh   (prints the folder; does nothing if it already has that release)
set -eu
repo=${PLASMA_REPO:-https://github.com/joe307bad/plasma.git}
pinned() { awk -v url="url: \"$repo\"" -v key="$1:" 'index($0, url) { f = 1 } f && $1 == key { gsub(/"/, "", $2); print $2; exit } f && /}/ { exit }' package.lock; }
# Between releases it may pin a commit instead, which has no tag.
tag=$(pinned ref) commit=$(pinned commit)
case $tag in
  refs/tags/v*) ;;
  "") tag=$commit; [ "${#commit}" = 40 ] || { echo "plasma.sh: package.lock pins neither a release nor a commit of $repo" >&2; exit 1; } ;;
  *) echo "plasma.sh: package.lock pins $tag, which is no release of $repo" >&2; exit 1 ;;
esac
dir=target/plasma
if [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null || true)" != "$commit" ]; then
  rm -rf "$dir"; mkdir -p target; git init -q "$dir"
  git -C "$dir" fetch -q --depth 1 "$repo" "$tag"
  [ "$(git -C "$dir" rev-parse 'FETCH_HEAD^{commit}')" = "$commit" ] || { echo "plasma.sh: ${tag#refs/tags/} isn't the commit package.lock pins, $commit" >&2; exit 1; }
  git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
fi
if [ "$(uname)" = Darwin ] && [ ! -x target/bin/plasma-window -o "$dir/.git/HEAD" -nt target/bin/plasma-window ]; then
  mkdir -p target/bin; (cd "$dir" && blood pkg fetch >&2 && blood build plasma.window.main -o ../bin/plasma-window >&2)
fi
echo "$dir"
