"""Robot keywords for where a ticket's results come from: real runs of Robot, handed in by agents on a person's own machine
and on a cloud agent's, and what the dots for them look like in the apps' own pictures, without their colours."""
import json, os, re, shutil, subprocess, time

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

import dots as buttons
import screen as pictures

# Each ticket, its tests and where they run. `late` gets another commit afterwards; `new` never runs.
TICKETS = {'own': 'Ran at home', 'cloud': 'Ran in the cloud', 'both': 'Ran in both', 'bad-own': 'Broke at home', 'bad-cloud': 'Broke in the cloud', 'bad-both': 'Broke in both', 'late': 'Ran before', 'new': 'Never ran'}
HOME = {'own': True, 'both': True, 'bad-own': False, 'bad-both': False, 'late': True}
CLOUD = {'cloud': True, 'both': True, 'bad-cloud': False, 'bad-both': False}
# What the dot of each must look like: its outline, and its inside.
LOOKS = {'own': ('round', 'full'), 'cloud': ('square', 'full'), 'both': ('half', 'full'), 'bad-own': ('round', 'crossed'), 'bad-cloud': ('square', 'crossed'), 'bad-both': ('half', 'crossed'), 'late': ('round', 'hollow'), 'new': ('round', 'hollow')}
OWN, AWAY = "a person's own machine", "a cloud agent's machine"
SAYS = {'own': 'passed, on ' + OWN, 'cloud': 'passed, on ' + AWAY, 'both': 'passed, on %s and %s' % (OWN, AWAY), 'bad-own': 'failed, on %s: ' % OWN, 'bad-cloud': 'failed, on %s: ' % AWAY,
        'bad-both': 'failed, on %s and %s: ' % (OWN, AWAY), 'late': 'no results at this commit: ', 'new': 'not checked yet'}


