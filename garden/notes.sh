#!/bin/sh
# Writes what the app's About page shows: this version, the release before it, the day, and what
# changed since. The build scripts put it in the app, so a phone without a network has it too.
# usage: sh garden/notes.sh VERSION FILE
set -eu
version=$1 file=$2
# The newest release that isn't this very commit.
head=$(git rev-parse HEAD); last=
for t in $(git tag -l 'v0.0.*' --sort=-v:refname); do [ "$(git rev-parse "$t^{commit}")" = "$head" ] || { last=$t; break; }; done
mkdir -p "$(dirname "$file")"
{ echo "$version"; echo "${last#v}"; date -u +%Y-%m-%d; git log --no-merges --format='- %s' "${last:+$last..}HEAD" | sed 's/ \[skip ci\]$//'; } > "$file"
