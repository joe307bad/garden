#!/bin/sh
# Builds Garden for the Mac and for a simulated iPhone, as target/Garden.app and target/phone/Garden.app,
# and a copy of the Mac app for tests in target/open,
# or with `device` only for a real iPhone. usage: apps.sh [device]
set -eu
# Built already, by tools/test.py, which runs the tests side by side.
[ -z "${GARDEN_BUILT:-}" ] || [ "${1:-}" = device ] || exit 0
cd "$(dirname "$0")/../../.."; . garden/names.sh; mkdir -p target/bin target/phone
blood pkg fetch; sh garden/plasma.sh >/dev/null
blood build garden.icon.main -o target/icon && target/icon target/icon.png
sh garden/notes.sh "$APP_VERSION" target/release.txt; authorities
phone() { sh target/plasma/phone/bundle.sh garden.phone garden_main "$APP_NAME" "$APP_ID" "$APP_VERSION" 1 "$1" "$2" target/icon.png $PHONE_FILES; }
if [ "${1:-}" = device ]; then phone device target/device; exit; fi
blood build garden.mac.main -o target/garden-mac
sh target/plasma/mac/bundle.sh target/garden-mac "$APP_NAME" "$APP_ID" "$APP_VERSION" 1 .garden target target/icon.png $APP_FILES
phone sim target/phone
# The app as people get it is sealed: it may only use ~/.garden, and nothing can look inside it. The tests
# look at a copy without the seal, so its windows are seen with the lid closed too. It has a name of its
# own to macOS, so a Garden that somebody has open is left alone.
rm -rf target/open; mkdir -p target/open; cp -R "target/$APP_NAME.app" target/open/
plutil -replace CFBundleIdentifier -string "$APP_ID.test" "target/open/$APP_NAME.app/Contents/Info.plist"
codesign -s - --force --deep "target/open/$APP_NAME.app"
# What clicks in that copy.
xcrun --sdk macosx clang -fobjc-arc -dynamiclib -framework AppKit .garden/tests/steps/click.m -o target/click.dylib
# What looks how much of its stack the iPhone app uses.
xcrun --sdk iphonesimulator clang -target "$(uname -m)-apple-ios17.0-simulator" -fobjc-arc -dynamiclib -framework UIKit -framework Foundation .garden/tests/steps/stack.m -o target/stack.dylib
