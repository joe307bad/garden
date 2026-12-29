"""One server on the internet, and machines of three systems that work with it: .github/workflows/systems.yml.

  systems.py host FOLDER              Keycloak and `garden serve` on this machine, reached over the internet through
                                      a tunnel of pinggy.io's; FOLDER/address.json says where. Runs until killed.
  systems.py join ADDRESS.json WORK   this machine signs in there, runs a small test, and hands in its result.

The people and the data are made up, and the server is gone some minutes later."""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import servers  # noqa: E402

try:
    from robot.api.deco import keyword, library
    from robot.libraries.BuiltIn import BuiltIn
except ImportError:
    keyword = library = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda f: f))
    BuiltIn = None

SYSTEM = {'Darwin': 'mac', 'Linux': 'linux', 'Windows': 'windows'}[platform.system()]


def tunnel(port, folder, name):
    """An https address for a port of this machine, over ssh by pinggy.io, which needs no account and lasts an hour."""
    key, log = os.path.join(folder, 'tunnel-key'), os.path.join(folder, name + '-tunnel.log')
    if not os.path.exists(key):
        subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', key], check=True)
    subprocess.Popen(['ssh', '-T', '-p', '443', '-i', key, '-o', 'StrictHostKeyChecking=accept-new', '-o', 'UserKnownHostsFile=' + os.path.join(folder, 'known_hosts'), '-o', 'ServerAliveInterval=20',
                      '-o', 'ExitOnForwardFailure=yes', '-R', '0:127.0.0.1:%d' % port, 'free.pinggy.io'],
                     stdin=subprocess.DEVNULL, stdout=open(log, 'w'), stderr=subprocess.STDOUT)
    return servers.until('a tunnel', lambda: re.search(r'https://[a-z0-9-]+\.(run\.pinggy-free\.link|free\.pinggy\.net)', open(log).read()), 60, 0.5).group(0)


def host(folder):
    os.makedirs(folder, exist_ok=True)
    folder = os.path.abspath(folder)
    login, port = servers.free_port(), servers.free_port()
    # Garden and Keycloak share one address, behind a web server, as the install script sets them up.
    front = servers.free_port()
    with open(os.path.join(folder, 'Caddyfile'), 'w') as f:
        f.write(':%d {\n\t@people path /realms/* /resources/* /js/*\n\treverse_proxy @people 127.0.0.1:%d {\n\t\theader_up X-Forwarded-Proto https\n\t}\n\treverse_proxy 127.0.0.1:%d {\n\t\tflush_interval -1\n\t}\n}\n' % (front, login, port))
    subprocess.run(['docker', 'run', '-d', '--network', 'host', '-v', os.path.join(folder, 'Caddyfile') + ':/etc/caddy/Caddyfile:ro', 'caddy:2.10-alpine'], check=True)
    at = garden = tunnel(front, folder, 'garden')
    k = servers.Keycloak(folder, login, address=at)
    k.ready()
    people = {'ann': os.urandom(9).hex(), 'bob': os.urandom(9).hex()}
    for name, password in people.items():
        k.person(name, 'home', password)
    s = servers.Server(os.path.join(folder, 'server'), k.issuer, port, '--behind-proxy', '--listen', '127.0.0.1', '--login-inside', k.near + '/realms/garden').start()
    servers.until('the server being reachable over the internet', lambda: 'issuer' in servers.fetch(garden + '/login') and servers.fetch(k.issuer), 120, 2)
    with open(os.path.join(folder, 'address.json.new'), 'w') as f:
        json.dump({'server': garden, 'people': people}, f)
    os.replace(os.path.join(folder, 'address.json.new'), os.path.join(folder, 'address.json'))
    s.p.wait()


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
    who = 'ann' if SYSTEM == 'mac' else 'bob'
    m = servers.Machine(os.path.abspath(work), 'agent-on-' + SYSTEM)
    with open(os.path.join(m.shop, 'till.txt'), 'w') as f:
        f.write('cash, card')
    os.makedirs(os.path.join(m.shop, 'tests'), exist_ok=True)
    shot = servers.picture('The till of the shop, on ' + SYSTEM, [('Payments it takes', 'cash, card'), ('This machine', platform.platform())], 'till', m.home)
    # The repository has a test for each system; each machine runs its own.
    for x, called in (('mac', 'a Mac'), ('linux', 'Linux'), ('windows', 'Windows')):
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
        # A free tunnel breaks off now and then. As Garden then says, what is left goes with `garden sync`.
        for _ in range(8):
            sent = m.garden('sync', ok=False)
            print(sent)
            if sent.startswith('sent') and 'aren\'t' not in sent:
                break
            time.sleep(10)
        else:
            raise AssertionError('the result isn\'t at the server')
    finally:
        s.close()


