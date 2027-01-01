"""A team's server, its Keycloak, and the machines that use it, for tests on any system.

Every server here has only made-up people and data, and is gone when the tests end."""
import html
import http.cookiejar
import json
import os
import platform
import queue
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from robot.api import logger
    from robot.libraries.BuiltIn import BuiltIn
except ImportError:  # a machine that only takes part in a test has no Robot
    logger = BuiltIn = None

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
KEYCLOAK = '26.7.5'
WINDOWS = platform.system() == 'Windows'


def free_port():
    if not WINDOWS:
        from ports import lend  # only here: a machine that takes part in a test may have this file alone
        return lend(os.getpid())
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def passed_on(host, port, to, at='127.0.0.1'):
    """Whoever connects to `host` at `port` talks to port `to` of `at`, which is this computer itself if left out."""
    import socketserver

    def copy(a, b):
        try:
            while data := a.recv(65536):
                b.sendall(data)
            b.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    class One(socketserver.BaseRequestHandler):
        def handle(self):
            with socket.create_connection((at, to)) as there:
                back = threading.Thread(target=copy, args=(there, self.request), daemon=True)
                back.start()
                copy(self.request, there)
                back.join(60)

    class Many(socketserver.ThreadingTCPServer):
        daemon_threads = allow_reuse_address = True
    s = Many((host, port), One)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def until(what, look, seconds=30, every=0.25):
    end = time.time() + seconds
    while True:
        try:
            found, last = look(), ''
        except Exception as e:
            found, last = None, e
        if found:
            return found
        if time.time() > end:
            raise AssertionError('%s didn\'t happen within %d seconds %s' % (what, seconds, last))
        time.sleep(every)


def fetch(url, data=None, headers=None, method=None, opener=None):
    r = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with (opener.open if opener else urllib.request.urlopen)(r, timeout=60) as a:
        return a.read().decode('utf-8', 'replace')


def sign_in_page(link, user, password):
    """Stands in for a person with a browser: signs in on Keycloak's own pages and allows the device."""
    # Like a browser, it takes a Secure cookie from this very machine without encryption.
    jar = http.cookiejar.CookieJar(http.cookiejar.DefaultCookiePolicy(secure_protocols=('https', 'http')))
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    base = link
    page = fetch(link, opener=opener)

    def action():
        found = re.search(r'action="([^"]*)"', page)
        if not found:
            raise AssertionError('no form on the page: ' + re.sub(r'<[^>]*>|\s+', ' ', page)[:400])
        return urllib.parse.urljoin(base, html.unescape(found.group(1)))

    page = fetch(action(), urllib.parse.urlencode({'username': user, 'password': password}).encode(), opener=opener)
    if 'name="password"' in page:
        raise AssertionError('wrong name or password')
    if 'name="password-new"' in page:
        own = 'a new password 1'
        page = fetch(action(), urllib.parse.urlencode({'password-new': own, 'password-confirm': own}).encode(), opener=opener)
    for _ in range(2):
        if 'name="firstName"' in page:  # Keycloak wants to know who they are
            page = fetch(action(), urllib.parse.urlencode({'username': user, 'email': user + '@example.com', 'firstName': user, 'lastName': user}).encode(), opener=opener)
    if 'name="accept"' in page:
        code = re.search(r'name="code" value="([^"]*)"', page)
        page = fetch(action(), urllib.parse.urlencode({'code': code.group(1) if code else '', 'accept': 'Yes'}).encode(), opener=opener)
    if 'success' not in page.lower():
        raise AssertionError('the page did not say it worked: ' + re.sub(r'<[^>]*>|\s+', ' ', page)[:400])


