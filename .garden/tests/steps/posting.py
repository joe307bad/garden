"""Robot keywords for posts: .garden/plans/p83r8-post-results.md and y82a2-posts-on-garden-site.md. A small shop with results
and a release, the site as `site/build.sh` makes it with a posts server behind it, a real Keycloak, people who press buttons in
both apps and in Chrome, and agents with the real `garden mcp`. All that looks private is made up."""
import base64, contextlib, functools, http.cookiejar, http.server, json, os, re, shutil, signal, sqlite3, subprocess, tempfile, threading, time, urllib.error, urllib.parse, urllib.request

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

import device, screen, servers
from browsing import Chrome
from origins import Session

DEED, PLACE = 47, 46  # garden/app/screens.blood
ROOT = 'settings/posts'
TOKEN = 'ghp_' + 'A1b2C3d4E5' * 3 + 'F6g7H8'
# What a preview has to mark, by where it stands: in the post's text, in a screenshot, and in a recording after two seconds.
IN_TEXT = {'IP address': '203.0.113.7', 'E-mail address': 'ada@mail.example', 'Home folder': '/Users/ada'}
IN_PICTURE = {'IP address': '198.51.100.23', 'Host name': 'till-3.shop.internal', 'Token or key': TOKEN}
IN_VIDEO = {'IP address': '192.0.2.44', 'E-mail address': 'bob@mail.example'}


def mark_of(text):
    """The number of a button, as garden/app/teams.blood makes it."""
    h = 2166136261
    for b in text.encode():
        h = ((h ^ b) * 16777619) & 0xffffffff
    return h or 1


def words_in(path):
    """What can be read in a picture."""
    return screen.run('swift', os.path.join(screen.HERE, 'words.swift'), path)


class Front(http.server.ThreadingHTTPServer):
    """Stands for the web server before a site: its files, and /posts from the posts server. With a `cookie` each page is asked
    for as by somebody whose browser has that one."""
    daemon_threads, allow_reuse_address = True, True

    def __init__(self, folder, port=0):
        self.behind, self.cookie, self.seen = None, '', []
        front = self

        class Answer(http.server.SimpleHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *_):
                pass

            def pass_on(self):
                n = int(self.headers.get('Content-Length') or 0)
                h = {k: v for k, v in self.headers.items() if k.lower() not in ('host', 'connection')}
                if front.cookie:
                    h['Cookie'] = front.cookie
                r = urllib.request.Request('http://127.0.0.1:%d%s' % (front.behind, self.path), method=self.command, headers=h, data=self.rfile.read(n) if n or self.command in ('POST', 'PUT') else None)
                try:
                    a = urllib.request.build_opener(Stay).open(r, timeout=60)
                except urllib.error.HTTPError as e:
                    a = e
                except OSError:
                    return self.send_error(503)
                with a:
                    said = a.read()
                    self.send_response(a.status)
                    for k, v in a.headers.items():
                        if k.lower() not in ('transfer-encoding', 'connection', 'content-length', 'server', 'date'):
                            self.send_header(k, v)
                    self.send_header('Content-Length', a.headers.get('Content-Length') or str(len(said)))
                    self.end_headers()
                    if self.command != 'HEAD':
                        self.wfile.write(said)

            def do_GET(self):
                front.seen.append(self.path)
                if re.match(r'/posts([/?]|$)', self.path):
                    return self.pass_on()
                super().do_GET() if self.command == 'GET' else super().do_HEAD()

            do_HEAD = do_GET

            def do_POST(self):
                self.pass_on()

            do_PUT = do_DELETE = do_POST

        super().__init__(('127.0.0.1', port), functools.partial(Answer, directory=folder))
        self.url = 'http://127.0.0.1:%d' % self.server_port
        threading.Thread(target=self.serve_forever, daemon=True).start()


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


