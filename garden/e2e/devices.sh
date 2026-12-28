#!/bin/sh
# The real apps in a team: links open them, nothing is joined unasked, and news arrives by itself.
# A Mac and a simulated iPhone against a real Sync and Postgres, all on this Mac.
# usage: devices.sh MAC_APP IPHONE_APP IDENTIFIER OUT_DIR   (needs garden and sync-service on PATH, and brew)
set -eu
id=$3; mkdir -p "$4"; out=$(cd "$4" && pwd)
# `open` takes a path without a / at the start for the name of an app.
mac=$(cd "$1" && pwd) app=$(cd "$2" && pwd); root=$(cd "$(dirname "$0")/../.." && pwd)
name=$(basename "$mac" .app) work=$(mktemp -d) phone= service= macdb="$HOME/.garden/devices-test.db"; umask 077
pg=$(brew --prefix postgresql@17 2>/dev/null)/bin; [ -x "$pg/initdb" ] || { brew install -q postgresql@17 >/dev/null 2>&1; pg=$(brew --prefix postgresql@17)/bin; }
stop() { pkill -x "$name" || true; [ -z "$phone" ] || xcrun simctl delete "$phone"; [ -z "$service" ] || kill "$service" $other $keycloak; "$pg/pg_ctl" -D "$work/pg" -m immediate stop; rm -rf "$work" "$macdb"*; }
trap 'stop >/dev/null 2>&1' EXIT; other= keycloak=
fail() { echo "FAILED: $1"; tail -5 "$work/sync.log" "$work/other.log" "$out"/team-*.log 2>/dev/null; exit 1; }
wait_for() { n=0; until [ "$(sqlite3 -cmd '.timeout 3000' "$2" "$3" 2>/dev/null)" = "$4" ]; do n=$((n+1)); [ $n -lt "$5" ] || fail "$1: $(sqlite3 "$2" "$3" 2>&1) $(sqlite3 "$2" "${state:-select 1}" 2>&1)"; sleep 1; done; echo "$1: ok"; }

openssl rand -hex 24 > "$work/password"; "$pg/initdb" -D "$work/pg" -U postgres -A scram-sha-256 --pwfile "$work/password" >/dev/null
"$pg/pg_ctl" -w -D "$work/pg" -l "$work/pg.log" -o "-p 55432 -c wal_level=logical -c listen_addresses=127.0.0.1 -k $work" start >/dev/null
PGPASSWORD=$(cat "$work/password") "$pg/psql" -q -h 127.0.0.1 -p 55432 -U postgres -v ON_ERROR_STOP=1 < "$root/garden/hub/schema.sql"
export SYNC_DATABASE="postgres://postgres:$(cat "$work/password")@127.0.0.1:55432/postgres" SYNC_KEY=$(openssl rand -hex 32) SYNC_AUDIENCE=garden SYNC_HOST=127.0.0.1 SYNC_PORT=18437 SYNC_RULES="$root/garden/hub/rules.yaml"
sync-service > "$work/sync.log" 2>&1 & service=$!
n=0; until grep -q 'listening' "$work/sync.log"; do n=$((n+1)); [ $n -lt 20 ] || fail "Sync didn't start"; sleep 1; done
# The same hub at another address, as after a move.
SYNC_PORT=18439 SYNC_LOGIN=http://127.0.0.1:18449/realms/garden SYNC_LOGIN_CLIENT=garden SYNC_LOGIN_OWN=team sync-service > "$work/other.log" 2>&1 & other=$!
n=0; until grep -q 'listening' "$work/other.log"; do n=$((n+1)); [ $n -lt 20 ] || fail "the second Sync didn't start"; sleep 1; done
key() { sync-service token "$1" 1 team=home; }
desk() { ( cd "$work/shop"; GARDEN_INSTANCE=desk GARDEN_DB="$work/desk.db" garden "$@" ); }
mkdir -p "$work/shop" "$HOME/.garden"
# `add ID`: an application called ID, added elsewhere as an agent adds one, and sent to the hub.
add() {
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
    echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    echo "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"save_app\",\"arguments\":{\"id\":\"$1\",\"name\":\"$1\"}}}"
  } | desk mcp >/dev/null 2>&1
}
desk join "http://127.0.0.1:18437/#$(key desk)"; desk status >/dev/null

