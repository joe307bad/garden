#!/bin/sh
# Garden's own end-to-end tests. Each works in an empty git checkout with its own database, and talks
# to the real program as an agent does. usage: check.sh NAME   (needs `garden` and git on PATH)
set -eu
root=$(cd "$(dirname "$0")/../../.." && pwd); work=$(mktemp -d); trap 'exec 3>&- 2>/dev/null; rm -rf "$work"' EXIT; cd "$work"
export GARDEN_DB="$work/garden.db" GARDEN_MACHINE=test GARDEN_PLACES="$work/none.toml"
fail() { echo "FAILED: $1"; exit 1; }
has() { case "$1" in *"$2"*) ;; *) fail "expected \"$2\" in: $1" ;; esac; }
hasnt() { case "$1" in *"$2"*) fail "did not expect \"$2\" in: $1" ;; esac; }
hello() {
  echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
  echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
}
call() { echo "{\"jsonrpc\":\"2.0\",\"id\":$1,\"method\":\"tools/call\",\"params\":{\"name\":\"${2%% *}\",\"arguments\":${2#* }}}"; }
# Sends each argument as one tool call, "name {arguments}", in one session, and prints the answers.
agent() { { hello; n=1; for c in "$@"; do call $n "$c"; n=$((n+1)); done; } | garden mcp; }

# A project with one Robot test of its own, tagged with a use case and a criterion.
git init -q -b main .; git config user.email test@example.com; git config user.name test
mkdir tests; cat > tests/shop.robot <<'R'
*** Test Cases ***
It pays
    [Tags]    case:shop/buy/pay    AC-1
    Log    paid
R
git add .; git commit -qm one
# What Robot would write after running it: passed or not.
ran() { cat > output.xml <<X
<?xml version="1.0" encoding="UTF-8"?>
<robot generator="Robot 7.1" rpa="false" schemaversion="5">
<suite id="s1" name="Tests" source="$work/tests">
<suite id="s1-s1" name="Shop" source="$work/tests/shop.robot">
<test id="s1-s1-t1" name="It pays" line="2">
<kw name="Log"><msg time="2024" level="INFO" html="true">&lt;img src="shot.png"&gt;</msg><status status="PASS" start="2024" elapsed="0.010"/></kw>
<tag>case:shop/buy/pay</tag>
<tag>AC-1</tag>
<status status="$1" start="2024" elapsed="0.020">$2</status>
</test>
<status status="$1" start="2024" elapsed="0.020"/>
</suite>
<status status="$1" start="2024" elapsed="0.020"/>
</suite>
</robot>
X
printf 'png' > shot.png; }
shop() {
  agent 'save_app {"id":"shop","name":"Shop","tests":{"folder":"tests"}}' \
    'save_scenario {"app":"shop","id":"buy","name":"Buy","cases":[{"id":"pay","name":"Pay"}]}' \
    'save_ticket {"id":"go","name":"It sells","app":"shop","criteria":["People can pay"],"cases":["shop/buy/pay"],"branch":"main"}' >/dev/null
}

