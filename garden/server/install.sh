#!/bin/sh
# Sets up a server for Garden with Docker: Garden itself, Keycloak for signing in, and a web server in front.
#   curl -fsSL https://github.com/joe307bad/garden/releases/latest/download/install.sh | sh
# Run it again to update; the data stays. More: sh install.sh help
set -eu
usage() { cat <<'U'
usage: install.sh [--address ADDRESS] [--port PORT] [--person NAME]   sets the server up, or updates it
       install.sh status                 what is running
       install.sh logs                   what the server said lately
       install.sh backup FILE            everything in one file; the server is away for some seconds
       install.sh restore FILE           puts a backup in the place of what is there
       install.sh remove                 stops it and takes it away; asks before it deletes the data
ADDRESS is what people type in Garden. With a domain name, such as garden.example.com, the server gets a certificate by
itself; ports 80 and 443 must reach it. An IP address or a name of your own network works too, without encryption.
Its files are in ~/garden-server, or in $GARDEN_FOLDER.
U
}
stop() { echo "install: $1" >&2; exit 1; }
# Also when the script itself comes through a pipe, a person answers at their terminal.
ask() { if [ -r /dev/tty ] && (: < /dev/tty) 2>/dev/null; then printf '%s ' "$1" > /dev/tty; read -r answer < /dev/tty; else answer=; fi; }
dir=${GARDEN_FOLDER:-$HOME/garden-server}
image=${GARDEN_IMAGE:-ghcr.io/joe307bad/garden:latest}
box=caddy:2.10-alpine   # already here, and it has tar

command -v docker >/dev/null || stop "this needs Docker: https://docs.docker.com/get-started/get-docker/"
docker info >/dev/null 2>&1 || stop "Docker isn't running, or you may not use it: start it, or run this with sudo"
docker compose version >/dev/null 2>&1 || stop "this needs Docker Compose 2: https://docs.docker.com/compose/install/"
compose() { (cd "$dir" && docker compose "$@"); }
there() { [ -f "$dir/compose.yaml" ] || stop "there is no server in $dir"; }
kept() { sed -n "s/^$1=//p" "$dir/.env"; }
volumes() { echo "-v garden_garden:/v/garden -v garden_logins:/v/logins -v garden_certificates:/v/certificates"; }

# Asked inside, so a certificate or a name that isn't there yet doesn't look like a server that failed.
ready() {
  n=0
  until compose exec -T web wget -q -O /dev/null http://keycloak:8080/realms/garden 2>/dev/null && compose exec -T web nc -z garden 8437 2>/dev/null; do
    n=$((n+1)); [ $n -lt 150 ] || { compose ps -a >&2; stop "it didn't start within five minutes; see: install.sh logs"; }; sleep 2
  done
}

case ${1:-} in
  help|-h|--help) usage; exit ;;
  status) there; compose ps --format 'table {{.Service}}\t{{.Status}}'; echo; echo "Address: $(kept GARDEN_URL)"; exit ;;
  logs) there; compose logs --no-log-prefix --tail 100 garden; exit ;;
  backup)
    there; [ $# -eq 2 ] || { usage >&2; exit 2; }
    [ ! -e "$2" ] || stop "$2 is there already"
    umask 077; compose stop -t 20 >/dev/null 2>&1; trap 'compose start >/dev/null 2>&1' EXIT
    # shellcheck disable=SC2046
    docker run --rm $(volumes) -v "$dir:/v/folder:ro" "$box" tar -C /v -czf - garden logins certificates folder > "$2.part" || { rm -f "$2.part"; stop "the backup failed"; }
    trap - EXIT; compose start >/dev/null 2>&1; mv "$2.part" "$2"; ready; echo "Everything is in $2. It holds passwords: keep it as safe as the server."; exit ;;
  restore)
    [ $# -eq 2 ] && [ -f "$2" ] || { usage >&2; exit 2; }
    gzip -t "$2" 2>/dev/null || stop "$2 isn't a whole backup"
    if [ -f "$dir/compose.yaml" ] || docker volume inspect garden_garden >/dev/null 2>&1; then
      [ "${GARDEN_YES:-}" = 1 ] || { ask "What this server has now will be deleted. Type yes to go on:"; [ "$answer" = yes ] || stop "nothing was changed"; }
      [ ! -f "$dir/compose.yaml" ] || compose down -t 20 >/dev/null 2>&1
    fi
    mkdir -p "$dir"; chmod 700 "$dir"
    # shellcheck disable=SC2046
    docker run --rm -i $(volumes) -v "$dir:/v/folder" "$box" sh -c 'rm -rf /v/garden/* /v/logins/* /v/certificates/* && tar -C /v -xzf - && chown -R "$1" /v/folder' sh "$(id -u):$(id -g)" < "$2" || stop "the backup can't be put back"
    ;;
  remove)
    there; compose down -t 20 >/dev/null 2>&1; echo "The server is stopped and taken away."
    [ "${GARDEN_YES:-}" = 1 ] && answer=yes || ask "Delete its data too: every ticket, result and login? Type yes to delete:"
    if [ "$answer" = yes ]; then docker volume rm garden_garden garden_logins garden_certificates >/dev/null; rm -f "$dir/compose.yaml" "$dir/Caddyfile" "$dir/realm.json" "$dir/.env"; rmdir "$dir" 2>/dev/null || true; echo "Its data is deleted."
    else echo "Its data is still here. Run this script again and it goes on where it was."; fi
    exit ;;
  ''|--*)
    address=; [ ! -f "$dir/.env" ] || address=$(kept GARDEN_ADDRESS); given=$*
    case " $given " in *" --address "*) ;; *)
      if [ -z "$address" ]; then
        ask "The address people will type, such as garden.example.com or this machine's IP address:"; [ -n "$answer" ] || stop "say which address: install.sh --address ADDRESS"
        set -- --address "$answer" "$@"
      fi ;;
    esac
    first=; [ -f "$dir/.env" ] || first=1
    mkdir -p "$dir"; chmod 700 "$dir"
    # An image that was only built here has nothing to fetch.
    docker pull -q "$image" >/dev/null 2>&1 || docker image inspect "$image" >/dev/null 2>&1 || stop "$image can't be fetched"
    docker run --rm --user "$(id -u):$(id -g)" -v "$dir:/server" "$image" setup /server --image "$image" "$@" || exit 1
    ;;
  *) usage >&2; exit 2 ;;
esac

echo "Starting Garden and Keycloak; the first time takes a few minutes."
compose pull -q --ignore-pull-failures >/dev/null 2>&1 || true
compose up -d --remove-orphans --quiet-pull 2> "$dir/start.log" || { tail -5 "$dir/start.log" >&2; stop "Docker couldn't start it"; }
rm -f "$dir/start.log"
url=$(kept GARDEN_URL); ready
echo; echo "Garden is running at $url"; echo
echo "  In the apps: Settings, Server, type ${url#https://} and press Sign In."
echo "  On an agent's machine: garden mcp --server ${url#https://}"
if [ -n "${first:-}" ]; then echo; echo "  Sign in as $(kept FIRST_PERSON) with the password $(kept FIRST_PASSWORD) and choose one of your own then."; fi
echo; echo "  Add people at $url/admin/ as admin; the password is ADMIN_PASSWORD in $dir/.env"
case $url in http://*) echo; echo "  Nothing is encrypted at this address: use it only on a network you trust." ;; esac
