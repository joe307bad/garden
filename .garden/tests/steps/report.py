"""Checks the report on what an agent has to remember: every step says all there is to say, the code it names is there
at the commit it was read at, and the scene that tries it exists. Prints the steps, for the test's log."""
import os, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.normpath(os.path.join(here, '..', '..', '..'))
text = open(os.path.join(root, '.garden/plans/asq74-agent-memory-audit.md'), encoding='utf-8').read()
at = re.search(r'investigation at `([0-9a-f]{40})`', text).group(1)
parts = ['Garden now', 'Left out', 'Can people tell?', 'Code', 'Tried', 'Instead']
# What the ticket asks for by name, and the step that is about it.
asked = {'queue': 'turn back', 'turning dots': 'which step', 'handing in': 'Hand in the results', 'gates': 'gates again',
         'GitHub': 'pull request', 'screenshots': 'screenshots', 'merged': 'as merged', 'plan files': 'plan as a file', 'updates': 'Reconnect'}
bad, files, titles = [], {}, []

# A checkout without the history, as tools/test.py and GitHub make them, gets that one commit.
git = lambda *a: subprocess.run(['git', *a], cwd=root, capture_output=True, text=True)
if git('cat-file', '-e', at + '^{commit}').returncode != 0:
    r = git('fetch', '-q', '--depth', '1', 'origin', at)
    if r.returncode != 0: sys.exit('FAILED: the commit %s that the report was read at isn\'t here: %s' % (at, r.stderr.strip()))

def source(name):
    if name not in files:
        r = git('show', at + ':' + name)
        files[name] = r.stdout if r.returncode == 0 else ''
    return files[name]

steps = re.split(r'^#### ', text, flags=re.M)[1:]
for n, step in enumerate(steps, 1):
    title = step.split('\n')[0]
    titles.append(title)
    if not title.startswith('%d. ' % n): bad.append('%s: is number %d' % (title, n))
    said = dict(re.findall(r'^- \*\*(.+?):?\*\* (.+)$', step, flags=re.M))
    for p in parts:
        if not said.get(p): bad.append('%s: doesn\'t say "%s"' % (title, p))
    for name, words in re.findall(r'`([\w./-]+): (.+?)`(?=, `|$)', said.get('Code', '')) or [('', '')]:
        if not name or words not in source(name): bad.append('%s: %s has no "%s" at %s' % (title, name, words, at))
    scenes = re.findall(r'(skipped|check)\.sh ([\w-]+)', said.get('Tried', ''))
    for script, scene in scenes:
        if not re.search(r'^  %s\)' % re.escape(scene), open(os.path.join(here, script + '.sh')).read(), flags=re.M): bad.append('%s: %s.sh has no %s' % (title, script, scene))
    if not scenes and not re.search('not tried|Tried in Garden', said.get('Tried', '')): bad.append('%s: doesn\'t say why it wasn\'t tried' % title)
    if not re.search(r'\*\*(Enforce|Garden does it|Remind|Leave it|It stays)', said.get('Instead', '')): bad.append('%s: recommends nothing' % title)
for what, words in asked.items():
    if not any(words in t for t in titles): bad.append('nothing is said of ' + what)
# Every scene that was written for it is in the report.
for scene in re.findall(r'^  ([a-z-]+)\)', open(os.path.join(here, 'skipped.sh')).read(), flags=re.M):
    if 'skipped.sh ' + scene not in text: bad.append('the report doesn\'t name skipped.sh ' + scene)
print('\n'.join(titles))
if bad: sys.exit('\n'.join(['FAILED:'] + bad))
print('report: ok')
