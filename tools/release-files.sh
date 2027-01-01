#!/bin/sh
# What a release has besides the Mac app: `garden` as one file for Linux, the scripts that set a server up, and the sums of
# all of them, in target/release/files. Run by tools/release.sh; alone, it is a rehearsal that publishes nothing.
# usage: tools/release-files.sh v0.0.N [--push]     --push also publishes the server's image, ghcr.io/joe307bad/garden
# Needs Docker. To push, once: gh auth refresh -s write:packages, then
#   gh auth token | docker login ghcr.io -u joe307bad --password-stdin
# `garden` for Windows isn't among them: Blood builds it only on Windows.
set -eu
cd "$(dirname "$0")/.."; tag=${1:?give the version, such as v0.0.10}; out=target/release/files
docker info >/dev/null 2>&1 || { echo "release-files: Docker isn't running" >&2; exit 1; }
# The version is put into the source while it is built, and taken out again however that ends.
kept=$(mktemp); cp garden/app/name.blood "$kept"; trap 'cp "$kept" garden/app/name.blood; rm -f "$kept"' EXIT
sh garden/version.sh "$tag"; sh garden/linux.sh
rm -rf "$out"; mkdir -p "$out"
cp target/linux/garden-x86_64 "$out/garden-linux-x86_64"; cp target/linux/garden-aarch64 "$out/garden-linux-arm64"
if [ "$(uname -sm)" = "Darwin arm64" ]; then blood build garden.cli.main -o "$out/garden-macos-arm64"; fi
cp garden/server/install.sh garden/server/install.ps1 "$out/"
# Each says the version it is released as.
for p in x86_64:amd64 arm64:arm64; do
  said=$(docker run --rm --platform "linux/${p#*:}" -v "$PWD/$out:/f:ro" alpine:3.22 "/f/garden-linux-${p%:*}" version)
  [ "$said" = "${tag#v}" ] || { echo "release-files: garden-linux-${p%:*} says it is $said" >&2; exit 1; }
done
(cd "$out" && shasum -a 256 -- * > SHA256SUMS); cat "$out/SHA256SUMS"
if [ "${2:-}" = --push ]; then
  sh garden/server/image.sh "ghcr.io/joe307bad/garden:${tag#v}" --push
  docker buildx imagetools create -t ghcr.io/joe307bad/garden:latest "ghcr.io/joe307bad/garden:${tag#v}"
fi
