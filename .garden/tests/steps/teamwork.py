"""Robot keywords for a team's server and those who use it. One Keycloak runs for all of a suite's tests; each test has
a server and machines of its own, with made-up people. What happened ends up as pictures in Robot's log."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

import servers
from servers import Keycloak, Machine, Server, fetch, picture, sign_in_page, until

SIGNIN, MOVE, TRUST, OUT = 13, 41, 42, 43  # garden/app/screens.blood
SIGNED_IN = "select count(*) from team join login using (id) where id = 1 and trouble = '' and synced <> ''"


def rows(db, ask):
    """What a Garden's database answers; nothing while it isn't there yet."""
    if not os.path.exists(db):
        return []
    c = sqlite3.connect(db, timeout=5)
    try:
        return c.execute(ask).fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        c.close()


def one(db, ask):
    r = rows(db, ask)
    return r[0][0] if r else None


def says(text, *words):
    flat = ' '.join(text.split())
    for w in words:
        if w not in flat:
            raise AssertionError('it doesn\'t say "%s". It says: %s' % (w, flat[-1500:]))


def says_not(text, *words):
    for w in words:
        if w in text:
            raise AssertionError('it says "%s": %s' % (w, text[-1500:]))


class MacApp:
    """The Mac app, behind everything else. It is told what to type and press when it starts: no key is pressed."""

    def __init__(self, db):
        self.db, self.p = db, None

    def open(self, typed=None, press=None, show='team'):
        self.quit()
        os.makedirs(os.path.dirname(self.db), exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(('GARDEN_DB', 'GARDEN_SERVER'))}
        env.update(GARDEN_DB=self.db, PLASMA_BEHIND='1')
        if press is not None:
            env.update(PLASMA_TYPE=typed or '', PLASMA_PRESS=str(press))
        if os.environ.get('GARDEN_OWN'):
            # macOS takes this away from what a shell starts; without it a locked Mac's windows can't be seen.
            env['DYLD_INSERT_LIBRARIES'] = os.path.join(os.path.dirname(os.environ['GARDEN_OWN']), 'stub.dylib')
        app = os.path.join(servers.ROOT, 'target', 'open', 'Garden.app', 'Contents', 'MacOS', 'Garden')
        self.p = subprocess.Popen([app, '--show', show], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return self

    def quit(self):
        if self.p is not None:
            self.p.kill()
            self.p.wait(10)
            self.p = None


@library(scope='SUITE')
class teamwork:
    def __init__(self):
        self.root = self.keycloak = None
        self.running, self.n = [], 0

    # --- what the tests share

    def _keycloak(self):
        if self.keycloak is None:
            self.root = tempfile.mkdtemp(prefix='garden-test-')
            self.keycloak = Keycloak(self.root)
            self.keycloak.ready()
            for name, team in (('ann', 'home'), ('bob', 'home'), ('eve', None)):
                self.keycloak.person(name, team)
        return self.keycloak

    def _place(self):
        self._keycloak()
        self.n += 1
        d = os.path.join(self.root, 'test%d' % self.n)
        os.makedirs(d)
        return d

    def _server(self, work, *options, name='server'):
        s = Server(os.path.join(work, name), self._keycloak().issuer, None, '--listen', '127.0.0.1', *options).start()
        self.running.append(s)
        return s

    def _mac(self, db):
        a = MacApp(db)
        self.running.append(a)
        return a

    def _shot(self, app, name, *words):
        BuiltIn().run_keyword('Mac Window Should Say', app.p.pid, name, *words)

    @keyword
    def end_the_test(self):
        """Stops what one test started."""
        for x in reversed(self.running):
            x.quit() if isinstance(x, MacApp) else x.close() if isinstance(x, servers.Session) else x.stop(True) if isinstance(x, Server) else x.stop()
        self.running = []

    @keyword
    def end_teamwork(self):
        self.end_the_test()
        if self.keycloak is not None:
            self.keycloak.stop()
            shutil.rmtree(self.root, ignore_errors=True)

    def _writes(self, m):
        """Leaves text in a machine's one ticket that isn't saved, as the app does. Answers the file it is in."""
        drafts = m.db + '.drafts.json'
        [(ticket,)] = rows(m.db, 'select id from tickets')
        with open(drafts, 'w') as f:
            json.dump({'drafts': [{'ticket': ticket, 'plan': True, 'text': 'Never Saved', 'base': 'one', 'other': False}]}, f)
        return drafts

    def _page(self, db, user):
        page = until('a page to sign in on', lambda: one(db, 'select page from login where id = 2'), 30)
        sign_in_page(page, user, user)
        return page

    # --- the use cases

    @keyword
    def the_mac_app_signs_in_with_an_address(self):
        w = self._place()
        s = self._server(w)
        ann = Machine(w, 'ann-mac')
        app = self._mac(ann.db).open(s.url[8:], SIGNIN)
        # The server made its own certificate: the app asks about it, and shows what the server printed.
        until('the question about the certificate', lambda: one(ann.db, 'select count(*) from trusted where ok = 0'), 20)
        print_ = re.search(r'(?:[0-9A-F]{2}:){7,}[0-9A-F]{2}', s.log())
        if not print_:
            raise AssertionError('the server printed no fingerprint: ' + s.log())
        self._shot(app, 'sign-in-1-is-this-your-server', 'Is This Your Server?', 'They Are the Same')
        assert one(ann.db, 'select count(*) from team') == 0, 'it joined unasked'
        app.open('', TRUST)
        until('the certificate being trusted', lambda: one(ann.db, 'select count(*) from trusted where ok = 1'), 20)
        until('the code to compare', lambda: one(ann.db, 'select count(*) from login where id = 2'), 20)
        self._shot(app, 'sign-in-2-finish-in-the-browser', 'Finish in the Browser')
        self._page(ann.db, 'ann')
        until('being signed in', lambda: one(ann.db, SIGNED_IN), 40)
        self._shot(app, 'sign-in-3-connected', 'Connected', 'Signed in as ann', 'Signed-In Devices')

    @keyword
    def the_iphone_app_signs_in_with_an_address(self, app, bundle):
        w = self._place()
        s = self._server(w, '--plain')
        screen = BuiltIn().get_library_instance('screen')
        empty = os.path.join(w, 'empty.db')
        sqlite3.connect(empty).close()
        screen.start_iphone(app, bundle, empty)
        db = os.path.join(screen.home, 'Library', 'Application Support', 'garden.db')
        screen.open_iphone_at('team')
        launch = ['xcrun', 'simctl', 'launch', '--terminate-running-process', screen.phone, bundle, '-PlasmaOpen', 'team']
        subprocess.run(launch + ['-PlasmaType', s.url, '-PlasmaPress', str(SIGNIN)], check=True, capture_output=True)
        self._page(db, 'ann')
        subprocess.run(launch, check=True, capture_output=True)  # somebody returns from the browser
        until('being signed in on the iPhone', lambda: one(db, SIGNED_IN), 40)
        screen.iphone_should_say('sign-in-4-iphone', 'Connected', 'Signed in as ann')
        self.phone_db = db

    @keyword
    def a_cloud_machine_gives_a_link(self):
        w = self._place()
        s = self._server(w, '--plain')
        ann, cloud = Machine(w, 'desk'), Machine(w, 'cloud', GARDEN_SERVER=s.url)
        ann.login(s.url, 'ann')
        ann.agent(('save_app', {'id': 'till', 'name': 'Till'}))
        agent = cloud.session()
        self.running.append(agent)
        first = agent.call('status')
        link = re.search(r'https?://\S+user_code=\S+', first)
        if not link:
            raise AssertionError('no link: ' + first)
        # Every tool answers so, and nothing is written meanwhile.
        says(agent.call('save_app', id='lost', name='Lost'), 'user_code=')
        sign_in_page(link.group(0), 'ann', 'ann')
        t = time.time()
        then = until('the same session going on', lambda: (lambda x: x if 'Till' in x else None)(agent.call('status')), 30)
        took = time.time() - t
        says(agent.call('save_scenario', app='till', id='pay', name='Pay', cases=[{'id': 'card', 'name': 'By card'}]), 'server has it')
        ann.garden('sync')
        there = ann.garden('show', 'till')
        says(there, 'By card')
        picture('A new cloud machine gives a link, and goes on once somebody has signed in with it', [
            ('The agent\'s first call on the cloud machine: status', first),
            ('Somebody signs in on that page. The same session, %.0f seconds later: status' % took, then),
            ('What it then saved, seen on the desk: garden show till', there)], 'link')

    @keyword
    def a_sign_in_survives_answers_that_fail(self):
        """Two of the questions whether somebody has signed in get no good answer: a proxy's 502, then a line that breaks."""
        import http.server
        import threading
        import urllib.error
        import urllib.request
        w = self._place()
        asked = []

        class Straight(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a):
                return None

        class Proxy(http.server.BaseHTTPRequestHandler):
            def answer(self):
                data = self.rfile.read(int(self.headers.get('Content-Length') or 0)) or None
                if self.path.endswith('/token') and data and b'device_code' in data:
                    asked.append(1)
                    if len(asked) == 1:
                        return self.send_error(502)
                    if len(asked) == 2:
                        return self.connection.close()
                r = urllib.request.Request(k.near + self.path, data=data, method=self.command, headers={a: b for a, b in self.headers.items() if a.lower() not in ('connection', 'accept-encoding')})
                try:
                    a = urllib.request.build_opener(Straight).open(r, timeout=30)
                except urllib.error.HTTPError as e:
                    a = e
                body = a.read()
                self.send_response(a.status)
                for name, value in a.headers.items():
                    if name.lower() not in ('transfer-encoding', 'content-length', 'connection'):
                        self.send_header(name, value)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            do_GET = do_POST = answer

            def log_message(self, *a):
                pass

        front = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Proxy)
        os.makedirs(os.path.join(w, 'login'))
        k = Keycloak(os.path.join(w, 'login'), address='http://127.0.0.1:%d' % front.server_port)
        self.running.append(k)
        threading.Thread(target=front.serve_forever, daemon=True).start()
        try:
            k.ready()
            k.person('ann', 'home')
            s = Server(os.path.join(w, 'server'), k.issuer, None, '--listen', '127.0.0.1', '--plain', '--login-inside', k.near + '/realms/garden').start()
            self.running.append(s)
            said = Machine(w, 'desk').login(s.url, 'ann')
        finally:
            front.shutdown()
        says(said, 'signed in at', 'as ann')
        assert len(asked) >= 3, 'the two answers that fail were never given: %s' % asked
        picture('A sign-in survives a server that answers badly for a moment', [
            ('garden login, while the first two questions got "502 Bad Gateway" and a broken line', said)], 'patient')

    @keyword
    def a_first_sign_in_is_a_team_of_ones_own(self):
        w = self._place()
        s = self._server(w, '--plain')
        ann, eve, bob = Machine(w, 'ann'), Machine(w, 'eve'), Machine(w, 'bob')
        a = ann.login(s.url, 'ann')
        ann.agent(('save_app', {'id': 'secret', 'name': 'Secret Plan'}))
        e = eve.login(s.url, 'eve')
        says(e, 'a team of your own')
        eve.agent(('save_app', {'id': 'mine', 'name': 'Eve\'s Own'}))
        for m in (eve, ann):
            m.garden('sync')
        hers, theirs = eve.garden('status'), ann.garden('status')
        says(hers, 'Eve\'s Own')
        says_not(hers, 'Secret')
        says(theirs, 'Secret Plan')
        says_not(theirs, 'Eve')
        # Not even in the file: the server never sent it. Eve doesn't see who else is signed in either.
        with open(eve.db, 'rb') as f:
            assert b'Secret Plan' not in f.read(), 'the other team\'s application is in Eve\'s database'
        assert [r[0] for r in rows(eve.db, "select json_extract(login, '$.who') from logins")] == ['eve']
        b = bob.login(s.url, 'bob')
        says(bob.garden('status'), 'Secret Plan')
        picture('A first sign-in gives a person a team of their own, which others can\'t see into', [
            ('eve signs in for the first time', e), ('eve: garden status', hers),
            ('ann, in the team home', a), ('ann: garden status', theirs),
            ('bob, whom an administrator put in home too: garden status', b + bob.garden('status'))], 'first')

    @keyword
    def changing_the_server_asks_first(self):
        w = self._place()
        old, new = self._server(w, '--plain', name='old'), self._server(w, '--plain', name='new')
        ann, bob = Machine(w, 'ann'), Machine(w, 'bob')
        ann.login(old.url, 'ann')
        bob.login(new.url, 'bob')
        bob.agent(('save_app', {'id': 'newer', 'name': 'On the New Server'}))
        ann.agent(('save_app', {'id': 'older', 'name': 'On the Old Server'}))
        # One thing never reached the old server.
        old.stop()
        ann.agent(('save_app', {'id': 'unsent', 'name': 'Never Sent'}))
        # And one text was written in the app and not saved.
        ann.agent(('save_ticket', {'id': 'go', 'name': 'Go Faster', 'app': 'older', 'plan': 'one'}))
        drafts = self._writes(ann)
        refused = ann.garden('login', new.url, ok=False)
        says(refused, 'will be deleted', 'not saved, and lost for good: Go Faster', '--delete-old')
        old.start()
        old.stop()
        app = self._mac(ann.db).open(new.url, SIGNIN)
        until('the question', lambda: one(ann.db, 'select count(*) from moving'), 20)
        self._shot(app, 'change-1-asks', 'Change Server?', 'will be deleted', 'lost for good: Go Faster', 'Delete and Change', 'Keep This Server')
        kept = [r[0] for r in rows(ann.db, 'select id from apps order by id')]
        assert kept == ['older', 'unsent'], 'something was deleted before anybody agreed: %s' % kept
        with open(drafts) as f:
            assert 'Never Saved' in f.read(), 'what was written was deleted before anybody agreed'
        app.open('', MOVE)
        self._page(ann.db, 'ann')
        until('being on the new server', lambda: one(ann.db, "select count(*) from apps where id = 'newer'"), 40)
        assert [r[0] for r in rows(ann.db, 'select id from apps')] == ['newer'], 'something of the old server is left'
        until('what was written going too', lambda: not os.path.exists(drafts), 10)
        app.quit()
        self._mac(ann.db)
        self._shot(self.running[-1].open(), 'change-2-moved', 'Connected', new.url[7:])
        with open(ann.db, 'rb') as f:
            left = f.read()
        for gone in (b'On the Old Server', b'Never Sent'):
            assert gone not in left, '%s is still in the file' % gone
        picture('On the command line, changing the server is refused until somebody agrees', [('garden login ' + new.url, refused)], 'change-3-command-line')

    @keyword
    def an_agents_work_shows_in_both_apps(self, app, bundle):
        w = self._place()
        s = self._server(w, '--plain')
        desk, box = Machine(w, 'desk'), Machine(w, 'box')
        desk.login(s.url, 'ann')
        box.login(s.url, 'bob')
        screen = BuiltIn().get_library_instance('screen')
        phone = Machine(w, 'iphone')
        phone.login(s.url, 'ann')
        # The iPhone starts with what a signed-in iPhone has.
        c = sqlite3.connect(phone.db)
        c.execute('pragma wal_checkpoint(truncate)')
        c.close()
        screen.start_iphone(app, bundle, phone.db)
        phone_db = os.path.join(screen.home, 'Library', 'Application Support', 'garden.db')
        screen.open_iphone_at('apps')
        mac = self._mac(desk.db).open(show='apps')
        time.sleep(12)  # both are open and at rest, as they would be
        agent = box.session()
        self.running.append(agent)
        took = {'Mac': [], 'iPhone': []}
        for i in range(3):
            agent.call('save_app', id='news%d' % i, name='News %d' % i)
            t, left = time.time(), {'Mac': desk.db, 'iPhone': phone_db}
            while left:
                for k in list(left):
                    if one(left[k], "select count(*) from apps where id = 'news%d'" % i):
                        took[k].append(time.time() - t)
                        del left[k]
                if time.time() - t > 30:
                    raise AssertionError('after 30 seconds it isn\'t on: ' + ', '.join(left))
                time.sleep(0.1)
        logger.info('seconds until it was there: %s' % took)
        # A run on that machine: which step it is at shows too.
        os.makedirs(os.path.join(box.shop, 'tests'), exist_ok=True)
        with open(os.path.join(box.shop, 'tests', 'slow.robot'), 'w') as f:
            f.write('*** Test Cases ***\nA slow payment\n' + ''.join('    Sleep    %ds\n' % n for n in (6, 40, 1)))
        agent.call('save_app', id='news0', name='News 0', tests={'folder': 'tests'})
        turn = agent.call('start_run', app='news0', agent='An agent on box')
        at = re.search(r"--listener '?([^'\n]+?)'? --outputdir '?([^'\n]+?)'? ", turn)
        assert at, turn
        run = subprocess.Popen(['robot', '--listener', at.group(1), '--outputdir', at.group(2), 'tests'], cwd=box.shop, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               env=dict(box.env, **dict(re.findall(r"(GARDEN_[A-Z]+)='([^']*)'", turn))))
        try:
            mac.open(show='queues')
            screen.open_iphone_at('queues')

            def step(db):
                for (t,) in rows(db, 'select turn from turns'):
                    live = json.loads(t).get('live') or {}
                    if live.get('running') and live.get('tests') and live['tests'][0]['step'] == 1:
                        return True
            until('the second step starting where it runs', lambda: step(box.db), 30, 0.1)
            t = time.time()
            for k, db in (('Mac', desk.db), ('iPhone', phone_db)):
                until('the running step showing on the ' + k, lambda: step(db), 20, 0.1)
                took[k].append(time.time() - t)
            self._shot(mac, 'news-mac', 'An agent on box', '2 of 3')
            screen.iphone_should_say('news-iphone', 'An agent on box')
        finally:
            run.kill()
        said = '\n'.join('%-7s %s' % (k, '  '.join('%.1f s' % x for x in v)) for k, v in took.items())
        picture('What an agent does shows in both apps within 10 seconds', [('An agent on another machine added three applications, then ran a test. Seconds until each, and the running step, was in the app', said)], 'news-seconds')
        slow = max(x for v in took.values() for x in v)
        if slow > 10:
            raise AssertionError('one took %.1f seconds' % slow)

    @keyword
    def a_machine_that_was_signed_out_is_refused(self):
        w = self._place()
        s = self._server(w, '--plain')
        desk, lost, bob = Machine(w, 'desk'), Machine(w, 'a-lost-laptop'), Machine(w, 'bobs')
        # The app lists the newest first.
        desk.login(s.url, 'ann')
        bob.login(s.url, 'bob')
        lost.login(s.url, 'ann')
        held = lost.session()  # an agent is even in the middle of something there
        self.running.append(held)
        says(held.call('save_app', id='before', name='Before'), 'server has it')
        desk.garden('sync')
        ids = {r[0]: r[1] for r in rows(desk.db, "select json_extract(login, '$.name'), id from logins")}
        app = self._mac(desk.db).open()
        time.sleep(2)
        self._shot(app, 'signed-out-1-devices', 'Signed-In Devices', 'a-lost-laptop', 'Sign Out This Device')
        # The first device in the list.
        app.open('', OUT)
        until('the laptop leaving the list', lambda: not one(desk.db, "select count(*) from logins where id = '%s'" % ids['a-lost-laptop']), 30)
        self._shot(app, 'signed-out-2-gone', 'Signed-In Devices')
        after = held.call('save_app', id='after', name='After')
        says_not(after, 'server has it')
        refused = lost.garden('sync', ok=False)
        says(refused, 'sign in again')
        mine = desk.agent(('save_app', {'id': 'mine', 'name': 'Mine'}))
        his = bob.agent(('save_app', {'id': 'his', 'name': 'His'}))
        for x in (mine, his):
            says(x, 'server has it')
        desk.garden('sync')
        status = desk.garden('status')
        says(status, 'Before', 'Mine', 'His')
        says_not(status, 'After')
        picture('A machine that was signed out is refused, and the others keep working', [
            ('On the laptop: an agent saves something', after), ('On the laptop: garden sync', refused),
            ('On the desk', mine), ('On bob\'s machine', his), ('On the desk: garden status', status)], 'signed-out-3')

    @keyword
    def work_goes_on_while_the_server_is_away(self):
        w = self._place()
        s = self._server(w, '--plain')
        ann, bob = Machine(w, 'ann'), Machine(w, 'bob')
        ann.login(s.url, 'ann')
        bob.login(s.url, 'bob')
        s.stop(True)
        t = time.time()
        away = ann.agent(('save_app', {'id': 'till', 'name': 'Till'}),
                         ('save_scenario', {'app': 'till', 'id': 'pay', 'name': 'Pay', 'cases': [{'id': 'card', 'name': 'By card'}]}),
                         ('save_ticket', {'id': 'go', 'name': 'It sells', 'app': 'till', 'criteria': ['People can pay'], 'cases': ['till/pay/card']}))
        took = time.time() - t
        says(away, 'Not at the server yet')
        # A test's result too, with the picture it took.
        shot = picture('A till, while the server is off', [('It takes', 'cards')], 'till', ann.home)
        os.makedirs(os.path.join(ann.shop, 'tests'))
        with open(os.path.join(ann.shop, 'tests', 'till.robot'), 'w') as f:
            f.write('*** Test Cases ***\nA card is taken\n    [Tags]    case:till/pay/card\n    Log    <img src="%s">    html=yes\n' % shot)
        subprocess.run([sys.executable, '-m', 'robot', '--outputdir', ann.home, 'tests'], cwd=ann.shop, env=ann.env, check=True, capture_output=True)
        result = ann.agent(('save_app', {'id': 'till', 'name': 'Till', 'tests': {'folder': 'tests'}}), ('add_evidence', {'app': 'till', 'output': os.path.join(ann.home, 'output.xml')}))
        says(result, '1 screenshots', "Pictures aren't at the server yet")
        here = ann.garden('status')
        says(here, 'Till')
        his = bob.agent(('save_app', {'id': 'shop', 'name': 'Shop'}))
        s.start()
        sent = ann.garden('sync')
        bob.garden('sync')
        ann.garden('sync')
        there, back = bob.garden('ticket', 'go', ok=False), ann.garden('status')
        says(there, 'It sells', 'People can pay')
        says(back, 'Till', 'Shop')
        with open(shot, 'rb') as f:
            name = hashlib.sha256(f.read()).hexdigest() + '.png'
        kept = [n for _, _, names in os.walk(s.folder) for n in names if n.startswith(name)]
        assert kept, 'the picture never got to the server'
        picture('With the server down, work goes on and is sent later', [
            ('The server is off. An agent on ann\'s machine saves three things in %.1f seconds, and hands in a test\'s result' % took, away + '\n' + result),
            ('The server is back. ann: garden sync', sent), ('bob: garden ticket go', there), ('ann: garden status', back)], 'away')

    @keyword
    def picture_of(self, title, name, *parts):
        """A picture of what programs said: a heading, its text, the next heading and so on."""
        picture(title, list(zip(parts[::2], parts[1::2])), name)

    # --- Windows as the server's machine

    @keyword
    def one_file_is_a_server_on_windows(self):
        """`garden.exe` alone in a folder, started by Windows itself; the test must run as an administrator."""
        w = self._place()
        only = os.path.join(w, 'only')
        os.makedirs(only)
        exe = shutil.copy(shutil.which('garden'), os.path.join(only, 'garden.exe'))
        port = servers.free_port()
        url = 'https://127.0.0.1:%d' % port
        data = os.path.join(w, 'data')

        def service(*a):
            # Nothing of what developers have is on the PATH.
            env = {'SystemRoot': os.environ['SystemRoot'], 'PROGRAMDATA': os.environ['PROGRAMDATA'], 'USERPROFILE': os.environ['USERPROFILE'], 'PATH': os.environ['SystemRoot'] + '\\System32'}
            r = subprocess.run([exe, 'service', *a], cwd=only, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', timeout=60)
            return r.stdout

        ann = Machine(w, 'ann')
        up = lambda: servers.socket.create_connection(('127.0.0.1', port), 1).close() is None
        try:
            said = service('install', '--login', self._keycloak().issuer, '--data', data, '--port', str(port), '--name', '127.0.0.1')
            until('the server answering', up, 40)
            seen = ann.garden('login', url, ok=False)
            print_ = re.search(r'(?:[0-9A-F]{2}:){7,}[0-9A-F]{2}', seen)
            assert print_, seen
            assert print_.group(0) in service('logs'), 'the server printed another fingerprint: ' + service('logs')
            signed = ann.login(url, 'ann', None, '--trust', print_.group(0))
            saved = ann.agent(('save_app', {'id': 'till', 'name': 'Till'}))
            says(saved, 'server has it')
            picture('One downloaded file runs the server on a Windows machine', [
                ('The folder, and garden service install --login KEYCLOAK', '\n'.join(os.listdir(only)) + '\n\n' + said + service('status')),
                ('Another machine is asked whether it trusts the certificate', seen), ('It signs in', signed), ('An agent on it saves something', saved)], 'file-windows')
            # Its process ends without a word; Windows starts it again.
            find = ['powershell', '-NoProfile', '-Command', '(Get-NetTCPConnection -State Listen -LocalPort %d).OwningProcess' % port]
            pid = subprocess.run(find, capture_output=True, text=True).stdout.strip()
            subprocess.run(['taskkill', '/F', '/PID', pid], check=True, capture_output=True)
            again = until('it running again', lambda: (lambda x: x if x and x != pid else None)(subprocess.run(find, capture_output=True, text=True).stdout.strip()), 40, 1)
            later = ann.agent(('save_app', {'id': 'later', 'name': 'After the Restart'}))
            says(later, 'server has it')
            new = Machine(w, 'new')
            new.garden('login', url, ok=False)
            new.login(url, 'ann', None, '--trust', print_.group(0))
            there = new.garden('status')
            says(there, 'Till', 'After the Restart')
            picture('On Windows the server starts again by itself, with nothing lost', [
                ('Its process %s was ended; Windows started %s' % (pid, again), service('status')), ('The machine that was signed in goes on', later),
                ('A new machine finds everything: garden status', there)], 'restart-windows')
        finally:
            logger.info(service('logs'))
            service('remove')
