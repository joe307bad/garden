#!/bin/sh
# The real apps in a team: links open them, nothing is joined unasked, and news arrives by itself.
# A Mac and a simulated iPhone against a real Sync and Postgres, all on this Mac.
# With `working`, only that what an agent works on shows in both within ten seconds.
# With `merged`, only that a ticket marked as merged in one leaves the list in the other as soon, and later when the hub was away.
# usage: devices.sh MAC_APP IPHONE_APP IDENTIFIER OUT_DIR [working|merged]   (needs garden and sync-service on PATH, Postgres and Java)
# What the iPhone app says is in OUT_DIR/team-phone.log afterwards, also when a check fails.
set -eu
id=$3 only=${5:-}; mkdir -p "$4"; out=$(cd "$4" && pwd)
# `open` takes a path without a / at the start for the name of an app.
mac=$(cd "$1" && pwd) app=$(cd "$2" && pwd); root=$(cd "$(dirname "$0")/../../.." && pwd)
name=$(basename "$mac" .app) work=$(mktemp -d) phone= phonelog= service= macdb="$work/mac.db" macpid=; here=$(cd "$(dirname "$0")" && pwd); umask 077
pg=$(brew --prefix postgresql@17 2>/dev/null)/bin; [ -x "$pg/initdb" ] || { echo "devices: skipped, it needs: brew install postgresql@17"; exit 0; }
JAVA_HOME=$(/usr/libexec/java_home -v 21+ 2>/dev/null) || { echo "devices: skipped, it needs: brew install openjdk@21"; exit 0; }; export JAVA_HOME
# The simulator opens the app's log itself. In some folders, such as /private/tmp and $TMPDIR, it can't, and
# says nothing. So the log is written in the app's own storage and copied from there.
log_in_app() { phonelog="$(xcrun simctl get_app_container "$phone" "$id" data)/tmp/team-phone.log"; mkdir -p "$(dirname "$phonelog")"; rm -f "$out/team-phone.log"; }
keep_log() { [ -z "$phonelog" ] || cp "$phonelog" "$out/team-phone.log" 2>/dev/null || echo "the simulator didn't write the iPhone app's log; it should be at $phonelog"; }
mac_quit() { [ -z "$macpid" ] || { kill "$macpid"; wait "$macpid" || true; } 2>/dev/null; macpid=; }
# macOS hands a link to any Garden that is open, whichever path `open` is given, and other tests have theirs open at the same
# time. So this one is a copy that is called something else, and macOS forgets it afterwards.
lsregister=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
mkdir "$work/own"; cp -R "$mac" "$work/own/"; mac="$work/own/$name.app"
plutil -replace CFBundleIdentifier -string "$id.test$$" "$mac/Contents/Info.plist"
codesign --force --sign - --preserve-metadata=entitlements,flags "$mac" 2> "$work/signed" || { cat "$work/signed"; exit 1; }
# Each step is tried even if one before it fails, so that nothing is left running.
stop() { set +e; mac_quit; "$lsregister" -u "$mac"; keep_log; [ -z "$phone" ] || sh "$here/iphone.sh" done "$phone"; [ -z "$service" ] || kill "$service" $other $keycloak; "$pg/pg_ctl" -D "$work/pg" -m immediate stop; rm -rf "$work"; }
trap 'stop >/dev/null 2>&1' EXIT; other= keycloak=
fail() { echo "FAILED: $1"; keep_log; tail -5 "$work/sync.log" "$work/other.log" "$out"/team-*.log 2>/dev/null; exit 1; }
wait_for() { n=0; until [ "$(sqlite3 -cmd '.timeout 3000' "$2" "$3" 2>/dev/null)" = "$4" ]; do n=$((n+1)); [ $n -lt "$5" ] || fail "$1: $(sqlite3 "$2" "$3" 2>&1) $(sqlite3 "$2" "${state:-select 1}" 2>&1)"; sleep 1; done; echo "$1: ok"; }

