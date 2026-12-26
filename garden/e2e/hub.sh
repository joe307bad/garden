#!/bin/sh
# Garden with a real hub: Sync and Postgres in containers of this test's own, and Gardens on
# several "devices". usage: hub.sh NAME   (needs docker, `garden` on PATH and target/sync-service)
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd); hub="$root/garden/hub/hub.sh"
work=$(mktemp -d); export HUB="garden-test-$$" GARDEN_HUB_DIR="$work/hub"
port=$((10000 + $$ % 11000 * 2)); mkdir -p "$work/shop" "$work/away"; cd "$work/shop"; unset GARDEN_CATALOG || true
trap 'docker rm -fv "$HUB-early" "$HUB-sync" "$HUB-db" >/dev/null 2>&1; docker volume rm "$HUB-db" >/dev/null 2>&1; docker network rm "$HUB" >/dev/null 2>&1; docker rmi "$HUB-sync" >/dev/null 2>&1; rm -rf "$work"' EXIT
fail() { echo "FAILED: $1"; docker logs --tail 5 "$HUB-sync" 2>&1 || true; exit 1; }
has() { case "$1" in *"$2"*) ;; *) fail "expected \"$2\" in: $1" ;; esac; }
hasnt() { case "$1" in *"$2"*) fail "did not expect \"$2\" in: $1" ;; esac; }
# `on DEVICE garden ...`: a device is a database, and only the first has the project's folder.
on() { who=$1; shift; if [ "$who" = desk ]; then GARDEN_INSTANCE=desk GARDEN_DB="$work/desk.db" "$@"; else ( cd "$work/away"; GARDEN_INSTANCE=$who GARDEN_DB="$work/$who.db" "$@" ); fi; }
cat > catalog.toml <<'T'
[[app]]
id = "shop"
name = "Shop"
[[app.scenario]]
id = "buy"
name = "Buy"
[[app.scenario.case]]
id = "pay"
name = "Pay"
run = "true"
[[ticket]]
id = "go"
name = "It sells"
cases = ["shop/buy/pay"]
T
sh "$hub" up "127.0.0.1:$port" >/dev/null || fail "the hub didn't start"
link() { sh "$hub" link "$1"; }
case $1 in
  share) # What one device knows, the others soon know, and a stranger never does.
    on desk garden join "$(link desk)" >/dev/null; on desk garden run shop >/dev/null
    has "$(on phone garden join "$(link phone)")" "received 2"; has "$(on phone garden list)" "shop"
    has "$(curl -fsS "http://127.0.0.1:$port/")" "Join this Garden"
    [ "$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:$port/sync/stream" -d '{}')" = 401 ] || fail "it answered without a key"
    other="http://127.0.0.1:$port/#$(docker exec "$HUB-sync" /sync-service token spy 1 team=other)"
    has "$(on spy garden join "$other")" "received 0" ;;
  ask) # A test asked for on one device runs where the project is, and its result comes back.
    on desk garden join "$(link desk)" >/dev/null; on desk garden status >/dev/null; on phone garden join "$(link phone)" >/dev/null
    cp catalog.toml "$work/away/"; on phone garden ask shop/buy/pay; hasnt "$(on phone garden list)" "desk"
    on desk garden work --once >/dev/null; on phone garden sync >/dev/null; has "$(on phone garden list)" "desk"
    n=$(docker exec "$HUB-db" psql -qAt -U postgres garden -c 'select count(*) from asks'); [ "$n" = 0 ] || fail "the request is still there" ;;
  offline) # Nothing is lost while the hub is away or has restarted, on either side.
    on desk garden join "$(link desk)" >/dev/null; on phone garden join "$(link phone)" >/dev/null
    docker stop -t 2 "$HUB-sync" >/dev/null; on desk garden run shop --candidate during >/dev/null 2>&1 || fail "it needs the hub to work"
    docker start "$HUB-sync" >/dev/null; n=0; until on desk garden sync >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 20 ] || fail "it never came back"; sleep 0.5; done
    on phone garden sync >/dev/null; has "$(on phone garden list)" "during"
    # The database restarts too: the service has to notice and come back by itself.
    docker restart -t 5 "$HUB-db" >/dev/null; sleep 2; n=0; until on desk garden sync >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 40 ] || fail "the service didn't come back"; sleep 0.5; done
    on desk garden run shop --candidate after >/dev/null; on phone garden sync >/dev/null; has "$(on phone garden list)" "after" ;;
  early) # After a restart the machine's address may come later than the containers.
    docker run -d --name "$HUB-early" --restart unless-stopped --network host --env-file "$work/hub/sync.env" -e SYNC_HOST=203.0.113.9 "$HUB-sync" >/dev/null
    sleep 4; again=$(docker inspect "$HUB-early" --format '{{.RestartCount}}'); docker rm -f "$HUB-early" >/dev/null; [ "$again" -ge 2 ] || fail "it was tried again $again times" ;;
  *) fail "there is no test $1" ;;
esac
echo "$1: ok"
