#!/usr/bin/env python3
"""That tools/test.py runs every test once, takes nothing that is missing for passed, and that what its groups use at the
same time is their own. usage: lanes.py plan | missing | ports | iphone APP OUT_DIR"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
TOOL = [sys.executable, os.path.join(ROOT, 'tools', 'test.py')]


def say(*args, code=0):
    r = subprocess.run([*map(str, args)], capture_output=True, text=True, cwd=ROOT)
    if code is not None and r.returncode != code:
        sys.exit(f'FAILED: {" ".join(map(str, args))[-200:]} ended with {r.returncode}: {(r.stdout + r.stderr)[-800:]}')
    return r.stdout


def expect(what, ok):
    if not ok:
        sys.exit('FAILED: ' + what)
    print('ok: ' + what)


def plan():
    """Robot itself says which tests there are."""
    ran = [l.strip() for more in ([], ['--speed']) for l in say(*TOOL, '--plan', *more).splitlines() if l.startswith('    ')]
    with tempfile.TemporaryDirectory() as d:
        say('robot', '--dryrun', '--output', f'{d}/o.xml', '--log', 'NONE', '--report', 'NONE', os.path.join(ROOT, '.garden/tests'), code=None)
        there = re.findall(r'<test [^>]*?name="([^"]*)"', open(f'{d}/o.xml').read())
    import html
    there = [html.unescape(n) for n in there]
    expect(f'all {len(there)} tests are run, each once: {len(ran)} in the full run and the speed run', len(there) > 100 and sorted(ran) == sorted(there))
    before = open(os.path.join(HERE, 'tests-2026-12-30.txt')).read().splitlines()
    gone = [t for t in before if t not in ran]
    expect(f'the {len(before)} tests of 2026-12-30 are among them' + ''.join('\n  gone: ' + g for g in gone), len(before) == 113 and not gone)


def missing():
    test = lambda n, s: f'<test name="{n}"><status status="{s}"/></test>'
    whole = lambda *t: '<robot><suite>' + ''.join(t) + '</suite></robot>'

    def ends(said, code, **groups):
        with tempfile.TemporaryDirectory() as d:
            json.dump([['one', 'a', ['It pays', 'It sells']], ['two', 'b', ['It ships']]], open(f'{d}/plan.json', 'w'))
            for name, text in groups.items():
                os.mkdir(f'{d}/{name}')
                open(f'{d}/{name}/output.xml', 'w').write(text)
            out = say(*TOOL, '--verdict', d, code=code)
            expect(said + ': ' + out.strip().replace('\n', '\n    '), True)
            return out
    good, last = whole(test('It pays', 'PASS'), test('It sells', 'PASS')), whole(test('It ships', 'PASS'))
    assert '3 passed, 0 failed' in ends('all of it ran', 0, one=good, two=last)
    assert '2 passed, 1 failed' in ends('a group is missing', 1, one=good)
    assert '1 passed, 2 failed' in ends('a group was stopped while it wrote', 1, one=good[:60], two=last)
    assert '2 passed, 1 failed' in ends('a group ended before its last test', 1, one=whole(test('It pays', 'PASS')), two=last)
    assert '2 passed, 1 failed' in ends('a test failed', 1, one=whole(test('It pays', 'PASS'), test('It sells', 'FAIL')), two=last)
    assert '1 failed' in ends('a test ran twice', 1, one=good, two=whole(test('It ships', 'PASS'), test('It ships', 'PASS')))


def left():
    """With what start_run leaves for a ticket, --plan says what would run, be built and be started."""
    with tempfile.TemporaryDirectory() as d:
        for said, names, tests, built, count in (
                ('a test of the code', ['No Swift, Objective-C or C is involved'], 1, 'mac', 0),
                ('one on an iPhone', ['On an iPhone, files come from Photos or from Files'], 1, 'mac', 1),
                ('one with a Linux machine', ['Agents on Linux and a Mac attach pictures to a ticket, which only their team can see'], 1, 'mac and linux', 0)):
            open(f'{d}/tests.txt', 'w').write(''.join(f'--test {n}\n' for n in names))
            out = say(*TOOL, '--plan', '--out', d)
            ran = [l.strip() for l in out.splitlines() if l.startswith('    ')]
            expect(f'{said}: runs {ran}, builds for {built}, starts {count} iPhones', sorted(ran) == sorted(names) and f'builds for: {built}\n' in out and f'iPhones: {count}\n' in out)
        all_ = say(*TOOL, '--plan', '--out', d, '--all')
        expect('and with --all, all of them', len([l for l in all_.splitlines() if l.startswith('    ')]) > 90 and 'builds for: mac and linux\n' in all_ and 'iPhones: 4\n' in all_)


def pictures():
    tool = [sys.executable, os.path.join(ROOT, 'tools', 'pictures.py'), '--draft', '1']
    with tempfile.TemporaryDirectory() as d:
        def group(name, status, *pics):
            os.makedirs(f'{d}/{name}/shots')
            for p in pics:
                open(f'{d}/{name}/shots/{p}', 'w').close()
            shown = ''.join(f'<msg html="true">&lt;img src="shots/{p}"&gt;</msg>' for p in pics)
            open(f'{d}/{name}/output.xml', 'w').write(f'<robot><suite><test name="It {name}"><kw>{shown}</kw><status status="{status}"/></test></suite></robot>')
        group('empty', 'PASS')
        say(*tool, d, code=1)
        expect('a run without a picture is refused', True)
        group('pays', 'PASS', 'till.png', 'phone.png'), group('ships', 'PASS', 'till.png'), group('waits', 'SKIP')
        out = say(*tool, d)
        print(out)
        expect('each test has a part, in order, with its own pictures', re.findall(r'^## .*|src="[^"]*"', out, re.M) == ['## It empty', '## It pays', 'src="1-till.png"', 'src="2-phone.png"', '## It ships', 'src="3-till.png"'])
        group('zfails', 'FAIL', 'till.png')
        say(*tool, d, code=1)
        expect('a run with a failure is refused', True)


def ports():
    """Many ask at once, and each keeps what it got while it lives."""
    asking = [subprocess.Popen(['sh', '-c', f'python3 "{HERE}/ports.py" $$; read x'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) for _ in range(24)]
    got = [int(p.stdout.readline()) for p in asking]
    expect(f'24 that ask at the same time get 24 different ports, eight apart: {min(got)} to {max(got)}', len(set(got)) == 24 and all(p % 8 == 0 for p in got))
    for p in asking:
        p.communicate('\n')
    again = int(say('sh', '-c', f'python3 "{HERE}/ports.py" $$'))
    expect(f'and when they have ended, their ports are lent again: {again}', again in got)
    own = r'port=\$\(\(\s*\d+ \+ \$\$'
    expect('no test makes up a port of its own', not [f for f in os.listdir(HERE) if f.endswith('.sh') and re.search(own, open(os.path.join(HERE, f)).read())])
    # A simulator can't be told to forget an authority again, so an iPhone that is lent must never get one.
    expect('no test makes an iPhone trust an authority', not [f for f in os.listdir(HERE) if f != 'lanes.py' and os.path.isfile(os.path.join(HERE, f)) and b'add-root-cert' in open(os.path.join(HERE, f), 'rb').read()])
    names = {f: re.findall(r'(?:HUB|M)="(garden-[^"]*)"', open(os.path.join(HERE, f)).read()) for f in ('hub.sh', 'login.sh', 'marrow.sh')}
    expect(f'containers are named after the process that made them: {names}', all(n and all('$$' in x for x in n) for n in names.values()))
    expect('and each of them works in a folder of its own', all('mktemp -d' in open(os.path.join(HERE, f)).read() for f in ('hub.sh', 'login.sh', 'marrow.sh', 'devices.sh', 'secure.sh')))


def iphone(app, out):
    """Leaves on a lent iPhone all that a test could, gives it back, and borrows it again."""
    ident = 'com.joebad.garden'
    os.environ.pop('GARDEN_PHONES', None)  # one of its own, also when a whole run lends some
    sim = lambda *a, code=0: say('xcrun', 'simctl', *a, code=code).strip()
    lender = ['sh', os.path.join(HERE, 'iphone.sh')]
    with tempfile.TemporaryDirectory() as pool:
        os.mkdir(f'{pool}/free'), os.mkdir(f'{pool}/lent')
        phone = say(*lender, 'GardenLent').strip()
        try:
            open(f'{pool}/free/{phone}', 'w').close()
            os.environ['GARDEN_PHONES'] = pool
            expect('an iPhone is lent', say(*lender, 'x').strip() == phone)
            seen = lambda: {
                'apps': ident in sim('listapps', phone),
                'data': any(ident in open(os.path.join(at, f), 'rb').read().decode('latin1') for at, _, fs in os.walk(os.path.expanduser(f'~/Library/Developer/CoreSimulator/Devices/{phone}/data/Containers/Data/Application')) for f in fs if f == '.com.apple.mobile_container_manager.metadata.plist'),
                'text size': sim('ui', phone, 'content_size'), 'appearance': sim('ui', phone, 'appearance'),
                'motion': sim('spawn', phone, 'defaults', 'read', 'com.apple.Accessibility', 'ReduceMotionEnabled', code=None) or '0',
                'links': 'garden' in sim('spawn', phone, 'defaults', 'read', 'com.apple.launchservices.schemeapproval', code=None),
                'copied': sim('pbpaste', phone),
                'permission': permitted(phone, ident), 'keychain': secrets(phone)}
            new = seen()
            sim('install', phone, app)
            sim('launch', phone, ident)
            time.sleep(3)
            sim('privacy', phone, 'grant', 'photos', ident)
            sim('ui', phone, 'content_size', 'extra-extra-large'), sim('ui', phone, 'appearance', 'dark')
            sim('spawn', phone, 'defaults', 'write', 'com.apple.Accessibility', 'ReduceMotionEnabled', '-bool', 'true')
            sim('spawn', phone, 'defaults', 'write', 'com.apple.launchservices.schemeapproval', 'x-->garden', '-string', ident)
            sim('keychain', phone, 'add-cert', certificate(pool))
            subprocess.run(['xcrun', 'simctl', 'pbcopy', phone], input='a secret', text=True, check=True)
            used = seen()
            sim('io', phone, 'screenshot', os.path.join(out, 'iphone-lent-used.png'))
            for k in new:
                expect(f'a test leaves its {k}: {new[k]!r} became {used[k]!r}', used[k] != new[k])
            say(*lender, 'done', phone)
            expect('it is given back, and lent again', say(*lender, 'x').strip() == phone)
            after = seen()
            time.sleep(2)
            sim('io', phone, 'screenshot', os.path.join(out, 'iphone-lent-again.png'))
            for k in new:
                expect(f'the next finds its {k} as new: {after[k]!r}', after[k] == new[k])
        finally:
            subprocess.run(['xcrun', 'simctl', 'delete', phone])


def permitted(phone, ident):
    import sqlite3
    db = os.path.expanduser(f'~/Library/Developer/CoreSimulator/Devices/{phone}/data/Library/TCC/TCC.db')
    if not os.path.exists(db):
        return 0
    with sqlite3.connect(f'file:{db}?mode=ro', uri=True) as d:
        return d.execute('select count(*) from access where client = ?', (ident,)).fetchone()[0]


def secrets(phone):
    """How many certificates are in its keychain."""
    import sqlite3
    db = os.path.expanduser(f'~/Library/Developer/CoreSimulator/Devices/{phone}/data/Library/Keychains/keychain-2-debug.db')
    if not os.path.exists(db):
        return 0
    with sqlite3.connect(f'file:{db}?mode=ro', uri=True) as d:
        return d.execute('select count(*) from cert').fetchone()[0]


def certificate(folder):
    say('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=Garden test', '-keyout', f'{folder}/k', '-out', f'{folder}/c.pem')
    return f'{folder}/c.pem'


if __name__ == '__main__':
    {'plan': plan, 'missing': missing, 'left': left, 'pictures': pictures, 'ports': ports, 'iphone': iphone}[sys.argv[1]](*sys.argv[2:])
