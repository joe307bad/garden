#!/bin/sh
# What to look at when Garden shows no window: is it the app, or the program that watches for one?
mkdir -p shots; echo "== the watcher, on TextEdit"; plasma-window TextEdit open -a TextEdit; pkill -x TextEdit
echo "== Garden's own output"
target/Garden.app/Contents/MacOS/Garden > shots/garden.log 2>&1 & pid=$!
sleep 4; screencapture -x shots/garden-direct.png
if kill -0 $pid 2>/dev/null; then echo "still running"; sample $pid 1 2>/dev/null | head -60; kill $pid; else wait $pid; echo "exited $?"; fi
head -60 shots/garden.log; sleep 3
for f in "$HOME"/Library/Logs/DiagnosticReports/Garden*; do [ -f "$f" ] && cp "$f" shots/ && head -c 9000 "$f"; done
