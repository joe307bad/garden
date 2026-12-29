"""Robot keywords for a machine that has never seen Garden: a Docker container that is a whole machine, with a Docker or
a systemd of its own. Nothing of the computer that runs the tests is changed."""
import functools
import http.server
import os
import platform
import re
import shutil
import subprocess
import tempfile
import threading

from robot.api import SkipExecution
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

from servers import ROOT, Machine, free_port, picture, until

LATEST = 'https://github.com/joe307bad/blood/releases/latest/download/'
IMAGES = ['quay.io/keycloak/keycloak:26.7.5', 'postgres:17-alpine', 'caddy:2.10-alpine']
SYSTEMD = 'garden-test-systemd'


def docker(*args, ok=True, stdin=None, wait=600):
    r = subprocess.run(['docker', *args], input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', timeout=wait)
    if ok and r.returncode:
        raise AssertionError('docker %s: %s' % (' '.join(args)[:200], r.stdout[-2000:]))
    return r.stdout


def passed_on(host, port, to):
    """Whoever connects to `host` at `port` talks to this computer's own port `to`."""
    import socket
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
            with socket.create_connection(('127.0.0.1', to)) as there:
                back = threading.Thread(target=copy, args=(there, self.request), daemon=True)
                back.start()
                copy(self.request, there)
                back.join(60)

    class Many(socketserver.ThreadingTCPServer):
        daemon_threads = allow_reuse_address = True
    s = Many((host, port), One)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def hide(text):
    """Passwords stay out of pictures and logs."""
    return re.sub(r'(with the password )\S+', r'\1…', text)


@library(scope='SUITE')
class clean_machine:
    def __init__(self):
        self.names, self.work, self.web = [], None, None

    @keyword
    def needs_docker(self):
        if shutil.which('docker') is None or subprocess.run(['docker', 'info'], capture_output=True).returncode:
            raise SkipExecution("needs Docker, which isn't running here")
        # Release files are served from here, as GitHub would.
        if self.work is None:
            self.work = tempfile.mkdtemp(prefix='garden-clean-')
            files = os.path.join(self.work, 'files')
            os.makedirs(files)
            for f in ('install.sh', 'install.ps1'):
                shutil.copy(os.path.join(ROOT, 'garden', 'server', f), files)
            handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=files)
            handler.log_message = lambda *a: None
            self.web = http.server.ThreadingHTTPServer(('0.0.0.0' if platform.system() == 'Linux' else '127.0.0.1', 0), handler)
            threading.Thread(target=self.web.serve_forever, daemon=True).start()

    @keyword
    def end_clean_machines(self):
        for n in self.names:
            docker('rm', '-f', '-v', n, ok=False)
        self.names = []

    # --- with Docker: the install script

    def _with_docker(self):
        port, name = free_port(), 'garden-clean-%s' % os.urandom(4).hex()
        docker('run', '-d', '--privileged', '--name', name, '--add-host', 'host.docker.internal:host-gateway', '-p', '127.0.0.1:%d:%d' % (port, port), '-e', 'DOCKER_TLS_CERTDIR=', 'docker:28-dind')
        self.names.append(name)
        until('Docker starting in the clean machine', lambda: 'Server Version' in docker('exec', name, 'docker', 'info', ok=False), 60, 1)
        docker('exec', name, 'apk', 'add', '-q', 'curl')
        # Its images come from here, not over the network once more. Garden's own isn't published before the release.
        for i in IMAGES:
            if subprocess.run(['docker', 'image', 'inspect', i], capture_output=True).returncode:
                docker('pull', '-q', i)
        subprocess.run(['sh', '-c', 'docker save %s garden-test:1 garden-test:2 | docker exec -i %s docker load -q' % (' '.join(IMAGES), name)], check=True, capture_output=True, timeout=600)
        return name, port

    def _image(self):
        """Two versions of Garden's image, as two releases have."""
        subprocess.run(['sh', os.path.join(ROOT, 'garden', 'server', 'image.sh'), 'garden-test:1'], check=True, capture_output=True)
        docker('build', '-q', '-t', 'garden-test:2', '-', stdin='FROM garden-test:1\nLABEL version=2\n')

    def _sh(self, name, command, ok=True, image='garden-test:1', env=()):
        """A command as somebody types it there. What GitHub will serve comes from this computer."""
        command = command.replace(LATEST, 'http://host.docker.internal:%d/' % self.web.server_address[1])
        more = [x for e in env for x in ('-e', e)]
        return docker('exec', '-w', '/root', '-e', 'GARDEN_IMAGE=' + image, *more, name, 'sh', '-euc', command, ok=ok)

    def _signs_in(self, url, said, machine, user='ann'):
        password = re.search(r'with the password (\S+)', said)
        if not password:
            raise AssertionError('the script named no password: ' + said)
        return machine.login(url, user, password.group(1))

    @keyword
    def the_script_starts_everything(self):
        self._image()
        name, port = self._with_docker()
        said = self._sh(name, 'curl -fsSL -o install.sh %sinstall.sh; sh install.sh --address 127.0.0.1 --port %d --person ann' % (LATEST, port))
        url = 'http://127.0.0.1:%d' % port
        ann = Machine(self.work, 'script-ann')
        signed = self._signs_in(url, said, ann)
        saved = ann.agent(('save_app', {'id': 'till', 'name': 'Till'}))
        assert 'server has it' in saved, saved
        status = self._sh(name, 'sh install.sh status; ls -ld garden-server garden-server/.env')
        assert 'drwx------' in status and '-rw-------' in status, status
        picture('One script on a clean machine with Docker starts Garden and Keycloak, ready to sign in', [
            ('sh install.sh', hide(said)), ('Another machine signs in there', signed), ('An agent on it saves something', saved), ('sh install.sh status', status)], 'script')
        self.set_up = (name, port, ann)

    @keyword
    def running_it_again_keeps_everything(self):
        if getattr(self, 'set_up', None) is None:
            self.the_script_starts_everything()
        name, port, ann = self.set_up
        before = self._sh(name, 'docker inspect -f "{{.Image}}" garden-garden-1; cat garden-server/.env | cksum; ls garden-server')
        said = self._sh(name, 'sh install.sh', image='garden-test:2')
        after = self._sh(name, 'docker inspect -f "{{.Image}}" garden-garden-1')
        assert after.strip() not in before, 'it still runs the old image'
        assert 'with the password' not in said, 'it names a first password again'
        # The device that was signed in goes on, and what the server has reaches another one.
        saved = ann.agent(('save_app', {'id': 'later', 'name': 'After the Update'}))
        assert 'server has it' in saved, saved
        # A backup, everything taken away, and the backup put back.
        backup = self._sh(name, 'sh install.sh backup /root/b.tar.gz; ls -l /root/b.tar.gz')
        lost = ann.agent(('save_app', {'id': 'lost', 'name': 'After the Backup'}))
        removed = self._sh(name, 'sh install.sh remove; docker volume ls -q; ls -a', env=['GARDEN_YES=1'])
        assert 'garden_garden' not in removed and 'garden-server' not in removed, removed
        restored = self._sh(name, 'sh install.sh restore /root/b.tar.gz', image='garden-test:2')
        bob = Machine(self.work, 'again-bob')
        # The password that ann chose is in Keycloak's data, which came back too.
        bob.login('http://127.0.0.1:%d' % port, 'ann', 'a new password 1')
        there = bob.garden('status')
        assert 'Till' in there and 'After the Update' in there, there
        picture('Running the script again updates the server and keeps its data', [
            ('sh install.sh, with a newer Garden', said), ('The machine that was signed in goes on', saved), ('A backup', backup), ('Everything is removed', removed),
            ('The backup is put back', hide(restored)), ('A new machine signs in and finds everything: garden status', there)], 'again')

    @keyword
    def the_guide_is_enough(self):
        """Every command of the page, word for word, but for the address, which isn't on the internet here."""
        with open(os.path.join(ROOT, 'site', 'docs', 'garden', 'host.mdx'), encoding='utf-8') as f:
            page = f.read()
        steps = re.findall(r'^```sh (\w+)\n(.*?)^```', page, re.S | re.M)
        assert [s for s, _ in steps] == ['install', 'status', 'update', 'backup', 'restore', 'remove'], str(steps)
        self._image()
        name, port = self._with_docker()
        shown, ann, first = [], Machine(self.work, 'guide-ann'), ''
        for step, command in steps:
            typed = command.replace('--address garden.example.com', '--address 127.0.0.1 --port %d' % port)
            # Somebody answers yes where it asks; there is no terminal here to type it at.
            said = self._sh(name, typed, env=['GARDEN_YES=1'] if step in ('restore', 'remove') else [])
            shown.append(('$ ' + typed.strip(), hide(said)))
            if step == 'install':
                self._signs_in('http://127.0.0.1:%d' % port, said, ann, 'me')
                first = ann.agent(('save_app', {'id': 'till', 'name': 'Till'}))
                assert 'server has it' in first, first
            elif step != 'remove':
                more = ann.agent(('save_app', {'id': step, 'name': step.title()}))
                assert 'server has it' in more, 'after %s: %s' % (step, more)
        assert 'garden_garden' not in self._sh(name, 'docker volume ls -q')
        picture('The site\'s instructions are enough to host Garden', shown, 'guide')

    # --- without Docker: one file, on a machine with systemd

    def _with_systemd(self, port):
        docker('build', '-q', '-t', SYSTEMD, '-', stdin='FROM debian:13-slim\nRUN apt-get update -qq && apt-get install -y -qq --no-install-recommends systemd >/dev/null && rm -rf /var/lib/apt/lists/*\nSTOPSIGNAL SIGRTMIN+3\nCMD ["/lib/systemd/systemd"]\n')
        name = 'garden-clean-%s' % os.urandom(4).hex()
        docker('run', '-d', '--privileged', '--cgroupns=private', '--tmpfs', '/run', '--name', name, '--add-host', 'host.docker.internal:host-gateway', '-p', '127.0.0.1:%d:%d' % (port, port), SYSTEMD)
        self.names.append(name)
        until('systemd starting', lambda: docker('exec', name, 'systemctl', 'is-system-running', ok=False).strip() in ('running', 'degraded'), 60, 1)
        arch = {'arm64': 'aarch64', 'aarch64': 'aarch64'}.get(platform.machine(), 'x86_64')
        docker('cp', os.path.join(ROOT, 'target', 'linux', 'garden-' + arch), name + ':/usr/local/bin/garden')
        return name

    @keyword
    def one_file_is_a_server(self):
        team = BuiltIn().get_library_instance('teamwork')
        k, port = team._keycloak(), free_port()
        name = self._with_systemd(port)
        if platform.system() == 'Linux':
            # Docker on a Mac lets a container reach what only listens on this computer itself. On Linux it doesn't.
            bridge = docker('network', 'inspect', 'bridge', '--format', '{{(index .IPAM.Config 0).Gateway}}').strip()
            passed_on(bridge, k.port, k.port)
        inside = k.issuer.replace('127.0.0.1', 'host.docker.internal')
        said = docker('exec', name, 'garden', 'service', 'install', '--login', k.issuer, '--login-inside', inside, '--port', str(port), '--plain')
        url = 'http://127.0.0.1:%d' % port
        ann = Machine(self.work, 'file-ann')
        until('the server answering', lambda: subprocess.run(['curl', '-fs', url + '/login'], capture_output=True).returncode == 0, 30, 0.5)
        signed = ann.login(url, 'ann')
        saved = ann.agent(('save_app', {'id': 'till', 'name': 'Till'}))
        assert 'server has it' in saved, saved
        system = docker('exec', name, 'sh', '-c', 'grep PRETTY /etc/os-release; ls -l /usr/local/bin; ldd /usr/local/bin/garden 2>&1; which docker java psql || echo "no docker, java or psql"; garden service status')
        picture('One downloaded file runs the server on a clean Linux machine', [
            ('The machine', system), ('garden service install --login KEYCLOAK', said), ('Another machine signs in there', signed), ('An agent on it saves something', saved)], 'file-linux')
        self.service = (name, port, ann)

    @keyword
    def it_starts_again_by_itself(self):
        if getattr(self, 'service', None) is None or self.service[0] not in self.names:
            self.one_file_is_a_server()
        name, port, ann = self.service
        url = 'http://127.0.0.1:%d' % port
        up = lambda: subprocess.run(['curl', '-fs', url + '/login'], capture_output=True).returncode == 0
        shown = []
        for title, act in (('The server\'s process is killed', ['exec', name, 'sh', '-c', 'kill -9 $(systemctl show -p MainPID --value garden)']), ('The whole machine restarts', ['restart', '-t', '20', name])):
            i = len(shown)
            a = ann.agent(('save_app', {'id': 'before%d' % i, 'name': 'Saved Before %d' % i}))
            assert 'server has it' in a, a
            pid = docker('exec', name, 'systemctl', 'show', '-p', 'MainPID', '--value', 'garden').strip()
            docker(*act)
            until('it answering again', lambda: up() and docker('exec', name, 'systemctl', 'show', '-p', 'MainPID', '--value', 'garden', ok=False).strip() not in (pid, '0', ''), 60, 0.5)
            b = ann.agent(('save_app', {'id': 'after%d' % i, 'name': 'Saved After %d' % i}))
            assert 'server has it' in b, b
            shown.append((title, 'Before: %s\nAfter: %s\n%s' % (a.strip(), b.strip(), docker('exec', name, 'garden', 'service', 'status'))))
        new = Machine(self.work, 'restart-new')
        new.login(url, 'ann')
        there = new.garden('status')
        for w in ('Saved Before 0', 'Saved After 0', 'Saved Before 1', 'Saved After 1'):
            assert w in there, there
        shown.append(('A new machine finds everything: garden status', there))
        picture('The server starts again by itself, with nothing lost', shown, 'restart-linux')

    # --- a private network

    @keyword
    def the_same_setup_on_a_private_network(self):
        """Two machines on a network of their own: one is set up by the script, at its IP address; an agent on the other
        signs in there, and does it all from inside."""
        self._image()
        name, _ = self._with_docker()
        net = 'garden-private-%s' % os.urandom(4).hex()
        docker('network', 'create', '--internal', '--subnet', '10.213.%d.0/24' % os.urandom(1)[0], net)
        try:
            docker('network', 'connect', net, name)
            ip = docker('inspect', '-f', '{{(index .NetworkSettings.Networks "%s").IPAddress}}' % net, name).strip()
            said = self._sh(name, 'curl -fsSL -o install.sh %sinstall.sh; sh install.sh --address %s --person ann' % (LATEST, ip))
            password = re.search(r'with the password (\S+)', said).group(1)
            url = 'http://%s:8437' % ip
            arch = {'arm64': 'aarch64', 'aarch64': 'aarch64'}.get(platform.machine(), 'x86_64')
            docker('build', '-q', '-t', 'garden-test-agent', '-', stdin='FROM python:3.13-alpine\nRUN apk add -q git\n')
            agent = name + '-agent'
            docker('run', '-d', '--name', agent, '--network', net, '-v', os.path.join(ROOT, 'target', 'linux', 'garden-' + arch) + ':/usr/local/bin/garden:ro',
                   '-v', os.path.dirname(os.path.abspath(__file__)) + ':/steps:ro', 'garden-test-agent', 'sleep', '3600')
            self.names.append(agent)
            outside = docker('exec', agent, 'sh', '-c', 'wget -q -T 5 -O /dev/null https://github.com 2>&1 && echo "reaches the internet" || echo "no way to the internet"')
            assert 'no way' in outside, outside
            work = docker('exec', '-e', 'PYTHONDONTWRITEBYTECODE=1', agent, 'python3', '-c',
                          "import sys; sys.path.insert(0, '/steps'); import servers\n"
                          "m = servers.Machine('/w', 'agent')\n"
                          "print(m.login(%r, 'ann', %r))\n"
                          "print(m.agent(('save_app', {'id': 'till', 'name': 'Till'})))\n"
                          "print(m.garden('sync')); print(m.garden('status'))" % (url, password))
            assert 'server has it' in work and 'Till' in work, work
            picture('The same setup works over a private network', [
                ('The network has two machines, and no way out', docker('network', 'inspect', net, '-f', '{{range .Containers}}{{.IPv4Address}}  {{end}}internal: {{.Internal}}') + outside),
                ('sh install.sh --address ' + ip, hide(said)), ('An agent on the other machine signs in and works', work)], 'networks-private')
        finally:
            for n in self.names:
                docker('network', 'disconnect', '-f', net, n, ok=False)
            docker('network', 'rm', net, ok=False)
