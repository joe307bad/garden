#!/bin/sh
# Photographs Garden for iPhone in a simulated iPhone, and checks the layout of every screen, with
# Plasma's photograph.sh. usage: sh garden/photograph.sh APP IDENTIFIER OUT_DIR
set -eu
app=$1 id=$2 out=$3; sh garden/plasma.sh >/dev/null
if [ -n "${AUDIT_ONLY:-}" ]; then exec sh target/plasma/phone/photograph.sh "$app" "$id" "$out"; fi
exec sh target/plasma/phone/photograph.sh "$app" "$id" "$out" \
  garden-phone-tickets= garden-phone-ticket=tickets/first-version garden-phone-places=tests \
  garden-phone-release=releases/vessel garden-phone-app=vessel garden-phone-scenario=vessel/isolate \
  garden-phone-case=vessel/isolate/mount garden-phone-light=releases/sync
