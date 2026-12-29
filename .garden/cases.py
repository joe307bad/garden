#!/usr/bin/env python3
"""What a Robot run proved, as the site reads it: every use case of a product with a tagged test, and
whether all of its tests passed. A test that was skipped proves nothing and is left out.
usage: python3 .garden/cases.py PRODUCT output.xml > docs/records/PRODUCT-cases.json"""
import json, subprocess, sys
from robot.api import ExecutionResult

product, output = sys.argv[1:]
cases = {}
def look(suite):
    for t in suite.tests:
        for tag in t.tags:
            if tag.startswith(f'case:{product}/') and t.status != 'SKIP':
                c = cases.setdefault(tag[5:], {'name': t.name, 'at': tag[5:], 'passed': True, 'why': '', 'ms': 0})
                c['ms'] += t.elapsedtime
                if t.status != 'PASS': c['passed'], c['why'] = False, t.message
    for s in suite.suites: look(s)
result = ExecutionResult(output)
look(result.suite)
commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
print(json.dumps({'product': product, 'candidate': commit, 'started': str(result.suite.starttime), 'scenarios': list(cases.values())}, ensure_ascii=False))
