# Organizations above teams, and a page to manage teams

A Garden server holds organizations. Each has its people and its teams. People manage both in the app, on a new Teams page of Settings. It builds on `kyu94-cloud-mcp`, which gives everybody a team of their own at their first sign-in.

## Decided

- **The server says who is in which team.** Until now only Keycloak did, with one `team` attribute that an administrator sets. Keycloak still says who somebody is; the server keeps the rest in its own file.
- **Every team is in one organization.** A first sign-in makes an organization with one team in it. A person can be in several of both.
- **Two roles, on the organization:** an owner manages its teams and people; a member works in the teams they are in. An organization always has an owner.
- **People are invited by the name they sign in with, and accept.** Nobody is put into a stranger's team, and an invitation never tells whether somebody of that name exists. Somebody who is in the organization already is added at once.
- **A device shows one team at a time.** Changing the team takes the old one's things off the device and fetches the new one's, so two teams' rows never mix. It is refused while something hasn't been sent.
- **Every request names its team,** and the server checks each time that the person is in it. So taking somebody out counts at once, also for what is open.

## What stays as it was

- A team that an administrator gave somebody in Keycloak keeps its id, tickets and files. It gets an organization of the same name, and the first of its people to come owns it. Taken away in Keycloak, it is taken away here.
- A device that names no team gets the person's usual one.
- The older hub on Marrow knows no organizations. Its devices don't see the page.

## Steps

1. **The server** (`sync/service/teams.blood`): tables for organizations, teams, people and invitations; `GET /teams` for what a person can see, `POST /teams` for one change. Every change checks the role first. It ends the streams of who is out, and takes their devices off the team's list.
2. **The device** (`garden/records`, `garden/team`): which team it shows and what it last heard of the others; the team in every request.
3. **The page** (`garden/app/teams.blood`): Teams in Settings, with a page for each organization, team and person. A form has a page of its own, since a screen has one field.
4. **The command line:** `garden teams`, `garden teams use TEAM`, and `GARDEN_TEAM` for an agent's machine.
5. **Docs:** the site's pages for teams, hosting and the command line.

## What it won't do

- Let somebody only look, or give rights to one application.
- Send invitations by e-mail. The person sees it in Garden.
- Move a team to another organization.
- Take a deleted team out of the server's daily backups; those go after 14 days.
