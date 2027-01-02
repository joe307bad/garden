#!/bin/sh
# What Garden shows when an agent leaves a step out, for the report in .garden/plans/asq74-agent-memory-audit.md.
# Each scene works in an empty project of its own with the real `garden mcp`, and fails when Garden does something else
# than the report says: then the report is out of date. usage: skipped.sh NAME   (needs `garden` and git on PATH)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
# The project, the agents' sessions and the checks are those of check.sh, all of it before its own scenes.
eval "$(sed '/^case \$1 in/,$d' "$here/check.sh")"
gate() { garden ticket "${2:-go}" | grep "passed: $1" || true; }
stands() { has "$(gate "$1")" "  passed: $1"; }
said() { answer "$1" | grep -v "Nobody is signed in" | sed "s/ Pictures aren.t at the server yet.*//"; }
open_() { has "$(gate "$1")" "not passed: $1"; }
green() { ran PASS ""; agent 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'end_run {}' 'save_ticket {"id":"go","pr":"https://example.org/pull/1"}' 'add_evidence {"ticket":"go","gate":"shots","link":"https://example.org/pull/1#c"}' >/dev/null; }

# Runs what start_run said, which is Robot with Garden's listener: run ANSWER
run() { echo "$1" | grep "robot --listener" > run.sh; sh run.sh > ran.txt 2>&1 || true; }
# Waits until `garden status` says something: until_status WORDS
until_status() { n=0; until garden status | grep -q "$1"; do n=$((n+1)); [ $n -lt 300 ] || fail "status never says \"$1\": $(garden status; cat ran.txt 2>/dev/null)"; sleep 0.1; done; }
# A test that takes long enough to be seen.
slow() { printf '*** Test Cases ***\nIt pays\n    [Tags]    case:shop/buy/pay\n    Sleep    %s\n' "$1" > tests/shop.robot; git commit -qam slow; }

