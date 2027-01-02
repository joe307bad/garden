"""One server, and an agent on a Mac and one on Linux that work with it at the same time.

The server and its Keycloak run on this Mac and listen to nothing but the Mac itself. The Linux machine is a container on
a network of Docker's own, which reaches them through Docker. No address here can be reached from another computer.

  systems.py join ADDRESS.json WORK   what each agent's machine runs: it signs in, runs a small test, hands in its result.

The people and the data are made up, and the server is gone when the tests end."""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import servers  # noqa: E402

from robot.api import logger  # noqa: E402
from robot.api.deco import keyword, library  # noqa: E402

SYSTEM = {'Darwin': 'mac', 'Linux': 'linux'}[platform.system()]
# A Linux machine that an agent could work on: git, Robot, and a browser to take a picture with.
AGENT = """FROM python:3.13-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends git chromium fonts-dejavu-core >/dev/null && rm -rf /var/lib/apt/lists/*
RUN pip install -q --root-user-action=ignore robotframework==7.5.1
"""


TEST = """*** Settings ***
Library    OperatingSystem

*** Test Cases ***
A card payment goes through on {system}
    [Tags]    case:shop/pay/card
    ${{till}}=    Get File    ${{CURDIR}}/../till.txt
    Log    <img src="%{{TILL_PICTURE}}" width="600">    html=yes
    Should Contain    ${{till}}    card
"""


