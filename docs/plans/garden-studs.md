# Garden, down to the studs

Garden stops running things. It holds plans, the gates each plan must pass, and the evidence. An agent does all the work and writes through MCP. The Mac and iPhone apps only show progress.

## How work flows
1. **Plan:** the agent opens a ticket with a plan through MCP: the goal, what users will see, mockups, and numbered acceptance criteria (AC). The apps show it as a readable page.
2. **Gates:** each app sets its own, and a ticket may add more. The usual set: AC written, every AC has a test, every test passed, every AC has a screenshot, PR added.
3. **Build and test:** the agent runs Robot Framework itself, with its own shell. Tests are tagged `AC-1`, `AC-2` and so on.
4. **Evidence:** the agent hands Garden Robot's `output.xml` and screenshots. Garden works out the gates from those files, never from the agent's word. This catches mistakes, not a forged file.
5. **Stale results:** each result names the code commit it tested. New commits on the PR reopen the test and screenshot gates.

## The apps: two sections
- **Apps:** a nested sidebar of apps, their scenarios, and each scenario's use cases. A use case shows its newest result and screenshots, its Robot test, and the tickets that touch it.
- **Track:** every ticket, with how many gates it has passed. Opening one shows its plan, each gate as passed or not passed and why, and each AC with its test and screenshot.
- A ticket is where a plan lives: one plan per ticket, linked to the use cases it adds or changes.
- These replace today's Tickets, Releases and Diagnostics views. Both sections are the same on Mac and iPhone.
- Pressing something only moves around the app. There is no Run, Approve or edit button; every change comes from an agent through MCP.

## Gates are generic
- A gate is a name, the evidence it needs, and what makes it pass. Kinds of evidence: a Robot result, a picture, a link such as a PR, or a number with a limit.
- A benchmark is just a gate with a number: "launch to window, under 300 ms". Each type of project has different ones, and Garden knows nothing special about them.
- The agent measures and hands in the evidence; Garden compares it with the rule.

## Teams, and what is synced
- **The hub stays:** Sync, Postgres and Keycloak, with teams kept apart as today. Each team has its own apps and sees only those.
- **Synced to every device:** apps, scenarios, use cases, which tests exist, each test's last result, and tickets with their plans, gates and evidence. The Mac and iPhone apps read only this, so neither needs GitHub or the project's files.
- **Screenshots** are synced too, scaled down so a phone can fetch them. Whether Sync carries images well has to be measured first; if not, the hub gets a separate store for them.

## Where projects and tests live
- **Team configuration:** each app says where its project and its Robot tests are, as a git address and a folder. It is synced, so every agent of the team finds them. They can be the same repo or two.
- **Local overrides:** a file or environment variables on one machine replace those places there, such as another checkout path. They are never synced.
- **Headless cloud agents** use the same overrides, plus a team key in place of signing in. They must be able to reach the hub, which today is only on a private network, so that needs a private link such as Tailscale or a public HTTPS address.

## Screenshots
- Web: Robot's Browser library (Playwright). Mac and iPhone: AppiumLibrary. I'd prove Appium on one Plasma screen first, as it is the riskiest part.

## What goes
- `garden work`, `run`, `ask`, `doctor`, the Run button, Diagnostics and Releases, the built-in benchmarks and limits, and the hub's worker.
- MCP becomes: `status`, `show`, `save_app` (with its places and gates), `save_scenario`, `rename`, `remove`, `tickets`, `show_ticket`, `save_ticket` (with its plan), `save_test`, `add_evidence`, `check_gates`.

## Order of PRs
1. This plan, as `docs/plans/garden-studs.md` in `joe307bad/blood`.
2. Move CI off `garden run`. `ci.yml` and `bench.yml` use it to test and measure Vessel, Marrow and Sync, so a small separate script must take over first.
3. Team configuration, local overrides, what the hub syncs, and the new MCP tools, tried on one real Plasma plan with one Robot test.
4. The apps, rebuilt as Apps and Track.
5. Delete the runner, the worker and their docs. Existing tickets are carried over first.

## Decided
- The hub, teams and syncing stay. The apps don't need GitHub.
- Each app's team configuration says where its project and tests live, with local overrides.
- The apps have no actions. A plan needs no approval step; a PR being added is one of the gates.
- Benchmarks are generic gates, different for each type of project.