# Types TEXT in the Mac app's field and presses the button called TITLE.
type_and_press() { osascript - "$name" "$1" "$2" <<'T' || fail "\"$1\" can't be typed in the Mac app"
on run argv
  tell application "System Events" to tell process (item 1 of argv)
    set frontmost to true
    set theBox to missing value
    set theButton to missing value
    set everything to entire contents of window 1
    repeat with i from 1 to count of everything
      set e to item i of everything
      if role of e is "AXTextField" then set theBox to e
      if role of e is "AXButton" then if title of e is (item 3 of argv) then set theButton to e
    end repeat
    set value of theBox to (item 2 of argv)
    click theButton
  end tell
end run
T
}

# People sign in with a real Keycloak, set up as on the hub.
kc=26.7.5; mkdir "$work/kc"; curl -fsSL -o "$work/kc/kc.tar.gz" "https://github.com/keycloak/keycloak/releases/download/$kc/keycloak-$kc.tar.gz"
echo "b68fda2bccc3db641008cfefeeab5fdbe78221a0  $work/kc/kc.tar.gz" | shasum -c - >/dev/null || fail "Keycloak's download is damaged"
tar xzf "$work/kc/kc.tar.gz" -C "$work/kc"; mkdir -p "$work/kc/keycloak-$kc/data/import"; cp "$root/garden/hub/realm.json" "$work/kc/keycloak-$kc/data/import/garden-realm.json"
JAVA_HOME=${JAVA_HOME_21_arm64:-${JAVA_HOME:-}} "$work/kc/keycloak-$kc/bin/kc.sh" start-dev --import-realm --http-host 127.0.0.1 --http-port 18449 --hostname http://127.0.0.1:18449 > "$work/keycloak.log" 2>&1 & keycloak=$!
# Signs in on the page that the app with database $1 has opened.
allow() {
  wait_for "$2 opens a page to sign in" "$1" "select count(*) from login where id = 2" 1 30
  sh "$root/garden/e2e/browser.sh" "$(sqlite3 -cmd '.timeout 3000' "$1" 'select page from login where id = 2')" dev dev || fail "the page doesn't take the login"
}
state="select 'team', id, trouble, synced from team union all select 'login', id, until - unixepoch(), '' from login"
signed_in="select count(*) from team join login using (id) where id = 1 and trouble = '' and synced <> ''"

# --- the Mac app
offer='select count(*) from team where id = 2' joined='select count(*) from team where id = 1'
open -n --env "GARDEN_DB=$macdb" "$mac"; sleep 4; open -a "$mac" "garden://join?http://127.0.0.1:18437&$(key mac)"
wait_for "a link opens the Mac app and is offered" "$macdb" "$offer" 1 20; sleep 2; screencapture -x "$out/garden-mac-join.png"
wait_for "the Mac joined nothing unasked" "$macdb" "$joined" 0 2; pkill -x "$name"; sleep 1
GARDEN_DB=$macdb garden join "http://127.0.0.1:18437/#$(key mac)"; open -n --env "GARDEN_DB=$macdb" "$mac" --args --show team; sleep 3
add for-the-mac
wait_for "an application added elsewhere reaches the open Mac app" "$macdb" "select count(*) from apps where id = 'for-the-mac'" 1 40
screencapture -x "$out/garden-mac-team.png"
type_and_press 127.0.0.1:18439 "Use This Hub"
moved="select count(*) from team where id = 1 and url = 'http://127.0.0.1:18439' and trouble = '' and synced <> ''"
wait_for "the Mac app uses the hub whose address was typed" "$macdb" "$moved" 1 30; sleep 1; screencapture -x "$out/garden-mac-moved.png"; pkill -x "$name"

