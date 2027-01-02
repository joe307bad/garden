"""Robot keywords for posts: .garden/plans/p83r8-post-results.md. A small shop with results, a posts server of its own on this
Mac, people who press buttons in both apps, and agents with the real `garden mcp`. All that looks private is made up."""
import base64, json, os, re, shutil, subprocess, tempfile, time, urllib.error, urllib.request

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

import device, screen, servers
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


@library(scope='SUITE')
class posting:
    def __init__(self):
        self.work = self.server = self.agent = self.port = None
        self.devices = []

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
        self._git('init', '-q', '.'), self._git('add', '.'), self._git('commit', '-qm', 'one')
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
    def serve_posts(self, name):
        """A server with nothing in it. Joe's device and his agent are signed in there."""
        self.stop_posts()
        self.data = os.path.join(self.work, 'site-' + name)
        shutil.rmtree(self.data, ignore_errors=True)
        shutil.rmtree(self.db + '.posts', ignore_errors=True)
        self.port = servers.free_port()
        self.url = 'http://127.0.0.1:%d' % self.port
        self._serve()
        self.line = self._run('posts', 'allow', 'Joe', '--data', self.data, '--address', self.url)
        self._run('posts', 'join', self.line)
        self.agent = Session(self.shop, self.db, 'joes-secret-mac')

    def _serve(self):
        self.server = subprocess.Popen(['garden', 'posts', 'serve', '--data', self.data, '--address', self.url, '--port', str(self.port), '--inside', '--name', 'The shop, as it grows'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        servers.until('the posts server', lambda: self.get('/posts')[0] == 200)

    @keyword
    def stop_posts(self):
        if self.agent:
            self.agent.end()
        if self.server:
            self.server.kill()
            self.server.wait()
        self.agent = self.server = None
        for d in self.devices:
            d.stop()

    @keyword
    def put_devices_away(self):
        self.stop_posts()
        for d in self.devices:
            d.close()
        self.devices = []

    def get(self, path, key='', cookie='', method='GET', body=None, **more):
        """Asks the server, as a browser or anything else would. The number, the headers and the bytes."""
        h = {k.replace('_', '-'): v for k, v in more.items()}
        if key:
            h['Authorization'] = 'Bearer ' + key
        if cookie:
            h['Cookie'] = cookie
        r = urllib.request.Request(path if path.startswith('http') else self.url + path, method=method, headers=h, data=json.dumps(body).encode() if body is not None else None)
        class Stay(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *_):
                return None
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
        assert status == 200 and b'href="/posts/' not in text.replace(b'href="/posts/style.css"', b''), text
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
            self._shot(d, 'posts-%s-2-preview' % who, 'marks to decide about', 'Open the Preview', 'Nothing of it is public')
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
        seen = self._chrome('%s/posts/%s' % (self.url, e['id']), 'posts-solved-published', height=1500)
        assert '[hidden]' in seen and IN_TEXT['IP address'] not in seen, seen

    @keyword
    def an_agent_reviews_when_asked(self):
        """A person asks in the app, an agent hears of it, gets words and pictures, and what it finds stands beside Garden's marks."""
        id = self._made()
        mac = self._device('mac')
        self._press(mac, '/p/' + id, 'post-ask', '%s 1' % id)
        servers.until('the question', lambda: self._preview(id)['preview']['asked'])
        said = self.agent.call('status')
        assert 'Joe asks an agent to review' in said and id in said, said[-600:]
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
        assert len(marks) == n + 2 and [m['by'] for m in marks[-2:]] == ["Joe's agent"] * 2 and not self._preview(id)['preview']['asked'], marks
        self._open(mac, '/p/%s/m/%s' % (id, marks[-2]['id']))
        self._shot(mac, 'posts-review-finding', 'The price of cards is a secret until spring', "found by Joe's agent", 'Hide It')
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
        self._shot(mac, 'posts-publish-before', 'Ready to publish', 'Publish', 'Joe looked through it')
        self._press(mac, '/p/' + first, 'post-publish', '%s %d' % (first, self._preview(first)['preview']['version']))
        servers.until('the post', lambda: len(self._all()['posts']) == 1)
        self._shot(mac, 'posts-publish-after', 'Published by Joe on', 'Open the Post', 'Take Down')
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
        assert [(p['by'], p['posted'][:10]) for p in posts] == [("Joe's agent", day), ('Joe', day)], posts
        # What was allowed was that post alone.
        third = self._clean('shelf', title='Another')
        self._publish(third, agent=True, want=403)
        seen = self._chrome(self.url + '/posts', 'posts-who-and-when')
        assert "Joe's agent" in seen.replace('’', "'"), seen

    @keyword
    def the_site_is_readable_without_scripts(self):
        id = self._clean('card')
        e = self._publish(id)
        seen = self._chrome('%s/posts/%s' % (self.url, e['id']), 'posts-no-scripts', height=1800, scripts=False)
        for w in ('People can pay by card', 'A new button, Pay by card', 'A card is taken', 'Published by Joe'):
            assert w in seen, seen
        status, head, text = self.get('/posts/' + e['id'])
        text = text.decode()
        assert '<script' not in text and status == 200
        meta = dict(re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]*)"', text))
        assert meta['og:title'] == 'People can pay by card' and meta['og:site_name'] == 'The shop, as it grows' and meta['og:image'] == '%s/posts/%s/picture-1.png' % (self.url, e['id']) and meta['og:url'] == '%s/posts/%s' % (self.url, e['id']), meta
        status, head, image = self.get(meta['og:image'])
        assert status == 200 and head['Content-Type'] == 'image/png' and image[:4] == b'\x89PNG'
        # A video can be looked at from any moment, as Safari wants it.
        status, head, part = self.get('/posts/%s/video-1.mp4' % e['id'], Range='bytes=100-199')
        assert status == 206 and len(part) == 100 and head['Content-Range'].startswith('bytes 100-199/'), head
        whole = self.get('/posts/%s/video-1.mp4' % e['id'])[2]
        assert b'joes-secret-mac' not in whole and whole[100:200] == part
        # What somebody writes stays words, whatever it looks like.
        id = self._clean('shelf', title='<script>alert(1)</script>', about='<img src=x onerror=alert(1)> [click](javascript:alert(1))')
        text = self.get('/posts/' + self._publish(id)['id'])[2].decode()
        assert '<script' not in text and '<img src=x' not in text and 'href="javascript' not in text, text

    @keyword
    def a_refresh_shows_the_newest_of_everybody(self):
        self._publish(self._clean('shelf'))
        one = self._chrome(self.url + '/posts', 'posts-newest-1')
        assert 'People can pay' not in one
        # Ann publishes too, from a device of her own.
        ann = os.path.join(self.work, 'ann', 'garden.db')
        shutil.rmtree(os.path.dirname(ann), ignore_errors=True)
        shutil.copytree(os.path.dirname(self.db), os.path.dirname(ann), ignore=shutil.ignore_patterns('*.posts', 'robot', 'runs'))
        self._run('posts', 'join', self._run('posts', 'allow', 'Ann', '--data', self.data), db=ann)
        hers = Session(self.shop, ann, 'anns-mac')
        joe, self.agent, mine, self.db = self.agent, hers, self.db, ann
        try:
            self._publish(self._clean('card'))
        finally:
            hers.end()
            self.agent, self.db = joe, mine
        # The same page, asked for again: nothing was built and nothing was started anew.
        text = self.get('/posts')[2].decode()
        posts = text.split('<li id=')[1:]
        assert [('People can pay by card' in p, 'by Ann' in p, 'by Joe' in p) for p in posts] == [(True, True, False), (False, False, True)], text
        seen = self._chrome(self.url + '/posts', 'posts-newest-2')
        assert seen.index('People can pay by card') < seen.index('See what is on the shelf'), seen
        assert 'no-cache' in self.get('/posts')[1]['Cache-Control']

    @keyword
    def a_post_is_corrected_and_taken_down(self):
        self._publish(self._clean('shelf'))
        e = self._publish(self._clean('card'))
        at, mac = '/posts/' + e['id'], self._device('mac')
        self._open(mac, '/o/' + e['id'])
        self._shot(mac, 'posts-correct-mac', 'Correct It', 'Take Down', 'Published by Joe')
        self._press(mac, '/o/' + e['id'], 'post-correct', e['id'])
        id = servers.until('the correction', lambda: [p for p in self._all()['previews'] if p['preview']['corrects'] == e['id']])[0]['preview']['id']
        assert self._preview(id)['marks'] == [], 'what was decided before is asked again'
        self._do(id, 'text', place='title', text='Pay by card, corrected')
        self._do(id, 'leave', file='video-1.mp4')
        assert b'corrected' not in self.get(at)[2] and self.get(at + '/video-1.mp4')[0] == 200
        self._do(id, 'review')
        self._publish(id)
        text = self.get(at)[2].decode()
        assert 'Pay by card, corrected' in text and 'Corrected on' in text and self.get(at + '/video-1.mp4')[0] == 404
        assert [p['id'] for p in self._all()['posts']][0] == e['id'], 'the correction lost its place'
        phone = self._device('phone')
        self._open(phone, '/o/%s/down' % e['id'])
        self._shot(phone, 'posts-down-iphone', 'Take it down', 'pictures and videos')
        self._press(phone, '/o/%s/down' % e['id'], 'post-down', e['id'])
        servers.until('the post being gone', lambda: self.get(at)[0] == 404)
        assert self.get(at + '/picture-1.png')[0] == 404 and b'Pay by card' not in self.get('/posts')[2] and b'shelf' in self.get('/posts')[2]
        left = [os.path.join(d, f) for d, _, files in os.walk(self.data) for f in files if e['id'] in d or e['id'] in f]
        assert left == [], left

    @keyword
    def only_who_was_let_in_publishes(self):
        """A code works once. Somebody who was taken off the list, or never was on it, is refused by the server itself."""
        said = self._run('posts', 'join', self.line, db=os.path.join(self.work, 'eve.db'), ok=False)
        assert "isn't known here, was used" in said, said
        id = self._clean('shelf')
        for key in ('', 'eve' * 20):
            for path, body in (('previews/%s/publish' % id, {'version': 1}), ('previews', {'entry': {'id': 'eve', 'title': 'Hello'}}), ('previews/' + id, {'do': 'allow', 'version': 1}), ('posts/x/correct', {})):
                assert self.get('/posts/api/' + path, key, method='POST', body=body)[0] == 401, path
        had = self._keys()
        people = self._run('posts', 'people', '--data', self.data)
        kept = open(self.data + '/people.json').read()
        assert had['key'] not in kept and had['agent'] not in kept, 'the server keeps the keys themselves'
        assert oct(os.stat(self.db + '.posts').st_mode)[-3:] == '700'
        # An app that was open all along, with the preview ready on its screen.
        mac = self._device('mac')
        self._run('posts', 'list', db=mac.db)
        gone = self._run('posts', 'remove', 'Joe', '--data', self.data)
        for k in ('key', 'agent'):
            assert self.get('/posts/api', had[k])[0] == 401
            assert self.get('/posts/api/previews/%s/publish' % id, had[k], method='POST', body={'version': 1})[0] == 401
        self._nothing_is_public()
        mac.start(ROOT + '/p/' + id, '%d %d %d' % (mac.least, DEED, mark_of('post-publish\n%s 1\n' % id)))
        self._shot(mac, 'posts-people-refused', 'may no longer publish')
        servers.picture('Who may publish', [('garden posts people', people), ('garden posts remove Joe', gone), ('The same code again: garden posts join', said)], 'posts-people')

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
    def the_site_is_deployed_again(self, repo, commit):
        """The site of garden.joebad.com at a commit, in the image that Fly runs, on this Mac alone: every address it had gives
        what it gave, and a post is there after a new image has taken the old one's place. Nothing is deployed anywhere."""
        at, here = os.path.join(self.work, 'site-repo'), BuiltIn().get_variable_value('${ROOT}')
        if not os.path.isdir(at):
            screen.run('git', 'clone', '-q', repo, at, timeout=300)
        screen.run('git', '-C', at, 'fetch', '-q', 'origin')
        cpu = 'aarch64' if os.uname().machine == 'arm64' else 'x86_64'
        screen.run('sh', os.path.join(here, 'garden', 'linux.sh'), cpu, timeout=1200)
        linux = os.path.join(here, 'target', 'linux', 'garden-' + cpu)
        try_ = os.path.join(at, 'site', 'try.sh')
        old = os.path.join(self.work, 'site-before')
        # The site as it was before it had posts: what it gave at every address.
        screen.run('git', '-C', at, 'checkout', '-q', commit + '~1')
        screen.run('sh', '-c', 'cd "$0" && blood pkg fetch && blood build site.main -o target/site-before && target/site-before "$1"', at, old, timeout=900)
        before = sorted(os.path.relpath(os.path.join(d, f), old) for d, _, files in os.walk(old) for f in files if f.endswith('.html') and f != '404.html')
        screen.run('git', '-C', at, 'checkout', '-q', commit)
        port = servers.free_port()
        self.stop_posts()
        self.url = 'http://127.0.0.1:%d' % port
        screen.run('sh', try_, 'done')
        try:
            screen.run('sh', try_, port, linux, timeout=900)
            servers.until('the site', lambda: self.get('/posts')[0] == 200)
            shutil.rmtree(self.db + '.posts', ignore_errors=True)
            self._run('posts', 'join', screen.run('docker', 'exec', 'garden-site-try', 'posts', 'allow', 'Joe').strip())
            self.agent = Session(self.shop, self.db, 'joes-secret-mac')
            e = self._publish(self._clean('card'))
            post = '/posts/' + e['id']
            kept = [self.get(a)[2] for a in ('/posts', post, post + '/picture-1.png', post + '/video-1.mp4')]
            image = screen.run('docker', 'inspect', '-f', '{{.Id}}', 'garden-site-try')
            screen.run('sh', try_, port, linux, timeout=900)
            assert screen.run('docker', 'inspect', '-f', '{{.Id}}', 'garden-site-try') != image
            servers.until('the site after it', lambda: self.get('/posts')[0] == 200)
            assert [self.get(a)[2] for a in ('/posts', post, post + '/picture-1.png', post + '/video-1.mp4')] == kept
            now = os.path.join(at, 'target', 'site-dist')
            assert len(before) > 15, before
            for f in before:
                route = '/' + re.sub('index.html$', '', f)
                status, head, text = self.get(route)
                assert status == 200 and text == open(os.path.join(now, f), 'rb').read(), route
                assert "script-src 'self'" in head['Content-Security-Policy'] and "media-src" not in head['Content-Security-Policy'], route
                # The words are those of before, with one link more above them.
                words = lambda b: re.sub(r'\s+', ' ', re.sub('<[^>]*>', ' ', b.decode())).replace(' Posts GitHub', ' GitHub')
                if route not in ('/docs/development/', '/docs/') and not route.startswith('/docs/'):
                    assert words(text) == words(open(os.path.join(old, f), 'rb').read()), route
            assert self.get('/nothing')[0] == 404
            self._chrome(self.url + '/', 'posts-front-page', height=900)
            self._chrome(self.url + post, 'posts-after-deploy', height=1400)
            # Without its posts the rest of the site is as it was.
            screen.run('docker', 'exec', 'garden-site-try', 'sh', '-c', 'rm /usr/local/bin/garden; pkill garden; true')
            servers.until('the posts being away', lambda: self.get('/posts')[0] == 503)
            assert self.get('/')[0] == 200 and self.get('/docs/')[0] == 200
        finally:
            screen.run('sh', try_, 'done')
