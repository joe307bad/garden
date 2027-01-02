#!/usr/bin/env python3
"""Shows a run's screenshots in a pull request, for the gate `shots`: a comment with a part for each test and what it
photographed. The pictures go on a branch of their own, pictures-PR, so that no branch that is merged has them.

usage: python3 tools/pictures.py PR RUNFOLDER [INTRO]     prints the comment's address, for add_evidence
       python3 tools/pictures.py --draft PR RUNFOLDER     prints the comment instead, and sends nothing
"""
import glob, html, os, re, shutil, subprocess, sys, tempfile, urllib.request
import xml.etree.ElementTree as xml


def said(*cmd, **more):
    return subprocess.run(cmd, capture_output=True, text=True, check=True, **more).stdout.strip()


def found(run):
    """Each test of a run with its screenshots, in the order they were taken. None may have failed."""
    out = []
    for f in sorted(glob.glob(os.path.join(run, '**', 'output.xml'), recursive=True)):
        for t in xml.parse(f).iter('test'):
            how = t.find('status').get('status')
            if how == 'SKIP': continue
            if how != 'PASS': sys.exit('pictures: “%s” failed; only a run that passed is shown' % t.get('name'))
            pics = []
            for m in t.iter('msg'):
                for src in re.findall(r'<img[^>]* src="([^"]+)"', html.unescape(m.text or '')):
                    at = os.path.normpath(os.path.join(os.path.dirname(f), src))
                    if os.path.exists(at) and at not in pics: pics.append(at)
            out.append((t.get('name'), pics))
    return out


def comment(tests, intro, base):
    """The comment, and which file each picture in it is. Two runs may have pictures of the same name."""
    files, lines = {}, [intro, ''] if intro else []
    for name, pics in tests:
        lines += ['## ' + name, '']
        for p in pics:
            as_ = '%d-%s' % (len(files) + 1, re.sub(r'[^A-Za-z0-9._-]', '-', os.path.basename(p)))
            files[as_] = p
            lines.append('<img src="%s%s" width="%d">' % (base, as_, 210 if re.search('phone', as_, re.I) else 420))
        lines += ([] if pics else ['No pictures.']) + ['']
    return '\n'.join(lines + ['🤖 Generated with [Claude Code](https://claude.com/claude-code)', '']), files


def branch_of(files, branch):
    """Puts the pictures on their branch, without a checkout of it, and says the commit."""
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, 'GIT_INDEX_FILE': os.path.join(d, 'index')}
        for as_, f in files.items():
            said('git', 'update-index', '--add', '--cacheinfo', '100644,%s,%s' % (said('git', 'hash-object', '-w', f), as_), env=env)
        commit = said('git', 'commit-tree', said('git', 'write-tree', env=env), '-m', 'Pictures for a pull request')
    said('git', 'push', '-qf', 'origin', commit + ':refs/heads/' + branch)
    return commit


def main():
    args = [a for a in sys.argv[1:] if a != '--draft']
    if len(args) not in (2, 3): sys.exit(__doc__)
    pr, run, intro = args[0], args[1], args[2] if len(args) == 3 else ''
    tests = found(run)
    if not any(p for _, p in tests): sys.exit('pictures: no test in %s has a screenshot' % run)
    if '--draft' in sys.argv:
        print(comment(tests, intro, '')[0])
        return
    repo = said('gh', 'repo', 'view', '--json', 'nameWithOwner', '-q', '.nameWithOwner')
    _, files = comment(tests, intro, '')
    base = 'https://raw.githubusercontent.com/%s/%s/' % (repo, branch_of(files, 'pictures-' + pr))
    text, _ = comment(tests, intro, base)
    for f in files:  # a comment with a picture that doesn't show proves nothing
        urllib.request.urlopen(urllib.request.Request(base + f, method='HEAD'), timeout=30).close()
    print(said('gh', 'pr', 'comment', pr, '-F', '-', input=text))


if __name__ == '__main__':
    main()