case "$1" in
  no-run) # Tests ran in a turn, and nobody handed them in.
    shop; session 3; out=$(ask 3 'start_run {"app":"shop","ticket":"go"}'); run "$out"; has "$(cat ran.txt)" "1 test, 1 passed"
    out=$(ask 3 'end_run {}'); has "$out" "has ended"; hasnt "$out" "handed"; has "$(garden show shop/buy/pay)" "never ran"; open_ "Scenario passed"
    told "end_run, after a test passed that nobody handed in" "$(echo "$out" | head -1)"; told "What people see" "$(gate "Scenario passed")" ;;
  no-turn) # Results are handed in without a turn: they count for whatever is checked out where the agent is.
    shop; git checkout -q -b go; git commit -q --allow-empty -m "the work"; work_=$(git rev-parse --short=7 HEAD)
    ran PASS ""; git checkout -q main; main_=$(git rev-parse --short=7 HEAD)
    out=$(agent 'add_evidence {"app":"shop","output":"output.xml"}'); has "$out" "Recorded 1 tests of Shop at $main_"; hasnt "$(answer "$out")" "turn"
    hasnt "$(garden show shop/buy/pay)" "$work_"; agent 'save_ticket {"id":"go","branch":"main"}' 'check_gates {"ticket":"go"}' >/dev/null; stands "Scenario passed"; has "$(gate "Scenario passed")" "$main_"; told "It ran on the branch at $work_, and main is checked out" "$(said "$out")"; told "What people see" "$(gate "Scenario passed")" ;;
  hand-written) # What is handed in is believed: nothing ran here, the file was written by hand.
    shop; ran PASS ""; out=$(agent 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}'); has "$out" "1 passed, 0 failed"
    stands "Scenario passed"; told "An output.xml that no run wrote" "$(said "$out")"; told "What people see" "$(gate "Scenario passed")" ;;
  uncommitted) # Files were changed and not committed: the agent is warned, and the results count for the commit all the same.
    shop; echo "# more" >> tests/shop.robot; ran PASS ""; out=$(agent 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}')
    warned=$(echo "$out" | grep -o "CAREFUL[^\\]*"); has "$warned" "1 file has changes"; stands "Scenario passed"; hasnt "$(garden ticket go)" "changes"
    told "What the agent is told" "$warned"; told "What people see" "$(gate "Scenario passed")" ;;
  no-check) # A newer commit, and nobody asked for the gates again.
    shop; git checkout -q -b go; agent 'save_ticket {"id":"go","branch":"go"}' >/dev/null; green; agent 'check_gates {"ticket":"go"}' >/dev/null; has "$(garden tickets)" "go): 4 of 4"
    git commit -q --allow-empty -m "newer"; new=$(git rev-parse --short=7 HEAD); has "$(garden tickets)" "go): 4 of 4"; hasnt "$(garden ticket go || true)" "$new"
    told "A newer commit, $new, and nobody called check_gates" "$(garden tickets | grep go)"
    # Without an address on GitHub, the branch in the checkout says which commit is the newest.
    agent 'save_ticket {"id":"go","pr":""}' 'check_gates {"ticket":"go"}' >/dev/null; open_ "Scenario passed"; told "After check_gates" "$(gate "Scenario passed")" ;;
  any-link) # The screenshots' address is taken as it is.
    shop; ran PASS ""; agent 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'save_ticket {"id":"go","pr":"https://example.org/pull/1"}' >/dev/null; open_ "Screenshots in the PR"
    agent 'add_evidence {"ticket":"go","gate":"shots","link":"https://example.com/nothing-here"}' >/dev/null; stands "Screenshots in the PR"; has "$(garden tickets)" "go): 4 of 4"
    told "An address of a page that isn't there" "$(gate "Screenshots in the PR")" ;;
  old-pictures) # The tests pass again at a newer commit, and the comment shows the pictures of the one before.
    shop; green; git commit -q --allow-empty -m "newer"; new=$(git rev-parse --short=7 HEAD); agent 'check_gates {"ticket":"go"}' >/dev/null
    printf 'another' > shot.png; agent 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'check_gates {"ticket":"go"}' >/dev/null
    has "$(gate "Scenario passed")" "$new"; stands "Screenshots in the PR"; told "New pictures at $new, and the old comment" "$(garden ticket go | grep "passed: S")" ;;
  any-number) # A number is taken as it is, and stays when there is a newer commit.
    shop; agent 'save_ticket {"id":"go","gates":[{"id":"launch","name":"Launch","needs":"number","unit":"ms","under":300}]}' 'add_evidence {"ticket":"go","gate":"launch","number":1}' >/dev/null; stands "Launch"; old=$(git rev-parse --short=7 HEAD)
    git commit -q --allow-empty -m "newer"; agent 'check_gates {"ticket":"go"}' >/dev/null; stands "Launch"; has "$(gate Launch)" "at $old"; told "A number nobody measured, and a newer commit since" "$(gate Launch)" ;;
  untested-criterion) # A criterion without a test doesn't keep the usual gates closed.
    shop; agent 'save_ticket {"id":"go","criteria":["People can pay","People get their money back"]}' >/dev/null; green; agent 'check_gates {"ticket":"go"}' >/dev/null; out=$(garden ticket go || true)
    has "$(garden tickets)" "go): 4 of 4"; has "$out" "AC-2: People get their money back"; told "No test proves AC-2" "$(garden tickets | grep go)