@library(scope='SUITE')
class systems:
    """What somebody else on that server sees, once all three have been there."""

    def __init__(self):
        self.viewer = None

    @keyword
    def wait_for_all_three_systems(self, address, minutes='12'):
        with open(address) as f:
            a = json.load(f)
        self.address = a['server']
        self.server = os.path.join(os.path.dirname(os.path.abspath(address)), 'server')
        self.viewer = servers.Machine(os.path.join(os.path.dirname(os.path.abspath(address)), 'viewer'), 'viewer')
        self.viewer.login(a['server'], 'ann', a['people']['ann'])

        def all_there():
            """Each has handed in a result and its picture, and nobody is still at it: this server ends with the test."""
            self.viewer.garden('sync')
            self.shown = self.viewer.garden('show', 'shop/pay/card')
            last = {t['name'].split(' on ')[-1]: t.get('last') for t in self._tests()}
            there = self._kept()
            return (all(last.get(x) and {n['file']['name'] for n in last[x]['shots']} & there for x in ('a Mac', 'Linux', 'Windows'))
                    and 'running: shop' not in self.viewer.garden('status'))
        servers.until('a Mac, Linux and Windows handing in a result', all_there, float(minutes) * 60, 10)

    def _machines(self):
        import sqlite3
        c = sqlite3.connect(self.viewer.db)
        found = c.execute("select json_extract(login, '$.name'), json_extract(login, '$.system'), json_extract(login, '$.who') from logins order by 2").fetchall()
        c.close()
        return found

    @keyword
    def three_systems_work_with_one_server(self):
        found = self._machines()
        for x in ('mac', 'linux', 'windows'):
            assert ('agent-on-' + x, x) in [(n, s) for n, s, _ in found], '%s isn\'t signed in: %s' % (x, found)
        servers.picture('Agents on Linux, Windows and a Mac work with the same server', [
            ('Signed in at ' + self.address, '\n'.join('%-18s %-9s as %s' % x for x in found)), ('garden status, on a fourth machine', self.viewer.garden('status'))], 'systems')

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
    def linux_and_windows_handed_in_pictures(self):
        tests, kept = self._tests(), self._kept()
        for x in ('Linux', 'Windows'):
            last = [t['last'] for t in tests if t['name'].endswith('on ' + x)][0]
            shots = [n['file']['name'] for n in last['shots']]
            assert last['passed'] and shots, '%s handed in no picture: %s' % (x, last)
            # The picture itself is at the server, not only its name.
            assert set(shots) & kept, 'the server has no %s: %s' % (shots, sorted(kept)[:20])
        assert "without Garden's listener" not in self.shown, self.shown
        servers.picture('Agents on Linux and Windows each hand in a result with a screenshot', [('garden show shop/pay/card, on another machine', self.shown)], 'results')

    @keyword
    def the_server_is_on_the_internet(self):
        import socket
        name = self.address.split('//')[1]
        servers.picture('The same setup works over the internet', [
            ('The server\'s address, and what the internet says of it', '%s\n%s' % (self.address, ', '.join(sorted({x[4][0] for x in socket.getaddrinfo(name, 443)})))),
            ('Machines that signed in there, each on a network of its own', '\n'.join('%-18s %s' % x[:2] for x in self._machines()))], 'networks-internet')


if __name__ == '__main__':
    {'host': host, 'join': join}[sys.argv[1]](*sys.argv[2:])
