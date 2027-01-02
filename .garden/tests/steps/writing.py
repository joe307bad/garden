"""Robot keywords that write in Garden's editors, on a Mac and in a simulated iPhone, without anybody's
keyboard: Plasma's apps take the steps from a setting they only read when they start. What was written
is read from the file where Garden keeps drafts, so a test sees every letter of it."""
import json, os, re, sqlite3, subprocess, sys, time

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pretend_hub  # noqa: E402

# What the page's buttons send: see garden/app/screens.blood and ticket.blood. `{n}` is the ticket's place on
# the board, and `{plan}` the place of its plan.
EDIT, SAVE, CLOSE, EDIT_PLAN, SAVE_PLAN, COPY_ID, COPY_TITLE, DISCARD, TAKE_OTHER = 21, 22, 23, 31, 32, 33, 34, 51, 52
PRESS = {'Edit': f'message {EDIT} {{n}}', 'Save': f'message {SAVE} {{n}}', 'Close': f'message {CLOSE} {{n}}', 'Edit Plan': f'message {EDIT_PLAN} {{n}}',
         'Copy ID': f'message {COPY_ID} {{n}}', 'Copy ID and Title': f'message {COPY_TITLE} {{n}}',
         'Save Plan': f'message {SAVE_PLAN} {{n}}', 'Discard Plan': f'message {DISCARD} {{plan}}', 'Use This Instead': f'message {TAKE_OTHER} {{plan}}'}

# Changing the server: garden/app/screens.blood.
TICK, SIGNIN, MOVE = 10, 13, 41

# Each tool, what it is used on (between the marks), and what that becomes.
# A text that has dashes for its lists gets more of them.
TOOLS = [
    ('Bold', 'some «bold» words', 'some **bold** words', True),
    ('Italic', 'some «slanted» words', 'some *slanted* words', True),
    ('Strikethrough', 'some «old» words', 'some ~~old~~ words', True),
    ('Code', 'run «ls» now', 'run `ls` now', True),
    ('Heading', '«Title»', '# Title', False),
    ('Bigger Heading', '## «Second»', '# Second', False),
    ('Quote', '«Somebody said so»', '> Somebody said so', True),
    ('Bulleted List', '«one\ntwo»', '- one\n- two', True),
    ('Numbered List', '«first\nsecond»', '1. first\n2. second', True),
    ('Checklist', '«wash\ndry»', '- [ ] wash\n- [ ] dry', True),
    ('Link', 'see «here» for more', 'see [here](https://) for more', True),
    ('Image', '«a cat»', '![a cat](https://)', True),
    ('Clean Up Lines', '## «plain»', 'plain', False),
]
# On a Mac, the same through EasyMDE's keys.
KEYS = [
    ('cmd+b', 'some «bold» words', 'some **bold** words'),
    ('cmd+i', 'some «slanted» words', 'some *slanted* words'),
    ('cmd+h', '«Title»', '# Title'),
    ('cmd+shift+h', '## «Second»', '# Second'),
    ("cmd+'", '«Somebody said so»', '> Somebody said so'),
    ('cmd+l', '«one\ntwo»', '- one\n- two'),
    ('cmd+alt+l', '«first\nsecond»', '1. first\n2. second'),
    ('cmd+shift+l', '«wash\ndry»', '- [ ] wash\n- [ ] dry'),
    ('cmd+k', 'see «here» for more', 'see [here](https://) for more'),
    ('cmd+alt+i', '«a cat»', '![a cat](https://)'),
    ('cmd+alt+c', 'run «ls» now', 'run `ls` now'),
    ('cmd+e', '## «plain»', 'plain'),
]
# A clipboard of the test's own: somebody may be using the other one.
CLIPBOARD = 'com.joebad.garden.test'
APART = '\n\nand\n\n'
DONE = '¶'


def on_each(rows, do):
    """One text with a place for every tool, the steps that use each on its place, and what it becomes.
    The last goes first, so the places before it stay where they are."""
    text, places = '', []
    for r in rows:
        text += APART if text else ''
        start = r[1]
        begin = len(text) + start.index('«')
        places.append((begin, begin + start.index('»') - start.index('«') - 1))
        text += start.replace('«', '').replace('»', '')
    steps = []
    for r, (a, b) in reversed(list(zip(rows, places))):
        steps += [f'select {a} {b}'] + do(r)
    return text, steps, APART.join(r[2] for r in rows)


def is_it(id):
    """Whether this is the ticket that the tests write in: the board has others. Before its name is a code, made anew each time."""
    return re.fullmatch('([a-z0-9]{5}-)?go', id) is not None


