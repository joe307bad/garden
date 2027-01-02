#!/bin/sh
# Garden's own end-to-end tests. Each works in an empty git checkout with its own database, and talks
# to the real program as an agent does. usage: check.sh NAME   (needs `garden` and git on PATH)
set -eu
root=$(cd "$(dirname "$0")/../../.." && pwd); work=$(mktemp -d); sessions=''; trap 'finish' EXIT; cd "$work"
unset GARDEN_TURN # of the run this is a part of: the runs in here have turns of their own
export GARDEN_DB="$work/garden.db" GARDEN_MACHINE=test GARDEN_PLACES="$work/none.toml"
# Agents' sessions write in the folder until they have ended, so it goes only then.
finish() { : > "$work/enough"; exec 3>&- 4>&- 5>&- 6>&-; [ -z "$sessions" ] || wait $sessions || true; rm -rf "$work"; }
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

# Agents whose sessions stay open, each with a number from 3 on, and the program it uses if not `garden`.
session() { mkfifo "in$1"; "${2:-garden}" mcp < "in$1" > "out$1" 2>&1 & sessions="$sessions $!"; eval "exec $1> in$1"; echo 0 > "n$1"; hello >&"$1"; }
# ask NUMBER "name {arguments}": prints the answer, as the agent reads it.
ask() {
  i=$(($(cat "n$1") + 1)); echo $i > "n$1"; call $i "$2" >&"$1"; n=0
  until grep -q "\"id\":$i[,}]" "out$1"; do n=$((n+1)); [ $n -lt 300 ] || fail "no answer to $2: $(cat "out$1")"; sleep 0.1; done
  grep "\"id\":$i[,}]" "out$1" | python3 -c 'import json, sys; print(json.loads(sys.stdin.readline())["result"]["content"][0]["text"])'
}
# back AGENT FIELD SECONDS: as if `asked`, `heard` or the run's `at` in the agent's turn were that long ago.
back() { python3 - "$@" <<'P'
import datetime, json, os, sqlite3, sys
agent, field, seconds = sys.argv[1:]
db = sqlite3.connect(os.environ['GARDEN_DB'], timeout=20)
found = 0
db.execute('BEGIN IMMEDIATE')
for id, text in db.execute('SELECT id, turn FROM turns').fetchall():
    t = json.loads(text)
    if t.get('agent') != agent: continue
    when = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=float(seconds))).strftime('%Y-%m-%dT%H:%M:%SZ')
    if field == 'at': t['live']['at'] = when
    elif seconds == '0': t[field] = ''
    else: t[field] = when
    db.execute('UPDATE turns SET turn = ? WHERE id = ?', (json.dumps(t), id)); found += 1
