# Group merged tickets into a release, and test them together

## The idea

1. Tickets are merged one after another, each with its own gates, as now.
2. Somebody makes a release from those that are merged and not in one yet.
3. The regression tests and the benchmarks run once, at one commit of `main` that has them all.
4. The page says whether it is ready. Then it is published, as now, with `tools/release.sh`.

## To choose

- **What the regression tests are:** all the app's use cases but the benchmarks, or a list that people pick. Suggested: all, as a full run takes about 17 minutes side by side.
- **Whether Garden publishes:** suggested not at first. `tools/release.sh` tells Garden that a release is out, and could refuse one that isn't ready.
- **When tests fail:** take the ticket out, which needs a revert on `main`, or fix it with a new ticket in the same release. The page should make both plain.
- **Whether a ticket can be in two releases,** as when a fix goes out for an older version. Suggested: one only.
- **Mockups** of the page on both devices, to approve before it is built.

## Builds on

- `uezn9-benchmark-use-cases`: benchmarks with an accepted range, and their results over time. Needed first for the benchmark part.
- `f8ka5-old-mcp-deletes-results`: a pass on `main` counts for merged tickets (PR #25, merged).
- `tools/test.py`: the full run side by side, and the speed tests alone.
- `awmh6-results-site`: a release can be posted to its timeline.
- `d6wq4-where-tests-ran`: which machine tested it.
- `mrfx9-media-storage`: results of a release have to be kept, so they take room.
