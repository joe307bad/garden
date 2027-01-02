#!/usr/bin/env python3
"""A team's server for tests on a Mac, where the real one doesn't run: it keeps rows in memory, passes them
on to every device, and gives out files. It can be as slow as a test wants. It checks no keys, so it is only
for tests. usage: pretend_hub.py [SECONDS_PER_ANSWER] [FILES_FOLDER]   prints its address, then serves"""
import base64, hashlib, http.server, json, os, sys, threading, time, urllib.parse

BUCKET = 'team'


def checksum(kind, id, data):
    return int.from_bytes(hashlib.sha256(f'put.{kind}.{id}.{data}'.encode()).digest()[:4], 'little')


class Hub:
    def __init__(self, delay=0.0, files=None, picture_delay=None):
        self.delay, self.files, self.ops, self.rows = delay, files, [], {}
        self.picture_delay = delay if picture_delay is None else picture_delay
        self.lock, self.asked = threading.Lock(), []
        self.away = False  # then it hangs up on everybody
        self.go = threading.Event()  # once set, nobody waits out a delay
        self.signs_in = threading.Event()  # until it is set, whoever asks how a sign-in went waits for the answer
        self.in_browser = False  # until `signs_in` is set, somebody is still at it there, and it says so at once
        self.takes_files = True  # else it says it can't right now
        self.out = set()  # teams that took this person out
        self.parts = {}  # what was sent of files: name -> {part: bytes}
        hub = self

        class Answers(http.server.BaseHTTPRequestHandler):
            def reply(self, body, kind='application/json', status=200):
                try:
                    self.send_response(status)
                    self.send_header('Content-Type', kind)
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass

            def answer(self):
                sent = self.rfile.read(int(self.headers.get('Content-Length') or 0))
                path = urllib.parse.urlparse(self.path).path
                hub.asked.append(path)
                if hub.away:
                    self.close_connection = True
                    return
                if self.headers.get('Garden-Team') in hub.out:
                    return self.reply(json.dumps({'error': "you aren't in this team"}).encode(), status=403)
                if path.startswith('/files/') and not hub.takes_files:
                    return self.reply(b'{"error":"the store is full"}', status=507)
                hub.go.wait(hub.picture_delay if path.startswith('/files/') else hub.delay)
                if path == '/login':
                    return self.reply(json.dumps({'issuer': hub.url, 'client': 'garden', 'plain': True}).encode())
                if path.endswith('/auth/device'):
                    return self.reply(json.dumps({'device_code': 'code', 'verification_uri_complete': hub.url + '/page', 'expires_in': 600}).encode())
                if path.endswith('/token'):
                    if hub.in_browser and not hub.signs_in.is_set():
                        return self.reply(b'{"error": "authorization_pending"}', 400)
                    hub.signs_in.wait(18)
                    who = base64.urlsafe_b64encode(json.dumps({'sub': 'ann', 'preferred_username': 'ann'}).encode()).decode().rstrip('=')
                    return self.reply(json.dumps({'access_token': f'x.{who}.x', 'refresh_token': 'again', 'expires_in': 3600}).encode())
                if path == '/devices':
                    return self.reply(b'{"secret":"mine"}')
                if path == '/upload':
                    for c in json.loads(sent)['crud']:
                        hub.put(c['table'], c['id'], None if c['op'] == 'DELETE' else c.get('data') or {}, c['op'] == 'PATCH')
                    return self.reply(b'{}')
                if path == '/write-checkpoint2.json':
                    return self.reply(json.dumps({'data': {'write_checkpoint': str(len(hub.ops))}}).encode())
                if path == '/sync/stream':
                    return self.reply(hub.since(json.loads(sent)), 'application/x-ndjson')
                if path.startswith('/files/'):
                    parts = path.split('/')[2:]
                    if self.command == 'PUT':
                        with hub.lock:
                            hub.parts.setdefault(parts[0], {})[int(parts[1])] = sent
                            hub.parts[parts[0]]['of'] = int(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)['of'][0])
                        return self.reply(b'{}')
                    if self.command == 'DELETE':
                        hub.parts.pop(parts[0], None)
                        return self.reply(b'{}')
                    return self.file(parts)
                self.reply(b'{}', status=404)
            do_GET = do_POST = do_PUT = do_DELETE = answer

            def file(self, parts):
                got = hub.parts.get(parts[0])
                if got and len(got) == got['of'] + 1:
                    if len(parts) < 2:
                        return self.reply(json.dumps({'size': sum(len(b) for i, b in got.items() if i != 'of'), 'parts': got['of']}).encode())
                    return self.reply(got.get(int(parts[1]), b''), 'application/octet-stream')
                here = os.path.join(hub.files or '/nowhere', os.path.basename(parts[0]))
                if len(parts) < 2 or parts[1] != '0' or not os.path.exists(here):
                    return self.reply(b'', status=404)
                with open(here, 'rb') as f:
                    self.reply(f.read(), 'application/octet-stream')

            def log_message(self, *_):
                pass

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Answers)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def put(self, table, id, data, patch=False):
        with self.lock:
            row = None if data is None else {'id': id, **(self.rows.get((table, id)) or {} if patch else {}), **data}
            self.rows[(table, id)] = row
            text = None if row is None else json.dumps(row, ensure_ascii=False)
            self.ops.append({'op_id': str(len(self.ops) + 1), 'op': 'REMOVE' if row is None else 'PUT', 'object_type': table, 'object_id': id,
                             'checksum': checksum(table, id, text or ''), 'subkey': id, 'data': text})

    def since(self, request):
        after = max([int(b.get('after') or 0) for b in request.get('buckets', []) if b['name'] == BUCKET] or [0])
        with self.lock:
            last, total = str(len(self.ops)), sum(o['checksum'] for o in self.ops) & 0xffffffff
            lines = [{'checkpoint': {'last_op_id': last, 'write_checkpoint': last, 'buckets': [{'bucket': BUCKET, 'checksum': total, 'count': len(self.ops)}]}},
                     {'data': {'bucket': BUCKET, 'data': self.ops[after:], 'has_more': False, 'next_after': last}},
                     {'checkpoint_complete': {'last_op_id': last}}]
        return ''.join(json.dumps(l, ensure_ascii=False) + '\n' for l in lines).encode()

    def join(self, db):
        """Makes the device whose database this is one of the team, without asking anybody."""
        db.execute("INSERT OR REPLACE INTO team VALUES (1, ?, 'x.e30.x', '', '')", (self.url,))

    def close(self):
        self.server.shutdown()


if __name__ == '__main__':
    hub = Hub(float(sys.argv[1]) if len(sys.argv) > 1 else 0.0, sys.argv[2] if len(sys.argv) > 2 else None)
    print(hub.url, flush=True)
    while True:
        time.sleep(3600)
