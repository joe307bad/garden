"""Robot keywords for the site of results and releases: a small shop with real runs of Robot, `garden site` as a person
types it, and the site served from this Mac alone and looked at in Chrome and in Safari on a simulated iPhone."""
import functools, hashlib, html, http.server, json, os, re, shutil, subprocess, tempfile, threading, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser

from robot.api import logger
from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

import servers
from origins import Session

# What Garden knows and the public must not: each is in the shop's results, and none may be anywhere in a site.
PRIVATE = ['joes-secret-mac', 'Claude the agent', 'private-branch', '/Users/somebody/keys', 'the goal is a secret', 'nobody reads this plan']


class Links(HTMLParser):
    """Every address in a page, and every tag."""
    def __init__(self, text):
        super().__init__()
        self.found, self.tags, self.inline = [], set(), []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        for k, v in attrs:
            if k in ('href', 'src', 'poster', 'srcset', 'action', 'data'):
                self.found.append((tag, v))
            if k.startswith('on') or k == 'style':
                self.inline.append((tag, k))


class Host(http.server.SimpleHTTPRequestHandler):
    """Static files as any host serves them: also a part of one, which Safari wants of a video. Beside them, for the test alone,
    the page that measures the others, and what it found."""
    measure, said, seen = '', None, []

    def log_message(self, *_):
        pass

    def do_GET(self):
        Host.seen.append(self.path)
        part = re.match(r'bytes=(\d+)-(\d*)$', self.headers.get('Range', ''))
        at = self.translate_path(self.path)
        if self.path == '/measure':
            whole, head = Host.measure.encode(), {'Content-Type': 'text/html'}
            self.send_response(200)
        elif part and os.path.isfile(at):
            with open(at, 'rb') as f:
                whole = f.read()
            a, b = int(part[1]), min(int(part[2] or len(whole)), len(whole) - 1)
            head = {'Content-Type': self.guess_type(at), 'Content-Range': 'bytes %d-%d/%d' % (a, b, len(whole)), 'Accept-Ranges': 'bytes'}
            whole = whole[a:b + 1]
            self.send_response(206)
        else:
            return super().do_GET()
        for k, v in {**head, 'Content-Length': str(len(whole))}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(whole)

    def do_POST(self):
        Host.said = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(204)
        self.end_headers()


def every_file(folder):
    return sorted(os.path.relpath(os.path.join(d, f), folder) for d, _, files in os.walk(folder) for f in files)


