#!/bin/sh
# Releases Garden from your own Mac: the GitHub release with the Mac app, and both apps to TestFlight.
# Nothing else releases it: GitHub's own Macs are too seldom free. Run Garden's Robot tests first: robot .garden/tests. The
# version is the last release's plus one. If an upload failed, run it again for that one: it keeps the version.
# usage: ASC_ISSUER_ID=... APPLE_TEAM_ID=... release.sh AuthKey_ID.p8 [phone] [mac]
# Needs Apple silicon, macOS 26, Xcode 26 or newer with iOS, and `gh`, logged in.
set -eu
stop() { echo "release: $1" >&2; exit 1; }
[ $# -ge 1 ] || { sed -n 's/^# usage: /usage: /p' "$0" >&2; exit 2; }
[ -f "$1" ] || stop "there is no key at $1"
ASC_KEY_FILE=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); shift; kinds=${*:-phone mac}
for k in $kinds; do case $k in phone|mac) ;; *) stop "it is phone or mac, not $k" ;; esac; done
ASC_KEY_ID=${ASC_KEY_ID:-$(basename "$ASC_KEY_FILE" .p8 | sed 's/^AuthKey_//')}
: "${ASC_ISSUER_ID:?is on the page of App Store Connect that lists the keys}" "${APPLE_TEAM_ID:?is on the membership page of developer.apple.com}"
export ASC_KEY_FILE ASC_KEY_ID ASC_ISSUER_ID APPLE_TEAM_ID
cd "$(dirname "$0")/.."

# Everything that can be missing, before the long part.
[ "$(uname -sm)" = "Darwin arm64" ] || stop "this needs a Mac with Apple silicon"
xcodebuild -version 2>/dev/null | grep -Eq '^Xcode (2[6-9]|[3-9][0-9])' || stop "this needs Xcode 26 or newer, chosen with: sudo xcode-select -s /Applications/Xcode.app"
xcrun --sdk iphoneos --show-sdk-version >/dev/null 2>&1 || stop "Xcode has no iOS yet: xcodebuild -downloadPlatform iOS"
gh auth status >/dev/null 2>&1 || stop "log in to GitHub first: brew install gh && gh auth login"
[ -z "$(git status --porcelain)" ] || stop "there are changes that aren't committed"
git fetch -q --tags origin main; [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || stop "this isn't the newest main: git switch main && git pull"

grep -A3 'url: "https://github.com/joe307bad/plasma.git"' package.lock | grep -q 'ref: "refs/tags/v' || stop "package.lock pins Plasma at a commit: release Plasma, then put its tag in the package.blood of garden/app, mac and phone"

last=$(git tag -l 'v0.0.*' --sort=-v:refname | head -1); number=${last#v0.0.}
if [ -z "$last" ] || [ "$(git rev-parse "$last^{commit}")" != "$(git rev-parse HEAD)" ]; then number=$((${number:-0} + 1)); fi
export APP_VERSION="0.0.$number"; tag="v$APP_VERSION"; . garden/names.sh; echo "== $APP_NAME $APP_VERSION"

# The pinned compiler, from where CI has it too.
v=$(sed -n 's/^v=\([0-9.]*\);.*/\1/p' .github/blood.sh) sum=$(sed -n 's/^echo "\([0-9a-f]*\)  .*/\1/p' .github/blood.sh) tools="$HOME/.cache/garden-release/blood-$(sed -n 's/^v=\([0-9.]*\);.*/\1/p' .github/blood.sh)"
if ! [ -x "$tools/blood" ]; then
  mkdir -p "$tools"; curl -fsSL -o "$tools.tar.gz" "https://github.com/anomalyco/blood/releases/download/v$v/blood-$v-macos-arm64.tar.gz"
  echo "$sum  $tools.tar.gz" | shasum -a 256 -c - >/dev/null || stop "the download of Blood is damaged"
  tar -xzf "$tools.tar.gz" -C "$tools"
fi
export PATH="$tools:$PATH"

echo "== building"; out=target/release; mkdir -p "$out/phone" "$out/mac"; blood pkg fetch; sh garden/plasma.sh >/dev/null
blood build garden.icon.main -o "$out/icon" && "$out/icon" "$out/icon.png"
blood build garden.mac.main -o "$out/garden-mac"
blood build garden.cli.main -o "$out/garden"
sh garden/notes.sh "$APP_VERSION" target/release.txt; authorities || stop "macOS lists no certificate authorities"
sh target/plasma/phone/bundle.sh garden.phone garden_main "$APP_NAME" "$APP_ID" "$APP_VERSION" "$number" device "$out/phone" "$out/icon.png" $PHONE_FILES
sh target/plasma/mac/bundle.sh "$out/garden-mac" "$APP_NAME" "$APP_ID" "$APP_VERSION" "$number" .garden "$out/mac" "$out/icon.png" $APP_FILES

failed=
if ! gh release view "$tag" >/dev/null 2>&1; then
  echo "== the release on GitHub"; notes="$out/notes.md" zip="$out/$APP_NAME-$APP_VERSION-mac.zip"
  { echo "## What's new"; echo; sed 1,3d target/release.txt; } > "$notes"
  # TestFlight updates its own app; the one on GitHub updates itself.
  rm -rf "$out/download"; mkdir -p "$out/download"; ditto "$out/mac/$APP_NAME.app" "$out/download/$APP_NAME.app"; sh garden/mac/updater.sh "$out/download/$APP_NAME.app" "$out/garden"
  sh target/plasma/mac/release.sh "$out/download/$APP_NAME.app" "$APP_ID" "$zip" "$notes"
  # `garden` alone for a Mac, which says its version. GitHub adds Linux, Windows, the image and the scripts: release.yml.
  sh garden/version.sh "$tag"; blood build garden.cli.main -o "$out/garden-macos-arm64"; git checkout -q garden/app/name.blood
  gh release create "$tag" "$zip" "$out/garden-macos-arm64" --target "$(git rev-parse HEAD)" --title "$APP_NAME $APP_VERSION" --notes-file "$notes" || failed=" release"
fi
for kind in $kinds; do echo "== TestFlight: $kind"; sh target/plasma/tools/testflight.sh "$out/$kind/$APP_NAME.app" "$APP_ID" || failed="$failed $kind"; done
[ -z "$failed" ] || stop "failed:$failed"
echo "== released $tag; TestFlight shows it once Apple has looked at it, usually within minutes"
