"""Robot keywords for how quick the apps are, and for what stays while news arrives."""
import json, os, re, sqlite3, subprocess, sys, time

from robot.api import SkipExecution, logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import back, device, many, pages, pretend_hub, screen

TRACK_APP, EDIT, SAVE = 29, 21, 22
NEWS_WITHIN = 10.0
LABEL = 'Discard'  # below the text, and only while an editor is open
SCROLL = {'mac': '0', 'phone': 'scroll'}


def calm(minutes=8):
    """Waits until this computer has something to spare: how quick the app is can't be seen on one that is
    busy with other work."""
    if os.environ.get('ANYTIME'):  # to try the tests themselves
        return
    until = time.time() + minutes * 60
    while True:
        said = subprocess.run(['top', '-l', '2', '-n', '0', '-s', '2'], capture_output=True, text=True).stdout
        idle = float([l for l in said.splitlines() if 'CPU usage' in l][-1].split()[-2].rstrip('%'))
        if idle >= 50:
            return
        if time.time() > until:
            raise SkipExecution(f'this Mac is busy with other work ({idle:.0f}% to spare), so times mean nothing')
        time.sleep(5)


def fresh(hub, db):
    """An agent somewhere gives every ticket of the blog another name, and hands in what its last gate lacks."""
    with sqlite3.connect(db) as d:
        rows = d.execute("SELECT id, ticket FROM tickets WHERE id LIKE 'blog-%'").fetchall()
    for id, text in rows:
        t = json.loads(text)
        # As long as before, so nothing moves because a name wraps differently.
        t['name'] = t['name'].replace('Thing', 'Fresh')
        t.update(pr=f'https://github.com/joe307bad/shop/pull/{int(id[-3:]) + 1}', evidence=[{'gate': 'shots', 'address': 'https://github.com/joe307bad/shop/pull/1#shots'}])
        hub.put('tickets', id, {'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'ticket': json.dumps(t)})


def words_picture(path, text):
    """A picture that says `text`. Gives its size in bytes."""
    import AppKit
    image = AppKit.NSImage.alloc().initWithSize_((640, 200))
    image.lockFocus()
    AppKit.NSColor.whiteColor().set()
    AppKit.NSRectFill(((0, 0), (640, 200)))
    AppKit.NSString.stringWithString_(text).drawAtPoint_withAttributes_((40, 70), {AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_(48)})
    image.unlockFocus()
    made = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation()).representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
    data = bytes(made)
    with open(path, 'wb') as f:
        f.write(data)
    return len(data)


@library(scope='GLOBAL')
class speed:
    def __init__(self):
        self.apps, self.devices = {}, {}

    def _device(self, kind):
        if kind not in self.devices:  # made when a test first needs it
            self.devices[kind] = device.of(kind, self.apps[kind])
        return self.devices[kind]

    @keyword
    def garden_is_on(self, kind, app):
        self.apps[kind] = app

    @keyword
    def put_devices_away(self):
        for d in self.devices.values():
            d.close()
        self.devices = {}

    def _look(self, d, name, says, never=()):
        """One picture now, then what it must say and what it must not."""
        path = screen.screen()._picture(name)
        d.picture(path)
        taken = time.time()
        text = ' '.join(screen.run('swift', os.path.join(pages.device.HERE, 'words.swift'), path).split())
        logger.info(f'<img src="shots/{name}.png" width="700px">', html=True)
        logger.info(text)
        lacking, wrong = [w for w in says if w not in text], [w for w in never if w in text]
        if lacking or wrong:
            raise AssertionError(f"{name} doesn't say {lacking} and says {wrong}. It says: {text}")
        self.text = text
        return taken

    @keyword
    def every_page_is_quick(self, kind, how, rounds):
        """95 of 100 clicks on each page show it within the limit."""
        d = self._device(kind)
        calm()
        found = pages.measure(d, int(rounds), how)
        logger.info(f'<pre>{pages.report(found)}</pre>', html=True)
        logger.console(f'\n{kind}, {how}\n{pages.report(found)}')
        slow = {page: round(pages.share(all, .95)) for page, all in found.items() if pages.share(all, .95) > pages.LIMIT}
        d.start('track')
        time.sleep(4)
        self._look(d, f'speed-{kind}-{how}', ['Track', 'tickets all green'])
        d.stop()
        if slow:
            raise AssertionError(f'over {pages.LIMIT:.0f} ms: {slow}\n{pages.report(found)}')

    @keyword
    def back_to_the_end_is_quick(self, kind, rounds):
        """95 of 100 times, Back shows Track within the limit, and every time at its end, where it was left."""
        d = self._device(kind)
        calm()
        took, end = back.measure(d, int(rounds))
        said = pages.report({'Back to the end': took})
        logger.info(f'<pre>{said}</pre>{end} points down', html=True)
        logger.console(f'\n{kind}, {end} points down\n{said}')
        d.start('track', f'1500 {SCROLL[kind]} {back.END}')
        d.wait_for(1)
        self._look(d, f'back-{kind}-end', ['quicker'])
        d.stop()
        if pages.share(took, .95) > pages.LIMIT:
            raise AssertionError(f'over {pages.LIMIT:.0f} ms\n{said}')

    @keyword
    def pictures_appear_as_they_arrive(self, kind):
        """The page opens within the limit, says which pictures aren't here, and shows each once it is."""
        d = self._device(kind)
        calm()
        folder = os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), 'store')
        os.makedirs(folder, exist_ok=True)
        sizes = [words_picture(os.path.join(folder, f'{n:064x}.png'), f'Picture {n + 1} came') for n in range(many.EACH)]
        hub = pretend_hub.Hub(files=folder, picture_delay=2.0)
        try:
            d.fill(hub)
            # The first application is the shop, and its first use case has the tests from 0 on.
            with sqlite3.connect(d.db) as db:
                for n, size in enumerate(sizes):
                    text = db.execute('SELECT test FROM tests WHERE id = ?', (f'shop-{n:06}',)).fetchone()[0].replace('"size": 20000', f'"size": {size}')
                    db.execute('UPDATE tests SET test = ? WHERE id = ?', (text, f'shop-{n:06}'))
                shop = [r[0] for r in db.execute('SELECT id FROM apps ORDER BY id')].index('shop')
            one = pages.case(shop, 0, 0)
            d.start('shop/s0/c0', f'1500 {pages.PART} {one * pages.PARTS + pages.RESULTS}' + (',600 scroll 420' if kind == 'phone' else ''))
            took = float([l for l in d.wait_for(2 if kind == 'phone' else 1) if l.startswith('click ')][0].split()[3]) / 1000
            opened = time.time()
            self._look(d, f'pictures-{kind}-opened', ["which isn't"], ['Picture 1 came'])
            time.sleep(max(0.0, opened + 5.0 - time.time()))
            self._look(d, f'pictures-{kind}-first', ['Picture 1 came'])  # all ten take 20 seconds
            if took > pages.LIMIT:
                raise AssertionError(f'the page took {took:.0f} ms to open')
        finally:
            d.stop()
            hub.close()

    @keyword
    def rows_and_dots_lead_somewhere(self):
        """What can be pressed comes a moment after what shows. This clicks what really lies at a point of the
        window, without the pointer: a row beside its title, a ticket's dot, then the application's fold."""
        d = self._device('mac')
        d.fill()
        for name, x, y, says, never in (('row', 380, 298, ['bank-031', 'gates passed'], []), ('dot', 675, 298, ['Results'], []), ('fold', 300, 183, ['blog-015', 'Bank 0 of 40'], ['bank-031'])):
            d.start('track', f'1500 tap {x * 10000 + y}')
            if [l for l in d.wait_for(1) if l.startswith('click ')][0].split()[4] != 'drawn':
                raise AssertionError(f'nothing happened at the {name}')
            time.sleep(1.5)
            self._look(d, f'pressed-{name}', says, never)
            d.stop()

    @keyword
    def news_shows_and_nobody_loses_their_place(self, kind):
        """Somebody chose an application and scrolled down; then an agent changes its tickets."""
        calm()
        d, hub = self._device(kind), pretend_hub.Hub()
        try:
            d.fill(hub)
            blog = 1 * 2 + 1
            d.start('track', f'1500 {TRACK_APP} {blog},{d.least + 400} {SCROLL[kind]} 700' + (',20000 0 0' if kind == 'mac' else ''))
            before = [l for l in d.wait_for(2) if l.startswith('scrolled ')][-1]
            self._look(d, f'place-{kind}-before', ['blog-0'], ['Fresh ', 'bank-0'])
            seen = set(re.findall(r'blog-\d{3}', self.text))
            fresh(hub, d.db)
            told = time.time()
            time.sleep(NEWS_WITHIN - 1.0)
            taken = self._look(d, f'place-{kind}-after', ['Fresh ', 'blog-0'], ['bank-0'])
            now = set(re.findall(r'blog-\d{3}', self.text))
            logger.info(f'{before}; the picture was taken {taken - told:.1f} seconds after the news')
            # Reading a picture may miss one; a page that jumped shows others.
            if len(seen & now) < 0.7 * len(seen):
                raise AssertionError(f'the page moved: it showed {sorted(seen)}, then {sorted(now)}')
            if kind == 'mac':
                # Until the news no ticket had a pull request, so none was all green. The gates are worked out ahead:
                # at the page's top it has to say those of now.
                d.wait_for(3)
                time.sleep(1)
                self._look(d, 'place-mac-gates', ['of 200 tickets all green'])
                if not re.search(r'\b[1-9]\d* of 200 tickets all green', self.text):
                    raise AssertionError(f'the gates are still those from before the news: {self.text[:200]}')
            if taken - told > NEWS_WITHIN + 0.5:
                raise AssertionError(f'the picture came {taken - told:.1f} seconds after the news')
        finally:
            d.stop()
            hub.close()

    def _ways(self, kind, ways, first):
        """The presses that scroll down a page bit by bit, with time for a picture after each."""
        return ''.join(f',{first if n == 0 else 2500} {SCROLL[kind]} {y}' for n, y in enumerate(ways))

    def _seek(self, d, name, says, done, ways):
        """Takes a picture after each of `_ways`, which follow `done` other presses, and keeps the first that says
        all of `says`. Answers how far down it was: where a text stands differs from one version to the next."""
        at, seen, path = None, [], screen.screen()._picture(name)
        for n in range(ways):
            now = [l for l in d.wait_for(done + n + 1) if l.startswith('scrolled ')][-1]
            if now in seen:
                break  # the page's end
            seen.append(now)
            d.picture(path)
            still = [l for l in d.said() if l.startswith('scrolled ')][-1] == now  # or it went on meanwhile
            text = ' '.join(screen.run('swift', os.path.join(pages.device.HERE, 'words.swift'), path).split())
            if still and all(w in text for w in says):
                at = int(now.split()[1])
                logger.info(f'<img src="shots/{name}.png" width="700px"><p>{at} down</p>', html=True)
                break
        if at is None:
            raise AssertionError(f"{name}: nowhere on the page is {says}, {seen}. It ends with: {text}")
        return at

    @keyword
    def news_leaves_what_is_being_written_alone(self, kind):
        d, hub = self._device(kind), pretend_hub.Hub()
        try:
            d.fill(hub)
            with sqlite3.connect(d.db) as db:
                ticket = [r[0] for r in db.execute('SELECT id FROM tickets ORDER BY at, id')].index('blog-003')
            # Where the editor stands on the page is looked up first.
            down = range(0, 1001, 100)
            d.start('track/blog-003', f'1500 {EDIT} {ticket}' + self._ways(kind, down, 2500))
            editor = self._seek(d, f'writing-{kind}-editor', [LABEL], 1, len(down))
            d.stop()
            d.fill(hub)  # as if it was never opened
            down = range(0, 4001, 400)
            typed = 'Half a sentence about'
            d.start('track/blog-003', f'1500 {EDIT} {ticket},{d.least + 400} {SCROLL[kind]} {editor},{d.least + 400} type 0,{int(NEWS_WITHIN * 2000)} {SAVE} {ticket}' + self._ways(kind, down, 5000), typed)
            d.wait_for(3)
            time.sleep(1)
            self._look(d, f'writing-{kind}-before', [LABEL, typed])
            fresh(hub, d.db)
            time.sleep(NEWS_WITHIN)
            self._look(d, f'writing-{kind}-after', [LABEL, typed])
            # News gave every ticket of the blog another number, and the text still goes to its own.
            d.wait_for(4)
            until = time.time() + NEWS_WITHIN
            while True:
                with sqlite3.connect(d.db) as db:
                    tickets = [json.loads(r[0]) for r in db.execute('SELECT ticket FROM tickets')]
                has = [t['id'] for t in tickets if t['plan'].get('ac') == typed]
                if has or time.time() > until:
                    break
                time.sleep(0.2)
            if has != ['blog-003'] or [t for t in tickets if t['id'] == 'blog-003'][0]['name'] != 'Fresh 4 of the blog is quicker':
                raise AssertionError(f'saved to {has}')
            # The page shows it too, which has the saved text in another place than the editor.
            self._seek(d, f'writing-{kind}-saved', [typed], 4, len(down))
        finally:
            d.stop()
            hub.close()
