# What Garden guarantees, and what an agent has to remember

An investigation at `6f1d744bf324f43bab10b65ba1b6058f6d4894cd`, on 2027-01-01. Nothing in Garden is changed by it.

## In short

- **A green ticket means less than it seems.** Ten of 25 steps can turn a ticket green wrongly when they are left out. In most of them nobody can tell.
- **Garden takes an agent's word for nearly everything:** that the tests ran, at which commit, which pull request it is, which numbers were measured, and that the screenshots are where the link points.
- **Its README promises more.** It says that Garden works out the gates "never from the agent's word". Today that is true only of the sums it does, not of what goes into them.
- **What it does well:** turns don't get stuck, plans are kept as files, old sessions are named, and `next:` tells an agent what comes next.
- **First to change:** let results count only if Garden's listener saw them run, at a commit without changes. That one change closes the first three steps below, and makes two others harmless.

## What Garden takes an agent's word for

| What | What it looks at | What it believes |
|---|---|---|
| Results | That the file is Robot's | That those tests ran, and when |
| The commit tested | The turn's, or else the folder's | That this is what ran |
| The pull request | That it is an https address; later its newest commit | That it is this ticket's |
| Screenshots in it | That it is an https address | That there are pictures, of this run |
| A number | The limit | The number, and that it is still true |
| Acceptance criteria | That there is one | That they are what was asked for |
| Who works on what | That the ticket and gate exist | All of it |
| Who the agent is | Nothing | The name it gives |

## Every step, the most harmful first

Each was left out in an empty project with the real `garden mcp`. `skipped.sh NAME` and `check.sh NAME` are in `.garden/tests/steps`, and do it again.

### They can show a ticket green that isn't

#### 1. Hand in what really ran

- **Garden now:** Takes any `output.xml` as it is. It notes "it ran without Garden's listener", and nothing more.
- **Left out:** A file that was written by hand, or comes from another folder, turns the gate green.
- **Can people tell?** No. The test's page says that there is no video, which has harmless reasons too.
- **Code:** `garden/cli/mcp.blood: it ran without Garden's listener`
- **Tried:** skipped.sh hand-written
- **Instead:** **Enforce.** The listener writes the run's id, turn and commit beside the results. Without them a result is kept, marked "not seen running", and turns no gate green.

#### 2. Take a turn before handing in

- **Garden now:** Without a turn, results are filed under whatever commit and branch is checked out where the agent is. It doesn't say that there was no turn.
- **Left out:** Results of a branch count for `main`, or the other way round. This happened on 2026-12-31.
- **Can people tell?** Only who compares the commit on the result with what was meant to run.
- **Code:** `garden/cli/mcp.blood: .None => (last_line(git(["rev-parse", "HEAD"], p.project).output)`
- **Tried:** skipped.sh no-turn
- **Instead:** **Enforce.** Take the commit that the listener noted. Without one, refuse, and name `start_run`.

#### 3. Commit before testing

- **Garden now:** `start_run` warns: STOP if no folder is at the commit, CAREFUL if files have changes. It still gives the turn, and the results still count.
- **Left out:** A green gate for a commit that doesn't have what was tested.
- **Can people tell?** No. Only the agent reads the warning.
- **Code:** `garden/cli/guide.blood: aren't committed. Results are recorded for`
- **Tried:** skipped.sh uncommitted, check.sh commit
- **Instead:** **Enforce.** Look again when results are handed in. If the folder was changed or at another commit, they turn no gate green, and say why.

#### 4. Ask for the gates again after a new commit

- **Garden now:** `check_gates` asks GitHub for the newest commit, and only when it is called. The page has the time of the last check.
- **Left out:** A ticket stays "4 of 4" although its pull request has newer commits that nobody tested.
- **Can people tell?** No. The number stays green. The time of the last check is on the ticket's own page.
- **Code:** `garden/cli/mcp.blood: after.tickets[i].checked = now()`
- **Tried:** skipped.sh no-check
- **Instead:** **Garden does it.** The process that already watches the plans asks every few minutes for each open pull request. One request can cover them all.

#### 5. Show the right screenshots in the pull request

