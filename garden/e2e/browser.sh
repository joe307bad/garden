#!/bin/sh
# Stands in for a person with a browser: signs in on Keycloak's own pages and allows the device.
# usage: browser.sh ADDRESS USER PASSWORD   (ADDRESS is what `garden login` shows; needs curl)
set -eu
jar=$(mktemp); page=$(mktemp); trap 'rm -f "$jar" "$page"' EXIT
get() { curl -fsSL -b "$jar" -c "$jar" -o "$page" "$@"; }
action() { sed -n 's/.*action="\([^"]*\)".*/\1/p' "$page" | head -1 | sed 's/&amp;/\&/g'; }
get "$1"; at=$(action); [ -n "$at" ] || { echo "no page to sign in on" >&2; exit 1; }
get --data-urlencode "username=$2" --data-urlencode "password=$3" "$at"
if grep -q 'name="password"' "$page"; then echo "wrong name or password" >&2; exit 1; fi
if grep -q 'name="accept"' "$page"; then
  at=$(action); case $at in http*) ;; *) at=$(echo "$1" | sed 's|\(https*://[^/]*\).*|\1|')$at ;; esac
  code=$(sed -n 's/.*name="code" value="\([^"]*\)".*/\1/p' "$page" | head -1); get --data-urlencode "code=$code" --data "accept=Yes" "$at"
fi
grep -qi 'success' "$page" || { sed 's/<[^>]*>//g' "$page" | grep -v '^ *$' | head -20 >&2; exit 1; }
