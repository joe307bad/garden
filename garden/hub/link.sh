#!/bin/sh
# A link that lets one more device join the hub that `marrow up` started. It holds a key: treat it as one.
# usage: link.sh NAME [DAYS]   (a year unless told; HUB_FILE is the hub's file, else ~/.garden-hub/hub.toml or hub.toml here)
set -eu
here=$(cd "$(dirname "$0")" && pwd); name=${1:?give the device a name}
file=${HUB_FILE:-$HOME/.garden-hub/hub.toml}; [ -f "$file" ] || file=$here/hub.toml
address=$(sed -n 's/^listen = "\(.*\)"/\1/p' "$file")
key=$("${MARROW:-$here/../../target/bin/marrow}" run "$file" sync /sync-service token "$name" "${2:-365}" team=home)
echo "http://$address/#$key"