class Session:
    """An agent's session with the real `garden mcp`, on a machine of a name and a kind of its own."""
    def __init__(self, folder, database, machine, **env):
        # Nothing of the machine that runs this test says what kind the pretended one is.
        clean = {k: v for k, v in os.environ.items() if k not in ('GARDEN_TURN', 'GARDEN_MACHINE_KIND', 'CLAUDE_CODE_REMOTE', 'CODESPACES', 'GITHUB_ACTIONS')}
        self.env = dict(clean, GARDEN_DB=database, GARDEN_MACHINE=machine, GARDEN_PLACES='/nonexistent.toml', **env)
        self.folder, self.asked = folder, 0
        self.p = subprocess.Popen(['garden', 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=folder, env=self.env)
        self._say('initialize', id=0, params={'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}})
        self._say('notifications/initialized')

    def _say(self, method, **more):
        self.p.stdin.write(json.dumps({'jsonrpc': '2.0', 'method': method, **more}) + '\n')
        self.p.stdin.flush()

    def call(self, name, /, **arguments):
        self.asked += 1
        self._say('tools/call', id=self.asked, params={'name': name, 'arguments': arguments})
        for line in self.p.stdout:
            said = json.loads(line)
            if said.get('id') == self.asked:
                text = '\n'.join(c.get('text', '') for c in said.get('result', {}).get('content', []))
                assert 'error' not in said and not said['result'].get('isError'), '%s: %s' % (name, said)
                return text
        raise AssertionError('%s: garden mcp ended' % name)

    def turn(self, agent, **more):
        """Takes a turn, and gives what runs tests in it, as Garden says to."""
        said = self.call('start_run', app='shop', agent=agent, **more)
        assert 'It is your turn' in said, said
        named = lambda what: re.search(what + "='([^']*)'", said).group(1)
        env = dict(self.env, **{k: named(k) for k in ('GARDEN_TURN', 'GARDEN_DB', 'GARDEN_BIN')})
        out = re.search(r"--outputdir '([^']*)'", said).group(1)
        listener = re.search(r"--listener '([^']*)'", said).group(1)
        return ['robot', '--listener', listener, '--outputdir', out], env, out

    def end(self):
        self.p.stdin.close()
        self.p.wait(20)


@library(scope='SUITE')
class origins:
    def __init__(self):
        self.folder = self.database = self.away = self.run = None

    def _git(self, *args):
        subprocess.run(['git', '-c', 'user.email=test@example.com', '-c', 'user.name=test', *args], cwd=self.folder, check=True, capture_output=True)

    @keyword
    def make_results_from_two_machines(self, folder):
        """A shop whose tests ran on a person's own machine and on a cloud agent's. Gives the database."""
        shutil.rmtree(folder, ignore_errors=True)
        self.folder, self.database = os.path.join(folder, 'shop'), os.path.join(folder, 'garden.db')
        os.makedirs(os.path.join(self.folder, 'tests'))
        tests = '*** Test Cases ***\n'
        for where, ran in (('home', HOME), ('cloud', CLOUD)):
            for t, good in ran.items():
                tests += '%s %s\n    [Tags]    case:shop/sell/%s\n    %s\n' % (t, where, t, 'Log    fine' if good else 'Fail    the till is shut')
        tests += 'new never\n    [Tags]    case:shop/sell/new\n    Log    fine\nslow cloud\n    [Tags]    case:shop/sell/new\n    Sleep    60s\n'
        with open(os.path.join(self.folder, 'tests', 'shop.robot'), 'w') as f:
            f.write(tests)
        self._git('init', '-q', '-b', 'main', '.'), self._git('add', '.'), self._git('commit', '-qm', 'one'), self._git('branch', 'late')
        home = Session(self.folder, self.database, 'joes-mac')
        # As Claude Code says it of its own machines: nobody sets anything for Garden.
        away = Session(self.folder, self.database, 'cloud-7', CLAUDE_CODE_REMOTE='true')
        home.call('save_app', id='shop', name='Shop', tests={'folder': 'tests'})
        home.call('save_scenario', app='shop', id='sell', name='Sell', cases=[{'id': t, 'name': t} for t in TICKETS])
        for t, name in TICKETS.items():
            home.call('save_ticket', id=t, name=name, app='shop', criteria=['It sells'], cases=['shop/sell/' + t], branch='late' if t == 'late' else 'main')
        for s, agent, ran, where in ((home, 'Claude', HOME, 'home'), (away, 'Helper', CLOUD, 'cloud')):
            command, env, out = s.turn(agent)
            for t in ran:
                command += ['--test', '%s %s' % (t, where)]
            r = subprocess.run(command + [os.path.join(self.folder, 'tests')], cwd=self.folder, env=env, capture_output=True, text=True, timeout=120)
            logger.info(r.stdout)
            said = s.call('add_evidence', output=os.path.join(out, 'output.xml'))
            assert 'Recorded %d tests' % len(ran) in said, said
            s.call('end_run')
        self._git('checkout', '-q', 'late'), self._git('commit', '-q', '--allow-empty', '-m', 'two'), self._git('checkout', '-q', 'main')
        for t in TICKETS:
            if t != 'new':
                home.call('check_gates', ticket=t)
        home.end(), away.end()
        subprocess.run(['sqlite3', self.database, 'pragma wal_checkpoint(truncate)', "update tickets set ticket = json_set(ticket, '$.created', strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 day'))"], check=True, capture_output=True)
        return self.database

    @keyword
    def a_cloud_agent_runs_tests(self):
        """Robot runs a test for a minute, in a cloud agent's turn for a ticket. The agent says nothing else of it."""
        self.away = Session(self.folder, self.database, 'cloud-7', CLAUDE_CODE_REMOTE='true')
        command, env, _ = self.away.turn('Helper', ticket='new')
        self.run = subprocess.Popen(command + ['--test', 'slow cloud', os.path.join(self.folder, 'tests')], cwd=self.folder, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)

    @keyword
    def an_agent_at_home_works_on(self, ticket, gate):
        self.away = Session(self.folder, self.database, 'joes-mac')
        self.away.call('start_work', ticket=ticket, gate=gate, agent='Claude')

    @keyword
    def nobody_works(self):
        if self.run:
            self.run.terminate()
            self.run.wait(30)
        if self.away:
            self.away.end()
        self.run = self.away = None

    @keyword
    def results_as_they_are_now(self):
        """A copy of the database with what was written last, which SQLite keeps beside it while others have it open."""
        now = os.path.join(os.path.dirname(self.database), 'now.db')
        if os.path.exists(now):
            os.remove(now)
        subprocess.run(['sqlite3', self.database, ".backup '%s'" % now], check=True, capture_output=True)
        return now

    # --- what the dots look like

    def _mac(self, pid, path):
        """Each ticket's dot for its tests in the Mac window, in its picture: the middle, in pixels, and pixels a point."""
        inside = BuiltIn().get_library_instance('dots')
        where = buttons.FIND % (buttons.MAC, buttons.SAYS % ('NSButton', 'Scenario passed'))
        # No format with numbers: the debugger can't give those to a function that takes any number of things.
        number = '(id)[(id)[(Class)objc_getClass("NSNumber") numberWithDouble:(double)(%s)] stringValue]'
        where += buttons.NEW % 'w' + 'for (unsigned long i = 0; i < (unsigned long)[theFound count]; i++) { id v = (id)[theFound objectAtIndex:i]; struct Four r = (struct Four)[v convertRect:(struct Four)[v bounds] toView:(id)0]; ' \
                 'double high = ((struct Four)[(id)[v window] frame]).height; (void)[w addObject:' + number % 'r.x + r.width / 2' + ']; (void)[w addObject:' + number % 'high - r.y - r.height / 2' + ']; (void)[w addObject:(id)[v accessibilityLabel]]; } '
        said = inside._tell(where, buttons.JOINED).split('|')
        pictures.window_picture(int(pid), path)
        wide, _, rows = pictures.pixels(path)
        width = float(inside._tell('double theWide = ((struct Four)[(id)[%s window] frame]).width; ' % buttons.MAC, number % 'theWide'))
        scale, out = wide / width, []
        for x, y, label in zip(said[::3], said[1::3], said[2::3]):
            out.append((float(x) * scale, float(y) * scale, label))
        return rows, scale, 13.0, out

    def _iphone(self, path):
        rows_ = BuiltIn().get_library_instance('rows')
        s = BuiltIn().get_library_instance('screen')
        rows_._still()
        lines = rows_._rows()
        pictures.picture(s.phone, path)
        wide, _, rows = pictures.pixels(path)
        # The app's own width: what can be slid sideways is wider than the screen.
        scale = round(wide / float(rows_._ask('tree-width')))
        return rows, scale, 9.6, [(d[2].middle[0] * scale, d[2].middle[1] * scale, b.text) for b, _, d, _ in lines]

    def _look(self, rows, scale, size, x, y):
        """A dot's outline and inside, from how light its picture is at a few points: no colour is used."""
        # Its own middle, from the pixels that aren't the ground: where the app says its control is can be a pixel off.
        reach, left, top = int((size / 2 + 3) * scale), int(x), int(y)
        grey = lambda px, py: sum(c * p for c, p in zip((0.299, 0.587, 0.114), rows[py][px * 4:px * 4 + 3]))
        back = grey(left - reach, top - reach)
        far = {(px, py): abs(grey(px, py) - back) for px in range(left - reach, left + reach + 1) for py in range(top - reach, top + reach + 1)}
        dot = [at for at, n in far.items() if n > max(far.values()) / 2]
        x, y = (min(a for a, _ in dot) + max(a for a, _ in dot) + 1) / 2, (min(b for _, b in dot) + max(b for _, b in dot) + 1) / 2

        # On a screen with one pixel a point, only the pixel itself is fine enough.
        near = (-1, 0, 1) if scale > 1.5 else (0,)

        def light(dx, dy):
            px, py, sum_ = round(x + dx * size * scale - 0.5), round(y + dy * size * scale - 0.5), 0
            for a in near:
                for b in near:
                    r, g, bl = rows[py + b][(px + a) * 4:(px + a) * 4 + 3]
                    sum_ += 0.299 * r + 0.587 * g + 0.114 * bl
            return sum_ / len(near) ** 2
        ground = light(1.0, 0)
        steps = [n / 20 for n in range(-10, 11)]
        most = max(abs(light(a, b) - ground) for a in steps for b in steps)
        assert most > 20, 'there is no dot'
        on = lambda dx, dy: abs(light(dx, dy) - ground) > most / 2
        left, right = on(-0.38, -0.38) and on(-0.38, 0.38), on(0.38, -0.38) and on(0.38, 0.38)
        form = {(False, False): 'round', (True, True): 'square', (False, True): 'half'}.get((left, right), 'strange')
        inside = {(True, True): 'full', (False, True): 'crossed', (False, False): 'hollow'}.get((on(0, 0), on(0, -0.25) and on(0, 0.25)), 'strange')
        return form, inside

    def _check(self, seen, labels):
        rows, scale, size, all_ = seen
        assert len(all_) == len(TICKETS), '%d dots for %d tickets: %s' % (len(all_), len(TICKETS), [a[2] for a in all_])
        for (x, y, label), t in zip(all_, labels):
            look = self._look(rows, scale, size, x, y)
            logger.info('%s is %s and says: %s' % (TICKETS[t], look, label))
            assert look == LOOKS[t], 'the dot of “%s” is %s, not %s' % (TICKETS[t], look, LOOKS[t])
            assert SAYS[t] in label, '“%s” says %r, not %r' % (TICKETS[t], label, SAYS[t])

    @keyword
    def every_dot_on_a_mac_looks_and_says(self, pid, name):
        path = pictures_of(name)
        inside = BuiltIn().get_library_instance('dots')
        # The tickets, from the top: each line's title is a link of its own.
        where = buttons.FIND % (buttons.MAC, '(bool)[v isKindOfClass:(Class)objc_getClass("NSButton")] && (unsigned long)[(id)[v title] length] > 0')
        titles = [t for t in inside._tell(where + buttons.NEW % 'w' + 'for (unsigned long i = 0; i < (unsigned long)[theFound count]; i++) (void)[w addObject:(id)[(id)[theFound objectAtIndex:i] title]]; ', buttons.JOINED).split('|') if t in TICKETS.values()]
        self._check(self._mac(pid, path), [by_name(t) for t in titles])
        show(name)

    @keyword
    def every_dot_on_the_iphone_looks_and_says(self, name):
        seen = self._iphone(pictures_of(name))
        self._check(seen, [by_name(a[2].split(',')[0]) for a in seen[3]])
        show(name)

    @keyword
    def iphone_lines_say(self, words):
        said = [b.text for b, _, _, _ in BuiltIn().get_library_instance('rows')._rows()]
        assert any(words in t for t in said), 'no line says %r: %s' % (words, said)

    def _outline(self, take, ticket, want):
        """The form of the outline that moves around a ticket's dot, from everything that changes in a few pictures."""
        first, moved, size = None, set(), 0
        for n in range(14):
            rows, scale, size, all_ = take()
            x, y = next((a[0], a[1]) for a in all_ if a[3] == ticket)
            half = int((size / 2 + 5) * scale)
            box = {(dx, dy): rows[int(y) + dy][(int(x) + dx) * 4:(int(x) + dx) * 4 + 3] for dx in range(-half, half + 1) for dy in range(-half, half + 1)}
            first = first or box
            moved |= {k for k in box if sum(abs(a - b) for a, b in zip(box[k], first[k])) > 60}
        # A corner of a square outline is this far from the dot's middle; a round one never comes near it.
        far = ((size + 5.5) * 0.46 + 0.25) * scale
        corner = lambda sx, sy: any(abs(dx - sx * far) <= 0.9 * scale and abs(dy - sy * far) <= 0.9 * scale for dx, dy in moved)
        left, right = corner(-1, -1) and corner(-1, 1), corner(1, -1) and corner(1, 1)
        form = {(False, False): 'round', (True, True): 'square', (False, True): 'half'}.get((left, right), 'strange')
        assert moved, 'nothing turns around the dot of “%s”' % TICKETS[ticket]
        logger.info('%d pixels changed around the dot of “%s”: its outline is %s' % (len(moved), TICKETS[ticket], form))
        assert form == want, 'the outline is %s, not %s' % (form, want)

    @keyword
    def the_outline_on_a_mac_is(self, pid, ticket, form, says, name):
        path, end = pictures_of(name), time.time() + 25
        while True:
            rows, scale, size, all_ = self._mac(pid, path)
            at = [a for a in all_ if says in a[2]]
            if at or time.time() > end:
                break
            time.sleep(1)
        assert len(at) == 1, '%d dots say %r: %s' % (len(at), says, [a[2] for a in all_])

        def take():
            pictures.window_picture(int(pid), path)
            return pictures.pixels(path)[2], scale, size, [at[0] + (ticket,)]
        self._outline(take, ticket, form)
        show(name)

    @keyword
    def the_outline_on_the_iphone_is(self, ticket, form, says, name):
        path = pictures_of(name)
        rows, scale, size, all_ = self._iphone(path)
        at = [a for a in all_ if says in a[2]]
        assert len(at) == 1, '%d lines say %r: %s' % (len(at), says, [a[2] for a in all_])

        def take():
            pictures.picture(BuiltIn().get_library_instance('screen').phone, path)
            return pictures.pixels(path)[2], scale, size, [at[0] + (ticket,)]
        self._outline(take, ticket, form)
        show(name)


def by_name(name):
    return next(t for t, n in TICKETS.items() if n == name)


def pictures_of(name):
    folder = os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), 'shots')
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name + '.png')


def show(name):
    logger.info('<img src="shots/%s.png" width="700px">' % name, html=True)
