#!/usr/bin/env python3
"""Runs all of Garden's Robot tests side by side, in minutes, without those that measure how quick it is: they
need a quiet computer, and are run one by one with `--speed`. Each group of tests has a copy of the checkout and
what was built to itself, so none is in another's way.

usage, from the checkout that is tested, in a turn that Garden gave (start_run):
  GARDEN_TURN=... GARDEN_DB=... GARDEN_BIN=... python3 tools/test.py --listener FILE:5 --out FOLDER [--at-once 8] [--speed]
                                                                    [--only WORD]
Each group leaves a FOLDER/GROUP/output.xml for add_evidence. At the end each test that was to run is looked for in
them: one that isn't there failed, whatever became of its group. It ends with 0 only if none failed.

  python3 tools/test.py --plan [--speed]     says which group runs which test
  python3 tools/test.py --verdict FOLDER     says again how a run ended
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile, threading, time
import xml.etree.ElementTree as xml
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True, check=True).stdout.strip())
TESTS = '.garden/tests'
BUILT = ['bin', 'linux', 'phone', 'open', 'Garden.app', 'plasma', 'garden-mac', 'icon', 'icon.png', 'release.txt', 'click.dylib', 'stack.dylib']
# What measures time to the tenth of a second.
QUICK = r'tenth of a second|opens before its pictures|as quick|within half a second|as soon as they show'
# What must happen within some seconds: run last, three at once, when nothing else keeps the computer busy.
SOON = r'within (10|ten) seconds|An outline turns'
# Groups of about two minutes, by a part of the tests' names; what no group names is in the last one of its file.
# They begin in this order, so that few start a sign-in server, a clean machine or an iPhone at the same time.
GROUPS = [
    ('server', 'One script on|Running the script again'),
    ('apps', 'on an iPhone, Back'),
    ('team', 'A ticket marked as merged'),
    ('server', 'cloud machine|private network|clean Linux|HTTPS'),
    ('agents', ''),
    ('organizations', 'The Teams page|Only owners'),
    ('server', 'The apps connect'),
    ('editor', 'page says first|Lists go on|Every tool|as EasyMDE does'),
    ('apps', 'on a Mac, '),
    ('server', "The site's instructions"),
    ('speed', 'on an? iPhone'),
    ('apps', 'iPhone'),
    ('team', "An agent's step shows"),
    ('apps', ''),
    ('server', ''),
    ('organizations', 'A first sign-in|A device changes'),
    ('editor', ''),
    ('speed', ''),
    ('organizations', ''),
    ('team', ''),
    ('systems', ''),
    ('code', ''),
]

# The groups that start an iPhone, and those that start a machine in Docker: only so many of either at once, as each
# keeps several processors busy while it starts.
IPHONES = 4
PHONES, MACHINES = threading.Semaphore(IPHONES), threading.Semaphore(2)
NEEDS = [(PHONES, r'^(apps|editor|team)|^speed .*iPhone|apps connect|agent does|Teams page|iPhone app reaches'),
         (MACHINES, r'^server .*(One script|site\'s|clean|cloud machine|private network)')]


def names(file):
    """The tests of a file, in order."""
    text = re.search(r'^\*\*\* Test Cases \*\*\*\n(.*?)(?=^\*\*\* |\Z)', open(file).read(), re.M | re.S)
    return [l.strip() for l in text[1].splitlines() if l and not l[0].isspace() and l[0] != '#'] if text else []


def groups(speed, only):
    left = {os.path.basename(f)[:-6]: names(f) for f in glob.glob(os.path.join(ROOT, TESTS, '*.robot'))}
    left = {f: [n for n in all_ if bool(re.search(QUICK, n)) == speed and only.lower() in n.lower()] for f, all_ in left.items()}
    out = []
    for i, (f, words) in enumerate(GROUPS + [(f, '') for f in left if f not in [g[0] for g in GROUPS]]):
        mine = [n for n in left.get(f, []) if re.search(words, n, re.I)]
        if mine:
            left[f] = [n for n in left[f] if n not in mine]
            for late, some in ((False, [n for n in mine if not re.search(SOON, n)]), (True, [n for n in mine if re.search(SOON, n)])):
                if some:
                    out.append(('%02d-%s%s' % (i, f, '-soon' if late else ''), f, some))
    lost = [n for all_ in left.values() for n in all_]
    assert not lost, 'in no group: %s' % lost
    return out


def verdict(out):
    """How a run ended: what was to run is in plan.json, and only what its group wrote down in full counts. Gives the
    lines to print, and whether all is well."""
    with open(os.path.join(out, 'plan.json')) as f:
        planned = json.load(f)
    passed, skipped, bad = 0, 0, []
    for name, _, tests in planned:
        try:
            found = [(t.get('name'), t.find('status').get('status')) for t in xml.parse(os.path.join(out, name, 'output.xml')).iter('test')]
        except (OSError, xml.ParseError, AttributeError):
            bad += ['%s: %s (its group left no whole result)' % (name, t) for t in tests]
            continue
        for t in tests:
            how = [s for n, s in found if n == t]
            if how == ['PASS']: passed += 1
            elif how == ['SKIP']: skipped += 1
            else: bad.append('%s: %s (%s)' % (name, t, 'it never ran' if not how else 'failed' if len(how) == 1 else 'ran %d times' % len(how)))
    count = sum(len(g[2]) for g in planned)
    return ['%d tests in %d groups: %d passed, %d failed, %d skipped' % (count, len(planned), passed, len(bad), skipped)] + ['  FAILED  ' + b for b in bad], count > 0 and not bad


def copy(at, built):
    """A checkout of its own, as it is here with what isn't committed yet, with `built` of what was built."""
    subprocess.run(['git', 'clone', '-q', '--no-local', '--depth', '1', 'file://' + ROOT, at], check=True)
    said = subprocess.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    for f in filter(None, said.split('\0')):
        here, there = os.path.join(ROOT, f), os.path.join(at, f)
        if not os.path.exists(here):
            if os.path.exists(there): os.remove(there)
        elif not os.path.exists(there) or os.path.getsize(here) != os.path.getsize(there) or open(here, 'rb').read() != open(there, 'rb').read():
            os.makedirs(os.path.dirname(there), exist_ok=True)
            shutil.copy2(here, there)
    os.makedirs(os.path.join(at, 'target'), exist_ok=True)
    for b in built:
        if os.path.exists(os.path.join(ROOT, 'target', b)):
            subprocess.run(['cp', '-cR', os.path.join(ROOT, 'target', b), os.path.join(at, 'target', b)], check=True)