@library(scope='SUITE')
class timeline:
    def __init__(self):
        self.work = self.shop = self.env = self.server = None

    def _garden(self, *args, ok=True):
        r = subprocess.run(['garden', *args], cwd=self.shop, env=self.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
        said = r.stdout + r.stderr
        logger.info('$ garden %s\n%s' % (' '.join(args), said))
        assert (r.returncode == 0) == ok, 'garden %s ended with %d: %s' % (' '.join(args), r.returncode, said)
        return said

    def _git(self, *args):
        return subprocess.run(['git', '-c', 'user.email=test@example.com', '-c', 'user.name=test', *args], cwd=self.shop, check=True, capture_output=True, text=True).stdout.strip()

    @keyword
    def make_a_shop_with_results(self, work):
        """Two tickets whose tests ran with Robot, with pictures and a recording, and one whose tests never ran."""
        shutil.rmtree(work, ignore_errors=True)
        self.work, self.shop = work, os.path.join(work, 'shop')
        os.makedirs(os.path.join(self.shop, 'tests'))
        pay = servers.picture('The till of the shop', [('Payments it takes', 'cash, card'), ('Last payment', '12.50, by card')], 'pay', work)
        list_ = servers.picture('What is in the shop', [('Shelf', 'apples\npears\nplums')], 'list', work)
        secret = servers.picture('Customers', [('Names and addresses', 'Ann Example, 1 Example Street')], 'secret', work)
        film = os.path.join(work, 'film.mov')
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=980x660:rate=60:duration=3', '-metadata', 'author=somebody-private', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', film], check=True)
        with open(os.path.join(self.shop, 'tests', 'shop.robot'), 'w') as f:
            f.write(('*** Test Cases ***\nA card payment goes through\n    [Tags]    case:shop/sell/pay\n    Log    <img src="%s">    html=yes\n'
                     'The receipt <b>is</b> printed\n    [Tags]    case:shop/sell/pay\n    Log    <img src="%s">    html=yes\n'
                     'The shelf is listed\n    [Tags]    case:shop/sell/list\n    Log    <img src="%s">    html=yes\n'
                     'A refund is refused without its receipt\n    [Tags]    case:shop/sell/list\n    Fail    nothing is at /Users/somebody/keys\n'
                     'It rings\n    [Tags]    case:shop/sell/ring\n    Log    never ran\n') % (pay, secret, list_))
        self._git('init', '-q', '-b', 'private-branch', '.'), self._git('add', '.'), self._git('commit', '-qm', 'one')
        agent = Session(self.shop, os.path.join(work, 'data', 'garden.db'), 'joes-secret-mac')
        self.env = agent.env
        agent.call('save_app', id='shop', name='The Shop', tests={'folder': 'tests'})
        agent.call('save_scenario', app='shop', id='sell', name='Sell', cases=[{'id': c, 'name': c} for c in ('pay', 'list', 'ring')])
        agent.call('save_ticket', id='card', name='People can pay by card', app='shop', goal='the goal is a secret', plan='nobody reads this plan', criteria=['It pays'], cases=['shop/sell/pay'], branch='private-branch',
                   users_see='A new button, **Pay by card**, and a receipt.\n\n- It takes `contactless` cards\n- It says what [cards](https://example.org/cards?a=1&b=2) it takes')
        agent.call('save_ticket', id='shelf', name='See what is on the shelf', app='shop', criteria=['It lists'], cases=['shop/sell/list'], branch='private-branch', users_see='A list of everything there is.')
        agent.call('save_ticket', id='bell', name='A bell', app='shop', criteria=['It rings'], cases=['shop/sell/ring'], branch='private-branch')
        command, env, out = agent.turn('Claude the agent')
        subprocess.run(command + ['--exclude', 'case:shop/sell/ring', 'tests'], cwd=self.shop, env=env, capture_output=True, timeout=120)
        # No window opens in this run, so the recording that the listener would have made is put in its place.
        with open(os.path.join(out, 'garden.json')) as f:
            told = json.load(f)
        for t in told['tests']:
            if t['longname'].endswith('A card payment goes through'):
                t['video'], t['no_video'] = film, ''
        with open(os.path.join(out, 'garden.json'), 'w') as f:
            json.dump(told, f)
        said = agent.call('add_evidence', output=os.path.join(out, 'output.xml'))
        assert 'Recorded 4 tests' in said and '1 videos' in said, said
        agent.call('end_run')
        for t in ('card', 'shelf', 'bell'):
            agent.call('check_gates', ticket=t)
        agent.end()
        return self._git('rev-parse', '--short=7', 'HEAD')

    def _id(self, ticket):
        return re.search(r'\((\w+-%s)\)' % ticket, self._garden('tickets')).group(1)

    @keyword
    def newest_of(self, folder, ticket):
        """A ticket's entry in a site, by its id."""
        entry = self._id(ticket)
        assert os.path.isdir(os.path.join(self._folder(folder), 'entries', entry)), entry
        return entry

    def _folder(self, name):
        return os.path.join(self.work, name)

    @keyword
    def draft(self, folder, *args):
        """What a person is shown, and the code to publish it with."""
        said = self._garden('site', 'draft', self._folder(folder), *args)
        assert said.startswith('Nothing is published yet.'), said
        return said, re.search(r'garden site publish (\w+)', said).group(1)

    @keyword
    def publish(self, folder, *args):
        said, code = self.draft(folder, *args)
        self._garden('site', 'publish', code)
        return said

    # An entry, as its page has it.

    def _page(self, folder, entry):
        with open(os.path.join(self._folder(folder), 'entries', entry, 'index.html')) as f:
            return f.read()

    @keyword
    def a_result_becomes_an_entry(self, folder, commit):
        said = self.publish(folder, '--name', 'The shop, as it grows', '--ticket', 'card')
        entry, page = self._id('card'), self._page(folder, self._id('card'))
        for words in ('People can pay by card', 'The Shop', commit, '2 of 2 tests passed', 'A card payment goes through', 'The receipt &lt;b&gt;is&lt;/b&gt; printed', '✓ Passed', '<strong>Pay by card</strong>', '<li>It takes <code>contactless</code> cards</li>', 'href="https://example.org/cards?a=1&amp;b=2"'):
            assert words in page, '%s is missing in %s' % (words, page)
            assert html.unescape(re.sub('<[^>]*>', '', words)).strip('✓ ').lower().split('href')[0] in said.lower().replace('**', '').replace('`', ''), 'the draft never said ' + words
        here = os.path.join(self._folder(folder), 'entries', entry)
        # The very pictures that the tests made, and the recording as an MP4 without the name that was in it.
        sums = lambda paths: {hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in paths}
        shown = [os.path.join(here, f) for f in re.findall(r'<img [^>]*src="([^"]+)"', page)]
        assert sums(shown) == sums([os.path.join(self.work, n + '.png') for n in ('pay', 'secret')]), shown
        films = re.findall(r'<video [^>]*src="([^"#]+)', page)
        assert len(films) == 1, films
        told = subprocess.run(['ffprobe', '-loglevel', 'error', '-show_entries', 'stream=codec_name,width:format=duration:format_tags', os.path.join(here, films[0])], capture_output=True, text=True, check=True).stdout
        assert 'codec_name=h264' in told and 'width=980' in told and 'somebody-private' not in told and abs(float(re.search('duration=([0-9.]+)', told)[1]) - 3) < 0.2, told
        return said

    @keyword
    def a_failed_test_says_so(self, folder):
        self.publish(folder, '--ticket', 'shelf')
        page = self._page(folder, self._id('shelf'))
        assert '1 of 2 tests passed' in page and '✗ Failed</span> A refund is refused without its receipt' in page, page

    @keyword
    def a_ticket_without_results_is_refused(self, folder):
        said = self._garden('site', 'draft', self._folder(folder), '--ticket', 'bell', ok=False)
        assert 'there is nothing to publish' in said, said

    @keyword
    def a_release_becomes_an_entry(self, folder):
        notes = os.path.join(self.work, 'notes.md')
        with open(notes, 'w') as f:
            f.write("## What's new\n\n- Pay by **card**\n- The shelf, listed\n")
        said = self.publish(folder, '--release', '1.2.0', '--app', 'shop', '--notes', notes, '--download', 'For a Mac=https://example.org/shop-1.2.0.zip', '--download', 'Source=https://example.org/shop/v1.2.0')
        page = self._page(folder, 'shop-1-2-0')
        for words in ('The Shop 1.2.0', 'Release', '<li>Pay by <strong>card</strong></li>', 'The shelf, listed', '<a href="https://example.org/shop-1.2.0.zip">For a Mac</a>', '<a href="https://example.org/shop/v1.2.0">Source</a>'):
            assert words in page, '%s is missing in %s' % (words, page)
        with open(os.path.join(self._folder(folder), 'index.html')) as f:
            line = f.read()
        assert 'entries/shop-1-2-0/index.html' in line, line
        for bad in ('javascript:alert(1)', 'http://example.org/x'):
            assert 'needs a name and an https address' in self._garden('site', 'draft', self._folder(folder), '--release', '1.3', '--app', 'shop', '--download', 'x=' + bad, ok=False)
        return said

    # The site as visitors get it.

    @keyword
    def serve(self, folder):
        """A plain file server, as any host of static files is, that only this Mac reaches."""
        handler = functools.partial(Host, directory=self._folder(folder))
        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return 'http://127.0.0.1:%d' % self.server.server_address[1]

    @keyword
    def stop_serving(self):
        if self.server:
            self.server.shutdown()
            self.server = None

    def _get(self, address):
        with urllib.request.urlopen(address, timeout=10) as r:
            return r.geturl(), r.read()

    @keyword
    def the_timeline_is(self, address, *titles):
        """The newest first, whatever was corrected since. Each title's address opens that entry by itself."""
        text = self._get(address)[1].decode()
        there = [(html.unescape(t), a) for a, t in re.findall(r'<h2><a href="([^"]+)">([^<]+)</a>', text)]
        assert [t for t, _ in there] == list(titles), there
        posted = re.findall(r'<time datetime="([^"]+)"', text)
        assert posted == sorted(posted, reverse=True) and len(set(posted)) == len(titles), posted
        for title, at in there:
            # Also without the file's name, as people share it.
            for a in (at, at[:-len('index.html')]):
                page = self._get(urllib.parse.urljoin(address + '/', a))[1].decode()
                assert '<h1>%s</h1>' % html.escape(title) in page, (title, page)
        assert len({a for _, a in there}) == len(titles), there

    @keyword
    def the_site_needs_nothing_but_its_files(self, folder):
        """No script, no form, and nothing fetched from elsewhere: every address leads to a file here, or is a link somebody wrote."""
        top = self._folder(folder)
        files = every_file(top)
        pages = [f for f in files if f.endswith('.html')]
        assert len(pages) >= 4, files
        for p in pages:
            with open(os.path.join(top, p)) as f:
                page = Links(f.read())
            assert not page.tags & {'script', 'iframe', 'form', 'object', 'embed'} and not page.inline, (p, page.tags, page.inline)
            for tag, at in page.found:
                if tag == 'a' and at.startswith('https://example.org/'):
                    continue
                assert '://' not in at and not at.startswith('/'), (p, tag, at)
                assert os.path.isfile(os.path.normpath(os.path.join(top, os.path.dirname(p), at.split('#')[0]))), '%s leads to %s, which is not there' % (p, at)
        with open(os.path.join(top, 'style.css')) as f:
            assert 'url(' not in f.read()
        kinds = {os.path.splitext(f)[1] or f for f in files}
        assert kinds <= {'.html', '.css', '.json', '.png', '.mp4', '.nojekyll'}, kinds

    @keyword
    def chrome_shows_it_at(self, address, folder, *widths):
        """Each page in Chrome, as wide as a phone, a tablet and a computer: nothing sticks out, every picture shows, and every
        video plays. A page beside them measures that, which a site without scripts can't do itself."""
        pages = [f for f in every_file(self._folder(folder)) if f.endswith('.html')]
        measure = """<!doctype html><meta charset=utf-8><body><script>
        const pages = %s, widths = %s, said = [];
        const wait = (m) => new Promise(r => setTimeout(r, m));
        async function look(p, w) {
          const f = document.createElement('iframe'); f.style = `width:${w}px;height:800px;border:0`; f.src = '/' + p; document.body.append(f);
          await new Promise(r => f.onload = r);
          const d = f.contentDocument, wrong = [];
          for (const i of d.images) { i.loading = 'eager'; await i.decode().catch(() => {}); if (!i.naturalWidth) wrong.push('no picture ' + i.src); }
          for (const v of d.querySelectorAll('video')) { v.muted = true; await Promise.race([v.play().catch(e => wrong.push('' + e)), wait(8000)]); for (let n = 0; n < 40 && !(v.currentTime > 0.2); n++) await wait(100); if (!(v.currentTime > 0.2)) wrong.push('no film ' + v.src); }
          const e = d.documentElement; if (e.scrollWidth > w) wrong.push(`${e.scrollWidth} wide`);
          for (const a of d.querySelectorAll('nav a, h2 a, .downloads a')) { const h = a.getBoundingClientRect().height; if (h < 32) wrong.push(`${a.textContent} is ${h} high`); }
          const size = parseFloat(getComputedStyle(d.body).fontSize); if (size < 16) wrong.push('small text: ' + size);
          said.push({p, w, pictures: d.images.length, films: d.querySelectorAll('video').length, wrong}); f.remove();
        }
        (async () => { for (const p of pages) await Promise.all(widths.map(w => look(p, w))); await fetch('/said', {method: 'POST', body: JSON.stringify(said)}); })();
        </script>""" % (json.dumps(pages), json.dumps([int(w) for w in widths]))
        Host.measure, Host.said = measure, None
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            chrome = subprocess.Popen([servers.CHROMES[0], '--headless', '--no-first-run', '--user-data-dir=' + d, '--remote-debugging-port=0', '--autoplay-policy=no-user-gesture-required', address + '/measure'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                said = servers.until('Chrome to have looked at every page', lambda: Host.said, seconds=60)
            finally:
                chrome.kill()
                chrome.wait()
        logger.info(json.dumps(said, indent=1))
        assert len(said) == len(pages) * len(widths) and not [s for s in said if s['wrong']], [s for s in said if s['wrong']]
        assert sum(s['pictures'] for s in said) and sum(s['films'] for s in said), said

    @keyword
    def picture_in_chrome(self, address, name, width, height):
        out = os.path.join(BuiltIn().get_variable_value('${OUTPUT DIR}'), name + '.png')
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            subprocess.run([servers.CHROMES[0], '--headless', '--no-first-run', '--hide-scrollbars', '--user-data-dir=' + d, '--force-device-scale-factor=2', '--window-size=%s,%s' % (width, height), '--virtual-time-budget=5000', '--screenshot=' + out, address], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        assert os.path.exists(out), 'Chrome drew no picture'
        logger.info('<img src="%s.png" width="700">' % name, html=True)

    @keyword
    def start_an_iphone_with_safari(self):
        screen = BuiltIn().get_library_instance('screen')
        screen.delete_iphone()
        screen.phone = subprocess.run(['sh', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'iphone.sh'), 'GardenSite'], check=True, capture_output=True, text=True, timeout=300).stdout.strip()

    @keyword
    def safari_opens(self, address):
        """Until it has fetched the page: a Safari that was just installed may show its welcome first, and forget the address."""
        phone, path = BuiltIn().get_library_instance('screen').phone, urllib.parse.urlsplit(address).path
        for _ in range(3):
            Host.seen = []
            subprocess.run(['xcrun', 'simctl', 'openurl', phone, address], check=True, capture_output=True, timeout=60)
            try:
                return servers.until('Safari to fetch ' + address, lambda: path in Host.seen, seconds=20)
            except AssertionError as e:
                logger.info(str(e))
        raise AssertionError('Safari never fetched ' + address)

    # What is chosen, and what isn't.

    @keyword
    def a_draft_publishes_nothing(self, folder):
        """Everything that would be public is said, the folder isn't even there, and a draft that changed can't be published."""
        said, code = self.draft(folder, '--ticket', 'card')
        top = self._folder(folder)
        assert not os.path.exists(top), every_file(top)
        for words in ('“A card payment goes through” passed', 'picture-1.png', 'picture-2.png', 'video-1.mp4', 'Look at the page'):
            assert words in said, words
        page = re.search(r'^  (/.*index\.html)$', said, re.M)[1]
        with open(page) as f:
            assert 'People can pay by card' in f.read()
        assert 'there is no such draft' in self._garden('site', 'publish', 'abcdef123456', ok=False) and not os.path.exists(top)
        with open(os.path.join(os.path.dirname(page), 'picture-1.png'), 'ab') as f:
            f.write(b'another picture')
        assert 'has changed since it was shown' in self._garden('site', 'publish', code, ok=False) and not os.path.exists(top)
        return said

    @keyword
    def only_what_was_chosen_is_there(self, folder):
        """One ticket is published without one of its pictures. Neither that, nor another ticket, nor anything private is in any file."""
        said, code = self.draft(folder, '--ticket', 'card', '--leave-out', 'picture-2')
        assert 'left out: picture-2' in said and 'picture-2.png' not in said, said
        self._garden('site', 'publish', code)
        top, files = self._folder(folder), every_file(self._folder(folder))
        entry = self._id('card')
        assert set(files) == {'.nojekyll', 'index.html', 'site.json', 'style.css', *('entries/%s/%s' % (entry, f) for f in ('index.html', 'entry.json', 'picture-1.png', 'video-1.mp4'))}, files
        secret = open(os.path.join(self.work, 'secret.png'), 'rb').read()
        for f in files:
            data = open(os.path.join(top, f), 'rb').read()
            assert data != secret, f
            for p in PRIVATE + ['See what is on the shelf', 'somebody-private', self.work]:
                assert p.encode() not in data, '%s is in %s' % (p, f)
        return said

    @keyword
    def another_folder_is_left_alone(self):
        """A folder with somebody's own things isn't made a site."""
        at = self._folder('mine')
        os.makedirs(at)
        with open(os.path.join(at, 'index.html'), 'w') as f:
            f.write('my own page')
        assert "isn't a site of Garden's" in self._garden('site', 'draft', at, '--ticket', 'card', ok=False)
        assert every_file(at) == ['index.html'] and open(os.path.join(at, 'index.html')).read() == 'my own page'

    # Correcting and taking down.

    @keyword
    def a_correction_keeps_its_place(self, folder, address):
        """Another text and one picture less: same address, same place, and the picture is gone from the site."""
        entry = self._id('card')
        here = os.path.join(self._folder(folder), 'entries', entry)
        was = json.load(open(os.path.join(here, 'entry.json')))
        said, code = self.draft(folder, '--ticket', 'card', '--title', 'Paying by card', '--leave-out', 'picture-2')
        assert 'This corrects the entry of' in said and 'These go from the site: picture-2.png' in said, said
        assert os.path.exists(os.path.join(here, 'picture-2.png'))
        self._garden('site', 'publish', code)
        now = json.load(open(os.path.join(here, 'entry.json')))
        assert now['posted'] == was['posted'] and now['corrected'] > was['posted'] and now['title'] == 'Paying by card' and now['about'] == was['about'], now
        assert not os.path.exists(os.path.join(here, 'picture-2.png')) and os.path.exists(os.path.join(here, 'picture-1.png'))
        page = self._page(folder, entry)
        assert 'Corrected on' in page and 'picture-2' not in page
        # Corrected once more, what was left out doesn't come back unnoticed.
        assert 'left out picture-2 when it was published' in self._garden('site', 'draft', self._folder(folder), '--ticket', 'card', ok=False)
        try:
            self._get('%s/entries/%s/picture-2.png' % (address, entry))
        except urllib.error.HTTPError as e:
            assert e.code == 404
        else:
            raise AssertionError('the picture can still be fetched')
        return said

    @keyword
    def an_entry_is_taken_down(self, folder, address):
        entry, top = self._id('card'), self._folder(folder)
        others = {f: open(os.path.join(top, f), 'rb').read() for f in every_file(top) if f.startswith('entries/') and entry not in f}
        said = self._garden('site', 'remove', top, entry)
        assert not [f for f in every_file(top) if entry in f] and not os.path.exists(os.path.join(top, 'entries', entry)), every_file(top)
        assert {f: open(os.path.join(top, f), 'rb').read() for f in others} == others
        for tail in ('index.html', 'picture-1.png', 'video-1.mp4'):
            try:
                self._get('%s/entries/%s/%s' % (address, entry, tail))
            except urllib.error.HTTPError as e:
                assert e.code == 404
            else:
                raise AssertionError(tail + ' can still be fetched')
        assert 'there is no such entry' in self._garden('site', 'remove', top, entry, ok=False)
        # The ticket and its results are still in Garden.
        assert '“A card payment goes through” in shop.robot: passed' in self._garden('show', 'shop/sell/pay')
        return said

    @keyword
    def what_somebody_put_there_stays(self, folder):
        """A file of somebody's own, beside an entry, outlives it, and Garden names it."""
        top, entry = self._folder(folder), self._id('shelf')
        mine = os.path.join(top, 'entries', entry, 'mine.txt')
        with open(mine, 'w') as f:
            f.write('mine')
        assert 'mine.txt' in self._garden('site', 'remove', top, entry) and open(mine).read() == 'mine'

    @keyword
    def what_stops_halfway_can_be_done_again(self, folder):
        """A file that can't be deleted stops a correction before anything of it shows, and the same again finishes it. So does
        taking an entry down that somebody had begun to delete by hand."""
        top, entry = self._folder(folder), self._id('card')
        self.publish(folder, '--ticket', 'card')
        here = os.path.join(top, 'entries', entry)
        was = {f: open(os.path.join(top, f), 'rb').read() for f in every_file(top)}
        _, code = self.draft(folder, '--ticket', 'card', '--leave-out', 'picture-2', '--about', 'Corrected.')
        secret = os.path.join(here, 'picture-2.png')
        subprocess.run(['chflags', 'uchg', secret], check=True)
        try:
            said = self._garden('site', 'publish', code, ok=False)
        finally:
            subprocess.run(['chflags', 'nouchg', secret], check=True)
        assert "picture-2.png: can't be taken away" in said, said
        assert {f: open(os.path.join(top, f), 'rb').read() for f in every_file(top)} == was, every_file(top)
        self._garden('site', 'publish', code)
        assert not os.path.exists(secret) and 'Corrected.' in self._page(folder, entry) and not [f for f in every_file(top) if f.endswith('.new')]
        os.remove(os.path.join(here, 'index.html')), os.remove(os.path.join(here, 'picture-1.png'))
        self._garden('site', 'remove', top, entry)
        assert not os.path.exists(here) and entry not in open(os.path.join(top, 'index.html')).read()

    @keyword
    def a_video_that_is_missing_can_be_left_out(self, folder):
        """Its file is gone from this Mac, and no server has it. The draft says which it is, and does without it."""
        kept = os.path.join(self.work, 'data', 'files')
        film = next(f for f in os.listdir(kept) if f.endswith('.mov'))
        os.rename(os.path.join(kept, film), os.path.join(self.work, film))
        try:
            said = self._garden('site', 'draft', self._folder(folder), '--ticket', 'card', ok=False)
            assert "video-1: isn't on this machine" in said and '--leave-out video-1' in said, said
            self.draft(folder, '--ticket', 'card', '--leave-out', 'video-1.mp4')
        finally:
            os.rename(os.path.join(self.work, film), os.path.join(kept, film))

    @keyword
    def two_versions_never_share_an_address(self, folder):
        said = self._garden('site', 'draft', self._folder(folder), '--release', '1.2-0', '--app', 'shop', ok=False)
        assert 'would have the address of 1.2.0' in said, said
        notes = os.path.join(self.work, 'better.md')
        with open(notes, 'w') as f:
            f.write('“Übersicht”: a better text.\n')
        # A file can correct a ticket's text as well, and the database may be named without its folder.
        self.env, had = dict(self.env, GARDEN_DB=os.path.relpath(self.env['GARDEN_DB'], self.shop)), self.env
        try:
            self.publish(folder, '--ticket', 'card', '--notes', notes)
        finally:
            self.env = had
        page = self._page(folder, self._id('card'))
        assert '<p>“Übersicht”: a better text.</p>' in page and 'contactless' not in page, page

    @keyword
    def drafts_go_when_somebody_signs_out(self, folder):
        """They hold a team's pictures and texts. In a copy of the data, as the other tests need it; the site itself stays."""
        data, copy = os.path.join(self.work, 'data'), os.path.join(self.work, 'signed-out')
        shutil.copytree(data, copy)
        self.env, had = dict(self.env, GARDEN_DB=os.path.join(copy, 'garden.db')), self.env
        try:
            self.draft(folder, '--ticket', 'shelf')
            drafts = os.path.join(copy, 'garden.db.site-drafts')
            assert [f for f in every_file(drafts) if f.endswith('.png')], every_file(drafts)
            self._garden('logout', '--anyway')
            assert every_file(drafts) == [], every_file(drafts)
        finally:
            self.env = had
        assert os.path.exists(os.path.join(self._folder(folder), 'index.html'))
