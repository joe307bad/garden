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
  versions) # Several versions of Garden start runs on one machine, and each run has its own version's listener.
    command -v robot >/dev/null || { echo "versions: skipped, it needs Robot Framework"; exit 0; }
    export HOME="$work/home"; mkdir -p "$HOME"; shop
    # Another version: this one, with a listener that indents its garden.json by 2 and not by 1.
    python3 - "$(command -v garden)" "$work/other-garden" <<'P'
import sys
was = open(sys.argv[1], 'rb').read()
assert was.count(b'f, indent=1)') == 1, "the listener isn't in the program as it was"
open(sys.argv[2], 'wb').write(was.replace(b'f, indent=1)', b'f, indent=2)'))
P
    chmod +x other-garden; [ "$(uname)" != Darwin ] || codesign -s - --force other-garden 2>/dev/null
    other() { { hello; call 1 "$1"; } | "$work/other-garden" mcp; }
    command_of() { echo "$1" | grep -o "cd '[^\\]*robot --listener [^\\]*" | head -1; }
    listener_of() { echo "$1" | sed "s/.*--listener '\([^']*\):5'.*/\1/"; }
    out_of() { echo "$1" | sed "s/.*--outputdir '\([^']*\)'.*/\1/"; }
    sum() { shasum -a 256 "$1" | cut -d' ' -f1; }
    # On a Mac the run opens a window, behind all others, and the listener records it as on a locked screen.
    look=Log; pictures=no
    if [ "$(uname)" = Darwin ] && command -v ffmpeg >/dev/null && xcode-select -p >/dev/null 2>&1; then
      pictures=yes; look="$work/w"; cat > w.m <<'M'
#import <Cocoa/Cocoa.h>
int main(void) { @autoreleasepool { [NSApplication sharedApplication]; [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
  NSWindow *w = [[NSWindow alloc] initWithContentRect:NSMakeRect(50, 50, 520, 160) styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
  w.title = @"A run that started before another version's"; w.contentView.wantsLayer = YES; w.contentView.layer.backgroundColor = NSColor.whiteColor.CGColor;
  NSTextField *t = [NSTextField wrappingLabelWithString:[NSString stringWithUTF8String:getenv("SAYS") ?: ""]]; t.frame = NSMakeRect(20, 20, 480, 120); t.textColor = NSColor.blackColor; t.font = [NSFont systemFontOfSize:15];
  [w.contentView addSubview:t]; [w orderBack:nil]; [NSApp run]; } return 0; }
M
      clang -fobjc-arc -framework Cocoa w.m -o w || fail "the test's own window didn't compile"
      printf '*** Settings ***\nLibrary    Process\n*** Test Cases ***\nIt pays\n    [Tags]    case:shop/buy/pay\n    Start Process    %s\n    Sleep    5s\n    [Teardown]    Terminate All Processes\n' "$look" > tests/shop.robot
    else printf '*** Test Cases ***\nIt pays\n    [Tags]    case:shop/buy/pay\n    Sleep    3s\n' > tests/shop.robot; fi
    robots="$work/robot"; mkdir -p "$robots/__pycache__"
    # Left by versions that no session uses any more; one was used yesterday.
    for x in 111111111111 222222222222; do echo "# $x" > "$robots/garden_listener_$x.py"; echo x > "$robots/__pycache__/garden_listener_$x.cpython-313.pyc"; done
    touch -t 202001010000 "$robots/garden_listener_111111111111.py"

    # This version starts a run. While it goes on, another version starts one, and an old one that
    # knows only one name writes its listener there.
    first=$(command_of "$(agent 'start_run {"app":"shop"}')"); [ -n "$first" ] || fail "this version got no turn"
    mine=$(listener_of "$first"); before=$(sum "$mine")
    ! ls "$robots" "$robots/__pycache__" | grep 111111111111 || fail "a listener nobody used for years is still there"
    [ -e "$robots/garden_listener_222222222222.py" ] || fail "a listener used lately was taken away"
    SAYS="Started by one version of Garden. Its listener is $(basename "$mine"), and stays so while other versions start runs." GARDEN_OWN_ALWAYS=1 sh -c "$first" > first.log 2>&1 & r=$!
    n=0; until [ -e "$(out_of "$first")/garden" ]; do n=$((n+1)); [ $n -lt 150 ] || fail "the first run doesn't start: $(tail -3 first.log)"; sleep 0.1; done
    second=$(command_of "$(other 'start_run {"app":"shop"}')"); [ -n "$second" ] || fail "the other version got no turn"
    theirs=$(listener_of "$second"); [ "$mine" != "$theirs" ] || fail "both versions use $mine"
    echo 'raise Exception("an old listener")' > "$robots/garden_listener.py"
    [ "$(sum "$mine")" = "$before" ] || fail "the other version wrote over $mine"
    wait $r || fail "the first run: $(tail -3 first.log)"
    GARDEN_OWN_ALWAYS=1 sh -c "$second" > second.log 2>&1 || fail "the second run: $(tail -3 second.log)"
    # A run of this version after that, with the command it was given before.
    again="$work/again"; sh -c "$(echo "$first" | sed "s#--outputdir '[^']*'#--outputdir '$again'#")" > again.log 2>&1 || fail "the run after that: $(tail -3 again.log)"
    # What each run left says which listener it had.
    for x in "$(out_of "$first")" "$again"; do grep -q '^ "tests"' "$x/garden.json" || fail "a run of this version had another's listener: $(head -3 "$x/garden.json")"; done
    grep -q '^  "tests"' "$(out_of "$second")/garden.json" || fail "the other version's run had this one's listener"
    echo "this version: $(basename "$mine"), the other: $(basename "$theirs")"; ls "$robots"
    if [ $pictures = yes ]; then
      shot=$(ls "$(out_of "$first")"/garden/shot-*.png | tail -1); [ -s "$shot" ] || fail "the first run has no picture"
      has "$(cat "$(out_of "$first")/garden.json")" '"video": "garden/test-1'
      [ -z "${GARDEN_TEST_PICTURE:-}" ] || cp "$shot" "$GARDEN_TEST_PICTURE"
    fi ;;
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
