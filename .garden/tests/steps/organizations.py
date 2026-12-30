"""Robot keywords for organizations and their teams: .garden/plans/kkhu9-organizations.md. People do everything in the
Mac app, which stays behind; what the server allows is asked of it directly."""
import json
import os
import re
import sqlite3
import subprocess
import time
import urllib.error

from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

from servers import Machine, fetch, picture, until
from teamwork import one, rows, says, says_not, teamwork

DEED = 47  # garden/app/screens.blood
ROOT = 'settings/teams'


@library(scope='SUITE')
class organizations(teamwork):
    # --- what the tests share

    def _signed_in(self, w, server, *names):
        out = []
        for n in names:
            m = Machine(w, n)
            m.login(server.url, n)
            out.append(m)
        return out

    def _orgs(self, m):
        """What the server says this machine's person has."""
        return self._ask(m)[1]

    def _ask(self, m, do=None, at='', who='', text='', path='/teams', team=None):
        """Asks the server as this machine would, past the app. Answers the status and what it said."""
        if not do:
            m.garden('teams')  # renews the login if it has to
        token, url = rows(m.db, 'select token, url from team where id = 1')[0]
        h = {'Authorization': 'Bearer ' + token, 'Garden-Device': one(m.db, 'select secret from device'), 'Content-Type': 'application/json'}
        if team:
            h['Garden-Team'] = team
        body = json.dumps({'do': do, 'at': at, 'who': who, 'text': text}).encode() if do else None
        try:
            return 200, json.loads(fetch(url + path, body, h))
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def _do(self, m, do, at='', who='', text=''):
        status, said = self._ask(m, do, at, who, text)
        assert status == 200, '%s: %s %s' % (do, status, said)
        return said

    def _team(self, m, name):
        for o in self._orgs(m)['orgs']:
            for t in o['teams']:
                if t['name'] == name:
                    return t
        raise AssertionError('no team ' + name)

    def _org(self, m, name):
        return next(o for o in self._orgs(m)['orgs'] if o['name'] == name)

    def _shop(self, w):
        """ann owns an organization with two teams; eve, from elsewhere, is in one of them."""
        s = self._server(w, '--plain')
        ann, eve = self._signed_in(w, s, 'ann', 'eve')
        org = self._do(ann, 'new-org', text='Riverside Shop')['made']
        tills, web = (self._do(ann, 'new-team', org, text=x)['made'] for x in ('Tills', 'Web'))
        self._do(ann, 'invite', tills, text='eve')
        self._do(eve, 'accept', self._orgs(eve)['invitations'][0]['id'])
        return s, ann, eve, org, tills, web

    def _press(self, app, page, typed, what, look):
        """Opens the app at a page, types, and presses its first button."""
        app.open(typed, DEED, ROOT + page)
        return until(what, look, 30)

    # --- the use cases

    @keyword
    def a_first_sign_in_makes_an_organization(self):
        w = self._place()
        s = self._server(w, '--plain')
        ann, eve = self._signed_in(w, s, 'ann', 'eve')
        ann.agent(('save_app', {'id': 'till', 'name': 'Till'}), ('save_ticket', {'id': 'go', 'name': 'It sells', 'app': 'till', 'criteria': ['People can pay']}))
        hers = eve.garden('teams')
        says(hers, "eve's organization, which you own", "* eve's team", ': eve')
        # The server's file and ann's as they were before there were organizations.
        s.stop()
        c = sqlite3.connect(os.path.join(s.folder, 'garden.db'))
        for t in ('orgs', 'teams', 'people', 'org_people', 'team_people', 'invited'):
            c.execute('drop table ' + t)
        c.commit()
        c.close()
        c = sqlite3.connect(ann.db)
        c.execute('drop table place')
        c.commit()
        c.close()
        s.start()
        after = ann.agent(('save_app', {'id': 'later', 'name': 'After the Update'}))
        says(after, 'server has it')
        bob, = self._signed_in(w, s, 'bob')
        his, there = bob.garden('teams'), bob.garden('status')
        says(his, '* home (home): ann, bob')
        says_not(his, 'you own')
        says(there, 'Till', 'It sells', 'After the Update')
        assert self._org(ann, 'home')['owner'], 'the first of an older team doesn\'t own its organization'
        # An administrator takes ann out of it, and puts her in another.
        user = json.loads(self.keycloak.admin('GET', '/users?username=ann&exact=true'))[0]
        try:
            self.keycloak.admin('PUT', '/users/' + user['id'], dict(user, attributes={'team': ['other']}))
            new = Machine(w, 'ann-new')
            new.login(s.url, 'ann')
            moved = new.garden('teams')
            says(moved, '* other (other): ann')
            says_not(moved, 'home')
            assert self._org(bob, 'home')['owner'], 'nobody owns the organization that ann was taken out of'
        finally:
            self.keycloak.admin('PUT', '/users/' + user['id'], dict(user, attributes={'team': ['home']}))
        picture('A first sign-in gives a person an organization with a team in it', [
            ('eve signs in for the first time: garden teams', hers),
            ('A server from before organizations is updated. An agent on ann\'s machine goes on', after),
            ('bob, in the same older team: garden teams, garden status', his + '\n' + there),
            ('An administrator moved ann to another team in Keycloak: garden teams', moved)], 'organizations-first')

    @keyword
    def people_make_organizations_in_the_app(self):
        w = self._place()
        s = self._server(w, '--plain')
        ann, = self._signed_in(w, s, 'ann')
        app = self._mac(ann.db)
        known = lambda name: next((o for o in json.loads(one(ann.db, 'select known from place'))['orgs'] if o['name'] == name), None)
        org = self._press(app, '/new', 'Riverside', 'the organization being made', lambda: known('Riverside'))
        self._shot(app, 'make-1-organization', 'Riverside', 'New Team', 'No teams yet')
        self._press(app, '/o/%s/name' % org['id'], 'Riverside Shop', 'the organization being renamed', lambda: known('Riverside Shop'))
        team = self._press(app, '/o/%s/new' % org['id'], 'Till', 'the team being made', lambda: known('Riverside Shop')['teams'])[0]
        self._shot(app, 'make-2-team', 'Till', 'A team of Riverside Shop', 'Show This Team', 'Invite Somebody')
        # A name that is taken is refused, and what was typed stays.
        app.open('till', DEED, ROOT + '/o/%s/new' % org['id'])
        self._shot(app, 'make-3-refused', 'has a team till already', 'Create Team')
        self._press(app, '/t/%s/name' % team['id'], 'Tills', 'the team being renamed', lambda: known('Riverside Shop')['teams'][0]['name'] == 'Tills')
        app.open(show=ROOT)
        self._shot(app, 'make-4-all', 'On This Device', 'home', 'Riverside Shop', 'Tills', 'New Organization')
        assert len(self._org(ann, 'Riverside Shop')['teams']) == 1

    @keyword
    def somebody_invited_is_in_once_they_accept(self):
        w = self._place()
        s = self._server(w, '--plain')
        ann, bob, eve = self._signed_in(w, s, 'ann', 'bob', 'eve')
        org = self._org(ann, 'home')['id']
        tills = self._do(ann, 'new-team', org, text='Tills')['made']
        ann.garden('teams')
        a, e = self._mac(ann.db), self._mac(eve.db)
        invited = lambda: [x['name'] for x in self._team(ann, 'Tills')['invited']]
        self._press(a, '/t/%s/invite' % tills, 'Eve', 'the invitation', lambda: 'eve' in invited())
        self._shot(a, 'invite-1-waits', 'Invited', 'eve', "Hasn't answered yet")
        # Until she accepts, nothing of it is hers to see.
        before = eve.garden('teams')
        says(before, 'ann invites you to Tills of home')
        refused = eve.garden('teams', 'use', 'Tills', ok=False)
        says(refused, "aren't in a team called Tills")
        assert self._ask(eve, path='/files/x.png', team=tills)[0] == 403
        e.open(show=ROOT)
        self._shot(e, 'invite-2-asked', 'Invitation', 'ann invites you', 'Accept', 'Decline')
        self._press(e, '', None, 'eve being in the team', lambda: self._team(eve, 'Tills')['mine'])
        self._shot(e, 'invite-3-accepted', 'Tills', 'Show This Team')
        # Whoever is in the organization is added at once. A name that nobody has is answered as any other.
        self._press(a, '/t/%s/invite' % tills, 'bob', 'bob being in it', lambda: len(self._team(ann, 'Tills')['people']) == 3)
        assert self._ask(ann, 'invite', tills, text='carol')[0] == 200
        self.keycloak.person('carol')
        carol, = self._signed_in(w, s, 'carol')
        waits = self._orgs(carol)['invitations'][0]
        # An invitation is only for whom it names.
        assert self._ask(bob, 'accept', waits['id'])[0] == 403
        self._do(carol, 'decline', waits['id'])
        assert invited() == [] and not self._orgs(carol)['invitations']
        assert all(o['name'] != 'home' for o in self._orgs(carol)['orgs'])
        self._do(ann, 'invite', tills, text='carol')
        again = self._orgs(carol)['invitations'][0]['id']
        self._do(ann, 'uninvite', tills, again)
        assert self._ask(carol, 'accept', again)[0] == 403
        picture('Somebody invited by name is in the team once they accept', [
            ('eve, before she answers: garden teams', before), ('garden teams use Tills', refused),
            ('Afterwards: garden teams', eve.garden('teams'))], 'invite-4-command-line')

    @keyword
    def a_device_changes_its_team(self):
        w = self._place()
        s, ann, eve, org, tills, web = self._shop(w)
        eve.agent(('save_app', {'id': 'own', 'name': 'Of Her Own Team'}))
        ann.garden('teams', 'use', 'Tills')
        ann.agent(('save_app', {'id': 'till', 'name': 'A Till for Everybody'}))
        eve.garden('teams')
        # Something never got to the server: changing would lose it.
        s.stop(True)
        eve.agent(('save_app', {'id': 'late', 'name': 'Not Sent Yet'}))
        refused = eve.garden('teams', 'use', 'Tills', ok=False)
        app = self._mac(eve.db).open(None, DEED, ROOT + '/t/' + tills)
        self._shot(app, 'change-team-1-refused', 'reached the team yet')
        assert one(eve.db, "select count(*) from apps where id = 'late'") == 1, 'what was never sent is gone'
        app.quit()
        s.start()
        # Text that the app hasn't saved is named first, and stays until somebody agrees.
        says(eve.agent(('save_ticket', {'id': 'go', 'name': 'Go Faster', 'app': 'own', 'plan': 'one'})), 'server has it')
        drafts = self._writes(eve)
        unsaved = eve.garden('teams', 'use', 'Tills', ok=False)
        says(unsaved, 'not saved, and lost for good: Go Faster', '--delete-unsaved')
        app.open(show=ROOT + '/t/%s/show' % tills)
        self._shot(app, 'change-team-4-asks', 'Show Tills?', 'lost for good: Go Faster', 'Delete and Show')
        app.quit()
        with open(drafts) as f:
            assert 'Never Saved' in f.read(), 'what was written was deleted before anybody agreed'
        agent, watcher = eve.session(), subprocess.Popen(['garden', 'sync', '--watch'], env=eve.env, cwd=eve.shop, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.running.append(agent)
        try:
            # Agents and a sync go on on this machine while the app changes the team.
            says(agent.call('save_app', id='more', name='More of Her Own'), 'server has it')
            self._press(app, '/t/%s/show' % tills, None, 'the other team showing', lambda: one(eve.db, "select count(*) from apps where id = 'till'"))
            assert not os.path.exists(drafts), 'what was written in the team before is still there'
            self._shot(app, 'change-team-2-shows', 'Tills', 'This device shows it')
            says(agent.call('save_app', id='both', name='From Eve'), 'server has it')
            time.sleep(6)  # the sync that was under way has ended by now
        finally:
            watcher.kill()
            watcher.wait(10)
        app.quit()
        assert sorted(r[0] for r in rows(eve.db, 'select id from apps')) == ['both', 'till'], 'the teams are mixed: %s' % rows(eve.db, 'select id from apps')
        ann.garden('sync')
        theirs = ann.garden('status')
        says(theirs, 'From Eve', 'A Till for Everybody')
        says_not(theirs, 'Her Own', 'Not Sent Yet')
        c = sqlite3.connect(eve.db)
        c.execute('pragma wal_checkpoint(truncate)')
        c.close()
        with open(eve.db, 'rb') as f:
            assert b'Of Her Own Team' not in f.read(), 'the team before is still in the file'
        back = eve.garden('teams', 'use', "eve's team")
        mine = eve.garden('status')
        says(mine, 'Of Her Own Team', 'Not Sent Yet', 'More of Her Own')
        says_not(mine, 'Till', 'From Eve')
        # Her machine is on the list of the team it shows, and on no other.
        ann.garden('sync')
        assert [r[0] for r in rows(ann.db, "select json_extract(login, '$.who') from logins")] == ['ann']
        picture('A device changes from team to team, and nothing of one is left in the other', [
            ('The server is away and something waits: garden teams use Tills', refused),
            ('A ticket has text that isn\'t saved: garden teams use Tills', unsaved),
            ('The app changed to Tills. ann, in the same team: garden status', theirs),
            ('eve goes back: garden teams use "eve\'s team"', back), ('garden status', mine)], 'change-team-3-command-line')

    @keyword
    def somebody_taken_out_is_refused_at_once(self):
        w = self._place()
        s, ann, eve, org, tills, web = self._shop(w)
        ann.garden('teams', 'use', 'Tills')
        eve.garden('teams', 'use', 'Tills')
        held = eve.session()
        self.running.append(held)
        says(held.call('save_app', id='before', name='Before'), 'server has it')
        user = self._orgs(eve)['user']
        # A stream is open to her machine all the while.
        watch = subprocess.Popen(['garden', 'sync', '--watch'], env=eve.env, cwd=eve.shop, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        time.sleep(2)
        app = self._mac(ann.db)
        app.open(show=ROOT + '/t/%s/p/%s' % (tills, user))
        self._shot(app, 'out-1-person', 'eve', 'Take Out of Team')
        self._press(app, '/t/%s/p/%s' % (tills, user), None, 'eve being out', lambda: user not in self._team(ann, 'Tills')['people'])
        ann.agent(('save_app', {'id': 'secret', 'name': 'After She Left'}))
        time.sleep(3)
        watch.kill()
        streamed = watch.communicate()[0]
        says(streamed, "aren't in this team any more")
        after = held.call('save_app', id='after', name='After')
        says_not(after, 'server has it')
        for path in ('/files/x.png', '/sync/stream', '/upload'):
            assert self._ask(eve, path=path, team=tills)[0] == 403, path
        assert not one(eve.db, "select count(*) from apps where id = 'secret'"), 'she still gets the team\'s news'
        ann.garden('sync')
        assert [r[0] for r in rows(ann.db, "select json_extract(login, '$.who') from logins")] == ['ann'], 'her machine is still on the list'
        says_not(ann.garden('status'), ' (after)')
        e = self._mac(eve.db).open(show=ROOT)
        self._shot(e, 'out-2-told', "You aren't in the team that this device showed any more")
        e.quit()
        own = eve.garden('teams', 'use', "eve's team") + eve.agent(('save_app', {'id': 'mine', 'name': 'Mine'}))
        says(own, 'server has it')
        # Out of the organization, out of all its teams.
        self._do(ann, 'invite', web, text='eve')
        says(eve.garden('teams'), 'Web', 'eve')
        self._do(ann, 'out-org', org, user)
        gone = eve.garden('teams')
        says_not(gone, 'Riverside')
        # Also from a team that Keycloak goes on to say somebody is in.
        bob, = self._signed_in(w, s, 'bob')
        self._do(ann, 'out-team', 'home', self._orgs(bob)['user'])
        says_not(bob.garden('teams'), '(home): ann, bob')
        says(bob.garden('sync', ok=False), "aren't in this team any more")
        picture('Somebody taken out of a team is refused at once, and stays in their others', [
            ('eve\'s machine was following the team: garden sync --watch', streamed), ('An agent there saves something', after),
            ('eve goes on in her own team', own), ('Taken out of the organization too: garden teams', gone)], 'out-3-command-line')

    @keyword
    def only_owners_manage(self):
        w = self._place()
        s, ann, eve, org, tills, web = self._shop(w)
        bob, = self._signed_in(w, s, 'bob')
        a, e = self._orgs(ann)['user'], self._orgs(eve)['user']
        said = []

        def no(m, do, at='', who='', text=''):
            status, why = self._ask(m, do, at, who, text)
            assert status == 403, '%s may %s: %s %s' % (m.name, do, status, why)
            said.append('%-4s %-11s %s' % (m.name, do, json.loads(why)['error']))
        every = [('rename-org', org, '', 'x'), ('new-team', org, '', 'x'), ('delete-org', org), ('owner', org, e), ('member', org, a), ('out-org', org, a),
                 ('rename-team', tills, '', 'x'), ('delete-team', tills), ('invite', tills, '', 'bob'), ('uninvite', tills, 'x'), ('out-team', tills, a)]
        was = self._orgs(ann)
        for m in (eve, bob):  # a member, and somebody from elsewhere
            for x in every:
                no(m, *x)
        no(bob, 'accept', 'x')
        no(eve, 'nonsense')
        assert self._orgs(ann) == was, 'a refused change changed something'
        no(ann, 'member', org, a)
        no(ann, 'out-org', org, a)
        no(ann, 'delete-org', org)
        no(ann, 'rename-team', web, '', 'TILLS')
        no(ann, 'new-team', org, '', '  ')
        no(ann, 'new-team', org, '', 'x' * 65)
        only = self._orgs(eve)['team']
        self._do(eve, 'out-team', tills, e)
        no(eve, 'delete-team', only)
        no(eve, 'out-team', only, e)
        # A second owner, made in the app, and then the first may go.
        app = self._mac(ann.db)
        app.open(show=ROOT)
        self._press(app, '/o/%s/p/%s' % (org, e), None, 'eve owning it too', lambda: self._org(eve, 'Riverside Shop')['owner'])
        self._shot(app, 'rights-1-two-owners', 'eve', 'Owner')
        self._do(ann, 'out-org', org, a)
        self._do(eve, 'rename-org', org, text='Eve\'s Shop')
        assert [p['name'] for p in self._org(eve, 'Eve\'s Shop')['people']] == ['eve']
        # In the app, a member finds nothing to manage.
        b = self._mac(bob.db).open(show=ROOT + '/t/home')
        self._shot(b, 'rights-2-an-owner-or-not', 'home', 'People')
        picture('Only owners manage an organization, and it always has one', [('Asked of the server directly: eve is a member, bob is from elsewhere, ann is the owner', '\n'.join(said))], 'rights-3-refused')

    @keyword
    def a_deleted_team_is_gone(self):
        w = self._place()
        s, ann, eve, org, tills, web = self._shop(w)
        ann.garden('teams', 'use', 'Tills')
        eve.garden('teams', 'use', 'Tills')
        ann.agent(('save_app', {'id': 'till', 'name': 'A Till to Forget'}))
        shot = picture('A till', [('It takes', 'cards')], 'gone', ann.home)
        os.makedirs(os.path.join(ann.shop, 'tests'))
        with open(os.path.join(ann.shop, 'tests', 'till.robot'), 'w') as f:
            f.write('*** Test Cases ***\nA card is taken\n    Log    <img src="%s">    html=yes\n' % shot)
        import sys
        subprocess.run([sys.executable, '-m', 'robot', '--outputdir', ann.home, 'tests'], cwd=ann.shop, env=ann.env, check=True, capture_output=True)
        ann.agent(('save_app', {'id': 'till', 'name': 'A Till to Forget', 'tests': {'folder': 'tests'}}), ('add_evidence', {'app': 'till', 'output': os.path.join(ann.home, 'output.xml')}))
        files = os.path.join(s.folder, 'files', tills)
        assert os.listdir(files), 'the picture never got to the server'
        app = self._mac(ann.db).open(show=ROOT + '/t/%s/delete' % tills)
        self._shot(app, 'delete-1-asks', 'Delete Tills?', "can't be undone", 'Delete Team')
        assert os.listdir(files), 'it was deleted unasked'
        self._press(app, '/t/%s/delete' % tills, None, 'the team being gone', lambda: not os.path.exists(files))
        self._shot(app, 'delete-2-gone', 'On This Device', 'home', 'Web')
        ann.garden('sync')
        says_not(ann.garden('status'), 'Forget')
        held = rows(os.path.join(s.folder, 'garden.db'), "select count(*) from log where data like '%Forget%'")
        assert held == [(0,)], 'its rows are still in the server\'s file'
        told = eve.garden('sync', ok=False)
        says(told, "aren't in this team any more")
        # Nobody finds it after a restart either, and what is left is whole.
        s.stop()
        s.start()
        assert self._ask(eve, path='/files/x.png', team=tills)[0] == 403
        self._do(ann, 'delete-team', web)
        self._do(ann, 'delete-org', org)
        left = ann.garden('teams')
        says_not(left, 'Riverside')
        says(ann.agent(('save_app', {'id': 'on', 'name': 'It Goes On'})), 'server has it')
        picture('A deleted team is gone from the server', [('eve\'s machine still showed it: garden sync', told), ('Its organization is deleted too. ann: garden teams', left)], 'delete-3-command-line')

    @keyword
    def an_agent_works_in_the_team_it_was_given(self):
        w = self._place()
        s, ann, eve, org, tills, web = self._shop(w)
        wrong = Machine(w, 'wrong', GARDEN_TEAM='Vans')
        try:
            said = wrong.login(s.url, 'ann')
        except AssertionError as x:
            said = str(x)
        says(said, "aren't in a team called Vans", 'Tills')
        cloud = Machine(w, 'cloud', GARDEN_SERVER=s.url, GARDEN_TEAM='riverside shop/web')
        agent = cloud.session()
        self.running.append(agent)
        link = re.search(r'https?://\S+user_code=\S+', agent.call('status')).group(0)
        from servers import sign_in_page
        sign_in_page(link, 'ann', 'ann')
        until('the session going on', lambda: 'user_code=' not in agent.call('status'), 30)
        saved = agent.call('save_app', id='site', name='The Web Shop')
        says(saved, 'server has it')
        there = cloud.garden('teams')
        says(there, '* Web')
        ann.garden('sync')
        says_not(ann.garden('status'), 'The Web Shop')
        ann.garden('teams', 'use', 'Web')
        seen = ann.garden('status')
        says(seen, 'The Web Shop')
        picture('An agent\'s machine works in the team it was given', [
            ('GARDEN_TEAM="riverside shop/web". The agent saves something', saved), ('On that machine: garden teams', there),
            ('ann, in the team Web: garden status', seen), ('Another machine was given a team that ann isn\'t in', said)], 'agent-team')

    @keyword
    def the_teams_page_works_on_both(self, app, bundle):
        w = self._place()
        s, ann, eve, org, tills, web = self._shop(w)
        self._do(ann, 'invite', web, text='eve')
        other = self._do(eve, 'new-org', text='Harbour Bank')['made']
        ledger = self._do(eve, 'new-team', other, text='Ledger')['made']
        self._do(eve, 'invite', ledger, text='ann')
        ann.garden('teams')
        mac = self._mac(ann.db).open(show=ROOT)
        self._shot(mac, 'pages-1-mac', 'Invitation', 'eve invites you', 'Riverside Shop', 'Tills', 'Web')
        mac.open(show=ROOT + '/o/' + org)
        self._shot(mac, 'pages-2-mac-organization', 'Teams', 'People', 'ann', 'eve', 'Owner', 'Member')
        mac.quit()
        screen = BuiltIn().get_library_instance('screen')
        c = sqlite3.connect(ann.db)
        c.execute('pragma wal_checkpoint(truncate)')
        c.close()
        screen.start_iphone(app, bundle, ann.db)
        db = os.path.join(screen.home, 'Library', 'Application Support', 'garden.db')

        def press(page, typed=''):
            subprocess.run(['xcrun', 'simctl', 'launch', '--terminate-running-process', screen.phone, bundle, '-PlasmaOpen', ROOT + page, '-PlasmaType', typed, '-PlasmaPress', str(DEED)], check=True, capture_output=True)
        screen.open_iphone_at(ROOT)
        screen.iphone_should_say('pages-3-iphone', 'Teams', 'Invitation', 'Accept')
        press('')
        until('ann being in the team', lambda: self._team(ann, 'Ledger')['mine'], 30)
        screen.iphone_should_say('pages-4-iphone-accepted', 'Ledger', 'Show This Team')
        press('/o/%s/new' % org, 'Vans')
        until('the new team', lambda: self._team(ann, 'Vans'), 30)
        screen.iphone_should_say('pages-5-iphone-new-team', 'Vans', 'By the name they sign in with')
        press('/o/%s/new' % org, 'vans')
        screen.iphone_should_say('pages-6-iphone-refused', 'has a team vans already')
        press('/t/' + ledger)
        until('the other team showing on the iPhone', lambda: one(db, 'select team from place') == ledger, 30)
        screen.iphone_should_say('pages-7-iphone-changed', 'Ledger', 'This device shows it')
        BuiltIn().run_keyword('Every iPhone Screen Should Follow The Guidelines', 25)
