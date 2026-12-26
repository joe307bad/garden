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

## Architecture

```
  Garden for macOS (Plasma)        Garden for iOS (Plasma)
  the control room: products,      companion: release status,
  metrics, guardrails, history     failure alerts, approvals
          │                                 │
          └──────────┬──────────────────────┘
                     ▼ API defined once with @derive(http.Api)
            container image `garden`
   garden.server · garden.runner · garden.load (load generator)
                     │
    ┌────────────────┼──────────────────┬───────────────────┐
    ▼                ▼                  ▼                   ▼
 containers     Lima VMs (Linux)    QEMU               Xcode + simulators
                                                       (on the Mac host)
```

| Package | `caps` | Job |
|---|---|---|
| `garden.core` | `[]` | Products, scenarios, load profiles, guardrails, the statistics and release-gate decisions. Pure, so all the logic is testable |
| `garden.runner` | `.Process`, `.Fs`, `.Clock` | Prepares environments and runs scenarios and benchmarks. Its scheduler is model-checked with `pkg/verify`: no run is counted twice, cancelled runs clean up, and a release gate never passes on partial results |
| `garden.load` | `.Net`, `.Clock` | The open-loop load generator, on io_uring where the kernel allows it |
| `garden.server` | `.Net`, `.Db` | The API and the run history (in `bsqlite`) |
| `garden.app` | via Plasma | The macOS and iOS apps, written only in Blood |

**Credentials stay out of Blood's TLS.** Blood's TLS is unaudited, so Garden talks to GitHub through the `gh` command-line tool, and the iOS app reaches the server over the local network or a private VPN such as Tailscale, not the open internet.

## Bootstrapping

Garden needs Plasma for its interface, and Plasma needs testing. So Garden starts as a **command-line tool** in Phase 0: `garden check` runs the workspace's checks in containers and records the results. It gains the Mac app once Plasma can render one, and the iOS app after Plasma's iOS renderer lands.

## Milestones

1. `garden` command-line tool: runs `blood check`, `blood lint` and `blood test` in `blood-toolchain` and records history.
2. `garden.toml` and the runner: scenarios and guardrails for Plasma and Garden itself.
3. The benchmark engine: interleaved runs, noise floors, confidence intervals, baselines.
4. `garden.load`, the open-loop load generator.
5. Garden for macOS, then Garden for iOS.
6. A sample online store with an API, verified end to end with guardrails, to prove Garden works beyond this workspace.
7. Lima, QEMU and conformance environments as Vessel, Marrow and Bank start.
