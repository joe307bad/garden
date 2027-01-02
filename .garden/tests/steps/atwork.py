"""Robot keywords for what shows where an agent works: a shop whose tests wait until they are let go on, real turns and real
runs of Robot on this Mac, whose app reads the same database, and an iPhone that hears of it through a real server."""
import os, shutil, sqlite3, subprocess, time

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

import dots as buttons
import servers
from origins import Session

# Each ticket and its use cases. The till's is through every gate before anything here begins.
TICKETS = {'Pay by card': ['pay'], 'Show the shelf': ['list'], 'Sell everything': ['pay', 'list'], 'Open the till': ['till'], 'Lock the drawer': ['till', 'list']}
TESTS = [('A card is taken', 'pay'), ('A receipt is printed', 'pay'), ('A refund is given', 'pay'), ('The shelf is listed', 'list'), ('The till opens', 'till')]
PR = 'https://github.com/example/shop/pull/7'
GATE = 'Scenario passed'


@library(scope='SUITE')
class atwork:
    def __init__(self):
        self.work = self.shop = self.database = self.agent = None
        self.runs, self.server, self.keycloak = [], None, None

    def _lib(self, name):
        return BuiltIn().get_library_instance(name)

    def _go(self, test):
        return os.path.join(self.work, 'go', test.replace(' ', '-'))

    @keyword
    def make_a_shop_that_waits(self, work):
        shutil.rmtree(work, ignore_errors=True)
        self.work, self.shop, self.database = work, os.path.join(work, 'shop'), os.path.join(work, 'garden.db')
        os.makedirs(os.path.join(self.shop, 'tests')), os.makedirs(os.path.join(work, 'go'))
        shot = servers.picture('The till', [('Drawer', 'open')], 'till', work)
        with open(os.path.join(self.shop, 'tests', 'shop.robot'), 'w') as f:
            f.write('*** Settings ***\nLibrary    OperatingSystem\n\n*** Test Cases ***\n')
            for name, case in TESTS:
                f.write('%s\n    [Tags]    case:shop/sell/%s    AC-1\n    Log    <img src="%s">    html=yes\n    Wait Until Created    %s    timeout=150s\n' % (name, case, shot, self._go(name)))
        git = lambda *a: subprocess.run(['git', '-c', 'user.email=test@example.com', '-c', 'user.name=test', *a], cwd=self.shop, check=True, capture_output=True, text=True).stdout.strip()
        git('init', '-q', '-b', 'main', '.'), git('add', '.'), git('commit', '-qm', 'one')
        s = Session(self.shop, self.database, 'joes-mac')
        s.call('save_app', id='shop', name='Shop', tests={'folder': 'tests'})
        s.call('save_scenario', app='shop', id='sell', name='Sell', cases=[{'id': c, 'name': n} for c, n in (('pay', 'Somebody pays'), ('list', 'Somebody looks at the shelf'), ('till', 'Somebody opens the till'))])
        for n, cases in TICKETS.items():
            more = {'pr': PR} if n == 'Open the till' else {}
            s.call('save_ticket', id=n.lower().replace(' ', '-'), name=n, app='shop', criteria=['It works'], cases=['shop/sell/' + c for c in cases], branch='main', **more)
        command, env, out = s.turn('Claude')
        open(self._go('The till opens'), 'w').close()
        subprocess.run(command + ['--test', 'The till opens', 'tests'], cwd=self.shop, env=env, check=True, capture_output=True, timeout=120)
        s.call('add_evidence', output=os.path.join(out, 'output.xml')), s.call('end_run')
        s.call('add_evidence', ticket='open-the-till', gate='shots', link=PR + '#issuecomment-1')
        said = s.call('check_gates', ticket='open-the-till')
        assert 'through every gate' in said and 'not through every gate' not in said, said
        s.end()
        os.remove(self._go('The till opens'))
        subprocess.run(['sqlite3', self.database, 'pragma wal_checkpoint(truncate)'], check=True, capture_output=True)
        return git('rev-parse', '--short=7', 'HEAD')

    @keyword
    def share_it_with_an_iphone(self):
        """Puts this Mac and a person's iPhone in one team, on a server of its own. Gives the database the iPhone begins with."""
        self.keycloak = servers.Keycloak(self.work)
        self.keycloak.ready()
        self.keycloak.person('ann', 'home')
        self.server = servers.Server(os.path.join(self.work, 'server'), self.keycloak.issuer, None, '--listen', '127.0.0.1', '--plain').start()
        mac, phone = servers.Machine(self.work, 'joes-mac'), servers.Machine(self.work, 'iphone')
        mac.env['GARDEN_DB'] = self.database
        mac.login(self.server.url, 'ann'), phone.login(self.server.url, 'ann')
        for db in (self.database, phone.db):
            c = sqlite3.connect(db)
            c.execute('pragma wal_checkpoint(truncate)')
            c.close()
        assert 'Sell everything' in phone.garden('tickets'), 'the iPhone did not hear of the shop'
        return phone.db

    @keyword
    def stop_sharing(self):
        for x in (self.server, self.keycloak):
            if x is not None:
                x.stop()

    # --- what the agent does

    @keyword
    def an_agent_takes_a_turn(self, ticket=''):
        """For a ticket, or for none. It says nothing else: `start_work` is never called."""
        self.agent = Session(self.shop, self.database, 'joes-mac')
        self.turn = self.agent.turn('Claude', **({'ticket': ticket} if ticket else {}))

    @keyword
    def robot_runs(self, *tests):
        """One run in the agent's turn, beside those that go on. Each test waits until it is let go on."""
        command, env, out = self.turn
        out = '%s-%d' % (out, len(self.runs))
        command = command[:command.index('--outputdir') + 1] + [out]
        for t in tests:
            command += ['--test', t]
        p = subprocess.Popen(command + ['tests'], cwd=self.shop, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        self.runs.append((p, out))

    @keyword
    def let_go_on(self, *tests):
        for t in tests:
            open(self._go(t), 'w').close()

    @keyword
    def every_run_has_ended(self):
        for p, _ in self.runs:
            p.wait(40)

    @keyword
    def something_is_killed(self, what):
        """The run, or the agent's whole session: cut off, so neither says that it ends. Gives when."""
        if what == 'run':
            for p, _ in self.runs:
                p.kill(), p.wait()
        else:
            self.agent.p.kill(), self.agent.p.wait()
        return time.time()

    @keyword
    def the_agent_ends_its_turn(self):
        self.agent.call('end_run')

    @keyword
    def everybody_goes_home(self):
        for p, _ in self.runs:
            if p.poll() is None:
                p.kill(), p.wait()
        if self.agent and self.agent.p.poll() is None:
            self.agent.end()
        self.runs, self.agent = [], None
        for f in os.listdir(os.path.join(self.work, 'go')):
            os.remove(os.path.join(self.work, 'go', f))

    # --- what the apps show

    def _lines(self, where):
        """For each ticket in Track, what VoiceOver says of its dot for the tests."""
        if where == 'iphone':
            return {b.text.split(',')[0]: b.text for b, _, _, _ in self._lib('rows')._rows()}
        inside = self._lib('dots')
        find = buttons.FIND % (buttons.MAC, '(bool)[v isKindOfClass:(Class)objc_getClass("NSButton")] && ((unsigned long)[(id)[v title] length] > 0 || (bool)[(id)[v accessibilityLabel] hasPrefix:@"%s"])' % GATE)
        said = inside._tell(find + buttons.NEW % 'w' + 'for (unsigned long i = 0; i < (unsigned long)[theFound count]; i++) { id b = (id)[theFound objectAtIndex:i]; id s = (unsigned long)[(id)[b title] length] > 0 ? (id)[b title] : (id)[b accessibilityLabel]; if (s) (void)[w addObject:s]; } ', buttons.JOINED).split('|')
        titles, dots = [s for s in said if s in TICKETS], [s for s in said if s.startswith(GATE)]
        assert len(titles) == len(dots) == len(TICKETS), said
        return dict(zip(titles, dots))

    def _busy(self, where):
        return sorted(t for t, s in self._lines(where).items() if 'in progress by Claude' in s)

    @keyword
    def dots_turn_for(self, where, *tickets, within=20):
        """These tickets' dots and no others: an agent is at work on them. With none, nothing turns. Gives how long it took."""
        began, want = time.time(), sorted(tickets)
        while True:
            now = self._busy(where)
            took = time.time() - began
            if now == want:
                logger.info('%s: after %.1f seconds, at work on %s' % (where, took, now or 'nothing'))
                return took
            assert took < float(within), 'after %.0f seconds the dots of %s turn, not those of %s' % (took, now, want)
            time.sleep(0.5)

    @keyword
    def dots_go_on_turning_for(self, where, seconds, *tickets):
        end = time.time() + float(seconds)
        while time.time() < end:
            now = self._busy(where)
            assert now == sorted(tickets), 'the dots of %s turn, not those of %s' % (now, sorted(tickets))
            time.sleep(1)

    @keyword
    def all_was_still_by(self, since, seconds=10):
        """Both looks for it have ended, so this is later than when it stood still."""
        took = time.time() - float(since)
        logger.info('still %.1f seconds after it ended' % took)
        assert took <= float(seconds), 'it took %.1f seconds' % took

    @keyword
    def press_on_mac(self, label):
        """The first control whose name begins with this, as a click does."""
        self._lib('dots').click_mac_dot(label, 0)

    @keyword
    def press_on_iphone(self, label):
        """The same, where a finger would, after bringing it into sight. A button of the bar above is in sight at once: only
        once a page is scrolled does any of it lie under that bar."""
        r = self._lib('rows')
        for down in range(0, 2400, 300):
            b = next((o for o in r._still() if o.kind == 'button' and o.text.startswith(label)), None)
            if b and (110 if down else 50) < b.middle[1] < 760:
                said = r._ask('press', *b.middle)
                assert said.startswith(label), 'a finger there presses %r' % said
                r._still()
                return
            r._ask('scroll', down + 300)
        raise AssertionError('no %r: %s' % (label, [o.text for o in r._still()]))

    @keyword
    def iphone_says_somewhere(self, *words, within=20):
        """On the page that shows, from its top to its end: what VoiceOver finds there has all these words."""
        r, end = self._lib('rows'), time.time() + float(within)
        while True:
            said = ' | '.join(o.text for o in r._still())
            lacking = [w for w in words if w not in said]
            if not lacking:
                return
            assert time.time() < end, 'the page lacks %s: %s' % (lacking, said)
            time.sleep(1)
