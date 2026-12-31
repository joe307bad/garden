# A ticket that was all green doesn't lose its results

An agent's `garden mcp` runs as long as its session. One from before an update goes on with the old Garden's faults: until 0.0.8 each hand-in threw away every run that wasn't the last of any test, unless a ticket named it in `relied`. `check_gates` of those versions filled that only from tests tagged with an AC number, so for most tickets it was empty.

## How it is done

- **Every ticket names the runs it needs**, whichever tags its tests have: those its gates rely on, and the newest of each test that ran for it or on its branch. All Gardens, however old, keep those with their pictures. It is written at every hand-in, at every check of gates, and when a session begins.
- **An outdated session** notices that its program was replaced, says so with every answer, and throws nothing away. One from before this change can't, so `garden status` and the `status` tool find it among the processes and name its folder.
- **What is thrown away is noted** on that machine, with the version that did it: the end of `garden status`.
- **After a merge, main counts too.** Once a pull request is in the main branch, its tests can pass at a commit there that has it. So one run on `main` brings merged tickets back that lost their results.

## What is left

An old session can still empty a ticket's list by checking its gates, and then hand in other results before any newer Garden did anything. The notes don't tell of what another machine or an older Garden threw away.

## Side by side

`tools/test.py` runs all Robot tests but the timing ones side by side, each group in a copy of the checkout. Timing tests are run alone, with `--speed`.