case $1 in
  plan) # An agent plans an application and a ticket; people see it, and the ticket isn't through.
    shop; out=$(garden status); has "$out" "Shop (shop): 1 use cases"; has "$out" "-go): 2 of 4 gates"
    code=0; out=$(garden ticket go) || code=$?; [ $code = 1 ] || fail "exit code $code"; has "$out" "AC-1: People can pay"
    # A new ticket gets a code before its id, and is found by either.
    id=$(garden tickets | sed -n 's/.*(\([a-z0-9]*-go\)).*/\1/p'); case $id in [a-z]???[2-9]-go) ;; *) fail "its id is \"$id\"" ;; esac
    for x in "$id" "${id%-go}"; do has "$(garden ticket "$x" || true)" "AC-1: People can pay"; done
    # Its plan is markdown, kept as written, also when something else changes.
    agent 'save_ticket {"id":"go","plan":"# How\\n\\n- Add a card form"}' 'save_ticket {"id":"go","goal":"Sell"}' >/dev/null; out=$(garden ticket go || true); has "$out" "# How"; has "$out" "- Add a card form" ;;
  files) # A plan is a file in the project, and whoever edits it, there or in Garden, changes both.
    shop; git remote add origin https://example.org/me/shop.git; agent 'save_app {"id":"shop","project":{"git":"https://example.org/me/shop"}}' >/dev/null
    id=$(garden tickets | sed -n 's/.*(\([a-z0-9]*-go\)).*/\1/p'); f=.garden/plans/$id.md
    in_garden() { n=0; until garden ticket "$id" | grep -q "$1"; do n=$((n+1)); [ $n -lt 40 ] || fail "Garden doesn't have \"$1\": $(cat said)"; sleep 0.2; done; }
    in_file() { n=0; until grep -qs "$1" "$f"; do n=$((n+1)); [ $n -lt 40 ] || fail "the file doesn't have \"$1\": $(cat "$f" 2>&1)"; sleep 0.2; done; }
    # An agent's session is open and does nothing: the files are watched all the same.
    mkfifo ask; garden mcp < ask > said 2>&1 & m=$!; exec 3> ask; hello >&3
    mkdir -p .garden/plans; echo "# First, by hand" > "$f"; in_garden "First, by hand"
    echo "# Second, by hand" > "$f"; in_garden "Second, by hand"; sleep 1.5; [ "$(ls .garden/plans)" = "$id.md" ] || fail "there is more than the plan: $(ls .garden/plans)"
    agent 'save_ticket {"id":"go","plan":"# Third, in Garden"}' >/dev/null; in_file "Third, in Garden"
    # An older branch doesn't bring its old plan back.
    git add "$f"; git commit -qm third; git branch old; echo "# Fourth" > "$f"; in_garden Fourth; git commit -qam fourth
    git checkout -q old; sleep 2.5; has "$(garden ticket "$id" || true)" "Fourth"; has "$(cat "$f")" "Third"; [ -z "$(git status --porcelain "$f")" ] || fail "the old branch was changed"
    git checkout -q main; sleep 1.5
    # It ends with the session, and never leaves a watcher behind.
    exec 3>&-; wait $m || true; sleep 0.5; [ -z "$(ps -ax -o command= | grep -F -- "--beside --db $GARDEN_DB" | grep -v grep)" ] || fail "the watcher is still there"
    # A new checkout of the project: an edit there is only an edit.
    git worktree add -q -b more ../more-$$ main; ( cd ../more-$$; echo "# Fifth, elsewhere" > "$f"; garden plans; [ "$(ls .garden/plans)" = "$id.md" ] ) || fail "an edit in a new checkout was taken for two"
    git worktree remove --force ../more-$$; has "$(garden ticket "$id" || true)" "Fifth, elsewhere"
    # Both edited while nothing watched: the file counts, and the other text is beside it.
    echo "# Mine" > "$f"; mv .garden away; agent 'save_ticket {"id":"go","plan":"# Theirs"}' >/dev/null; mv away .garden
    garden plans; has "$(garden ticket "$id" || true)" "Mine"; has "$(cat "${f%.md}.garden.md")" "Theirs"
    # A plan written in Garden alone gets its file, unless somebody took that away.
    agent 'save_ticket {"id":"more","name":"More","app":"shop","plan":"# More of it"}' >/dev/null; f=$(ls .garden/plans/*-more.md); has "$(cat "$f")" "More of it"
    rm "$f"; garden plans; [ ! -e "$f" ] || fail "a deleted file came back" ;;
  refuse) # A bad call is answered, changes nothing, and the session goes on.
    shop; before=$(garden show shop; garden tickets)
    out=$(agent 'save_app {"id":"Not An Id","name":"x"}' 'show {"path":"nowhere"}' 'show {"pth":"shop"}' 'save_ticket {"id":"x","name":"X","app":"shop","cases":["shop/buy/nothing"]}' 'show {"path":"shop"}')
    has "$out" "can't be an id"; has "$out" "no application"; has "$out" "don't fit"; has "$out" "has no use case"; has "$out" "Buy (shop/buy)"
    after=$(garden show shop; garden tickets); [ "$before" = "$after" ] || fail "a refused change was kept: $before / $after" ;;
  together) # Several agents at once lose nothing.
    shop; for i in 1 2 3 4 5; do agent "save_scenario {\"app\":\"shop\",\"id\":\"s$i\",\"name\":\"S$i\"}" >/dev/null & done; wait
    out=$(agent 'show {"path":"shop"}'); for i in 1 2 3 4 5; do has "$out" "(shop/s$i)"; done ;;
  busy) # Agents that hand in results while others, and the app, keep reading are never turned away.
    shop; ran PASS ""; for i in 1 2 3 4 5 6; do (n=0; while [ ! -e over ]; do garden status; done) > "read$i" 2>&1 & done
    hand='add_evidence {"app":"shop","output":"output.xml"}'
    for i in 1 2 3; do agent "$hand" "$hand" "$hand" "$hand" "$hand" "$hand" "$hand" "$hand" "save_ticket {\"id\":\"t$i\",\"name\":\"T$i\",\"app\":\"shop\"}" > "wrote$i" 2>&1 & w="${w:-} $!"; done
    wait $w; touch over; wait
    ! grep -i "busy\|isError" read? wrote? > turned || fail "somebody was turned away $(wc -l < turned) times: $(head -2 turned)"
    [ "$(cat wrote? | grep -c "1 passed, 0 failed")" = 24 ] || fail "not every run was recorded"
    out=$(garden tickets); for i in 1 2 3; do has "$out" "T$i ("; has "$out" "-t$i)"; done ;;
  live) # While Robot runs, everybody can see which step it is at, as the test's file has it.
    command -v robot >/dev/null || { echo "live: skipped, it needs Robot Framework"; exit 0; }
    printf '*** Test Cases ***\nIt pays\n    [Tags]    case:shop/buy/pay\n    Log    before\n    FOR    ${i}    IN    1    2\n        Sleep    2s\n    END\n    Log    after\nIt refunds\n    Fail    no money\n' > tests/shop.robot
    shop; mkfifo ask; garden mcp < ask > said & exec 3> ask; { hello; call 1 'start_run {"app":"shop","agent":"Tester"}'; } >&3
    n=0; until grep -q 'robot --listener' said; do n=$((n+1)); [ $n -lt 50 ] || fail "no turn: $(cat said)"; sleep 0.2; done
    run=$(grep -o "cd '[^\\]*robot --listener [^\\]*" said | head -1); sh -c "$run" > robot.log 2>&1 & r=$!
    n=0; until garden status | grep -q 'at test 1 of 2, It pays, step 2 of 3: FOR'; do n=$((n+1)); [ $n -lt 60 ] || fail "it doesn't say where it is: $(garden status; tail -3 robot.log)"; sleep 0.1; done
    wait $r || true; hasnt "$(garden status)" "at test"; has "$(garden status)" "running: shop"
    # What the run has recorded so far is kept once, and goes with a turn that hands nothing in.
    turn=$(grep -o 'GARDEN_TURN=[^ ]*' said | head -1 | cut -d= -f2); printf 'a picture' > now.png; kept=$(shasum -a 256 now.png | cut -d' ' -f1).png
    echo "{\"running\":true,\"tests\":[{\"name\":\"It pays\",\"state\":\"running\",\"shots\":[{\"file\":{\"about\":\"$PWD/now.png\"},\"step\":\"Log\"}]}]}" > live.json
    garden progress "$turn" live.json; [ -n "$(find . -name "$kept")" ] || fail "the picture isn't kept"
    rm now.png; garden progress "$turn" live.json
    call 2 'end_run {"app":"shop"}' >&3; n=0; until ! garden status | grep -q 'running: shop'; do n=$((n+1)); [ $n -lt 50 ] || fail "the turn doesn't end"; sleep 0.1; done
    n=0; while [ -n "$(find . -name "$kept")" ]; do n=$((n+1)); [ $n -lt 50 ] || fail "the picture stays"; sleep 0.1; done
    exec 3>&-; wait; hasnt "$(garden status)" "running: shop" ;;
  working) # An agent says which gate of which ticket it is at; others see it until it goes on, stops or is gone.
    shop; agent 'start_run {"app":"shop"}' >/dev/null; before=$(garden ticket go || true); hasnt "$before" "in progress"
    see() { n=0; until garden tickets | grep -q "$1"; do n=$((n+1)); [ $n -lt 50 ] || fail "nobody sees \"$1\": $(garden tickets; cat a.said b.said)"; sleep 0.2; done; }
    gone() { n=0; while garden tickets | grep -q "$1"; do n=$((n+1)); [ $n -lt 50 ] || fail "\"$1\" stays: $(garden tickets)"; sleep 0.2; done; }
    mkfifo a.ask b.ask; garden mcp < a.ask > a.said 2>&1 & a=$!; exec 3> a.ask; garden mcp < b.ask > b.said 2>&1 & b=$!; exec 4> b.ask; hello >&3; hello >&4
    call 1 'start_work {"ticket":"go","gate":"criteria","agent":"Claude"}' >&3; see "AC written in progress by Claude"
    has "$(garden ticket go || true)" "passed: AC written (criteria), 1 written; in progress by Claude"
    # On to the next one, and somebody else at work on the same ticket, and on the same gate.
    call 2 'start_work {"ticket":"go","gate":"passed"}' >&3; see "Scenario passed in progress by Claude"; gone "AC written in progress"
    call 1 'start_work {"ticket":"go","gate":"shots","agent":"Helper"}' >&4; see "Screenshots in the PR in progress by Helper"; see "Scenario passed in progress by Claude"
    call 2 'start_work {"ticket":"go","gate":"passed","agent":"Helper"}' >&4; see "Scenario passed in progress by Claude and Helper"
    # What isn't there is refused, and changes nothing.
    call 3 'start_work {"ticket":"nope","gate":"passed"}' >&3; call 4 'start_work {"ticket":"go","gate":"nope"}' >&3
    n=0; until grep -q "nope: isn't one of the ticket's gates, which are criteria, scenario, passed, shots" a.said && grep -q "nope: there is no such ticket" a.said; do n=$((n+1)); [ $n -lt 50 ] || fail "it isn't refused: $(cat a.said)"; sleep 0.2; done
    see "Scenario passed in progress by Claude and Helper"
    # Other things that are noted of this machine leave it alone, and no gate stands differently for it.
    agent 'start_run {"app":"shop"}' >/dev/null; see "Scenario passed in progress by Claude and Helper"
    [ "$(garden ticket go | sed 's/; in progress by.*//' || true)" = "$before" ] || fail "a gate changed: $(garden ticket go)"
    # Every now and then it is said again, so that a machine that is turned off isn't believed for ever.
    first=$(sqlite3 garden.db "select max(value ->> 'at') from machines, json_each(report, '$.working')")
    n=0; while [ "$(sqlite3 -cmd '.timeout 3000' garden.db "select min(value ->> 'at') > '$first' from machines, json_each(report, '$.working')")" != 1 ]; do n=$((n+1)); [ $n -lt 80 ] || fail "nobody hears that they still work"; sleep 0.5; done
    # One stops, and the other stays. One that is cut off without a word goes too.
    call 5 'end_work {}' >&3; see "Scenario passed in progress by Helper"; gone Claude
    kill -9 $b; gone "in progress"; exec 3>&- 4>&-; wait $a || true ;;
  locked) # With the screen locked, as when the lid is closed, a Mac application's window is still recorded.
    [ "$(uname)" = Darwin ] && command -v robot >/dev/null && command -v ffmpeg >/dev/null || { echo "locked: skipped, it needs a Mac with Robot Framework and ffmpeg"; exit 0; }
    cat > w.m <<'M'