- **Garden now:** Takes any https address, without opening it. It doesn't look at whether it is a comment, in this pull request, or has pictures. It stays when newer pictures exist.
- **Left out:** "Screenshots in the PR" is green with an empty, old or foreign page.
- **Can people tell?** Only who opens the link.
- **Code:** `garden/core/common.blood: pub fn is_address`, `garden/core/gates.blood: "posted" =>`
- **Tried:** skipped.sh any-link, skipped.sh old-pictures
- **Instead:** **Garden does it.** Post the comment itself, from the pictures it has, as `tools/pictures.py` does now. Until then **enforce**: the address must be a comment of this pull request with a picture, no older than the run.

#### 6. Keep each criterion tested

- **Garden now:** The usual gates only ask whether every test of the ticket's use cases passed. A criterion without a test isn't counted, and a test that was deleted is forgotten.
- **Left out:** All green, though a criterion was never tried or a failing test was taken out.
- **Can people tell?** Partly. The ticket's page shows the criterion with no test under it. A deleted test shows nowhere.
- **Code:** `garden/core/gates.blood: "scenario" =>`, `garden/core/gates.blood: no test tagged`
- **Tried:** skipped.sh untested-criterion, skipped.sh deleted-test
- **Instead:** **Enforce** for new tickets: "Scenario passed" names criteria without a test. **Remind** when a test of the ticket is gone since the last check. `yf5h6` is part of this: tests of other tickets with the same tag are shown as if they proved it.

#### 7. Write honest criteria, and leave them

- **Garden now:** The gate counts that there is at least one. Whoever changes or removes one is told what it was (since `agd73`), and nobody else is.
- **Left out:** A ticket gets easier after the fact.
- **Can people tell?** No. Nothing on the ticket says that a criterion was there.
- **Code:** `garden/core/gates.blood: the plan has no acceptance criteria`
- **Tried:** skipped.sh criteria-gone
- **Instead:** **It stays with the agent, and people can see it.** Keep what was there, and show "AC-2 was removed on …, by …" on the ticket.

#### 8. Hand in a number that was measured

- **Garden now:** Takes the number. It notes the commit, and doesn't compare it with the newest one.
- **Left out:** A benchmark is green with an invented or old number.
- **Can people tell?** The commit is in the line, for who compares it.
- **Code:** `garden/core/gates.blood: which must be $rule`
- **Tried:** skipped.sh any-number
- **Instead:** **Enforce.** Read the number from a test's output, and let one from an older commit count no more than an older test does.

#### 9. Name the right pull request

- **Garden now:** Takes any https address. If GitHub doesn't know it, the last known commit counts, and only the agent is told.
- **Left out:** A ticket is judged by another pull request, or by none at all.
- **Can people tell?** No.
- **Code:** `garden/cli/mcp.blood: so the last one known counts`
- **Tried:** skipped.sh wrong-pr
- **Instead:** **Enforce.** `save_ticket` asks GitHub: it has to exist, in the project's repository, with the ticket's branch. **Remind** people on the ticket when GitHub couldn't be asked.

#### 10. Test again when main has moved

- **Garden now:** `check_gates` asks GitHub whether main has commits that the branch lacks, and then says to merge it and test again. The gates stay green.
- **Left out:** What was green alone fails once it is merged.
- **Can people tell?** Yes, since the last `check_gates`. Until then no.
- **Code:** `garden/cli/mcp.blood: after.tickets[i].behind = behind`
- **Tried:** check.sh moved
- **Instead:** **Garden does it,** together with asking for the newest commit.

### They lose work or time

#### 11. Hand in the results

- **Garden now:** `end_run` ends the turn without a word about tests that ran and weren't handed in.
- **Left out:** The run shows nowhere, and somebody runs it again.
- **Can people tell?** Yes: the tests still say "never ran". That a run was lost, no.
- **Code:** `garden/cli/mcp.blood: "end_run" =>`
- **Tried:** skipped.sh no-run
- **Instead:** **Garden does it.** The listener knows the folder of the run, so `end_run` can hand it in. Until then **remind**.

#### 12. Work in the project's own folder

- **Garden now:** Refuses a folder with no tests. An application that doesn't name its repository takes any other checkout for its own.
- **Left out:** The tests' files are read from another project, and every use case says "No test yet".
- **Can people tell?** Yes, though not why.
- **Code:** `garden/cli/places.blood: this checkout is of`
- **Tried:** check.sh wrong
- **Instead:** **Enforce.** It is done in `pukf5`, which waits to be merged and released.

#### 13. Reconnect after an update

