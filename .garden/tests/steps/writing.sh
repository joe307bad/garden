#!/bin/sh
# Makes a database whose first ticket has all that Markdown can say in its plan. usage: writing.sh DATABASE   (needs `garden`)
set -eu
sh "$(dirname "$0")/demo.sh" "$1"
python3 - "$1" <<'P'
import json, os, sqlite3, subprocess, sys
plan = open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'plan.md'), 'w')
text = '''# Selling at the till

People pay **quickly** and get a *receipt*. The [Markdown guide](https://www.markdownguide.org/basic-syntax/) says how this is written.

- Take money
  - coins
  - cards
- Give change

1. Open the till
2. Count

- [x] The drawer is counted
- [ ] The receipt prints

| Way  | Takes |
| ---- | ----- |
| Card | 2 s   |
| Coin | 9 s   |

> Nobody waits longer than a song.

```sh
till open --drawer 1
```

![The controls of Plasma](https://raw.githubusercontent.com/joe307bad/plasma/v0.0.8/docs/shots/tour-iphone-controls.png)

Done.
'''
plan.write(text); plan.close()
# A ticket gets another name only by its whole id.
db = sqlite3.connect(sys.argv[1]); whole, = db.execute("SELECT id FROM tickets WHERE id LIKE '%-go'").fetchone(); db.close()
ask = [{'jsonrpc': '2.0', 'id': 0, 'method': 'initialize', 'params': {'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}},
       {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
       {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'save_ticket', 'arguments': {
           'id': whole, 'name': 'It sells at the till, even when many people are waiting in line', 'plan': text, 'pr': 'https://example.org/shop/pull/12'}}}]
env = dict(os.environ, GARDEN_DB=sys.argv[1], GARDEN_MACHINE='workbench', GARDEN_PLACES='/nonexistent.toml')
out = subprocess.run(['garden', 'mcp'], input='\n'.join(json.dumps(a) for a in ask) + '\n', capture_output=True, text=True, env=env, cwd=os.path.dirname(os.path.abspath(sys.argv[1])))
if '"isError":true' in out.stdout or '"id":1' not in out.stdout: sys.exit(out.stdout[-800:] + out.stderr[-800:])
P
# One file holds it all, whatever SQLite still had beside it.
sqlite3 "$1" 'PRAGMA wal_checkpoint(TRUNCATE); PRAGMA journal_mode=DELETE' >/dev/null
rm -f "$1.drafts.json"
