#!/bin/sh
# Makes the server's Docker image from target/linux/garden-*, which garden/linux.sh builds.
# usage: garden/server/image.sh TAG            for this machine's own processor
#        garden/server/image.sh TAG --push     for both kinds, straight to the registry in TAG
set -eu
cd "$(dirname "$0")/../.."; tag=$1; work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir "$work/data"; cp garden/server/Dockerfile "$work/"
for p in x86_64:amd64 aarch64:arm64; do [ ! -f "target/linux/garden-${p%:*}" ] || cp "target/linux/garden-${p%:*}" "$work/garden-${p#*:}"; done
chmod 755 "$work"/garden-*
if [ "${2:-}" = --push ]; then docker buildx build --platform linux/amd64,linux/arm64 --push -t "$tag" "$work"
else docker build -q -t "$tag" "$work"; fi
