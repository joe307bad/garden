# See which ticket an agent is working on, and what a running test is for

## Why nothing turned

A turn (`start_run`) and work (`start_work`) didn't know of each other. Only `start_work` made a dot turn, agents have to call it themselves, and they forget. On 2026-12-31 a run of 114 tests for many tickets went on without one dot turning.

## What was built

- **It follows from the run.** Garden knows which tests run now and the use cases they are tagged with. Scenario passed turns for every ticket that has one of them, unless the ticket is through every gate or merged: otherwise a full run would make all of Track turn. `start_work` stays for what isn't a test, such as writing the plan.
- **A held turn counts too**, for the ticket it was taken for, also between two tests.
- **A turn holds several runs.** `tools/test.py` runs about six groups side by side, and they used to overwrite each other. Each run now has an id, and a turn keeps one entry for each. The fields that older Gardens read stay.
- **What a run is for** is on the use case's page and the application's page: the tickets and gates it counts for, who runs it, where, and at which branch and commit. A run for no ticket says so and lists those it can turn green. A ticket's page says how many of its tests have passed, are running and are to come.
- **It ends when it ends.** `garden mcp` beats every 20 seconds. The process beside it looks every third second whether the agent and its runs are still there, and ends what they left.

## Good to know

- A machine that loses its power or network can't say so. The others only notice its silence, after 60 to 75 seconds and not ten.
- Two Gardens of different versions read each other's turns. The older one shows only the run that spoke last.

## How it is tested

`.garden/tests/working.robot`: real turns and runs of Robot whose tests wait until they are let go on. The Mac app is on the agent's Mac, and the iPhone hears of it through a real server. No agent ever calls `start_work`.
