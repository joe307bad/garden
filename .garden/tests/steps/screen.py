"""Robot keywords that look at Garden's apps as a person does: they photograph a Mac window or a
simulated iPhone, put the picture in Robot's log, where Garden finds it, and read the words in it."""
import os, shutil, subprocess, sys, time

from robot.api import SkipExecution, logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

HERE = os.path.dirname(os.path.abspath(__file__))


def run(*args, timeout=180, **more):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout, **more)
    if done.returncode:
        raise AssertionError(f'{" ".join(str(a) for a in args)}: {(done.stderr or done.stdout).strip()[-800:]}')
    return done.stdout


def window_picture(pid, path):
    """Photographs the window of a process, and nothing else on the screen. While the screen is locked,
    as with the lid closed, it takes the picture the app draws of itself for Garden's listener. Fails
    if the app came to the front: somebody may be working on this Mac."""
    import AppKit, Quartz
    front = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    if front and front.processIdentifier() == pid:
        raise AssertionError('the app took over the screen: it is in front of everything')
    locked = (Quartz.CGSessionCopyCurrentDictionary() or {}).get('CGSSessionScreenIsLocked')
    own = os.environ.get('GARDEN_OWN_TO', '')
    if locked and not own:
        raise SkipExecution("the screen is locked: only with Garden's listener can a window be seen then")
    for tried in range(40):
        # macOS makes hidden windows of its own for an app that edits text: the one to see is on the screen,
        # or else, as on another desktop or with the lid closed, the biggest.
        mine = [w for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, Quartz.kCGNullWindowID)
                if w['kCGWindowOwnerPID'] == pid and w['kCGWindowLayer'] == 0 and w['kCGWindowBounds']['Height'] > 300]
        shown = [w for w in mine if w.get('kCGWindowIsOnscreen')]
        if not shown and not locked and tried < 10:
            mine = []
        for w in sorted(shown or mine, key=lambda w: -w['kCGWindowBounds']['Height'] * w['kCGWindowBounds']['Width']):
            number = w['kCGWindowNumber']
            if not locked:
                run('screencapture', '-x', '-o', f'-l{number}', path)
                return
            # The newest picture the app drew of this window, whole, once it has settled.
            made = sorted(n for n in os.listdir(own) if n.startswith(f'{number}-') and n.endswith('.png'))
            if len(made) > 1:
                shutil.copyfile(os.path.join(own, made[-1]), path)
                return
        time.sleep(0.5)
    raise AssertionError('no window opened within 20 seconds')


@library(scope='GLOBAL')
class screen:
    def __init__(self):
        self.phone = self.app = self.home = None

    def _picture(self, name):
        folder = os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), 'shots')
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, f'{name}.png')

    def _reads(self, path, words):
        """The picture must show all the words, and none that begin with `not:`. Drawing takes a moment, so the caller tries again."""
        text = run('swift', os.path.join(HERE, 'words.swift'), path)
        flat = ' '.join(text.split())
        lacking = [w for w in words if (w[4:] in flat if w.startswith('not:') else w not in flat)]
        return lacking, flat

    def _until(self, take, name, words):
        path = self._picture(name)
        for _ in range(6):
            take(path)
            lacking, flat = self._reads(path, words)
            if not lacking:
                break
            time.sleep(1)
        logger.info(f'<img src="shots/{name}.png" width="700px">', html=True)
        logger.info(flat)
        if lacking:
            raise AssertionError(f'{name} isn\'t as it should be: {lacking}. It says: {flat}')

    @keyword
    def mac_window_should_say(self, pid, name, *words):
        """Photographs the window of a process, wherever it is on the screen, and reads it."""
        self._until(lambda path: window_picture(int(pid), path), name, words)

    @keyword
    def start_iphone(self, app, bundle_id, database):
        """A new simulated iPhone with the app in it, which finds `database` as its own."""
        self.app = bundle_id
        runtimes = [l.split()[-1] for l in run('xcrun', 'simctl', 'list', 'runtimes', 'ios').splitlines()
                    if l.startswith('iOS ') and 'unavailable' not in l and int(l.split()[1].split('.')[0]) >= 26]
        self.phone = run('xcrun', 'simctl', 'create', 'GardenTest', 'iPhone 17 Pro', runtimes[-1]).strip()
        run('xcrun', 'simctl', 'boot', self.phone)
        run('xcrun', 'simctl', 'bootstatus', self.phone, '-b', timeout=300)
        run('xcrun', 'simctl', 'install', self.phone, app)
        home = run('xcrun', 'simctl', 'get_app_container', self.phone, bundle_id, 'data').strip()
        self.home = home
        support = os.path.join(home, 'Library', 'Application Support')
        os.makedirs(support, exist_ok=True)
        run('cp', database, os.path.join(support, 'garden.db'))

    @keyword
    def open_iphone_at(self, place):
        """Starts the app at a place, and gives its process id."""
        subprocess.run(['xcrun', 'simctl', 'terminate', self.phone, self.app], capture_output=True)
        for left in range(5, -1, -1):  # one that has just started can refuse at first
            try:
                pid = run('xcrun', 'simctl', 'launch', self.phone, self.app, '-PlasmaOpen', place).split()[-1]
                break
            except AssertionError:
                if not left:
                    raise
                time.sleep(3)
        time.sleep(2)
        return pid

    @keyword
    def iphone_should_say(self, name, *words):
        self._until(lambda path: run('xcrun', 'simctl', 'io', self.phone, 'screenshot', path), name, words)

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
    def every_iphone_screen_should_follow_the_guidelines(self, at_least):
        """Has the app check the layout of all it can show, with the smallest, usual and largest text:
        for words cut off, things too small to tap, and what VoiceOver can't name."""
        wrong, said = [], []
        for size in ('extra-small', 'large', 'accessibility-extra-extra-extra-large'):
            run('xcrun', 'simctl', 'ui', self.phone, 'content_size', size)
            subprocess.run(['xcrun', 'simctl', 'terminate', self.phone, self.app], capture_output=True)
            # In the phone's own storage: a simulator can't write to every folder of the Mac.
            log = os.path.join(self.home, 'tmp', f'audit-{size}.log')
            run('xcrun', 'simctl', 'launch', f'--stderr={log}', self.phone, self.app, '-PlasmaAudit', '1')
            for _ in range(180):
                time.sleep(1)
                if not os.path.exists(log):
                    continue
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
        run('xcrun', 'simctl', 'ui', self.phone, 'content_size', 'large')
        if wrong:
            raise AssertionError('\n'.join(wrong))

    @keyword
    def delete_iphone(self):
        if self.phone:
            subprocess.run(['xcrun', 'simctl', 'delete', self.phone], capture_output=True)
            self.phone = None


if __name__ == '__main__':  # screen.py PID PICTURE, for the scripts in this folder
    window_picture(int(sys.argv[1]), sys.argv[2])
