#!/bin/sh
# Garden's hub on Marrow and Vessel: two devices share through it, and it loses nothing when it is
# restarted, when a service dies, or when the power goes. usage: marrow.sh   (needs docker,
# `garden` on PATH, and target/{bin/marrow,sync-service,marrow-init})
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd); 
work=$(mktemp -d); export MARROW_DIR="$work/state" GARDEN_INSTANCE=test
marrow() { "${MARROW:-$root/target/bin/marrow}" "$@"; }
M="garden-test-$$-marrow"; port=$((10000 + $$ % 10900 * 2)); url="http://127.0.0.1:$port"; mkdir -p "$work/away"; cd "$work/away"
trap 'docker rm -fv "$M" >/dev/null 2>&1; docker volume rm "$M" "$M-backups" >/dev/null 2>&1; docker rmi "$M" >/dev/null 2>&1; rm -rf "$work"' EXIT
fail() { echo "FAILED: $1"; docker logs --tail 15 "$M" 2>&1 || true; exit 1; }
printf '[[app]]\nid = "shop"\nname = "Shop"\n[[app.scenario]]\nid = "buy"\nname = "Buy"\n[[app.scenario.case]]\nid = "pay"\nname = "Pay"\nrun = "true"\n' > "$work/catalog.toml"
# The hub's own file, under another name and address.
at() { sed "s|garden-hub-marrow|$M|g; s|^root = .*|root = \"$root\"|; s|^listen = .*|listen = \"127.0.0.1:$1\"|" "$root/garden/hub/hub.toml" > "$work/hub.toml"; }
at $port; marrow up "$work/hub.toml" >/dev/null || fail "it didn't start"
token() { MARROW="$root/target/bin/marrow" HUB_FILE="$work/hub.toml" sh "$root/garden/hub/link.sh" "$1" 1 | sed "s/.*#//"; }
on() { d=$1; shift; GARDEN_DB="$work/$d.db" garden "$@"; }
# sends a run from one device, and waits until the other has it
crosses() {
  n=0; until on desk sync >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 60 ] || fail "after $1 it never came back"; sleep 0.5; done
  on desk run shop --catalog "$work/catalog.toml" --candidate "$1" >/dev/null 2>&1; on phone sync >/dev/null || fail "after $1 the phone couldn't sync"
  case "$(on phone list)" in *"  $1  "*) echo "after $1: ok" ;; *) fail "after $1 the run didn't arrive" ;; esac
}
on desk join "$url/#$(token desk)" >/dev/null; on phone join "$url/#$(token phone)" >/dev/null
crosses start
docker stop "$M" >/dev/null; docker logs "$M" 2>&1 | grep -q 'database system is shut down' || fail "Postgres had no time to stop"; docker start "$M" >/dev/null; crosses restart
docker run --rm --pid "container:$M" --security-opt apparmor=unconfined --cap-add KILL --cap-add SYS_PTRACE alpine:3.22 pkill -9 -f "^/sync-service"; crosses a-crash
docker kill "$M" >/dev/null; docker start "$M" >/dev/null; crosses a-power-cut
GARDEN_DB="$work/new.db" garden join "$url/#$(token new)" >/dev/null; [ "$(on new list | grep -c shop)" = 4 ] || fail "a new device doesn't get all four runs: $(on new list)"
# The file is changed and the hub follows it; a device needs only the new address, not a new key.
port=$((port + 2)); at $port; marrow up "$work/hub.toml" >/dev/null || fail "it didn't move"
on desk join "127.0.0.1:$port" >/dev/null; on phone join "127.0.0.1:$port" >/dev/null; crosses a-move
[ "$(on new list | grep -c shop)" = 4 ] || fail "a device that stayed behind lost runs"
echo "marrow: ok"
