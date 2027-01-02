"""Robot keywords for where things are on the iPhone app's screen: read from the app itself by rows.m, which also finds what
a finger would hit at a point. Nobody's screen or pointer is used: the iPhone is a simulated one."""
import json, os, re, shutil, subprocess, tempfile, time

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

HERE = os.path.dirname(os.path.abspath(__file__))
LONG = 'People who buy more than one thing at the till pay for all of it at once, and get one receipt that names each thing and what it cost'


class One:
    def __init__(self, line):
        self.kind, self.text, box, more = line.split('\t')
        self.x, self.y, self.w, self.h = (float(n) for n in box.split())
        self.lines, self.cut = (int(more.split()[0]), more.endswith('cut')) if more else (0, False)

    def within(self, o):
        return o.x - 1 <= self.x and o.y - 1 <= self.y and self.x + self.w <= o.x + o.w + 1 and self.y + self.h <= o.y + o.h + 1

    @property
    def middle(self):
        return self.x + self.w / 2, self.y + self.h / 2


def near(a, b, by=0.6):
    return abs(a - b) <= by


@library(scope='SUITE')
class rows:
    def __init__(self):
        self.folder = self.n = self.log = None

    def _screen(self):
        return BuiltIn().get_library_instance('screen')

    def _ask(self, *order):
        self.n += 1
        to, back = os.path.join(self.folder, 'ask'), os.path.join(self.folder, 'answer-%d' % self.n)
        with open(to + '.new', 'w') as f:
            f.write('\t'.join(str(o) for o in order))
        os.rename(to + '.new', to)
        end = time.time() + 30
        while not os.path.exists(back):
            assert time.time() < end, 'the app gives no answer to %s' % (order,)
            time.sleep(0.03)
        with open(back) as f:
            return f.read()

    def _all(self):
        return [One(l) for l in self._ask('tree').split('\n') if l]

    def _still(self):
        """What is on the screen once it has come to rest."""
        last = None
        for _ in range(40):
            now = self._ask('tree')
            if now == last:
                return [One(l) for l in now.split('\n') if l]
            last = now
            time.sleep(0.25)
        raise AssertionError('the screen never comes to rest')

    @keyword
    def make_tickets_for_rows(self, db):
        """Adds to a database a ticket with a title of many lines, one of them with a pull request, and some use cases."""
        calls = [('save_ticket', dict(id='receipt', name=LONG, app='shop', criteria=['It says all'], cases=['shop/buy/pay'], pr='https://example.com/pull/8')),
                 ('save_ticket', dict(id='several', name=LONG + ', also without a network', app='shop', criteria=['It says all'], cases=['shop/buy/pay'], branch='main'))]
        ask = [{'jsonrpc': '2.0', 'id': 0, 'method': 'initialize', 'params': {'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}},
               {'jsonrpc': '2.0', 'method': 'notifications/initialized'}]
        ask += [{'jsonrpc': '2.0', 'id': i + 1, 'method': 'tools/call', 'params': {'name': t, 'arguments': a}} for i, (t, a) in enumerate(calls)]
        r = subprocess.run(['garden', 'mcp'], input='\n'.join(json.dumps(a) for a in ask) + '\n', capture_output=True, text=True,
                           env=dict(os.environ, GARDEN_DB=db, GARDEN_MACHINE='workbench', GARDEN_PLACES='/nonexistent.toml'), cwd=os.path.dirname(db))
        assert r.stdout.count('"isError"') == r.stdout.count('"isError":false') and '"id":2' in r.stdout, r.stdout[-800:] + r.stderr[-300:]
        subprocess.run(['sqlite3', db, 'pragma wal_checkpoint(truncate)'], check=True, capture_output=True)

    @keyword
    def look_into_the_iphone_at(self, place, text='large'):
        """Opens the app at a place, at a size of text as simctl names it."""
        s = self._screen()
        self.stop_looking_in()
        helper = os.path.join(BuiltIn().get_variable_value('${ROOT}'), 'target', 'rows.dylib')
        if not os.path.exists(helper) or os.path.getmtime(helper) < os.path.getmtime(os.path.join(HERE, 'rows.m')):
            arch = os.uname().machine
            subprocess.run(['xcrun', '--sdk', 'iphonesimulator', 'clang', '-target', arch + '-apple-ios17.0-simulator', '-fobjc-arc', '-dynamiclib', '-framework', 'UIKit', '-framework', 'Foundation',
                            os.path.join(HERE, 'rows.m'), '-o', helper], check=True, capture_output=True)
        self.folder, self.n = tempfile.mkdtemp(prefix='garden-rows-'), 0
        self.log = os.path.join(s.home, 'tmp', 'app.log')
        if os.path.exists(self.log):
            os.remove(self.log)
        subprocess.run(['xcrun', 'simctl', 'ui', s.phone, 'content_size', text], check=True)
        env = dict(os.environ, SIMCTL_CHILD_DYLD_INSERT_LIBRARIES=helper, SIMCTL_CHILD_ROWS_FOLDER=self.folder)
        for left in range(5, -1, -1):  # one that has just started can refuse at first
            r = subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', '--stderr=' + self.log, s.phone, s.app, '-PlasmaOpen', place], env=env, capture_output=True, text=True)
            if r.returncode == 0:
                break
            assert left, r.stderr
            time.sleep(3)
        self._still()

    @keyword
    def stop_looking_in(self):
        if self.folder:
            shutil.rmtree(self.folder, ignore_errors=True)
            self.folder = None

    # --- the tickets in Track

    def _rows(self, all=None):
        """Each ticket's line: the button, its title, its second line, its dots and the arrow."""
        all, out = all or self._still(), []
        for b in all:
            if b.kind != 'button' or ', AC written' not in b.text or b.h < 44 or b.w < 150:
                continue
            texts = sorted([o for o in all if o.kind == 'text' and o.within(b)], key=lambda o: o.y)
            dots = sorted([o for o in all if o.kind == 'dot' and o.within(b)], key=lambda o: o.x)
            out.append((b, texts, dots, [o for o in all if o.kind == 'image' and o.within(b)]))
        assert len(out) >= 4, 'only %d tickets are on the screen: %s' % (len(out), [o.text for o in all])
        return out

    @keyword
    def every_title_takes_two_lines_at_most(self):
        cut = 0
        for b, texts, dots, arrows in self._rows():
            title = texts[0]
            assert title.lines <= 2, '%r takes %d lines' % (title.text, title.lines)
            cut += title.cut and title.lines == 2
            # As wide as the line: nothing stands beside it.
            assert not title.cut or title.w > b.w - 24, '%r has %.0f of %.0f points' % (title.text, title.w, b.w)
        assert cut >= 2, 'no long title was cut after two lines'

    @keyword
    def below_each_title_are_its_id_and_its_dots(self):
        """On one line: the ID begins where the title does, and the dots end where the line does."""
        for b, texts, dots, arrows in self._rows():
            title, id = texts[0], texts[1]
            assert len(texts) == 2 and id.lines == 1 and ' ' not in id.text, 'below %r: %s' % (title.text, [t.text for t in texts[1:]])
            assert near(id.x, title.x) and id.y >= title.y + title.h, '%r isn\'t below its title' % id.text
            assert len(dots) == 4 and len(arrows) == 1, '%d dots and %d arrows' % (len(dots), len(arrows))
            for o in dots + arrows:
                assert near(o.middle[1], id.middle[1], 1), 'a dot of %r isn\'t level with it' % id.text
                assert o.x > id.x + id.w, 'a dot stands on %r' % id.text
            assert near(arrows[0].x + arrows[0].w, b.x + b.w, 1), 'the line of %r doesn\'t end at its end' % id.text

    @keyword
    def the_dots_stand_in_columns(self):
        all = self._rows()
        first = [d.x for d in all[0][2]]
        gaps = [b - a for a, b in zip(first, first[1:])]
        assert all_near(gaps), 'the dots aren\'t evenly spaced: %s' % gaps
        for b, texts, dots, _ in all:
            assert [round(d.x, 1) for d in dots] == [round(x, 1) for x in first], 'the dots of %r stand at %s, the first line\'s at %s' % (texts[1].text, [d.x for d in dots], first)
        own = [b for b in self._all() if b.kind == 'button' and 'opens the pull request' in b.text and ', AC written' not in b.text]
        assert own, 'no dot opens a pull request: then this proves nothing'
        logger.info('%d lines with their dots at %s' % (len(all), first))

    def _opened(self):
        with open(self.log, errors='replace') as f:
            return f.read().count('garden: opens https://example.com/pull/8')

    @keyword
    def a_finger_near_the_dot_opens_the_pull_request(self):
        """Pressed in the dot's middle, and as far from it as a finger that is 44 points wide may be."""
        line = next(r for r in self._rows() if 'receipt' in r[1][1].text)
        x, y = line[2][-1].middle
        for dx, dy in ((0, 0), (-20, 0), (0, -20)):
            before = self._opened()
            said = self._ask('press', x + dx, y + dy)
            assert 'opens the pull request' in said and ', AC written' not in said, 'at %d, %d from the dot is %r' % (dx, dy, said)
            end = time.time() + 15
            while self._opened() == before:
                assert time.time() < end, 'the pull request wasn\'t opened'
                time.sleep(0.2)
        return 'opened'

    @keyword
    def anywhere_else_the_ticket_opens(self, place, where):
        """On the title, the ID or the first dot."""
        self.look_into_the_iphone_at(place)
        b, texts, dots, _ = next(r for r in self._rows() if 'receipt' in r[1][1].text)
        x, y = {'title': texts[0].middle, 'id': texts[1].middle, 'first dot': dots[0].middle}[where]
        said = self._ask('press', x, y)
        assert said.startswith(LONG[:40]), 'there is %r' % said
        end = time.time() + 20
        while not any(o.kind == 'text' and o.text in ('Acceptance Criteria', 'Plan') for o in self._all()):
            assert time.time() < end, 'the ticket didn\'t open: %s' % [o.text for o in self._all() if o.text]
            time.sleep(0.3)
        # What the line has no room for.
        assert any(re.fullmatch(r'Added \d+[smhdw] ago  ·  .*1 use case', o.text) for o in self._all()), 'the page doesn\'t say when it was added'

    # --- what folds

    @keyword
    def folding_moves_only_the_arrow(self, app):
        seen = []
        for how in ('open', 'closed', 'open'):
            all = self._still()
            b = next((o for o in all if o.kind == 'button' and o.text.startswith(app + ',') and o.text.endswith(', ' + how)), None)
            assert b, '%s isn\'t %s: %s' % (app, how, [o.text for o in all if o.kind == 'button'])
            seen.append([(t.text, t.x, t.y) for t in all if t.kind == 'text' and t.within(b)] + [round(next(i for i in all if i.kind == 'image' and i.within(b)).middle[0], 1)])
            # Left open, as it was found: the app keeps it for the next time.
            if len(seen) < 3:
                self._ask('press', *b.middle)
        logger.info(seen[0])
        assert seen[0] == seen[1] == seen[2], 'open and closed the words are at %s' % seen

    # --- lines that slide sideways

    def _line(self, button):
        said = self._ask('at', button)
        assert said[0].isdigit() or said[0] == '-', '%s: %s' % (button, said)
        return [float(n) for n in said.split()]

    @keyword
    def the_parts_are_one_line_of_links(self, *names):
        seen = self._still()
        mine = [next((o for o in seen if o.kind == 'button' and o.text.startswith('Parts: %s,' % n)), None) for n in names]
        assert all_there(mine), 'of %s there are %s' % (names, [o and o.text for o in mine])
        assert all_near([o.y for o in mine]) and all(a.x + a.w <= b.x + 1 for a, b in zip(mine, mine[1:])), 'they aren\'t one line: %s' % [(o.x, o.y) for o in mine]
        assert all(o.h >= 44 for o in mine), 'one is too low for a finger'
        at, whole, wide, _, _ = self._line('Parts: ' + names[0])
        assert whole > wide, 'the line isn\'t wider than the screen, so nothing slides'

    @keyword
    def the_part_that_shows_is(self, name):
        """Marked, alone, and wholly in sight."""
        on = [o.text for o in self._still() if o.kind == 'button' and o.text.startswith('Parts: ') and o.text.endswith(', on')]
        assert on == ['Parts: %s, on' % name], 'marked are %s' % on
        _, _, wide, x, w = self._line('Parts: ' + name)
        assert -1 <= x and x + w <= wide + 1, '%s is from %.0f to %.0f of %.0f' % (name, x, x + w, wide)

    @keyword
    def choose(self, button):
        """Presses a word of a line that is in sight, where a finger would."""
        b = next((o for o in self._still() if o.kind == 'button' and o.text.startswith(button + ',')), None)
        assert b, 'no %r' % button
        said = self._ask('press', *b.middle)
        assert said.startswith(button), 'a finger there presses %r' % said
        self._still()

    @keyword
    def slide_to(self, button, points):
        self._ask('slide', button, points)

    @keyword
    def nothing_stands_apart(self, words, button):
        """The button begins where the words before it end."""
        seen = self._still()
        lead = next(o for o in seen if o.kind == 'text' and o.text == words)
        b = next(o for o in seen if o.kind == 'button' and o.text.startswith(button + ','))
        assert 0 <= b.x - lead.x - lead.w <= 9 and lead.w < 2 * lead.h * len(words) / 3, '%r is from %.0f to %.0f, and %r begins at %.0f' % (words, lead.x, lead.x + lead.w, button, b.x)

    @keyword
    def choosing_moves_nothing(self, *buttons):
        """Each of these is pressed, and after each the line is where it was slid to and every button where it was."""
        def places():
            return {o.text.split(',')[0]: round(o.x, 1) for o in self._still() if o.kind == 'button' and o.text.startswith('Tickets: ')}
        before, at = places(), self._line(buttons[0])[0]
        assert at > 0, 'the line wasn\'t slid'
        for b in buttons:
            self.choose(b)
            now = places()
            moved = {k: (before[k], now.get(k)) for k in before if now.get(k) != before[k]}
            assert not moved and near(self._line(b)[0], at), 'after %s the line is at %.0f instead of %.0f, and these moved: %s' % (b, self._line(b)[0], at, moved)


def all_near(numbers):
    return all(near(n, numbers[0]) for n in numbers)


def all_there(things):
    return all(t is not None for t in things)
