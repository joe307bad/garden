# Garden, down to the studs

Garden stops running things. It holds plans, the gates each plan must pass, and the evidence. An agent does all the work and writes through MCP. The Mac and iPhone apps only show progress.

## How work flows
1. **Plan:** the agent opens a ticket with a plan through MCP: the goal, what users will see, mockups, and numbered acceptance criteria (AC). The apps show it as a readable page.
2. **Gates:** each app sets its own, and a ticket may add more. The usual set: AC written, every AC has a test, every test passed, every AC has a screenshot, PR added.
3. **Build and test:** the agent writes the Robot tests with its own code editing, and runs them with its own shell.
4. **Evidence:** the agent hands Garden Robot's `output.xml` and screenshots. Garden works out the gates from those files, never from the agent's word. This catches mistakes, not a forged file.
5. **Stale results:** each result names the code commit it tested. New commits on the PR reopen the test and screenshot gates.

## Writing and rerunning tests
- **Robot tests are ordinary files in the repo.** The agent adds and edits them as it does any code. No MCP tool can create, change or delete a test, or send its text.
- **Tags tie a test to Garden:** its use case, such as `case:shop/checkout/pay`, and the criteria it proves, such as `AC-1`. Garden learns which tests exist by reading the files, so nothing is registered by hand.
- **The loop is short:** edit the file, run just that test with `robot`, fix, run again. The agent takes its turn in the machine's queue once, and keeps it for the whole loop.
- **One call reports a run:** `add_evidence` takes the path of `output.xml`, and picks up every test, tag, screenshot and video of it. Rerunning one test updates only that test; the others keep their results.
- **For the gates,** only results from the PR's newest commit count, so the agent finishes with one full run of the ticket's tests.

## A queue on each machine
- **Why:** two versions of the same app tested at once on one machine would collide over the same installed app, ports and data.
- **Each machine has its own queue**, such as one for the MacBook Pro and one for the cloud agent. Machines never wait for each other. Every Garden MCP on a machine shares its queue, so two agents on one Mac can't collide either.
- **An entry is the app and the version being tested** (branch and commit), with its ticket and agent. One version of an app runs at a time; the next waits. Different apps may run side by side, unless their tests need the whole screen, as Mac app tests do.
- **Garden still runs nothing.** The agent calls `start_run`, which answers when it is its turn or says what it is waiting for. It then runs `robot` itself, and `end_run` lets the next one go.
- **Nothing gets stuck:** if an agent stops or its MCP goes away, its turn ends by itself.
- **The queue works without the hub,** as it is local. What it holds is synced, so every device can show it.

## The apps: two sections
- **Apps:** a nested sidebar of apps, their scenarios, and each scenario's use cases. A use case shows its newest result with its video and screenshots, its Robot test, and the tickets that touch it.
- **Track:** every ticket, with how many gates it has passed. Opening one shows its plan, each gate as passed or not passed and why, and each AC with its test and screenshot.
- **Queues, at the top of Track:** one card per machine, with the app and version running now, for how long, and what waits behind it. A machine not heard from lately says so. Built from Plasma components on both Mac and iPhone; if one is missing, it is added to Plasma, not to Garden.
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
- **Recordings and screenshots** go to a file store on the hub; see below.

## Where projects and tests live
- **Team configuration:** each app says where its project and its Robot tests are, as a git address and a folder. It is synced, so every agent of the team finds them. They can be the same repo or two.
- **Local overrides:** a file or environment variables on one machine replace those places there, such as another checkout path. They are never synced.

## Garden's MCP in a headless cloud agent
- **The same `garden mcp`**, as one Linux program started beside the agent, with no app, browser or sign-in page. It runs there because it reads `output.xml` and screenshots from the agent's disk.
- **Set up by environment variables:** the hub's address, a team key kept as a secret, and any local overrides.
- **Results appear on your Mac and iPhone:** each change is sent to the hub before the tool answers, and the answer says whether it arrived. A cloud machine may vanish afterwards, so nothing may be left waiting on it.
- **Reaching the hub:** today it is only on a private network. A cloud agent needs a private link such as Tailscale, or the hub needs a public HTTPS address.
- **Limits of the cloud:** web tests run there on Linux. Tests of the Mac and iPhone apps need a Mac, so an agent on one runs those.
- **Done when** a cloud agent's test result, screenshots and video show up on both the Mac and the iPhone, with nothing done by hand.

## Recordings and screenshots
- **Automatic, and part of Garden:** Garden ships a small Robot Framework listener. `start_run` answers with the options that turn it on, so the agent runs `robot` as usual and the tests need no code for it.
- **A video of each test** wherever the machine can make one. If it can't, the test still counts, and Garden says why there is no video.
- **Screenshots at moments that matter:** after a step that changes the screen, when a test fails, at the end, and every few seconds during a long step. Pictures that look the same as the last one are dropped.
- **Tests can still take their own,** and those tagged with an AC are what the screenshot gate looks at.
- **How:** web tests through Robot's Browser library (Playwright), which also works headless in the cloud. Mac and iPhone tests through AppiumLibrary; a Mac first has to allow screen recording. Appium on one Plasma screen gets tried first, as it is the riskiest part.
- **Viewed in Garden:** a run has a page with its video and its screenshots in order, each with the step it belongs to. It opens from the use case, the ticket's AC and the queue.
- **Where they are kept:** videos are too big to sync as rows, so the hub gets a file store, kept apart by team. Results and small pictures sync at once; a video loads when opened. The newest run of each test and any run a ticket relies on are kept, and older ones are deleted.
- **What Plasma lacks:** its `Image` draws only built-in symbols. It needs a picture and a video component, on Mac and iPhone.
- **Take care:** a recording shows whatever is on screen, so tests use made-up accounts and data.

## What goes
- `garden work`, `run`, `ask`, `doctor`, the Run button, Diagnostics and Releases, the built-in benchmarks and limits, and the hub's worker.
- MCP becomes: `status`, `show`, `save_app` (with its places and gates), `save_scenario`, `rename`, `remove`, `tickets`, `show_ticket`, `save_ticket` (with its plan), `start_run`, `end_run`, `add_evidence`, `check_gates`. None of them touches a Robot file.

## Order of PRs
1. This plan, as `docs/plans/garden-studs.md` in `joe307bad/blood`.
2. Move CI off `garden run`. `ci.yml` and `bench.yml` use it to test and measure Vessel, Marrow and Sync, so a small separate script must take over first.
3. Team configuration, local overrides, the queue, what the hub syncs, and the new MCP tools, tried on one real Plasma plan with one Robot test, then from a headless cloud agent.
4. The listener that records runs, and the hub's file store.
5. Picture and video components in Plasma, then the apps, rebuilt as Apps and Track, with the queues and recordings.
6. Delete the runner, the worker and their docs. Existing tickets are carried over first.

## Decided
- The hub, teams and syncing stay. The apps don't need GitHub.
- Each app's team configuration says where its project and tests live, with local overrides.
- The apps have no actions. A plan needs no approval step; a PR being added is one of the gates.
- Runs are recorded by themselves where possible, with screenshots along the way, all viewable in Garden.
- Benchmarks are generic gates, different for each type of project.
- Agents edit Robot tests as code, never through MCP.
- Each machine has its own queue, shown in the apps, so two versions of one app are never tested at once there.
- The MCP server also runs headless for cloud agents, and their results sync to the Mac and iPhone apps.
