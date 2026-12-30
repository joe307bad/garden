#!/bin/sh
# Puts a release's version into the program before it is built, in a checkout that is thrown away: `garden version` says it,
# and `garden update` compares with it. usage: garden/version.sh v0.0.8
set -eu
cd "$(dirname "$0")/.."; v=${1#v}
case $v in *[!0-9.]*|'') echo "version: $1 isn't one" >&2; exit 2 ;; esac
sed "s/^pub const VERSION: str = \".*\"\$/pub const VERSION: str = \"$v\"/" garden/app/name.blood > garden/app/name.new && mv garden/app/name.new garden/app/name.blood
grep -q "\"$v\"" garden/app/name.blood
