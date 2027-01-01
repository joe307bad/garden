# Agents release the queue when they aren't testing

## What goes wrong today

The queue itself works: turns are given in order, and a turn whose `garden mcp` has gone is cleared at the next `start_run`. What is missing is any pressure to let go.

- `start_run` says "Keep the turn while you fix and rerun; call end_run when you are done". Agents read "done" as the whole ticket.
- The holder never hears that others wait.
- A turn has no idle limit. It ends with `end_run` or with the agent's session, which can stay open for hours.
- A waiting agent that stops asking still holds up those behind it.
- Agents wait by watching `garden status`, which neither asks for the turn nor can take it.

Seen on 2026-12-29: `list-pictures-drawings` held Plasma's turn for over 20 minutes with no recorded run, while `simulator-logs` and `forms` waited.

## Decisions

- **10 minutes** without test activity makes a turn unused. One constant in `garden/core/queue.blood`, not a setting.
- An unused turn ends **only when another agent asks for it**. Nothing runs in the background, and an agent alone on a machine notices nothing.
- Tests run by hand, outside Garden's listener, can't be seen. An agent that needs longer for them calls `start_run` again, which counts as activity. Its answer says so.
- No forced takeover, priorities or time limit on a run that is going on.

## Steps

### 1. Say when to let go

- `garden/cli/mcp.blood`: rewrite the descriptions of `start_run` and `end_run`, and the last line of `start_run`'s answer. Ask when ready to run; keep the turn for a short fix and rerun; end it after handing in the results or before longer editing; it passes on after 10 unused minutes if others wait.
- The "Not your turn" answer says to ask again with `start_run` every few minutes, not to watch `status`: only asking keeps the place and can take an unused turn.
- Same words in `site/content/docs/agents.mdx` and `garden/README.md`.

### 2. Tell the holder who waits

- A pure `Turn.waiting_for(all)` in `garden.core`: the turns waiting behind this one, first asked first.
- `start_run` (when it is your turn) and `add_evidence` (for a Robot output) add one line when it isn't empty: how many, who, for how long, and to call `end_run` if not about to test.

### 3. Record activity

- `Turn` gets `heard: str = ""`: when its agent last called `start_run` or `add_evidence`. Those two set it, under the lock they already take.
- A turn's last activity is the later of `heard` and `live.at`. The listener already reports every 15 seconds, also during a long step.
- An empty `heard` means an older `garden mcp` holds the turn. Such a turn is never unused, and such a waiter always counts as asking.

### 4. Pass on an unused turn

- Pure functions in `garden.core`, given the time so that they can be tested without waiting:
  - `Turn.unused(now)`: started, has a `heard`, no run reporting (`live.running` and `live.at` within the last minute), and no activity for 10 minutes.
  - `Turn.behind(all, now)`: as today, but skips waiting turns that haven't asked for 10 minutes. Running turns always count.
- `start_run`, after `tidy` and under the same lock, ends an unused turn of the same application on this machine if it belongs to another agent. Then it works out `behind` as usual, so the first in line that still asks goes first.
- A skipped waiter keeps its row and its `asked`, so asking again puts it back in its place.

### 5. Tell the one that lost it

- Each `garden mcp` remembers, in memory, the turns it was given: id, application, commit, branch and ticket. One that is no longer in the book, and that it didn't end itself, was passed on.
- `start_run`, `end_run` and `add_evidence` then say so, and who has the turn now, or that nobody does.
- `add_evidence` uses the remembered commit, branch and ticket, not the checkout's, which may have moved on.
- `garden progress` answers with an exit code of its own when the turn doesn't exist.
- The listener (`garden/cli/listener.blood`) asks once, before the first test. On that code every test is skipped, with "This turn was passed on: call start_run again" as the reason, and no suite setup runs. Garden already records nothing for skipped tests. If `garden` can't be reached at all, the tests run as they do today.
- `LISTENER_NAME` may need a new version, so an older `garden mcp` doesn't put its own listener back. Check against `listener-versions` first.

### 6. Show it

- `queues` in `mcp.blood`, which `garden status` shares, adds "no test activity for 12 minutes" to a held turn without a run.
- The Mac and iPhone apps are left as they are.

## Tests

New use cases under `garden/queue`, each with a Robot test in `agents.robot` and a part of `check.sh`:

| Use case | Proves |
|---|---|
| `garden/queue/told` | AC-1, AC-2 |
| `garden/queue/unused` | AC-3 to AC-7, AC-9, AC-10 |
| `garden/queue/silent` | AC-8 |
| `garden/queue/turns` (exists) | AC-11, and that nothing else changed |

- Unit tests in `queue.blood` cover the edges: just under and over 10 minutes, a long run, a run that crashed, an empty `heard`, other applications and machines.
- The Robot tests don't wait 10 minutes: they set `heard` and `live.at` back in the test's own database.
- AC-9: many agents ask at once for one unused turn, and exactly one gets it.
- AC-7 runs Robot with a passed-on turn and checks that the test's first step left no trace.

## Order

Steps 1 and 2 help at once and can ship first. Steps 3 to 6 belong together: passing a turn on without telling its old holder would let two versions run at once.

## Risks

- **Tests by hand:** an agent that tests for over 10 minutes outside the listener can lose its turn while it uses the simulator. The wording in step 1 and the answer in step 5 are the protection.
- **Mixed versions:** an older `garden mcp` still waits behind silent agents and can't pass on an unused turn. That goes away as sessions restart.