- **Garden now:** A session older than the installed Garden is told with every answer, and no longer clears old runs. It goes on working by the old rules.
- **Left out:** Old rules go on for days. Before that was fixed, results were deleted.
- **Can people tell?** Yes: `status` names the session and its folder.
- **Code:** `garden/cli/mcp.blood: was updated since`
- **Tried:** check.sh reconnect, check.sh kept
- **Instead:** **Garden does it.** `garden mcp` starts the new version by itself between two calls.

#### 14. Give the turn back

- **Garden now:** After 10 minutes without a test, and only if somebody asks for it, the turn passes on. It ends with its session.
- **Left out:** Others wait up to 10 minutes each time.
- **Can people tell?** Yes: the queue shows who has the turn.
- **Code:** `garden/core/queue.blood: pub const PATIENCE`
- **Tried:** skipped.sh no-end-run, check.sh unused
- **Instead:** **Remind** in the answer to `add_evidence`, when all tests of the turn are in. The 10 minutes are a good net.

#### 15. Test one thing at a time on a machine

- **Garden now:** Keeps two versions of one application apart. Two applications run side by side, and builds aren't known to it at all.
- **Left out:** On 2027-01-01 the Mac had a load of 450 and more. Tests failed only because they were slow.
- **Can people tell?** Partly: both runs are in the queue, and nothing says that they slow each other down.
- **Code:** `garden/core/queue.blood: pub fn Turn.gave_up`
- **Tried:** skipped.sh two-apps
- **Instead:** **Garden does it.** One queue for the whole machine, in which a project can say that its runs are light. It is `shared-queue`. Until then the sessions here use a lock of their own.

#### 16. Run Robot with Garden's listener

- **Garden now:** With the listener no test runs once the turn is gone. Plain `robot` runs anything, at any time.
- **Left out:** Nobody sees it run, there is no video, and it disturbs the run whose turn it is.
- **Can people tell?** Only afterwards: "it ran without Garden's listener".
- **Code:** `garden/cli/listener.blood: NO_TURN = `
- **Tried:** skipped.sh listener-left-out, skipped.sh turn-gone
- **Instead:** **Leave it,** as trying one test without Garden is useful. Once results without the listener turn no gate green, there is no reason to forget it.

#### 17. Read garden.toml again after changing it

- **Garden now:** `sync_app` reads it from GitHub, only when called. It refuses when a ticket would lose a use case.
- **Left out:** New use cases are missing, and a ticket can't choose them. On 2027-01-01 a branch's name gave an older file than its newest commit has. The code looks the commit up first, so GitHub's answer about the branch was old, or the push wasn't through yet. Which one wasn't found out.
- **Can people tell?** Yes, if they miss the use case.
- **Code:** `garden/cli/mcp.blood: fn sync_app`
- **Tried:** Tried in Garden itself, as it needs GitHub: 2027-01-01, for Plasma at bd92ab0.
- **Instead:** **Remind.** `check_gates` and `start_run` compare the file in the checkout with what was read. `sync_app` says which commit it took, and warns if the checkout's branch has another.

#### 18. Keep what is removed

- **Garden now:** `remove` takes an application, use case or ticket away at once. Old runs are cleared by rule, and noted.
- **Left out:** A wrong call loses a ticket with its evidence.
- **Can people tell?** No for tickets. Cleared runs are listed in `status`.
- **Code:** `garden/cli/mcp.blood: tool("remove"`
- **Tried:** check.sh deleted. Removing was read in the code, not tried.
- **Instead:** **Enforce.** Keep what was removed for 30 days, and let people bring it back.

### They hide what goes on

#### 19. Say which step you are at

- **Garden now:** A turn for a ticket, and a run of a test that a ticket needs, turn that ticket's dot by themselves. Everything else, such as writing criteria or the code, shows only with `start_work`.
- **Left out:** Nobody sees that somebody works on a ticket until its tests run. Before `ksdd3` not even those showed: on 2026-12-31 114 tests for many tickets ran without one dot turning.
- **Can people tell?** No. The ticket looks as if nobody had it.
- **Code:** `garden/core/origin.blood: pub fn Ticket.at_work`
- **Tried:** skipped.sh no-start-work, check.sh working
- **Instead:** **Remind.** `show_ticket` is how work on a ticket begins, so its answer can name the call that is missing. The tests are done: `ksdd3`, in the pull request below this one.

#### 20. Say that you stopped

