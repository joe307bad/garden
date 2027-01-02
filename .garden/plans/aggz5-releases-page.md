# Group merged tickets into a release, and test them together

## The idea

1. Tickets are merged one after another, each with its own gates, as now.
2. Somebody makes a release from those that are merged and not in one yet.
3. The regression tests and the benchmarks run once, at one commit of `main` that has them all.
4. The page says whether it is ready. Then it is published, as now, with `tools/release.sh`.

## How it works

- **The Releases page** is a fifth main page on both devices. It lists each application's releases, the newest first, and how many merged tickets are in none.
- **Making one** takes a version. It gets every merged ticket that is in no release yet; after that, tickets are taken out or added on its page. An agent does the same with `save_release`, and can name the tickets.
- **Testing one** is an agent's work: `start_run` with `release`. Garden looks whether each ticket is in the main branch's newest commit, or in another of its commits if one is named, and gives no turn if one isn't, saying which and why. The turn runs every regression test and benchmark that hasn't passed there: the tests first, and then the benchmarks with a command of their own, when nothing else runs. The page follows along.
- **In the commit** means: what GitHub merged the pull request with is in it or, for a ticket without one, its branch's newest commit.
- **Ready** means: every ticket is merged and in the commit, every regression test passed there, and every benchmark that one of its tickets requires is in range there. The page lists everything that is missing.
- **Removing one** works until it is out, as for a mistyped version. Its tickets are free again.
- **Out**: a person or an agent says so once it is published, with a link. How it stood then is kept with it, and nothing about it changes any more.

## Chosen, unless Joe says otherwise

- **The regression tests are all use cases but the benchmarks.**
- **Garden publishes nothing**, and `tools/release.sh` is as it was. That it refuses a release that isn't ready can come next.
- **When a test fails:** fix it with a new ticket and add that to the release, or take the ticket out, which needs a revert on the main branch.
- **A ticket is in one release only.**
- **An optional benchmark out of range is shown, and doesn't hold a release back.**

## Builds on

- `uezn9-benchmark-use-cases`: benchmarks with an accepted range, and their results over time. Needed first for the benchmark part.
- `f8ka5-old-mcp-deletes-results`: a pass on `main` counts for merged tickets (PR #25, merged).
- `tools/test.py`: the full run side by side, and the speed tests alone.
- `awmh6-results-site`: a release can be posted to its timeline.
- `d6wq4-where-tests-ran`: which machine tested it.
- `mrfx9-media-storage`: results of a release have to be kept, so they take room.

## How it is built

- `garden/core/releases.blood`: what a release is and how it stands, without disk or network.
- A release lies beside the recordings in the database, as benchmarks' numbers do. A Garden from before passes over it, and a server needs no change. What its test found, and that it is out, have rows of their own: a device that is behind can't undo them.
- The runs a release was tested with are kept as long as it is there: `garden.core.kept_runs`.
- `garden/cli/releases.blood`: `save_release`, `releases`, `release_out`, and what `start_run` looks at.
- `garden/app/releases.blood`: the pages.
