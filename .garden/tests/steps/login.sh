#!/bin/sh
# Signing in: a hub on Marrow with its own Keycloak, two teams, and a script instead of a browser.
# usage: login.sh [vm]   (needs docker, curl, `garden` on PATH, and target/{bin/marrow,sync-service,marrow-init})
set -eu
kind=${1:-container}
root=$(cd "$(dirname "$0")/../../.." && pwd); work=$(mktemp -d); export MARROW_DIR="$work/state"
marrow() { "${MARROW:-$root/target/bin/marrow}" "$@"; }
M="garden-login-$$"; port=$(python3 "$root/.garden/tests/steps/ports.py" $$); hub="127.0.0.1:$port"; kc="http://127.0.0.1:$((port + 2))"
trap 'set +e; docker rm -fv "$M" >/dev/null 2>&1; docker volume rm "$M" "$M-disk" "$M-backups" >/dev/null 2>&1; docker rmi "$M" "$M-system" >/dev/null 2>&1; rm -rf "$work"' EXIT
fail() { docker logs --tail 15 "$M" 2>&1 | cut -c1-200 || true; echo "FAILED: $1"; exit 1; }
sed "s|garden-hub-marrow|$M|g; s|^kind = .*|kind = \"$kind\"|; s|^root = .*|root = \"$root\"|; s|^listen = .*|listen = \"$hub\"|" "$root/garden/hub/hub.toml" > "$work/hub.toml"
marrow up "$work/hub.toml" >/dev/null || fail "it didn't start"
n=0; until curl -fs -o /dev/null "$kc/realms/garden"; do n=$((n+1)); [ $n -lt 120 ] || fail "Keycloak didn't start"; sleep 1; done

# A second team, as whoever looks after the hub would add it.
. "$MARROW_DIR/$M/settings"
json() { sed -n "s/.*\"$1\" *: *\"\\([^\"]*\\)\".*/\\1/p" | head -1; }
admin() { t=$(curl -fsS -d client_id=admin-cli -d username=admin --data-urlencode "password=$KC_BOOTSTRAP_ADMIN_PASSWORD" -d grant_type=password "$kc/realms/master/protocol/openid-connect/token" | json access_token)
  m=$1; at=$2; shift 2; curl -fsS -X "$m" -H "Authorization: Bearer $t" -H 'Content-Type: application/json' "$kc/admin/realms/garden$at" "$@"; }
person() { admin POST /users -d "{\"username\":\"$1\",\"enabled\":true,\"email\":\"$1@example.com\",\"firstName\":\"$1\",\"lastName\":\"$1\",\"attributes\":{$2},\"credentials\":[{\"type\":\"password\",\"value\":\"$1\",\"temporary\":false}]}"; }
person rival '"team":["rivals"]'; person newcomer ''; person other ''

# `on DEVICE COMMAND...`; each device has a project of the same name, `shop`.
on() { d=$1; shift; mkdir -p "$work/$d/shop"; ( cd "$work/$d/shop"; GARDEN_MACHINE=$d GARDEN_DB="$work/$d.db" "$@" ); }
login() { # DEVICE USER PASSWORD
  mkdir -p "$work/$1/shop"; on "$1" garden login "http://$hub" > "$work/$1.log" 2>&1 & p=$!
  n=0; until grep -q user_code "$work/$1.log"; do n=$((n+1)); [ $n -lt 40 ] || fail "$1 got no page: $(cat "$work/$1.log")"; sleep 0.25; done
  sh "$root/.garden/tests/steps/browser.sh" "$(sed -n 's/^ *\(http.*\)/\1/p' "$work/$1.log")" "$2" "$3" || { kill $p; return 1; }
  wait $p; }
has() { case "$1" in *"$2"*) ;; *) fail "expected \"$2\" in: $1" ;; esac; }
hasnt() { case "$1" in *"$2"*) fail "did not expect \"$2\" in: $1" ;; esac; }
# Sends each argument as one tool call, "name {arguments}", in one MCP session, as an agent would.
agent() {
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
    echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    n=1; for call in "$@"; do echo "{\"jsonrpc\":\"2.0\",\"id\":$n,\"method\":\"tools/call\",\"params\":{\"name\":\"${call%% *}\",\"arguments\":${call#* }}}"; n=$((n+1)); done
  } | garden mcp
}
# `empty DEVICE`: it has no applications.
empty() { case "$(on "$1" garden status)" in "No applications yet"*) ;; *) return 1 ;; esac; }
# `add_app ID`: an application called ID, as an agent adds one.
add_app() { agent "save_app {\"id\":\"$1\",\"name\":\"$1\"}" > /dev/null; }

login desk dev dev || fail "dev can't sign in"; has "$(cat "$work/desk.log")" "as dev, in the team home"
on desk add_app ours
login phone dev dev || fail "dev can't sign in twice"; has "$(on phone garden status)" ours; echo "one login, two devices: ok"
if login wrong dev guess 2>/dev/null; then fail "a wrong password was good enough"; fi; echo "a wrong password: ok"

login spy rival rival || fail "the other team can't sign in"; empty spy || fail "another team sees our applications"
# The same project name and the same request in both teams: neither may touch the other's.
on spy add_app theirs; on spy add_app shop; on spy garden sync >/dev/null || fail "the other team can't write"
on desk add_app shop; on desk garden sync >/dev/null || fail "two teams can't have the same application"
on phone garden sync >/dev/null; hasnt "$(on phone garden status)" theirs; hasnt "$(on spy garden status)" ours
on phone garden sync >/dev/null; on spy garden sync >/dev/null
echo "two teams with the same names: ok"

# A device that changes teams takes nothing along.
login phone rival rival || fail "the phone can't change teams"; hasnt "$(on phone garden status)" ours; has "$(on phone garden status)" theirs
on phone garden sync >/dev/null; on spy garden sync >/dev/null; hasnt "$(on spy garden status)" ours; echo "changing teams: ok"
on phone garden logout >/dev/null; empty phone || fail "signing out left the team's applications here"; echo "signing out: ok"

# Somebody nobody has put in a team has one of their own, on all their devices, until they are put in one.
login new newcomer newcomer || fail "somebody new can't sign in"; has "$(cat "$work/new.log")" "a team of your own"; empty new || fail "somebody new sees other people's applications"
on new add_app mine; login new2 newcomer newcomer; has "$(on new2 garden status)" mine
login else other other; empty else || fail "two new people share a team"; on desk garden sync >/dev/null; hasnt "$(on desk garden status)" mine; echo "a team of one's own: ok"

# Tokens are renewed, until the person is taken out.
admin PUT "" -d '{"accessTokenLifespan":33}'; login late dev dev || fail "dev can't sign in"; sleep 40
on late garden sync >/dev/null || fail "the login wasn't renewed"; echo "renewing a login: ok"
id=$(admin GET "/users?username=dev&exact=true" | json id); admin PUT "/users/$id" -d '{"enabled":false}'; sleep 5
if on late garden sync > "$work/out" 2>&1; then fail "somebody who was taken out still gets in"; fi; has "$(cat "$work/out")" "sign in again"; echo "taking somebody out: ok"
echo "login: ok"
