"""Robot keywords that look at Garden's apps as a person does: they photograph a Mac window or a
simulated iPhone, put the picture in Robot's log, where Garden finds it, and read the words in it."""
import os, re, shutil, subprocess, sys, time

from robot.api import SkipExecution, logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import device, stack


def run(*args, timeout=180, **more):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout, **more)
    if done.returncode:
        raise AssertionError(f'{" ".join(str(a) for a in args)}: {(done.stderr or done.stdout).strip()[-800:]}')
    return done.stdout


def is_locked():
    import Quartz
    return (Quartz.CGSessionCopyCurrentDictionary() or {}).get('CGSSessionScreenIsLocked')


def is_whole(b):
    """Whether these are the bounds of an app's window, not of something small beside it. While Mission Control
    shows, macOS gives every window smaller, in the shape it has; its picture is still taken at its full size."""
    return b['Height'] > 300 or b['Height'] > 100 and abs(b['Width'] / b['Height'] - 980 / 660) < 0.03


def window_picture(pid, path):
    """Photographs the window of a process, and nothing else on the screen. While the screen is locked,
    as with the lid closed, it takes the picture the app draws of itself for Garden's listener. Fails
    if the app came to the front: somebody may be working on this Mac."""
    import AppKit, Quartz
    front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    if front and front.processIdentifier() == pid:
        raise AssertionError('the app took over the screen: it is in front of everything')
    locked, refused = is_locked(), None
    own = os.environ.get('GARDEN_OWN_TO', '')
    if locked and not own:
        raise SkipExecution("the screen is locked: only with Garden's listener can a window be seen then")
    for tried in range(40):
        # macOS makes hidden windows of its own for an app that edits text: the one to see is on the screen,
        # or else, as on another desktop or with the lid closed, the biggest.
        mine = [w for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID)
                if w['kCGWindowOwnerPID'] == pid and w['kCGWindowLayer'] == 0 and is_whole(w['kCGWindowBounds'])]
        shown = [w for w in mine if w.get('kCGWindowIsOnscreen')]
        if not shown and not locked and tried < 10:
            mine = []
        for w in sorted(shown or mine, key=lambda w: -w['kCGWindowBounds']['Height'] * w['kCGWindowBounds']['Width']):
            number = w['kCGWindowNumber']
            if not locked:
                try:
                    run('screencapture', '-x', '-o', f'-l{number}', path)
                    return
                except AssertionError as e:  # a Mac that is very busy refuses now and then
                    refused = e
                    continue
            # The newest picture the app drew of this window, whole, once it has settled.
            made = sorted(n for n in os.listdir(own) if n.startswith(f'{number}-') and n.endswith('.png'))
            if len(made) > 1:
                shutil.copyfile(os.path.join(own, made[-1]), path)
                return
        time.sleep(0.5)
    state = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
    seen = [(w['kCGWindowLayer'], int(w['kCGWindowBounds']['Width']), int(w['kCGWindowBounds']['Height'])) for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID) if w['kCGWindowOwnerPID'] == pid]
    raise refused or AssertionError(f'no window within 20 seconds; the app is {state or "gone"}, with windows (layer, width, height) {seen}')


def picture(of, path):
    """Photographs a Mac app's window, by its process id, or a simulated iPhone, by its own."""
    if str(of).isdigit():
        window_picture(int(of), path)
    else:
        run('xcrun', 'simctl', 'io', of, 'screenshot', path)


def pixels(path):
    """A picture's width, height, and its rows as bytes, four for each pixel."""
    import Quartz
    from Foundation import NSURL
    image = Quartz.CGImageSourceCreateImageAtIndex(Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(path), None), 0, None)
    wide, high = Quartz.CGImageGetWidth(image), Quartz.CGImageGetHeight(image)
    data = bytearray(wide * 4 * high)
    page = Quartz.CGBitmapContextCreate(data, wide, high, 8, wide * 4, Quartz.CGColorSpaceCreateDeviceRGB(), Quartz.kCGImageAlphaPremultipliedLast)
    Quartz.CGContextDrawImage(page, Quartz.CGRectMake(0, 0, wide, high), image)
    Quartz.CGContextFlush(page)
    data = bytes(data)
    return wide, high, [data[y * wide * 4:(y + 1) * wide * 4] for y in range(high)]


