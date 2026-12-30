"""Garden's app on a Mac or on a simulated iPhone, opened on a database of its own and pressed by itself:
nothing here touches the pointer or the keyboard, and Mac windows stay behind all others."""
import os, plistlib, shutil, sqlite3, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import many


def simctl(*args):
    done = subprocess.run(['xcrun', 'simctl', *args], capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(f'simctl {" ".join(args)}: {done.stderr.strip()[-500:]}')
    return done.stdout.strip()


class Mac:
    """`app` is an unsealed Garden.app: see apps.sh."""
    least = 60  # milliseconds that a press waits at least after the page before it

    def __init__(self, app):
        self.app, self.process = app, None
        self.folder = tempfile.mkdtemp(prefix='garden-device-')
        self.db, self.log = os.path.join(self.folder, 'garden.db'), os.path.join(self.folder, 'said.txt')

    def fill(self, hub=None):
        """A busy team's data; `hub` is a server that takes this device in, or its address."""
        self.stop()
        for old in os.listdir(self.folder):
            path = os.path.join(self.folder, old)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
        many.fill(self.db)
        if hub:
            with sqlite3.connect(self.db) as db:
                db.execute("INSERT OR REPLACE INTO team VALUES (1, ?, 'x.e30.x', '', '')", (getattr(hub, 'url', hub),))

    def start(self, place, clicks='', words=''):
        self.stop()
        env = dict(os.environ, GARDEN_DB=self.db, PLASMA_BEHIND='1', PLASMA_CLICKS=clicks, PLASMA_TYPE=words)
        with open(self.log, 'w') as log:
            self.process = subprocess.Popen([os.path.join(self.app, 'Contents/MacOS/Garden'), '--show', place], stderr=log, env=env)

    def said(self):
        return open(self.log, errors='replace').read().splitlines() if os.path.exists(self.log) else []

    def wait_for(self, count):
        """Waits until so many presses were answered: the first within a minute, and none over six seconds."""
        begun = time.time()
        while True:
            said = self.said()
            done = [l for l in said if l.startswith('click ')]
            if len(done) >= count:
                return said
            if time.time() - begun > 60 + 6 * len(done):
                raise AssertionError(f'only {len(done)} of {count} presses were answered: {said[-3:]}')
            time.sleep(0.2)

    def picture(self, path):
        import screen
        screen.window_picture(self.process.pid, path)

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
        self.process = None

    def close(self):
        self.stop()
        shutil.rmtree(self.folder, ignore_errors=True)


class Phone(Mac):
    """A simulated iPhone made for this, or the booted one that PHONE names."""
    least = 600  # pages slide in for a third of a second, and UIKit takes no press before they are there

    def __init__(self, app):
        self.app, self.process, self.made = app, None, ''
        self.id = os.environ.get('PHONE') or ''
        if not self.id:
            runtime = [l.split()[-1] for l in simctl('list', 'runtimes', 'ios').splitlines() if l.startswith('iOS ') and 'unavailable' not in l][-1]
            self.id = self.made = simctl('create', 'GardenPages', 'iPhone 17 Pro', runtime)
            simctl('boot', self.id)
            simctl('bootstatus', self.id, '-b')
        with open(os.path.join(app, 'Info.plist'), 'rb') as f:
            self.bundle = plistlib.load(f)['CFBundleIdentifier']
        simctl('install', self.id, app)
        # In the phone's own storage: a simulator can't write to every folder of the Mac.
        support = os.path.join(simctl('get_app_container', self.id, self.bundle, 'data'), 'Library', 'Application Support')
        self.folder = support
        os.makedirs(self.folder, exist_ok=True)
        self.db, self.log = os.path.join(self.folder, 'garden.db'), os.path.join(self.folder, 'said.txt')

    def start(self, place, clicks='', words=''):
        self.stop()
        if os.path.exists(self.log):
            os.remove(self.log)
        more = [x for name, x in (('-PlasmaClicks', clicks), ('-PlasmaType', words)) if x for x in (name, x)]
        simctl('launch', f'--stderr={self.log}', self.id, self.bundle, '-PlasmaOpen', place, *more)

    def picture(self, path):
        simctl('io', self.id, 'screenshot', path)

    def stop(self):
        subprocess.run(['xcrun', 'simctl', 'terminate', self.id, self.bundle], capture_output=True)

    def close(self):
        self.stop()
        if self.made:
            subprocess.run(['xcrun', 'simctl', 'delete', self.made], capture_output=True)


def of(kind, app):
    return Phone(app) if kind == 'phone' else Mac(app)
