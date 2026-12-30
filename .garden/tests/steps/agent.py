"""An agent in a session of its own with the real `garden mcp`, which stays open between keywords."""
import json, os, subprocess
from robot.api.deco import keyword, library


@library(scope='GLOBAL')
class agent:
    def __init__(self):
        self.session = self.database = None
        self.asked = 0

    def _say(self, method, **more):
        self.session.stdin.write(json.dumps({'jsonrpc': '2.0', 'method': method, **more}) + '\n')
        self.session.stdin.flush()

    def _call(self, name, **arguments):
        self.asked += 1
        self._say('tools/call', id=self.asked, params={'name': name, 'arguments': arguments})
        for line in self.session.stdout:
            said = json.loads(line)
            if said.get('id') == self.asked:
                if 'error' in said or said['result'].get('isError'):
                    raise AssertionError(f'{name}: {said}')
                return
        raise AssertionError(f'{name}: garden mcp ended')

    @keyword
    def agent_works_on(self, database, ticket, gate, name='Claude'):
        if self.database != database:
            self.agent_leaves()
            self.session = subprocess.Popen(['garden', 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=os.path.dirname(database),
                                            env={**os.environ, 'GARDEN_DB': database, 'GARDEN_MACHINE': 'workbench'})
            self.database, self.asked = database, 0
            self._say('initialize', id=0, params={'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}})
            self._say('notifications/initialized')
        self._call('start_work', ticket=ticket, gate=gate, agent=name)

    @keyword
    def agent_stops(self):
        self._call('end_work')

    @keyword
    def agent_leaves(self):
        if self.session:
            self.session.stdin.close()
            self.session.wait(20)
        self.session = self.database = None
