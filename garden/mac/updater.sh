#!/bin/sh
# Puts `garden` inside a bundled Mac app, as the updater that the app opens each time it opens:
# see garden/cli/update.blood. For the app that people download; TestFlight wants no updater.
# usage: updater.sh APP GARDEN     (run after Plasma's bundle.sh, which leaves its entitlements beside APP)
set -eu
app=$1 program=$2; name=$(basename "$app" .app)
said() { plutil -extract "$1" raw "$app/Contents/Info.plist"; }
in="$app/Contents/Helpers/$name Updater.app/Contents"; mkdir -p "$in/MacOS"; cp "$program" "$in/MacOS/garden"
cat > "$in/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>$name Updater</string><key>CFBundleExecutable</key><string>garden</string>
<key>CFBundleIdentifier</key><string>$(said CFBundleIdentifier).updater</string><key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$(said CFBundleShortVersionString)</string><key>CFBundleVersion</key><string>$(said CFBundleVersion)</string>
<key>LSMinimumSystemVersion</key><string>$(said LSMinimumSystemVersion)</string><key>LSUIElement</key><true/>
</dict></plist>
P
rights=$(mktemp); trap 'rm -f "$rights"' EXIT; codesign -d --entitlements - --xml "$app" > "$rights" 2>/dev/null; plutil -lint "$rights" >/dev/null
codesign -s - --force --options runtime "$app/Contents/Helpers/$name Updater.app"
codesign -s - --force --options runtime --entitlements "$rights" --generate-entitlement-der "$app"
codesign --verify --strict --deep "$app"; echo "$app"
