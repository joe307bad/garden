#!/bin/sh
# Makes a database whose pages are longer than a window: 30 applications, and a shop with 200 tickets, of which
# the first three have long plans. With `less`, takes 40 of the tickets out of one that was made before, as
# when news arrives. usage: long.sh DATABASE [less]   (needs `garden`)
set -eu
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
export GARDEN_MACHINE=workbench GARDEN_PLACES="$work/none.toml"
python3 - "${2:-}" > "$work/ask" <<'P'
import json, sys
said = 0
def say(method, **params):
    global said
    print(json.dumps({'jsonrpc': '2.0', 'id': said, 'method': method, 'params': params})); said += 1
def call(tool, **arguments): say('tools/call', name=tool, arguments=arguments)
say('initialize', protocolVersion='2025-11-25', capabilities={}, clientInfo={'name': 'test', 'version': '1'})
print('{"jsonrpc":"2.0","method":"notifications/initialized"}')
if sys.argv[1] == 'less':
    for i in range(161, 201): call('remove', ticket=f't{i:03}')
else:
    call('save_app', id='shop', name='Shop')
    for i in range(1, 31): call('save_app', id=f'app-{i:02}', name=f'App {i:02}')
    for i in range(1, 201):
        steps = 60 if i < 4 else 1
        call('save_ticket', id=f't{i:03}', name=f'Ticket {i:03}', app='shop', criteria=['It works'],
             plan='\n\n'.join(f'Step {k} of ticket {i}, on a line of its own.' for k in range(1, steps + 1)))
P
if [ "${2:-}" = less ]; then GARDEN_DB="$1" garden mcp < "$work/ask" > "$work/said"; else
  GARDEN_DB="$work/long.db" garden mcp < "$work/ask" > "$work/said"
  # A second apart: Track sorts by whole seconds, so which came first within one depended on how fast this Mac was.
  sqlite3 "$work/long.db" "UPDATE tickets SET ticket = json_set(ticket, '$.created', strftime('%Y-%m-%dT%H:%M:%SZ', '2026-01-01', '+' || substr(json_extract(ticket, '$.name'), 8) || ' seconds'))"
  rm -f "$1" "$1"-wal "$1"-shm; sqlite3 "$work/long.db" ".backup '$1'"
fi
! grep -m1 '"isError":true' "$work/said" >&2