class Session:
    """One `garden mcp`, kept open, as an agent has it."""

    def __init__(self, folder, env, *options):
        self.p = subprocess.Popen(['garden', 'mcp', *options], cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, encoding='utf-8')
        self.lines, self.said, self.n = queue.Queue(), [], 0
        threading.Thread(target=lambda: [self.lines.put(x) for x in self.p.stdout], daemon=True).start()
        threading.Thread(target=lambda: [self.said.append(x) for x in self.p.stderr], daemon=True).start()
        self.send('initialize', {'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}})
        self.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        self.p.stdin.flush()

    def send(self, method, params, wait=90):
        self.n += 1
        self.p.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': self.n, 'method': method, 'params': params}) + '\n')
        self.p.stdin.flush()
        end = time.time() + wait
        while True:
            try:
                a = json.loads(self.lines.get(timeout=max(0.1, end - time.time())))
            except queue.Empty:
                raise AssertionError('garden mcp gave no answer to %s; it said %s' % (method, ''.join(self.said)[-600:]))
            if a.get('id') == self.n:
                return a

    def call(self, tool, **arguments):
        a = self.send('tools/call', {'name': tool, 'arguments': arguments})
        if 'result' not in a:
            raise AssertionError(str(a))
        return '\n'.join(c.get('text', '') for c in a['result']['content'])

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try:
                self.p.wait(20)
            except subprocess.TimeoutExpired:
                self.p.kill()


class Machine:
    """A machine of its own: its folder, a checkout in it, its database, and its name."""

    def __init__(self, work, name, **env):
        self.name, self.home = name, os.path.join(work, name)
        self.shop = os.path.join(self.home, 'shop')
        os.makedirs(self.shop, exist_ok=True)
        self.db = os.path.join(self.home, 'data', 'garden.db')
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(('GARDEN_', 'SYNC_', 'DYLD_', 'HTTPS_PROXY', 'NO_PROXY'))}
        self.env.update(GARDEN_DB=self.db, GARDEN_MACHINE=name, GARDEN_PLACES=os.path.join(self.home, 'places.toml'), **env)
        if not os.path.isdir(os.path.join(self.shop, '.git')):
            for a in (['init', '-q', '-b', 'main'], ['-c', 'user.name=t', '-c', 'user.email=t@example.com', 'commit', '-q', '--allow-empty', '-m', 'Start']):
                subprocess.run(['git', *a], cwd=self.shop, check=True)

    def garden(self, *args, ok=True, wait=90):
        r = subprocess.run(['garden', *args], cwd=self.shop, env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', timeout=wait)
        if ok and r.returncode:
            raise AssertionError('garden %s: %s' % (' '.join(args), r.stdout))
        return r.stdout

    def session(self, *options):
        return Session(self.shop, self.env, *options)

    def agent(self, *calls):
        s = self.session()
        try:
            return '\n'.join(s.call(name, **arguments) for name, arguments in calls)
        finally:
            s.close()

    def login(self, server, user, password=None, *options):
        """`garden login`, with a person who opens its link."""
        p = subprocess.Popen(['garden', 'login', server, *options], cwd=self.shop, env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8')
        out = []
        for line in p.stdout:
            out.append(line)
            link = re.search(r'https?://\S+user_code=\S+', line)
            if link:
                try:
                    sign_in_page(link.group(0), user, password or user)
                except Exception:
                    p.kill()
                    raise
        p.wait(120)
        text = ''.join(out)
        if p.returncode:
            raise AssertionError('garden login: ' + text)
        return text


class Keycloak:
    """A real Keycloak with the realm that Garden ships, and people in it."""

    def __init__(self, work, port=None, host='127.0.0.1', address=None):
        self.port = port or free_port()
        self.base = address or 'http://%s:%d' % (host, self.port)
        self.issuer = self.base + '/realms/garden'
        kept = os.path.join(os.path.expanduser('~'), '.cache', 'garden-tests', 'keycloak-%s.tar.gz' % KEYCLOAK)
        if not os.path.exists(kept):
            os.makedirs(os.path.dirname(kept), exist_ok=True)
            urllib.request.urlretrieve('https://github.com/keycloak/keycloak/releases/download/%s/keycloak-%s.tar.gz' % (KEYCLOAK, KEYCLOAK), kept + '.new')
            os.replace(kept + '.new', kept)
        import hashlib
        with open(kept, 'rb') as f:
            if hashlib.sha1(f.read()).hexdigest() != 'b68fda2bccc3db641008cfefeeab5fdbe78221a0':
                raise AssertionError('Keycloak\'s download is damaged: ' + kept)
        with tarfile.open(kept) as t:
            t.extractall(work, filter='data')
        self.home = os.path.join(work, 'keycloak-' + KEYCLOAK)
        os.makedirs(os.path.join(self.home, 'data', 'import'), exist_ok=True)
        shutil.copy(os.path.join(ROOT, 'garden', 'hub', 'realm.json'), os.path.join(self.home, 'data', 'import', 'garden-realm.json'))
        self.password = os.urandom(12).hex()
        env = dict(os.environ, KC_BOOTSTRAP_ADMIN_USERNAME='admin', KC_BOOTSTRAP_ADMIN_PASSWORD=self.password)
        if platform.system() == 'Darwin':
            env['JAVA_HOME'] = subprocess.run(['/usr/libexec/java_home', '-v', '21+'], capture_output=True, text=True).stdout.strip()
        elif os.environ.get('JAVA_HOME_21_X64'):
            env['JAVA_HOME'] = os.environ['JAVA_HOME_21_X64']
        self.log = open(os.path.join(work, 'keycloak.log'), 'w+')
        kc = os.path.join(self.home, 'bin', 'kc.bat' if WINDOWS else 'kc.sh')
        self.p = subprocess.Popen([kc, 'start-dev', '--import-realm', '--http-host', host, '--http-port', str(self.port), '--hostname', self.base, '--proxy-headers', 'xforwarded'],
                                  env=env, stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT, start_new_session=not WINDOWS)
        self.near = 'http://%s:%d' % (host, self.port)

    def ready(self):
        until('Keycloak starting', lambda: fetch(self.near + '/realms/garden'), 150, 1)

    def admin(self, method, path, body=None):
        t = json.loads(fetch(self.near + '/realms/master/protocol/openid-connect/token', urllib.parse.urlencode(
            {'client_id': 'admin-cli', 'username': 'admin', 'password': self.password, 'grant_type': 'password'}).encode()))['access_token']
        return fetch(self.near + '/admin/realms/garden' + path, json.dumps(body).encode() if body is not None else None,
                     {'Authorization': 'Bearer ' + t, 'Content-Type': 'application/json'}, method)

    def person(self, name, team=None, password=None):
        self.admin('POST', '/users', {'username': name, 'enabled': True, 'email': name + '@example.com', 'firstName': name, 'lastName': name,
                                      'attributes': {'team': [team]} if team else {}, 'credentials': [{'type': 'password', 'value': password or name, 'temporary': False}]})

    def stop(self):
        if self.p.poll() is None:
            if WINDOWS:
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.p.pid)], capture_output=True)
            else:
                os.killpg(self.p.pid, 15)
            self.p.wait(30)