def join(address, work):
    """What an agent does on a machine: signs in, takes a turn, runs the test, hands in what it says."""
    with open(address) as f:
        a = json.load(f)
    if SYSTEM == 'linux':
        # The server is on the Mac. The same address leads there from here, through Docker's network.
        for port in a['ports']:
            servers.passed_on('127.0.0.1', port, port, 'host.docker.internal')
    who = 'ann' if SYSTEM == 'mac' else 'bob'
    m = servers.Machine(os.path.abspath(work), 'agent-on-' + SYSTEM)
    with open(os.path.join(m.shop, 'till.txt'), 'w') as f:
        f.write('cash, card')
    os.makedirs(os.path.join(m.shop, 'tests'), exist_ok=True)
    shot = servers.picture('The till of the shop, on ' + SYSTEM, [('Payments it takes', 'cash, card'), ('This machine', platform.platform())], 'till', m.home)
    # The repository has a test for each system; each machine runs its own.
    for x, called in (('mac', 'a Mac'), ('linux', 'Linux')):
        with open(os.path.join(m.shop, 'tests', x + '.robot'), 'w', encoding='utf-8') as f:
            f.write(TEST.format(system=called))
    git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com']
    subprocess.run(git + ['add', '-A'], cwd=m.shop, check=True)
    subprocess.run(git + ['commit', '-q', '-m', 'A till'], cwd=m.shop, check=True)
    print(m.login(a['server'], who, a['people'][who]))
    s = m.session()
    try:
        print(s.call('save_app', id='shop', name='Shop', tests={'folder': 'tests'}))
        print(s.call('save_scenario', app='shop', id='pay', name='Pay', cases=[{'id': 'card', 'name': 'By card'}]))
        turn = s.call('start_run', app='shop', agent='An agent on ' + SYSTEM)
        print(turn)
        listener = re.search(r"--listener '?([^'\n]+?)'? --outputdir '?([^'\n]+?)'? ", turn)
        if not listener:
            raise AssertionError('it isn\'t this machine\'s turn: ' + turn)
        for x in listener.groups():
            if not x.replace('\\', '/').lower().startswith(m.home.replace('\\', '/').lower()):
                raise AssertionError('Garden works outside its own folder: ' + x)
        r = subprocess.run([sys.executable, '-m', 'robot', '--listener', listener.group(1), '--outputdir', listener.group(2), os.path.join('tests', SYSTEM + '.robot')],
                           cwd=m.shop, env=dict(m.env, TILL_PICTURE=shot.replace('\\', '/'), **dict(re.findall(r"(GARDEN_[A-Z]+)='([^']*)'", turn))), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8')
        print(r.stdout)
        said = s.call('add_evidence', app='shop', output=os.path.join(listener.group(2), 'output.xml'))
        print(said)
        print(s.call('end_run', app='shop'))
        if r.returncode:
            raise AssertionError('the test failed')
        # Something to show whoever works on it, which proves nothing.
        print(s.call('save_ticket', id='till-' + SYSTEM, app='shop', name='The till on ' + SYSTEM))
        said = s.call('add_attachment', ticket='till-' + SYSTEM, file=shot, note='As it looks on ' + SYSTEM)
        print(said)
        if 'Attached to' not in said:
            raise AssertionError('the picture isn\'t attached')
        # What didn't get there with the result goes with `garden sync`, as Garden then says.
        for _ in range(8):
            sent = m.garden('sync', ok=False)
            print(sent)
            if sent.startswith('sent') and 'aren\'t' not in sent:
                break
            time.sleep(5)
        else:
            raise AssertionError('the result isn\'t at the server')
    finally:
        s.close()


def docker(*args, ok=True, stdin=None, wait=600):
    r = subprocess.run(['docker', *args], input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', timeout=wait)
    if ok and r.returncode:
        raise AssertionError('docker %s: %s' % (' '.join(args)[:200], r.stdout[-2000:]))
    return r.stdout


@library(scope='SUITE')
class systems:
    """What somebody else on that server sees, once both have been there."""

    def __init__(self):
        self.viewer = self.keycloak = self.serving = self.box = self.net = self.work = None

    @keyword
    def a_mac_and_a_linux_machine_take_part(self):
        self.work = tempfile.mkdtemp(prefix='garden-systems-')
        self.keycloak = servers.Keycloak(self.work)
        self.keycloak.ready()
        people = {'ann': os.urandom(9).hex(), 'bob': os.urandom(9).hex(), 'eve': os.urandom(9).hex()}
        for name, password in people.items():
            self.keycloak.person(name, 'away' if name == 'eve' else 'home', password)
        self.server = os.path.join(self.work, 'server')
        self.serving = servers.Server(self.server, self.keycloak.issuer, None, '--listen', '127.0.0.1', '--plain').start()
        self.address = self.serving.url
        shared = os.path.join(self.work, 'shared')
        os.makedirs(shared)
        with open(os.path.join(shared, 'address.json'), 'w') as f:
            json.dump({'server': self.address, 'ports': [self.serving.port, self.keycloak.port], 'people': people}, f)
        # The Linux machine, on a network of its own.
        docker('build', '-q', '-t', 'garden-test-systems', '-', stdin=AGENT)
        self.net = 'garden-systems-%s' % os.urandom(4).hex()
        docker('network', 'create', self.net)
        self.box = self.net + '-linux'
        arch = {'arm64': 'aarch64', 'aarch64': 'aarch64'}.get(platform.machine(), 'x86_64')
        docker('run', '-d', '--name', self.box, '--network', self.net, '--add-host', 'host.docker.internal:host-gateway', '--shm-size', '256m', '-e', 'PYTHONDONTWRITEBYTECODE=1',
               '-v', os.path.join(servers.ROOT, 'target', 'linux', 'garden-' + arch) + ':/usr/local/bin/garden:ro',
               '-v', os.path.dirname(os.path.abspath(__file__)) + ':/steps:ro', '-v', shared + ':/shared:ro', 'garden-test-systems', 'sleep', '3600')
        # Both at the same time.
        joins = {'linux': ['docker', 'exec', self.box, 'python3', '/steps/systems.py', 'join', '/shared/address.json', '/work'],
                 'mac': [sys.executable, os.path.abspath(__file__), 'join', os.path.join(shared, 'address.json'), os.path.join(self.work, 'mac')]}
        said = {x: open(os.path.join(self.work, x + '.txt'), 'w+') for x in joins}
        running = {x: subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=said[x], stderr=subprocess.STDOUT) for x, c in joins.items()}
        failed = []
        for x, p in running.items():
            try:
                code = p.wait(600)
            except subprocess.TimeoutExpired:
                p.kill()
                code = 'no end after 10 minutes'
            said[x].seek(0)
            logger.info('The agent on %s:\n%s' % (x, said[x].read()))
            said[x].close()
            if code != 0:
                failed.append('%s: %s' % (x, code))
        assert not failed, 'an agent failed; the log has what it said: %s' % failed
        self.viewer = servers.Machine(os.path.join(self.work, 'viewer'), 'viewer')
        self.viewer.login(self.address, 'ann', people['ann'])
        self.people = people

        def both_there():
            """Each has handed in a result and its picture, and nobody is still at it."""
            self.viewer.garden('sync')
            self.shown = self.viewer.garden('show', 'shop/pay/card')
            last = {t['name'].split(' on ')[-1]: t.get('last') for t in self._tests()}
            there = self._kept()
            return (all(last.get(x) and {n['file']['name'] for n in last[x]['shots']} & there for x in ('a Mac', 'Linux'))
                    and 'running: shop' not in self.viewer.garden('status'))
        servers.until('a Mac and Linux handing in a result', both_there, 120, 5)

    @keyword
    def end_systems(self):
        if self.box:
            docker('rm', '-f', '-v', self.box, ok=False)
        if self.net:
            docker('network', 'rm', self.net, ok=False)
        for x in (self.serving, self.keycloak):
            if x is not None:
                x.stop()
        if self.work:
            shutil.rmtree(self.work, ignore_errors=True)

    def _machines(self):
        import sqlite3
        c = sqlite3.connect(self.viewer.db)
        found = c.execute("select json_extract(login, '$.name'), json_extract(login, '$.system'), json_extract(login, '$.who') from logins order by 2").fetchall()
        c.close()
        return found

    @keyword
    def both_work_with_one_server(self):
        found = self._machines()
        for x in ('mac', 'linux'):
            assert ('agent-on-' + x, x) in [(n, s) for n, s, _ in found], '%s isn\'t signed in: %s' % (x, found)
        system = docker('exec', self.box, 'sh', '-c', 'grep PRETTY /etc/os-release; uname -sm')
        servers.picture('Agents on Linux and a Mac work with the same server', [
            ('Signed in at %s, on this Mac alone' % self.address, '\n'.join('%-18s %-9s as %s' % x for x in found)), ('The Linux machine, a container on a network of its own', system),
            ('garden status, on a third machine', self.viewer.garden('status'))], 'systems')

    def _tests(self):
        import sqlite3
        c = sqlite3.connect(self.viewer.db)
        tests = [json.loads(r[0]) for r in c.execute('select test from tests')]
        c.close()
        return tests

    def _kept(self):
        """The pictures that are at the server."""
        return {n.split('.png')[0] + '.png' for _, _, names in os.walk(self.server) for n in names if '.png' in n}

    @keyword
    def both_handed_in_pictures(self):
        tests, kept = self._tests(), self._kept()
        for x in ('Linux', 'a Mac'):
            last = [t['last'] for t in tests if t['name'].endswith('on ' + x)][0]
            shots = [n['file']['name'] for n in last['shots']]
            assert last['passed'] and shots, '%s handed in no picture: %s' % (x, last)
            # The picture itself is at the server, not only its name.
            assert set(shots) & kept, 'the server has no %s: %s' % (shots, sorted(kept)[:20])
        assert "without Garden's listener" not in self.shown, self.shown
        servers.picture('An agent on Linux and one on a Mac each hand in a result with a screenshot', [('garden show shop/pay/card, on another machine', self.shown)], 'results')


    @keyword
    def both_attached_pictures_for_their_team_alone(self):
        self.viewer.garden('sync')
        told, ids = [], []
        for x in ('mac', 'linux'):
            said = self.viewer.agent(('show_ticket', {'ticket': 'till-' + x}))
            found = re.search(r'(\S+/[0-9a-f]{12}): a picture.*\n\s+note: As it looks on ' + x, said)
            assert found, said
            ids.append(found.group(1))
            told.append((x, found.group(0)))
        s = self.viewer.session()
        try:
            for i in ids:
                a = s.send('tools/call', {'name': 'show_attachment', 'arguments': {'attachment': i}})['result']['content']
                assert [c for c in a if c['type'] == 'image'], a
        finally:
            s.close()
        # Somebody of another team on the same server is told nothing of them, and doesn't get the file by its name either.
        eve = servers.Machine(os.path.join(self.work, 'stranger'), 'stranger')
        eve.login(self.address, 'eve', self.people['eve'])
        eve.garden('sync')
        import sqlite3
        c = sqlite3.connect(eve.db)
        assert not c.execute('select count(*) from tickets').fetchone()[0], 'a stranger has their tickets'
        token = c.execute('select token from team where id = 1').fetchone()[0]
        secret = c.execute('select secret from device').fetchone()[0]
        c.close()
        c = sqlite3.connect(self.viewer.db)
        names = [json.loads(r[0])['file']['name'] for r in c.execute("select ticket from tickets where id like '%/%'")]
        mine = c.execute('select token from team where id = 1').fetchone()[0], c.execute('select secret from device').fetchone()[0]
        c.close()
        assert len(names) == 2, names

        def ask(who, name):
            try:
                servers.fetch(self.address + '/files/' + name, None, {'Authorization': 'Bearer ' + who[0], 'Garden-Device': who[1]})
                return 200
            except urllib.error.HTTPError as e:
                return e.code
        answers = [(ask(mine, n), ask((token, secret), n)) for n in names]
        assert answers == [(200, 404)] * 2, answers
        servers.picture('Agents on Linux and a Mac attach pictures, which only their team can see', told + [('Somebody of another team asks the server for them', '\n'.join('%s: %d' % (n, b) for n, (_, b) in zip(names, answers)))], 'attached-systems')


if __name__ == '__main__':
    {'join': join}[sys.argv[1]](*sys.argv[2:])