$(echo "$out" | sed -n '/acceptance criteria/,$p' | head -5)" ;;
  deleted-test) # A test that fails is taken out, and the rest passes.
    printf 'It pays back\n    [Tags]    case:shop/buy/pay\n    Fail    not yet\n' >> tests/shop.robot; git commit -qam "both"; shop; session 3
    out=$(ask 3 'start_run {"app":"shop","ticket":"go"}'); run "$out"; folder=$(grep -o "^Output: .*" ran.txt | sed 's/^Output: *//'); for c in "add_evidence {\"app\":\"shop\",\"output\":\"$folder\"}" 'end_run {}' 'check_gates {"ticket":"go"}'; do ask 3 "$c" >/dev/null; done
    has "$(gate "Scenario passed")" "“It pays back” failed: not yet"; told "With a test that failed" "$(gate "Scenario passed")"
    git checkout -q HEAD~1 -- tests/shop.robot; git commit -qm "without it"; out=$(ask 3 'start_run {"app":"shop","ticket":"go"}'); run "$out"; folder=$(grep -o "^Output: .*" ran.txt | sed 's/^Output: *//')
    for c in "add_evidence {\"app\":\"shop\",\"output\":\"$folder\"}" 'end_run {}' 'check_gates {"ticket":"go"}'; do ask 3 "$c" >/dev/null; done
    stands "Scenario passed"; hasnt "$(garden ticket go || true)" "pays back"; told "After that test was deleted" "$(gate "Scenario passed")" ;;
  no-start-work) # An agent works on a ticket and doesn't say so. Nobody sees it until a test that the ticket needs runs.
    slow 4s; shop; session 3; ask 3 'show_ticket {"ticket":"go"}' >/dev/null; ask 3 'save_ticket {"id":"go","criteria":["People can pay","They get a receipt"]}' >/dev/null
    hasnt "$(garden tickets)" "in progress"; told "While it writes the criteria" "$(garden tickets | grep go)"
    out=$(ask 3 'start_run {"app":"shop","agent":"Claude"}'); run "$out" & until_status "at test 1 of 1, It pays"
    has "$(garden tickets)" "Scenario passed in progress by Claude"; told "While the test that it needs runs" "$(garden tickets | grep go)"; wait $! ;;
  no-end-work) # The step is done, and the agent doesn't say so.
    shop; session 3; ask 3 'start_work {"ticket":"go","gate":"passed","agent":"Claude"}' >/dev/null; ran PASS ""
    for c in 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'end_run {}'; do ask 3 "$c" >/dev/null; done
    has "$(gate "Scenario passed")" "  passed: "; has "$(gate "Scenario passed")" "in progress by Claude"; told "The step is done" "$(gate "Scenario passed")"
    exec 3>&-; n=0; while garden tickets | grep -q "in progress"; do n=$((n+1)); [ $n -lt 50 ] || fail "it stays in progress after its session"; sleep 0.2; done ;;
  two-agents) # Two agents begin on the same step. start_work doesn't say that somebody is there, and show_ticket does.
    shop; session 3; session 4; ask 3 'start_work {"ticket":"go","gate":"passed","agent":"Claude"}' >/dev/null; seen=$(ask 4 'show_ticket {"ticket":"go"}' | grep "Scenario passed"); has "$seen" "in progress by Claude"
    b=$(ask 4 'start_work {"ticket":"go","gate":"passed","agent":"Helper"}'); hasnt "$b" "Claude"; has "$(garden tickets)" "in progress by Claude and Helper"
    told "What start_work tells the second one" "$(echo "$b" | head -1)"; told "What show_ticket had told" "$seen"; told "What people see" "$(garden tickets | grep go)" ;;
  two-apps) # Two applications are tested at once on one machine.
    shop; agent 'save_app {"id":"blog","name":"Blog","tests":{"folder":"tests"}}' >/dev/null; session 3; session 4
    has "$(ask 3 'start_run {"app":"shop","agent":"Claude"}')" "It is your turn"; has "$(ask 4 'start_run {"app":"blog","agent":"Helper"}')" "It is your turn"
    told "Both have their turn" "$(garden status | grep "running: " | sed 's/, since.*//')" ;;
  no-end-run) # An agent keeps its turn and does something else. The next waits ten minutes, and no longer.
    shop; session 3; session 4; ask 3 'start_run {"app":"shop","agent":"Claude"}' >/dev/null; has "$(ask 4 'start_run {"app":"shop","agent":"Helper"}')" "Not your turn"
    back Claude heard 540; has "$(ask 4 'start_run {"app":"shop","agent":"Helper"}')" "Not your turn"; back Claude heard 610; has "$(ask 4 'start_run {"app":"shop","agent":"Helper"}')" "It is your turn"
    out=$(ask 3 'end_run {}'); has "$out" "was passed on"; told "After ten minutes the other has it, and the first is told" "$out" ;;
  no-merge-mark) # No tool marks a ticket as merged, and one that is stays in the list. GitHub itself can't be played here.
    shop; git checkout -q -b go; git commit -q --allow-empty -m work; agent 'save_ticket {"id":"go","branch":"go"}' >/dev/null; green; git checkout -q main; git merge -q --no-ff -m merged go
    hasnt "$(answer "$(agent 'check_gates {"ticket":"go"}')")" "merged: marked"; out=$(answer "$(agent 'tickets {}')"); has "$out" "go): 4 of 4"; hasnt "$out" "merged"
    # Only the app calls it. When an agent's tool does too, this fails.
    [ -z "$(grep -rl "mark_merged" "$root/garden/cli")" ] || fail "a tool marks tickets as merged now"
    told "Its work is in main" "$(echo "$out" | grep "go)")" ;;
  plan-file) # A plan is written as a file while no Garden runs. The next call finds it.
    shop; mkdir -p .garden/plans; printf '# How\n\nFirst this.\n' > .garden/plans/go.md; hasnt "$(garden ticket go || true)" "First this"; told "Before any agent calls Garden" "$(garden ticket go | grep -c "First this" || true) lines of the plan"
    has "$(agent 'show_ticket {"ticket":"go"}')" "First this"; has "$(garden ticket go || true)" "First this"; told "After show_ticket" "$(garden ticket go | grep "First this")" ;;
  listener-left-out) # Robot runs in a turn, without Garden's listener: nobody sees it run. With it everybody does.
    slow 3s; shop; session 3; out=$(ask 3 'start_run {"app":"shop","agent":"Claude"}'); robot --outputdir out tests > plain.txt & r=$!
    n=0; until [ -s plain.txt ]; do n=$((n+1)); [ $n -lt 300 ] || fail "robot doesn't start"; sleep 0.1; done; sleep 1; kill -0 $r || fail "it was over before anybody could look"; hasnt "$(garden status)" "at test"
    told "The queue, while it runs" "$(garden status | grep "by Claude" | sed 's/, since.*//')"; wait $r
    ask 3 'add_evidence {"app":"shop","output":"out/output.xml"}' >/dev/null; said=$(garden show shop/buy/pay); has "$said" "it ran without Garden's listener"; told "Afterwards" "$(echo "$said" | grep "without Garden")"
    run "$out" & until_status "at test 1 of 1, It pays"; told "With the listener" "$(garden status | grep -o "at test [^;]*" | head -1)"; wait $! ;;
  turn-gone) # Robot runs with Garden's listener after the turn has ended: no test runs.
    shop; session 3; out=$(ask 3 'start_run {"app":"shop","agent":"Claude"}'); ask 3 'end_run {}' >/dev/null
    run "$out"; has "$(cat ran.txt)" "call start_run again"; told "robot, after end_run" "$(grep -o "This run's turn.*" ran.txt | head -1)" ;;
  criteria-gone) # A criterion is taken out after everything passed. Who takes it out is told what it was, and nobody else.
    shop; agent 'save_ticket {"id":"go","criteria":["People can pay","People get their money back"]}' >/dev/null; green; agent 'check_gates {"ticket":"go"}' >/dev/null; has "$(garden tickets)" "go): 4 of 4"
    out=$(agent 'save_ticket {"id":"go","criteria":["People can pay"]}'); has "$out" "People get their money back"; has "$(garden tickets)" "go): 4 of 4"; hasnt "$(garden ticket go || true)" "money back"
    told "The agent that took AC-2 out" "$(said "$out")"; told "What people see" "$(gate "AC written")" ;;
  wrong-pr) # Any address is taken for the pull request. When it can't be read, what was known before counts.
    shop; green; out=$(agent 'check_gates {"ticket":"go"}'); has "$(garden tickets)" "go): 4 of 4"; has "$out" "GitHub didn't say"; hasnt "$(garden ticket go || true)" "GitHub didn't say"
    told "A pull request that isn't there: only the agent is told" "$(echo "$out" | grep -o "GitHub didn.t say[^\"]*")"; told "What people see" "$(garden tickets | grep go)" ;;
  *) fail "no scene $1" ;;
esac
echo "$1: ok"
