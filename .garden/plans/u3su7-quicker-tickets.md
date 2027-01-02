# Looking back at five tickets, and what makes the next ones quicker

On 2026-12-31 five tickets went through their gates as a stack of pull requests (#29 to #33). This is what cost time that
the work itself didn't need, and what was made of it.

| What happened | What it cost | What was made of it |
|---|---|---|
| `start_run` was given a commit that doesn't exist, twice: its end had been made up | A turn started again each time; results would have counted for nothing | Garden checks the commit, and finds the ticket's newest one by itself |
| `start_run` answered with a command for all 128 tests | Scripts written by hand to pick a ticket's own | It names the tests that are left, and its command runs only those |
| The command went to the folder the agent was in, not to the one with the ticket's branch | A hand-written command for each run | It looks among the repository's checkouts, and warns if none is at the commit or files were changed |
| One test took 4 minutes to get ready: Garden for Linux and four iPhones, needed or not | Minutes for each small run | `tools/test.py` builds and starts only what is needed, and uses again what was built at the same commit |
| Results came in a folder for each group, and were handed in one by one | Four to nine calls a run | `add_evidence` takes the run's folder |
| Screenshots were put in the pull request by hand | A script of an agent's own, lost with its session | `tools/pictures.py` |
| What comes next had to be worked out from the gates | Steps forgotten, such as the pictures | A line `next:` on each ticket |
| A missing part of the app, a player for recordings on an iPhone, was found by the last test of a whole run | Another commit, and all seven tests again | A direction: try each criterion by hand first |
| Many tests were written before the first one ran | Several rounds of fixes | A direction: run one before writing the next |
| Runs were stopped halfway | iPhones that stayed behind, and an hour's wrong suspicion of the runner | A direction |
| Speed was worked on before it was measured | Changes that did nothing | A direction: measure first, and compare builds in turns on one device |
| Tickets were merged before their tests had passed | All of their tests again, on main | A direction: gates first, then merging. The rule that a pass on main counts is in main already |

## Where it is

- Directions are the MCP's own instructions, which a client gives its agent when it connects: `HOW` in `garden/cli/guide.blood`. They are for every project, so they name nothing of Garden's own.
- What a rule can decide is in `garden/core/next.blood` and `start_run`.
- What only this project needs is in `tools/`, and `.garden/tests/README.md` tells of it.

## Not here

- `check_gates` in an installed Garden that is older than a rule still answers by its own rules. Main had the rule that a merged ticket's tests may pass on main while the Garden in use, 0.0.8, didn't. Only a release helps there.
- Handing in by itself when a run ends, posting pictures by itself, and marking as merged: `asq74-agent-memory-audit`.
- Turning dots from the run itself: `ksdd3-where-agent-works`.
