# Garden

Our software factory: a native macOS and iOS app, built with [Plasma](https://github.com/joe307bad/plasma), that holds the plan for each piece of work, the gates it must pass, and the evidence that it did.

Garden runs nothing. An agent does all the work: it writes the plan, writes [Robot Framework](https://robotframework.org) tests as ordinary files in the repository, runs them with its own shell, and hands Garden the results over MCP. Garden works out the gates from those files, never from the agent's word. The Mac and iPhone apps only show how it stands.

The same tools hold an online store's checkout, or a backend API, to its plans. What Garden is for and how it is put together is in the [README](../README.md) of this repository, and how to use it is in the [docs](../site/content/docs/index.mdx).

Why the name: a garden is many different plants tended into one healthy whole, as good software is many parts tested and tuned together.

## How work flows

1. **Plan.** The agent opens a ticket with `save_ticket`: the goal, what users will see, mockups, and acceptance criteria, numbered `AC-1`, `AC-2` and so on.
2. **Gates.** Each application has its own, and a ticket may add more. Without any, an application gets the usual four, below.
3. **Build and test.** The agent writes the code and the Robot tests, and runs them with `robot`.
4. **Evidence.** The agent hands in Robot's `output.xml` with `add_evidence`. Garden reads every test, tag, screenshot and video from it.
5. **Stale results.** Each result names the commit it tested. Only results from the pull request's newest commit count, so new commits reopen the test and screenshot gates. Tests run on another branch change nothing: a ticket has the tests its own commit has, and the newest results at that commit.

What must work has three levels, in the apps and in the data:

| Level | Meaning | Example |
|---|---|---|
| **Application** | Something we ship | Plasma |
| **Scenario** | One of its overarching features | Its rules hold |
| **Use case** | One thing that must work, proved by Robot tests tagged with it | Every screen passes the audit |

## Tests

Robot tests are ordinary `.robot` files in the application's tests folder. The agent adds and edits them as it does any code; no MCP tool writes one. Two kinds of tag tie a test to Garden:

- `case:APP/SCENARIO/CASE`, the use case it proves, such as `case:plasma/mac/opens`.
- `AC-1`, `AC-2` and so on, the acceptance criteria of a ticket it proves.

Garden learns which tests exist by reading the files, so nothing is registered by hand. Plasma's [`.garden/tests/tour.robot`](https://github.com/joe307bad/plasma/blob/main/.garden/tests/tour.robot) is a real example.

### A project's `.garden` folder

A project keeps what Garden reads in a `.garden` folder at the root of its repository: `.garden/garden.toml`, with the application's scenarios and use cases, and `.garden/tests/`, with the Robot tests that prove them. `.garden/plans/` has each ticket's plan as `TICKET.md`, which Garden keeps the same as the ticket's, whichever is edited. A repository with several products can have a folder for each, such as `products/till/garden.toml` with `products/till/tests/`. They change with the code in the same pull request. [Plasma's](https://github.com/joe307bad/plasma/tree/main/.garden) is the first. Its `garden.toml` begins:

```toml
[app]
id = "plasma"
name = "Plasma"

[[scenario]]
id = "production"
name = "Get Plasma production ready"

[[scenario.case]]
id = "mac"
name = "An app opens as a Mac window"
uses = ["vessel"]                       # other applications it needs
setup = ["blood build tour.mac.main"]   # done before its tests run
verify = ["A window shows within 20 seconds"]
```

The MCP's `sync_app` reads `.garden/garden.toml`, or another `file`, through GitHub's API at one commit (a branch, tag or hash; `$GITHUB_TOKEN` for a private repository) and makes the application exactly what it says. Garden keeps the commit and its message, shows them on the application's page, and from then on refuses `save_scenario`, `rename` and `remove` for that application's scenarios: they change only in the file. Its tickets and results stay where they are, driven by the MCP as before. `[[benchmark]]` and `[[guardrail]]` in the same file are for `checks`.

Every result records the commit it tested and that commit's message, from GitHub when the application is synced from there, and `check_gates` asks GitHub's API for a pull request's newest commit, so the answer doesn't depend on the machine.

### What a machine needs

`[[need]]` in `garden.toml` names what must be there before the application can be built and tested:

```toml
[[need]]
id = "blood"
name = "Blood 0.0.23"
check = "blood --version"               # works when it is there
expect = "blood 0.0.23"                 # and says this
install = "sh .garden/blood.sh"         # what gets it ready, if anything can
path = ["~/.garden/tools/blood-0.0.23"] # folders it adds to PATH
help = "Install it from https://..."    # for a person, when nothing here can
```

`diagnose` checks each one and installs what is missing. `start_run` does the same first, and gives no turn while something is missing. The application's page shows every machine under Diagnostics, and Settings > Diagnostics shows all applications at once. These commands run only from the checkout an agent works in; the copy a team shares is only shown.

### Tickets and gates

A **ticket** holds one plan, for one application, and the use cases it adds or changes. Nobody ticks a gate: `check_gates` works each one out from the plan, the Robot results and what was handed in. An application that names no gates of its own gets these:

| Gate | Passes when |
|---|---|
| AC written | The plan has acceptance criteria |
| Scenario written | The ticket names the use cases it is about |
| Scenario passed | Each of those has Robot tests, and they all passed at the pull request's newest commit |
| Screenshots in the PR | Each has a screenshot of its pass, and a link to where the pull request shows them was handed in |

Once the pull request is merged, a commit of the main branch that has it counts as well as its newest commit, so one run on `main` can bring every merged ticket through its gates.

A gate needs one kind of evidence: `criteria`, `cases`, `scenario`, `posted`, `tests`, `results`, `pictures`, `link`, `picture` (a picture handed in) or `number`. A `number` gate is one number with a limit for every ticket of the application, such as "launch to window, `under` 300 ms".

### Benchmarks

A use case can be marked as a benchmark: it says what is measured, and the range that is good. Its Robot test hands in the number, and Garden keeps every one, with its commit and its machine, so that a use case's page shows how it went over time.

- A ticket says for each benchmark it has whether it is required or optional. A required one holds the ticket back until its number is in range; an optional one is shown and holds nothing back.
- A run can have all its tests, all but the benchmarks, or only the benchmarks. Benchmarks run by themselves, when nothing else keeps the machine busy, as other work would change the numbers.
- A number is judged by the range as it is now, so a new range judges old numbers too.
- A number that was handed in with another unit than the benchmark's is shown with its own, counts as out of range and stands in no chart.
- A `garden.toml` without the mark, such as another branch's, makes it an ordinary use case, and its range is back once it is marked again.
- `show` with the path of a use case lists every number.

`garden ticket ID` ends with 0 only if the ticket is through every gate, but GitHub doesn't ask by itself.

### A queue on each machine

Two versions of one application tested at once on one machine would collide over the same installed app, ports and data. So each machine has a queue, shared by every Garden MCP on it:

- `start_run` asks for a turn to test an application at a branch and commit. It answers at once: either it is your turn, with the `robot` command that records the run, or what you wait for.
- One version of an application runs at a time. Different applications run side by side.
- An agent asks when it is ready to run tests, and keeps the turn for a short fix and a rerun. It calls `end_run` as soon as it has handed in the results, and before any longer editing; that lets the next one go.
- Given a ticket, it takes the newest commit of the ticket's branch and the checkout that has it, names the tests that haven't passed there yet, and its command runs only those. Their names are also in `tests.txt` in the run's folder, for a project with a runner of its own. A commit that doesn't exist is refused.
- While it waits, it calls `start_run` again every few minutes. One that hasn't for 10 minutes holds nobody up, and has its place again when it asks.
- The agent that has the turn is told who waits for it, whenever it calls `start_run` or `add_evidence`.
- A turn without test activity for 10 minutes passes to an agent that asks for it, and never while a run reports through Garden's listener. The one that had it is told, and its old `robot` command runs no test. If nobody asks, it stays.
- A turn ends by itself when the Garden MCP that holds it stops.

Machines never wait for each other. The queue works without the hub, and is synced so every device can show it.

### Recordings

`garden listener FILE` writes a small Robot listener, and `start_run` hands it out. It takes a video of each test where the machine can make one, and screenshots after steps that change the screen, when a test fails, at the end, and every few seconds during a long step. Pictures that look the same as the last are dropped. On a Mac it records only the windows the test opened, never the whole screen; `GARDEN_WINDOW=APP` names a window that something else started. A test without a video still counts, and says why.

## For agents

Garden is driven by agents, over MCP. [`.mcp.json`](../.mcp.json) offers it to any agent that opens this folder; elsewhere, run `garden mcp`.

| Tool | Does |
|---|---|
| `status`, `show` | Every application, ticket and queue; or one application, scenario or use case, with its tests and how they last went |
| `save_app`, `save_scenario` | Adds or changes applications, with where their project and tests live and their gates; and scenarios with their use cases |
| `rename`, `remove` | Gives anything another name or id, or takes it away |
| `tickets`, `show_ticket`, `save_ticket` | Tickets with their plans, and how far each is through its gates |
| `diagnose` | Checks what an application needs on this machine, and installs what is missing |
| `start_work`, `end_work` | Says which gate of which ticket the agent is at, and that it stopped. An outline turns around that gate's dot in Track, on every device of the team. It proves nothing and changes no gate. Tests need none of it: while they run, the outline turns for every ticket that has their use case |
| `start_run`, `end_run` | Takes and gives up a turn in this machine's queue |
| `add_evidence` | Hands in a run's folder or one `output.xml`, or a number, a picture or a link for one gate |
| `check_gates` | Finds the pull request's newest commit, reads the tests again, and works out every gate |

None of them creates, changes or runs a Robot test. What a call leaves out stays as it was, and a bad change is refused with the reason.

### Where projects and tests live

`save_app` says where an application's project and its Robot tests are, each as a git address and a folder. They can be the same repository or two. This is synced, so every agent of the team finds them. On one machine, `GARDEN_PROJECT_APP` and `GARDEN_TESTS_APP` (the id in capitals, `-` as `_`), or `~/.garden/places.toml` (or `$GARDEN_PLACES`), put them somewhere else. Those are never synced. Without a tests folder, Garden looks in `.garden/tests`.

Reading the files never loses a result. A test whose file isn't there, because the agent is on another branch or in another folder, is hidden and comes back with its file. A folder with no tests at all, where Garden knows some, is refused.

## For people

```sh
garden status                      # every application, ticket and queue
garden show plasma/mac             # one scenario and its use cases
garden tickets                     # every ticket, and how many gates it has passed
garden ticket ID                   # one ticket: its plan, gates and evidence
garden join LINK                   # shares all of it with a team
garden sync --watch                # sends and fetches until stopped
```

The apps have two sections, the same on Mac and iPhone:

- **Apps**: a sidebar of applications, their scenarios and use cases. A use case shows its newest result with its video and screenshots, its Robot test, and the tickets that touch it.
- **Track**: every ticket and how many gates it has passed, grouped by application. One line of links chooses the applications, only tickets that aren't all green, only the merged ones, and the sort. To mark a ticket as merged, click it with the right button on a Mac, or drag it to the left on an iPhone; it leaves the list for the whole team, and the same option brings it back. A ticket shows its plan, each gate as passed or not and why, and each AC with its test and screenshot. The dot of a gate about the pull request opens it in the browser.
- **A run as it goes on**: a dot sits beside the views, grey while nothing runs. While tests run it is green and ripples. It leads to the results of the use case being tested, with the test's steps as the `.robot` file has them and the one it is on, and the screenshots and video as they are made.
- **Queues**: one line for each agent that is testing. Only agents testing the same application on the same machine ever wait.

People write plans and acceptance criteria here, mark tickets as merged and manage their teams. Everything else comes from an agent, and nobody can tick a gate.

### With a team

`garden serve` is the server that a team's devices and agents share, on Linux, Windows or a Mac: one program and one folder, with Keycloak for signing in. [`server/install.sh`](server/install.sh) and `install.ps1` set both up in Docker, and `garden service install` runs it without. [Host Garden yourself](../site/content/docs/host.mdx) has it all. This version is tested on Linux and a Mac over a private network; [Windows and the internet](../.garden/plans/dzeki-windows-and-internet.md) are not. Every device then has the same applications, tickets, results and queues, and offline ones catch up. An agent's machine sets `GARDEN_SERVER`, and its first tool call answers with a link to sign in on. People are in teams, and teams in organizations, which they manage on the Teams page of Settings: [Organizations and teams](../site/content/docs/organizations.mdx). The server keeps who is where ([Sync's `teams.blood`](https://github.com/joe307bad/blood/blob/main/sync/service/teams.blood)), and every request names its team. `server.robot` and `organizations.robot` test this, and `systems.robot` tests three systems at once.

The hub before it, [`hub/hub.toml`](hub/hub.toml) on Marrow with links that hold keys, still works for devices that use it, and goes away once none does.

### Posts that anybody can read

**Promote to Post**, on a ticket or a use case, sends its result to a site of its own as a preview. Garden marks what may be private in the texts, the screenshots and the recordings: IP addresses, names of machines, e-mail addresses, home folders, tokens and keys. Each mark is hidden, covered, left out or said to be fine; an agent can be asked to look too. Only then can it be published, and then anybody can read it.

`garden posts serve --data FOLDER --address https://HOST` is that site, apart from the team's server. `garden posts allow NAME --data FOLDER` lets somebody publish there: it gives a line that they type in Settings, Posts, or after `garden posts join`. Garden can't recognise people's names or sound, so somebody always has to look.

### Changing names

| To change | Do |
|---|---|
| What people read | The MCP's `rename`, with a `name` |
| An id | The same, with an `id`. The old id is remembered, so tests tagged with it and old paths still work |
| The app's own name | One line in [`app/name.blood`](app/name.blood) |
| Folders, packages, programs and docs too | `sh tools/rename.sh garden orchard`, then read the diff |

`sh tools/rename.sh --check` tries it in a copy and compiles the result. Run it after moving files. The bundle identifier, `com.joebad.garden`, is the one name that is fixed once the app is on TestFlight; nobody sees it.

### Garden's own tests

Garden's use cases are in [`.garden/garden.toml`](../.garden/garden.toml), and every end-to-end test of it is a Robot test in [`.garden/tests`](../.garden/tests). [`tools/test.py`](../tools/test.py) runs them side by side. Unit tests are in the code. An agent runs both on a Mac through `garden mcp`, so people see them. No workflow runs on GitHub. `sh .garden/bench.sh garden` measures the Mac app against other apps; it takes over the screen while it does.

## Packages

| Package | Job |
|---|---|
| `garden.core` | Applications, tickets, gates, Robot results and the queue. `caps: []`: it reads untrusted files and can do nothing else |
| `garden.records` | What this machine knows of its team, in one SQLite file that Sync keeps in step with the hub |
| `garden.team` | Keeps a Garden in step with its team's hub, and its pictures and videos with the hub's store |
| `garden.cli` | `garden`: the MCP server, the commands for people, and the Robot listener |
| `garden.app` | The screens, the same on Mac and iPhone |
| `garden.mac`, `garden.phone` | The two apps |

## TestFlight

Garden is built with [Plasma](https://github.com/joe307bad/plasma), an ordinary Blood package fetched from its repository and pinned by `package.lock`. To move to a newer one, change the `tag` or `rev` in the `package.blood` of `app`, `mac` and `phone`, and run `blood pkg lock`. Its scripts aren't packages, so [`plasma.sh`](plasma.sh) puts the same commit into `target/plasma` and builds its window timer; Plasma bundles, signs and uploads with its `mac/bundle.sh`, `phone/bundle.sh` and `tools/testflight.sh` from there.

The Mac app from a release keeps itself up to date: each time it opens, it looks at GitHub, and a newer release takes its place and opens again within seconds. Its `garden` is inside it, so agents get the same version; put that on the PATH once:

```sh
ln -sf "/Applications/Garden.app/Contents/Helpers/Garden Updater.app/Contents/MacOS/garden" ~/.local/bin/garden
```

`garden update` does it by hand, and says why if it can't. A release is installed only if its checksum is the one GitHub gives. An agent's session that is open goes on with the version it began with until it reconnects.

A [release](https://github.com/joe307bad/garden/releases) is made on your own Mac, and no workflow runs on GitHub. Besides the Mac app it has `garden` for Linux and the Mac, the install scripts and the sums of them all, which [`tools/release-files.sh`](../tools/release-files.sh) makes; with `--push` that publishes the server's image too. `garden` for Windows isn't among them, as Blood links it only on Windows. Before a merge that changes the apps, `python3 tools/test.py --out target/results` tests them. After it, on the newest `main`:

```sh
ASC_ISSUER_ID=... APPLE_TEAM_ID=... sh tools/release.sh ~/Downloads/AuthKey_XXXXXXXXXX.p8
```

This makes `v0.0.N` on GitHub with the Mac app, and uploads build N of Garden for iPhone and Garden for Mac to TestFlight. It needs an app record in App Store Connect with **both the iOS and the macOS platform**, and an App Store Connect API key; Apple's cloud signing for distribution most likely needs the **Admin** role.

The Mac app is sandboxed, as TestFlight requires, with one exception: it may use `~/.garden`, where the command line keeps its database. Internal testing accepts that. App Store review may not, and a public release would need a shared app group instead.
