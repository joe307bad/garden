"""Robot keywords for releases: .garden/plans/aggz5-releases-page.md. A shop with tickets on branches of their own that are
merged into its main branch, tested together in real runs of Robot, and both apps, where people make the release and read it."""
import json, os, re, shutil, sqlite3, subprocess

from robot.api import logger
from robot.api.deco import keyword, library

from measuring import QUICK, measuring
from posting import mark_of

MARK = 81  # garden/app/benchmarks.blood
TESTS = '''*** Test Cases ***
Somebody pays
    [Tags]    case:shop/buy/pay    AC-1
    Should Be Equal    %{PAYS=yes}    yes    the till is stuck

Somebody gets a receipt
    [Tags]    case:shop/buy/receipt    AC-1
    Log    printed

Paying is quick
    [Tags]    case:shop/buy/quick    AC-2
    Log    benchmark: %{TOOK=80} ms
'''


@library(scope='SUITE')
class releasing(measuring):
    @keyword
    def make_a_shop_with_merged_tickets(self, work):
        """Card and Receipt are merged, Refund isn't. Each has a branch of its own."""
        shutil.rmtree(work, ignore_errors=True)
        self.work, self.shop, self.db = work, os.path.join(work, 'shop'), os.path.join(work, 'data', 'garden.db')
        os.makedirs(os.path.join(self.shop, 'tests')), os.makedirs(os.path.join(os.path.dirname(self.db), 'files'))
        with open(os.path.join(self.shop, 'tests', 'shop.robot'), 'w') as f:
            f.write(TESTS)
        self._git('init', '-q', '-b', 'main', '.'), self._git('add', '.'), self._git('commit', '-qm', 'The shop opens')
        a = self._as('joes-mac')
        a.call('save_app', id='shop', name='Shop', tests={'folder': 'tests'})
        a.call('save_scenario', app='shop', id='buy', name='Buy', cases=[
            {'id': 'pay', 'name': 'Somebody pays'}, {'id': 'receipt', 'name': 'Somebody gets a receipt'},
            {'id': 'quick', 'name': 'Paying is quick', 'benchmark': {'measure': 'time to pay', 'unit': 'ms', 'most': 100.0}}])
        self.tickets = {}
        for name, merge in (('Card', True), ('Receipt', True), ('Refund', False)):
            self.tickets[name] = self._ticket(a, name, merge)
        a.end()
        self._keep('merged')
        shutil.copytree(self.shop, self.shop + '-merged', symlinks=True)

    @keyword
    def begin_with(self, name):
        """The shop's repository goes back along with the database: tickets are merged in it."""
        super().begin_with(name)
        shutil.rmtree(self.shop)
        shutil.copytree(self.shop + '-merged', self.shop, symlinks=True)

    def _refused(self, a, tool, **asked):
        """What Garden says to what it won't do. That it does it after all is the fault."""
        try:
            said = a.call(tool, **asked)
        except AssertionError as e:
            return str(e)
        raise AssertionError('%s was not refused: %s' % (tool, said))

    def _ticket(self, a, name, merge):
        branch = name.lower()
        self._git('checkout', '-q', '-b', branch), self._git('commit', '-q', '--allow-empty', '-m', name)
        self._git('checkout', '-q', 'main')
        said = a.call('save_ticket', id=branch, name=name, app='shop', criteria=['It works'], cases=['shop/buy/pay'], branch=branch)
        t = re.search(r'Saved (\S+)', said)[1]
        if merge:
            self._git('merge', '-q', '--no-ff', '-m', 'Merge %s' % name, branch)
            # As the Merged button in the app notes it, which has tests of its own.
            with sqlite3.connect(self.db) as db:
                db.execute("update tickets set ticket = json_set(ticket, '$.merged', strftime('%Y-%m-%dT%H:%M:%SZ')) where id = ?", (t,))
                assert db.total_changes == 1, t
        return t

    def _head(self):
        return subprocess.run(['git', 'rev-parse', '--short=7', 'main'], cwd=self.shop, capture_output=True, text=True, check=True).stdout.strip()

    @keyword
    def main_is_at(self):
        return self._head()

    @keyword
    def another_ticket_is_merged(self, name):
        a = self._as('joes-mac')
        self.tickets[name] = self._ticket(a, name, True)
        a.end()

    @keyword
    def require_it_in(self, name):
        a = self._as('joes-mac')
        a.call('save_ticket', id=self.tickets[name], cases=['shop/buy/pay', QUICK], required=[QUICK])
        a.end()

    def _say(self, said, words):
        logger.info(said)
        for w in words:
            gone = w.startswith('not: ')
            w = w[5:] if gone else w
            w = self.tickets.get(w, w)
            assert (w in said) != gone, '%r in: %s' % (w, said)
        return said

    @keyword
    def an_agent_makes_a_release(self, version, *words, tickets='', refused=False):
        a = self._as('joes-mac')
        more = {'tickets': [self.tickets[t] for t in tickets.split(',')]} if tickets else {}
        ask = (lambda *of, **more: self._refused(a, *of, **more)) if refused else a.call
        said = ask('save_release', app='shop', version=version, agent='Claude', **more)
        a.end()
        return self._say(said, words)

    @keyword
    def an_agent_removes_a_release(self, version):
        a = self._as('joes-mac')
        a.call('remove_release', app='shop', version=version)
        a.end()
        assert self._kept(version) is None, self._kept(version)

    @keyword
    def the_release_says(self, version, *words):
        a = self._as('joes-mac')
        said = a.call('releases', app='shop', version=version)
        a.end()
        return self._say(said, words)

    @keyword
    def all_releases_say(self, *words):
        a = self._as('joes-mac')
        said = a.call('releases')
        a.end()
        return self._say(said, words)

    @keyword
    def no_turn_for(self, version, *words, **asked):
        a = self._as('joes-mac')
        said = self._refused(a, 'start_run', app='shop', agent='Claude', release=version, **asked)
        a.end()
        return self._say(said, words)

    @keyword
    def the_release_is_tested(self, version, pays='yes', took=80, machine='joes-mac', **asked):
        """One turn, as Garden says to take it: the tests first, and then the benchmarks alone. Gives all that it said, and what
        ran in which order."""
        a = self._as(machine)
        told, ran = '', []
        for only in ({}, {'benchmarks': 'only'}):
            said = a.call('start_run', app='shop', agent='Claude', release=version, **asked, **only)
            assert 'It is your turn' in said, said
            command = next(l for l in said.splitlines() if ' robot ' in l).strip()
            r = subprocess.run(['sh', '-c', command], env=dict(a.env, TOOK=str(took), PAYS=pays), capture_output=True, text=True, timeout=120)
            out = re.search(r"--outputdir '([^']*)'", said)[1]
            got = a.call('add_evidence', output=os.path.join(out, 'output.xml'))
            logger.info('%s\n\n%s\n\n%s' % (said, r.stdout, got))
            told += said + '\n'
            ran += re.findall(r'^(Somebody .+?|Paying is quick)\s+\| (?:PASS|FAIL) \|$', r.stdout, re.M)
            if 'come after them, alone' not in said:
                break
        a.call('end_run'), a.end()
        return told, ran

    @keyword
    def the_release_is_out(self, version, *words, link='', refused=False):
        a = self._as('joes-mac')
        ask = (lambda *of, **more: self._refused(a, *of, **more)) if refused else a.call
        said = ask('release_out', app='shop', version=version, agent='Claude', **({'links': [link]} if link else {}))
        a.end()
        return self._say(said, words)

    # --- the apps

    def _kept(self, version):
        found = [json.loads(v) for (v,) in self._count("select recording from recordings where id = 'release-shop/%s'" % version)]
        over = [json.loads(v) for (v,) in self._count("select recording from recordings where id = 'releaseout-shop/%s'" % version)]
        return (over or found or [None])[0]

    @keyword
    def a_person_makes_a_release(self, kind, version):
        d = self._do(kind, 'releases/+/shop', MARK, mark_of('release-new\nshop\n'), version)
        self._shot(d, 'release-%s-new' % kind, 'Shop ' + version, 'Not ready', '2 Tickets')
        self._bring_back(d)
        r = self._kept(version)
        assert r and sorted(r['tickets']) == sorted([self.tickets['Card'], self.tickets['Receipt']]), r

    @keyword
    def a_person_changes_it(self, kind, version, verb, ticket='', typed='', page=''):
        what = 'release-%s\nshop/%s\n%s' % (verb, version, self.tickets.get(ticket, ''))
        d = self._do(kind, 'releases/shop/%s%s' % (version, page), MARK, mark_of(what), typed)
        self._shot(d, 'release-%s-%s%s' % (kind, verb, ticket.lower()), 'Shop ' + version)
        self._bring_back(d)
        return self._kept(version)

    @keyword
    def page_shows(self, kind, page, name, *words):
        """A ticket's page goes down in steps, until what is asked for shows: its release comes after the gates."""
        d = self._shop_on(kind)
        down = ', '.join('%d %s %d' % (d.least + 1900, 'scroll' if kind == 'phone' else '0', y) for y in range(200, 2001, 300)) if page.startswith('track/') else ''
        d.start(page.replace('TICKET', self.tickets['Card']), down)
        self._shot(d, name, *words)
        d.stop()

    @keyword
    def a_turn_ends_without_tests(self, version):
        """The release has its new commit, and no result there."""
        a = self._as('joes-mac')
        told = a.call('start_run', app='shop', agent='Claude', release=version)
        assert 'It is your turn' in told, told
        a.call('end_run'), a.end()

    @keyword
    def page_shows_a_run(self, kind, version):
        """The turn goes on meanwhile: Garden's listener told how far its tests are."""
        a = self._as('joes-mac')
        told = a.call('start_run', app='shop', agent='Claude', release=version)
        assert 'It is your turn' in told, told
        command = next(l for l in told.splitlines() if ' robot ' in l).strip()
        r = subprocess.run(['sh', '-c', command], env=dict(a.env), capture_output=True, text=True, timeout=120)
        logger.info(told + r.stdout)
        self.page_shows(kind, 'releases/shop/' + version, 'release-%s-running' % kind, 'Testing Now', '2 of 2', 'Claude')
        a.call('end_run'), a.end()