openssl rand -hex 24 > "$work/password"; "$pg/initdb" -D "$work/pg" -U postgres -A scram-sha-256 --pwfile "$work/password" >/dev/null
# Ports of its own, so that several of these can run at once.
at=$(python3 "$here/ports.py" $$); dbport=$at hubport=$((at + 1)) otherport=$((at + 2)) kcport=$((at + 3))
"$pg/pg_ctl" -w -D "$work/pg" -l "$work/pg.log" -o "-p $dbport -c wal_level=logical -c listen_addresses=127.0.0.1 -k $work" start >/dev/null
PGPASSWORD=$(cat "$work/password") "$pg/psql" -q -h 127.0.0.1 -p $dbport -U postgres -v ON_ERROR_STOP=1 < "$root/garden/hub/schema.sql"
export SYNC_DATABASE="postgres://postgres:$(cat "$work/password")@127.0.0.1:$dbport/postgres" SYNC_KEY=$(openssl rand -hex 32) SYNC_AUDIENCE=garden SYNC_HOST=127.0.0.1 SYNC_PORT=$hubport SYNC_RULES="$root/garden/hub/rules.yaml"
sync-service > "$work/sync.log" 2>&1 & service=$!
n=0; until grep -q 'listening' "$work/sync.log"; do n=$((n+1)); [ $n -lt 20 ] || fail "Sync didn't start"; sleep 1; done
# The same hub, which also lets people sign in.
SYNC_PORT=$otherport SYNC_LOGIN=http://127.0.0.1:$kcport/realms/garden SYNC_LOGIN_CLIENT=garden SYNC_LOGIN_OWN=team sync-service > "$work/other.log" 2>&1 & other=$!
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
desk join "http://127.0.0.1:$hubport/#$(key desk)"; desk status >/dev/null

# The Mac app opens behind everything else, on database $1, and with $2 types that in its field and presses
# the button that sends message $3. No key is pressed and no window comes to the front.
export PLASMA_BEHIND=1
mac_open() {
  mac_quit
  ( export GARDEN_DB="$1" ${2:+PLASMA_TYPE="$2" PLASMA_PRESS="$3"}
    # macOS takes this away from what a shell starts; without it a locked Mac's windows can't be seen.
    [ -z "${GARDEN_OWN:-}" ] || export DYLD_INSERT_LIBRARIES="$(dirname "$GARDEN_OWN")/stub.dylib"
    exec "$mac/Contents/MacOS/$name" --show "${place:-team}" ) >> "$work/mac.log" 2>&1 3>&- & macpid=$!
}
mac_shot() { python3 "$here/screen.py" "$macpid" "$out/$1.png" || fail "no picture of the Mac app"; }

if [ "$only" = working ]; then
  phone=$(sh "$here/iphone.sh" Team); xcrun simctl install "$phone" "$app"
  phonedb="$(xcrun simctl get_app_container "$phone" "$id" data)/Library/Application Support/garden.db"; mkdir -p "$(dirname "$phonedb")"; log_in_app
  mkfifo "$work/ask"; desk mcp < "$work/ask" > "$work/said" 2>&1 & exec 3> "$work/ask"
  tell() { echo "{\"jsonrpc\":\"2.0\",\"id\":$1,\"method\":\"tools/call\",\"params\":{\"name\":\"$2\",\"arguments\":$3}}" >&3; }
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'; echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'; } >&3
  tell 1 save_app '{"id":"shop","name":"Shop"}'; tell 2 save_ticket '{"id":"go","name":"It sells","app":"shop","criteria":["People can pay"]}'; added=$(date +%s)
  GARDEN_DB=$macdb garden join "http://127.0.0.1:$hubport/#$(key mac)"; GARDEN_DB=$phonedb garden join "http://127.0.0.1:$hubport/#$(key phone)"
  for d in "$macdb" "$phonedb"; do n=0; until GARDEN_DB=$d garden tickets | grep -q "It sells"; do n=$((n+1)); [ $n -lt 20 ] || fail "the ticket doesn't arrive: $(cat "$work/said")"; sleep 1; done; done
  # A ticket's age is counted in seconds at first, and nothing but the outline may move.
  young=$((added + 62 - $(date +%s))); [ $young -le 0 ] || sleep $young
  place=track mac_open "$macdb"; xcrun simctl launch --stderr="$phonelog" "$phone" "$id" -PlasmaOpen track >/dev/null || fail "the iPhone app doesn't start"; sleep 6
  # Both at once, for each has ten seconds.
  both() { # both turning|quiet NAME
    python3 "$here/screen.py" "$1" "$macpid" "$out/mac-$2.png" 10 > "$work/m" 2>&1 & m=$!
    python3 "$here/screen.py" "$1" "$phone" "$out/iphone-$2.png" 10 > "$work/p" 2>&1 & p=$!
    wait $m || { wait $p || true; ! grep -q 'the screen is locked' "$work/m" || { echo "devices: skipped, the screen is locked"; exit 0; }; fail "the Mac app, $2: $(tail -1 "$work/m")"; }; wait $p || fail "the iPhone app, $2: $(tail -1 "$work/p")"; echo "$2: the Mac $(cat "$work/m"), the iPhone $(cat "$work/p")"
  }
  both quiet team-before
  tell 3 start_work '{"ticket":"go","gate":"scenario","agent":"Claude"}'; both turning team-working
  tell 4 end_work '{}'; both quiet team-stopped
  tell 5 start_work '{"ticket":"go","gate":"passed","agent":"Claude"}'; both turning team-again
  # The agent's session ends without a word.
  exec 3>&-; both quiet team-gone
  echo "devices: ok"; exit 0
