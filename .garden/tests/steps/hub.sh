#!/bin/sh
# Garden with a real hub: Sync and Postgres in containers of this test's own, and Gardens on
# several "devices". usage: hub.sh NAME   (needs docker, `garden` on PATH and target/sync-service)
set -eu
root=$(cd "$(dirname "$0")/../../.." && pwd); hub="$root/garden/hub/hub.sh"
work=$(mktemp -d); export HUB="garden-test-$$" GARDEN_HUB_DIR="$work/hub"
port=$(python3 "$root/.garden/tests/steps/ports.py" $$); mkdir -p "$work/shop" "$work/away"; cd "$work/shop"
trap 'docker rm -fv "$HUB-early" "$HUB-sync" "$HUB-db" >/dev/null 2>&1; docker volume rm "$HUB-db" >/dev/null 2>&1; docker network rm "$HUB" >/dev/null 2>&1; docker rmi "$HUB-sync" >/dev/null 2>&1; rm -rf "$work"' EXIT
fail() { echo "FAILED: $1"; docker logs --tail 5 "$HUB-sync" 2>&1 || true; exit 1; }
has() { case "$1" in *"$2"*) ;; *) fail "expected \"$2\" in: $1" ;; esac; }
hasnt() { case "$1" in *"$2"*) fail "did not expect \"$2\" in: $1" ;; esac; }
# `on DEVICE COMMAND...`: a device is a database.
on() { who=$1; shift; if [ "$who" = desk ]; then GARDEN_MACHINE=desk GARDEN_DB="$work/desk.db" "$@"; else ( cd "$work/away"; GARDEN_MACHINE=$who GARDEN_DB="$work/$who.db" "$@" ); fi; }
# Sends each argument as one tool call, "name {arguments}", in one MCP session, as an agent would.
agent() {
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
    echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    n=1; for call in "$@"; do echo "{\"jsonrpc\":\"2.0\",\"id\":$n,\"method\":\"tools/call\",\"params\":{\"name\":\"${call%% *}\",\"arguments\":${call#* }}}"; n=$((n+1)); done
  } | garden mcp
}
# `add_app ID`: an application called ID, as an agent adds one.
add_app() { agent "save_app {\"id\":\"$1\",\"name\":\"$1\"}" > /dev/null; }
sh "$hub" up "127.0.0.1:$port" >/dev/null || fail "the hub didn't start"
link() { sh "$hub" link "$1"; }
case $1 in
  share) # What one device knows, the others soon know, and a stranger never does.
    on desk garden join "$(link desk)" >/dev/null; on desk add_app shop
    has "$(on phone garden join "$(link phone)")" "received 1"; has "$(on phone garden status)" "shop"
    has "$(curl -fsS "http://127.0.0.1:$port/")" "Join this Garden"
    [ "$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:$port/sync/stream" -d '{}')" = 401 ] || fail "it answered without a key"
    other="http://127.0.0.1:$port/#$(docker exec "$HUB-sync" /sync-service token spy 1 team=other)"
    has "$(on spy garden join "$other")" "received 0" ;;
  offline) # Nothing is lost while the hub is away or has restarted, on either side.
    on desk garden join "$(link desk)" >/dev/null; on phone garden join "$(link phone)" >/dev/null
    docker stop -t 2 "$HUB-sync" >/dev/null; on desk add_app during 2>&1 || fail "it needs the hub to work"
    docker start "$HUB-sync" >/dev/null; n=0; until on desk garden sync >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 20 ] || fail "it never came back"; sleep 0.5; done
    on phone garden sync >/dev/null; has "$(on phone garden status)" "during"
    # The database restarts too: the service has to notice and come back by itself.
    docker restart -t 5 "$HUB-db" >/dev/null; sleep 2; n=0; until on desk garden sync >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 40 ] || fail "the service didn't come back"; sleep 0.5; done
    on desk add_app after; on phone garden sync >/dev/null; has "$(on phone garden status)" "after" ;;
  early) # After a restart the machine's address may come later than the containers.
    docker run -d --name "$HUB-early" --restart unless-stopped --network host --env-file "$work/hub/sync.env" -e SYNC_HOST=203.0.113.9 "$HUB-sync" >/dev/null
    sleep 4; again=$(docker inspect "$HUB-early" --format '{{.RestartCount}}'); docker rm -f "$HUB-early" >/dev/null; [ "$again" -ge 2 ] || fail "it was tried again $again times" ;;
  *) fail "there is no test $1" ;;
esac
echo "$1: ok"