- **Garden now:** It stays until `end_work`, another step, or the end of the session.
- **Left out:** A dot turns over a step that is long done.
- **Can people tell?** No, it looks like work.
- **Code:** `garden/core/working.blood: pub const GONE`
- **Tried:** skipped.sh no-end-work
- **Instead:** **Garden does it.** When a gate turns green, work on it ends.

#### 21. See who is on a ticket already

- **Garden now:** `show_ticket` says who is at each step. `start_work` doesn't, so two agents can start on one step.
- **Left out:** The same work is done twice. The sessions here keep a list of their own, `claims`.
- **Can people tell?** Yes: "in progress by Claude and Helper".
- **Code:** `garden/cli/mcp.blood: fn start_work`
- **Tried:** skipped.sh two-agents
- **Instead:** **Remind.** The answer to `start_work` names who is there, as `show_ticket` does.

#### 22. Mark a ticket as merged

- **Garden now:** `check_gates` learns from GitHub that it was merged, and doesn't mark it. A person marks it in the app. No tool does.
- **Left out:** Done tickets stay in the list.
- **Can people tell?** Yes: they see a ticket that they merged.
- **Code:** `garden/core/tickets.blood: pub fn Board.mark_merged`
- **Tried:** skipped.sh no-merge-mark, check.sh merged. What GitHub says of a merge was read in the code
- **Instead:** **Garden does it,** as it knows already. People can still take it back.

#### 23. Write the plan as a file

- **Garden now:** A file in `.garden/plans` and the ticket's plan are kept the same while a session runs. If both changed, both are kept.
- **Left out:** A plan written while no Garden runs shows after the next call.
- **Can people tell?** No, and it is soon right.
- **Code:** `garden/cli/plans.blood: fn plans_once`
- **Tried:** skipped.sh plan-file, check.sh files
- **Instead:** **Leave it.** It works.

#### 24. Follow the advice on how to work

- **Garden now:** Tells it on connecting: try by hand first, commit and push, stack pull requests, never stop a run halfway.
- **Left out:** Work takes longer. Some of it shows in other steps of this list.
- **Can people tell?** No.
- **Code:** `garden/cli/guide.blood: pub const HOW`
- **Tried:** check.sh next
- **Instead:** **Leave it.** It is advice, and what matters is enforced elsewhere.

#### 25. Release, and publish

- **Garden now:** Nothing. Garden doesn't know which release has a ticket, or whether a website is up to date. `tools/release.sh`, both websites and "no GitHub Actions" are only in READMEs and in agents' own memory.
- **Left out:** A merged fix isn't on anybody's Mac, and its ticket looks done.
- **Can people tell?** No.
- **Code:** `tools/release.sh: release`
- **Tried:** Read, not tried: releasing and publishing are for Joe.
- **Instead:** **Remind.** A ticket says "merged, not released yet" until a release has its commit. Write the steps down in `garden/README.md` instead of in memories.

## Tickets to make of it

None is made yet: which of them Joe wants is to be decided first. In this order:

1. **Only results that Garden saw running count:** the listener notes run, commit and changed files. Steps 1, 2, 3 and 16.
2. **Garden asks GitHub by itself:** newest commit, whether main moved, whether it was merged, and marks it. Steps 4, 10 and 22.
3. **Screenshots are posted by Garden,** or the link is looked at. Step 5.
4. **Every criterion needs a test, and what is removed is shown.** Steps 6 and 7, with `yf5h6`.
5. **The pull request is looked up when it is named.** Step 9.
6. **Numbers come from a test, and grow old.** Step 8.
7. **`end_run` hands in what the run left.** Steps 11 and 14.
8. **An old session starts the new Garden by itself.** Step 13.
9. **What is removed can be brought back.** Step 18.
10. **Smaller reminders:** garden.toml changed, somebody else is on the ticket, nobody said who is, a step that is done stops turning. Steps 17, 19, 20 and 21.
11. **A ticket says whether it is released.** Step 25.

Tickets that exist already: `pukf5` (step 12), `shared-queue` (step 15), `yf5h6` (step 6). `ksdd3` (step 19) is in a pull request.

## What was not tried

- Windows, and a server with several people: the steps are the same there, and who is told wasn't looked at.
- Anything for which GitHub has to answer: it can't be played here. That `check_gates` learns of a merge and marks nothing was read in the code.
- GitHub's answers for private repositories without a token. By the code they count as "GitHub didn't say", as in step 9.
