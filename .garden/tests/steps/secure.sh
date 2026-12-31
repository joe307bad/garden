#!/bin/sh
# Garden's server speaking HTTPS by itself, with a certificate from an authority of this test's own.
# usage: secure.sh agents | secure.sh phone IPHONE_APP IDENTIFIER OUT_DIR
# (needs garden and sync-service on PATH, Postgres, openssl and curl; `phone` also a simulator)
set -eu
root=$(cd "$(dirname "$0")/../../.." && pwd); work=$(mktemp -d); umask 077; service= phone=
for pg in "$(brew --prefix postgresql@17 2>/dev/null)/bin" /usr/lib/postgresql/*/bin; do [ -x "$pg/initdb" ] && break; done
[ -x "$pg/initdb" ] || { echo "$1: skipped, it needs Postgres (brew install postgresql@17)"; exit 0; }
stop() { [ -z "$phone" ] || xcrun simctl delete "$phone"; [ -z "$service" ] || kill "$service"; "$pg/pg_ctl" -D "$work/pg" -m immediate stop; rm -rf "$work"; }
trap 'stop >/dev/null 2>&1' EXIT
fail() { echo "FAILED: $1"; tail -5 "$work/sync.log" 2>/dev/null; exit 1; }
has() { case "$1" in *"$2"*) ;; *) fail "expected \"$2\" in: $1" ;; esac; }

# An authority, and a certificate that it gave to this machine.
cd "$work"; new() { openssl req -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes "$@" 2>/dev/null; }
printf '[req]\ndistinguished_name=n\n[n]\n[ca]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n[own]\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:localhost,IP:127.0.0.1\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\n' > cert.cnf
for a in ca stranger; do new -x509 -days 30 -config cert.cnf -extensions ca -subj "/CN=Garden test $a" -keyout $a.key -out $a.pem || fail "no authority"; done
new -config cert.cnf -subj "/CN=localhost" -keyout own.key -out own.csr
openssl x509 -req -in own.csr -CA ca.pem -CAkey ca.key -set_serial 7 -days 30 -extfile cert.cnf -extensions own -out own.pem 2>/dev/null || fail "no certificate"

db=$((20000 + $$ % 10000)) port=$((30000 + $$ % 10000))
openssl rand -hex 24 > password; "$pg/initdb" -D pg -U postgres -A scram-sha-256 --pwfile password >/dev/null
"$pg/pg_ctl" -w -D pg -l pg.log -o "-p $db -c wal_level=logical -c listen_addresses=127.0.0.1 -k $work" start >/dev/null
PGPASSWORD=$(cat password) "$pg/psql" -q -h 127.0.0.1 -p $db -U postgres -v ON_ERROR_STOP=1 < "$root/garden/hub/schema.sql"
export SYNC_DATABASE="postgres://postgres:$(cat password)@127.0.0.1:$db/postgres" SYNC_KEY=$(openssl rand -hex 32) SYNC_AUDIENCE=garden SYNC_HOST=127.0.0.1 SYNC_PORT=$port SYNC_RULES="$root/garden/hub/rules.yaml" SYNC_CERT="$work/own.pem" SYNC_CERT_KEY="$work/own.key"
sync-service > sync.log 2>&1 & service=$!
n=0; until grep -q 'listening' sync.log; do n=$((n+1)); [ $n -lt 40 ] || fail "the server didn't start"; sleep 0.5; done
url="https://localhost:$port"; key() { sync-service token "$1" 1 team=home; }
mkdir shop; on() { who=$1; shift; ( cd "$work/shop"; GARDEN_MACHINE=$who GARDEN_DB="$work/$who.db" "$@" ); }
agent() { { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
  echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'; n=1; for c in "$@"; do echo "{\"jsonrpc\":\"2.0\",\"id\":$n,\"method\":\"tools/call\",\"params\":{\"name\":\"${c%% *}\",\"arguments\":${c#* }}}"; n=$((n+1)); done; } | garden mcp; }

case $1 in
  agents)
    # curl, which shares no code with the server, agrees that this is HTTPS.
    [ "$(curl -sS --cacert ca.pem -o /dev/null -w '%{http_code}' -X POST "$url/sync/stream" -d '{}')" = 401 ] || fail "curl isn't answered"
    [ "$(curl -sS --cacert ca.pem -o /dev/null -w '%{http_code}' -X POST "https://127.0.0.1:$port/sync/stream" -d '{}')" = 401 ] || fail "curl isn't answered at the address"
    echo "curl, which trusts the authority behind the certificate: answered over HTTPS"
    curl -s --cacert stranger.pem "$url/" >/dev/null && fail "curl took a stranger's certificate"
    echo "curl, which trusts only another authority: refused the server"
    # Somebody who doesn't encrypt only hears that they must.
    [ "$(curl -s -m 5 -o /dev/null -w '%{http_code}' "http://localhost:$port/login")" = 400 ] || fail "it serves without encryption"
    echo "somebody who doesn't encrypt: $(curl -s -m 5 "http://localhost:$port/login")"
    # On one processor core, a request often comes while the server still sends its part of the greeting. It once got lost then.
    one=; if command -v taskset >/dev/null; then taskset -cp 0 $service >/dev/null; one="taskset -c 0"; fi
    answers=$($one python3 "$root/.garden/tests/steps/greeting.py" "$port" 600 "$work/ca.pem") || fail "requests get lost: $answers"; echo "requests that come with the end of the greeting: $answers"
    [ -z "$one" ] || taskset -cp "0-$(($(nproc --all) - 1))" $service >/dev/null
    # Somebody who connects and says nothing keeps nobody waiting.
    ( sleep 20 | nc 127.0.0.1 $port >/dev/null 2>&1 ) & quiet=$!
    export SSL_CERT_FILE="$work/ca.pem"; on desk garden join "$url/#$(key desk)" >/dev/null || fail "Garden can't join"
    # More than one encrypted record holds, and more than a socket takes at once.
    long=$(head -c 300000 /dev/zero | tr '\0' 'x')
    on desk agent 'save_app {"id":"shop","name":"Shop"}' "save_ticket {\"id\":\"go\",\"name\":\"Go\",\"app\":\"shop\",\"plan\":\"# Long $long the end\"}" >/dev/null
    joined=$(on away garden join "$url/#$(key away)"); has "$joined" "received"; echo "garden, on another machine: $joined"; has "$(on away garden status)" "Shop (shop)"
    has "$(on away garden ticket go || true)" "xxx the end"
    out=$(SSL_CERT_FILE="$work/stranger.pem" on lost garden join "$url/#$(key lost)" 2>&1) || true; case "$out" in *"received"*) fail "Garden took a stranger's certificate: $out" ;; esac
    echo "garden, which trusts only another authority: $out"
    kill $quiet 2>/dev/null || true ;;
  phone)
    [ "$(uname)" = Darwin ] || { echo "phone: skipped, it needs a Mac"; exit 0; }
    app=$(cd "$root" && cd "$2" && pwd); id=$3; cd "$root"; mkdir -p "$4"; out=$(cd "$4" && pwd)
    export SSL_CERT_FILE="$work/ca.pem"; on desk garden join "$url/#$(key desk)" >/dev/null; on desk agent 'save_app {"id":"over-https","name":"Came over HTTPS"}' >/dev/null
    runtime=$(xcrun simctl list runtimes -j | python3 -c 'import json,sys; print([r["identifier"] for r in json.load(sys.stdin)["runtimes"] if r["isAvailable"] and "iOS" in r["identifier"]][-1])')
    phone=$(xcrun simctl create "Garden HTTPS $$" "iPhone 17" "$runtime"); xcrun simctl boot "$phone"; xcrun simctl bootstatus "$phone" >/dev/null; xcrun simctl install "$phone" "$app"
    [ -s "$app/records/cert.pem" ] || fail "the app doesn't bring the certificates it trusts"
    where="$(xcrun simctl get_app_container "$phone" "$id" data)"
    # It says how much of its stack it uses: see stack.m and stack.py.
    start() { xcrun simctl terminate "$phone" "$id" 2>/dev/null || true; cert=$1 place=$2; shift 2; pid=$(SIMCTL_CHILD_SSL_CERT_FILE=$cert SIMCTL_CHILD_DYLD_INSERT_LIBRARIES="$root/target/stack.dylib" xcrun simctl launch "$phone" "$id" -PlasmaOpen "$place" "$@" | awk '{print $NF}'); }
    lives() { kill -0 "$pid" 2>/dev/null || fail "the app ended while it $1"; }
    start "" team; n=0; until book=$(find "$where" -name 'garden.db' | head -1) && [ -n "$book" ]; do n=$((n+1)); [ $n -lt 30 ] || fail "the app keeps nothing"; sleep 1; done
    # Signing in asks the server beside the page, over HTTPS. 13 is SIGNIN in garden/app/screens.blood.
    start "$work/ca.pem" team -PlasmaType "$url" -PlasmaPress 13; n=0; until grep -q '^beside 13 ' "$where/tmp/stack.txt" 2>/dev/null; do lives "signed in"; n=$((n+1)); [ $n -lt 30 ] || fail "nobody was asked to sign in"; sleep 1; done
    xcrun simctl terminate "$phone" "$id"; GARDEN_DB=$book on phone true; GARDEN_DB=$book garden join "$url/#$(key phone)" >/dev/null
    sqlite3 -cmd '.timeout 3000' "$book" "update team set synced = ''"; on desk agent 'save_app {"id":"later","name":"Later, over HTTPS"}' >/dev/null
    got() { sqlite3 -cmd '.timeout 3000' "$book" "select count(*) from apps where id = 'later'"; }
    # With the list it brings, which doesn't have this test's authority, it refuses the server.
    start "" team; n=0; until [ -n "$(sqlite3 -cmd '.timeout 3000' "$book" 'select trouble from team')" ]; do n=$((n+1)); [ $n -lt 30 ] || fail "the app doesn't say that it refuses"; sleep 1; done
    [ "$(got)" = 0 ] || fail "the app took a stranger's certificate"
    start "$work/ca.pem" team; n=0; until [ "$(got)" = 1 ]; do n=$((n+1)); [ $n -lt 90 ] || fail "nothing came over HTTPS: $(sqlite3 "$book" 'select trouble from team')"; sleep 1; done
    sleep 2; lives "read what came over HTTPS"; python3 "$root/.garden/tests/steps/stack.py" "$where/tmp/stack.txt" 10 13 || fail "too little of the stack is left"
    xcrun simctl io "$phone" screenshot "$out/garden-phone-https.png" 2>/dev/null; start "$work/ca.pem" apps; sleep 3; xcrun simctl io "$phone" screenshot "$out/garden-phone-https-apps.png" 2>/dev/null ;;
  *) fail "there is no test $1" ;;
esac
echo "$1: ok"
