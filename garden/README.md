# Garden

Our software factory: a native macOS and iOS app, built with [Plasma](../plasma/README.md), that verifies the **end-to-end behavior** and **performance** of the software we're producing, and holds it to guardrails we set.

Garden isn't tied to this workspace. Here it verifies a container runtime against competing runtimes. The same app would verify an online store with checkout-speed limits, or a backend API with latency and error budgets.

Garden is **step 2** of the [workspace plan](../README.md).

Why the name: a garden is many different plants tended into one healthy whole, as good software is many parts tested and tuned together.

![Garden for Mac](../docs/shots/garden-mac-dark.png)

## What exists

The apps have three main views, as a switch in the Mac's toolbar and as tabs on an iPhone:

- **Tickets**, without a sidebar: every ticket and the gates it has passed.
- **Tests**, with a sidebar grouped by application, scenario and use case, and a Run button.
- **Releases**: which applications are ready, with their benchmarks and guardrails.

What must work has three levels, in the sidebar and in the data:

| Level | Meaning | Example |
|---|---|---|
| **Application** | Something we ship. It can be built on others | Marrow, built on Vessel |
| **Scenario** | One of its overarching features | Contain a program |
| **Use case** | One thing that must work, with the command that proves it | A container can't mount |

A use case is *passing*, *failing*, *not run yet* or *without a test*. An application is **feature complete** when every use case passes, and so do those of everything it is built on. So a missing test holds back an application just as a failing one does, and what we know is missing is in the list rather than in someone's head.

**Ready to release** is the stricter question for one run: every test passed and every performance guardrail held. A guardrail holds only if its whole 95% interval is on the right side.

[`catalog.toml`](../catalog.toml) holds what Garden shows, and [`checks.toml`](../checks.toml) the full list of tests that CI runs. Benchmarks and guardrails are in each application's own file, such as [`vessel/garden.toml`](../vessel/garden.toml).

### Tickets and gates

A **ticket** holds one or more use cases, from any application. It is ready to merge when it has passed every **gate**. An application that names none of its own gets five:

| Gate | Passes when |
|---|---|
| Ticket AC defined | The ticket has acceptance criteria |
| E2E test written | Every use case has a test |
| E2E test passed | The newest run of every use case passed |
| Screenshots in ticket | It lists at least one screenshot |
| Screenshots in PR | The pull request shows a picture |

Garden works all of them out; there is no way to tick one. An application's own `[[app.gate]]`s replace these, and a gate can be any command. `garden ticket ID` ends with 0 only if the ticket is ready, but GitHub doesn't ask by itself yet.

### For agents

Garden is meant to be driven by agents, over MCP. [`.mcp.json`](../.mcp.json) offers it to any agent that opens this folder; elsewhere, run `garden mcp` in a folder with a `catalog.toml`.

| Tool | Does |
|---|---|
| `status`, `show` | How far everything is, and why something isn't finished |
| `save_app`, `save_scenario` | Adds or changes applications, scenarios and use cases. What a call leaves out stays |
| `tickets`, `show_ticket`, `save_ticket` | Tickets, and what is left before each may be merged |
| `check_ticket` | Looks at the pull request and runs an application's own gates |
| `rename`, `remove` | Gives anything another name or id, or takes it out |
| `run` | Runs one use case, a scenario or an application, and records the result |
| `history` | Past runs: when, where, which version and what failed |

A change that would break the catalogue, such as applications that need each other, is refused with the reason. Several agents can work at once. `run` starts the commands in the catalogue, so only connect agents you would let use a shell.

### For people

```sh
garden status                      # how far every application is
garden show plasma/production      # one scenario and its use cases
garden run plasma/production/docs  # one test
garden run plasma                  # everything, with its benchmarks
garden tickets                     # what may be merged, and what is left
garden work                        # runs what the apps ask for
garden join LINK                   # shares all of it with a team
```

The Mac app shows the same database, `~/.garden/garden.db`. Its Run button leaves a request that `garden work`, started in the project's folder, carries out: a sandboxed app may not start programs. On an iPhone that has joined a team, Run does the same through the hub.

### With a team

[`hub/hub.sh`](hub/hub.sh) runs a hub: [Sync](../sync/README.md) and Postgres in two containers, on an address that only your devices can reach. `hub.sh link NAME` prints a link that lets one more device in, after it asks. Then every device has the same runs, tickets and catalogue, and offline ones catch up. `e2e/hub.sh` tests this against a hub of its own.

An application whose tests need a special place names a `runner`, such as `sh vessel/bench.sh`. It prepares the place, runs `garden run --here` in it with the arguments it was given, and leaves the record in `target/records/ID.json`.

