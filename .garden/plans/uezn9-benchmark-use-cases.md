# Benchmark use cases

## What there is already

- A ticket can have a gate with a `number` and a limit, `under` or `over`. It belongs to one ticket, keeps only its last number, and has no chart.
- Garden's speed tests are ordinary use cases, `garden/speed/*`, with their limits written in the tests. `tools/test.py` leaves them out by their names, until there is something better.

## To decide first

- **What a result is:** one number, or several measurements of which Garden shows the median and the slowest. The speed tests measure many times.
- **How a test hands in its numbers:** for example a line in Robot's output that Garden reads along with the pictures.
- **Whether changing a range changes old results.** Suggested: each result keeps the range it was judged by, and the chart shows today's.
- **What happens to the `number` gate:** it could become a required benchmark, so that there is one way and not two.
- **How long results are kept.** A chart over time needs the numbers for much longer than recordings are kept now. They are small, so they can be kept apart from the pictures and videos.

## Order

1. Keep the numbers and show them.
2. Mark use cases as benchmarks, optional in the gates and left out of full runs.
3. Make mockups of both charts, agree on them, then build them. See whether Plasma can draw them, or needs a ticket of its own.
4. Move `garden/speed/*` over.

## Together with

- `srb47-fast-pages`, `nqtt8-back-long-iphone` and `mn3j8-scroll-position` have speed tests among their use cases, and would be the first to use this.
- `d6wq4-where-tests-ran`: which machine a result is from.
- `mrfx9-media-storage`: how long things are kept.
