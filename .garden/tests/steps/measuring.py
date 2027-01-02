"""Robot keywords for benchmarks: .garden/plans/uezn9-benchmark-use-cases.md. A shop whose tests measure something and say
so, real runs of Robot on two machines, and both apps, where people set the range and read the charts."""
import json, os, re, shutil, sqlite3, subprocess, time

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

import device, dots
from origins import Session
from posting import mark_of, posting

SHEET, MARK, LEAST, MOST = 80, 81, 82, 83  # garden/app/benchmarks.blood
QUICK, PAGE = 'shop/buy/quick', 'shop/buy/quick#benchmark'
TESTS = '''*** Test Cases ***
Somebody pays
    [Tags]    case:shop/buy/pay    AC-1
    Log    paid

Paying is quick
    [Tags]    case:shop/buy/quick    AC-2
    Log    benchmark: %{TOOK} ms
'''


@library(scope='SUITE')
class measuring(posting):
    @keyword
    def make_a_shop_that_measures(self, work):
        shutil.rmtree(work, ignore_errors=True)
        self.work, self.shop, self.db = work, os.path.join(work, 'shop'), os.path.join(work, 'data', 'garden.db')
        os.makedirs(os.path.join(self.shop, 'tests')), os.makedirs(os.path.dirname(self.db))
        with open(os.path.join(self.shop, 'tests', 'shop.robot'), 'w') as f:
            f.write(TESTS)
        self._git('init', '-q', '-b', 'main', '.'), self._git('add', '.'), self._git('commit', '-qm', 'The shop opens')
        a = self._as('joes-mac')
        a.call('save_app', id='shop', name='Shop', tests={'folder': 'tests'})
        a.call('save_scenario', app='shop', id='buy', name='Buy', cases=[{'id': 'pay', 'name': 'Somebody pays'}, {'id': 'quick', 'name': 'Paying is quick'}])
        said = a.call('save_ticket', id='card', name='Pay by card', app='shop', criteria=['It pays', 'It is quick'], cases=['shop/buy/pay', QUICK], branch='main')
        self.ticket = re.search(r'Saved (\S+)', said)[1]
        a.end()
        os.makedirs(os.path.join(os.path.dirname(self.db), 'files'), exist_ok=True)
        self._keep('bare')

    def _as(self, machine):
        return Session(self.shop, self.db, machine)

    def _keep(self, name):
        subprocess.run(['sqlite3', self.db, "vacuum into '%s'" % os.path.join(self.work, name + '.db')], check=True)

    @keyword
    def begin_with(self, name):
        """The shop as it was made, or as `remember` kept it."""
        for d in self.devices:
            d.stop()
        for end in ('', '-wal', '-shm'):
            if os.path.exists(self.db + end):
                os.remove(self.db + end)
        shutil.copy(os.path.join(self.work, name + '.db'), self.db)

    @keyword
    def remember(self, name):
        path = os.path.join(self.work, name + '.db')
        if os.path.exists(path):
            os.remove(path)
        self._keep(name)

    @keyword
    def an_agent_marks_it(self, **range_):
        a = self._as('joes-mac')
        a.call('save_scenario', app='shop', id='buy', cases=[{'id': 'quick', 'benchmark': dict({'measure': 'time to pay', 'unit': 'ms'}, **{k: float(v) for k, v in range_.items()})}])
        a.end()

    @keyword
    def a_commit(self, words):
        self._git('commit', '-q', '--allow-empty', '-m', words)
        return subprocess.run(['git', 'rev-parse', '--short=7', 'HEAD'], cwd=self.shop, capture_output=True, text=True, check=True).stdout.strip()

    @keyword
    def the_shop_is_measured(self, machine, took, **asked):
        """A turn, its run exactly as Garden says to, and its results. Gives what Garden said, and which tests ran."""
        a = self._as(machine)
        told = a.call('start_run', app='shop', agent='Claude', **asked)
        assert 'It is your turn' in told, told
        command = next(l for l in told.splitlines() if ' robot ' in l).strip()
        r = subprocess.run(['sh', '-c', command], env=dict(a.env, TOOK=str(took)), capture_output=True, text=True, timeout=120)
        out = re.search(r"--outputdir '([^']*)'", told)[1]
        ran = re.findall(r'^(.+?)\s+\| (?:PASS|FAIL) \|$', r.stdout, re.M)
        said = a.call('add_evidence', output=os.path.join(out, 'output.xml')) if os.path.exists(os.path.join(out, 'output.xml')) else r.stdout
        a.call('end_run'), a.end()
        logger.info('%s\n\n%s\n\n%s' % (told, r.stdout, said))
        return '%s\n%s' % (told, said), [x for x in ran if x in ('Somebody pays', 'Paying is quick')]

    @keyword
    def gates_say(self, *words):
        a = self._as('joes-mac')
        said = a.call('check_gates', ticket=self.ticket) + '\n' + a.call('show_ticket', ticket=self.ticket)
        a.end()
        logger.info(said)
        for w in words:
            gone = w.startswith('not ')
            assert ((w[4:] if gone else w) in said) != gone, '%r in: %s' % (w, said)
        return said

    @keyword
    def show_says(self, *words):
        a = self._as('joes-mac')
        said = a.call('show', path=QUICK)
        a.end()
        logger.info(said)
        for w in words:
            assert w in said, 'no %r in: %s' % (w, said)

    @keyword
    def require_it(self, *cases):
        a = self._as('joes-mac')
        a.call('save_ticket', id=self.ticket, required=list(cases))
        a.end()

    @keyword
    def gardens_own_file_marks_benchmarks(self, commit):
        """Garden's own garden.toml, read from GitHub at a commit. A range from the app is still there after the next sync."""
        a = self._as('joes-mac')
        a.call('sync_app', repo='joe307bad/blood', at=commit)
        said = a.call('show', path='garden/speed/mac')
        assert 'benchmark: time to show a page' in said, said
        a.end()
        d = self._do('mac', 'garden/speed/mac#benchmark/most', MARK, mark_of('most\ngarden/speed/mac\n'), '90')
        self._shot(d, 'benchmark-from-file', 'At most 90 ms', 'garden.toml says')
        self._bring_back(d)
        a = self._as('joes-mac')
        a.call('sync_app', repo='joe307bad/blood', at=commit)
        said = a.call('show', path='garden/speed/mac')
        a.end()
        assert 'at most 90 ms' in said, said

    # --- the apps

    def _shop_on(self, kind):
        return self._device(kind)

    def _bring_back(self, d):
        """What was done in the app counts from here on."""
        d.stop()
        end = time.time() + 20
        while True:
            try:
                for e in ('', '-wal', '-shm'):
                    if os.path.exists(self.db + e):
                        os.remove(self.db + e)
                subprocess.run(['sqlite3', d.db, "vacuum into '%s'" % self.db], check=True, capture_output=True)
                return
            except subprocess.CalledProcessError:
                assert time.time() < end, 'the database of the app stays busy'
                time.sleep(1)

    def _do(self, kind, page, kind_of, arg, typed='', then=''):
        d = self._shop_on(kind)
        d.start(page, '%d %d %d%s' % (d.least + 2000, kind_of, arg, then), typed)
        d.wait_for(1)
        return d

    def _count(self, sql):
        with sqlite3.connect(self.db) as db:
            return db.execute(sql).fetchall()

    def _marked(self):
        found = [json.loads(v) for (v,) in self._count("select recording from recordings where id like 'benchmark-%'")]
        return found[-1].get('benchmark') if found else None

    @keyword
    def a_person_marks_it_in_the_app(self, kind):
        """Writes what it measures, its unit and both limits, and sees each on the page."""
        for sheet, verb, typed, says in (('measure', 'measure', 'time to pay', 'time to pay'), ('unit', 'unit', 'ms', 'ms'), ('least', 'least', '10', '10 ms'), ('most', 'most', '100', '100 ms')):
            d = self._do(kind, PAGE + '/' + sheet, MARK, mark_of('%s\n%s\n' % (verb, QUICK)), typed)
            self._shot(d, 'benchmark-%s-%s' % (kind, sheet), says, 'Range')
            self._bring_back(d)
        b = self._marked()
        assert b and (b['measure'], b['unit'], b['least'], b['most']) == ('time to pay', 'ms', 10, 100), b

    @keyword
    def a_person_sets_a_limit_beside_the_chart(self, kind, which, step, says):
        """As if its knob was let go of at this step of a hundred."""
        d = self._shop_on(kind)
        d.start(PAGE)
        self._shot(d, 'benchmark-%s-before' % kind, 'Range')
        d.stop()
        d = self._do(kind, PAGE, MOST if which == 'most' else LEAST, int(step))
        self._shot(d, 'benchmark-%s-%s-%s' % (kind, which, step), says)
        self._bring_back(d)
        return self._marked()

    @keyword
    def a_person_presses_on_the_ticket(self, kind, verb, *says):
        """Then the page goes down in steps, as the benchmarks come after the gates, until they show."""
        down = ''.join(', 2500 %s %d' % ('scroll' if kind == 'phone' else '0', y) for y in range(300, 1501, 300))
        d = self._do(kind, 'track/' + self.ticket, MARK, mark_of('%s\n%s\n%s' % (verb, self.ticket, QUICK)), then=down)
        self._shot(d, 'benchmark-%s-%s' % (kind, verb), *says)
        self._bring_back(d)

    @keyword
    def the_page_is_shown(self, kind, name, *words):
        d = self._shop_on(kind)
        d.start(PAGE)
        self._shot(d, name, *words)
        d.stop()

    @keyword
    def the_page_goes_down_to(self, kind, name, *words):
        """A picture of the results below the range: the page goes down in steps until it says all of this."""
        d = self._shop_on(kind)
        d.start(PAGE, ', '.join('%d %s %d' % (d.least + 1900, 'scroll' if kind == 'phone' else '0', y) for y in range(300, 1801, 300)))
        self._shot(d, name, *words)
        d.stop()

    @keyword
    def the_page_is_pictured(self, kind, name, *words):
        """What people see, and what VoiceOver says of everything on the page. Gives the latter."""
        d = self._shop_on(kind)
        d.start(PAGE)
        self._shot(d, name, *words)
        lib = BuiltIn().get_library_instance('dots')
        lib.reach_into_app(d.pid if kind == 'phone' else d.process.pid)
        try:
            cls, where = ('UIView', dots.PHONE) if kind == 'phone' else ('NSView', dots.MAC)
            said = lib._tell(dots.FIND % (where, '(bool)[v isKindOfClass:(Class)objc_getClass("%s")] && (unsigned long)[(id)[v accessibilityLabel] length] > 0' % cls) + dots.LABELS, dots.JOINED)
        finally:
            lib.leave_app()
            d.stop()
        logger.info('VoiceOver: ' + said)
        return said
