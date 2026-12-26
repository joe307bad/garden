#!/bin/sh
# A team's hub: Sync and a Postgres of its own, as containers on one always-on machine.
# usage: hub.sh up ADDRESS:PORT    starts or updates it, listening on that address only
#        hub.sh link NAME [DAYS]   a link that lets one more device join (a year unless told)
#        hub.sh status | logs | down
#        hub.sh backup FILE        a copy of everything the team shares
#        hub.sh backups FOLDER     one every day, in a container; the newest 14 are kept
#        hub.sh worker             runs the tests that the team asks for, in a container
#        hub.sh marrow ADDRESS:PORT [BACKUPS]   the same hub on Marrow and Vessel, in one container,
#                                  beside the other one: same key and links, data of its own
# The worker controls Docker, so it is as powerful as root here. It only starts what this folder's
# catalog.toml says. SRC, DATA and FOLDER are paths as Docker sees them, if that isn't as you do.
# Sync binds the address itself, on the host's network: after a restart the machine may not have a
# VPN's address yet, and then Docker tries again, which it wouldn't do for a port it has to publish.
# Postgres can be reached from this machine only, on the port after the hub's.
# `up` needs Linux and target/sync-service. Secrets live in $GARDEN_HUB_DIR, or ~/.garden-hub, and nowhere else.
# HUB is the containers' first name; tests use another one. The link holds a key: treat it as one.
set -eu
umask 077
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd)
HUB=${HUB:-garden-hub} dir=${GARDEN_HUB_DIR:-$HOME/.garden-hub}
secret() { [ -s "$dir/$1" ] || { mkdir -p "$dir"; head -c 48 /dev/urandom | base64 | tr -d '\n=' | tr '+/' '-_' > "$dir/$1"; }; cat "$dir/$1"; }
case ${1:-} in
  up)
    address=${2:?give the address to listen on, such as 100.64.0.1:8437}; port=${address##*:} dbport=$((${address##*:} + 1)); password=$(secret password); secret key >/dev/null
    printf '%s' "$address" > "$dir/address"
    printf 'POSTGRES_PASSWORD=%s\nPOSTGRES_DB=garden\n' "$password" > "$dir/postgres.env"
    printf 'SYNC_DATABASE=postgres://postgres:%s@127.0.0.1:%s/garden\nSYNC_KEY=%s\nSYNC_HOST=%s\nSYNC_PORT=%s\n' "$password" "$dbport" "$(cat "$dir/key")" "${address%:*}" "$port" > "$dir/sync.env"
    work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
    cp "$root/target/sync-service" "$here/rules.yaml" "$here/join.html" "$here/Dockerfile" "$work"; chmod 755 "$work" "$work/sync-service"; chmod 644 "$work/rules.yaml" "$work/join.html"
    docker build -q -t "$HUB-sync" "$work" >/dev/null
    docker network inspect "$HUB" >/dev/null 2>&1 || docker network create "$HUB" >/dev/null
    # The data is in a volume, so both containers can be made afresh.
    docker rm -f "$HUB-sync" >/dev/null 2>&1 || true
    if docker container inspect "$HUB-db" >/dev/null 2>&1; then docker stop "$HUB-db" >/dev/null; docker rm "$HUB-db" >/dev/null; fi
    docker run -d --name "$HUB-db" --network "$HUB" --restart unless-stopped --cpus 1 -m 512m --env-file "$dir/postgres.env" -p "127.0.0.1:$dbport:5432" -v "$HUB-db:/var/lib/postgresql/data" postgres:17-alpine -c wal_level=logical >/dev/null
    sql() { docker exec -i "$HUB-db" psql -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -U postgres garden "$@"; }
    n=0; until sql -c 'select 1' >/dev/null 2>&1; do n=$((n+1)); [ $n -lt 60 ] || { docker logs --tail 20 "$HUB-db"; exit 1; }; sleep 1; done
    [ "$(sql -c "select to_regclass('runs') is not null")" = t ] || sql -1 < "$here/schema.sql"
    docker run -d --name "$HUB-sync" --network host --restart unless-stopped --cpus 2 -m 512m --read-only --cap-drop ALL --security-opt no-new-privileges \
      --log-opt max-size=5m --env-file "$dir/sync.env" "$HUB-sync" >/dev/null
    n=0; until docker logs "$HUB-sync" 2>&1 | grep -q 'listening on port'; do n=$((n+1)); [ $n -lt 30 ] || { docker logs --tail 20 "$HUB-sync"; exit 1; }; sleep 1; done
    docker logs --tail 1 "$HUB-sync"; echo "the hub is up at http://$address" ;;
  link)
    name=${2:?give the device a name}; days=${3:-365}; [ -s "$dir/address" ] || { echo "there is no hub here yet" >&2; exit 1; }
    echo "http://$(cat "$dir/address")/#$(docker exec "$HUB-sync" /sync-service token "$name" "$days" team=home)" ;;
  status) docker ps -a --filter "name=^$HUB-" --format '{{.Names}}: {{.Status}} {{.Ports}}'; docker exec "$HUB-db" psql -qAt -U postgres garden -c "select count(*)||' runs' from runs" -c "select count(*)||' catalogues' from catalogues" -c "select count(*)||' requests' from asks" ;;
  logs) docker logs --tail 50 "$HUB-sync" ;;
  backup) docker exec "$HUB-db" pg_dump -U postgres garden > "${2:?give a file}" ;;
  backups)
    docker rm -f "$HUB-backup" >/dev/null 2>&1 || true
    docker run -d --name "$HUB-backup" --network "$HUB" --restart unless-stopped --cpus 1 -m 256m --cap-drop ALL --security-opt no-new-privileges -u "$(id -u):$(id -g)" \
      --env-file "$dir/postgres.env" -e DB="$HUB-db" -v "${2:?give a folder}:/backups" --entrypoint sh postgres:17-alpine -c '
        export PGPASSWORD=$POSTGRES_PASSWORD; umask 077
        while :; do
          f=/backups/garden-$(date -u +%Y-%m-%d).sql
          if pg_dump -h "$DB" -U postgres garden > "$f.part" && mv "$f.part" "$f"; then echo "kept $f"; ls /backups/garden-*.sql | head -n -14 | xargs -r rm; sleep 86400 & wait; else sleep 60; fi
        done' >/dev/null ;;
  marrow)
    address=${2:?give the address to listen on}; port=${address##*:}; password=$(secret password); key=$(secret key)
    # Docker reads this file as whoever runs dockerd, and only Marrow's services see it.
    printf 'POSTGRES_PASSWORD=%s\nPGPORT=%s\nSYNC_DATABASE=postgres://postgres:%s@127.0.0.1:%s/garden\nSYNC_KEY=%s\nSYNC_HOST=%s\nSYNC_PORT=%s\n' \
      "$password" $((port + 1)) "$password" $((port + 1)) "$key" "${address%:*}" "$port" > "$dir/marrow.env"
    work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
    cp "$root/target/sync-service" "$root/target/marrow-init" "$here/rules.yaml" "$here/join.html" "$here/schema.sql" "$here"/marrow/* "$work"
    for d in proc sys dev run var secrets backups services/sync/proc services/sync/sys services/sync/dev services/sync/etc; do mkdir -p "$work/folders/$d"; touch "$work/folders/$d/.keep"; done
    chmod -R a+rX "$work"; chmod 755 "$work/marrow-init" "$work/sync-service"
    docker build -q -t "$HUB-marrow" "$work" >/dev/null
    docker stop -t 70 "$HUB-marrow" >/dev/null 2>&1 || true; docker rm "$HUB-marrow" >/dev/null 2>&1 || true
    # Not privileged: it may mount and make control groups of its own, and has no device of the machine.
    docker run -d --name "$HUB-marrow" --network host --cgroupns private --restart unless-stopped --stop-timeout 70 --cpus 2 -m 768m --log-opt max-size=5m \
      --cap-add SYS_ADMIN --cap-add NET_ADMIN --cap-add SYS_RESOURCE --security-opt seccomp=unconfined --security-opt apparmor=unconfined --security-opt systempaths=unconfined \
      -v "$HUB-marrow:/var" -v "${DIR:-$dir}/marrow.env:/secrets/hub.env:ro" -v "${3:-$HUB-marrow-backups}:/backups" "$HUB-marrow" >/dev/null
    n=0; until docker logs --since 60s "$HUB-marrow" 2>&1 | grep -q "listening on port $port"; do n=$((n+1)); [ $n -lt 60 ] || { docker logs --tail 20 "$HUB-marrow"; exit 1; }; sleep 0.5; done
    echo "Marrow's hub is up at http://$address" ;;
  worker)
    src=${SRC:-$root}; docker build -q -t "$HUB-worker" -f "$here/worker.Dockerfile" "$here" >/dev/null
    kvm=; [ ! -e /dev/kvm ] || kvm="--device /dev/kvm --group-add $(stat -c %g /dev/kvm)"
    docker rm -f "$HUB-worker" >/dev/null 2>&1 || true
    # The same path inside as outside: the tests start containers too, and name folders to Docker.
    docker run -d --init --name "$HUB-worker" --network host --restart unless-stopped --log-opt max-size=5m $kvm \
      -u "$(id -u):$(id -g)" --group-add "$(stat -c %g /var/run/docker.sock)" -v /var/run/docker.sock:/var/run/docker.sock \
      -v "$src:$src" -w "$src" -v "${DATA:-$HOME/.garden}:/garden" -e GARDEN_DB=/garden/garden.db -e GARDEN_INSTANCE="${GARDEN_INSTANCE:-$(hostname)}" \
      -e SRC="$src" -e CPUS="${CPUS:-2}" -e PATH="$src/target:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" "$HUB-worker" >/dev/null ;;
  down) docker stop "$HUB-sync" "$HUB-db" ;;
  *) sed -n 2,19p "$0"; exit 2 ;;
esac
