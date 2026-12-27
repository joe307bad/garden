# Garden, down to the studs

Garden stops running things. It holds plans, the gates each plan must pass, and the evidence. An agent does all the work and writes through MCP. The Mac and iPhone apps only show progress.

## How work flows
1. **Plan:** the agent opens a ticket with a plan through MCP: the goal, what users will see, mockups, and numbered acceptance criteria (AC). The apps show it as a readable page.
2. **Gates:** each plan picks its own. The usual set: plan approved, every AC has a test, every test passed, every AC has a screenshot, PR linked.
3. **Build and test:** the agent runs Robot Framework itself, with its own shell. Tests are tagged `AC-1`, `AC-2` and so on.
4. **Evidence:** the agent hands Garden Robot's `output.xml` and screenshots. Garden works out the gates from those files, never from the agent's word. This catches mistakes, not a forged file.
5. **Stale results:** each result names the code commit it tested. New commits on the PR reopen the test and screenshot gates.

## The apps: two sections
- **Apps:** a nested sidebar of apps, their scenarios, and each scenario's use cases. A use case shows its newest result and screenshots, its Robot test, and the tickets that touch it.
- **Track:** every ticket, with how many gates it has passed. Opening one shows its plan, each gate as passed or not passed and why, and each AC with its test and screenshot.
- A ticket is where a plan lives: one plan per ticket, linked to the use cases it adds or changes.
- These replace today's Tickets, Releases and Diagnostics views. Both sections are the same on Mac and iPhone, and only show things.

## Where it lives (recommended)
- **One private GitHub repo per team**, in a free GitHub organization, not a second personal account. Access is then just GitHub membership. You create the organization; `blood` stays public and holds only Garden's code.
- **`main` branch:** `catalog.toml` (apps, scenarios, use cases), `tickets/<id>/` with `plan.md` and `gates.toml`, `tests/<app>/<scenario>/*.robot`, and shared Robot keywords in `keywords/`.
- **`results` branch:** `output.xml`, screenshots and a summary per run. Kept apart so old images can be pruned without touching plans.
- **Approval is a merge:** each plan arrives as a PR in that repo, and merging it approves the plan.
- **The apps** sign in with GitHub, read the repo, and keep a copy for offline use.

## Screenshots
- Web: Robot's Browser library (Playwright). Mac and iPhone: AppiumLibrary. I'd prove Appium on one Plasma screen first, as it is the riskiest part.

## What goes
- `garden work`, `run`, `ask`, `doctor`, benchmarks and limits, the Run button, Diagnostics and Releases.
- The hub: Sync, Postgres, Keycloak and the worker, as used by Garden. The Sync, Vessel and Marrow products stay.
- MCP becomes: `status`, `show`, `save_app`, `save_scenario`, `rename`, `remove`, `tickets`, `show_ticket`, `save_ticket` (with its plan and gates), `save_test`, `add_evidence`, `check_gates`.

## Order of PRs
1. This plan, as `docs/plans/garden-studs.md` in `joe307bad/blood`.
2. Move CI off `garden run`. `ci.yml` and `bench.yml` use it to test and measure Vessel, Marrow and Sync, so a small separate script must take over first.
3. The team repo's layout and the new MCP tools, tried on one real Plasma plan with one Robot test.
4. The apps, rebuilt as Apps and Track.
5. Delete the runner, the hub and their docs. Export existing tickets and runs before this.

## Still to decide
- Is GitHub replacing the hub right? It drops a server to look after, but the apps then need GitHub and refresh by polling.
- Should Robot tests live in the team repo, as above, or beside each product's code? Central is easier to share; beside the code keeps test and code in one PR.
- Is approving by merging fine, or do you want an Approve button in the apps? That would be their only write.
- Are speed limits really going, or should a benchmark result be allowed as evidence for a gate?