#import <Cocoa/Cocoa.h>
int main(void) { @autoreleasepool { [NSApplication sharedApplication]; [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
  NSWindow *w = [[NSWindow alloc] initWithContentRect:NSMakeRect(50, 50, 300, 200) styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
  w.contentView.wantsLayer = YES; w.contentView.layer.backgroundColor = NSColor.systemRedColor.CGColor; [w orderBack:nil]; [NSApp run]; } return 0; }
M
    clang -fobjc-arc -framework Cocoa w.m -o w || fail "the test's own window didn't compile"
    printf '*** Settings ***\nLibrary    Process\n*** Test Cases ***\nA window\n    Start Process    %s/w\n    Sleep    4s\n    [Teardown]    Terminate All Processes\n' "$PWD" > w.robot
    garden listener garden_listener.py; GARDEN_OWN_ALWAYS=1 robot --listener garden_listener.py --outputdir out w.robot > robot.log 2>&1 || fail "$(tail -3 robot.log)"
    has "$(cat out/garden.json)" '"video": "garden/test-1'; shot=$(ls out/garden/shot-*.png | head -1); [ -s "$shot" ] || fail "no picture"
    [ "$(sips -g pixelWidth "$shot" | awk '/pixelWidth/{print $2}')" = 600 ] || fail "the picture isn't the window's" ;;
  evidence) # A run handed in is recorded at its commit, with its pictures, and a failure says why.
    shop; has "$(agent 'start_run {"app":"shop"}')" "It is your turn"
    ran FAIL "it didn't pay"; out=$(agent 'add_evidence {"app":"shop","output":"output.xml"}' 'show {"path":"shop/buy/pay"}')
    has "$out" "1 failed; 1 screenshots"; has "$out" "FAILED at $(git rev-parse --short=7 HEAD)"; has "$out" "it didn't pay"; has "$out" "without Garden's listener"
    ran PASS ""; has "$(agent 'add_evidence {"app":"shop","output":"output.xml"}')" "1 passed, 0 failed"
    # A test that was skipped didn't fail: it is said, and what was known of it stays.
    ran SKIP "no till here"; out=$(agent 'add_evidence {"app":"shop","output":"output.xml"}' 'show {"path":"shop/buy/pay"}')
    has "$out" "0 passed, 0 failed"; has "$out" "skipped: It pays, no till here"; has "$out" "passed at $(git rev-parse --short=7 HEAD)"; hasnt "$out" "FAILED" ;;
  gates) # The usual steps count only results from the newest commit, and the ticket says what is left.
    shop; ran PASS ""; agent 'add_evidence {"app":"shop","ticket":"go","output":"output.xml"}' >/dev/null
    out=$(agent 'check_gates {"ticket":"go"}'); has "$out" "passed: AC written"; has "$out" "passed: Scenario written"; has "$out" "passed: Scenario passed"; has "$out" "not passed: Screenshots in the PR (shots), no pull request yet"
    echo more >> tests/shop.robot; git commit -qam two
    out=$(agent 'check_gates {"ticket":"go"}'); has "$out" "not passed: Scenario passed"; has "$out" "not $(git rev-parse --short=7 HEAD)"
    has "$(agent 'add_evidence {"app":"shop","ticket":"go","output":"output.xml"}' 'check_gates {"ticket":"go"}')" "passed: Scenario passed"
    # The PR shows the screenshots: its address, and a link to them, are handed in. GitHub can't be
    # asked about example.org, so the commit last checked stands.
    out=$(agent 'save_ticket {"id":"go","pr":"https://example.org/pull/1"}' 'check_gates {"ticket":"go"}'); has "$out" "not passed: Screenshots in the PR (shots), no link to the screenshots"
    out=$(agent 'add_evidence {"ticket":"go","gate":"shots","link":"https://example.org/pull/1#comment-1"}' 'check_gates {"ticket":"go"}'); has "$out" "passed: Screenshots in the PR"; has "$out" "for Shop: through every gate" ;;
  wrong) # An agent in the wrong folder, or on a branch without the tests, wipes no result or picture.
    # Shop doesn't say which repository it is in, so any checkout is taken for it.
    shop; ran PASS ""; agent 'add_evidence {"app":"shop","output":"output.xml"}' >/dev/null
    home=$PWD; before=$(garden show shop/buy/pay; garden tickets); has "$before" "passed at"
    files=$(ls "$work/files"); [ -n "$files" ] || fail "no picture was kept"
    same() { cd "$home"; [ "$before" = "$(garden show shop/buy/pay; garden tickets)" ] || fail "$1 changed: $(garden show shop/buy/pay)"; [ "$files" = "$(ls "$work/files")" ] || fail "$1 took pictures away"; }
    git init -q -b main "$work/other"; cd "$work/other"; git config user.email test@example.com; git config user.name test; git commit -q --allow-empty -m other
    out=$(agent 'start_run {"app":"shop"}'); has "$out" "is this the right folder? Nothing was changed"; hasnt "$out" "It is your turn"; same "start_run in an empty folder"
    cd "$work/other"; out=$(agent "add_evidence {\"app\":\"shop\",\"output\":\"$home/output.xml\"}"); has "$out" "Nothing was changed"; same "add_evidence in an empty folder"
    cd "$work/other"; has "$(agent 'check_gates {"ticket":"go"}')" "weren't read again"
    # A folder with tests of its own can't be told apart, but the results are back with the files,
    # even when a run was handed in from there and old runs were cleared.
    cd "$work/other"; mkdir tests; printf '*** Test Cases ***\nOther\n    Log    x\n' > tests/other.robot
    has "$(agent 'start_run {"app":"shop"}')" "It is your turn"
    sed -e 's/It pays/Other/' -e "s#$work/tests/shop.robot#$work/other/tests/other.robot#" "$home/output.xml" > output.xml; printf 'other' > shot.png
    has "$(agent 'add_evidence {"app":"shop","output":"output.xml"}')" "1 passed"
    cd "$home"; has "$(agent 'start_run {"app":"shop"}' 'end_run {}')" "It is your turn"
    has "$(garden show shop/buy/pay)" "passed at"; for f in $files; do [ -f "$work/files/$f" ] || fail "picture $f was thrown away"; done
    garden show shop/buy/pay | grep -q . && has "$(agent 'show {"path":"shop/buy/pay"}')" "1 screenshots" ;;
  needs) # What a garden.toml says is needed is installed, and what can't be stops a run and says why.
    export HOME="$work/home"; mkdir -p "$HOME" .garden; shop
    cat > .garden/garden.toml <<'T'
