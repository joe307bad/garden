#!/bin/sh
# Puts Garden for Linux where the site's image takes it from, target/site-garden: its `garden posts` serves what people post.
# usage: sh site/garden.sh [GARDEN]     (GARDEN is one that is built already, for the same processor)
set -eu
garden=${1:+$(cd "$(dirname "$1")" && pwd)/$(basename "$1")}
cd "$(dirname "$0")/.."; mkdir -p target
[ -n "$garden" ] || { sh garden/linux.sh x86_64; garden=target/linux/garden-x86_64; }
grep -qa "garden posts client" "$garden" || { echo "site: $garden is from before results needed a sign-in" >&2; exit 1; }
cp "$garden" target/site-garden
