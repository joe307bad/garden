"""Robot keywords that write in Garden's editors, on a Mac and in a simulated iPhone, without anybody's
keyboard: Plasma's apps take the steps from a setting they only read when they start. What was written
is read from the file where Garden keeps drafts, so a test sees every letter of it."""
import json, os, re, sqlite3, subprocess, sys, time

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

# What the page's buttons send: see garden/app/screens.blood and ticket.blood.
EDIT, SAVE, CLOSE, EDIT_PLAN, SAVE_PLAN, DISCARD, TAKE_OTHER = 21, 22, 23, 31, 32, 51, 52
PRESS = {'Edit': f'message {EDIT} 0', 'Save': f'message {SAVE} 0', 'Close': f'message {CLOSE} 0', 'Edit Plan': f'message {EDIT_PLAN} 0',
         'Save Plan': f'message {SAVE_PLAN} 0', 'Discard Plan': f'message {DISCARD} 1', 'Use This Instead': f'message {TAKE_OTHER} 1'}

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
        """Whatever table the board is in, the ticket is JSON in it."""
        db = sqlite3.connect(self._db(device), timeout=10)
        try:
            for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
                for row in db.execute(f'SELECT * FROM "{table}"'):
                    for cell in row:
                        if isinstance(cell, str) and cell.startswith('{') and '"mockups"' in cell and '"text"' in cell:
                            found = find_plan(json.loads(cell))
                            if found is not None:
                                return found
        finally:
            db.close()
        raise AssertionError('no ticket has a plan in this database')

    def _drafts(self, device):
        try:
            return json.load(open(self._db(device) + '.drafts.json'))['drafts']
        except (OSError, ValueError):
            return []

    @keyword
    def forget_drafts(self, device):
        for x in ('.drafts.json', '.drafts.json.new'):
            if os.path.exists(self._db(device) + x):
                os.remove(self._db(device) + x)

    @keyword
    def write(self, device, *steps):
        """Opens the ticket and takes the steps there. `Edit Plan` and other names are the page's
        buttons; the rest is what Plasma's editor takes: `type`, `key`, `press`, `select`, `end`."""
        all_steps = ';;'.join(PRESS.get(s, s) for s in steps)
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
            mine = [d['text'] for d in self._drafts(device) if d['plan'] and not d['other']]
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
        self.write(device, 'Edit Plan', *steps)
        self.the_draft_should_be(device, after)

    @keyword
    def links_open_in_the_browser(self, pid, *addresses):
        """Clicks each link in the Mac window the way AppKit does, and stops where macOS would hand
        the address to a browser: nobody's browser may come to the front for a test."""
        for a in addresses:
            find = (f'@import AppKit; NSMutableArray *all = [NSMutableArray arrayWithObject:[[[NSApp windows] firstObject] contentView]]; NSTextView *hit = nil; NSUInteger at = 0; id to = nil; '
                    'for (NSUInteger i = 0; i < [all count]; i++) { NSView *v = all[i]; [all addObjectsFromArray:[v subviews]]; if (![v isKindOfClass:[NSTextView class]]) continue; '
                    'NSTextStorage *s = [(NSTextView *)v textStorage]; for (NSUInteger c = 0; c < [s length]; c++) { id l = [s attribute:@"NSLink" atIndex:c effectiveRange:NULL]; '
                    f'if (l && [[l description] isEqualToString:@"{a}"]) {{ hit = (NSTextView *)v; at = c; to = l; }} }} }} ')
            said = subprocess.run(['lldb', '--batch', '-p', str(pid), '-o', 'breakpoint set -n "-[NSWorkspace openURL:]"', '-o', 'breakpoint set -r "NSWorkspace openURL:.*configuration"',
                                   '-o', f'expr -l objc++ -i false -- {find} if (hit) [hit clickedOnLink:to atIndex:at]; (id)to',
                                   '-o', 'expr -l objc++ -O -- (id)$x2', '-o', 'process kill'], capture_output=True, text=True, timeout=180).stdout
            logger.info(said[-1500:])
            if a not in said.split('(id)$x2')[-1] or 'breakpoint' not in said:
                raise AssertionError(f'{a} opened nothing: {said[-900:]}')


def find_plan(x):
    if isinstance(x, dict):
        if 'mockups' in x and 'criteria' in x:
            return x.get('text')
        for v in x.values():
            f = find_plan(v)
            if f is not None:
                return f
    if isinstance(x, list):
        for v in x:
            f = find_plan(v)
            if f is not None:
                return f
    return None