[app]
id = "shop"
name = "Shop"
[[need]]
id = "till"
name = "Till 1.2"
check = "till --version"
expect = "1.2"
install = "echo x >> installs; mkdir -p ~/tools && printf '#!/bin/sh\necho till 1.2\n' > ~/tools/till && chmod +x ~/tools/till"
path = ["~/tools"]
[[need]]
id = "licence"
name = "A licence"
check = "test -f ~/licence"
help = "Ask the shopkeeper for one."
T
    out=$(agent 'diagnose {"app":"shop","fix":false}'); has "$out" "2 of 2 things"; [ ! -e installs ] || fail "only looking installed something"
    out=$(agent 'start_run {"app":"shop"}'); has "$out" "installed: Till 1.2"; has "$out" "MISSING: A licence"; has "$out" "Ask the shopkeeper"; hasnt "$out" "It is your turn"
    hasnt "$(garden status)" "running:"; has "$(garden status)" "can't be built and tested on test yet"; has "$(agent 'show_ticket {"ticket":"go"}')" "Ask the shopkeeper"
    touch "$HOME/licence"; out=$(agent 'start_run {"app":"shop"}'); has "$out" "It is your turn"; has "$out" "PATH='$HOME/tools'"
    has "$(garden status)" "ready to build and test on test"; [ "$(wc -l < installs | tr -d ' ')" = 1 ] || fail "installed more than once"
    # Another application's checkout runs none of it.
    git init -q "$work/other"; cd "$work/other"; mkdir .garden; sed 's/"shop"/"blog"/; s/till --version/touch ran; false/' ../.garden/garden.toml > .garden/garden.toml
    agent 'diagnose {"app":"shop"}' >/dev/null; [ ! -e ran ] || fail "ran another application's commands" ;;
  number) # A benchmark is a gate with a number and a limit.
    shop; agent 'save_ticket {"id":"go","gates":[{"id":"fast","name":"Pays in under 10 ms","needs":"number","unit":"ms","under":10}]}' >/dev/null
    agent 'add_evidence {"ticket":"go","gate":"fast","number":25}' >/dev/null; has "$(agent 'check_gates {"ticket":"go"}')" "not passed: Pays in under 10 ms"
    agent 'add_evidence {"ticket":"go","gate":"fast","number":4}' >/dev/null; has "$(agent 'check_gates {"ticket":"go"}')" "passed: Pays in under 10 ms" ;;
  queue) # One version of an application runs at a time on a machine, and a turn ends with its agent.
    shop; mkfifo in; garden mcp < in > first.out & first=$!; exec 3> in
    { hello; call 1 'start_run {"app":"shop","branch":"one","agent":"first"}'; } >&3
    n=0; until grep -q "your turn" first.out; do n=$((n+1)); [ $n -lt 50 ] || fail "the first never got a turn"; sleep 0.1; done
    out=$(agent 'start_run {"app":"shop","branch":"two","agent":"second"}'); has "$out" "Not your turn"; has "$out" "by first"
    has "$(garden status)" "running: shop one"
    exec 3>&-; wait $first
    has "$(agent 'start_run {"app":"shop","branch":"two"}')" "It is your turn" ;;
  update) # The Mac app replaces itself with a newer release, and with nothing else.
    [ "$(uname)" = Darwin ] || { echo "update: skipped, it needs a Mac"; exit 0; }
    made() { # made FOLDER VERSION: an app with an updater, sealed as a release's is
      mkdir -p "$1/Garden.app/Contents/MacOS"; cp /usr/bin/true "$1/Garden.app/Contents/MacOS/Garden"
      echo '<plist version="1.0"><dict/></plist>' > "$1/Garden.app/Contents/Info.plist"
      for x in "CFBundleExecutable Garden" "CFBundleIdentifier ${3:-test.garden}" "CFBundleShortVersionString $2" "CFBundleVersion 1" "LSMinimumSystemVersion 26.0" "CFBundlePackageType APPL"; do plutil -insert "${x% *}" -string "${x#* }" "$1/Garden.app/Contents/Info.plist"; done
      echo '<plist version="1.0"><dict/></plist>' > rights; codesign -s - --force --entitlements rights "$1/Garden.app" 2>/dev/null
      sh "$root/garden/mac/updater.sh" "$1/Garden.app" "$(command -v garden)" >/dev/null 2>&1 || fail "the updater can't be put in"
    }
    released() { # released VERSION [SUM]: what GitHub would say
      rm -f new.zip; ditto -c -k --keepParent new/Garden.app new.zip
      echo "{\"tag_name\":\"v$1\",\"assets\":[{\"name\":\"Garden-$1-mac.zip\",\"browser_download_url\":\"file://$PWD/new.zip\",\"digest\":\"sha256:${2:-$(shasum -a 256 new.zip | cut -d' ' -f1)}\"}]}" > latest.json
    }
    version() { plutil -extract CFBundleShortVersionString raw apps/Garden.app/Contents/Info.plist; }
    export GARDEN_RELEASES="file://$PWD/latest.json"; own="$PWD/apps/Garden.app/Contents/Helpers/Garden Updater.app/Contents/MacOS/garden"
    made apps 0.0.9; ln -s "$own" linked
    refuse() { out=$("$own" 2>&1) && fail "it took $1"; has "$out" "$2"; [ "$(version)" = 0.0.9 ] || fail "$1 took its place"; codesign --verify --strict --deep apps/Garden.app || fail "$1 broke it"; [ ! -e apps/.Garden-update ] || fail "it left something behind"; }
    made new 0.0.10; released 0.0.10 "$(printf %064d 0)"; refuse "a damaged download" "isn't what GitHub says"
    released 0.0.11; refuse "another version" "another version"
    echo x >> new/Garden.app/Contents/Info.plist; released 0.0.10; refuse "a broken seal" "signature is broken"
    rm -rf new; made new 0.0.10 test.other; released 0.0.10; refuse "another app" "another app"
    rm -rf new; made new 0.0.8; released 0.0.8; has "$("$own")" "0.0.9 is the newest"
    rm -rf new; made new 0.0.10; released 0.0.10; has "$(./linked update)" "0.0.9 is now 0.0.10"; [ "$(version)" = 0.0.10 ] || fail "it isn't replaced"
    has "$(./linked)" "0.0.10 is the newest"; [ "$(ls -A apps)" = Garden.app ] || fail "it left something behind"
    out=$(garden update 2>&1) && fail "a \`garden\` without an app updates"; has "$out" "isn't the" ;;
  rename) # Anything can be renamed; tickets follow, and tests tagged with the old id still count.
    shop; ran PASS ""; agent 'add_evidence {"app":"shop","output":"output.xml"}' >/dev/null
    out=$(agent 'rename {"path":"shop/buy","id":"purchase","name":"Purchase"}' 'show {"path":"shop/purchase/pay"}' 'show_ticket {"ticket":"go"}')
    has "$out" "passed at"; has "$out" "shop/purchase/pay"; hasnt "$out" "shop/buy/pay" ;;
  *) fail "there is no test $1" ;;
esac
echo "$1: ok"