### Changing names

| To change | Do |
|---|---|
| What people read | The MCP's `rename`, with a `name` |
| An id | The same, with an `id`. The old id is remembered, so history and old paths still work |
| The app's own name | One line in [`app/name.blood`](app/name.blood) |
| Folders, packages, programs and docs too | `sh tools/rename.sh sync relay`, then read the diff |

`sh tools/rename.sh --check` renames all five applications in a copy and compiles the result. CI runs it, so this keeps working. The bundle identifier, `com.joebad.garden`, is the one name that is fixed once the app is on TestFlight; nobody sees it.

### Not yet

The load generator, environments, fixtures, comparing with our own last release, milestones, starting runs from an iPhone, and notifications. The rest of this page is the original design. Its examples show that design, not today's file format.

## Concepts

| Term | Meaning |
|---|---|
| **Product** | One thing under test: Vessel, an online store, an API |
| **Candidate** | A build being verified: a commit or a pull request |
| **Environment** | Where tests run: a container, a Linux VM, QEMU, an iOS simulator, or a dedicated benchmark machine |
| **Fixtures** | Test data: a product catalog, seeded users, a set of container images |
| **Scenario** | An end-to-end test: one journey through the product, such as browse → add to cart → checkout |
| **Load profile** | The traffic a benchmark applies: steady, a sudden spike, sustained overload |
| **Metric** | A measured result: latency percentiles, throughput, error rate, memory, start time |
| **Guardrail** | A limit a metric must stay within, either absolute or relative to a baseline |
| **Baseline** | What a candidate is compared with: a competing product, or our own last release |
| **Release gate** | The decision that a candidate is ready: every guardrail holds and every scenario passes |
| **History** | Every metric over time, with trends and the candidate that changed each one |
| **Milestone** | A set of release goals with a target date, synced with GitHub milestones |

## Describing a product

Each product keeps one `garden.toml` in its own repository. The format doesn't care what language the product is written in.

### Example: Vessel, a container runtime

```toml
[product]
name = "vessel"

[[environment]]
name = "linux"
kind = "lima"                 # Linux VM on the Mac
image = "garden/vessel-test"

[fixtures]
images = ["alpine:3.21", "nginx:1.27"]

[[scenario]]
name = "run-alpine"
run = ["vessel pull alpine:3.21", "vessel run alpine:3.21 echo hi"]
expect_output = "hi"

[[load]]
name = "start-storm"
parallel = 200                # 200 containers started at once
repeat = 20

[[baseline]]
name = "crun"
run = ["crun run --bundle ./bundle bench"]

[[guardrail]]
metric = "start_latency.p99"
under = "50ms"
during = "start-storm"

[[guardrail]]
metric = "start_latency.p50"
within = "10%"
of = "crun"                   # no more than 10% slower than crun
```

### Example: an online store

```toml
[product]
name = "shop"

[fixtures]
seed = "scripts/seed-catalog.sh"

[[scenario]]
name = "checkout"
driver = "playwright"         # browser tests in a container
script = "e2e/checkout.spec.ts"

[[load]]
name = "holiday-rush"
target = "POST /api/orders"
rate = "500/s"
ramp = "2m"
hold = "10m"

[[guardrail]]
metric = "checkout.p95"
under = "300ms"
during = "holiday-rush"

[[guardrail]]
metric = "errors.rate"
under = "0.1%"

[[guardrail]]
metric = "home.largest_contentful_paint"
under = "2.5s"

[[baseline]]
name = "last-release"         # catch regressions against what's live
```

## Trustworthy performance numbers

A guardrail is only useful if it doesn't fail on noise or pass on luck. Garden's benchmark engine is built around that:

- **Interleaved runs.** The candidate and its baseline run alternately on the same machine (A, B, A, B), never one block then the other, so drift in temperature or background load hits both equally. This is also how Blood's own `blood profile --against` compares programs.
- **Warm-up, then many samples.** Results come with confidence intervals, not single numbers.
- **A known noise floor.** Each environment measures its own run-to-run variation. A guardrail fails only when a change is clearly larger than that noise, and Garden reports how sure it is.
- **Quiet, pinned machines for benchmarks.** Fixed CPU frequency, nothing else running, and the load generator on separate cores or a separate machine from the product under test.
- **Open-loop load.** Garden's built-in load generator sends requests on a fixed schedule whether or not earlier ones have finished. Load tools that wait for each reply before sending the next quietly hide slow responses (a problem known as coordinated omission). Blood's own `ingress` benchmark uses the same approach.
- **Bring your own tools.** Garden can also drive k6, wrk2, Playwright or a product's own test suite, as long as it can read their results.