@library(scope='GLOBAL')
class writing:
    def __init__(self):
        self.mac = None

    def _screen(self):
        return BuiltIn().get_library_instance('screen')

    def _db(self, device):
        return BuiltIn().get_variable_value('${DB}') if device == 'Mac' else os.path.join(self._screen().home, 'Library', 'Application Support', 'garden.db')

    def _call(self, device, tool, **what):
        ask = [{'jsonrpc': '2.0', 'id': 0, 'method': 'initialize', 'params': {'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}},
               {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
               {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': tool, 'arguments': what}}]
        db = self._db(device)
        env = dict(os.environ, GARDEN_DB=db, GARDEN_MACHINE='workbench', GARDEN_PLACES='/nonexistent.toml')
        out = subprocess.run(['garden', 'mcp'], input='\n'.join(json.dumps(a) for a in ask) + '\n', capture_output=True, text=True, env=env, cwd=os.path.dirname(db))
        for line in out.stdout.splitlines():
            r = json.loads(line)
            if r.get('id') == 1:
                if r['result'].get('isError'):
                    raise AssertionError(r['result']['content'][0]['text'])
                return r['result']['content'][0]['text']
        raise AssertionError(f'garden answered nothing: {out.stderr[-500:]}')

    @keyword
    def an_agent_saves_the_plan(self, device, text):
        self._call(device, 'save_ticket', id='go', plan=text.replace('\\n', '\n'))

    @keyword
    def the_plan_should_be(self, device, text):
        """What the board has, to the letter: read from the database itself."""
        want, got = text.replace('\\n', '\n'), None
        for _ in range(40):
            got = self._plan(device)
            if got == want:
                return
            time.sleep(0.5)
        raise AssertionError(f'the plan is {got!r}, not {want!r}')

    @keyword
    def the_plan(self, device):
        return self._plan(device)

    def _plan(self, device):
        """The plan of the ticket that is written in, as the board has it."""
        db = sqlite3.connect(self._db(device), timeout=10)
        try:
            for id, ticket in db.execute('SELECT id, ticket FROM tickets'):
                if is_it(id):
                    return json.loads(ticket)['plan']['text']
        finally:
            db.close()
        raise AssertionError('the ticket is not in this database')

    def _drafts(self, device):
        try:
            return json.load(open(self._db(device) + '.drafts.json'))['drafts']
        except (OSError, ValueError):
            return []

    @keyword
    def forget_drafts(self, device):
        """Ends the app first: one that is still at its steps would write its draft once more, and the next editor begin with it."""
        if device == 'Mac':
            self.stop_writing()
        else:
            s = self._screen()
            subprocess.run(['xcrun', 'simctl', 'terminate', s.phone, s.app], capture_output=True)
        for x in ('.drafts.json', '.drafts.json.new'):
            if os.path.exists(self._db(device) + x):
                os.remove(self._db(device) + x)

    def _place(self, device):
        """Which ticket of the board it is, counted from 0: the one saved last is the last. In the order of Book.board."""
        db = sqlite3.connect(self._db(device), timeout=10)
        try:
            ids = [id for (id,) in db.execute('SELECT id FROM tickets ORDER BY at, id')]
        finally:
            db.close()
        return next(i for i, id in enumerate(ids) if is_it(id))

    @keyword
    def write(self, device, *steps):
        """Opens the ticket and takes the steps there. `Edit Plan` and other names are the page's
        buttons; the rest is what Plasma's editor takes: `type`, `key`, `press`, `select`, `end`."""
        n = self._place(device)
        all_steps = ';;'.join(PRESS[s].format(n=n, plan=n * 2 + 1) if s in PRESS else s for s in steps)
        self.stop_writing()
        s = self._screen()
        if device == 'Mac':
            env = dict(os.environ, GARDEN_DB=self._db('Mac'), PLASMA_EDIT=all_steps, PLASMA_BEHIND='1', PLASMA_CLIPBOARD=CLIPBOARD)
            app = BuiltIn().get_variable_value('${OPEN}') + '/Contents/MacOS/Garden'
            self.mac = subprocess.Popen([app, '--show', 'track/go'], env=env, stderr=subprocess.DEVNULL)
            return self.mac.pid
        subprocess.run(['xcrun', 'simctl', 'terminate', s.phone, s.app], capture_output=True)
        for left in range(5, -1, -1):  # one that has just started can refuse at first
            r = subprocess.run(['xcrun', 'simctl', 'launch', s.phone, s.app, '-PlasmaOpen', 'track/go', '-PlasmaEdit', all_steps], capture_output=True, text=True)
            if r.returncode == 0:
                return r.stdout.split()[-1]
            time.sleep(3)
        raise AssertionError(r.stderr)

    @keyword
    def look(self, how):
        """`light` or `dark`, for the test's own copy of the Mac app and its own iPhone, or `as it is`."""
        if sys.platform != 'darwin':
            return
        mine = 'com.joebad.garden.test'
        for key in ('NSRequiresAquaSystemAppearance', 'AppleInterfaceStyle'):
            subprocess.run(['defaults', 'delete', mine, key], capture_output=True)
        if how == 'light':
            subprocess.run(['defaults', 'write', mine, 'NSRequiresAquaSystemAppearance', '-bool', 'yes'], check=True)
        if how == 'dark':
            subprocess.run(['defaults', 'write', mine, 'AppleInterfaceStyle', 'Dark'], check=True)
        s = self._screen()
        if s.phone:
            subprocess.run(['xcrun', 'simctl', 'ui', s.phone, 'appearance', 'dark' if how == 'dark' else 'light'], check=True)

    @keyword
    def stop_writing(self):
        """Ends the app at once, as a crash would."""
        if self.mac:
            self.mac.kill()
            self.mac.wait()
            self.mac = None

    @keyword
    def the_draft_should_be(self, device, text):
        """What the editor holds, as Garden kept it. The app may still be at it, so this waits."""
        want, got = text.replace('\\n', '\n'), None
        for _ in range(60):
            mine = [d['text'] for d in self._drafts(device) if is_it(d['ticket']) and d['plan'] and not d['other']]
            got = mine[0] if mine else None
            if got == want:
                logger.info(f'<pre>{want.replace("<", "&lt;")}</pre>', html=True)
                return
            time.sleep(0.5)
        raise AssertionError(f'the draft is\n{got!r}\nnot\n{want!r}')

    @keyword
    def there_should_be_no_draft(self, device):
        for _ in range(40):
            if not self._drafts(device):
                return
            time.sleep(0.5)
        raise AssertionError(f'still there: {self._drafts(device)}')

    @keyword
    def copied_should_be(self, device, words):
        """The words end like this: before them is the ticket's code, which is made anew each time."""
        got = ''
        for _ in range(30):
            if device == 'Mac':
                import AppKit
                got = AppKit.NSPasteboard.pasteboardWithName_(CLIPBOARD).stringForType_('public.utf8-plain-text') or ''
            else:
                got = subprocess.run(['xcrun', 'simctl', 'pbpaste', self._screen().phone], capture_output=True, text=True).stdout
            if re.fullmatch(f'([a-z0-9]{{5}}-)?{re.escape(words)}', got):
                return
            time.sleep(0.5)
        raise AssertionError(f'{got!r} was copied, not {words!r}')

    @keyword
    def every_tool_should_do_and_undo_its_work(self, device):
        text, steps, after = on_each(TOOLS, lambda r: [f'press {r[0]}'])
        self._whole(device, text, steps, after)
        # Pressed again, those that have a way back leave the text as it was.
        text, steps, _ = on_each([t for t in TOOLS if t[3]], lambda r: [f'press {r[0]}', f'press {r[0]}'])
        self._whole(device, text, steps + ['end', 'type !'], text + '!')

    @keyword
    def every_key_should_do_its_work(self):
        text, steps, after = on_each(KEYS, lambda r: [f'key {r[0]}'])
        self._whole('Mac', text, steps, after)

    def _whole(self, device, text, steps, after):
        self.forget_drafts(device)
        self.an_agent_saves_the_plan(device, text)
        self.steps_should_end_with(device, after, *steps)

    @keyword
    def steps_should_end_with(self, device, after, *steps):
        """The draft once every step is done, which a mark typed at the end tells: a text can be right halfway and wrong in the end."""
        self.write(device, 'Edit Plan', *steps, 'end', f'type {DONE}')
        self.the_draft_should_be(device, after + DONE)

    @keyword
    def links_open_in_the_browser(self, pid, *addresses):
        """Clicks each link in the Mac window the way AppKit does, and stops where macOS would hand
        the address to a browser: nobody's browser may come to the front for a test."""
        for a in addresses:
            said = subprocess.run(['lldb', '--batch', '-p', str(pid), '-o', f'command script import "{os.path.join(HERE, "click.py")}"', '-o', f'click {a}'],
                                  capture_output=True, text=True, timeout=180)
            logger.info((said.stdout + said.stderr)[-2000:])
            if f'handed to macOS: {a}' not in said.stdout.splitlines():
                raise AssertionError(f'{a} opened nothing: {(said.stdout + said.stderr)[-900:]}')

    # --- changing the server while somebody writes

    def _ask(self, device, sql):
        db = sqlite3.connect(self._db(device), timeout=10)
        try:
            r = db.execute(sql).fetchone()
            return r[0] if r else ''
        finally:
            db.close()

    def _until(self, what, seconds, is_so):
        end = time.time() + seconds
        while not is_so():
            if time.time() > end:
                raise AssertionError(f'after {seconds} seconds still not: {what}')
            time.sleep(0.1)

    def _press(self, device, message, typed=''):
        """Opens the page Server and presses a button there."""
        self.stop_writing()
        s = self._screen()
        if device == 'Mac':
            env = dict(os.environ, GARDEN_DB=self._db('Mac'), PLASMA_TYPE=typed, PLASMA_PRESS=str(message), PLASMA_BEHIND='1')
            self.mac = subprocess.Popen([BuiltIn().get_variable_value('${OPEN}') + '/Contents/MacOS/Garden', '--show', 'team'], env=env, stderr=subprocess.DEVNULL)
        else:
            subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', s.phone, s.app, '-PlasmaOpen', 'team', '-PlasmaType', typed, '-PlasmaPress', str(message)], check=True, capture_output=True)

    @keyword
    def somebody_agrees_to_change_the_server(self, device):
        """The device is at one server, and somebody agrees to go to another and begins to sign in there. That server
        doesn't say yet how the sign-in went."""
        self.old, self.new = pretend_hub.Hub(), pretend_hub.Hub()
        db = sqlite3.connect(self._db(device), timeout=10)
        self.old.join(db)
        db.execute('DELETE FROM ps_crud')  # everything was sent
        db.commit()
        db.close()
        self._press(device, SIGNIN, self.new.url)
        self._until('asked whether to change the server', 30, lambda: self._ask(device, 'select url from moving where id = 1'))
        self._press(device, MOVE)
        self._until('a sign-in that has begun', 30, lambda: self._ask(device, 'select count(*) from login where id = 2'))

    def _asked(self):
        return [a for a in self.new.asked if a.endswith('/token')]

    @keyword
    def the_sign_in_ends_once_somebody_writes(self, device, text):
        """A new look asks the server how the sign-in went, and gets no answer. Then the editor opens and `text` is typed.
        Only when that is kept does the answer come."""
        self.forget_drafts(device)
        self.stop_writing()
        self.new.signs_in.clear()
        self.new.asked.clear()
        n = self._place(device)
        PRESS['Look'] = f'message {TICK} 0'
        self.write(device, 'Look', 'Edit Plan', 'select 0 999', f'type {text}')
        self._until('the new server being asked', 15, self._asked)
        self.the_draft_should_be(device, text)
        assert self._ask(device, 'select count(*) from login where id = 2'), 'the sign-in was over before anybody wrote'
        self.new.signs_in.set()
        self._until('the end of the sign-in', 30, lambda: not self._ask(device, 'select count(*) from login where id = 2'))
        # What a sign-in deletes, it has deleted a moment later.
        time.sleep(2)

    @keyword
    def nothing_was_deleted(self, device, text):
        assert self._ask(device, 'select url from team where id = 1') == self.old.url, 'the device went to the new server'
        assert any(is_it(d['ticket']) and d['text'] == text for d in self._drafts(device)), f'what was written is gone: {self._drafts(device)}'
        self._plan(device)

    @keyword
    def look_at_the_server(self, device):
        """Opens the page Server, and gives the Mac app's process id."""
        self.stop_writing()
        if device == 'Mac':
            env = dict(os.environ, GARDEN_DB=self._db('Mac'), PLASMA_BEHIND='1')
            self.mac = subprocess.Popen([BuiltIn().get_variable_value('${OPEN}') + '/Contents/MacOS/Garden', '--show', 'team'], env=env, stderr=subprocess.DEVNULL)
            return self.mac.pid
        return self._screen().open_iphone_at('team')

    @keyword
    def somebody_agrees_again(self, device):
        """Now with what was written: that and everything else of the old server goes."""
        self._press(device, MOVE)
        self._until('a sign-in that has begun', 40, lambda: self._ask(device, 'select count(*) from login where id = 2'))
        if device != 'Mac':
            self.look_at_the_server(device)  # somebody returns from the browser
        self._until('being at the new server', 40, lambda: self._ask(device, 'select url from team where id = 1') == self.new.url)
        self.there_should_be_no_draft(device)
        assert not self._ask(device, 'select count(*) from tickets'), 'a ticket of the old server is left'
