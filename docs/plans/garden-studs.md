# Garden, down to the studs

Garden stops running things. It holds plans, the gates each plan must pass, and the evidence. An agent does all the work and writes through MCP. The Mac and iPhone apps only show progress.

## How work flows
1. **Plan:** the agent opens a ticket with a plan through MCP: the goal, what users will see, mockups, and numbered acceptance criteria (AC). The apps show it as a readable page.
2. **Gates:** each plan picks its own. The usual set: AC written, every AC has a test, every test passed, every AC has a screenshot, PR added.
3. **Build and test:** the agent runs Robot Framework itself, with its own shell. Tests are tagged `AC-1`, `AC-2` and so on.
4. **Evidence:** the agent hands Garden Robot's `output.xml` and screenshots. Garden works out the gates from those files, never from the agent's word. This catches mistakes, not a forged file.
5. **Stale results:** each result names the code commit it tested. New commits on the PR reopen the test and screenshot gates.

## The apps: two sections
- **Apps:** a nested sidebar of apps, their scenarios, and each scenario's use cases. A use case shows its newest result and screenshots, its Robot test, and the tickets that touch it.
- **Track:** every ticket, with how many gates it has passed. Opening one shows its plan, each gate as passed or not passed and why, and each AC with its test and screenshot.
- A ticket is where a plan lives: one plan per ticket, linked to the use cases it adds or changes.
- These replace today's Tickets, Releases and Diagnostics views. Both sections are the same on Mac and iPhone.
- Pressing something only moves around the app. There is no Run, Approve or edit button; every change comes from an agent through MCP.

## Where it lives: a setting
- **Garden's config names a folder**, and everything is in it. Where that folder is, is each team's choice: a repo of its own, public or private, or a folder beside the product's code.
- **An example:** `path = "../garden-tests"`, and optionally `repo = "your-org/garden-tests"`, the same folder on GitHub.
- **In the folder:** `catalog.toml` (apps, scenarios, use cases), `tickets/<id>/` with `plan.md` and `gates.toml`, `tests/<app>/<scenario>/*.robot`, shared Robot keywords in `keywords/`, and `results/` with `output.xml` and screenshots.
- **Sharing is git:** the agent commits and pushes the folder. There is no hub or server of ours.
- **The apps:** with `repo` set, both read it from GitHub, sign in if it is private, and keep a copy for offline use. Without it, the Mac app shows what this Mac's agent wrote, and the iPhone has nothing to read.
- **To watch:** screenshots make a git repo grow. Garden keeps only the newest results of each ticket in the folder; if history still gets too big, results move to a branch of their own.

## Screenshots
- Web: Robot's Browser library (Playwright). Mac and iPhone: AppiumLibrary. I'd prove Appium on one Plasma screen first, as it is the riskiest part.

## What goes
- `garden work`, `run`, `ask`, `doctor`, benchmarks and limits, the Run button, Diagnostics and Releases.
- The hub: Sync, Postgres, Keycloak and the worker, as used by Garden. The Sync, Vessel and Marrow products stay.
- MCP becomes: `status`, `show`, `save_app`, `save_scenario`, `rename`, `remove`, `tickets`, `show_ticket`, `save_ticket` (with its plan and gates), `save_test`, `add_evidence`, `check_gates`.

## Order of PRs
1. This plan, as `docs/plans/garden-studs.md` in `joe307bad/blood`.
2. Move CI off `garden run`. `ci.yml` and `bench.yml` use it to test and measure Vessel, Marrow and Sync, so a small separate script must take over first.
3. The config, the folder's layout and the new MCP tools, tried on one real Plasma plan with one Robot test.
4. The apps, rebuilt as Apps and Track.
5. Delete the runner, the hub and their docs. Export existing tickets and runs before this.

## Decided
- A setting says where the plans, Robot tests and results live. It replaces the hub.
- The apps have no actions. A plan needs no approval step; a PR being added is one of the gates.

## Still to decide
- Are speed limits really going, or can a benchmark result be evidence for a gate? Suggested: benchmarks move to a small script in `blood`, and a result can be evidence.