db.commit()
assert found == 1, '%d turns of %s' % (found, agent)
P
}
# The text of the last answer in what an agent got, up to PATTERN if there is one.
answer() { printf '%s\n' "$1" | tail -1 | python3 -c 'import json, sys; t = json.loads(sys.stdin.read())["result"]["content"][0]["text"]; print(t.split(sys.argv[1])[0] if sys.argv[1:] else t)' ${2+"$2"}; }
# What the picture of a test shows: a heading, then what was said, without this machine's folders.
told() { echo; echo "== $1"; echo "$2" | sed "s|/private$work|~/shop|g; s|$work|~/shop|g; s|$root/||g"; }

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
  alike) # An agent gives a new ticket an id whose words are taken. It is told so, and nothing changes.
    shop; agent 'save_app {"id":"till","name":"Till"}' 'save_ticket {"id":"viewer","name":"Look at a picture","app":"shop","goal":"Pictures are small","criteria":["It fills the window","It closes"],"cases":["shop/buy/pay"],"plan":"# How\\n\\n- One window"}' >/dev/null
    whole=$(garden tickets | sed -n 's/.*(\([a-z0-9]*-viewer\)).*/\1/p'); before=$(garden ticket viewer || true; garden tickets); has "$before" "It fills the window"
    same() { [ "$before" = "$(garden ticket viewer || true; garden tickets)" ] || fail "$1 changed it: $(garden ticket viewer)"; }
    out=$(answer "$(agent 'save_ticket {"id":"viewer","name":"Play a film","app":"till","goal":"Films","criteria":["It plays"],"plan":"# Film"}')"); for x in "$whole" "Look at a picture" "of Shop" "Nothing was changed"; do has "$out" "$x"; done; same "a new ticket of another application"
    # Its plan, written as a file first as agents are told to, takes nobody else's place either.
    # Also where the other one has a file of its own, and where its file is gone.
    mkdir -p .garden/plans
    printf '# Film\n\nA player.\n' > .garden/plans/viewer.md; out=$(answer "$(agent 'save_ticket {"id":"viewer","name":"Play a film","app":"till"}')"); has "$out" "Nothing was changed"; same "the new ticket's plan file"; has "$(cat .garden/plans/viewer.md)" "A player"; agent 'show_ticket {"ticket":"go"}' >/dev/null; same "the file, once more"
    printf '# How\n\n- One window\n' > ".garden/plans/$whole.md"; agent 'show_ticket {"ticket":"go"}' >/dev/null; rm ".garden/plans/$whole.md"; agent 'show_ticket {"ticket":"go"}' >/dev/null; same "the file, with the other's own gone"
    git add .garden/plans/viewer.md; git commit -qm Film; agent 'show_ticket {"ticket":"go"}' >/dev/null; same "the file, committed"
    echo "More." >> .garden/plans/viewer.md; agent 'show_ticket {"ticket":"go"}' >/dev/null; same "the file, committed and changed"; git rm -qf .garden/plans/viewer.md; git commit -qm "No film"
    told "A new ticket for Till, whose words a ticket of Shop has" "$out"
    out=$(answer "$(agent 'save_ticket {"id":"viewer","name":"Play a film","criteria":["It plays"]}')"); has "$out" "$whole"; has "$out" "To change that ticket, give its whole id"; same "another name"
    told "Another name, for one of the same application" "$out"
    # Words alone are enough when nothing speaks against it, and so is everything as it is.
    out=$(answer "$(agent 'save_ticket {"id":"viewer","name":"Look at a picture","app":"shop","branch":"viewer"}')"); has "$out" "Saved $whole"; hasnt "$out" "Replaced"
    # With the whole id all of it changes, its application too, and the answer has what was there before.
    call='save_ticket {"id":"WHOLE","name":"Play a film","app":"till","goal":"Films","criteria":["It plays"],"cases":[],"plan":"# Film"}'
    said=$(agent "$(echo "$call" | sed "s/WHOLE/$whole/")"); out=$(answer "$said")
    for x in "Saved $whole" "Replaced, as it was before:" "name: Look at a picture" "app: shop" "goal: Pictures are small" "- It fills the window" "- It closes" "cases: shop/buy/pay" "- One window"; do has "$out" "$x"; done
    told "With the whole id, the answer says what was replaced" "$(echo "$out" | sed '/Nobody is signed in/d')"
    now=$(garden ticket "$whole" || true); for x in "Play a film" "for Till" "AC-1: It plays" "# Film"; do has "$now" "$x"; done; hasnt "$now" "It closes"
    # Other words make another ticket.
    agent 'save_ticket {"id":"player","name":"Play a song","app":"shop"}' >/dev/null; has "$(garden tickets)" "-player)"; has "$(garden tickets)" "$whole"
    # A file with only the words goes on being the ticket's own on a branch from before it got its whole name.
    plan() { agent 'show_ticket {"ticket":"player"}' >/dev/null; has "$(garden ticket player || true)" "$1"; }
    song=$(garden tickets | sed -n 's/.*(\([a-z0-9]*-player\)).*/\1/p'); mkdir -p .garden/plans; echo "# One" > .garden/plans/player.md; plan "# One"
    git add .garden/plans; git commit -qm One; git branch before; git mv .garden/plans/player.md ".garden/plans/$song.md"; echo "# Two" > ".garden/plans/$song.md"; plan "# Two"; git commit -qam Two
    git checkout -q before; plan "# Two"; echo "# Three" > .garden/plans/player.md; plan "# Three"
    # What an older Garden noted doesn't say which file it was. A new ticket's file is no more the other one's for that.
    git checkout -q -f main; echo "# Four" > ".garden/plans/$song.md"; plan "# Four"; git rm -qf ".garden/plans/$song.md"; git commit -qm Gone
    sed 's/,"file":"[^"]*"//g' "$GARDEN_DB.plans.json" > noted; has "$(cat noted)" '"hash"'; hasnt "$(cat noted)" '"file"'; cp noted "$GARDEN_DB.plans.json"; mkdir -p .garden/plans
    echo "# Another song" > .garden/plans/player.md; plan "# Four" ;;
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
    turn=$(grep -o 'GARDEN_TURN=[^ ]*' said | head -1 | cut -d= -f2 | tr -d "'"); printf 'a picture' > now.png; kept=$(shasum -a 256 now.png | cut -d' ' -f1).png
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
    # A run needs its turn, and that lasts as long as its agent's session. Only runs of different
    # applications have a turn at the same time, so the other version tests one of its own.
    agent 'save_app {"id":"stall","name":"Stall","tests":{"folder":"tests"}}' >/dev/null
    session 3; session 4 "$work/other-garden"
    command_of() { echo "$1" | grep -o "cd '[^\\]*robot --listener [^\\]*" | head -1; }
    listener_of() { echo "$1" | sed "s/.*--listener '\([^']*\):5'.*/\1/"; }
    # The command, with a folder of its own for what it leaves: Garden names them by the second.
    into() { echo "$2" | sed "s#--outputdir '[^']*'#--outputdir '$work/$1'#"; }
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
    first=$(command_of "$(ask 3 'start_run {"app":"shop"}')"); [ -n "$first" ] || fail "this version got no turn"
    mine=$(listener_of "$first"); before=$(sum "$mine")
    ! ls "$robots" "$robots/__pycache__" | grep 111111111111 || fail "a listener nobody used for years is still there"
    [ -e "$robots/garden_listener_222222222222.py" ] || fail "a listener used lately was taken away"
    SAYS="Started by one version of Garden. Its listener is $(basename "$mine"), and stays so while other versions start runs." GARDEN_OWN_ALWAYS=1 sh -c "$(into first "$first")" > first.log 2>&1 & r=$!
    n=0; until [ -e first/garden ]; do n=$((n+1)); [ $n -lt 150 ] || fail "the first run doesn't start: $(tail -3 first.log)"; sleep 0.1; done
    second=$(command_of "$(ask 4 'start_run {"app":"stall"}')"); [ -n "$second" ] || fail "the other version got no turn"
    theirs=$(listener_of "$second"); [ "$mine" != "$theirs" ] || fail "both versions use $mine"
    echo 'raise Exception("an old listener")' > "$robots/garden_listener.py"
    [ "$(sum "$mine")" = "$before" ] || fail "the other version wrote over $mine"
    wait $r || fail "the first run: $(tail -3 first.log)"
    GARDEN_OWN_ALWAYS=1 sh -c "$(into second "$second")" > second.log 2>&1 || fail "the second run: $(tail -3 second.log)"
    # A run of this version after that, with the command it was given before.
    sh -c "$(into again "$first")" > again.log 2>&1 || fail "the run after that: $(tail -3 again.log)"
    # A run without a turn is skipped, and would prove nothing.
    for x in first second again; do has "$(cat $x.log)" "1 test, 1 passed, 0 failed"; done
    # What each run left says which listener it had.
    for x in first again; do grep -q '^ "tests"' "$x/garden.json" || fail "a run of this version had another's listener: $(head -3 "$x/garden.json")"; done
    grep -q '^  "tests"' second/garden.json || fail "the other version's run had this one's listener"
    echo "this version: $(basename "$mine"), the other: $(basename "$theirs")"; ls "$robots"
    if [ $pictures = yes ]; then
      shot=$(ls first/garden/shot-*.png | tail -1); [ -s "$shot" ] || fail "the first run has no picture"
      has "$(cat first/garden.json)" '"video": "garden/test-1'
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
  branches) # Two tickets on branches of their own: what is done for one never changes how the other stands.
    shop; agent 'save_scenario {"app":"shop","id":"buy","name":"Buy","cases":[{"id":"refund","name":"Refund"}]}' \
      'save_ticket {"id":"refunds","name":"It refunds","app":"shop","criteria":["Money comes back"],"cases":["shop/buy/pay","shop/buy/refund"],"branch":"refunds"}' \
      'save_ticket {"id":"faster","name":"It is faster","app":"shop","criteria":["Paying is quick"],"cases":["shop/buy/pay"],"branch":"faster"}' >/dev/null
    git worktree add -q -b refunds "$work/one"; git worktree add -q -b faster "$work/two"
    printf 'It refunds\n    [Tags]    case:shop/buy/refund\n    Log    refunded\n' >> "$work/one/tests/shop.robot"
    ( cd "$work/one"; git commit -qam refunds ); ( cd "$work/two"; echo quick > quick; git add quick; git commit -qm faster )
    # hand FOLDER TICKET PAYS [REFUNDS]: a run there, as Robot would write it, each with a picture of its own.
    hand() { cd "$work/$1"; date +%s%N > shot.png; echo "$1 $3" >> shot.png
      { echo "<robot><suite name=\"Shop\" source=\"$PWD/tests/shop.robot\">"
        for x in "It pays|pay|$3" ${4:+"It refunds|refund|$4"}; do echo "<test name=\"${x%%|*}\"><kw name=\"Log\"><msg level=\"INFO\" html=\"true\">&lt;img src=\"shot.png\"&gt;</msg><status status=\"PASS\"/></kw><tag>case:shop/buy/$(echo "$x" | cut -d'|' -f2)</tag><status status=\"${x##*|}\">no money</status></test>"; done
        echo "</suite></robot>"; } > output.xml
      agent 'start_run {"app":"shop"}' "add_evidence {\"app\":\"shop\",\"ticket\":\"$2\",\"output\":\"output.xml\"}" 'end_run {"app":"shop"}'; }
    # check FOLDER TICKET: asked from that folder. The app and every other way to ask must say the same.
    check() { out=$(cd "$work/$1"; agent "check_gates {\"ticket\":\"$2\"}"); }
    is() { has "$(garden tickets)" "$1): $2 of 4 gates"; has "$(garden status)" "$1): $2 of 4 gates"; has "$(agent 'tickets {}')" "$1): $2 of 4 gates"; has "$(garden ticket "$1" || true)" "$([ "$2" = 4 ] && echo ": through every gate" || echo "not through every gate")"; }
    posted() { check "$1" "$2"; agent "save_ticket {\"id\":\"$2\",\"pr\":\"https://example.org/pull/$1\"}" "add_evidence {\"ticket\":\"$2\",\"gate\":\"shots\",\"link\":\"https://example.org/pull/$1#c\"}" >/dev/null; check "$1" "$2"; }
    has "$(hand one refunds PASS PASS)" "2 passed, 0 failed"; posted one refunds; has "$out" "through every gate"; hasnt "$out" "not through"; is refunds 4
    told "It refunds passes every gate on its own branch" "$(garden tickets | grep -v -- '-go)')"; pictures=$(ls "$work/files")
    # The other branch has no test for refunds. Its agent runs what both have, more than once.
    has "$(hand two faster PASS)" "1 passed, 0 failed"; is refunds 4
    posted two faster; hasnt "$out" "not through"; is faster 4; is refunds 4
    told "Then It is faster runs and is checked on another branch, without the test for refunds" "$(garden tickets | grep -v -- '-go)')"
    has "$(hand two faster FAIL)" "0 passed, 1 failed"; check two faster; has "$out" "“It pays” failed: no money"; is faster 2; is refunds 4
    told "And then its test fails there" "$(garden tickets | grep -v -- '-go)')"
    # Asked from the other branch's folder, the answer is the same, and its pictures are all there.
    check two refunds; hasnt "$out" "not through"; is refunds 4; for f in $pictures; do [ -f "$work/files/$f" ] || fail "picture $f was thrown away"; done
    # At its own commit a failure still counts, and after a new commit nothing older does.
    hand one refunds PASS FAIL >/dev/null; check two refunds; has "$out" "“It refunds” failed"; is refunds 2
    hand one refunds PASS PASS >/dev/null; check two refunds; is refunds 4
    ( cd "$work/one"; git commit -q --allow-empty -m more ); agent 'save_ticket {"id":"refunds","pr":""}' >/dev/null; check two refunds
    has "$out" "“It refunds” last ran on"; is refunds 2; told "A new commit on its own branch still asks for new runs" "$(garden ticket refunds | grep 'passed:')" ;;
  wrong) # An agent in the wrong folder, or on a branch without the tests, wipes no result or picture.
    # Shop doesn't say which repository it is in, and wasn't synced from one, so any checkout is taken for it.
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
  elsewhere) # An application that was synced from a repository isn't looked for in another project's checkout.
    shop; ran PASS ""; git remote add origin https://github.com/example/shop.git
    agent 'add_evidence {"app":"shop","output":"output.xml"}' 'check_gates {"ticket":"go"}' >/dev/null
    home=$PWD; head=$(git rev-parse --short=7 HEAD); before=$(garden show shop/buy/pay); has "$before" "passed at"
    mkdir "$work/other"; cd "$work/other"; git init -q -b main .; git config user.email test@example.com; git config user.name test
    mkdir tests; printf '*** Test Cases ***\nIt ships\n    [Tags]    case:van/drive/ship\n    Log    x\n' > tests/van.robot
    git add .; git commit -qm other; git remote add origin https://github.com/example/van.git
    # Before, whatever folder the agent was in was taken for it.
    has "$(agent 'check_gates {"ticket":"go"}')" "shop/buy/pay has no test"; has "$(garden show shop/buy/pay)" "no test yet"
    told "Before: an agent checked Shop's gates from the folder of another project" "$(garden show shop/buy/pay)"
    sqlite3 "$GARDEN_DB" "update apps set app = json_set(app, '$.source', json('{\"repo\":\"example/shop\",\"file\":\"garden.toml\",\"commit\":\"$head\"}')) where id = 'shop'"
    # Once its own folder is read again, its tests are back, and the other project's are gone.
    cd "$home"; agent 'check_gates {"ticket":"go"}' >/dev/null; [ "$before" = "$(garden show shop/buy/pay)" ] || fail "its own folder didn't bring them back: $(garden show shop/buy/pay)"
    everything=$(garden show shop; garden status; garden ticket go || true); hasnt "$everything" "It ships"
    [ "$(sqlite3 "$GARDEN_DB" "select count(*) from tests where json_extract(test, '$.name') = 'It ships' and not json_extract(test, '$.missing')")" = 0 ] || fail "the other project's test still counts"
    same() { [ "$before" = "$(garden show shop/buy/pay)" ] || fail "$1 changed it: $(garden show shop/buy/pay)"; hasnt "$(garden show shop/buy/pay)" "no test yet"; }
    cd "$work/other"; why="this checkout is of https://github.com/example/van.git, not https://github.com/example/shop; work in a checkout of that, or set GARDEN_PROJECT_SHOP"
    for call in 'start_run {"app":"shop"}' "add_evidence {\"app\":\"shop\",\"output\":\"$home/output.xml\"}" 'diagnose {"app":"shop"}'; do
      out=$(agent "$call"); has "$out" "$why"; hasnt "$out" "It is your turn"; same "${call%% *}"
    done
    out=$(agent 'check_gates {"ticket":"go"}'); has "$out" "weren't read again: $why"; has "$out" "passed at $head"; same check_gates
    told "Now: from there it reads nothing, and says why" "$(answer "$out")"; told "And the use case keeps its result" "$(garden show shop/buy/pay)"
    # The branch of the same name there isn't the ticket's.
    [ "$(sqlite3 "$GARDEN_DB" "select substr(json_extract(ticket, '$.head'), 1, 7) from tickets")" = "$head" ] || fail "the gates were worked out for the other project's commit"
    # What GitHub says of a pull request doesn't depend on the folder.
    pr=https://github.com/joe307bad/plasma/pull/35; sha=$(git ls-remote https://github.com/joe307bad/plasma refs/pull/35/head | cut -c1-7)
    agent "save_ticket {\"id\":\"go\",\"pr\":\"$pr\"}" >/dev/null; out=$(agent 'check_gates {"ticket":"go"}')
    hasnt "$out" "GitHub didn't say"; has "$out" "newest commit $sha"; same "check_gates with a pull request"
    # Another project that only uses it, and has it as a remote, isn't it. Nor is a token told that is in an address.
    agent 'save_ticket {"id":"go","pr":""}' >/dev/null; sqlite3 "$GARDEN_DB" "update tickets set ticket = json_set(ticket, '$.head', '$(cd "$home"; git rev-parse HEAD)', '$.main', 'abc', '$.behind', json('true'))"
    git remote add shop https://github.com/example/shop.git; git remote set-url origin https://me:sesame@github.com/example/van.git
    out=$(agent 'check_gates {"ticket":"go"}'); has "$out" "$why"; hasnt "$out" sesame; same "a remote of what is used"
    [ "$(sqlite3 "$GARDEN_DB" "select json_extract(ticket, '$.behind') from tickets")" = 1 ] || fail "from another folder it forgot that main has moved on"
    # Told where it is, or in a fork's checkout, or one with a token or an older name, it goes on.
    has "$(GARDEN_PROJECT_SHOP=$home agent 'start_run {"app":"shop"}' 'end_run {}')" "It is your turn"; same "start_run with GARDEN_PROJECT_SHOP"
    cd "$home"; git remote set-url origin git@github.com:somebody/shop.git; git remote add upstream git@github.com:example/shop.git
    has "$(agent 'start_run {"app":"shop"}' 'end_run {}')" "It is your turn"; same "a fork"
    git remote remove upstream; git remote set-url origin https://x-access-token:sesame@github.com/Example/shop.git
    has "$(agent 'start_run {"app":"shop"}' 'end_run {}')" "It is your turn"; same "an address with a token"
    git remote set-url origin https://github.com/example/store.git; has "$(agent 'start_run {"app":"shop"}')" "this checkout is of"
    printf '[app]\nid = "shop"\nname = "Shop"\n' > garden.toml
    has "$(agent 'start_run {"app":"shop"}' 'end_run {}')" "It is your turn"; same "a repository that got another name" ;;
  languages) # A Robot file in any language is read whole, and its results are recorded, in one session that goes on.
    command -v robot >/dev/null || { echo "languages: skipped, it needs Robot Framework"; exit 0; }
    printf '*** Test Cases ***\nالدفع يعمل مرتين\n    [Tags]    case:shop/buy/pay    AC-1    دفع    café\n    Log    تم الدفع    \n    Log\tété 支払い\nL’été est payé\n    [Tags]    case:shop/buy/pay\n    Fail    pas d’argent à la caisse\n' > "tests/متجر.robot"
    git rm -q --cached tests/shop.robot; rm tests/shop.robot; git add .; git commit -qm "Im Büro"; shop; session 3
    said=$(ask 3 'start_run {"app":"shop","agent":"Zoë"}'); has "$said" "It is your turn"
    sh -c "$(echo "$said" | grep -o "cd '.*robot --listener .*" | head -1)" > robot.log 2>&1 || true
    out=$(find "$work" -name output.xml | head -1); [ -n "$out" ] || fail "Robot wrote nothing: $(tail -3 robot.log)"
    said=$(ask 3 "add_evidence {\"app\":\"shop\",\"ticket\":\"go\",\"output\":\"$out\"}"); has "$said" "1 passed, 1 failed"
    ask 3 'end_run {}' >/dev/null; gates=$(ask 3 'check_gates {"ticket":"go"}'); has "$gates" "“الدفع يعمل مرتين” in متجر.robot: passed at"; has "$gates" "“L’été est payé” failed: pas d’argent à la caisse"
    told "The gates, in the same session" "$gates"
    all=$(ask 3 'show {"path":"shop/buy/pay"}'); for line in "Log    تم الدفع" "Log    été 支払い" "Fail    pas d’argent à la caisse"; do has "$all" "$line"; done; told "The tests, with their steps" "$all"
    has "$(sqlite3 "$GARDEN_DB" "select json_extract(test, '$.tags') from tests")" '"دفع","café"' ;;
  kept) # A session from before an update hands in other results, and what tickets need is still there.
    # Garden 0.0.7, as people had it: it threw away every run that wasn't the last of any test.
    old="$root/target/old-garden/garden"
    if [ ! -x "$old" ]; then
      [ "$(uname)" = Darwin ] || { echo "kept: skipped, Garden 0.0.7 was for Macs only"; exit; }
      curl -fsSL -o old.zip https://github.com/joe307bad/blood/releases/download/v0.0.7/Garden-0.0.7-mac.zip
      echo "4d869a51f4f90e73ea6d68cd411be9f08835da9afcffcde252a863b5a7d4e2cb  old.zip" | shasum -a 256 -c - >/dev/null || fail "Garden 0.0.7 isn't what was released"
      mkdir -p old "$root/target/old-garden"; unzip -q old.zip -d old; cp "$(find old -type f -name garden | head -1)" "$old"
    fi
    # Its test names only its use case, and it was the old one that checked its gates: that noted no run as needed.
    sed -i.bak 's/    AC-1//' tests/shop.robot; git commit -qam two; shop; ran PASS ""; sed -i.bak '/<tag>AC-1/d' output.xml
    agent 'add_evidence {"app":"shop","ticket":"go","output":"output.xml"}' 'check_gates {"ticket":"go"}' 'save_ticket {"id":"go","pr":"https://example.org/pull/1"}' 'add_evidence {"ticket":"go","gate":"shots","link":"https://example.org/pull/1#c"}' >/dev/null
    { hello; call 1 'check_gates {"ticket":"go"}'; } | "$old" mcp >/dev/null
    [ "$(sqlite3 garden.db "select json_extract(ticket, '$.relied') from tickets")" = "[]" ] || fail "0.0.7 noted what is needed, so this proves nothing"
    has "$(garden tickets)" "go): 4 of 4 gates"; told "Before" "$(garden tickets)"; pictures=$(ls "$work/files"); [ -n "$pictures" ] || fail "no picture was kept"
    # A new session begins, beside the old one.
    agent 'status {}' >/dev/null
    # The same test, on another branch, three times, in the old session.
    git checkout -q -b other; session 3 "$old"; ask 3 'start_run {"app":"shop"}' > said; has "$(cat said)" "It is your turn"
    for i in 1 2 3; do git commit -q --allow-empty -m "$i"; ask 3 'start_run {"app":"shop"}' >/dev/null; ran FAIL "not here"; printf "$i" > shot.png; has "$(ask 3 'add_evidence {"app":"shop","output":"output.xml"}')" "1 failed"; done
    has "$(garden tickets)" "go): 4 of 4 gates"; told "After Garden 0.0.7 handed in three runs of another branch, and threw two of them away" "$(garden tickets)"
    [ "$(sqlite3 garden.db 'select count(*) from recordings')" = 2 ] || fail "0.0.7 threw nothing away, so this proves nothing: $(sqlite3 garden.db 'select count(*) from recordings')"
    for f in $pictures; do [ -f "$work/files/$f" ] || fail "picture $f was thrown away"; done ;;
  reconnect) # A session older than the installed Garden says so, and so does every newer one, and it throws nothing away.
    shop; mkdir app; cp "$(command -v garden)" app/garden; session 3 ./app/garden
    hasnt "$(ask 3 'status {}')" "was updated since"; hasnt "$(garden status)" "(process $!)"
    sleep 2; cp "$(command -v garden)" app/new; mv app/new app/garden
    out=$(ask 3 'status {}'); has "$out" "Garden was updated since this session began"; has "$out" "/mcp"; told "The session itself" "$(echo "$out" | grep "was updated")"
    out=$(PATH="$PWD/app:$PATH" garden status | grep "(process $!)"); has "$out" "in $(pwd -P)"; has "$out" "/mcp"; told "garden status, in the new one" "$(echo "$out" | sed "s#$(pwd -P)#~/shop#; s/process [0-9]*/process 63860/")" ;;
  deleted) # What is thrown away is noted: which run, when, and by which Garden.
    shop; ran PASS ""; agent 'start_run {"app":"shop"}' 'add_evidence {"app":"shop","output":"output.xml"}' >/dev/null; hasnt "$(garden status)" "thrown away"
    first=$(git rev-parse --short=7 HEAD); git commit -q --allow-empty -m two; agent 'start_run {"app":"shop"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'check_gates {"ticket":"go"}' >/dev/null
    out=$(garden status | sed -n '/thrown away/,$p'); has "$out" "by Garden $(garden --version): 1 tests of shop at $first on main"; has "$(agent 'status {}')" "at $first on main"; told "garden status" "$out" ;;
  merged) # Once a pull request is in the main branch, its tests can pass there.
    shop; git checkout -q -b go; git commit -q --allow-empty -m "go"; head=$(git rev-parse --short=7 HEAD)
    agent 'save_ticket {"id":"go","branch":"go"}' 'add_evidence {"ticket":"go","gate":"shots","link":"https://example.org/pull/1#c"}' 'check_gates {"ticket":"go"}' >/dev/null
    agent 'save_ticket {"id":"go","pr":"https://example.org/pull/1"}' >/dev/null
    git checkout -q main; git commit -q --allow-empty -m "something else"; ran PASS ""
    out=$(agent 'start_run {"app":"shop"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'check_gates {"ticket":"go"}'); has "$out" "not passed: Scenario passed"; hasnt "$(garden tickets)" "4 of 4"
    told "It passes on main, which doesn't have the ticket's work" "$(garden ticket go | grep passed:)"
    git merge -q --no-ff -m merged go; at=$(git rev-parse --short=7 HEAD)
    out=$(agent 'check_gates {"ticket":"go"}'); hasnt "$out" "go): 4 of 4"; has "$out" "not passed: Scenario passed"
    out=$(agent 'start_run {"app":"shop"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'check_gates {"ticket":"go"}'); has "$out" "passed at $at"; has "$(garden tickets)" "go): 4 of 4 gates"
    told "It passes on main at $at, which has $head" "$(garden ticket go | grep passed:)"
    # A failure on main after that isn't the pull request's: a pass at a commit that has it still counts.
    git commit -q --allow-empty -m later; ran FAIL "broken later"; agent 'start_run {"app":"shop"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'check_gates {"ticket":"go"}' >/dev/null; has "$(garden tickets)" "go): 4 of 4 gates" ;;
  moved) # Main went on after a branch's tests passed there.
    shop; git checkout -q -b other; git checkout -q -b go; git commit -q --allow-empty -m "go"
    agent 'save_ticket {"id":"go","branch":"go"}' 'save_ticket {"id":"ship","name":"It ships","app":"shop","criteria":["It comes"],"cases":["shop/buy/pay"],"branch":"other"}' >/dev/null
    tested() { ran PASS ""; agent 'start_run {"app":"shop"}' 'add_evidence {"app":"shop","output":"output.xml"}' "$@" 'end_run {}'; }
    # What each of the three that tell about a ticket says of main, or "nothing".
    says() { said=$(garden ticket "$1" | grep "Main has moved" || echo nothing); [ "$(agent "show_ticket {\"ticket\":\"$1\"}" | grep -o "Main has moved[^\\]*" | head -1 || true)" = "$(echo "$said" | sed 's/^nothing$//')" ] || fail "show_ticket says something else than: $said"; echo "$said"; }
    hasnt "$(tested 'check_gates {"ticket":"go"}')" "Main has moved"; [ "$(says go)" = nothing ] || fail "main hasn't moved"
    told "Its tests passed, and main hasn't moved" "$(garden ticket go | grep "Scenario passed"; echo "about main: $(says go)")"
    git checkout -q main; git commit -q --allow-empty -m "something else"; at=$(git rev-parse --short=7 HEAD); git checkout -q go
    has "$(agent 'check_gates {"ticket":"go"}')" "Main has moved to $at"; has "$(says go)" "Main has moved to $at"
    told "Another one is merged" "$(garden ticket go | grep "Scenario passed"; says go)"
    # A ticket that was up to date hears of it from the one that was checked.
    git checkout -q other; git merge -q main; agent 'check_gates {"ticket":"ship"}' >/dev/null; [ "$(says ship)" = nothing ] || fail "it has main"
    git checkout -q main; git commit -q --allow-empty -m "and more"; more=$(git rev-parse --short=7 HEAD); git checkout -q go
    git merge -q --no-edit main; has "$(agent 'check_gates {"ticket":"go"}')" "not passed: Scenario passed"; has "$(says ship)" "Main has moved to $more"
    # Main was merged into the branch: once the tests passed there, all is well again.
    out=$(tested 'check_gates {"ticket":"go"}'); has "$out" "passed: Scenario passed"; hasnt "$out" "not passed: Scenario passed"; [ "$(says go)" = nothing ] || fail "it has main now"
    told "Main is merged into it, and its tests passed again" "$(garden ticket go | grep "Scenario passed"; echo "about main: $(says go)")"
    # Another branch's run, without a merge, changes nothing.
    git checkout -q -b third; git commit -q --allow-empty -m "third"; tested 'check_gates {"ticket":"go"}' >/dev/null; [ "$(says go)" = nothing ] || fail "another branch's run counts as main"
    told "Another branch's tests ran" "about main: $(says go)" ;;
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
  next) # An agent hears how a ticket is done when it connects, and what comes next whenever it looks.
    how=$(hello | garden mcp | python3 -c 'import json, sys; print(json.loads(sys.stdin.readline())["result"]["instructions"])')
    for x in "do what its line \`next:\` says" "names the tests that are left" "whole folder with add_evidence" "stack the pull requests" "Never stop a run halfway"; do has "$how" "$x"; done
    told "When it connects" "$how"
    next() { agent 'check_gates {"ticket":"go"}' > said; has "$(cat said)" "next: $1"; told "$2" "$(garden ticket go | grep "^next:")"; }
    agent 'save_app {"id":"shop","name":"Shop","tests":{"folder":"tests"}}' 'save_scenario {"app":"shop","id":"buy","name":"Buy","cases":[{"id":"pay","name":"Pay"}]}' 'save_ticket {"id":"go","name":"It sells","app":"shop","branch":"main"}' >/dev/null
    next "write its acceptance criteria" "A new ticket"
    agent 'save_ticket {"id":"go","criteria":["People can pay"]}' >/dev/null; next "choose its use cases" "It has criteria"
    agent 'save_ticket {"id":"go","cases":["shop/buy/pay"]}' >/dev/null; next "call start_run with ticket" "It has use cases"
    ran PASS ""; agent 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'end_run {}' >/dev/null; next "open its pull request" "Its test passed"
    agent 'save_ticket {"id":"go","pr":"https://example.org/pull/1"}' >/dev/null; next "show the screenshots" "It has a pull request"
    agent 'add_evidence {"ticket":"go","gate":"shots","link":"https://example.org/pull/1#c"}' >/dev/null; next "nothing for an agent: a person reviews" "The screenshots are there" ;;
  left) # A turn names the ticket's tests that haven't passed at its commit, and the folder that has it.
    shop; printf 'It refunds [all]?\n    [Tags]    case:shop/buy/pay\n    Log    refunded\nIt ships\n    Log    shipped\n' >> tests/shop.robot; git commit -qam more
    out=$(agent 'start_run {"app":"shop","ticket":"go"}'); has "$out" "3 tests in"; has "$out" "2 of the 2 tests of"; has "$out" "“It pays” in shop.robot"; has "$out" "“It refunds [all]?”"; hasnt "$out" "“It ships”"; has "$out" "--argumentfile"
    agent 'end_run {}' >/dev/null; ran PASS ""; out=$(agent 'start_run {"app":"shop","ticket":"go"}' 'add_evidence {"app":"shop","output":"output.xml"}' 'start_run {"app":"shop","ticket":"go"}')
    has "$out" "1 of the 2 tests of"; told "One of its two tests has passed" "$(answer "$(agent 'start_run {"app":"shop","ticket":"go"}')" "Run them")"
    list=$(find "$work/runs" -name tests.txt | sort | tail -1); [ "$(cat "$list")" = "--test It refunds [[]all]?" ] || [ "$(cat "$list")" = "--test It refunds [[]all][?]" ] || fail "the list holds: $(cat "$list")"
    # Robot itself takes the list, and runs only that one.
    dry=$(robot --dryrun --output NONE --log NONE --report NONE --argumentfile "$list" tests); has "$dry" "It refunds [all]?"; hasnt "$dry" "It pays"; hasnt "$dry" "It ships"; told "Robot, given that list" "$(echo "$dry" | grep PASS | head -1; echo "$dry" | grep "tests\{0,1\}," | head -1)"
    # Another checkout of the same repository has the ticket's branch: the command goes there.
    git worktree add -q -b go "$work/there"; ( cd "$work/there"; git commit -q --allow-empty -m "its work" ); at=$(git rev-parse --short=7 go)
    out=$(agent 'save_ticket {"id":"go","branch":"go"}' 'start_run {"app":"shop","ticket":"go"}'); has "$out" "at go, $at"; has "$out" "/there' && "; hasnt "$out" "STOP"; hasnt "$out" "CAREFUL"
    told "Its branch is checked out in another folder" "$(answer "$out" "Run them"; answer "$out" " && " | tail -1)"
    # Once the main branch has its work, what is checked out there counts.
    git merge -q --no-ff -m merged go; has "$(agent 'start_run {"app":"shop","ticket":"go"}')" "at main, $(git rev-parse --short=7 main)" ;;
  commit) # A commit nobody has is refused, and an agent hears when a folder isn't what it says it tests.
    shop; out=$(agent 'start_run {"app":"shop","commit":"0123456789012345678901234567890123456789"}'); has "$out" "there is no commit 0123456"; hasnt "$out" "It is your turn"; hasnt "$(garden status)" "tests since"
    told "A commit that isn't there" "$(answer "$out" "Run them")"
    # The first part of a commit is enough, and is kept whole.
    out=$(agent "start_run {\"app\":\"shop\",\"commit\":\"$(git rev-parse --short=7 HEAD)\"}"); has "$out" "It is your turn"
    python3 -c 'import json, os, sqlite3, sys; t = [json.loads(x[0]) for x in sqlite3.connect(os.environ["GARDEN_DB"]).execute("select turn from turns")]; assert not t or t[0]["commit"] == sys.argv[1], t' "$(git rev-parse HEAD)"
    echo "# more" >> tests/shop.robot; out=$(agent 'start_run {"app":"shop"}'); has "$out" "CAREFUL: 1 file has changes"; told "A file was changed and not committed" "$(answer "$out" "Run them")"
    git commit -qam two; out=$(agent "start_run {\"app\":\"shop\",\"commit\":\"$(git rev-parse HEAD~1)\"}"); has "$out" "STOP: "; has "$out" "git worktree add --detach"; told "No folder is at the commit" "$(answer "$out" "Run them")" ;;
  folder) # Each part of a run leaves an output.xml in a folder of its own.
    shop; for x in one two; do ran PASS ""; mkdir -p "run/$x"; sed "s/It pays/It pays $x/" output.xml > "run/$x/output.xml"; cp shot.png "run/$x/"; done; mkdir run/three; echo "<robot" > run/three/output.xml
    out=$(agent 'start_run {"app":"shop"}' 'add_evidence {"app":"shop","output":"run"}'); has "$out" "NOT RECORDED: run/three/output.xml"; told "Three parts, of which one was stopped" "$(answer "$out")"
    [ "$(echo "$out" | grep -o "Recorded 1 tests" | wc -l | tr -d ' ')" = 2 ] || fail "two parts were to be recorded"
    mkdir empty; has "$(agent 'add_evidence {"app":"shop","output":"empty"}')" "has no output.xml" ;;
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
    has "$(agent 'start_run {"app":"shop","branch":"two"}')" "It is your turn"
    # Other applications and other machines don't wait, whatever happens to this one's turn.
    agent 'save_app {"id":"blog","name":"Blog","tests":{"folder":"tests"}}' >/dev/null
    session 4; has "$(ask 4 'start_run {"app":"shop","branch":"one","agent":"first"}')" "It is your turn"
    session 5; has "$(ask 5 'start_run {"app":"blog","branch":"two","agent":"second"}')" "It is your turn"
    has "$(GARDEN_MACHINE=other agent 'start_run {"app":"shop","branch":"two","agent":"third"}')" "It is your turn on other"
    # A turn of an older Garden, which keeps no activity, is never taken for unused.
    back first heard 0; back first asked 7200
    out=$(ask 5 'start_run {"app":"shop","branch":"two","agent":"second"}'); has "$out" "Not your turn"
    out=$(garden status); has "$out" "running: shop one"; hasnt "$(echo "$out" | grep "shop one")" "last test activity"
    told "garden status: one version of an application at a time, and other applications beside it" "$out" ;;
  told) # Agents hear when to give a turn up, and who waits for it.
    shop; session 3; session 4; session 5
    for f in "$root/garden/cli/mcp.blood" "$root/garden/README.md" "$root/site/content/docs/agents.mdx"; do
      grep -q "before any longer editing" "$f" && grep -q "ready to run tests" "$f" && grep -q "short fix" "$f" || fail "$f doesn't say when to give a turn up"
      ! grep -qi "keeps\{0,1\} \(the\|its\) turn while\|when you are done\.\|turn for the whole loop" "$f" || fail "$f says to keep a turn until the work is done"
    done
    { hello; echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'; } | garden mcp > tools.json; has "$(cat tools.json)" "before any longer editing"
    alone=$(ask 3 'start_run {"app":"shop","branch":"one","agent":"first"}'); has "$alone" "It is your turn"; has "$alone" "before any longer editing"; hasnt "$alone" "for your turn"
    ran PASS ""; hasnt "$(ask 3 'add_evidence {"app":"shop","output":"output.xml"}')" "for your turn"
    waits=$(ask 4 'start_run {"app":"shop","branch":"two","agent":"second"}'); has "$waits" "Not your turn"; has "$waits" "Call start_run again every few minutes"; back second asked 725
    one=$(ask 3 'start_run {"app":"shop","branch":"one","agent":"first"}'); has "$one" "1 agent waits for your turn to test shop: second, for 12 minutes."; has "$one" "call end_run now"
    ask 5 'start_run {"app":"shop","branch":"three","agent":"third"}' >/dev/null; back third asked 185
    two=$(ask 3 'add_evidence {"app":"shop","output":"output.xml"}'); has "$two" "2 agents wait for your turn to test shop: second, for 12 minutes; third, for 3 minutes."
    ask 4 'end_run {}' >/dev/null; ask 5 'end_run {}' >/dev/null
    hasnt "$(ask 3 'add_evidence {"app":"shop","output":"output.xml"}')" "for your turn"
    told "second asks for a turn that first has" "$waits"; told "first asks again: start_run" "$one"; told "first hands in its results: add_evidence" "$two" ;;
  unused) # A turn without test activity for 10 minutes passes to an agent that asks, and its holder hears it.
    command -v robot >/dev/null || { echo "unused: skipped, it needs Robot Framework"; exit 0; }
    printf '*** Settings ***\nLibrary    OperatingSystem\nSuite Setup    Create File    %s/ran\n*** Test Cases ***\nIt pays\n    [Tags]    case:shop/buy/pay\n    Create File    %s/ran\n' "$work" "$work" > tests/shop.robot
    git commit -qam two; old=$(git rev-parse --short=7 HEAD); shop; session 3; session 4
    first='start_run {"app":"shop","agent":"first"}'; second='start_run {"app":"shop","branch":"two","agent":"second"}'
    given=$(ask 3 "$first"); has "$given" "It is your turn"; turn=$(echo "$given" | grep -o "GARDEN_TURN=[^ ]*" | cut -d= -f2 | tr -d "'")
    # Not yet 10 minutes; and then a run that goes on, however long ago its agent was heard.
    back first heard 540; has "$(ask 4 "$second")" "Not your turn"
    echo '{"running":true,"tests":[{"name":"It pays","steps":["Create File"],"state":"running"}]}' > live.json; garden progress "$turn" live.json
    back first heard 7200; has "$(ask 4 "$second")" "Not your turn"; has "$(garden status)" "at test 1 of 1, It pays"
    # Its command works while it has the turn, and the run counts as activity.
    run=$(echo "$given" | grep "robot --listener"); sh -c "$run" > robot.log 2>&1 || fail "$(tail -5 robot.log)"; [ -e ran ] || fail "the test didn't run"; rm ran
    back first heard 7200; has "$(ask 4 "$second")" "Not your turn"; ask 4 'end_run {}' >/dev/null
    # Nobody asks: it stays, and everybody can see that it is unused.
    back first at 725; idle=$(garden status); has "$idle" "running: shop main"; has "$idle" "last test activity 12 minutes ago"
    again=$(ask 3 "$first"); has "$again" "$turn"; hasnt "$again" "passed on"; now=$(garden status); has "$now" "last test activity"; hasnt "$now" "minutes ago"
    # Many ask at once, and one of them gets it.
    back first heard 725
    for i in 1 2 3 4 5 6; do { hello; call 1 "start_run {\"app\":\"shop\",\"branch\":\"b$i\",\"agent\":\"agent $i\"}"; while [ -e tests ] && [ ! -e enough ]; do sleep 0.1; done; } | garden mcp > "many$i" & done
    n=0; until [ "$(cat many? | grep -c '"id":1[,}]')" = 6 ]; do n=$((n+1)); [ $n -lt 300 ] || fail "not all of them were answered: $(cat many?)"; sleep 0.1; done
    [ "$(cat many? | grep -c "It is your turn")" = 1 ] || fail "not one of them got it: $(cat many?)"; [ "$(garden status | grep -c "running: shop")" = 1 ] || fail "two run at once: $(garden status)"
    # The old command runs nothing, and says why.
    git commit -q --allow-empty -m three
    sh -c "$run" > robot.log 2>&1 || true; [ ! -e ran ] || fail "a test ran without its turn"; has "$(tr '\n' ' ' < robot.log | tr -s ' ')" "call start_run again"
    # Its results are still of the commit they are from, and it hears once who has the turn.
    ran PASS ""; lost=$(ask 3 'add_evidence {"app":"shop","output":"output.xml"}'); has "$lost" "was passed on"; has "$lost" "has it now"; has "$lost" "at $old"
    hasnt "$(ask 3 'end_run {}')" "passed on"; : > enough; n=0; while garden status | grep -q "running: shop\|waiting: shop"; do n=$((n+1)); [ $n -lt 300 ] || fail "a turn stays: $(garden status)"; sleep 0.1; done
    # start_run and end_run say it too.
    has "$(ask 3 "$first")" "It is your turn"; back first heard 601; has "$(ask 4 "$second")" "It is your turn"
    out=$(ask 3 "$first"); has "$out" "was passed on"; has "$out" "second has it now, for two"; has "$out" "Not your turn"
    back second heard 601; has "$(ask 3 "$first")" "It is your turn"; has "$(ask 4 'end_run {}')" "was passed on"
    told "garden status, while nobody asks for it" "$idle"; told "first hands in results after another agent got its turn" "$lost"; told "first runs its old command" "$(grep -v '^Output\|^Log\|^Report\|^=' robot.log)" ;;
  silent) # Who has stopped asking holds nobody up, and has its place when it asks again.
    shop; session 3; session 4; session 5; session 6
    a='start_run {"app":"shop","branch":"one","agent":"first"}'; b='start_run {"app":"shop","branch":"two","agent":"second"}'; c='start_run {"app":"shop","branch":"three","agent":"third"}'; d='start_run {"app":"shop","branch":"four","agent":"fourth"}'
    has "$(ask 3 "$a")" "It is your turn"; has "$(ask 4 "$b")" "by first"; has "$(ask 5 "$c")" "by second"
    back second asked 900; back second heard 540; ask 3 'end_run {}' >/dev/null; has "$(ask 5 "$c")" "by second"
    back second heard 601; got=$(ask 5 "$c"); has "$got" "It is your turn"
    # It doesn't take a turn that runs, but goes before those that asked after it.
    late=$(ask 4 "$b"); has "$late" "Not your turn"; has "$late" "three"; ask 6 "$d" >/dev/null; ask 5 'end_run {}' >/dev/null
    out=$(ask 6 "$d"); has "$out" "Not your turn"; has "$out" "by second"; has "$(ask 4 "$b")" "It is your turn"
    told "second hasn't asked for 10 minutes, and third gets the turn" "$got"; told "second asks again" "$late"; told "third is done, and fourth asks before second does" "$out" ;;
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
    out=$(garden update 2>&1) && fail "a \`garden\` without an app updates"; has "$out" "built by hand" ;;
  rename) # Anything can be renamed; tickets follow, and tests tagged with the old id still count.
    shop; ran PASS ""; agent 'add_evidence {"app":"shop","output":"output.xml"}' >/dev/null
    out=$(agent 'rename {"path":"shop/buy","id":"purchase","name":"Purchase"}' 'show {"path":"shop/purchase/pay"}' 'show_ticket {"ticket":"go"}')
    has "$out" "passed at"; has "$out" "shop/purchase/pay"; hasnt "$out" "shop/buy/pay" ;;
  *) fail "there is no test $1" ;;
esac
echo "$1: ok"