fi
if [ "$only" = merged ]; then
  phone=$(sh "$here/iphone.sh" Team); xcrun simctl install "$phone" "$app"
  phonedb="$(xcrun simctl get_app_container "$phone" "$id" data)/Library/Application Support/garden.db"; mkdir -p "$(dirname "$phonedb")"; log_in_app
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'; echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"save_app","arguments":{"id":"shop","name":"Shop"}}}'
    for t in "go It_sells" "ship Delivery"; do echo "{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"save_ticket\",\"arguments\":{\"id\":\"${t%% *}\",\"name\":\"$(echo "${t#* }" | tr _ ' ')\",\"app\":\"shop\",\"criteria\":[\"It works\"]}}}"; done
  } | desk mcp > "$work/said" 2>&1
  GARDEN_DB=$macdb garden join "http://127.0.0.1:$hubport/#$(key mac)"; GARDEN_DB=$phonedb garden join "http://127.0.0.1:$hubport/#$(key phone)"
  for d in "$macdb" "$phonedb"; do n=0; until GARDEN_DB=$d garden tickets | grep -q Delivery; do n=$((n+1)); [ $n -lt 20 ] || fail "the tickets don't arrive: $(cat "$work/said")"; sleep 1; done; done
  place=track mac_open "$macdb"; phonepid=$(xcrun simctl launch --stderr="$phonelog" "$phone" "$id" -PlasmaOpen track | awk '{print $NF}'); sleep 8
  marked="select count(*) from tickets where json_extract(ticket, '$.name') = 'It sells' and coalesce(json_extract(ticket, '$.merged'), '') <> ''"
  # `reaches WHAT DATABASE 1|0 SECONDS`: counted from when it was chosen, in $at.
  reaches() { python3 - "$1" "$2" "$marked" "$3" "$4" "$at" <<'EOP' || fail "$1: it isn't there in time"
import sqlite3, sys, time
what, db, ask, want, most, since = sys.argv[1:]
while True:
    c = sqlite3.connect(db, timeout=5); n = c.execute(ask).fetchone()[0]; c.close()
    took = time.time() - float(since)
    if n == int(want): print(f'{what}: {max(took, 0):.1f} seconds'); break
    if took > float(most): sys.exit(1)
    time.sleep(0.1)
EOP
  }
  # The Mac app's window and the iPhone say what they should, and nothing of what they shouldn't.
  says() { python3 "$here/screen.py" says "$1" "$out/$2.png" "$3" "$4" || fail "$2"; }
  at=$(python3 "$here/lines.py" mac "$macpid" "It sells") || fail "the Mac's menu"; reaches "marked on the Mac, on the iPhone" "$phonedb" 1 10
  sleep 1; says "$phone" merged-team-1-iphone Delivery "It sells"; says "$macpid" merged-team-2-mac Delivery "It sells"
  # Taking it back is in apps.robot.
  marked="select count(*) from tickets where json_extract(ticket, '$.name') = 'Delivery' and coalesce(json_extract(ticket, '$.merged'), '') <> ''"
  at=$(python3 "$here/lines.py" iphone "$phonepid" Delivery) || fail "the iPhone's line"; reaches "marked on the iPhone, on the Mac" "$macdb" 1 10
  sleep 1; says "$macpid" merged-team-3-mac "No ticket" Delivery
  # With the hub away it is kept here, also when the app is closed, and sent once the hub is back.
  mac_quit
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'; echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"save_ticket","arguments":{"id":"back","name":"Returns","app":"shop","criteria":["It works"]}}}'; } | desk mcp > "$work/said" 2>&1
  n=0; until GARDEN_DB=$macdb garden tickets | grep -q Returns; do n=$((n+1)); [ $n -lt 20 ] || fail "the third ticket doesn't arrive"; GARDEN_DB=$macdb garden sync >/dev/null 2>&1 || true; sleep 1; done
  place=track mac_open "$macdb"; sleep 6
  marked="select count(*) from tickets where json_extract(ticket, '$.name') = 'Returns' and coalesce(json_extract(ticket, '$.merged'), '') <> ''"
  kill "$service"; wait "$service" 2>/dev/null || true
  at=$(python3 "$here/lines.py" mac "$macpid" Returns) || fail "the Mac's menu, with the hub away"; reaches "marked on the Mac with the hub away, there" "$macdb" 1 10
  mac_quit; place=track mac_open "$macdb"; sleep 4; says "$macpid" merged-team-4-away "No ticket" Returns
  sync-service >> "$work/sync.log" 2>&1 & service=$!
  at=$(python3 -c 'import time; print(time.time())'); reaches "sent once the hub was back, on the iPhone" "$phonedb" 1 150
  echo "devices: ok"; exit 0