@library(scope='SUITE')
class posting:
    def __init__(self):
        self.work = self.server = self.agent = self.port = self.front = self.signed = self.keycloak = self.chrome = None
        self.devices, self.cookies = [], {}

    # --- the shop and the server

    def _run(self, *args, db=None, ok=True):
        r = subprocess.run(['garden', *args], env=dict(os.environ, GARDEN_DB=db or self.db, GARDEN_MACHINE='joes-secret-mac'), cwd=self.shop, capture_output=True, text=True, timeout=120)
        said = (r.stdout + r.stderr).strip()
        logger.info('$ garden %s\n%s' % (' '.join(args), said))
        assert (r.returncode == 0) == ok, 'garden %s: %s' % (' '.join(args), said)
        return said

    def _git(self, *args):
        subprocess.run(['git', '-c', 'user.email=test@example.com', '-c', 'user.name=test', *args], cwd=self.shop, check=True, capture_output=True)

    @keyword
    def make_a_shop_with_private_things(self, work):
        """A ticket with a screenshot and a recording, and another with a screenshot, all from a real run."""
        shutil.rmtree(work, ignore_errors=True)
        self.work, self.shop = work, os.path.join(work, 'shop')
        self.db = os.path.join(work, 'data', 'garden.db')
        os.makedirs(os.path.join(self.shop, 'tests'))
        till = servers.picture('The till', [('Settings', 'Server    %s\n\nPrinter   %s' % (IN_PICTURE['IP address'], IN_PICTURE['Host name'])), ('Key', TOKEN), ('Takes', 'cash and cards')], 'till', work)
        shelf = servers.picture('The shelf', [('In the shop', 'apples\npears\nplums')], 'shelf', work)
        first = servers.picture('The shop opens', [('Today', 'Good morning')], 'first', work)
        second = servers.picture('The shop sells', [('Receipts go to', '%s\n\n%s' % (IN_VIDEO['E-mail address'], IN_VIDEO['IP address']))], 'second', work)
        film = os.path.join(work, 'film.mp4')
        scale = 'scale=1280:800:force_original_aspect_ratio=decrease,pad=1280:800:0:0,setsar=1'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-loop', '1', '-t', '2', '-i', first, '-loop', '1', '-t', '2', '-i', second, '-filter_complex', '[0:v]%s[a];[1:v]%s[b];[a][b]concat=n=2:v=1' % (scale, scale),
                        '-metadata', 'comment=recorded-on-joes-secret-mac', '-r', '10', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', film], check=True)
        with open(os.path.join(self.shop, 'tests', 'shop.robot'), 'w') as f:
            f.write('*** Test Cases ***\nA card is taken\n    [Tags]    case:shop/sell/pay\n    Log    <img src="%s">    html=yes\n'
                    'The shelf is listed\n    [Tags]    case:shop/sell/list\n    Log    <img src="%s">    html=yes\n' % (till, shelf))
        self._git('init', '-q', '-b', 'main', '.'), self._git('add', '.'), self._git('commit', '-qm', 'one')
        a = Session(self.shop, self.db, 'joes-secret-mac')
        a.call('save_app', id='shop', name='The Shop', tests={'folder': 'tests'})
        a.call('save_scenario', app='shop', id='sell', name='Sell', cases=[{'id': 'pay', 'name': 'Somebody pays'}, {'id': 'list', 'name': 'The shelf is listed'}])
        a.call('save_ticket', id='card', name='People can pay by card', app='shop', criteria=['It pays'], cases=['shop/sell/pay'],
               users_see='A new button, Pay by card.\n\nIt ran at %s in %s/shop. Ask %s.' % (IN_TEXT['IP address'], IN_TEXT['Home folder'], IN_TEXT['E-mail address']))
        a.call('save_ticket', id='shelf', name='See what is on the shelf', app='shop', criteria=['It lists'], cases=['shop/sell/list'], users_see='A list of everything there is.')
        command, env, out = a.turn('Claude')
        subprocess.run(command + ['tests'], cwd=self.shop, env=env, capture_output=True, timeout=120)
        # No window opens in this run, so the recording that the listener would have made is put in its place.
        path = os.path.join(out, 'garden.json')
        with open(path) as f:
            told = json.load(f)
        for t in told['tests']:
            if t['longname'].endswith('A card is taken'):
                t['video'], t['no_video'] = film, ''
        with open(path, 'w') as f:
            json.dump(told, f)
        said = a.call('add_evidence', output=os.path.join(out, 'output.xml'))
        assert '1 videos' in said, said
        a.call('end_run')
        for t in ('card', 'shelf'):
            a.call('check_gates', ticket=t)
        a.end()
        said = self._run('tickets')
        self.tickets = {t: re.search(r'\((\w+-%s)\)' % t, said)[1] for t in ('card', 'shelf')}

    @keyword
    def add_a_release(self):
        """A kiosk beside the shop, whose one merged ticket is in a release that was tested in a real run and is out."""
        os.makedirs(os.path.join(self.shop, 'kiosk'))
        with open(os.path.join(self.shop, 'kiosk', 'kiosk.robot'), 'w') as f:
            f.write('*** Test Cases ***\nA card pays for the basket\n    [Tags]    case:kiosk/pay/card\n    Log    paid\n')
        self._git('add', '.'), self._git('commit', '-qm', 'The kiosk opens')
        a = Session(self.shop, self.db, 'joes-secret-mac')
        a.call('save_app', id='kiosk', name='The Kiosk', tests={'folder': 'kiosk'})
        a.call('save_scenario', app='kiosk', id='pay', name='Pay', cases=[{'id': 'card', 'name': 'A card pays for the basket'}])
        t = re.search(r'Saved (\S+)', a.call('save_ticket', id='basket', name='A card pays for the basket', app='kiosk', criteria=['It pays'], cases=['kiosk/pay/card'], branch='main'))[1]
        # As the Merged button in the app notes it, which has tests of its own.
        with sqlite3.connect(self.db) as db:
            db.execute("update tickets set ticket = json_set(ticket, '$.merged', strftime('%Y-%m-%dT%H:%M:%SZ')) where id = ?", (t,))
            assert db.total_changes == 1, t
        a.call('save_release', app='kiosk', version='1.0.0', agent='Claude', about='A card pays for the basket, and every payment has a **receipt**.')
        said = a.call('start_run', app='kiosk', agent='Claude', release='1.0.0')
        command = next(l for l in said.splitlines() if ' robot ' in l).strip()
        subprocess.run(['sh', '-c', command], env=a.env, capture_output=True, text=True, timeout=120)
        a.call('add_evidence', output=os.path.join(re.search(r"--outputdir '([^']*)'", said)[1], 'output.xml'))
        a.call('end_run')
        logger.info(a.call('release_out', app='kiosk', version='1.0.0', agent='Claude', links=['https://example.com/kiosk-1.0.0']))
        a.end()

    @keyword
    def start_the_site(self, folder):
        """The site's files as its build writes them, and a Keycloak that knows it, with Joe, Ann and Eve in it."""
        self.site = folder
        self.front, self.signed = Front(folder), Front(folder)
        self.url, self.port = self.front.url, servers.free_port()
        at = os.path.join(self.work, 'keycloak')
        os.makedirs(at, exist_ok=True)
        self.keycloak = servers.Keycloak(at)
        self.keycloak.ready()
        self.keycloak.admin('POST', '/clients', json.loads(self._run('posts', 'client', '--address', self.url)))
        for name in ('joe', 'ann', 'eve'):
            self.keycloak.person(name)

    @keyword
    def serve_posts(self, name):
        """A server with nothing in it. Joe's device and his agent are signed in there."""
        self.stop_posts()
        self.data = os.path.join(self.work, 'site-' + name)
        shutil.rmtree(self.data, ignore_errors=True)
        shutil.rmtree(self.db + '.posts', ignore_errors=True)
        self.cookies = {}
        self._serve()
        self.sign_this_machine_in('joe')
        self.signed.cookie = self.cookie_of('joe')
        self.agent = Session(self.shop, self.db, 'joes-secret-mac')

    def _serve(self):
        self.front.behind = self.signed.behind = self.port
        self.server = subprocess.Popen(['garden', 'posts', 'serve', '--data', self.data, '--address', self.url, '--login', self.keycloak.issuer, '--frame', os.path.join(self.site, 'posts', 'frame.html'), '--port', str(self.port), '--inside'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        servers.until('the posts server', lambda: self.get('/posts', who='')[0] == 401)

    def sign_this_machine_in(self, name, db=None, machine='joes-secret-mac'):
        """With `garden posts sign-in`, and a browser on the page that it prints."""
        p = subprocess.Popen(['garden', 'posts', 'sign-in', self.url], env=dict(os.environ, GARDEN_DB=db or self.db, GARDEN_MACHINE=machine), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        said = ''
        for line in p.stdout:
            said += line
            page = re.search(r'https?://\S+user_code=\S+', line)
            if page:
                servers.sign_in_page(page[0], name, name)
        assert p.wait(60) == 0 and 'Signed in at %s as %s.' % (self.url, name) in said, said
        return said

    def cookie_of(self, name):
        """What a browser has once somebody signed in on the site: gone through Keycloak's own pages."""
        if name not in self.cookies:
            jar = http.cookiejar.CookieJar(http.cookiejar.DefaultCookiePolicy(secure_protocols=('https', 'http')))
            o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            import html
            page = servers.fetch(self.url + '/posts/sign-in?to=/posts', opener=o)
            to = html.unescape(re.search(r'action="([^"]*)"', page)[1])
            page = servers.fetch(to, urllib.parse.urlencode({'username': name, 'password': name}).encode(), opener=o)
            assert '<span>%s</span>' % name in page, page[:600]
            self.cookies[name] = next('%s=%s' % (c.name, c.value) for c in jar if c.name == 'garden')
        return self.cookies[name]

    @keyword
    def stop_posts(self):
        if self.agent:
            self.agent.end()
        if self.server:
            self.server.kill()
            self.server.wait()
        if self.chrome:
            self.chrome.close()
        self.agent = self.server = self.chrome = None
        for d in self.devices:
            d.stop()

    @keyword
    def put_devices_away(self):
        self.stop_posts()
        for d in self.devices:
            d.close()
        self.devices = []
        if self.keycloak:
            self.keycloak.stop()

    def get(self, path, key='', cookie='', method='GET', body=None, who='joe', **more):
        """Asks the server, as a browser or anything else would: one where `who` is signed in, unless it has a key or a cookie of
        its own. The number, the headers and the bytes."""
        h = {k.replace('_', '-'): v for k, v in more.items()}
        cookie = cookie or (self.cookie_of(who) if who and not key and path.startswith('/posts') else '')
        if key:
            h['Authorization'] = 'Bearer ' + key
        if cookie:
            h['Cookie'] = cookie
        r = urllib.request.Request(path if path.startswith('http') else self.url + path, method=method, headers=h, data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.build_opener(Stay).open(r, timeout=20) as a:
                return a.status, a.headers, a.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()
        except OSError:
            return 0, {}, b''

    def _keys(self, db=None):
        with open((db or self.db) + '.posts/site.json') as f:
            return json.load(f)

    def _all(self):
        status, _, text = self.get('/posts/api', self._keys()['key'])
        assert status == 200, text
        return json.loads(text)

    def _preview(self, id=None):
        all = self._all()['previews']
        return next(p for p in all if id in (None, p['preview']['id']))

    def _do(self, id, do, agent=False, want=200, **more):
        """One change, as a device sends it."""
        version = more.pop('version', None) or self._preview(id)['preview']['version']
        status, _, text = self.get('/posts/api/previews/' + id, self._keys()['agent' if agent else 'key'], method='POST', body=dict(more, do=do, version=version))
        assert status == want, '%s: %s %s' % (do, status, text)
        return json.loads(text)

    def _publish(self, id, agent=False, want=200, version=None):
        status, _, text = self.get('/posts/api/previews/%s/publish' % id, self._keys()['agent' if agent else 'key'], method='POST', body={'version': version or self._preview(id)['preview']['version']})
        assert status == want, '%s %s' % (status, text)
        return json.loads(text)

    def _nothing_is_public(self):
        status, _, text = self.get('/posts')
        assert status == 200 and b'Nothing is published yet' in text, text
        assert not os.path.isdir(self.data + '/posts') or os.listdir(self.data + '/posts') == []

    def _made(self, of='card', **more):
        """A preview that an agent made."""
        said = self.agent.call('promote_result', of=of, **more)
        return re.search(r'Preview (\w+)', said)[1]

    def _clean(self, of='shelf', **more):
        """One with nothing marked, which somebody looked through."""
        id = self._made(of, **more)
        for m in self._preview(id)['marks']:
            self._do(id, 'fine', mark=m['id'])
        self._do(id, 'review')
        return id

    # --- the apps

    def _device(self, kind):
        """An app with the shop's data, signed in at the site as Joe."""
        for d in self.devices:
            if d.kind == kind:
                break
        else:
            d = device.of(kind, BuiltIn().get_variable_value('${%s}' % ('PHONE_APP' if kind == 'phone' else 'OPEN')))
            d.kind = kind
            self.devices.append(d)
        d.stop()
        for n in ('garden.db', 'garden.db-wal', 'garden.db-shm'):
            if os.path.exists(os.path.join(d.folder, n)):
                os.remove(os.path.join(d.folder, n))
        for n in ('files', 'garden.db.posts'):
            shutil.rmtree(os.path.join(d.folder, n), ignore_errors=True)
        here = os.path.dirname(self.db)
        subprocess.run(['sqlite3', self.db, "vacuum into '%s'" % d.db], check=True)
        shutil.copytree(os.path.join(here, 'files'), os.path.join(d.folder, 'files'))
        if os.path.isdir(self.db + '.posts'):
            shutil.copytree(self.db + '.posts', d.db + '.posts')
        return d

    def _open(self, d, page, *more):
        """Opens the app at a page of Posts, with what the site says now: an app that has been open knows it."""
        self._run('posts', 'list', db=d.db)
        d.start(ROOT + page, *more)

    def _shot(self, d, name, *words, within=40):
        """A picture of the app once it says all of this."""
        path = os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), name + '.png')
        end, seen = time.time() + within, ''
        while True:
            d.picture(path)
            seen = words_in(path)
            lacks = [w for w in words if w.lower() not in ' '.join(seen.split()).lower()]
            if not lacks:
                break
            if time.time() > end:
                raise AssertionError('%s never says %s, but: %s' % (name, lacks, seen))
            time.sleep(1)
        logger.info('<img src="%s.png" width="%s">' % (name, 300 if d.kind == 'phone' else 900), html=True)

    def _press(self, d, page, verb, at='', who='', typed=''):
        """Opens the app at a page and presses a button there."""
        self._open(d, page, '%d %d %d' % (d.least + 1500, DEED, mark_of('%s\n%s\n%s' % (verb, at, who))), typed)

    def _chrome(self, address, name, width=1100, height=1400, scripts=True):
        """A picture of a page in Chrome, which has never been anywhere."""
        out = os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), name + '.png')
        chrome = next(c for c in servers.CHROMES if os.path.exists(c) or shutil.which(c))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            if not scripts:  # as somebody turns them off in Chrome's own settings
                os.makedirs(os.path.join(d, 'Default'))
                with open(os.path.join(d, 'Default', 'Preferences'), 'w') as f:
                    json.dump({'profile': {'default_content_setting_values': {'javascript': 2}}}, f)
            subprocess.run([chrome, '--headless', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--user-data-dir=' + d, '--window-size=%d,%d' % (width, height), '--screenshot=' + out, address], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        logger.info('<img src="%s.png" width="900">' % name, html=True)
        return words_in(out)

    # --- the use cases

    @keyword
    def a_result_becomes_a_preview_from(self, who):
        """From a ticket's page on the Mac, a use case's on the iPhone, and an agent's tool."""
        before = len(self._all()['previews'])
        if who == 'agent':
            said = self.agent.call('promote_result', of='card')
            assert 'Nothing of it is public' in said and 'show_post' in said, said
        else:
            d = self._device(who)
            of, name = (self.tickets['card'], 'People can pay by card') if who == 'mac' else ('shop/sell/pay', 'Somebody pays')
            page = 'track/' + of if who == 'mac' else of + '#results'
            # The way there from the result itself.
            first = '%d %d %d' % (d.least + 1500, PLACE, mark_of('%s/new/%s' % (ROOT, of)))
            d.start(page, first)
            self._shot(d, 'posts-%s-1-before' % who, 'Promote to Post', name, 'Make the Preview', 'Nothing is published')
            d.start(page, first + ', %d %d %d' % (d.least + 1500, DEED, mark_of('post-promote\n%s\n' % of)))
            servers.until('the preview', lambda: len(self._all()['previews']) > before and self._all()['previews'][0]['preview']['ready'], 90)
            self._shot(d, 'posts-%s-2-preview' % who, 'marks to decide about', 'Open the Preview', 'Nothing of it is published')
        now = self._all()
        assert len(now['previews']) == before + 1 and now['posts'] == [], now
        e = now['previews'][0]['preview']['entry']
        assert e['tests'][0]['passed'] and len(e['tests'][0]['media']) == 2 and now['previews'][0]['preview']['unread'] == [], e
        self._nothing_is_public()

    @keyword
    def only_who_may_publish_sees_the_preview(self):
        id = self._made()
        to = json.loads(self.get('/posts/api/previews/%s/open' % id, self._keys()['key'], method='POST')[2])['address']
        seen = self._chrome(to, 'posts-preview-browser', height=2200)
        for w in ('Preview', 'People can pay by card', 'The Shop', 'A card is taken'):
            assert w in seen, seen
        # That address worked once. A second browser, a guess, a stranger and a search engine get the same nothing.
        said = [self.get(p) for p in (to, '/posts/preview/' + id, '/posts/preview/%s/picture-1.png' % id, '/posts/preview/' + 'a' * 24)]
        for status, head, text in said:
            assert status == 404 and 'noindex' in head['X-Robots-Tag'] and b'card' not in text, (status, text)
        assert len({t for _, _, t in said}) == 1
        for key in ('', 'x' * 64, self._keys()['key'][::-1]):
            assert self.get('/posts/api/previews/' + id, key)[0] == 401
        text = self.get('/posts')[2] + b''.join(self.get(p)[2] for p in ('/posts?page=2', '/robots.txt', '/sitemap.xml', '/'))
        assert id.encode() not in text and b'People can pay' not in text
        seen = self._chrome(self.url + '/posts/preview/' + id, 'posts-preview-stranger', height=500)
        assert 'People can pay' not in seen

    @keyword
    def iphone_opens_the_preview_in_safari(self):
        id = self._preview()['preview']['id']
        d = self._device('phone')
        self._press(d, '/p/' + id, 'post-open', '%s 1' % id)
        self._shot(d, 'posts-preview-safari', 'People can pay by card', 'Preview', within=60)

    @keyword
    def everything_private_is_marked(self):
        id = self._made()
        marks = self._preview(id)['marks']
        said = self.agent.call('show_post', preview=id)
        logger.info(said)
        for where, things in (('in the text', IN_TEXT), ('in picture-1', IN_PICTURE), ('in video-1, at 0:02', IN_VIDEO)):
            for kind, what in things.items():
                # A picture's letters may be read a little wrong, as 0 for O: what it is and where has to be right.
                found = [m for m in marks if m['place'].startswith(where) and (m['text'] == what or where != 'in the text' and kind == 'Token or key' and m['text'].startswith('ghp_'))]
                assert found, '%s %s %s isn\'t marked: %s' % (kind, what, where, [(m['kind'], m['text'], m['place']) for m in marks])
                assert re.search(r'%s \S+, %s' % (kind, where), said, re.I), (kind, where, said)
        for m in marks:
            if m['file'].startswith('picture'):
                assert m['w'] > 0 and m['h'] > 0, m
        # What isn't private isn't marked.
        assert not [m for m in marks if 'cash' in m['text'] or 'morning' in m['text'] or 'Pay by' in m['text']], marks
        for kind in ('mac', 'phone'):
            d = self._device(kind)
            self._open(d, '/p/' + id)
            self._shot(d, 'posts-marks-' + kind, 'marks to decide about', 'IP address', IN_TEXT['IP address'])

    @keyword
    def what_nobody_can_check_is_said(self):
        """As a device without ffmpeg sends it: a recording with sound in it, and a picture that isn't one."""
        loud = os.path.join(self.work, 'loud.mp4')
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=gray:s=320x200:d=1', '-f', 'lavfi', '-i', 'sine=d=1', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', loud], check=True)
        key = self._keys()['key']
        entry = {'id': 'loud', 'app': 'The Shop', 'title': 'The till rings', 'tests': [{'name': 'It rings', 'passed': True, 'media': [{'file': 'video-1.mp4'}, {'file': 'picture-1.png'}]}]}
        status, _, text = self.get('/posts/api/previews', key, method='POST', body={'entry': entry, 'names': []})
        assert status in (200, 201), text
        id = json.loads(text)['preview']['id']
        def send(name, data):
            r = urllib.request.Request('%s/posts/api/previews/%s/%s?part=0&of=1' % (self.url, id, name), method='PUT', data=data, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/octet-stream'})
            assert urllib.request.urlopen(r, timeout=20).status == 204
            return self.get('/posts/api/previews/%s/%s' % (id, name), key, method='POST', body={'lines': []})
        status, _, text = send('picture-1.png', b'not a picture')
        assert status == 422, text
        # It is left out, and the others go on.
        x = self._do(id, 'leave', file='picture-1.png')
        assert x['preview']['awaits'] == ['video-1.mp4'], x
        with open(loud, 'rb') as f:
            status, _, text = send('video-1.mp4', f.read())
        x = json.loads(text)
        assert status == 200 and x['preview']['ready'] and [m['kind'] for m in x['marks']] == ['sound'], text
        self._do(id, 'review')
        self._publish(id, want=409)

    @keyword
    def what_was_kept_out_is_asked_about_again(self):
        """The same result is promoted anew: the picture that somebody kept out isn't published with it unnoticed."""
        id = self._made('shelf')
        self._do(id, 'leave', file='picture-1.png')
        self._do(id, 'review')
        self._publish(id)
        id = self._made('shelf')
        marks = self._preview(id)['marks']
        assert [m for m in marks if 'picture-1' in m['says'] and 'kept out' in m['says']], marks
        self._do(id, 'review')
        self._publish(id, want=409)
        for m in self._preview(id)['marks']:
            self._do(id, 'fine', mark=m['id'])
        self._publish(id)

    @keyword
    def each_mark_is_solved(self):
        """Hidden in the text, covered in the picture, the video left out, and one said to be fine; then it is published, and
        none of what was hidden is in any file that is public."""
        id = self._made()
        by = lambda where: [m for m in self._preview(id)['marks'] if m['place'].startswith(where)]
        mac, phone = self._device('mac'), self._device('phone')
        m = next(m for m in by('in the text') if m['text'] == IN_TEXT['IP address'])
        self._open(mac, '/p/%s/m/%s' % (id, m['id']))
        self._shot(mac, 'posts-solve-mac-mark', IN_TEXT['IP address'], 'Hide It', 'Change the Text', 'It Is Fine')
        self._press(mac, '/p/%s/m/%s' % (id, m['id']), 'post-hide', '%s 1' % id, m['id'])
        servers.until('the address being hidden', lambda: '[hidden]' in self._preview(id)['preview']['entry']['about'])
        # Changing the text in words of one's own.
        v = self._preview(id)['preview']
        line = next(i for i, l in enumerate(v['entry']['about'].split('\n'), 1) if IN_TEXT['E-mail address'] in l)
        self._press(mac, '/p/%s/t/about-%d' % (id, line), 'post-text', '%s %d' % (id, v['version']), 'about-%d' % line, 'It ran at [hidden] in /Users/ada/shop. Ask at the till.')
        servers.until('the text being changed', lambda: 'Ask at the till' in self._preview(id)['preview']['entry']['about'])
        home = by('in the text')
        assert [m['text'] for m in home] == ['/Users/ada'], home
        self._press(mac, '/p/%s/m/%s' % (id, home[0]['id']), 'post-fine', '%s %d' % (id, self._preview(id)['preview']['version']), home[0]['id'])
        servers.until('the folder being fine', lambda: not by('in the text'))
        before = self.get('/posts/api/previews/%s/picture-1.png' % id, self._keys()['key'])[2]
        # Covering a corner of a mark isn't solving it.
        m, v = by('in picture-1')[0], len(by('in picture-1'))
        self._do(id, 'cover', agent=True, file='picture-1.png', x=m['x'] + m['w'] - 1, y=m['y'] + m['h'] - 1, w=1, h=1)
        assert len(by('in picture-1')) == v and m['text'] in [x['text'] for x in by('in picture-1')]
        # The picture on the iPhone, a mark at a time.
        m = by('in picture-1')[0]
        self._open(phone, '/p/%s/m/%s' % (id, m['id']))
        self._shot(phone, 'posts-solve-iphone-mark', 'Cover It', 'Leave the Picture Out', 'It Is Fine')
        while by('in picture-1'):
            m, v = by('in picture-1')[0], self._preview(id)['preview']['version']
            self._press(phone, '/p/%s/m/%s' % (id, m['id']), 'post-cover', '%s %d' % (id, v), m['id'])
            servers.until('the mark being covered', lambda: self._preview(id)['preview']['version'] > v)
        m, v = by('in video-1')[0], self._preview(id)['preview']['version']
        self._press(phone, '/p/%s/m/%s' % (id, m['id']), 'post-leave', '%s %d' % (id, v), m['id'])
        servers.until('the video being left out', lambda: not self._preview(id)['marks'])
        self._do(id, 'review')
        e = self._publish(id)
        folder = os.path.join(self.data, 'posts', e['id'])
        assert sorted(os.listdir(folder)) == ['entry.json', 'picture-1.png'], os.listdir(folder)
        after = self.get('/posts/%s/picture-1.png' % e['id'])[2]
        assert after != before and after == open(folder + '/picture-1.png', 'rb').read()
        out = BuiltIn().get_variable_value('${OUTPUT DIR}')
        for name, data in (('before', before), ('after', after)):
            with open(os.path.join(out, 'posts-covered-%s.png' % name), 'wb') as f:
                f.write(data)
        logger.info('<img src="posts-covered-after.png" width="900">', html=True)
        read = words_in(os.path.join(out, 'posts-covered-after.png'))
        assert 'cash and cards' in read and not [w for w in IN_PICTURE.values() if w in read] and 'ghp_' not in read, read
        public = self.get('/posts/' + e['id'])[2] + self.get('/posts')[2] + b''.join(open(os.path.join(folder, f), 'rb').read() for f in os.listdir(folder))
        for w in (IN_TEXT['IP address'], IN_TEXT['E-mail address'], *IN_PICTURE.values(), *IN_VIDEO.values(), 'joes-secret-mac'):
            assert w.encode() not in public, w
        for f in ('video-1.mp4',):
            assert self.get('/posts/%s/%s' % (e['id'], f))[0] == 404
        seen = self._chrome('%s/posts/%s' % (self.signed.url, e['id']), 'posts-solved-published', height=1500)
        assert '[hidden]' in seen and IN_TEXT['IP address'] not in seen, seen

    @keyword
    def an_agent_reviews_when_asked(self):
        """A person asks in the app, an agent hears of it, gets words and pictures, and what it finds stands beside Garden's marks."""
        id = self._made()
        mac = self._device('mac')
        self._press(mac, '/p/' + id, 'post-ask', '%s 1' % id)
        servers.until('the question', lambda: self._preview(id)['preview']['asked'])
        said = self.agent.call('status')
        assert 'joe asks an agent to review' in said and id in said, said[-600:]
        self.agent.asked += 1
        self.agent._say('tools/call', id=self.agent.asked, params={'name': 'show_post', 'arguments': {'preview': id}})
        content = json.loads(next(self.agent.p.stdout))['result']['content']
        images = [c for c in content if c['type'] == 'image']
        words = '\n'.join(c.get('text', '') for c in content)
        # The screenshot and eight stills of the recording.
        assert len(images) == 9 and 'A new button, Pay by card.' in words and IN_TEXT['IP address'] in words, (len(images), words)
        path = os.path.join(self.work, 'agent-sees.png')
        with open(path, 'wb') as f:
            f.write(base64.b64decode(images[0]['data']))
        assert 'cash and cards' in words_in(path)
        n = len(self._preview(id)['marks'])
        said = self.agent.call('review_post', preview=id, version=1, findings=[{'says': 'The price of cards is a secret until spring', 'text': 'Pay by card'}, {'says': 'This is the real till', 'file': 'picture-1.png', 'x': 0, 'y': 0, 'w': 9000, 'h': 1500}])
        marks = self._preview(id)['marks']
        assert len(marks) == n + 2 and [m['by'] for m in marks[-2:]] == ["joe's agent"] * 2 and not self._preview(id)['preview']['asked'], marks
        self._open(mac, '/p/%s/m/%s' % (id, marks[-2]['id']))
        self._shot(mac, 'posts-review-finding', 'The price of cards is a secret until spring', "found by joe's agent", 'Hide It')
        phone = self._device('phone')
        self._open(phone, '/p/' + id)
        self._shot(phone, 'posts-review-iphone', '%d marks to decide about' % (n + 2))

    @keyword
    def nothing_open_or_unseen_is_published(self):
        id = self._made('shelf', about='It ran at 203.0.113.7.')
        mark = self._preview(id)['marks'][0]['id']
        said = [self._publish(id, want=409)]
        self._do(id, 'hide', mark=mark)
        said.append(self._publish(id, want=409))
        self._do(id, 'review')
        self._do(id, 'text', place='title', text='The shelf, in a list')
        # Looked through, then changed: it has to be looked through again. And the one that was seen is another.
        said.append(self._publish(id, want=409))
        self._do(id, 'review')
        said.append(self._publish(id, version=2, want=409))
        try:  # a finding about words that aren't there could never be solved
            refused = self.agent.call('review_post', preview=id, version=3, findings=[{'says': 'A name', 'text': 'words that are nowhere'}])
        except AssertionError as e:
            refused = str(e)
        assert "isn't in the post's texts exactly so" in refused, refused
        self.agent.call('review_post', preview=id, version=3, findings=[{'says': 'Is this finished?'}])
        said.append(self._publish(id, want=409))
        self._nothing_is_public()
        for f in self._preview(id)['marks']:
            self._do(id, 'fine', mark=f['id'])
        seen = self._preview(id)['preview']
        picture = self.get('/posts/api/previews/%s/picture-1.png' % id, self._keys()['key'])[2]
        e = self._publish(id)
        for k in ('title', 'about', 'tests', 'app', 'commit'):
            assert e[k] == seen['entry'][k], k
        assert self.get('/posts/%s/picture-1.png' % e['id'])[2] == picture
        said = [s['error'] for s in said]
        assert '1 mark is still open' in said[0] and 'nobody has looked' in said[1] and 'nobody has looked' in said[2] and 'changed since you saw' in said[3] and 'still open' in said[4], said
        servers.picture('What can\'t be published, and why', [(w, s) for w, s in zip(('A mark is open', 'Nobody looked through it', 'It was changed after that', 'Another version was seen', 'An agent found something'), said)], 'posts-refused')

    @keyword
    def a_person_publishes_or_lets_an_agent(self):
        first, second = self._clean('shelf'), self._clean('card')
        mac = self._device('mac')
        self._open(mac, '/p/' + first)
        self._shot(mac, 'posts-publish-before', 'Ready to publish', 'Publish', 'joe looked through it')
        self._press(mac, '/p/' + first, 'post-publish', '%s %d' % (first, self._preview(first)['preview']['version']))
        servers.until('the post', lambda: len(self._all()['posts']) == 1)
        self._shot(mac, 'posts-publish-after', 'Published by joe on', 'Open the Post', 'Take Down')
        v = self._preview(second)['preview']['version']
        ask = lambda: self.agent.call('publish_post', preview=second, version=v)
        try:
            ask()
        except AssertionError as e:
            assert 'a person has to publish it' in str(e), e
        else:
            raise AssertionError('an agent published what nobody allowed')
        # An agent can't allow itself, nor say that a mark is fine.
        self._do(second, 'allow', agent=True, want=403)
        self._do(second, 'fine', agent=True, want=403, mark='x')
        phone = self._device('phone')
        self._press(phone, '/p/' + second, 'post-allow', '%s %d' % (second, v))
        servers.until('the leave', lambda: self._preview(second)['preview']['allowed_by'])
        self._shot(phone, 'posts-publish-allowed', 'lets an agent publish this post')
        # What was allowed is what Joe saw. Once the agent changes it, a person has to allow it again.
        self._do(second, 'text', agent=True, place='title', text='People can pay by card, soon')
        self._do(second, 'review', agent=True)
        self._publish(second, agent=True, want=403)
        v = self._preview(second)['preview']['version']
        self._do(second, 'allow')
        assert '/posts/' in ask()
        posts = self._all()['posts']
        day = time.strftime('%Y-%m-%d', time.gmtime())
        assert [(p['by'], p['posted'][:10]) for p in posts] == [("joe's agent", day), ('joe', day)], posts
        # What was allowed was that post alone.
        third = self._clean('shelf', title='Another')
        self._publish(third, agent=True, want=403)
        seen = self._chrome(self.signed.url + '/posts', 'posts-who-and-when')
        assert "joe's agent" in seen.replace('’', "'"), seen

    @keyword
    def posts_are_readable_without_scripts(self):
        id = self._clean('card')
        e = self._publish(id)
        seen = self._chrome('%s/posts/%s' % (self.signed.url, e['id']), 'posts-no-scripts', height=1800, scripts=False)
        for w in ('People can pay by card', 'A new button, Pay by card', 'A card is taken', 'by joe'):
            assert w in seen, seen
        # The one script is the site's own, for light and dark.
        status, head, text = self.get('/posts/' + e['id'])
        scripts = re.findall(r'<script[^>]*>', text.decode())
        assert status == 200 and len(scripts) == 1 and re.search(r'src="/assets/theme[^"]*[.]js"', scripts[0]), scripts
        # A video can be looked at from any moment, as Safari wants it.
        status, head, part = self.get('/posts/%s/video-1.mp4' % e['id'], Range='bytes=100-199')
        assert status == 206 and len(part) == 100 and head['Content-Range'].startswith('bytes 100-199/'), head
        whole = self.get('/posts/%s/video-1.mp4' % e['id'])[2]
        assert b'joes-secret-mac' not in whole and whole[100:200] == part
        # What somebody writes stays words, whatever it looks like.
        id = self._clean('shelf', title='<script>alert(1)</script>', about='<img src=x onerror=alert(1)> [click](javascript:alert(1))')
        text = self.get('/posts/' + self._publish(id)['id'])[2].decode()
        assert text.count('<script') == 1 and '<script>alert' not in text and '<img src=x' not in text and 'href="javascript' not in text, text

    @keyword
    def a_refresh_shows_the_newest_of_everybody(self):
        self._publish(self._clean('shelf'))
        one = self._chrome(self.signed.url + '/posts', 'posts-newest-1')
        assert 'People can pay' not in one
        # Ann publishes too, from a device of their own.
        with self.at_anns():
            self._publish(self._clean('card'))
        # The same page, asked for again: nothing was built and nothing was started anew.
        text = self.get('/posts')[2].decode()
        posts = text.split('<article ')[1:]
        assert [('People can pay by card' in p, 'by ann' in p, 'by joe' in p) for p in posts] == [(True, True, False), (False, False, True)], text
        seen = self._chrome(self.signed.url + '/posts', 'posts-newest-2')
        assert seen.index('People can pay by card') < seen.index('See what is on the shelf'), seen
        assert 'no-store' in self.get('/posts')[1]['Cache-Control']

    @keyword
    def a_post_is_corrected_and_taken_down(self):
        self._publish(self._clean('shelf'))
        e = self._publish(self._clean('card'))
        at, mac = '/posts/' + e['id'], self._device('mac')
        self._open(mac, '/o/' + e['id'])
        self._shot(mac, 'posts-correct-mac', 'Correct It', 'Take Down', 'Published by joe')
        self._press(mac, '/o/' + e['id'], 'post-correct', e['id'])
        id = servers.until('the correction', lambda: [p for p in self._all()['previews'] if p['preview']['corrects'] == e['id']])[0]['preview']['id']
        assert self._preview(id)['marks'] == [], 'what was decided before is asked again'
        self._do(id, 'text', place='title', text='Pay by card, corrected')
        self._do(id, 'leave', file='video-1.mp4')
        before = self.get(at)[2].decode()
        assert 'by card, corrected' not in before, before[-3000:]
        assert self.get(at + '/video-1.mp4')[0] == 200, 'the video is gone before the correction is published'
        self._do(id, 'review')
        self._publish(id)
        text = self.get(at)[2].decode()
        assert 'Pay by card, corrected' in text and 'corrected on' in text, text[-3000:]
        assert self.get(at + '/video-1.mp4')[0] == 404, 'the video that was left out is still there'
        assert [p['id'] for p in self._all()['posts']][0] == e['id'], 'the correction lost its place'
        phone = self._device('phone')
        self._open(phone, '/o/%s/down' % e['id'])
        self._shot(phone, 'posts-down-iphone', 'Take it down', 'pictures and videos')
        self._press(phone, '/o/%s/down' % e['id'], 'post-down', e['id'])
        servers.until('the post being gone', lambda: self.get(at)[0] == 404)
        assert self.get(at + '/picture-1.png')[0] == 404 and b'Pay by card' not in self.get('/posts')[2] and b'shelf' in self.get('/posts')[2]
        left = [os.path.join(d, f) for d, _, files in os.walk(self.data) for f in files if e['id'] in d or e['id'] in f]
        assert left == [], left

    @contextlib.contextmanager
    def at_anns(self):
        """Ann's own machine, signed in there, for as long as this lasts."""
        db = os.path.join(self.work, 'ann', 'garden.db')
        if not os.path.exists(db + '.posts/site.json') or self._keys(db)['home'] != self.url or self.get('/posts/api', self._keys(db)['key'])[0] != 200:
            shutil.rmtree(os.path.dirname(db), ignore_errors=True)
            shutil.copytree(os.path.dirname(self.db), os.path.dirname(db), ignore=shutil.ignore_patterns('*.posts', 'robot', 'runs'))
            self.sign_this_machine_in('ann', db, 'anns-mac')
        mine, self.db, joe, self.agent = self.db, db, self.agent, Session(self.shop, db, 'anns-mac')
        try:
            yield self._keys()
        finally:
            self.agent.end()
            self.db, self.agent = mine, joe

    @keyword
    def only_who_is_let_in_publishes(self):
        """Without a login, with one that was made up, and with that of somebody whom the site's owner stopped, the server
        itself refuses."""
        said = self._run('posts', 'list', db=os.path.join(self.work, 'eve.db'), ok=False)
        id = self._clean('shelf')
        for key in ('', 'eve' * 20, 'e' * 64):
            for path, body in (('previews/%s/publish' % id, {'version': 1}), ('previews', {'entry': {'id': 'eve', 'title': 'Hello'}}), ('previews/' + id, {'do': 'allow', 'version': 1}), ('posts/x/correct', {})):
                assert self.get('/posts/api/' + path, key, method='POST', body=body, who='')[0] == 401, path
        # A login that Keycloak didn't give to this site is none.
        assert self.get('/posts/api/sign-in', method='POST', body={'login': 'made up', 'device': 'eves-mac'}, who='')[0] == 403
        had, cookie = self._keys(), self.cookie_of('joe')
        people = self._run('posts', 'people', '--data', self.data)
        for f in ('people.json', 'logins.json'):
            kept = open(os.path.join(self.data, f)).read()
            assert not [k for k in (had['key'], had['agent'], cookie.split('=')[1]) if k in kept], 'the server keeps the keys themselves'
            assert oct(os.stat(os.path.join(self.data, f)).st_mode)[-2:] == '00', f
        assert oct(os.stat(self.db + '.posts').st_mode)[-3:] == '700'
        # An app that was open all along, with the preview ready on its screen.
        mac = self._device('mac')
        self._run('posts', 'list', db=mac.db)
        gone = self._run('posts', 'stop', 'joe', '--data', self.data)
        for k in ('key', 'agent'):
            assert self.get('/posts/api', had[k])[0] == 401
            assert self.get('/posts/api/previews/%s/publish' % id, had[k], method='POST', body={'version': 1})[0] == 401
        assert self.get('/posts', cookie=cookie)[0] == 401
        assert b'Nothing is published yet' in self.get('/posts', who='ann')[2]
        mac.start(ROOT + '/p/' + id, '%d %d %d' % (mac.least, DEED, mark_of('post-publish\n%s 1\n' % id)))
        self._shot(mac, 'posts-people-refused', 'signed in here any more')
        assert b'Nothing is published yet' in self.get('/posts', who='ann')[2]
        # Keycloak still knows them. The site doesn't let them in until its owner does.
        self.cookies.pop('joe')
        try:
            self.sign_this_machine_in('joe', os.path.join(self.work, 'again.db'))
        except AssertionError as e:
            again = str(e)
        else:
            raise AssertionError('somebody who was stopped signed in again')
        assert 'stopped' in again, again
        self._run('posts', 'resume', 'joe', '--data', self.data)
        self.sign_this_machine_in('joe')
        self._publish(id)
        servers.picture('Who may publish', [('garden posts people', people), ('garden posts stop joe', gone), ('Signing in again', again.strip().splitlines()[-1]), ('Who never signed in', said)], 'posts-people')

    @keyword
    def nothing_can_be_read_without_signing_in(self):
        """Every address of the posts, and of what isn't there, gives a stranger the same page; the rest of the site stays open."""
        e = self._publish(self._clean('card'))
        id = self._made('shelf')
        at = '/posts/' + e['id']
        inside = [('/posts', b'People can pay by card'), (at, b'A card is taken'), (at + '/picture-1.png', b'PNG'), (at + '/video-1.mp4', b'ftyp')]
        for path, has in inside:
            status, head, text = self.get(path)
            assert status == 200 and has in text and head['Cache-Control'] == 'private, no-store', path
        pages = ['/posts', '/posts?page=2', '/posts?show=release', at, '/posts/nothing', '/posts/frame.html', '/posts/' + 'a' * 300]
        files = [at + '/picture-1.png', at + '/video-1.mp4', at + '/entry.json', '/posts/nothing/picture-1.png', at + '/../' + e['id'] + '/picture-1.png', at + '/%2e%2e/people.json']
        for cookie in ('', 'garden=' + 'a' * 64, '__Host-garden=' + self.cookie_of('joe').split('=')[1], 'garden_preview=' + 'b' * 64):
            looks = set()
            for path in pages + files:
                for method in ('GET', 'HEAD'):
                    status, head, text = self.get(path, cookie=cookie, method=method, who='')
                    assert status in (401, 404) and not [w for w in (b'by card', b'the shelf', b'by joe', b'The Shop', b'PNG', b'ftyp') if w in re.sub(rb'to=[^"]*', b'', text)], (path, status, text[-500:])
                    if method == 'GET' and path in pages:
                        looks.add((status, re.sub(rb'to=[^"]*', b'', text)))
            assert len(looks) == 1, 'an address says whether something is there'
        assert self.get('/posts/preview/' + id)[0] == 404, 'a preview can be read without the visit that Garden begins'
        assert self.get('/posts/api', who='')[0] == 401
        for path in ('/', '/docs/', '/docs/posts/', '/blog/'):
            status, _, text = self.get(path, who='')
            assert status == 200 and b'People can pay' not in text, path
        self.chrome = Chrome()
        self.chrome.go(self.url + at)
        assert 'Sign in to see results' in self.chrome.words() and 'by card' not in self.chrome.words()
        self._seen('posts-closed')

    def _seen(self, name, whole=True):
        self.chrome.shot(os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), name + '.png'), whole)
        logger.info('<img src="%s.png" width="%d">' % (name, 300 if self.chrome.width < 600 else 900), html=True)

    def _enter(self, name):
        """Keycloak's own page, as somebody fills it in."""
        servers.until('Keycloak\'s page', lambda: self.chrome.js('!!document.querySelector("#username")'))
        assert self.chrome.where().startswith(self.keycloak.base), self.chrome.where()
        self.chrome.type('#username', name), self.chrome.type('#password', name)
        self.chrome.press('#kc-login')

    def _at(self, path, *words):
        def there():
            c = self.chrome.ready()
            return c.where() == self.url + path and all(w in c.words() for w in words)
        servers.until('%s with %s' % (path, words), there)

    @keyword
    def somebody_signs_in_and_out_on_the_site(self):
        """In Chrome: to the post that they wanted, and out again, here and at Keycloak. And whoever isn't let in any more."""
        e = self._publish(self._clean('card'))
        at = '/posts/' + e['id']
        self.chrome = c = Chrome()
        c.go(self.url + at).press('Sign in')
        self._enter('ann')
        self._at(at, 'People can pay by card', 'ann')
        self._seen('posts-signed-in')
        mine = {x['name']: x for x in c.ask('Network.getCookies')['cookies']}['garden']
        assert mine['httpOnly'] and mine['sameSite'] == 'Lax' and mine['value'] not in open(self.data + '/logins.json').read(), mine
        c.press('Results')
        self._at('/posts', 'Results and releases', 'People can pay by card')
        c.press('Sign out')
        self._at('/posts', 'Sign in to see results')
        assert self.get(at, cookie='garden=' + mine['value'], who='')[0] == 401, 'the old cookie still lets somebody in'
        # Keycloak forgot the browser too: it asks again.
        c.press('Sign in')
        self._enter('eve')
        self._at('/posts', 'People can pay by card', 'eve')
        # Where somebody is led on to after signing in is a page of the posts, whatever the address says.
        for bad in ('https://evil.example', '//evil.example', '/docs/', '/posts/../docs/', '/posts/sign-out'):
            _, head, _ = self.get('/posts/sign-in?to=' + urllib.parse.quote(bad, safe=''), who='eve')
            assert head['Location'] == '/posts', (bad, head['Location'])
        # A sign-in that began in another browser isn't taken.
        status, head, _ = self.get('/posts/sign-in?to=/posts', who='')
        state = urllib.parse.parse_qs(urllib.parse.urlsplit(head['Location']).query)['state'][0]
        assert status == 303 and self.get('/posts/signed-in?state=%s&code=x' % state, who='')[0] == 400
        # Somebody takes Eve's account away in Keycloak.
        user = json.loads(self.keycloak.admin('GET', '/users?username=eve&exact=true'))[0]
        self.keycloak.admin('PUT', '/users/' + user['id'], dict(user, enabled=False))
        try:
            servers.until('Eve to be out', lambda: 'Sign in to see results' in c.go(self.url + at).words(), seconds=10)
            self._seen('posts-not-any-more')
            c.press('Sign in')
            servers.until('Keycloak\'s page', lambda: c.ready().where().startswith(self.keycloak.base))
        finally:
            self.keycloak.admin('PUT', '/users/' + user['id'], dict(user, enabled=True))
        # While Keycloak can't be asked, nobody is let in, and nobody is signed out.
        joe = self.cookie_of('joe')
        servers.until('Joe to be in', lambda: self.get('/posts')[0] == 200)
        os.killpg(self.keycloak.p.pid, signal.SIGSTOP)
        try:
            time.sleep(6)
            status, _, text = self.get('/posts', cookie=joe)
            assert status == 503 and b'People can pay' not in text, (status, text)
        finally:
            os.killpg(self.keycloak.p.pid, signal.SIGCONT)
        servers.until('Joe to be in again', lambda: self.get('/posts', cookie=joe)[0] == 200)

    @keyword
    def somebody_signs_in_and_publishes_from(self, kind):
        """In the app, with the page that it opens in a browser, and then a post from there: no code, and nothing that the
        site's owner has to do."""
        name = 'ann' if kind == 'mac' else 'eve'
        d = self._device(kind)
        shutil.rmtree(d.db + '.posts', ignore_errors=True)
        d.start(ROOT)
        self._shot(d, 'posts-%s-sign-in-1' % kind, 'Results and Releases', 'Sign In')
        d.start(ROOT, '%d %d %d' % (d.least + 1500, DEED, mark_of('post-join\n\n')), self.url)
        waits = d.db + '.posts/waiting.json'
        page = json.loads(servers.until('the page to sign in on', lambda: open(waits).read(), 60))['page']
        if kind == 'phone':  # the page is in Safari, over the app, which goes on waiting
            self._shot(d, 'posts-phone-sign-in-page', 'Sign in to your account')
            d.start(ROOT)
        self._shot(d, 'posts-%s-sign-in-2' % kind, 'Sign in on the page', 'Stop Waiting')
        assert page.startswith(self.keycloak.base), page
        servers.sign_in_page(page, name, name)
        servers.until('the app being signed in', lambda: os.path.exists(d.db + '.posts/site.json') and not os.path.exists(waits), 60)
        if kind == 'phone':  # somebody comes back from Safari
            d.start(ROOT)
        self._shot(d, 'posts-%s-sign-in-3' % kind, 'signed in as ' + name, 'Previews')
        mine, self.db = self.db, d.db
        try:
            of = self.tickets['shelf']
            d.start('track/' + of, '%d %d %d' % (d.least + 1500, PLACE, mark_of('%s/new/%s' % (ROOT, of))) + ', %d %d %d' % (d.least + 1500, DEED, mark_of('post-promote\n%s\n' % of)))
            id = servers.until('the preview', lambda: [p for p in self._all()['previews'] if p['preview']['ready']], 90)[0]['preview']['id']
            for m in self._preview(id)['marks']:
                self._do(id, 'fine', mark=m['id'])
            self._press(d, '/p/' + id, 'post-review', '%s %d' % (id, self._preview(id)['preview']['version']))
            servers.until('that it was looked through', lambda: self._preview(id)['preview']['reviewed'])
            self._press(d, '/p/' + id, 'post-publish', '%s %d' % (id, self._preview(id)['preview']['version']))
            servers.until('the post', lambda: [p for p in self._all()['posts'] if p['by'] == name], 60)
            self._shot(d, 'posts-%s-sign-in-4' % kind, 'Published by %s on' % name)
        finally:
            self.db = mine
        assert ('by ' + name).encode() in self.get('/posts')[2]
        d.stop()

    @keyword
    def results_and_releases_are_one_list(self):
        """Newest first, each with who, when, which application and which of the two it is. Somebody else's new one is there
        when the page is asked for again."""
        self._publish(self._clean('card'))
        self.chrome = c = Chrome()
        c.go(self.signed.url + '/posts')
        assert 'Kiosk' not in c.words()
        with self.at_anns():
            self._publish(self._clean('release:kiosk/1.0.0'))
        self._publish(self._clean('shelf'))
        c.go(self.signed.url + '/posts')
        day = '%d %s' % (time.gmtime().tm_mday, time.strftime('%B %Y', time.gmtime()))
        seen = json.loads(c.js('JSON.stringify([...document.querySelectorAll("article")].map(a => a.innerText))'))
        logger.info('\n\n'.join(seen))
        for text, words in zip(seen, (('Result', 'The Shop', 'by joe', 'See what is on the shelf'), ('Release', 'The Kiosk', 'by ann', '1.0.0'), ('Result', 'The Shop', 'by joe', 'People can pay by card'))):
            assert not [w for w in words + (day,) if w.lower() not in text.lower()], (words, day, text)
        assert len(seen) == 3
        self._seen('posts-list-computer')
        for show, has, lacks in (('Releases', 'The Kiosk', 'People can pay'), ('Results', 'People can pay', 'The Kiosk')):
            c.press('.filters a[href$="%s"]' % show.lower()[:-1]), c.ready()
            assert has in c.words() and lacks not in c.words() and c.js('document.querySelector(".filters [aria-current]").innerText') == show, c.words()
        c.like(390, 844)
        c.go(self.signed.url + '/posts')
        self._seen('posts-list-phone')

    @keyword
    def posts_look_like_the_site(self):
        """The list, a result and a release beside a page of the docs: the same header with the same links, the same letters and
        colours from the same file, in light and in dark, as wide as a phone, a tablet and a computer."""
        result, release = self._publish(self._clean('card')), self._publish(self._clean('release:kiosk/1.0.0'))
        pages = ['/posts', '/posts/' + result['id'], '/posts/' + release['id']]
        self.chrome = c = Chrome()
        look = """(() => {
          const s = (q, ...ps) => { const e = document.querySelector(q); if (!e) return q + ' is missing'; const g = getComputedStyle(e); return ps.map(p => p + ' ' + g[p]).join('; ') };
          const box = q => { const r = document.querySelector(q).getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round).join(' ') };
          return JSON.stringify({
            files: [...document.querySelectorAll('link[rel=stylesheet], script[src]')].map(e => e.getAttribute('href') || e.getAttribute('src')),
            links: [...document.querySelectorAll('header nav a')].map(e => e.innerText + ' ' + e.getAttribute('href')).slice(0, 4),
            body: s('body', 'fontFamily', 'fontSize', 'color', 'backgroundColor', 'lineHeight'), header: s('header', 'backgroundColor', 'color', 'fontFamily', 'position', 'height'), link: s('header nav a[href*="github"]', 'color', 'fontSize', 'fontWeight'),
            h1: s('h1', 'fontFamily', 'color', 'fontWeight'), brand: box('.brand'), button: s('.theme', 'color', 'width', 'height'), footer: s('footer', 'color', 'fontSize', 'backgroundColor')}) })()"""
        for width in (390, 820, 1280):
            for dark in (False, True):
                c.like(width, 900, dark)
                want = json.loads(c.go(self.signed.url + '/docs/').js(look))
                for p in pages:
                    got = json.loads(c.go(self.signed.url + p).js(look))
                    if width == 390:  # with the name of who is signed in, a phone's header has a second line
                        got.update({k: want[k] for k in ('header', 'brand')})
                    assert got == want, (p, width, dark, {k: (got[k], want[k]) for k in want if got[k] != want[k]})
                    wide = c.js('document.documentElement.scrollWidth')
                    assert wide <= width, '%s is %d wide on %d' % (p, wide, width)
                    assert c.js('[...document.images].every(i => i.naturalWidth > 0)'), 'a picture doesn\'t show: ' + p
                    small = c.js('JSON.stringify([...document.querySelectorAll("main nav a, main .pages a, main h2 a, .downloads a")].filter(a => a.getBoundingClientRect().height < 24).map(a => a.innerText))')
                    assert small == '[]', (p, small)
                    if width != 820:
                        self._seen('posts-look-%s-%s-%s' % (('list', 'result', 'release')[pages.index(p)], 'phone' if width == 390 else 'computer', 'dark' if dark else 'light'))
        # The button for light and dark is the site's: what somebody chose on a page of the docs holds here too.
        c.like(1280, 900, False)
        c.go(self.signed.url + '/docs/').press('.theme')
        light = c.js('getComputedStyle(document.body).backgroundColor')
        c.go(self.signed.url + '/posts')
        assert c.js('document.documentElement.dataset.theme') == 'dark' and c.js('getComputedStyle(document.body).backgroundColor') == light
        c.press('.theme')
        assert c.js('document.documentElement.dataset.theme') == 'light' and c.js('getComputedStyle(document.body).backgroundColor') != light
        # A film plays, also where a browser asks for it in parts.
        c.go(self.signed.url + pages[1])
        c.js('(async () => { const v = document.querySelector("video"); v.muted = true; await v.play(); for (let n = 0; n < 50 && !(v.currentTime > 0.2); n++) await new Promise(r => setTimeout(r, 100)); if (!(v.currentTime > 0.2)) throw new Error("no film") })()')

    @keyword
    def a_release_is_posted_from(self, kind):
        """From the page of a release that is out, with its version, its notes and its downloads, through the same preview."""
        d = self._device(kind)
        first = '%d %d %d' % (d.least + 1500, PLACE, mark_of('%s/new/release:kiosk/1.0.0' % ROOT))
        page = 'releases/kiosk/1.0.0'
        d.start(page)
        self._shot(d, 'posts-release-%s-1' % kind, 'The Kiosk 1.0.0', 'Promote to Post')
        before = len(self._all()['previews'])
        d.start(page, first + ', %d %d %d' % (d.least + 1500, DEED, mark_of('post-promote\nrelease:kiosk/1.0.0\n')))
        x = servers.until('the preview', lambda: len(self._all()['previews']) > before and self._all()['previews'][0]['preview']['ready'] and self._all()['previews'][0], 90)
        self._shot(d, 'posts-release-%s-2' % kind, 'Kiosk', 'Open the Preview')
        e, id = x['preview']['entry'], x['preview']['id']
        logger.info(json.dumps(e, indent=1))
        assert e['kind'] == 'release' and e['version'] == '1.0.0' and 'receipt' in e['about'] and '1 of 1 test passed' in e['summary'] and [l['address'] for l in e['downloads']] == ['https://example.com/kiosk-1.0.0'], e
        self._nothing_is_public()
        self._publish(id, want=409)
        self._do(id, 'review')
        d.stop()
        return id

    @keyword
    def the_release_can_be_read(self, id):
        for m in self._preview(id)['marks']:
            self._do(id, 'fine', mark=m['id'])
        self._do(id, 'review')
        e = self._publish(id)
        seen = self._chrome('%s/posts/%s' % (self.signed.url, e['id']), 'posts-release-published')
        for w in ('1.0.0', 'The Kiosk', 'receipt', 'by joe', 'Release'):
            assert w in seen, seen
        text = self.get('/posts/' + e['id'])[2].decode()
        assert 'href="https://example.com/kiosk-1.0.0"' in text and '<strong>receipt</strong>' in text and '1 of 1 test passed' in text, text

    @keyword
    def nothing_is_published_unchecked(self):
        """A result and a release, each with something private in its text: refused while a mark is open, while nobody has looked
        through it, and after a change."""
        for of in ('card', 'release:kiosk/1.0.0'):
            id = self._made(of, about='It ran at 203.0.113.7.')
            marks = self._preview(id)['marks']
            assert [m for m in marks if m['text'] == '203.0.113.7'], marks
            self._publish(id, want=409), self._publish(id, agent=True, want=409)
            mac = self._device('mac')
            self._open(mac, '/p/' + id)
            self._shot(mac, 'posts-unchecked-' + of.split(':')[0], 'to decide about', '203.0.113.7')
            self._do(id, 'hide', mark=next(m for m in marks if m['text'] == '203.0.113.7')['id'])
            for m in self._preview(id)['marks']:
                self._do(id, 'fine', mark=m['id'])
            said = self._publish(id, want=409)['error']
            assert 'nobody has looked' in said, said
            self._do(id, 'review')
            self._do(id, 'text', place='title', text='Changed after that')
            self._publish(id, want=409)
            self._nothing_is_public()
            self._do(id, 'review')
            self._publish(id, agent=True, want=403)  # no person let an agent publish this one
            self._nothing_is_public()
            e = self._publish(id)
            assert b'203.0.113.7' not in self.get('/posts/' + e['id'])[2]
            self.get('/posts/api/posts/' + e['id'], self._keys()['key'], method='DELETE')

    @keyword
    def people_change_only_their_own(self):
        """Ann, signed in like Joe, can read Joe's post and do nothing to it, nor see what Joe prepares. The site's owner can
        take anything down and stop somebody."""
        joes, more = self._publish(self._clean('card')), self._clean('shelf')
        at = '/posts/' + joes['id']
        text = self.get(at)[2]
        with self.at_anns() as ann:
            assert joes['id'] in [p['id'] for p in self._all()['posts']] and self._all()['mine'] == [] and self._all()['previews'] == [], self._all()
            for k in ('key', 'agent'):
                assert self.get('/posts/api/posts/%s/correct' % joes['id'], ann[k], method='POST', body={})[0] == 403
                assert self.get('/posts/api/posts/' + joes['id'], ann[k], method='DELETE')[0] == 403
                for path, method, body in (('', 'GET', None), ('', 'POST', {'do': 'review', 'version': 1}), ('', 'DELETE', None), ('/open', 'POST', {}), ('/publish', 'POST', {'version': 1}), ('/picture-1.png', 'GET', None)):
                    assert self.get('/posts/api/previews/%s%s' % (more, path), ann[k], method=method, body=body)[0] == 404, (path, method)
            # The same ticket from Ann is a post of Ann's own, beside Joe's.
            anns = self._publish(self._clean('card', title='Cards, says Ann'))
            assert anns['id'] != joes['id'] and self._all()['mine'] == [anns['id']]
            mac = self._device('mac')
            self._open(mac, '/o/' + joes['id'])
            self._shot(mac, 'posts-not-ones-own', 'Published by joe', 'Open the Post')
            words = words_in(os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), 'posts-not-ones-own.png'))
            assert 'Take Down' not in words and 'Correct It' not in words, words
            # A button pressed all the same is refused, and says so.
            self._press(mac, '/o/' + joes['id'], 'post-down', joes['id'])
            time.sleep(3)
            # Their own they can correct and take down.
            id = json.loads(self.get('/posts/api/posts/%s/correct' % anns['id'], ann['key'], method='POST', body={})[2])['preview']['id']
            self._do(id, 'text', place='title', text='Cards, says Ann again'), self._do(id, 'review'), self._publish(id)
            assert b'says Ann again' in self.get('/posts/' + anns['id'])[2]
        assert self.get(at)[2] == text, 'somebody else changed it'
        down = self._run('posts', 'down', anns['id'], '--data', self.data)
        assert self.get('/posts/' + anns['id'])[0] == 404 and not os.path.exists(os.path.join(self.data, 'posts', anns['id']))
        stop = self._run('posts', 'stop', 'ann', '--data', self.data)
        for k in ('key', 'agent'):
            assert self.get('/posts/api/previews', ann[k], method='POST', body={'entry': {'id': 'ann', 'title': 'Hello'}})[0] == 401
        self._run('posts', 'resume', 'ann', '--data', self.data)
        servers.picture('What the site\'s owner can do', [('garden posts down', down), ('garden posts stop ann', stop)], 'posts-owner')

    @keyword
    def garden_site_is_gone(self):
        """What it could do is in the list: results and releases, corrected at their address and taken down. Its tests are those
        of the posts."""
        said = self._run('site', 'list', ok=False)
        helps = self._run('help', ok=False)
        assert 'garden posts' in helps and 'garden site' not in helps, helps
        docs = os.path.join(BuiltIn().get_variable_value('${ROOT}'), 'site', 'content')
        for d, _, files in os.walk(docs):
            for f in files:
                with open(os.path.join(d, f)) as x:
                    assert '`garden site' not in x.read(), f
        assert self.get('/docs/results-site/', who='')[0] == 404 and self.get('/docs/posts/', who='')[0] == 200
        self.chrome = Chrome()
        self.chrome.go(self.url + '/docs/posts/')
        self._seen('posts-docs')
        logger.info(said)

    @keyword
    def what_a_deploy_needs_is_written_down(self):
        """Every step and what it costs, for the person who decides. Nothing here deploys."""
        root = BuiltIn().get_variable_value('${ROOT}')
        read = lambda f: open(os.path.join(root, f)).read()
        steps, fly = read('site/fly/results/README.md'), read('site/fly/results/fly.toml')
        for w in ('garden posts client --address https://garden.joebad.com', 'POSTS_LOGIN', 'sh site/try.sh', 'sh site/deploy.sh', 'posts stop', 'a month', 'snapshot'):
            assert w in steps, w
        size, memory = re.search(r'initial_size = "(\w+)"', fly)[1], re.search(r'memory = "(\d+)mb"', fly)[1]
        assert '1 GB' in steps and size == '1gb' and memory + ' MB' in steps, (size, memory)
        # Until somebody fills in where people sign in, a deploy is the site alone: no disk, no link, no dollar more.
        assert 'POSTS_LOGIN = ""' in fly and 'mounts' not in read('site/fly/fly.toml') and '256mb' in read('site/fly/fly.toml')
        alone = os.path.join(self.work, 'site-alone')
        screen.run('target/site-build', alone, cwd=root)
        assert 'href="/posts"' not in open(alone + '/index.html').read() and 'href="/posts"' in open(self.site + '/index.html').read()
        for d, _, files in os.walk(os.path.join(root, '.github')):
            for f in files:
                assert 'flyctl' not in read(os.path.join(d, f)), 'a workflow would deploy it'
        servers.picture('Before results go online', [('site/fly/results/README.md', re.sub(r'(?m)^#+ ', '', steps)[:1800])], 'posts-deploy')

    @keyword
    def posts_outlive_the_server(self):
        """Another process with the same folder has the same posts, previews and people. One that was being corrected when the
        server stopped is there."""
        e = self._publish(self._clean('card'))
        id = self._clean('shelf')
        at = '/posts/' + e['id']
        before = [self.get(p)[2] for p in ('/posts', at, at + '/video-1.mp4')]
        self.server.kill()
        self.server.wait()
        # As it is when the machine goes down between two steps of putting a correction in its place.
        os.rename(self.data + '/posts/' + e['id'], self.data + '/posts/.old-' + e['id'])
        self._serve()
        assert [self.get(p)[2] for p in ('/posts', at, at + '/video-1.mp4')] == before
        assert self._preview(id)['preview']['id'] == id
        self._publish(id)
        assert len(self._all()['posts']) == 2

    @keyword
    def the_site_is_deployed_again(self, before):
        """The image that Fly would run, on this Mac alone: every address of the site at the commit `before` gives what it gave,
        and a post is there after a new image has taken the old one's place. Nothing is deployed anywhere."""
        here, at, old = BuiltIn().get_variable_value('${ROOT}'), os.path.join(self.work, 'site-repo'), os.path.join(self.work, 'site-before')
        shutil.rmtree(at, ignore_errors=True)
        screen.run('git', 'clone', '-q', here, at, timeout=300)
        screen.run('git', '-C', at, 'checkout', '-q', before)
        screen.run('sh', '-c', 'cd "$0" && blood pkg fetch && blood build site.main -o target/site-before && target/site-before "$1"', at, old, timeout=900)
        had = sorted(os.path.relpath(os.path.join(d, f), old) for d, _, files in os.walk(old) for f in files if f.endswith('.html') and f != '404.html')
        cpu = 'aarch64' if os.uname().machine == 'arm64' else 'x86_64'
        screen.run('sh', os.path.join(here, 'garden', 'linux.sh'), cpu, timeout=1200)
        linux, try_ = os.path.join(here, 'target', 'linux', 'garden-' + cpu), os.path.join(here, 'site', 'try.sh')
        self.stop_posts()
        front, self.url = self.url, 'http://127.0.0.1:%d' % servers.free_port()
        self.cookies = {}
        port = self.url.rsplit(':', 1)[1]
        screen.run('sh', try_, 'done')
        try:
            screen.run('sh', try_, port, linux, timeout=900)
            servers.until('the site', lambda: self.get('/posts', who='')[0] == 401, 60)
            servers.until('its Keycloak', lambda: self.get('http://127.0.0.1:%d/realms/garden' % (int(port) + 1))[0] == 200, 180)
            shutil.rmtree(self.db + '.posts', ignore_errors=True)
            self.sign_this_machine_in('joe')
            self.agent = Session(self.shop, self.db, 'joes-secret-mac')
            e = self._publish(self._clean('card'))
            post = '/posts/' + e['id']
            kept = [self.get(a)[2] for a in ('/posts', post, post + '/picture-1.png', post + '/video-1.mp4')]
            image = screen.run('docker', 'inspect', '-f', '{{.Id}}', 'garden-site-try')
            screen.run('sh', try_, port, linux, timeout=900)
            assert screen.run('docker', 'inspect', '-f', '{{.Id}}', 'garden-site-try') != image
            servers.until('the site after it', lambda: self.get('/posts')[0] == 200, 60)
            assert [self.get(a)[2] for a in ('/posts', post, post + '/picture-1.png', post + '/video-1.mp4')] == kept
            now = os.path.join(here, 'target', 'site-dist')
            assert len(had) > 15, had
            for f in had:
                route = '/' + re.sub('index.html$', '', f)
                status, head, text = self.get(route, who='')
                assert status == 200 and text == open(os.path.join(now, f), 'rb').read(), route
                assert "script-src 'self'" in head['Content-Security-Policy'] and "media-src" not in head['Content-Security-Policy'], route
                # The words are those of before, with one link more above them. Garden's own use cases, which the front page
                # lists from garden.toml, are more by now.
                words = lambda b: re.sub(r'\d+ of \d+ use cases', '', re.sub(r'\s+', ' ', re.sub('<[^>]*>', ' ', re.sub(r'(?s)<details class="cases">.*?</details>', '', b.decode())))).replace(' Results GitHub', ' GitHub')
                if not route.startswith('/docs/'):
                    assert words(text) == words(open(os.path.join(old, f), 'rb').read()), route
            assert self.get('/nothing')[0] == 404 and self.get('/posts/frame.html', who='')[0] == 401
            said = screen.run('docker', 'exec', 'garden-site-try', 'posts', 'people')
            assert 'joe: ' in said, said
            self.chrome = Chrome()
            self.chrome.go(self.url + post)
            self._seen('posts-deployed-closed')
        finally:
            self.stop_posts()
            screen.run('sh', try_, 'done')
            self.url = front
