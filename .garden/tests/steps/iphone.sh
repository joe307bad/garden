#!/bin/sh
# Makes a simulated iPhone, starts it and prints its id. The first start of a new one is slow and keeps the whole
# computer busy, so tools/test.py starts one once, and names it in GARDEN_PHONE: then this is a copy of it.
# usage: iphone.sh NAME
set -eu
runtime=$(xcrun simctl list runtimes ios | grep '^iOS' | grep -v unavailable | tail -1 | awk '{print $NF}')
if [ -n "${GARDEN_PHONE:-}" ]; then phone=$(xcrun simctl clone "$GARDEN_PHONE" "$1"); else phone=$(xcrun simctl create "$1" "iPhone 17 Pro" "$runtime"); fi
xcrun simctl boot "$phone"; xcrun simctl bootstatus "$phone" -b >/dev/null; echo "$phone"
