"""Robot keywords for what people and agents attach to a ticket: from the apps, through MCP, and on its way to the team.
Files are given to the apps without a panel or the pointer: whoever works on this Mac keeps the screen and the keyboard."""
import base64, json, os, re, signal, sqlite3, subprocess, sys, tempfile, time

from robot.api import logger
from robot.api.deco import keyword, library

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import device, pretend_hub, screen
from servers import Machine

ATTACH, ATTACHED, SAVE_NOTE, DETACH, PHOTOS, FILES = 70, 72, 73, 74, 103, 104  # garden/app/attachments.blood, garden/phone/main.blood
SIGNIN, DECLINE, SIGNOUT, LEAVE, MOVE, DEED = 13, 9, 15, 54, 41, 47  # garden/app/screens.blood and ticket.blood
TICKET = 'blog-003'
SCROLL = {'mac': '0', 'phone': 'scroll'}
# One pixel of WebP: nothing on a Mac makes one.
WEBP = base64.b64decode('UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA')
ROOT = os.path.abspath(os.path.join(device.HERE, '..', '..', '..'))


def until(what, get, seconds=30):
    """What `get` gives, once it gives something."""
    end = time.time() + seconds
    while True:
        got = get()
        if got:
            return got
        if time.time() > end:
            raise AssertionError(f'after {seconds} seconds there is still no {what}: {got!r}')
        time.sleep(0.2)