fi
SIGNIN=13 # garden/app/screens.blood

# People sign in with a real Keycloak, set up as on the hub.
kc=26.7.5; mkdir "$work/kc"; kept="$HOME/.cache/garden-tests/keycloak-$kc.tar.gz"; mkdir -p "$(dirname "$kept")"; [ -s "$kept" ] || curl -fsSL -o "$kept" "https://github.com/keycloak/keycloak/releases/download/$kc/keycloak-$kc.tar.gz"
echo "b68fda2bccc3db641008cfefeeab5fdbe78221a0  $kept" | shasum -c - >/dev/null || { rm -f "$kept"; false; } || fail "Keycloak's download is damaged"
tar xzf "$kept" -C "$work/kc"; mkdir -p "$work/kc/keycloak-$kc/data/import"; cp "$root/garden/hub/realm.json" "$work/kc/keycloak-$kc/data/import/garden-realm.json"
"$work/kc/keycloak-$kc/bin/kc.sh" start-dev --import-realm --http-host 127.0.0.1 --http-port $kcport --hostname http://127.0.0.1:$kcport > "$work/keycloak.log" 2>&1 & keycloak=$!
# Signs in on the page that the app with database $1 has opened.
allow() {
  wait_for "$2 opens a page to sign in" "$1" "select count(*) from login where id = 2" 1 30
  sh "$root/.garden/tests/steps/browser.sh" "$(sqlite3 -cmd '.timeout 3000' "$1" 'select page from login where id = 2')" dev dev || fail "the page doesn't take the login"
}
state="select 'team', id, trouble, synced from team union all select 'login', id, until - unixepoch(), '' from login"
signed_in="select count(*) from team join login using (id) where id = 1 and trouble = '' and synced <> ''"