def changed(a, b, inside=None):
    """The box (left, top, right, bottom) in which two pictures differ, or None. The bar at the top and
    the bottom, where toasts come and go, don't count, nor does what isn't `inside` a box, if one is given."""
    (wide, high, one), (w, h, two) = pixels(a), pixels(b)
    if (wide, high) != (w, h):
        return (0, 0, wide, high)
    if inside:
        left, top, right, bottom = inside
        wide, one, two = right + 1 - left, [r[left * 4:right * 4 + 4] for r in one[:bottom + 1]], [r[left * 4:right * 4 + 4] for r in two[:bottom + 1]]
        box = [y for y in range(top, bottom + 1) if one[y] != two[y]]
        return (left, box[0], right, box[-1]) if box else None
    rows = [y for y in range(high // 7, high * 4 // 5) if one[y] != two[y]]
    if not rows:
        return None
    across = [x for y in rows for x in range(wide) if one[y][x * 4:x * 4 + 4] != two[y][x * 4:x * 4 + 4]]
    return (min(across), rows[0], max(across), rows[-1])


def small(box):
    """Whether a box is no bigger than a dot with its outline, 24 points at three pixels each."""
    return box and box[2] - box[0] < 72 and box[3] - box[1] < 72


def wait_until(turning, of, path, within):
    """Two pictures taken shortly after each other differ only where something moves. Keeps the last, and
    gives where that is and how long it took."""
    if turning and str(of).isdigit() and is_locked():
        raise SkipExecution("the screen is locked: the picture an app draws of itself doesn't show what moves")
    began, box = time.time(), None
    while True:
        seen = time.time() - began
        picture(of, path + '.a.png')
        time.sleep(0.25)
        picture(of, path)
        box = changed(path + '.a.png', path)
        os.remove(path + '.a.png')
        if seen <= max(float(within), 0.5) and (small(box) if turning else box is None):
            return box, seen
        if seen > float(within):
            raise AssertionError(f'after {seen:.0f} seconds, {"nothing the size of a dot turns" if turning else "something still moves"}: {box}')


@library(scope='GLOBAL')
class screen:
    def __init__(self):
        self.phone = self.app = self.home = self.turned = None

    def _picture(self, name):
        folder = os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), 'shots')
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, f'{name}.png')

    def _reads(self, path, words):
        """The picture must show all the words, and none that begin with `not:`. Drawing takes a moment, so the caller tries again."""
        text = run('swift', os.path.join(HERE, 'words.swift'), path)
        flat = re.sub(r'(?<![A-Za-z])O (?=(passed|running|to come|of)\b)', '0 ', ' '.join(text.split()))  # it takes a nought for a letter
        close = flat.replace(' ', '')  # it can miss a space
        lacking = [w for w in words if (w[4:].replace(' ', '') in close if w.startswith('not:') else w.replace(' ', '') not in close)]
        return lacking, flat

    def _until(self, take, name, words, without=''):
        path = self._picture(name)
        for _ in range(6):
            take(path)
            lacking, flat = self._reads(path, words)
            if without and without.replace(' ', '') in flat.replace(' ', ''):  # it can miss a space
                lacking = lacking + ['nothing of ' + without]
            if not lacking:
                break
            time.sleep(1)
        logger.info(f'<img src="shots/{name}.png" width="700px">', html=True)
        logger.info(flat)
        if lacking:
            raise AssertionError(f'{name} isn\'t as it should be: {lacking}. It says: {flat}')

    @keyword
    def mac_window_should_say(self, pid, name, *words, without=''):
        """Photographs the window of a process, wherever it is on the screen, and reads it."""
        self._until(lambda path: window_picture(int(pid), path), name, words, without)

    @keyword
    def it_should_say_for_a_moment(self, device, pid, name, *words, seconds=30):
        """What goes again by itself, such as a toast: photographed over and over from before it comes, and read afterwards,
        as reading a picture takes longer than it stays."""
        import shutil, tempfile
        path, folder, all = self._picture(name), tempfile.mkdtemp(prefix='garden-moment-'), []
        try:
            end, read = time.time() + seconds, 0
            while True:
                while time.time() < end and len(all) - read < 8:
                    one = os.path.join(folder, '%03d.png' % len(all))
                    try:
                        picture(pid if device == 'Mac' else self.phone, one)
                        all.append(one)
                    except AssertionError as e:  # its window may not be there yet
                        why = e
                        time.sleep(0.2)
                for one in all[read:]:
                    lacking, flat = self._reads(one, words)
                    if not lacking:
                        shutil.copyfile(one, path)
                        logger.info(f'<img src="shots/{name}.png" width="700px">', html=True)
                        return
                read = len(all)
                if time.time() >= end:
                    raise AssertionError(f'none of {len(all)} pictures in {seconds} seconds says {words}. The last says: {flat if all else why}')
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def _of(self, what):
        return self.phone if what == 'iphone' else what

    @keyword
    def a_dot_should_turn(self, what, name, within, elsewhere='no'):
        """Something the size of a dot, and nothing else, moves in the window of a process, or on the `iphone`.
        `elsewhere`: not where it did the last time."""
        path, last, end = self._picture(name), self.turned, time.time() + float(within)
        while True:
            box, seen = wait_until(True, self._of(what), path, max(0, end - time.time()))
            if elsewhere == 'no' or not last or box[0] > last[2] or box[2] < last[0]:
                break
            if time.time() > end:
                raise AssertionError(f'it still turns where it did: {box}')
        self.turned = box
        logger.info(f'<img src="shots/{name}.png" width="700px">', html=True)
        logger.info(f'after {seen:.1f} seconds, {box} moves')

    @keyword
    def nothing_should_turn(self, what, within=10):
        wait_until(False, self._of(what), self._picture('still'), within)

    @keyword
    def an_outline_should_stand_still(self, before, name):
        """Where the outline turned before, the iPhone shows something as high that wasn't there in the picture `before`."""
        path = self._picture(name)
        picture(self.phone, path)
        logger.info(f'<img src="shots/{name}.png" width="700px">', html=True)
        box, had = changed(self._picture(before), path, self.turned), self.turned
        if not box or box[3] - box[1] < (had[3] - had[1]) * 0.9:
            raise AssertionError(f'there is no outline around the dot at {had}: {box}')

    @keyword
    def reduce_motion_on_iphone(self, on):
        run('xcrun', 'simctl', 'spawn', self.phone, 'defaults', 'write', 'com.apple.Accessibility', 'ReduceMotionEnabled', '-bool', on)

    @keyword
    def start_iphone(self, app, bundle_id, database):
        """A new simulated iPhone with the app in it, which finds `database` as its own."""
        self.app = bundle_id
        # One at a time: a phone that is forgotten keeps running after the tests.
        self.delete_iphone()
        self.phone = run('sh', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'iphone.sh'), 'GardenTest', timeout=300).strip()
        run('xcrun', 'simctl', 'install', self.phone, app)
        home = run('xcrun', 'simctl', 'get_app_container', self.phone, bundle_id, 'data').strip()
        self.home = home
        self.iphone_uses(database)

    @keyword
    def iphone_uses(self, database):
        """The app finds a copy of `database` as its own the next time it opens. Gives where that copy is."""
        subprocess.run(['xcrun', 'simctl', 'terminate', self.phone, self.app], capture_output=True)
        support = os.path.join(self.home, 'Library', 'Application Support')
        os.makedirs(support, exist_ok=True)
        own = os.path.join(support, 'garden.db')
        for old in (own, own + '-wal', own + '-shm'):
            if os.path.exists(old):
                os.remove(old)
        shutil.copyfile(database, own)
        BuiltIn().set_suite_variable('${IPHONE DB}', own)
        return own

    @keyword
    def open_iphone_at(self, place):
        """Starts the app at a place, and gives its process id."""
        subprocess.run(['xcrun', 'simctl', 'terminate', self.phone, self.app], capture_output=True)
        # The simulator adds to a log that is there.
        log = os.path.join(self.home, 'tmp', 'app.log')
        if os.path.exists(log):
            os.remove(log)
        for left in range(5, -1, -1):  # one that has just started can refuse at first
            try:
                pid = run('xcrun', 'simctl', 'launch', f'--stderr={log}', self.phone, self.app, '-PlasmaOpen', place).split()[-1]
                break
            except AssertionError:
                if not left:
                    raise
                time.sleep(3)
        time.sleep(2)
        return pid

    @keyword
    def iphone_log(self):
        """What the app has written since `Open iPhone At`."""
        with open(os.path.join(self.home, 'tmp', 'app.log'), errors='replace') as f:
            return f.read()

    @keyword
    def iphone_should_say(self, name, *words, without=''):
        self._until(lambda path: run('xcrun', 'simctl', 'io', self.phone, 'screenshot', path), name, words, without)

    @keyword
    def iphone_app_should_live_on(self, place, *kinds):
        """Opens the app, has it do all of `kinds` beside the page, its threads having stack to spare: past the
        end of it the app ends at once. What it uses is noted by stack.m, and judged by stack.py."""
        noted = os.path.join(self.home, 'tmp', 'stack.txt')
        if os.path.exists(noted):
            os.remove(noted)
        os.environ['SIMCTL_CHILD_DYLD_INSERT_LIBRARIES'] = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'target', 'stack.dylib')
        try:
            pid = int(self.open_iphone_at(place))
        finally:
            del os.environ['SIMCTL_CHILD_DYLD_INSERT_LIBRARIES']
        kinds, until = [int(k) for k in kinds], time.time() + 40
        while not (os.path.exists(noted) and all(('beside', k) in stack.deepest(noted) for k in kinds)):
            if not device.lives(pid):
                raise AssertionError(f'the app ended: {device.last_words(pid)}')
            if time.time() > until:
                break
            time.sleep(0.5)
        time.sleep(2)  # what it says is drawn
        if not device.lives(pid):
            raise AssertionError(f'the app ended: {device.last_words(pid)}')
        logger.info(f'<pre>{stack.check(noted, kinds)}</pre>', html=True)

    @keyword
    def choose_iphone_row(self, pid, row):
        """Chooses a row of the list that is showing, counted from 0. A simulator can't be tapped from
        a script, so the debugger tells the list what a finger would."""
        code = ('id app = (id)[(Class)objc_getClass("UIApplication") sharedApplication]; '
                'id tabs = (id)[(id)[(id)[app windows] firstObject] rootViewController]; '
                'id nav = (id)[tabs selectedViewController]; id first = (id)[(id)[nav viewControllers] firstObject]; '
                'id table = (id)[(id)[(id)[first view] subviews] lastObject]; '
                f'id at = (id)[(Class)objc_getClass("NSIndexPath") indexPathForRow:(long){int(row)} inSection:(long)0]; '
                '(void)[(id)[table delegate] tableView:table didSelectRowAtIndexPath:at]; '
                '(unsigned long)[(id)[nav viewControllers] count]')
        said = run('lldb', '--batch', '-p', pid, '-o', f'expr -l objc++ -- {code}', '-o', 'detach')
        if '= 2' not in said:
            raise AssertionError(f'choosing row {row} opened nothing: {said[-600:]}')

    @keyword
    def iphone_bar_should_stand_lower(self, pid, points):
        """The bar with the title and the buttons must stand `points` below where iOS would put it, right
        under the clock, on the page that is showing. The debugger asks the app itself."""
        code = ('id app = (id)[(Class)objc_getClass("UIApplication") sharedApplication]; '
                'id window = (id)[(id)[app windows] firstObject]; '
                'id bar = (id)[(id)[(id)[window rootViewController] selectedViewController] navigationBar]; '
                '(id)[(id)[(id)[window valueForKey:@"safeAreaInsets"] description] '
                'stringByAppendingString:(id)[(id)[bar valueForKey:@"frame"] description]]')
        said = run('lldb', '--batch', '-p', pid, '-o', f'expr -l objc++ -O -- {code}', '-o', 'detach')
        found = re.search(r'UIEdgeInsets: \{([\d.]+),[^}]*\}NSRect: \{\{[\d.]+, ([\d.]+)\}', said)
        if not found:
            raise AssertionError(f"the bar wasn't found: {said[-600:]}")
        clock, bar = float(found[1]), float(found[2])
        logger.info(f'the clock\'s area ends at {clock:g} points, and the bar begins at {bar:g}')
        if bar - clock != float(points):
            raise AssertionError(f'the bar stands {bar - clock:g} points lower, not {points}')

    @keyword
    def every_iphone_screen_should_follow_the_guidelines(self, at_least, place=None):
        """Has the app check the layout of all it can show, with the smallest, usual and largest text:
        for words cut off, things too small to tap, and what VoiceOver can't name. The page at `place`
        is photographed at each size."""
        wrong, said = [], []
        for size in ('extra-small', 'large', 'accessibility-extra-extra-extra-large'):
            run('xcrun', 'simctl', 'ui', self.phone, 'content_size', size)
            subprocess.run(['xcrun', 'simctl', 'terminate', self.phone, self.app], capture_output=True)
            # In the phone's own storage: a simulator can't write to every folder of the Mac.
            log = os.path.join(self.home, 'tmp', f'audit-{size}.log')
            if os.path.exists(log):  # of an earlier check
                os.remove(log)
            run('xcrun', 'simctl', 'launch', f'--stderr={log}', self.phone, self.app, '-PlasmaAudit', '1')
            for _ in range(10):
                if os.path.exists(log):
                    break
                time.sleep(1)
            else:
                raise AssertionError(f"{size}: the app started, but the simulator didn't write its log, "
                                     f"so the layout wasn't checked. It should be at {log}")
            for _ in range(180):
                time.sleep(1)
                said = [l for l in open(log, errors='replace').read().splitlines() if l.startswith('audit:')]
                if said and said[-1].startswith('audit: finished'):
                    break
            else:
                raise AssertionError(f'{size}: the check got stuck: {said[-3:]}')
            logger.info(f'{size}: {said[-1]}')
            if int(said[-1].split()[2]) < int(at_least):
                raise AssertionError(f'{size}: only {said[-1].split()[2]} screens were checked')
            if ', 0 problems' not in said[-1]:
                wrong += [f'{size}: {l}' for l in said if ': at screen' not in l]
            if place:
                self.open_iphone_at(place)
                name = f'text-iphone-{size}'
                run('xcrun', 'simctl', 'io', self.phone, 'screenshot', self._picture(name))
                logger.info(f'<img src="shots/{name}.png" width="300px">', html=True)
        run('xcrun', 'simctl', 'ui', self.phone, 'content_size', 'large')
        if wrong:
            raise AssertionError('\n'.join(wrong))

    # `presses` below are the app's own, for tests, as nothing may touch the pointer: "MILLISECONDS KIND ARG",
    # each so long after the page before it showed. garden/app/screens.blood says what the kinds are; `scroll`
    # scrolls to ARG points from the top, and `back` is the Back button. `news DATABASE` between two of them
    # has 40 tickets taken away once the page before it shows, as when news arrives, and the app read it.

    def _pressed(self, start, log, presses, back, scroll, database=None):
        """Starts the app, and gives how far each page was scrolled once it showed."""
        steps, news = [], None
        for p in presses:
            if p == 'news':
                news = len(steps)
            else:
                ms, kind, arg = p.split()
                steps.append(f'{ms} {dict(back=back, scroll=scroll).get(kind, kind)} {arg}')
        start(', '.join(steps))
        for _ in range(240):
            time.sleep(0.5)
            said = open(log, errors='replace').read().splitlines() if os.path.exists(log) else []
            at = [int(l.split()[1]) for l in said if l.startswith('scrolled ')]
            if news is not None and len(at) >= news:
                run('sh', os.path.join(HERE, 'long.sh'), database(), 'less')
                news = None
            if len(at) >= len(steps):
                logger.info(', '.join(f'{s} -> {y}' for s, y in zip(steps, at)))
                return at
        raise AssertionError(f'only {len(at)} of {len(steps)} presses were answered: {said[-3:]}')

    @keyword
    def mac_scrolls(self, app, database, place, name, words, *presses):
        """Opens the app at a place, presses, photographs the page it ends at, and gives how far each was scrolled."""
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            own, log, started = os.path.join(folder, 'garden.db'), os.path.join(folder, 'said'), []
            shutil.copyfile(database, own)

            def start(clicks):
                started.append(subprocess.Popen([os.path.join(app, 'Contents/MacOS/Garden'), '--show', place], stderr=open(log, 'w'),
                                                env=dict(os.environ, GARDEN_DB=own, PLASMA_BEHIND='1', PLASMA_CLICKS=clicks)))
            try:
                at = self._pressed(start, log, presses, '19', '0', lambda: own)
                self._until(lambda path: window_picture(started[0].pid, path), name, words)
                return at
            finally:
                for p in started:
                    p.kill()
                    p.wait()

    @keyword
    def iphone_scrolls(self, database, place, name, words, *presses):
        """The same on the simulated iPhone, whose Back button is iOS's own."""
        own, log = self.iphone_uses(database), os.path.join(self.home, 'tmp', 'pressed.log')
        if os.path.exists(log):
            os.remove(log)
        at = self._pressed(lambda clicks: run('xcrun', 'simctl', 'launch', f'--stderr={log}', self.phone, self.app, '-PlasmaOpen', place, '-PlasmaClicks', clicks),
                           log, presses, '0', 'scroll', lambda: own)
        time.sleep(1)  # the new screen slides in
        self._until(lambda path: run('xcrun', 'simctl', 'io', self.phone, 'screenshot', path), name, words)
        return at

    @keyword
    def delete_iphone(self):
        if self.phone:
            subprocess.run(['sh', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'iphone.sh'), 'done', self.phone], capture_output=True)
            self.phone = None


# For the scripts in this folder: screen.py PID PICTURE, or screen.py turning|quiet PID|IPHONE PICTURE SECONDS
if __name__ == '__main__':
    if sys.argv[1] in ('turning', 'quiet'):
        where, took = wait_until(sys.argv[1] == 'turning', *sys.argv[2:5])
        print(f'after {took:.1f} seconds')
    elif sys.argv[1] == 'says':  # says OF PATH WORDS WITHOUT
        of, path, words, without = sys.argv[2:6]
        for _ in range(6):
            picture(of, path)
            flat = run('swift', os.path.join(HERE, 'words.swift'), path).replace('\n', '').replace(' ', '')
            if words.replace(' ', '') in flat and without.replace(' ', '') not in flat:
                break
            time.sleep(1)
        else:
            raise SystemExit(f'{path} should say "{words}" and not "{without}". It says: {flat}')
    else:
        window_picture(int(sys.argv[1]), sys.argv[2])
