# See which ticket an agent is working on, and what a running test is for

## Why nothing turned

Two things in Garden don't know of each other:

- **A turn** (`start_run`) makes the icon pulse, and says which test and step the run is at. It may name a ticket, but Track doesn't use that.
- **Work** (`start_work`) makes one dot turn. Agents have to call it themselves, for each ticket and gate.

Seen on 2026-12-31: a run of 114 tests on `main`, for many tickets at once, and one for PR #25 with its ticket named. No dot turned in either.

## An idea

Work it out from the run. Garden knows which test is running, the use cases it is tagged with, and which tickets have those. `start_work` stays for what isn't a test, such as writing the plan.

Only tickets that aren't all green yet should turn. Otherwise a full run would make all of Track turn.

## Several tests at the same time

`tools/test.py` runs about six groups side by side within one turn, but a turn keeps the progress of only one run, so the groups overwrite each other. A turn needs to hold several.

## Together with

- `d6wq4-where-tests-ran`: the looks of a dot for a person's own machine and for a cloud agent. Design both at once.
- `pcwv4-gates-in-progress`: made the turning dot.