class Server:
    """`garden serve` on this machine."""

    def __init__(self, folder, issuer, port=None, *options):
        self.port, self.folder, self.issuer, self.options = port or free_port(), folder, issuer, options
        self.url = ('http://' if '--plain' in options else 'https://') + '127.0.0.1:%d' % self.port
        self.p = None
        self.said = ''

    def start(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('GARDEN_', 'DYLD_'))}
        log = open(self.folder + '.log', 'a+')
        self.p = subprocess.Popen(['garden', 'serve', '--login', self.issuer, '--data', self.folder, '--port', str(self.port), *self.options],
                                  env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log)

        def listening():
            if self.p.poll() is not None:
                raise AssertionError('garden serve ended: ' + open(self.folder + '.log').read()[-800:])
            with socket.create_connection(('127.0.0.1', self.port), 1):
                return True
        until('the server starting', listening, 20)
        return self

    def log(self):
        with open(self.folder + '.log') as f:
            return f.read()

    def stop(self, hard=False):
        if self.p is not None and self.p.poll() is None:
            self.p.kill() if hard else self.p.terminate()
            self.p.wait(20)


CHROMES = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', 'google-chrome', 'chromium', 'chrome',
           r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe']


def picture(title, parts, name, folder=None):
    """Draws what programs said as a picture, for people who look at a test's result: each part is (heading, text)."""
    out = folder or BuiltIn().get_variable_value('${OUTPUT DIR}')
    path = os.path.join(out, name + '.png')
    body = ''.join('<h2>%s</h2><pre>%s</pre>' % (html.escape(h), html.escape(t.strip()[:3500])) for h, t in parts)
    page = ('<!doctype html><meta charset=utf-8><style>body{margin:0;padding:28px 32px;font:16px system-ui,sans-serif;background:#fbfbf9;color:#1d1d1b}'
            'h1{font-size:22px;margin:0 0 4px}h2{font-size:15px;margin:20px 0 6px;color:#3b6b3b}p{margin:0;color:#666}'
            'pre{margin:0;padding:12px 14px;background:#fff;border:1px solid #ddd;border-radius:8px;white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.45 ui-monospace,Consolas,monospace}</style>'
            '<h1>%s</h1><p>%s, %s</p>%s') % (html.escape(title), platform.system().replace('Darwin', 'macOS'), time.strftime('%Y-%m-%d %H:%M'), body)
    # A little too high rather than cut off: fonts differ from system to system.
    lines = sum(4 + len(h) // 95 + sum(1 + len(x) // 100 for x in t.strip()[:3500].split('\n')) for h, t in parts)
    chrome = next((c for c in CHROMES if os.path.exists(c) or shutil.which(c)), None)
    if chrome is None:
        raise AssertionError('no Chrome here to draw a picture with')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        source = os.path.join(d, 'page.html')
        with open(source, 'w', encoding='utf-8') as f:
            f.write(page)
        subprocess.run([shutil.which(chrome) or chrome, '--headless', '--disable-gpu', '--no-sandbox', '--no-first-run', '--hide-scrollbars', '--user-data-dir=' + d,
                        '--force-device-scale-factor=2', '--window-size=1000,%d' % min(4000, 120 + int(lines * 20)), '--screenshot=' + path,
                        'file:///' + source.replace('\\', '/').lstrip('/')], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if not os.path.exists(path):
        raise AssertionError('Chrome drew no picture')
    if not folder:
        # Beside Robot's log, which may be read on another computer than the one that ran the test.
        logger.info('<img src="%s" width="700">' % os.path.basename(path), html=True)
    return path