def phones(folder):
    """Starts the iPhones that the tests borrow: see iphone.sh."""
    env = {k: v for k, v in os.environ.items() if k != 'GARDEN_PHONES'}
    for d in ('free', 'lent'):
        os.makedirs(os.path.join(folder, d))
    for _ in range(IPHONES):
        made = subprocess.run(['sh', TESTS + '/steps/iphone.sh', 'GardenShared'], cwd=ROOT, env=env, check=True, capture_output=True, text=True).stdout.strip()
        subprocess.run(['sh', TESTS + '/steps/iphone.sh', 'quiet', made], cwd=ROOT, env=env, check=True)
        open(os.path.join(folder, 'free', made), 'w').close()


def build(out, copies):
    """All that the tests need, once. Two builds in one checkout get in each other's way."""
    os.makedirs(os.path.join(ROOT, 'target/bin'), exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != 'GARDEN_BUILT'}
    linux = os.path.join(copies, 'linux')
    copy(linux, ['musl'])
    jobs = {'mac': (ROOT, 'blood pkg fetch && blood build garden.cli.main -o target/bin/garden && blood build sync.service.main -o target/bin/sync-service && sh %s/steps/apps.sh' % TESTS),
            'linux': (linux, 'sh garden/linux.sh')}
    running = {n: subprocess.Popen(c, shell=True, cwd=at, env=env, stdout=open('%s/build-%s.txt' % (out, n), 'w'), stderr=subprocess.STDOUT) for n, (at, c) in jobs.items()}
    bad = [n for n, p in running.items() if p.wait()]
    for n in bad:
        print(open('%s/build-%s.txt' % (out, n)).read()[-1500:])
    if bad:
        sys.exit('test: not built: ' + ', '.join(bad))
    for d in ('linux', 'musl'):
        shutil.rmtree(os.path.join(ROOT, 'target', d), ignore_errors=True)
        shutil.copytree(os.path.join(linux, 'target', d), os.path.join(ROOT, 'target', d), symlinks=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--listener'), a.add_argument('--out'), a.add_argument('--at-once', type=int, default=8)
    a.add_argument('--speed', action='store_true'), a.add_argument('--only', default='')
    a.add_argument('--plan', action='store_true'), a.add_argument('--verdict')
    a = a.parse_args()
    if a.plan:
        for name, _, tests in groups(a.speed, a.only):
            print(name + ''.join('\n    ' + t for t in tests))
        return
    if a.verdict:
        lines, well = verdict(a.verdict)
        print('\n'.join(lines))
        sys.exit(0 if well else 1)
    if not a.out:
        sys.exit('test: --out says where the results go')
    out, begun = os.path.abspath(a.out), time.time()
    os.makedirs(out, exist_ok=True)
    planned = groups(a.speed, a.only)
    for g in planned:  # a result of an earlier run must not count for this one
        shutil.rmtree(os.path.join(out, g[0]), ignore_errors=True)
    with open(os.path.join(out, 'plan.json'), 'w') as f:
        json.dump(planned, f, indent=1)
    copies = tempfile.mkdtemp(prefix='garden-tests-')
    pool_ = os.path.join(copies, 'phones')
    first = ThreadPoolExecutor(1).submit(phones, pool_)
    build(out, copies)
    first.result()
    os.environ['GARDEN_PHONES'] = pool_
    print('built in %d s' % (time.time() - begun), flush=True)

    def run(group):
        name, file, tests = group
        need = [s for s, words in NEEDS if any(re.search(words, file + ' ' + t) for t in tests)]
        for s in need:
            s.acquire()
        try:
            return in_a_copy(name, file, tests)
        finally:
            for s in need:
                s.release()

    def in_a_copy(name, file, tests):
        at, start = os.path.join(copies, name), time.time()
        copy(at, BUILT)
        env = {**os.environ, 'GARDEN_BUILT': 'yes', 'PATH': os.path.join(at, 'target/bin') + ':' + os.environ['PATH'], **({} if a.speed else {'ANYTIME': '1'})}
        cmd = ['robot', *(['--listener', a.listener] if a.listener else []), '--outputdir', os.path.join(out, name), '-v', 'BUILD:no', '-v', 'APPS_BUILT:True']
        for t in tests:
            cmd += ['--test', re.sub(r'([*?\[\]])', r'[\1]', t)]
        with open(os.path.join(out, name + '.txt'), 'w') as log:
            subprocess.run([*cmd, os.path.join(at, TESTS, file + '.robot')], cwd=at, env=env, stdout=log, stderr=subprocess.STDOUT)
        said = open(os.path.join(out, name + '.txt')).read()
        count = re.findall(r'^\d+ tests?, .*', said, re.M)
        print('%4d s  %-18s %s' % (time.time() - start, name, count[-1] if count else 'NOTHING RAN: ' + said[-300:]), flush=True)
        for l in re.findall(r'^.*\| FAIL \|', said, re.M)[:-1]:
            print('          ' + l, flush=True)

    try:
        with ThreadPoolExecutor(1 if a.speed else a.at_once) as pool:
            list(pool.map(run, [g for g in planned if not g[0].endswith('-soon')]))
        with ThreadPoolExecutor(1 if a.speed else 3) as pool:
            list(pool.map(run, [g for g in planned if g[0].endswith('-soon')]))
    finally:
        for made in glob.glob(pool_ + '/*/*'):
            subprocess.run(['xcrun', 'simctl', 'delete', os.path.basename(made)])
        shutil.rmtree(copies, ignore_errors=True)
    print('all of it took %d s; results: %s/*/output.xml' % (time.time() - begun, out))
    lines, well = verdict(out)
    print('\n'.join(lines))
    sys.exit(0 if well else 1)


if __name__ == '__main__':
    main()
