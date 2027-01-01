#!/bin/sh
# Garden's hub on Marrow and Vessel: two devices share through it, and it loses nothing when it is
# restarted, when a service dies, or when the power goes. usage: marrow.sh [vm]   (in a virtual machine
# instead of a container; without /dev/kvm that takes many minutes. Needs docker,
# `garden` on PATH, and target/{bin/marrow,sync-service,marrow-init}, and for vm marrow-{net,machine})
set -eu
kind=${1:-container} tries=60; [ "$kind" != vm ] || [ -e /dev/kvm ] || tries=1200
root=$(cd "$(dirname "$0")/../../.." && pwd); 
work=$(mktemp -d); export MARROW_DIR="$work/state" GARDEN_INSTANCE=test
marrow() { "${MARROW:-$root/target/bin/marrow}" "$@"; }
M="garden-test-$$-marrow"; port=$(python3 "$root/.garden/tests/steps/ports.py" $$); url="http://127.0.0.1:$port"; mkdir -p "$work/away"; cd "$work/away"
trap 'set +e; docker rm -fv "$M" >/dev/null 2>&1; docker volume rm "$M" "$M-disk" "$M-backups" >/dev/null 2>&1; docker rmi "$M" "$M-system" >/dev/null 2>&1; rm -rf "$work"' EXIT
fail() { echo "FAILED: $1"; docker logs --tail 15 "$M" 2>&1 || true; exit 1; }
# The hub's own file, under another name and address.
at() { sed "s|garden-hub-marrow|$M|g; s|^kind = .*|kind = \"$kind\"|; s|^root = .*|root = \"$root\"|; s|^listen = .*|listen = \"127.0.0.1:$1\"|" "$root/garden/hub/hub.toml" > "$work/hub.toml"; }
at $port; marrow up "$work/hub.toml" >/dev/null || fail "it didn't start"
token() { MARROW="$root/target/bin/marrow" HUB_FILE="$work/hub.toml" sh "$root/garden/hub/link.sh" "$1" 1 | sed "s/.*#//"; }
on() { d=$1; shift; GARDEN_DB="$work/$d.db" garden "$@"; }
# `add DEVICE ID`: an application called ID, added as an agent adds one.
add() {
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
    echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    echo "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"save_app\",\"arguments\":{\"id\":\"$2\",\"name\":\"$2\"}}}"
  } | on "$1" mcp >/dev/null 2>&1
}
added=0; has_all() { [ "$(on "$1" status | grep -c '(after-')" = $added ]; }
# adds an application on one device, and sees that the other gets it
crosses() {
  n=0; until on desk sync >/dev/null 2>&1; do n=$((n+1)); [ $n -lt $tries ] || fail "after $1 it never came back"; sleep 0.5; done
  add desk "after-$1"; added=$((added+1)); on phone sync >/dev/null || fail "after $1 the phone couldn't sync"
  has_all phone || fail "after $1 something didn't arrive: $(on phone status)"; echo "after $1: ok"
}
on desk join "$url/#$(token desk)" >/dev/null; on phone join "$url/#$(token phone)" >/dev/null
crosses start
docker stop "$M" >/dev/null; docker logs "$M" 2>&1 | grep -q 'database system is shut down' || fail "Postgres had no time to stop"; docker start "$M" >/dev/null; crosses restart
[ "$kind" = vm ] || docker run --rm --pid "container:$M" --security-opt apparmor=unconfined --cap-add KILL --cap-add SYS_PTRACE alpine:3.22 pkill -9 -f "^/sync-service"; [ "$kind" = vm ] || crosses a-crash
docker kill "$M" >/dev/null; docker start "$M" >/dev/null; crosses a-power-cut
GARDEN_DB="$work/new.db" garden join "$url/#$(token new)" >/dev/null; has_all new || fail "a new device doesn't get everything: $(on new status)"; here=$added
# The file is changed and the hub follows it; a device needs only the new address, not a new key.
port=$((port + 2)); at $port; marrow up "$work/hub.toml" >/dev/null || fail "it didn't move"
on desk join "127.0.0.1:$port" >/dev/null; on phone join "127.0.0.1:$port" >/dev/null; crosses a-move
[ "$(on new status | grep -c '(after-')" = $here ] || fail "a device that stayed behind lost something"
# The backups are outside, where they are of use when the machine is gone.
docker run --rm -v "$M-backups:/b" alpine:3.22 sh -c 'n=0; until grep -qs "COPY public.runs" /b/garden-*.sql; do n=$((n+1)); [ $n -lt 60 ] || exit 1; sleep 1; done' || fail "there is no backup"
echo "marrow: ok"