## Everything else Garden does

- **End-to-end runs across every environment**: containers, Linux VMs (Lima), QEMU boots (checking the serial console), Mac UI tests and iOS simulators (`xcodebuild`, `simctl`).
- **One-click replay.** Blood's property tests and simulations print a replay token for each failure. Garden stores it, so a random failure from last week reproduces exactly.
- **Flaky-test and regression tracking.** Failures that don't reproduce on replay are flagged as flaky instead of silently retried. Regressions are traced to the candidate that introduced them.
- **Numbers with receipts.** Every figure a README quotes links to the Garden run that produced it.
- **Milestones.** Remaining work shown as open GitHub issues plus guardrails that don't hold yet, per milestone. GitHub stays the source of truth.

## Dependencies and isolation

Garden depends on as little as possible, and only on code we control or Blood ships:

| Garden uses | From |
|---|---|
| The interface | [Plasma](../plasma/README.md) (this workspace) |
| Content-addressed storage for run records and artifacts | `store` (this workspace, shared with Vessel and Bank) |
| Offline-first sync with the team, through Postgres | [Sync](../sync/README.md), our Blood port of PowerSync (this workspace) |
| HTTP, JSON, TOML, SQLite, Postgres, key-value storage, model checking | Blood's first-party packages: `http`, `std.json`, `toml`, `bsqlite`, `pg`, `kv`, `verify` |

No third-party Blood packages and no linked C libraries beyond what Plasma's renderer needs on Apple platforms. Postgres is the one outside service, and only teams need it: a single Garden works entirely on its own. The tools Garden orchestrates (Lima, QEMU, Xcode, Playwright, k6) run as separate processes inside environments; Garden never links them.

Runs are isolated from each other and from the machine:

- **A fresh environment per run.** Each scenario or benchmark gets a new container or VM, torn down afterwards, so one run can't leave state behind for the next.
- **Garden itself runs in a container** (except the Mac and iOS apps), with only the access it needs: the container runtime socket, the VM tool and its own data directory.
- **Package capabilities split the risky parts.** Parsing `garden.toml`, test output and other instances' records happens in `caps: []` code. Only `garden.runner` can start processes, and only `garden.sync` and `garden.server` can use the network.

## Many instances, shared results

Every developer machine can run its own Garden. Each one works fully offline, syncs with the rest of the team when it can, and every result says exactly where and how it was produced.

### Run records

Each run produces one **run record**: an immutable bundle identified by the SHA-256 digest of its contents.

| Part | Contents |
|---|---|
| **What ran** | Product, candidate commit, the digest of the `garden.toml` used, scenario or load profile, baseline |
| **Result** | Pass or fail per scenario, every metric with its raw samples and confidence intervals, guardrail verdicts |
| **Where it ran** | Instance ID and name ("joe-mbp"), who started it, machine fingerprint: CPU model and core count, memory, OS and kernel version, power source, thermal state |
| **Environment** | Kind (container, Lima VM, QEMU, simulator), its image digest, its CPU and memory limits, the measured noise floor |
| **Tools** | Versions of Blood, Garden, Xcode, Lima, QEMU and anything else involved |
| **Artifacts** | Logs, screenshots, traces, replay tokens, raw samples, stored as separate files and referenced by digest |

Records are rows in Garden's local SQLite database, and they're never edited. A re-run is a new record pointing at the same candidate, so history can't be rewritten by accident.

### Offline-first team sync

Garden uses [Sync](../sync/README.md), our Blood port of PowerSync, with a team Postgres database as the shared source of truth.

```
   joe-mbp        joe-mini       bench-01        ci-runner
   (offline OK)                  (benchmarks)
   local SQLite   local SQLite   local SQLite    local SQLite
       │              │              │               │
       └──────────────┴──────┬───────┴───────────────┘
              uploads ▲      │      ▼ streams changes
   ┌─────────────────────────┴──────────────────────────────┐
   │ team hub (containers, on any always-on machine)        │
   │ Garden backend: validates uploads, stores artifacts    │
   │ Sync service: Postgres changes → buckets → instances   │
   │ Postgres: the team's source of truth                   │
   └────────────────────────────────────────────────────────┘
```

