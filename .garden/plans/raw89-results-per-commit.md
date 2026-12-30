# A ticket keeps its passed tests when another branch runs the same ones

`garden/core/gates.blood` (lines 46 and 97 at f2f7a9e) compares the commit of a test's one kept result with the pull request's newest commit. That result is whichever run was handed in last, on any branch.

Keep the newest result of each test for each commit, and have the gates look up the one for the pull request's newest commit. The pages that show how a test last went can go on showing the newest of all. Decide how long results of older commits are kept, and check what the hub and older Gardens do with several results for one test.

## The same fault, seen a second way: "has no test"

An application has one list of tests, shared by every branch. `start_run`, `add_evidence` and `check_gates` each read the test files of the calling agent's checkout again, and `look_again` in `garden/core/robot.blood` marks every other test as missing. `Book.tests` leaves missing tests out, so the gates say "has no test" for tickets whose tests are only on another branch, though their results are still in the database.

Seen on 2026-12-30: `check_gates` said fdmu6-queue-release was through every gate at 05:01, with 4 of 4 passed at 220ff99. Soon after, the same ticket showed 2 of 4, without a new commit on its pull request. The same happened to nced7-click-page-from-nested, kkhu9-organizations and pcwv4-gates-in-progress.

Which tests a ticket has should come from its own commit, such as from the recordings made at the pull request's newest commit, and not from the checkout read last.

## Two things beside it

- Track draws its dots from the standings saved at the last check, and a ticket's page works them out again (`garden/app/screens.blood`, lines 906 and 680 at 9c5c824). So Track can show all green while the ticket's page says it isn't.
- `check_gates` fills `relied`, which keeps recordings from being pruned, only from tests tagged with AC numbers. For a ticket whose tests have only `case:` tags it stays empty, as for fdmu6-queue-release.

## How it is done

- **No new kind of record.** Every recording already has its commit, so `own_tests` in `garden/core/gates.blood` takes each test's newest result at the ticket's commit from the recordings. The hub needs no change.
- **Which tests a ticket has** is read from git at the pull request's newest commit by `check_gates`, whatever is checked out, and kept with the ticket as `listed`. Where that commit isn't in the checkout, the tests there and those that ran at the commit count.
- **Track works its dots out as the ticket's page does.** A gate that was never checked and hasn't passed stays grey.
- **Kept recordings:** the last of every test, those a ticket's results are from, and for 14 days the newest of each test on each branch, because its gates may not have been checked yet.
- **Older Gardens** drop `listed` when they write a ticket, and still throw away recordings. Every machine should update.
