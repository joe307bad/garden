#!/bin/sh
# Builds Garden's command line for Linux, for both kinds of processor, in the toolchain's image, the same on a Mac and on
# Linux: target/linux/garden-x86_64 and garden-aarch64. They are static, so they run on every Linux.
# What it fetches stays in a volume that all checkouts share, so they take turns: builds at once stop each other.
# usage: garden/linux.sh [x86_64] [aarch64]
set -eu
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || set -- x86_64 aarch64
root="$PWD/target/musl"; mkdir -p target/linux
for a in "$@"; do
  case $a in x86_64) p=amd64 ;; aarch64) p=arm64 ;; *) echo "linux: it is x86_64 or aarch64, not $a" >&2; exit 2 ;; esac
  # musl's and GCC's own files for that processor come from Alpine, once.
  lib="$root/usr/lib/$a-linux-musl"; [ -f "$lib/libc.a" ] && continue
  mkdir -p "$lib"
  docker run --rm --platform "linux/$p" alpine:3.22 sh -c 'apk add -q --no-progress gcc musl-dev >&2 && mkdir /l && cp /usr/lib/*.o /usr/lib/lib*.a /usr/lib/gcc/*/*/*.o /usr/lib/gcc/*/*/lib*.a /l/ && tar -C /l -cf - .' | tar -xf - -C "$lib"
done
docker build -q --platform linux/amd64 -t blood-toolchain toolchain >/dev/null
# Git is set up from another folder: in a worktree, /src names a folder of git that this container doesn't have.
docker run --rm --platform linux/amd64 -v "$PWD:/src" -v garden-linux-home:/tmp/home -e HOME=/tmp/home -e BLOOD_MUSL_SYSROOT=/src/target/musl blood-toolchain sh -euc '
  exec 9>/tmp/home/.turn; flock 9
  (cd / && git config --global --replace-all safe.directory /src)
  blood pkg fetch
  for a in "$@"; do blood build garden.cli.main --target "$a-unknown-linux-musl" -o "target/linux/garden-$a"; done
  chown -R "$(stat -c %u:%g /src)" target/linux' sh "$@"