# --- the Mac app
offer='select count(*) from team where id = 2' joined='select count(*) from team where id = 1'
mac_open "$macdb"; sleep 4
# A busy Mac knows a little later that the app is open, and until then can't hand it a link (error -600).
n=0; until open -g -a "$mac" "garden://join?http://127.0.0.1:$hubport&$(key mac)" 2> "$work/link"; do n=$((n+1)); [ $n -lt 15 ] || fail "macOS hands the app no link: $(cat "$work/link")"; sleep 1; done
wait_for "a link opens the Mac app and is offered" "$macdb" "$offer" 1 20; sleep 2; mac_shot garden-mac-join
wait_for "the Mac joined nothing unasked" "$macdb" "$joined" 0 2; mac_quit
GARDEN_DB=$macdb garden join "http://127.0.0.1:$hubport/#$(key mac)"; mac_open "$macdb"; sleep 3
add for-the-mac
wait_for "an application added elsewhere reaches the open Mac app" "$macdb" "select count(*) from apps where id = 'for-the-mac'" 1 40
mac_shot garden-mac-team
mac_quit

# Signing in, on a device that is in no team yet.
n=0; until curl -fs -o /dev/null http://127.0.0.1:$kcport/realms/garden; do n=$((n+1)); [ $n -lt 120 ] || { tail -20 "$work/keycloak.log"; fail "Keycloak didn't start"; }; sleep 1; done
logindb="$work/login.db"; mac_open "$logindb" http://127.0.0.1:$otherport $SIGNIN
allow "$logindb" "the Mac app"; wait_for "somebody signed in on the Mac" "$logindb" "$signed_in" 1 40
wait_for "what their team has is on the Mac" "$logindb" "select count(*) from apps where id = 'for-the-mac'" 1 10
sleep 2; mac_shot garden-mac-signed-in; mac_quit

# --- the iPhone app
phone=$(sh "$here/iphone.sh" Team); xcrun simctl install "$phone" "$app"
log_in_app
launch() { for _ in 1 2 3 4 5 6; do xcrun simctl launch --stderr="$phonelog" "$phone" "$id" "$@" && return 0; sleep 5; done; fail "the iPhone app doesn't start"; }
# iOS asks whether to open a link in the app; this simulator is told yes beforehand.
xcrun simctl spawn "$phone" defaults write com.apple.launchservices.schemeapproval "com.apple.CoreSimulator.CoreSimulatorBridge-->${id##*.}" -string "$id"
launch; sleep 4; phonedb="$(xcrun simctl get_app_container "$phone" "$id" data)/Library/Application Support/garden.db"
xcrun simctl openurl "$phone" "garden://join?http://127.0.0.1:$hubport&$(key phone)"; sleep 4; xcrun simctl io "$phone" screenshot "$out/garden-phone-join.png"
wait_for "a link opens the iPhone app and is offered" "$phonedb" "$offer" 1 20
wait_for "the iPhone joined nothing unasked" "$phonedb" "$joined" 0 2
# A link must also be offered when it is what starts the app.
xcrun simctl terminate "$phone" "$id"; sqlite3 -cmd '.timeout 3000' "$phonedb" 'delete from team'
xcrun simctl openurl "$phone" "garden://join?http://127.0.0.1:$hubport&$(key phone)"; wait_for "a link that starts the iPhone app is offered" "$phonedb" "$offer" 1 20
xcrun simctl terminate "$phone" "$id"; GARDEN_DB=$phonedb garden join "http://127.0.0.1:$hubport/#$(key phone)"
add for-the-phone; launch -PlasmaOpen team
wait_for "opening the iPhone app fetches the news" "$phonedb" "select count(*) from apps where id = 'for-the-phone'" 1 20
sleep 2; xcrun simctl io "$phone" screenshot "$out/garden-phone-team.png"
xcrun simctl terminate "$phone" "$id"; sqlite3 -cmd '.timeout 3000' "$phonedb" 'delete from team'
launch -PlasmaOpen team -PlasmaType http://127.0.0.1:$otherport -PlasmaPress 13
allow "$phonedb" "the iPhone app"; xcrun simctl io "$phone" screenshot "$out/garden-phone-browser.png"
launch   # the browser is in front; this is somebody returning to the app
wait_for "somebody signed in on the iPhone" "$phonedb" "$signed_in" 1 40; sleep 2; xcrun simctl io "$phone" screenshot "$out/garden-phone-signed-in.png"
keep_log; echo "devices: ok"
