# Garden

Our software factory: a native macOS and iOS app, built with [Plasma](../plasma/README.md), that verifies the **end-to-end behavior** and **performance** of the software we're producing, and holds it to guardrails we set.

Garden isn't tied to this workspace. Here it verifies a container runtime against competing runtimes. The same app would verify an online store with checkout-speed limits, or a backend API with latency and error budgets.

Garden is **step 2** of the [workspace plan](../README.md).

Why the name: a garden is many different plants tended into one healthy whole, as good software is many parts tested and tuned together.

## The vocabulary

Garden's concepts are gardening-themed. Each one has a plain meaning, and the app and docs show both.

| Garden term | Plain meaning |
|---|---|
| **Bed** | One product under test: Vessel, an online store, an API |
| **Seedling** | A candidate build being verified: a commit or a pull request |
| **Greenhouse** | A controlled environment to run in: a container, a Linux VM, QEMU, an iOS simulator, or a dedicated benchmark machine |
| **Soil** | Test data and fixtures: a product catalog, seeded users, a container image set |
| **Path** | An end-to-end scenario: one journey through the product, such as browse → add to cart → checkout |
| **Weather** | A load profile: steady traffic, a sudden spike, a sustained storm |
| **Yield** | A measured result: latency percentiles, throughput, error rate, memory, start time |
| **Trellis** | A guardrail: a limit a yield must stay within, either absolute or relative to a companion |
| **Companion** | A comparison baseline: a competing product, or our own last release |
| **Weeds** | Regressions and flaky tests |
| **Harvest** | A release decision: a seedling whose trellises all hold |
| **Almanac** | The history of every yield over time, with trends |
| **Season** | A milestone: a set of harvest goals with a target date, synced with GitHub milestones |

## Describing a product

Each product keeps one `garden.toml` in its own repository. The format doesn't care what language the product is written in.

### Example: Vessel, a container runtime

```toml
[bed]
name = "vessel"

[[greenhouse]]
name = "linux"
kind = "lima"                 # Linux VM on the Mac
image = "garden/vessel-test"

[soil]
images = ["alpine:3.21", "nginx:1.27"]

[[path]]
name = "run-alpine"
run = ["vessel pull alpine:3.21", "vessel run alpine:3.21 echo hi"]
expect_output = "hi"

[[weather]]
name = "start-storm"
parallel = 200                # 200 containers started at once
repeat = 20

[[companion]]
name = "crun"
run = ["crun run --bundle ./bundle bench"]

[[trellis]]
yield = "start_latency.p99"
under = "50ms"
during = "start-storm"

[[trellis]]
yield = "start_latency.p50"
within = "10%"
of = "crun"                   # no more than 10% slower than crun
```

### Example: an online store

```toml
[bed]
name = "shop"

[soil]
seed = "scripts/seed-catalog.sh"

[[path]]
name = "checkout"
driver = "playwright"         # browser tests in a container
script = "e2e/checkout.spec.ts"

[[weather]]
name = "holiday-rush"
target = "POST /api/orders"
rate = "500/s"
ramp = "2m"
hold = "10m"

[[trellis]]
yield = "checkout.p95"
under = "300ms"
during = "holiday-rush"

[[trellis]]
yield = "errors.rate"
under = "0.1%"

[[trellis]]
yield = "home.largest_contentful_paint"
under = "2.5s"

[[companion]]
name = "last-release"         # catch regressions against what's live
```

## Trustworthy performance numbers

A guardrail is only useful if it doesn't fail on noise or pass on luck. Garden's benchmark engine is built around that:

- **Interleaved runs.** Seedling and companion run alternately on the same machine (A, B, A, B), never one block then the other, so drift in temperature or background load hits both equally. This is also how Blood's own `blood profile --against` compares programs.
- **Warm-up, then many samples.** Results come with confidence intervals, not single numbers.
- **A known noise floor.** Each greenhouse measures its own run-to-run variation. A trellis fails only when a change is clearly larger than that noise, and Garden reports how sure it is.
- **Quiet, pinned machines for benchmarks.** Fixed CPU frequency, nothing else running, and the load generator on separate cores or a separate machine from the product under test.
- **Open-loop load.** Garden's built-in load generator sends requests on a fixed schedule whether or not earlier ones have finished. Load tools that wait for each reply before sending the next quietly hide slow responses (a problem known as coordinated omission). Blood's own `ingress` benchmark uses the same approach.
- **Bring your own tools.** Garden can also drive k6, wrk2, Playwright or a product's own test suite, as long as it can read their results.

## Everything else Garden does

- **End-to-end runs across every greenhouse**: containers, Linux VMs (Lima), QEMU boots (checking the serial console), Mac UI tests and iOS simulators (`xcodebuild`, `simctl`).
- **One-click replay.** Blood's property tests and simulations print a replay token for each failure. Garden stores it, so a random failure from last week reproduces exactly.
- **Weeding.** Failures that don't reproduce on replay are flagged as flaky instead of silently retried. Regressions are traced to the seedling that introduced them.
- **Numbers with receipts.** Every figure a README quotes links to the Garden run that produced it.
- **Seasons.** Remaining work shown as open GitHub issues plus trellises that don't hold yet, per milestone. GitHub stays the source of truth.

## Architecture

```
  Garden for macOS (Plasma)        Garden for iOS (Plasma)
  the control room: beds,          companion: harvest status,
  yields, trellises, almanac       failure alerts, approvals
          │                                 │
          └──────────┬──────────────────────┘
                     ▼ API defined once with @derive(http.Api)
            container image `garden`
   garden.server · garden.runner · garden.weather (load generator)
                     │
    ┌────────────────┼──────────────────┬───────────────────┐
    ▼                ▼                  ▼                   ▼
 containers     Lima VMs (Linux)    QEMU               Xcode + simulators
                                                       (on the Mac host)
```

| Package | `caps` | Job |
|---|---|---|
| `garden.core` | `[]` | Beds, paths, weather, trellises, the statistics and harvest decisions. Pure, so all the logic is testable |
| `garden.runner` | `.Process`, `.Fs`, `.Clock` | Prepares greenhouses and runs paths and benchmarks. Its scheduler is model-checked with `pkg/verify`: no run is counted twice, cancelled runs clean up, and a harvest never passes on partial results |
| `garden.weather` | `.Net`, `.Clock` | The open-loop load generator, on io_uring where the kernel allows it |
| `garden.server` | `.Net`, `.Db` | The API and the almanac (history in `bsqlite`) |
| `garden.app` | via Plasma | The macOS and iOS apps, written only in Blood |

**Credentials stay out of Blood's TLS.** Blood's TLS is unaudited, so Garden talks to GitHub through the `gh` command-line tool, and the iOS app reaches the server over the local network or a private VPN such as Tailscale, not the open internet.

## Bootstrapping

Garden needs Plasma for its interface, and Plasma needs testing. So Garden starts as a **command-line tool** in Phase 0: `garden check` runs the workspace's checks in containers and records the results. It gains the Mac app once Plasma can render one, and the iOS app after Plasma's iOS renderer lands.

## Milestones

1. `garden` command-line tool: runs `blood check`, `blood lint` and `blood test` in `blood-toolchain` and records history.
2. `garden.toml` and the runner: paths and trellises for Plasma and Garden itself.
3. The benchmark engine: interleaved runs, noise floors, confidence intervals, companions.
4. `garden.weather`, the open-loop load generator.
5. Garden for macOS, then Garden for iOS.
6. A sample online store with an API, verified end to end with trellises, to prove Garden works beyond this workspace.
7. Lima, QEMU and conformance greenhouses as Vessel, Marrow and Bank start.
