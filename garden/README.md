# Garden

Our software factory: a native macOS and iOS app, built with [Plasma](../plasma/README.md), that verifies the **end-to-end behavior** and **performance** of the software we're producing, and holds it to guardrails we set.

Garden isn't tied to this workspace. Here it verifies a container runtime against competing runtimes. The same app would verify an online store with checkout-speed limits, or a backend API with latency and error budgets.

Garden is **step 2** of the [workspace plan](../README.md).

Why the name: a garden is many different plants tended into one healthy whole, as good software is many parts tested and tuned together.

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
| Sync between instances, later | `distribution` (this workspace, shared with Vessel and Bank) |
| HTTP, JSON, TOML, SQLite, key-value storage, model checking | Blood's first-party packages: `http`, `std.json`, `toml`, `bsqlite`, `kv`, `verify` |

No third-party Blood packages and no linked C libraries beyond what Plasma's renderer needs on Apple platforms. The tools Garden orchestrates (Lima, QEMU, Xcode, Playwright, k6) run as separate processes inside environments; Garden never links them.

Runs are isolated from each other and from the machine:

- **A fresh environment per run.** Each scenario or benchmark gets a new container or VM, torn down afterwards, so one run can't leave state behind for the next.
- **Garden itself runs in a container** (except the Mac and iOS apps), with only the access it needs: the container runtime socket, the VM tool and its own data directory.
- **Package capabilities split the risky parts.** Parsing `garden.toml`, test output and other instances' records happens in `caps: []` code. Only `garden.runner` can start processes, and only `garden.sync` and `garden.server` can use the network.

## Many instances, shared results

Every developer machine can run its own Garden. Instances share their results with each other, and every result says exactly where and how it was produced.

### Run records

Each run produces one **run record**: an immutable bundle identified by the SHA-256 digest of its contents.

| Part | Contents |
|---|---|
| **What ran** | Product, candidate commit, the digest of the `garden.toml` used, scenario or load profile, baseline |
| **Result** | Pass or fail per scenario, every metric with its raw samples and confidence intervals, guardrail verdicts |
| **Where it ran** | Instance ID and name ("joe-mbp"), who started it, machine fingerprint: CPU model and core count, memory, OS and kernel version, power source, thermal state |
| **Environment** | Kind (container, Lima VM, QEMU, simulator), its image digest, its CPU and memory limits, the measured noise floor |
| **Tools** | Versions of Blood, Garden, Xcode, Lima, QEMU and anything else involved |
| **Artifacts** | Logs, screenshots, traces, replay tokens, stored as separate blobs and referenced by digest |

Records are never edited. A re-run is a new record pointing at the same candidate, so history can't be rewritten by accident.

### Sharing

Because records are immutable and named by their digest, sharing them never conflicts: two instances simply exchange the records the other is missing, like git exchanging objects.

```
   joe-mbp ◀──────▶ joe-mini ◀──────▶ bench-01 (dedicated benchmark machine)
      ▲                                   ▲
      └───────────── ci-runner ───────────┘

   every instance: local store + full or partial copy of everyone's records
```

- **Any instance can sync with any other.** There's no special server: an always-on machine can act as a hub simply by running Garden and being in everyone's peer list.
- **Each instance keeps a local copy**, so the app works offline and queries are fast. The searchable history in `bsqlite` is built from the records and can be rebuilt at any time.
- **Partial copies are fine.** A laptop can keep every record's summary but fetch large artifacts, such as raw samples and screenshots, only when someone opens them.
- **Later, Bank becomes a hub too.** Run records can be stored in Bank as OCI artifacts attached to the image they tested, so a container image and the evidence that it's good live side by side.

### Comparing results across machines

- **Pass or fail counts from anywhere.** An end-to-end scenario that fails on any instance fails.
- **Performance only compares like with like.** Garden groups metrics by machine fingerprint and environment. A guardrail names which machines count for release gates, such as "only `bench-01`", so a laptop on battery can't fail or pass a release.
- **Every chart shows where its numbers came from**, and mixing machines in one comparison is refused unless you ask for it explicitly.

### Trust and privacy

- **Peers connect over a private network** (the local network, or a VPN such as Tailscale), not the open internet, because Blood's TLS is unaudited.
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
   │ local store: run records + artifacts (`store`)            │
   └───────────────────────────────────────────────────────────┘
          │                                 ▲
          ▼ runs in                         │ syncs records with
 containers · Lima VMs · QEMU ·        other Garden instances
 Xcode + simulators (Mac host)
```

| Package | `caps` | Job |
|---|---|---|
| `garden.core` | `[]` | Products, scenarios, load profiles, guardrails, run records, the statistics and release-gate decisions. Pure, so all the logic is testable |
| `garden.runner` | `.Process`, `.Fs`, `.Clock` | Prepares environments and runs scenarios and benchmarks. Its scheduler is model-checked with `pkg/verify`: no run is counted twice, cancelled runs clean up, and a release gate never passes on partial results |
| `garden.load` | `.Net`, `.Clock` | The open-loop load generator, on io_uring where the kernel allows it |
| `garden.sync` | `.Net` | Exchanges missing run records and artifacts with peers. Model-checked: syncing in any order, with any peer going offline mid-transfer, ends with every peer holding the same records |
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
5. Run records in the shared `store` package, with full provenance.
6. `garden.sync`: two instances on different machines share records; a dedicated benchmark machine joins.
7. Garden for macOS, then Garden for iOS.
8. A sample online store with an API, verified end to end with guardrails, to prove Garden works beyond this workspace.
9. Lima, QEMU and conformance environments as Vessel, Marrow and Bank start.
