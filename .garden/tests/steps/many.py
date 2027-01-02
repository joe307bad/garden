#!/usr/bin/env python3
"""Makes a database as big as a busy team's: 200 tickets of 5 applications, and 2,000 tests that have run in 50
runs, each with a picture this device doesn't have. usage: many.py DATABASE   (needs `garden` on PATH)"""
import json, os, sqlite3, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
APPS, SCENARIOS, CASES, EACH, TICKETS = 5, 5, 8, 10, 40
PER_RUN = 40
NAMES = ['Shop', 'Blog', 'Bank', 'Clinic', 'Library']
GATES = [('ac', 'AC written'), ('scenario', 'Scenario written'), ('passed', 'Scenario passed'), ('shots', 'Screenshots in the PR')]
TEXT = 'People do this every day, so it has to be quick, and it has to say what went wrong when it did. '


def written(x):
    """As Garden writes it, without spaces: it looks for an application's id in the text before it reads a test."""
    return json.dumps(x, separators=(',', ':'), ensure_ascii=False)


def at(n):
    return f'2026-12-{1 + n % 28:02}T{n % 24:02}:{n % 60:02}:00Z'


def fill(path):
    path = os.path.abspath(path)
    subprocess.run(['sh', os.path.join(HERE, 'demo.sh'), path], check=True)
    db = sqlite3.connect(path)
    for table in ('apps', 'tickets', 'tests', 'recordings'):
        db.execute(f'DELETE FROM {table}')
    db.execute('DELETE FROM ps_crud')
    for a in range(APPS):
        app = NAMES[a].lower()
        scenarios = [{'id': f's{s}', 'name': f'Part {s + 1} of the {app}', 'cases': [
            {'id': f'c{c}', 'name': f'A person does thing {c + 1} in part {s + 1}'} for c in range(CASES)]} for s in range(SCENARIOS)]
        db.execute('INSERT INTO apps VALUES (?,?,?)', (app, at(a), written({'id': app, 'name': NAMES[a], 'about': TEXT, 'scenarios': scenarios})))
        runs = {}
        for s in range(SCENARIOS):
            for c in range(CASES):
                for t in range(EACH):
                    n = ((a * SCENARIOS + s) * CASES + c) * EACH + t
                    good = n % 37 != 0
                    run = n // PER_RUN
                    one = {'id': f'{app}-{n:06}', 'app': app, 'name': f'Way {t + 1} to do thing {c + 1} in part {s + 1}', 'file': f'part{s}.robot',
                           'tags': [f'case:{app}/s{s}/c{c}'], 'steps': [f'Open The {NAMES[a]}', f'Choose    thing {c + 1}', 'It Should Say    Done'],
                           'last': {'passed': good, 'why': '' if good else 'It said nothing', 'commit': 'c' * 40, 'message': 'Things work', 'branch': 'main', 'at': at(run),
                                    'machine': 'workbench', 'ms': 1200.0 + n, 'recording': f'run-{run:03}', 'video': None, 'no_video': 'nothing was in a window',
                                    'shots': [{'file': {'name': f'{n:064x}.png', 'size': 20000}, 'step': 'It Should Say    Done', 'at_ms': 900}]}}
                    db.execute('INSERT INTO tests VALUES (?,?,?)', (one['id'], at(n), written(one)))
                    last = one['last']
                    runs.setdefault(run, []).append({'test_id': one['id'], 'name': one['name'], 'file': one['file'], 'tags': one['tags'], 'passed': good,
                                                     'why': last['why'], 'ms': last['ms'], 'shots': last['shots'], 'video': None, 'no_video': last['no_video']})
        for run, ran in runs.items():
            db.execute('INSERT INTO recordings VALUES (?,?,?)', (f'run-{run:03}', at(run), written({
                'id': f'run-{run:03}', 'app': app, 'commit': 'c' * 40, 'message': 'Things work', 'branch': 'main', 'machine': 'workbench', 'at': at(run), 'tests': ran})))
        for t in range(TICKETS):
            n = a * TICKETS + t
            case = [f'{app}/s{(t + i) % SCENARIOS}/c{(t + i) % CASES}' for i in range(4)]
            done = t % 3 == 0
            one = {'id': f'{app}-{t:03}', 'name': f'Thing {t + 1} of the {app} is quicker', 'app': app, 'branch': f'thing-{n}', 'cases': case,
                   'plan': {'goal': TEXT * 2, 'users_see': TEXT, 'text': '# How\n\n' + '\n'.join(f'- Step {i + 1}: {TEXT}' for i in range(12)),
                            'criteria': [{'id': f'AC-{i + 1}', 'text': TEXT} for i in range(8)]},
                   'standings': [{'gate': g, 'name': name, 'passed': done or i < 2, 'why': 'see its tests'} for i, (g, name) in enumerate(GATES)],
                   'checked': at(n), 'created': at(n), 'green': at(n + 1) if done else ''}
            db.execute('INSERT INTO tickets VALUES (?,?,?)', (one['id'], at(n), written(one)))
    db.commit()
    db.execute('VACUUM')
    db.close()


if __name__ == '__main__':
    fill(sys.argv[1])