- **Everything works offline.** The Mac and iOS apps read and write only the instance's local SQLite database. Runs, history and comparisons work on a plane.
- **New results go up when the instance is online.** Each new run record waits in the upload queue until the instance can reach the team hub. The Garden backend validates it and writes it to Postgres.
- **Everyone's results come down automatically.** The sync service streams new rows from Postgres to every instance, and an instance shows a sync only once it has arrived complete and verified.
- **Run records can't conflict**, since they're never edited. The few things that can change, such as marking a test as flaky or editing a guardrail, are decided by the Garden backend, and its answer syncs back to everyone.
- **Sync rules decide what each instance gets.** A laptop can sync only the products its owner works on, and only summaries of older runs.
- **Large artifacts sync on demand.** Logs, screenshots and raw samples stay out of Postgres. They upload to the hub's file storage and download only when someone opens them.
- **The hub is just containers.** Postgres, the sync service and the Garden backend run as containers on any always-on machine. A single developer needs no hub at all.

### Comparing results across machines

- **Pass or fail counts from anywhere.** An end-to-end scenario that fails on any instance fails.
- **Performance only compares like with like.** Garden groups metrics by machine fingerprint and environment. A guardrail names which machines count for release gates, such as "only `bench-01`", so a laptop on battery can't fail or pass a release.
- **Every chart shows where its numbers came from**, and mixing machines in one comparison is refused unless you ask for it explicitly.

### Trust and privacy

- **Instances reach the team hub over a private network** (the local network, or a VPN such as Tailscale), or through a TLS-terminating proxy, because Blood's TLS is unaudited.
- **Each instance authenticates with its own token**, issued by the hub, so a lost laptop can be cut off without affecting anyone else.
- **Records will be signed by the instance that produced them**, so a record can't be passed off as coming from another machine. Blood's cryptography is also unaudited, so until it is, signatures catch mistakes, not attackers.
- **Instance names are chosen, not detected**, and hostnames, user names and paths are left out of records unless an instance opts in.

## Architecture

```
  Garden for macOS (Plasma)        Garden for iOS (Plasma)
  the control room: products,      companion: release status,
  metrics, guardrails, history     failure alerts, approvals
          │                                 │
          └──────────┬──────────────────────┘
                     ▼ API defined once with @derive(http.Api)
   ┌───────────────────────────────────────────────────────────┐
   │ Garden instance (container image `garden`)                │
   │ garden.server · garden.runner · garden.load · garden.sync │
   │ local SQLite (records) + artifact files (`store`)         │
   └───────────────────────────────────────────────────────────┘
          │                                 ▲
          ▼ runs in                         │ syncs with the team hub
 containers · Lima VMs · QEMU ·        (Sync + Postgres)
 Xcode + simulators (Mac host)
```

| Package | `caps` | Job |
|---|---|---|
| `garden.core` | `[]` | Products, scenarios, load profiles, guardrails, run records, the statistics and release-gate decisions. Pure, so all the logic is testable |
| `garden.runner` | `.Process`, `.Fs`, `.Clock` | Prepares environments and runs scenarios and benchmarks. Its scheduler is model-checked with `pkg/verify`: no run is counted twice, cancelled runs clean up, and a release gate never passes on partial results |
| `garden.load` | `.Net`, `.Clock` | The open-loop load generator, on io_uring where the kernel allows it |
| `garden.sync` | `.Net`, `.Db` | Garden's sync rules and upload handling, on top of the Sync client |
| `garden.backend` | `.Net`, `.Db`, `.Fs` | Runs on the team hub: validates uploads, writes them to Postgres, stores artifacts |
| `garden.server` | `.Net`, `.Db` | The API the apps use, and the searchable history (in `bsqlite`) |
| `garden.app` | via Plasma | The macOS and iOS apps, written only in Blood |

Garden talks to GitHub (for milestones) only through the `gh` command-line tool, so no credentials pass through Blood's TLS.

## Bootstrapping

Garden needs Plasma for its interface, and Plasma needs testing. So Garden starts as a **command-line tool** in Phase 0: `garden check` runs the workspace's checks in containers and records the results. It gains the Mac app once Plasma can render one, and the iOS app after Plasma's iOS renderer lands.

## Milestones

1. `garden` command-line tool: runs `blood check`, `blood lint` and `blood test` in `blood-toolchain` and records each run.
2. `garden.toml` and the runner: scenarios and guardrails for Plasma and Garden itself.
3. The benchmark engine: interleaved runs, noise floors, confidence intervals, baselines.
4. `garden.load`, the open-loop load generator.
5. Run records with full provenance, in local SQLite, with artifacts in the shared `store` package.
6. Team sync through Sync and Postgres: three instances on different machines, one of them offline for days, end up with identical history; a dedicated benchmark machine joins.
7. Garden for macOS, then Garden for iOS.
8. A sample online store with an API, verified end to end with guardrails, to prove Garden works beyond this workspace.
9. Lima, QEMU and conformance environments as Vessel, Marrow and Bank start.