@library(scope='GLOBAL')
class attach:
    def __init__(self):
        self.apps, self.devices, self.hubs, self.made = {}, [], [], None

    # What there is to attach.

    def _files(self):
        """A picture and a recording of each kind, and what a ticket can't have."""
        if self.made:
            return self.made
        import AppKit
        at = tempfile.mkdtemp(prefix='garden-attach-')
        path = lambda name: os.path.join(at, name)
        image = AppKit.NSImage.alloc().initWithSize_((320, 150))
        image.lockFocus()
        AppKit.NSColor.whiteColor().set()
        AppKit.NSRectFill(((0, 0), (320, 150)))
        for text, y in (('The till is stuck', 90), ('Error 41', 40)):
            AppKit.NSString.stringWithString_(text).drawAtPoint_withAttributes_((20, y), {AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_(28)})
        image.unlockFocus()
        rep = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
        with open(path('till.png'), 'wb') as f:
            f.write(bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})))
        for kind, name in (('jpeg', 'till.jpg'), ('heic', 'till.heic'), ('gif', 'till.gif')):
            screen.run('sips', '-s', 'format', kind, path('till.png'), '--out', path(name))
        with open(path('till.webp'), 'wb') as f:
            f.write(WEBP)
        for name, seconds, width in (('stuck.mov', 6, 320), ('stuck.mp4', 6, 320)):
            screen.run('swift', os.path.join(device.HERE, 'movie.swift'), path(name), str(seconds), str(width))
        with open(path('notes.txt'), 'w') as f:
            f.write('Press Pay twice\n')
        with open(path('film.mov'), 'wb') as f:  # takes no room on the disk
            f.write(b'\0\0\0\x14ftypqt  ')
            f.truncate(101_000_000)
        with open(path('long.png'), 'wb') as f:  # goes in five parts
            f.write(open(path('till.png'), 'rb').read() + os.urandom(13_000_000))
        self.made = at
        return at

    def _file(self, name):
        return os.path.join(self._files(), name)

    # The devices.

    @keyword
    def attachments_are_tried_on(self, kind, app):
        self.apps[kind] = app

    def _device(self, kind, hub=None):
        d = device.of(kind, self.apps[kind])
        self.devices.append(d)
        d.fill(hub)
        with sqlite3.connect(d.db) as db:  # a short page, so that a window has room for the attachments with its end
            db.execute("UPDATE tickets SET ticket = json_set(ticket, '$.cases', json_array(json_extract(ticket, '$.cases[0]'))) WHERE id = ?", (TICKET,))
        return d

    def _hub(self, **more):
        self.hubs.append(pretend_hub.Hub(**more))
        return self.hubs[-1]

    @keyword
    def nothing_is_attached_any_more(self):
        """After a test: its apps, devices and servers go."""
        for x in self.devices + self.hubs:
            x.close()
        self.devices, self.hubs = [], []

    def _rows(self, d):
        """What is attached on this device, the oldest first."""
        with sqlite3.connect(d.db, timeout=30) as db:
            rows = db.execute("SELECT ticket FROM tickets WHERE id LIKE ? ORDER BY at, id", (TICKET + '/%',)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def _has(self, d, *names):
        until('attachments ' + ', '.join(names), lambda: sorted(r['file']['about'] for r in self._rows(d)) == sorted(names))
        return self._rows(d)

    def _says(self, d, kind, name, *words, without=(), most=9000):
        """A picture of the page that says all of it, wherever on the page that is: the app is asked to scroll down in steps."""
        seen, down = [], 0
        path = screen.screen()._picture(name)
        end = time.time() + 40
        while time.time() < end:
            d.picture(path)
            text = ' '.join(screen.run('swift', os.path.join(device.HERE, 'words.swift'), path).split())
            if all(w in text for w in words):
                wrong = [w for w in without if w in text]
                if wrong:
                    raise AssertionError(f'{name} says {wrong}: {text}')
                logger.info(f'<img src="shots/{name}.png" width="{700 if kind == "mac" else 300}px">', html=True)
                return text
            seen.append(text)
            time.sleep(0.3)
        logger.info(f'<img src="shots/{name}.png" width="500px">', html=True)
        raise AssertionError(f'{name} never says {words}. At last: {seen[-1]}. The app said {d.said()[-6:]}')

    def _down(self, kind, *more):
        """Presses that go to the end of the page, where the attachments are, and then do `more`."""
        wait = 1500 if kind == 'mac' else 2500
        return ','.join([f'{wait} {SCROLL[kind]} 9000'] + [f'{ms} {k} {arg}' for ms, k, arg in more])

    # What the tests do.

    @keyword
    def files_come_from_a_panel_the_pointer_and_the_clipboard(self):
        import AppKit
        d = self._device('mac')
        d.start('track/' + TICKET, self._down('mac', (800, ATTACH, 0), (5000, SCROLL['mac'], 9000), (5000, SCROLL['mac'], 9000)), files=[self._file('till.png'), self._file('stuck.mov'), self._file('notes.txt'), self._file('film.mov')])
        got = self._has(d, 'till.png', 'stuck.mov')
        assert all(r['at'] for r in got), got
        self._says(d, 'mac', 'mac-attached-chosen', 'The till is stuck', 'stuck.mov', "notes.txt isn't a picture or a recording", 'too big for a ticket', 'up to 100 MB')
        # Once more, and it is still there once.
        name = 'garden-test-%d' % os.getpid()
        board = AppKit.NSPasteboard.pasteboardWithName_(name)
        give = lambda how: dict(DYLD_INSERT_LIBRARIES=os.path.join(ROOT, 'target', 'click.dylib'), PLASMA_CLIPBOARD=name, GIVE=how)
        try:
            board.clearContents()
            board.writeObjects_([AppKit.NSURL.fileURLWithPath_(self._file(n)) for n in ('till.jpg', 'till.png')])
            d.start('track/' + TICKET, self._down('mac', (7000, SCROLL['mac'], 9000), (5000, SCROLL['mac'], 9000)), **give('drop'))
            d.wait_for(1)
            os.kill(d.process.pid, signal.SIGUSR1)
            self._has(d, 'till.png', 'stuck.mov', 'till.jpg')
            self._says(d, 'mac', 'mac-attached-dropped', 'till.jpg')
            board.clearContents()
            with open(self._file('till.gif'), 'rb') as f:  # other pixels than the PNG has, so it is another picture
                rep = AppKit.NSBitmapImageRep.imageRepWithData_(AppKit.NSData.dataWithBytes_length_(*(lambda b: (b, len(b)))(f.read())))
            board.setData_forType_(rep.TIFFRepresentation(), 'public.tiff')
            d.start('track/' + TICKET, self._down('mac', (7000, SCROLL['mac'], 9000), (5000, SCROLL['mac'], 9000)), **give('paste'))
            d.wait_for(1)
            os.kill(d.process.pid, signal.SIGUSR1)
            self._has(d, 'till.png', 'stuck.mov', 'till.jpg', 'Pasted.png')
            self._says(d, 'mac', 'mac-attached-pasted', 'Pasted.png')
        finally:
            board.releaseGlobally()

    @keyword
    def an_iphone_offers_photos_and_files(self):
        d = self._device('phone')
        d.start('track/' + TICKET, self._down('phone', (900, ATTACH, 0)))
        self._says(d, 'phone', 'iphone-attach-asks', 'Add a File', 'Photos', 'Files', 'Cancel')
        # The system's own pickers come up, each in a process of its own.
        d.start('track/' + TICKET, self._down('phone', (900, PHOTOS, 0)))
        self._says(d, 'phone', 'iphone-attach-photos', 'Photos', 'Collections')
        d.start('track/' + TICKET, self._down('phone', (900, FILES, 0)))
        self._says(d, 'phone', 'iphone-attach-files', 'Recents')
        # What is chosen there comes back as these do.
        for kind, name in ((PHOTOS, 'till.heic'), (FILES, 'stuck.mp4')):
            d.start('track/' + TICKET, self._down('phone', (900, kind, 0), (5000, SCROLL['phone'], 9000), (5000, SCROLL['phone'], 9000)), files=[self._file(name)])
            until(name, lambda: name in [r['file']['about'] for r in self._rows(d)])
        self._says(d, 'phone', 'iphone-attached', 'stuck.mp4')

    @keyword
    def files_chosen_together_stay_in_order(self, kind):
        """Five pictures are chosen at once. Then the times are changed to ones as Garden kept them before, where the
        zeros at the end are left out: as text, 54.30211Z comes after 54.302115Z. The end of the page has room for the
        last two, and `show_ticket` has all five."""
        import AppKit
        names = ['window.png', 'apple.png', 'table.png', 'kettle.png', 'basket.png']  # not in the order of their letters
        for i, name in enumerate(names):  # each of another colour, so that it is another file
            image = AppKit.NSImage.alloc().initWithSize_((320, 16))
            image.lockFocus()
            AppKit.NSColor.colorWithHue_saturation_brightness_alpha_(i / 5, 0.6, 0.9, 1).set()
            AppKit.NSRectFill(((0, 0), (320, 16)))
            image.unlockFocus()
            rep = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
            with open(self._file(name), 'wb') as f:
                f.write(bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})))
        d = self._device(kind)
        m = self._machine(d)
        gives = (ATTACH if kind == 'mac' else FILES, 0)  # Photos gives its files in the order in which they were copied
        d.start('track/' + TICKET, self._down(kind, (900, *gives), (5000, SCROLL[kind], 9000), (5000, SCROLL[kind], 9000)), files=[self._file(n) for n in names])
        rows = {r['file']['about']: r for r in self._has(d, *names)}
        when = [float(re.search(r':([\d.]+)Z$', rows[n]['at'])[1]) for n in names]
        steps = [round((b - a) % 60, 6) for a, b in zip(when, when[1:])]
        assert all(0 < s < 1 for s in steps), f'the times don\'t follow the order of choosing: {when}'
        self._stand_in_order(d, m, kind, f'{kind}-chosen-in-order', names)
        d.stop()
        old = ['53', '54', '54.1', '54.30211', '54.302115']
        with sqlite3.connect(d.db, timeout=30) as db:
            for n, second in zip(names, old):
                changed = db.execute("UPDATE tickets SET ticket = json_set(ticket, '$.at', ?) WHERE id LIKE ? AND json_extract(ticket, '$.file.about') = ?", (f'2026-12-31T18:30:{second}Z', TICKET + '/%', n)).rowcount
                assert changed == 1, (n, changed)
        d.start('track/' + TICKET, self._down(kind))
        self._stand_in_order(d, m, kind, f'{kind}-older-in-order', names)

    def _stand_in_order(self, d, m, kind, picture, names):
        """The page's end has the last two of these and `show_ticket` has all, one below the other as they are here."""
        on_page = self._says(d, kind, picture, 'Add a File', names[-1])
        if kind == 'phone':  # the last but one is just above what shows
            end = int([l for l in d.said() if l.startswith('scrolled ')][-1].split()[1])
            d.start('track/' + TICKET, f'2500 {SCROLL[kind]} {end - 150}')
            on_page = self._says(d, kind, picture, *names[-2:])
        for where, text, those in ((picture, on_page, names[-2:]), ('show_ticket', m.agent(('show_ticket', {'ticket': TICKET})), names)):
            assert sorted(those, key=text.find) == those and all(n in text for n in those), f'{where} has them as {sorted(those, key=text.find)}: {text}'

    @keyword
    def every_attachment_opens_and_keeps_a_note(self, kind):
        d = self._device(kind)
        m = self._machine(d)
        for name in ('till.png', 'stuck.mov'):
            m.agent(('add_attachment', {'ticket': TICKET, 'file': self._file(name)}))
        ids = {r['file']['about']: r['ticket'] + '/' + r['file']['name'][:12] for r in self._rows(d)}
        first = 2000 if kind == 'mac' else 3000
        d.start('track/' + ids['till.png'])
        self._says(d, kind, f'{kind}-picture-large', 'The till is stuck', 'Error 41', 'Added by', 'Note')
        n = [r['file']['about'] for r in self._board(d)].index('till.png')
        d.start('track/' + ids['till.png'], f'{first} type 0,900 {SAVE_NOTE} {n}', 'Press Pay twice')
        until('note', lambda: [r for r in self._rows(d) if r.get('note') == 'Press Pay twice'])
        d.start('track/' + TICKET, self._down(kind))
        self._says(d, kind, f'{kind}-note', 'Press Pay twice')
        d.start('track/' + ids['till.png'], f'{first} type 0,900 {SAVE_NOTE} {n}', 'Press Pay once')
        until('changed note', lambda: [r for r in self._rows(d) if r.get('note') == 'Press Pay once'])
        d.start('track/' + ids['stuck.mov'])
        self._says(d, kind, f'{kind}-recording', 'Recording', 'SECOND' if kind == 'mac' else 'Play stuck.mov')
        if kind == 'phone':  # there it plays over the whole screen, and stays at its end
            d.start('track/' + ids['stuck.mov'], f'{first} play 0')
            self._says(d, kind, 'phone-recording-plays', 'SECOND 6')
        # Apart from the gates, which stand as they stood.
        said = m.agent(('show_ticket', {'ticket': TICKET}))
        assert 'attachments, which show what it is about' in said and 'Press Pay once' in said, said
        with sqlite3.connect(d.db) as db:
            t = json.loads(db.execute('SELECT ticket FROM tickets WHERE id = ?', (TICKET,)).fetchone()[0])
        assert not t.get('evidence') and [s['passed'] for s in t['standings']] == [True] * 4, t

    def _board(self, d):
        """The attachments of the whole team, in the order the apps number them."""
        with sqlite3.connect(d.db, timeout=30) as db:
            rows = [json.loads(r[0]) for r in db.execute("SELECT ticket FROM tickets WHERE id LIKE '%/%' ORDER BY at, id")]
        return rows

    def _machine(self, d):
        """An agent on the device whose database this is."""
        m = Machine(tempfile.mkdtemp(prefix='garden-attach-agent-'), 'workbench')
        m.env['GARDEN_DB'] = d.db
        return m

    @keyword
    def an_agent_attaches_and_sees(self):
        d = self._device('mac')
        m = self._machine(d)
        s = m.session()
        try:
            for name in ('till.png', 'till.jpg', 'till.heic', 'till.gif', 'till.webp', 'stuck.mp4', 'stuck.mov'):
                said = s.call('add_attachment', ticket=TICKET, file=self._file(name), note='From ' + name)
                assert 'Attached to' in said and 'no evidence' in said, said
            for name, why in (('notes.txt', "isn't a picture or a recording"), ('film.mov', 'too big'), ('nowhere.png', "can't be read")):
                a = s.send('tools/call', {'name': 'add_attachment', 'arguments': {'ticket': TICKET, 'file': self._file(name)}})
                assert why in json.dumps(a), a
                if name != 'nowhere.png':
                    assert 'PNG, JPEG, HEIC, GIF and WebP pictures and MP4 and MOV recordings work, up to 100 MB' in json.dumps(a), a
            told = s.call('show_ticket', ticket=TICKET)
            logger.info(told)
            ids = {name: i for i, name in re.findall(r'(\S+/[0-9a-f]{12}): a (?:picture|recording), (\S+?),', told)}
            assert len(ids) == 7 and 'note: From till.heic' in told and re.search(r'added by .* on \d{4}-', told), told
            shots = os.path.join(os.path.dirname(screen.screen()._picture('x')), '')
            for name in ('till.png', 'till.jpg', 'till.heic', 'till.gif', 'till.webp'):
                a = s.send('tools/call', {'name': 'show_attachment', 'arguments': {'attachment': ids[name]}})['result']['content']
                picture = [c for c in a if c['type'] == 'image']
                assert len(picture) == 1 and 'From ' + name in a[0]['text'], a[0]
                if name in ('till.png', 'till.heic'):
                    self._agent_saw(shots, 'agent-' + name.replace('.', '-'), picture[0], 'The till is stuck')
            a = s.send('tools/call', {'name': 'show_attachment', 'arguments': {'attachment': ids['stuck.mov'], 'stills': 3}})['result']['content']
            texts, stills = [c['text'] for c in a if c['type'] == 'text'], [c for c in a if c['type'] == 'image']
            times = [float(t) for t in re.findall(r'At ([\d.]+) s', ' '.join(texts))]
            assert len(stills) == 3 and len(times) == 3 and times == sorted(times), texts
            path = re.search(r'(/\S+\.mov)', texts[0])
            assert path and os.path.getsize(path.group(1)) == os.path.getsize(self._file('stuck.mov')), texts[0]
            for i, (t, c) in enumerate(zip(times, stills)):
                self._agent_saw(shots, f'agent-still-{i}', c, f'SECOND {int(t) + 1}')
        finally:
            s.close()

    def _agent_saw(self, folder, name, content, words):
        path = os.path.join(folder, name + ('.png' if 'png' in content['mimeType'] else '.jpg'))
        with open(path, 'wb') as f:
            f.write(base64.b64decode(content['data']))
        text = ' '.join(screen.run('swift', os.path.join(device.HERE, 'words.swift'), path).split())
        logger.info(f'<img src="shots/{os.path.basename(path)}" width="300px">', html=True)
        if words not in text:
            raise AssertionError(f'{name} shows {text!r}, not {words!r}')

    @keyword
    def they_reach_the_team_when_they_can(self):
        """Without a network it waits; then it goes, part by part, while the app does other work; the other devices have it
        soon after; and once it is removed it is gone everywhere."""
        hub = self._hub(picture_delay=1.5)
        mac, phone = self._device('mac', hub), self._device('phone', hub)
        hub.away = True
        n = 0
        mac.start('track/' + TICKET, self._down('mac', (800, ATTACH, 0), (5000, SCROLL['mac'], 9000), (5000, SCROLL['mac'], 9000)), files=[self._file('long.png')])
        self._has(mac, 'long.png')
        self._says(mac, 'mac', 'mac-attached-waits', 'long.png', 'Waiting')
        mac.stop()  # it survives the end of the app
        hub.away = False
        phone.start('track/' + TICKET, self._down('phone'))
        mac.start('track/' + TICKET, self._down('mac'))
        self._says(mac, 'mac', 'mac-attached-sending', 'long.png', 'Sending,')
        size = os.path.getsize(self._file('long.png'))
        sent = lambda: [f for f in hub.parts.values() if len(f) == f['of'] + 1]
        until('whole file on the server', sent, 60)
        begun = time.time()
        assert b''.join(sent()[0][i] for i in range(sent()[0]['of'])) == open(self._file('long.png'), 'rb').read()
        self._has(phone, 'long.png')
        took = time.time() - begun
        logger.info(f'on the iPhone {took:.1f} seconds after it was sent')
        assert took <= 10, took
        self._says(phone, 'phone', 'iphone-attached-elsewhere', 'long.png', 'The till is stuck', without=['Waiting', 'Sending'])
        assert size > 12_000_000
        # Removing asks first.
        n = [r['file']['about'] for r in self._board(mac)].index('long.png')
        r = self._rows(mac)[0]
        one, name = r['ticket'] + '/' + r['file']['name'][:12], r['file']['name']
        mac.start('track/' + one, f"2000 {SCROLL['mac']} 9000")
        self._says(mac, 'mac', 'mac-attached-remove', 'Remove Screenshot')
        mac.start('track/' + one, f'2000 {DETACH} {n}')
        until('removal', lambda: not self._rows(mac))
        until('removal on the iPhone', lambda: not self._rows(phone), 15)
        until('removal on the server', lambda: name not in hub.parts, 20)
        self._says(phone, 'phone', 'iphone-attached-gone', 'Add a File', without=['long.png'])

    # What deletes an attachment that only this device has.

    def _ask(self, d, sql):
        with sqlite3.connect(d.db, timeout=30) as db:
            r = db.execute(sql).fetchone()
        return r[0] if r else ''

    def _kept(self, d):
        """The files of attachments on this device, by what they were called."""
        folder = os.path.join(os.path.dirname(d.db), 'files')
        return sorted(r['file']['about'] for r in self._rows(d) if os.path.exists(os.path.join(folder, r['file']['name'])))

    def _attach(self, d, kind, *names):
        """Somebody puts files on the ticket. Their rows reach the server, but it can't take the files."""
        had = self._kept(d)
        d.start('track/' + TICKET, f'1500 {PHOTOS if kind == "phone" else ATTACH} 0', files=[self._file(n) for n in names])
        until('attachments ' + ', '.join(names), lambda: self._kept(d) == sorted({*had, *names}))

    def _all_rows_went(self, d):
        until('rows at the server', lambda: not self._ask(d, 'SELECT count(*) FROM ps_crud'), 40)

    def _server_page(self, d, *presses, typed=''):
        d.start('team', ','.join(presses), typed)

    @keyword
    def nothing_that_was_not_sent_goes_unasked(self, kind):
        """Changing the server, also when something is attached after somebody agreed; signing out; and showing another team
        after the old one took the person out. Each names the attachment first, and each can be left."""
        old, new = self._hub(), self._hub()
        old.takes_files, new.in_browser = False, True
        d = self._device(kind, old)
        title = self._ask(d, f"SELECT json_extract(ticket, '$.name') FROM tickets WHERE id = '{TICKET}'")
        lost = lambda name: f'{name} on {title}'
        server = lambda: self._ask(d, 'SELECT url FROM team WHERE id = 1')
        begun = lambda: self._ask(d, 'SELECT count(*) FROM login WHERE id = 2')

        # Another server.
        self._attach(d, kind, 'till.png')
        self._all_rows_went(d)
        self._server_page(d, f'1500 type 0,900 {SIGNIN} 0', typed=new.url)
        until('question', lambda: self._ask(d, 'SELECT url FROM moving WHERE id = 1'))
        self._says(d, kind, f'{kind}-change-names-it', 'Change Server?', 'lost for good', lost('till.png'), without=['nothing is lost'])
        self._server_page(d, f'1500 {DECLINE} 0')
        until('answer', lambda: not self._ask(d, 'SELECT url FROM moving WHERE id = 1'))
        assert self._kept(d) == ['till.png'] and server() == old.url
        self._server_page(d, f'1500 type 0,900 {SIGNIN} 0', typed=new.url)
        until('question', lambda: self._ask(d, 'SELECT url FROM moving WHERE id = 1'))
        self._server_page(d, f'1500 {MOVE} 0')
        until('sign-in that has begun', begun)
        # Somebody is still signing in there when one more file is attached.
        self._attach(d, kind, 'till.jpg')
        new.signs_in.set()
        until('end of the sign-in', lambda: not begun(), 40)
        time.sleep(2)  # what a sign-in deletes, it has deleted by then
        assert self._kept(d) == ['till.jpg', 'till.png'] and server() == old.url, (self._kept(d), server())
        self._server_page(d)
        self._says(d, kind, f'{kind}-change-asks-again', 'Change Server?', lost('till.jpg'), lost('till.png'))
        self._server_page(d, f'1500 {DECLINE} 0')
        until('answer', lambda: not self._ask(d, 'SELECT url FROM moving WHERE id = 1'))

        # Signing out.
        self._all_rows_went(d)
        self._server_page(d, f'1500 {SIGNOUT} 0')
        self._says(d, kind, f'{kind}-sign-out-names-it', 'Sign Out?', 'lost for good', lost('till.png'), without=['nothing is lost'])
        assert self._kept(d) == ['till.jpg', 'till.png'] and server() == old.url
        self._server_page(d, f'1500 {LEAVE} 0')
        until('end of the team', lambda: not server())
        until('end of its files', lambda: not self._kept(d) and not self._rows(d))

        # Another team, when the one that shows has taken this person out.
        d.stop()
        teams = [dict(id=i, name=n, mine=True, people=['ann'], invited=[]) for i, n in (('home', 'Tills'), ('web', 'Web'))]
        known = dict(user='ann', team='home', orgs=[dict(id='shop', name='Shop', owner=True, people=[dict(user='ann', name='ann', owner=True)], teams=teams)])
        d.fill(old)
        with sqlite3.connect(d.db) as db:
            db.execute("INSERT OR REPLACE INTO place VALUES (1, 'home', ?, 0)", (json.dumps(known),))
            db.execute('DELETE FROM ps_crud')  # everything else was sent
        old.out = {'home'}
        self._attach(d, kind, 'till.png')
        until('refusal', lambda: "aren't in this team" in self._ask(d, 'SELECT trouble FROM team WHERE id = 1'), 40)
        d.start('settings/teams/t/web')
        self._says(d, kind, f'{kind}-team-asks-first', 'Show This Team', 'asks first')
        d.start('settings/teams/t/web/show')
        self._says(d, kind, f'{kind}-team-names-it', 'Show Web?', 'lost for good', lost('till.png'))
        assert self._kept(d) == ['till.png']
        d.start('settings/teams/t/web/show', f'1500 {DEED} 0')
        until('other team', lambda: self._ask(d, 'SELECT team FROM place WHERE id = 1') == 'web', 40)
        until('end of its files', lambda: not self._kept(d))
