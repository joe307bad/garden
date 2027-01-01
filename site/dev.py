#!/usr/bin/env python3
"""The site while you write it: builds it, serves it on this computer alone, and builds again when a file changes.
Open pages reload by themselves. What keeps the site from being built shows in the terminal and on the page.

    python3 site/dev.py [PORT]      8000 unless given; then open http://localhost:8000
"""
import html, http.server, os, shutil, subprocess, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, NEW, TOOL = (os.path.join(ROOT, 'target', n) for n in ('site-dev', 'site-dev-new', 'site-dev-build'))
# What the generator is made of, and what it reads: see `gather` in site/main.blood.
CODE, READS = ('site', 'garden/core', 'package.lock', 'workspace.blood'), ('site', 'docs/shots', 'docs/records', '.garden/garden.toml', '.garden/tests')
RELOAD = """let at = null
setInterval(async () => { try { const now = await (await fetch('/__version')).text(); if (at !== null && now !== at) location.reload(); at = now } catch {} }, 700)
"""
state = {'version': 0, 'trouble': ''}


def changes(places, only=''):
    """When each file there was last changed."""
    seen = {}
    for p in places:
        p = os.path.join(ROOT, p)
        for folder, _, names in os.walk(p) if os.path.isdir(p) else [(os.path.dirname(p), [], [os.path.basename(p)])]:
            for n in names:
                if n.startswith('.') or only and not n.endswith(only):
                    continue
                try:
                    seen[os.path.join(folder, n)] = os.stat(os.path.join(folder, n)).st_mtime_ns
                except FileNotFoundError:
                    pass  # an editor puts a new file in its place
    return seen


def run(*command):
    r = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return '' if r.returncode == 0 else r.stdout.strip() or '%s ended with %d' % (command[0], r.returncode)


def build(compile_too):
    begun = time.time()
    trouble = run(BLOOD, 'build', 'site.main', '-o', TOOL) if compile_too else ''
    if not trouble:
        # Built beside the one being served, which stays until the new one is whole.
        shutil.rmtree(NEW, ignore_errors=True)
        trouble = run(TOOL, NEW)
    if not trouble:
        # Without Chrome there are no pictures for shared links, and the pages are still worth seeing.
        no_pictures = run(sys.executable, os.path.join(ROOT, 'site', 'og.py'), NEW)
        if no_pictures:
            print(no_pictures, flush=True)
        shutil.rmtree(OUT, ignore_errors=True)
        os.rename(NEW, OUT)
    state['trouble'] = trouble
    state['version'] += 1
    print(trouble or 'built in %.1f s' % (time.time() - begun), flush=True)
    return not trouble


def watch():
    code, reads = changes(CODE, '.blood'), changes(READS)
    while True:
        time.sleep(.4)
        new_code, new_reads = changes(CODE, '.blood'), changes(READS)
        if new_code != code or new_reads != reads:
            # A generator that wasn't compiled is tried again whatever changed.
            compile_too = new_code != code or not compiled[0]
            code, reads = new_code, new_reads
            ok = build(compile_too)
            if compile_too:
                compiled[0] = ok or os.path.exists(NEW)


class Pages(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a):
        super().__init__(*a, directory=OUT)

    def say(self, status, kind, text):
        body = text.encode()
        self.send_response(status)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0].split('#')[0]
        if path == '/__version':
            return self.say(200, 'text/plain', str(state['version']))
        if path == '/__reload.js':
            return self.say(200, 'text/javascript', RELOAD)
        file = self.translate_path(path)
        if os.path.isdir(file) and not path.endswith('/'):
            return super().do_GET()  # sends the browser to the address with its slash
        page = os.path.join(file, 'index.html') if os.path.isdir(file) else file
        script = '<script src="/__reload.js"></script>'
        if state['trouble'] and (page.endswith('.html') or not os.path.exists(page)):
            return self.say(500, 'text/html', '<!doctype html><title>Not built</title>%s<body style="font:15px/1.5 ui-monospace,monospace;margin:3em;color-scheme:light dark"><h1>The site wasn\'t built</h1><pre style="white-space:pre-wrap">%s</pre>' % (script, html.escape(state['trouble'])))
        status = 200
        if not os.path.isfile(page):
            page, status = os.path.join(OUT, '404.html'), 404
        if not page.endswith('.html'):
            return super().do_GET()
        try:
            with open(page, encoding='utf-8') as f:
                text = f.read()
        except FileNotFoundError:  # just being replaced
            return self.say(503, 'text/html', script + 'Building…')
        self.say(status, 'text/html', text.replace('</body>', script + '</body>'))

    do_HEAD = do_GET

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    with open(os.path.join(ROOT, '.garden/blood.sh')) as f:
        version = next(l[2:].strip() for l in f if l.startswith('v='))
    BLOOD = os.path.expanduser('~/.garden/tools/blood-%s/blood' % version)
    BLOOD = BLOOD if os.path.exists(BLOOD) else shutil.which('blood') or sys.exit('dev: Blood %s is missing: sh .garden/blood.sh' % version)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    try:
        server = http.server.ThreadingHTTPServer(('127.0.0.1', port), Pages)
    except OSError:
        sys.exit('dev: something else uses port %d; give another: python3 site/dev.py %d' % (port, port + 1))
    os.makedirs(os.path.join(ROOT, 'target'), exist_ok=True)
    shutil.rmtree(NEW, ignore_errors=True)
    trouble = run(BLOOD, 'pkg', 'fetch')
    if trouble:
        sys.exit(trouble)
    compiled = [build(True) or os.path.exists(NEW)]
    threading.Thread(target=watch, daemon=True).start()
    print('http://localhost:%d    Ctrl-C stops it' % port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
