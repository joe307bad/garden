#!/usr/bin/env python3
"""Draws the picture that a shared link shows, one for every page of a built site, 2400 by 1260.
Each page says in its own head what it is called, what it is about and where its picture goes, so a new page
needs nothing more. Google Chrome or Chromium draws them; `CHROME` says where it is if it isn't in the usual place.

    python3 site/og.py target/site-dist

A picture is kept in target/og under a hash of what is on it, and drawn again only when that changes."""
import concurrent.futures, hashlib, html, html.parser, os, re, shutil, signal, struct, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEPT, SCALE, WIDTH, HEIGHT = os.path.join(ROOT, 'target', 'og'), 2, 1200, 630
CHROMES = ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', 'google-chrome', 'chromium', 'chromium-browser')
CARD = """<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;padding:70px 84px 64px;background:#0e120f;color:#e9efea;font:30px/1.45 system-ui,-apple-system,"Noto Sans",sans-serif;display:flex;flex-direction:column}
header,footer{display:flex;align-items:center;gap:18px;color:#a5b1a8;font-size:25px}
header{font-family:Baskerville,"Hoefler Text",Garamond,"Liberation Serif",serif;font-size:40px;color:#e9efea}
svg{width:50px;fill:#6cc892}
main{flex:1;display:flex;flex-direction:column;justify-content:center;gap:26px}
h1{font:400 %(size)dpx/1.08 Baskerville,"Hoefler Text",Garamond,"Liberation Serif",serif;letter-spacing:-.01em;text-wrap:balance}
p{max-width:960px;color:#a5b1a8;text-wrap:pretty;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
footer{justify-content:space-between}b{font-weight:500;color:#6cc892}
</style><header><svg viewBox="0 0 32 32"><path d="%(leaf)s"/></svg>Garden</header>
<main><h1>%(title)s</h1><p>%(about)s</p></main><footer><b>%(section)s</b><span>%(host)s</span></footer>"""


class Head(html.parser.HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.meta = {}
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta' and (a.get('property') or a.get('name')):
            self.meta.setdefault(a.get('property') or a['name'], a.get('content') or '')


def size_of(path):
    """A PNG's width and height, or nothing if it isn't a whole one."""
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except FileNotFoundError:
        return None
    return struct.unpack('>II', data[16:24]) if data[:8] == b'\x89PNG\r\n\x1a\n' and data[-8:-4] == b'IEND' else None


def card(page, meta, leaf):
    title, _, section = meta['og:title'].partition(' · ')
    title = title[len('Garden: '):] if title.startswith('Garden: ') else title
    section = 'Docs' if section == 'Garden docs' else 'Blog' if page.startswith('blog/') else ''
    size = 104 if len(title) < 26 else 88 if len(title) < 46 else 70
    host = re.match(r'https?://([^/]+)', meta['og:image']).group(1)
    return CARD % {'size': size, 'leaf': leaf, 'title': html.escape(title), 'about': html.escape(meta['og:description']), 'section': section, 'host': host}


def draw(chrome, text, to):
    work = tempfile.mkdtemp(prefix='garden-og-')
    try:
        source, made = os.path.join(work, 'card.html'), os.path.join(work, 'card.png')
        with open(source, 'w', encoding='utf-8') as f:
            f.write(text)
        command = [chrome, '--headless=new', '--user-data-dir=' + os.path.join(work, 'chrome'), '--no-first-run', '--disable-gpu', '--hide-scrollbars',
                   '--force-device-scale-factor=%d' % SCALE, '--window-size=%d,%d' % (WIDTH, HEIGHT), '--screenshot=' + made, 'file://' + source]
        # Chrome can hang before it draws or after: take the picture once it is whole, and try again if there is none.
        for _ in range(3):
            chrome_runs = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            until = time.monotonic() + 20
            while size_of(made) is None and chrome_runs.poll() is None and time.monotonic() < until:
                time.sleep(.05)
            try:
                os.killpg(chrome_runs.pid, signal.SIGKILL)  # with its helpers
            except (ProcessLookupError, PermissionError):
                pass  # they have ended
            chrome_runs.wait()
            if size_of(made) == (WIDTH * SCALE, HEIGHT * SCALE):
                break
        else:
            raise SystemExit('og: Chrome drew no whole picture for ' + to)
        part = '%s.%d.part' % (to, os.getpid())  # the dev server may be drawing it too
        shutil.copyfile(made, part)
        os.replace(part, to)
    finally:
        # Chrome may still be writing there.
        shutil.rmtree(work, ignore_errors=True)


def main(out):
    with open(os.path.join(ROOT, 'site/public/favicon.svg')) as f:
        leaf = re.search(r' d="([^"]*)"', f.read()).group(1)
    wanted = {}
    for folder, _, names in os.walk(out):
        for n in names:
            if not n.endswith('.html'):
                continue
            path = os.path.join(folder, n)
            page = os.path.relpath(path, out)
            if page == os.path.join('posts', 'frame.html'):
                continue  # filled for whoever is signed in, and never shared as a link
            with open(path, encoding='utf-8') as f:
                meta = Head(f.read()).meta
            lacks = [m for m in ('og:title', 'og:description', 'og:image') if not meta.get(m)]
            if lacks:
                raise SystemExit('og: %s has no %s' % (page, ', '.join(lacks)))
            to = re.sub(r'^https?://[^/]+/', '', meta['og:image'])
            if to in wanted:
                raise SystemExit('og: two pages share the picture ' + to)
            text = card(page, meta, leaf)
            wanted[to] = (text, os.path.join(KEPT, hashlib.sha256(text.encode()).hexdigest()[:24] + '.png'))
    os.makedirs(KEPT, exist_ok=True)
    new = [(text, kept) for text, kept in wanted.values() if size_of(kept) != (WIDTH * SCALE, HEIGHT * SCALE)]
    if new:
        chrome = os.environ.get('CHROME') or next(filter(None, map(shutil.which, CHROMES)), None)
        if not chrome:
            raise SystemExit('og: the pictures for shared links need Google Chrome or Chromium; set CHROME to where it is')
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda x: draw(chrome, *x), new))
    for to, (_, kept) in wanted.items():
        os.makedirs(os.path.dirname(os.path.join(out, to)), exist_ok=True)
        shutil.copyfile(kept, os.path.join(out, to))
    current = {os.path.basename(kept) for _, kept in wanted.values()}
    for n in os.listdir(KEPT):
        if n.endswith('.png') and n not in current:
            os.remove(os.path.join(KEPT, n))
    print('%d pictures for shared links, %d of them drawn now' % (len(wanted), len(new)))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) == 2 else sys.exit(__doc__))
