# Benchmark use cases

A use case can measure something: how long a page takes, or how much memory. Garden keeps every number, and a range says which are fine.

## How it works

- **Mark it** in `.garden/garden.toml`, with `[[benchmark]]`, `case = "speed/mac"`, `measure` and `unit`, or in the app on the use case's Benchmark part.
- **Hand in numbers** by logging a line in the Robot test: `benchmark: 87.5 ms`, or `benchmark garden/speed/mac: 87.5 ms` in a test for several use cases. They come in with the run's results.
- **Set the range** beside the chart or by typing. Either limit may be left out. It is kept when garden.toml is read again.
- **Optional by default.** A ticket shows its benchmarks, and is all green without them. `Require It` on its page, or `required` in `save_ticket`, makes it wait for a number in range at its commit.
- **Full runs leave benchmarks out.** `start_run` with `benchmarks` "only" runs them by themselves, on a quiet computer, and "with" runs everything.

## Chosen unless Joe says otherwise

- Each number is one result. A test that measures many times hands in the one that counts, such as the time that 95 of 100 clicks stay within.
- Numbers are judged by today's range. Changing the range changes what the chart calls in range.
- The `number` gate stays as it is, for tickets that have one.
- Numbers are kept for good. They are small, and lie apart from pictures and videos.
- Garden's own `speed/mac` and `speed/phone` are benchmarks, so new tickets with them don't wait for them unless they require it.

## Older data and older Gardens

Ranges, requirements and numbers have rows of their own beside the recordings. A Garden from before passes over them, and doesn't drop them when it writes an application or a ticket again.

## Plasma

`Drawing` got limits: sliders beside a chart. `Dot` got a fill and a form, so that colour isn't needed. Both are in the pull request on the Plasma stack, which has to be merged first.
