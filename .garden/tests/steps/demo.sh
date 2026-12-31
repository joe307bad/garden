#!/bin/sh
# Makes a database for the apps to show: a shop with a ticket, another with a pull request, a test that passed with a picture, and
# a machine that has one thing it needs and lacks another. usage: demo.sh DATABASE   (needs `garden`)
set -eu
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT; cd "$work"; db=$work/demo.db
export GARDEN_DB="$db" GARDEN_MACHINE=workbench GARDEN_PLACES="$work/none.toml"
git init -q -b main .; git config user.email test@example.com; git config user.name test; mkdir -p tests .garden
printf '*** Test Cases ***\nIt pays\n    [Tags]    case:shop/buy/pay    AC-1\n    Log    paid\n' > tests/shop.robot
cat > .garden/garden.toml <<'T'
[app]
id = "shop"
name = "Shop"
[[need]]
id = "till"
name = "A till"
check = "true"
help = "Buy one."
[[need]]
id = "licence"
name = "A licence"
check = "false"
help = "Ask the shopkeeper for one."
T
git add .; git commit -qm one
call() { echo "{\"jsonrpc\":\"2.0\",\"id\":$1,\"method\":\"tools/call\",\"params\":{\"name\":\"${2%% *}\",\"arguments\":${2#* }}}"; }
{ echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
  echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
  call 1 'save_app {"id":"shop","name":"Shop","tests":{"folder":"tests"}}'
  call 2 'save_app {"id":"blog","name":"Blog"}'
  call 3 'save_scenario {"app":"shop","id":"buy","name":"Buy","cases":[{"id":"pay","name":"Pay"}]}'
  call 4 'save_ticket {"id":"go","name":"It sells","app":"shop","criteria":["People can pay"],"cases":["shop/buy/pay"],"branch":"main"}'
  call 7 'save_ticket {"id":"fast","name":"Quick checkout","app":"shop","criteria":["People pay with one press"],"cases":["shop/buy/pay"],"pr":"https://example.com/pull/7"}'
  call 6 'save_ticket {"id":"ship","name":"Delivery","app":"shop","criteria":["People get it"],"cases":["shop/buy/pay"],"branch":"main"}'
  call 5 'diagnose {"app":"shop"}'
} | garden mcp > said; grep -q 'MISSING: A licence' said || { cat said >&2; exit 1; }
# Added a day ago: the age of a new ticket is told in seconds, and a number that goes up looks like something that turns.
sqlite3 "$db" "update tickets set ticket = json_set(ticket, '\$.created', strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 day'))"
# One file holds it all, whatever SQLite still had beside it.
rm -f "$1" "$1"-wal "$1"-shm; sqlite3 "$db" ".backup '$1'"
