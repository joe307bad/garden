<img src="docs/shots/icon.png" width="96" alt="">

# Garden

**Build serious software.**

The purpose of Garden is to make iterative software design with agents a fluid, reliable and observable process.

It holds the plan for each piece of work, the gates it must pass, and the evidence that it did. Agents do the work, over MCP. Garden works out the gates from test results, at the exact commit you are about to merge. You follow it in a native Mac and iPhone app.

Garden runs nothing and never takes an agent's word.

[Quick start](site/content/docs/quick-start.mdx) · [Docs](site/content/docs/index.mdx) · [Blog](site/content/blog) · [Working on Garden](CONTRIBUTING.md)

<p><img src="docs/shots/garden-mac-board.png" width="49%" alt="Garden for Mac: every ticket of a business bank with a dot for each gate: round for a person's own machine, square for a cloud agent's, crossed where it failed, hollow where nothing ran yet, and an outline around those an agent is working on"> <img src="docs/shots/garden-mac-editor.png" width="49%" alt="The Markdown editor for a ticket's plan, with the finished text beside it"></p>
<p><img src="docs/shots/garden-phone-board.png" width="16%" alt="Every ticket in Garden for iPhone, with its dots in columns: passed, failed, not run yet, and being tested now"> <img src="docs/shots/garden-phone-ticket.png" width="16%" alt="A ticket that isn't done: which gates have passed, which one failed and why"> <img src="docs/shots/garden-phone-results.png" width="16%" alt="A use case that passes: when and where its test ran, with its screenshots"> <img src="docs/shots/garden-phone-queues.png" width="16%" alt="Who is testing on which machine, how far they are, and who waits"> <img src="docs/shots/garden-phone-app.png" width="16%" alt="An application while its tests run: the agent, the machine, the commit and the test at hand"> <img src="docs/shots/garden-phone-editor.png" width="16%" alt="A ticket's plan in the Markdown editor on an iPhone"></p>

## Raising the bar

For decades the slow part of software was writing it, and quality lived in that slowness. Whoever wrote the code understood it. Whoever reviewed it read it. A team shipped about as much as it could look at.

Agents took that away. Code arrives faster than anybody can read it, in a confident voice, with a summary that says it works. You can lower the bar to keep up: skim, trust, merge. Or you can notice that if writing got cheap, so did writing tests, recording evidence and doing the work again. What was too expensive to ask for is now fair to demand of every change.

Garden is built on the second answer. It follows seven rules.

1. **Done is a fact, not a claim.** Nobody can tick a gate. There is no button and no tool for it. Whatever can be worked out from evidence shouldn't depend on somebody saying it.
2. **Evidence has an address.** Every result carries its test, its commit and its machine. Push again, and the gates open again. Strict, and the alternative is a judgement about which changes matter, made by the one who wants to be finished.
3. **Say what must work before how.** Use cases outlive code. When an agent rewrites a module in an afternoon, they are what stays the same. Ten acceptance criteria are also easier to judge than two thousand changed lines.
4. **Test what people meet.** A unit test by the agent that wrote the code often shares its misunderstanding. Gates look at end-to-end tests, and each keeps screenshots and a video, because a minute of looking tells you what no assertion can: whether this is what you meant.
5. **Make the right way the easy way.** A rule that depends on remembering fails on the busiest day. Agents don't promise not to test over each other; there is a queue. A machine isn't assumed to be ready; no turn is given until it is.
6. **People decide.** Passing every gate doesn't make a change good. Gates take away the questions a machine can answer, so the ones left are worth your time. Garden merges nothing.
7. **Say what isn't known.** A use case without a test shows as planned. A benchmark whose range crosses its limit is unsure, not passed. Garden's own gaps are on the front page of its site.

The cost is real: more tests, machines to run them on, and criteria written before code. What you get back is letting agents work without watching each one, because you know what it takes for their work to reach you. The longer version is in [Raising the bar](site/content/docs/philosophy.mdx).

## How work flows

```mermaid
flowchart LR
    plan["Plan<br/>goal, criteria, use cases"] --> build["Code and tests<br/>ordinary files"]
    build --> run["Robot runs<br/>in the machine's queue"]
    run --> evidence["Evidence<br/>output.xml, pictures, video, commit"]
    evidence --> gates["Garden works out the gates<br/>at the newest commit"]
    gates --> people["People look<br/>and decide"]
    gates -- "a gate is open" --> build
```

