"""Chrome without a window, as somebody uses it: it goes to a page, presses what is there, types, and shows what it sees. It
speaks Chrome's own protocol over one WebSocket, so nothing has to be installed besides Chrome."""
import base64, json, os, shutil, socket, struct, subprocess, tempfile, time, urllib.parse, urllib.request

import servers


class Chrome:
    def __init__(self, width=1280, height=900, dark=False):
        self.folder = tempfile.mkdtemp(prefix='garden-chrome-')
        chrome = next(c for c in servers.CHROMES if os.path.exists(c) or shutil.which(c))
        self.p = subprocess.Popen([chrome, '--headless', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--remote-debugging-port=0', '--user-data-dir=' + self.folder, 'about:blank'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port = servers.until('Chrome', lambda: open(os.path.join(self.folder, 'DevToolsActivePort')).read().split()[0])
        tab = servers.until('a tab', lambda: next(t for t in json.load(urllib.request.urlopen('http://127.0.0.1:%s/json' % port)) if t['type'] == 'page'))
        at = urllib.parse.urlsplit(tab['webSocketDebuggerUrl'])
        self.s = socket.create_connection((at.hostname, at.port), 30)
        self.s.sendall(('GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n' % (at.path, at.netloc, base64.b64encode(os.urandom(16)).decode())).encode())
        self.r = self.s.makefile('rb')
        while self.r.readline() not in (b'\r\n', b''):
            pass
        self.asked = 0
        self.ask('Page.enable')
        self.like(width, height, dark)

    def _send(self, kind, data):
        mask, n = os.urandom(4), len(data)
        size = bytes([128 | n]) if n < 126 else b'\xfe' + struct.pack('>H', n) if n < 65536 else b'\xff' + struct.pack('>Q', n)
        self.s.sendall(bytes([128 | kind]) + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _message(self):
        whole = b''
        while True:
            a, b = self.r.read(2)
            n = b & 127
            n = struct.unpack('>H', self.r.read(2))[0] if n == 126 else struct.unpack('>Q', self.r.read(8))[0] if n == 127 else n
            data = self.r.read(n)
            if a & 15 == 9:
                self._send(10, data)
            elif a & 15 in (0, 1):
                whole += data
                if a & 128:
                    return json.loads(whole)

    def ask(self, method, **params):
        self.asked += 1
        self._send(1, json.dumps({'id': self.asked, 'method': method, 'params': params}).encode())
        while True:
            m = self._message()
            if m.get('id') == self.asked:
                assert 'error' not in m, '%s: %s' % (method, m.get('error'))
                return m['result']

    def like(self, width, height=900, dark=False):
        """As wide as this, and with the system in light or dark."""
        self.width = width
        self.ask('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=2, mobile=width < 600)
        self.ask('Emulation.setEmulatedMedia', features=[{'name': 'prefers-color-scheme', 'value': 'dark' if dark else 'light'}])

    def js(self, code):
        r = self.ask('Runtime.evaluate', expression=code, awaitPromise=True, returnByValue=True)
        assert 'exceptionDetails' not in r, r['exceptionDetails']
        return r['result'].get('value')

    def ready(self, within=30):
        """Once the page is there, with its pictures."""
        end = time.time() + within
        while time.time() < end:
            try:
                if self.js('document.readyState === "complete" && !window.leaving'):
                    self.js('Promise.all([...document.images].map(i => { i.loading = "eager"; return i.decode().catch(() => {}) })).then(() => 1)')
                    return self
            except AssertionError:
                pass  # the page went while it was asked
            time.sleep(0.1)
        raise AssertionError('the page never came: ' + self.where())

    def go(self, address):
        self.ask('Page.navigate', url=address)
        return self.ready()

    def where(self):
        return self.js('location.href')

    def words(self):
        return self.js('document.body.innerText')

    def press(self, what):
        """A click on what a selector finds, or on the link or button with these words."""
        find = 'document.querySelector(%s)' % json.dumps(what) if what[0] in '#.[' else '[...document.querySelectorAll("a, button, input[type=submit]")].find(e => (e.innerText || e.value || "").trim() === %s)' % json.dumps(what)
        spot = self.js('(() => { const e = %s; if (!e) return null; e.scrollIntoView({block: "center"}); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2] })()' % find)
        assert spot, '%r is not on the page: %s' % (what, self.words())
        self.js('window.leaving = true')
        for kind in ('mousePressed', 'mouseReleased'):
            self.ask('Input.dispatchMouseEvent', type=kind, x=spot[0], y=spot[1], button='left', clickCount=1)

    def press_and_wait(self, what):
        self.press(what)
        return self.ready()

    def type(self, selector, text):
        self.js('document.querySelector(%s).focus()' % json.dumps(selector))
        self.ask('Input.insertText', text=text)

    def shot(self, path, whole=True):
        tall = min(6000, self.js('document.documentElement.scrollHeight')) if whole else 900
        clip = {'x': 0, 'y': 0, 'width': self.width, 'height': tall, 'scale': 1}
        with open(path, 'wb') as f:
            f.write(base64.b64decode(self.ask('Page.captureScreenshot', format='png', captureBeyondViewport=whole, clip=clip)['data']))

    def close(self):
        self.s.close()
        self.p.kill()
        self.p.wait()
        shutil.rmtree(self.folder, ignore_errors=True)
