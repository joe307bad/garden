#!/bin/sh
# Makes a simulated iPhone, starts it and prints its id; `done` puts it away. Starting a new one keeps the whole
# computer busy for a minute, as it draws the widgets of all its apps. So tools/test.py starts a few once, and names
# in GARDEN_PHONES a folder with a file for each: then one of those is lent, and is as new for the next.
# `quiet` ends what no test needs, until it is started again: widgets, news, health, mail and the like.
# usage: iphone.sh NAME | iphone.sh done ID | iphone.sh quiet ID
set -eu
pool="${GARDEN_PHONES:-}"
if [ "$1" = quiet ]; then
  for s in $(xcrun simctl spawn "$2" launchctl list | awk '{print $3}' | grep -E '^com\.apple\.(chronod|healthd|healthappd|email\.maild|newsd|fitcore|fitnesscoachingd|fitnessintelligenced|duetexpertd|amsengagementd|homed|assistantd|mobileassetd|weatherd|siriactionsd|triald|siriinferenced|voicebankingd|wcd|suggestd|proactived)$'); do
    xcrun simctl spawn "$2" launchctl disable "user/foreground/$s"; xcrun simctl spawn "$2" launchctl bootout "user/foreground/$s" || true
  done >/dev/null 2>&1; exit
fi
if [ "$1" = done ]; then
  [ -n "$2" ] || exit 0
  [ -n "$pool" ] && [ -e "$pool/lent/$2" ] || exec xcrun simctl delete "$2"
  for app in $(xcrun simctl listapps "$2" | grep -o 'com\.joebad\.[A-Za-z0-9.-]*' | sort -u); do xcrun simctl terminate "$2" "$app" 2>/dev/null || true; xcrun simctl uninstall "$2" "$app" || true; done
  xcrun simctl terminate "$2" com.apple.mobilesafari 2>/dev/null || true
  xcrun simctl ui "$2" content_size large; xcrun simctl ui "$2" appearance light; xcrun simctl keychain "$2" reset; xcrun simctl privacy "$2" reset all
  xcrun simctl spawn "$2" defaults write com.apple.Accessibility ReduceMotionEnabled -bool false
  xcrun simctl spawn "$2" defaults delete com.apple.launchservices.schemeapproval 2>/dev/null || true
  # What a sign-in left, the pages that Safari was at, and what was copied.
  find "$HOME/Library/Developer/CoreSimulator/Devices/$2/data" -name '*.binarycookies' -delete 2>/dev/null || true
  safari=$(xcrun simctl get_app_container "$2" com.apple.mobilesafari data 2>/dev/null || true)
  case "$safari" in */"$2"/*) for part in Safari WebKit Cookies Caches; do rm -rf "$safari/Library/$part"; done ;; esac
  printf '' | xcrun simctl pbcopy "$2"
  mv "$pool/lent/$2" "$pool/free/$2"; exit
fi
if [ -n "$pool" ]; then
  n=0; while :; do
    for f in "$pool"/free/*; do [ -e "$f" ] && mv "$f" "$pool/lent/" 2>/dev/null && { basename "$f"; exit; }; done
    n=$((n+1)); [ $n -lt 120 ] || { echo "iphone: none came back in time" >&2; exit 1; }; sleep 1
  done
fi
runtime=$(xcrun simctl list runtimes ios | grep '^iOS' | grep -v unavailable | tail -1 | awk '{print $NF}')
phone=$(xcrun simctl create "$1" "iPhone 17 Pro" "$runtime")
xcrun simctl boot "$phone"; xcrun simctl bootstatus "$phone" -b >/dev/null; echo "$phone"