# Signing in, on a device that is in no team yet.
n=0; until curl -fs -o /dev/null http://127.0.0.1:18449/realms/garden; do n=$((n+1)); [ $n -lt 120 ] || { tail -20 "$work/keycloak.log"; fail "Keycloak didn't start"; }; sleep 1; done
logindb="$macdb-login.db"; sleep 1; open -n --env "GARDEN_DB=$logindb" "$mac" --args --show team; sleep 3; type_and_press 127.0.0.1:18439 "Sign In"
allow "$logindb" "the Mac app"; wait_for "somebody signed in on the Mac" "$logindb" "$signed_in" 1 40
wait_for "what their team has is on the Mac" "$logindb" "select count(*) from apps where id = 'for-the-mac'" 1 10
sleep 2; osascript -e "tell application \"$name\" to activate" || true; sleep 1; screencapture -x "$out/garden-mac-signed-in.png"; pkill -x "$name"

# --- the iPhone app
runtime=$(xcrun simctl list runtimes ios | awk '/^iOS (2[6-9]|[3-9][0-9])/ && !/unavailable/{id=$NF} END{print id}')
phone=$(xcrun simctl create Team "iPhone 17 Pro" "$runtime"); xcrun simctl boot "$phone"; xcrun simctl bootstatus "$phone" -b >/dev/null; xcrun simctl install "$phone" "$app"
launch() { for _ in 1 2 3 4 5 6; do xcrun simctl launch --stderr="$out/team-phone.log" "$phone" "$id" "$@" && return 0; sleep 5; done; fail "the iPhone app doesn't start"; }
# iOS asks whether to open a link in the app; this simulator is told yes beforehand.
xcrun simctl spawn "$phone" defaults write com.apple.launchservices.schemeapproval "com.apple.CoreSimulator.CoreSimulatorBridge-->${id##*.}" -string "$id"
launch; sleep 4; phonedb="$(xcrun simctl get_app_container "$phone" "$id" data)/Library/Application Support/garden.db"
xcrun simctl openurl "$phone" "garden://join?http://127.0.0.1:18437&$(key phone)"; sleep 4; xcrun simctl io "$phone" screenshot "$out/garden-phone-join.png"
wait_for "a link opens the iPhone app and is offered" "$phonedb" "$offer" 1 20
wait_for "the iPhone joined nothing unasked" "$phonedb" "$joined" 0 2
# A link must also be offered when it is what starts the app.
xcrun simctl terminate "$phone" "$id"; sqlite3 -cmd '.timeout 3000' "$phonedb" 'delete from team'
xcrun simctl openurl "$phone" "garden://join?http://127.0.0.1:18437&$(key phone)"; wait_for "a link that starts the iPhone app is offered" "$phonedb" "$offer" 1 20
xcrun simctl terminate "$phone" "$id"; GARDEN_DB=$phonedb garden join "http://127.0.0.1:18437/#$(key phone)"
add for-the-phone; launch -PlasmaOpen team
wait_for "opening the iPhone app fetches the news" "$phonedb" "select count(*) from apps where id = 'for-the-phone'" 1 20
sleep 2; xcrun simctl io "$phone" screenshot "$out/garden-phone-team.png"
xcrun simctl terminate "$phone" "$id"; launch -PlasmaOpen team -PlasmaType 127.0.0.1:18439 -PlasmaPress 12
wait_for "the iPhone app uses the hub whose address was typed" "$phonedb" "$moved" 1 30; sleep 1; xcrun simctl io "$phone" screenshot "$out/garden-phone-moved.png"
xcrun simctl terminate "$phone" "$id"; sqlite3 -cmd '.timeout 3000' "$phonedb" 'delete from team'
launch -PlasmaOpen team -PlasmaType 127.0.0.1:18439 -PlasmaPress 13
allow "$phonedb" "the iPhone app"; xcrun simctl io "$phone" screenshot "$out/garden-phone-browser.png"
launch   # the browser is in front; this is somebody returning to the app
wait_for "somebody signed in on the iPhone" "$phonedb" "$signed_in" 1 40; sleep 2; xcrun simctl io "$phone" screenshot "$out/garden-phone-signed-in.png"
echo "devices: ok"