What must work has three levels: an **application**, its **scenarios**, and the **use cases** in each. A ticket names the use cases it changes. [Robot Framework](https://robotframework.org) tests are tied to both by tags:

```robot
A declined card is explained
    [Tags]    case:shop/checkout/pay    AC-2
```

A ticket passes these gates, unless its application has others:

| Gate | Passes when |
|---|---|
| AC written | The plan has acceptance criteria |
| Scenario written | The ticket names its use cases |
| Scenario passed | Every test of those passed, at the pull request's newest commit |
| Screenshots in the PR | Each pass has a screenshot, and the pull request shows them |

A gate can also ask for a link, a picture, or a number under or over a limit, so a benchmark is a gate like any other.

## Start

There is no release from this repository yet, so build it with [Blood](https://github.com/anomalyco/blood) 0.0.23. On a Mac with Apple silicon:

```sh
git clone https://github.com/joe307bad/garden && cd garden
sh .garden/blood.sh                                   # the pinned compiler, into ~/.garden/tools
export PATH="$HOME/.garden/tools/blood-0.0.23:$PATH"
blood pkg fetch
blood build garden.cli.main -o target/garden
```

Put `target/garden` on your `PATH`, and give your agent this:

```json
{ "mcpServers": { "garden": { "command": "garden", "args": ["mcp"] } } }
```

Then ask it: "Plan a ticket for paying by card in Garden, and bring it through its gates." The [quick start](site/content/docs/quick-start.mdx) goes through what happens.

## Architecture

```mermaid
flowchart TB
    subgraph machine["One machine"]
        agent["An agent"] <-- MCP --> cli["garden mcp<br/>(garden.cli)"]
        mac["Garden for Mac"] <--> records
        cli <--> records[("garden.records<br/>one SQLite file")]
        records <--> team["garden.team"]
        cli -. asks .-> core["garden.core<br/>gates, queue, readers"]
        mac -. asks .-> core
    end
    subgraph server["A team's server, optional"]
        serve["garden serve<br/>Sync, SQLite, pictures"] <--> keycloak["Keycloak"]
    end
    team <-- HTTPS --> serve
    serve <-- HTTPS --> others["Other Macs, iPhones and agents,<br/>each with its own database"]
    cli -- "newest commit, garden.toml" --> github["GitHub's API"]
```

Garden is about 11,000 lines of Blood. In Blood a package declares what it may touch, and the compiler refuses code that goes further.

| Package | Job | May touch |
|---|---|---|
| [`garden.core`](garden/core) | Applications, tickets, gates, the queue, and readers for `.robot`, `output.xml` and `garden.toml` | Nothing |
| [`garden.app`](garden/app) | Every screen, the same on Mac and iPhone | Nothing |
| [`garden.records`](garden/records) | What this machine knows, in one SQLite file | Files, clock |
| [`garden.team`](garden/team) | Signing in, syncing, pictures, and what GitHub says | Files, network, clock, randomness |
| [`garden.cli`](garden/cli) | `garden`: MCP, commands, the server, the Robot listener | All of these, and processes |
| [`garden.mac`](garden/mac), [`garden.phone`](garden/phone) | The apps around `garden.app` | The same |

### The decisions behind it

- **Gates are a pure function.** `standings(app, ticket, tests)` has no clock, no database and no network. So the rules that matter most are the easiest to test, and the same inputs give the same answer on every device.
- **What reads untrusted files can do nothing else.** `garden.core` parses test results and project files from elsewhere. It has no capabilities, so nothing in those files can make it open a file or a connection.
- **Local first.** Everything works on one machine with no server. Changes go to the local file and are sent when they can be. An agent's call does try to send before it answers, and says whether it arrived, because a cloud machine may be gone a minute later.
- **Tests stay yours.** They are ordinary files in your repository. No tool creates or changes one, and they run without Garden.
- **Garden runs nothing of a team's.** The only commands it runs for a project are the `[[need]]` checks of the checkout an agent is already working in, never what a server sent.
- **A turn belongs to a process.** When the `garden mcp` that holds it is gone, so is the turn. A crashed agent blocks nobody.
- **One program.** The MCP server, the command line and the team's server are the same file, and the Mac app carries it inside. They can't be of different versions.
- **Native apps from one description.** [Plasma](https://github.com/joe307bad/plasma) draws each screen with Apple's own controls. There is no web view.

[Architecture](site/content/docs/architecture.mdx) follows one result all the way through, and [Security](site/content/docs/security.mdx) says what Garden doesn't protect against.

## What is in here

| Folder | Holds |
|---|---|
| [`garden/`](garden) | The packages, and the scripts to build, host and release them. Its [README](garden/README.md) goes deeper |
| [`.garden/`](.garden) | What Garden itself must do, its Robot tests and its plans |
| [`site/`](site) | The website: docs and a blog in MDX, built with [blood-web](https://github.com/anomalyco/blood-web) |
| [`tools/`](tools) | The test runner, releases and renaming |
| [`docs/`](docs) | Measurements, screenshots and older plans |
| [`toolchain/`](toolchain) | The image that builds for Linux |

## Test

```sh
blood test garden/core                        # unit tests, per package
python3 tools/test.py --out target/results    # every end-to-end test, side by side
```

No workflow runs on GitHub. The tests need a Mac with simulators, and an agent runs them through Garden.

## How far it is

Garden is young. We use it for our own work. What to know before you depend on it:

- **Tested** on macOS 26, iOS 26 and Linux, over a private network.
- **Not yet tested** on Windows, or with a server on the open internet.
- **It catches mistakes, not fraud.** An agent can forge an `output.xml`.
- **GitHub only.** Pull requests elsewhere can't be checked.

## The site

```sh
python3 site/dev.py                                                # http://localhost:8000, reloads when you save
sh site/build.sh                              # writes target/site-dist, which is published
```

The build fails on a broken link, a missing picture or an unknown component.

## Licences

What Garden is built from, and under which licences, is in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
