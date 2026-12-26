#!/bin/sh
# Garden's own end-to-end tests. Each works in an empty folder with its own database, and talks to
# the real program. usage: check.sh NAME   (needs `garden` on PATH)
set -eu
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT; cd "$work"
export GARDEN_DB="$work/garden.db" GARDEN_INSTANCE=test; unset GARDEN_CATALOG || true
fail() { echo "FAILED: $1"; exit 1; }
has() { case "$1" in *"$2"*) ;; *) fail "expected \"$2\" in: $1" ;; esac; }
# Sends each argument as one tool call, "name {arguments}", in one session, and prints the answers.
agent() {
  { echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}'
    echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    n=1; for call in "$@"; do echo "{\"jsonrpc\":\"2.0\",\"id\":$n,\"method\":\"tools/call\",\"params\":{\"name\":\"${call%% *}\",\"arguments\":${call#* }}}"; n=$((n+1)); done
  } | garden mcp
}
shop() {
  : > catalog.toml
  agent 'save_app {"id":"engine","name":"Engine"}' 'save_app {"id":"car","name":"Car","needs":["engine"]}' \
    'save_scenario {"app":"engine","id":"start","name":"It starts","cases":[{"id":"cold","name":"When cold","run":"true"}]}' \
    'save_scenario {"app":"car","id":"drive","name":"It drives","cases":[{"id":"road","name":"On a road","run":"echo vroom","expect_output":"vroom"}]}' >/dev/null
}
case $1 in
  build) # An agent makes a whole catalogue, tests it and finds it complete.
    shop; out=$(agent 'run {"path":"car","with_needs":true}'); has "$out" "Car is feature complete" ;;
  refuse) # A bad call is answered, changes nothing, and the session goes on.
    shop; before=$(cat catalog.toml)
    out=$(agent 'save_app {"id":"engine","needs":["car"]}' 'save_app {"id":"Not An Id","name":"x"}' 'show {"path":"nowhere"}' 'show {"pth":"car"}' 'show {"path":"car"}')
    has "$out" "depends on itself"; has "$out" "can't be an id"; has "$out" "no application"; has "$out" "don't fit"; has "$out" "It drives"
    [ "$before" = "$(cat catalog.toml)" ] || fail "a refused change was written" ;;
  failing) # A failing test shows as failing, says why, and sets the exit code.
    shop; agent 'save_scenario {"app":"car","id":"drive","cases":[{"id":"road","run":"echo bang; exit 3"}]}' >/dev/null
    code=0; garden run car/drive/road > out || code=$?; [ $code = 1 ] || fail "exit code $code"
    has "$(garden show car/drive)" "exit code 3, expected 0"; has "$(garden status)" "Car (car): 0 of 1" ;;
  planned) # A use case without a test holds back its application and what is built on it.
    shop; garden run car --with-needs >/dev/null; has "$(garden status)" "Car (car): 1 of 1 use cases pass; feature complete"
    agent 'save_scenario {"app":"engine","id":"start","cases":[{"id":"hot","name":"When hot"}]}' >/dev/null
    has "$(garden status)" "Engine (engine): 1 of 2 use cases pass; not complete: 1 without a test"; has "$(garden status)" "Engine isn't complete" ;;
  rename) # New names and ids keep the history, the dependencies and the old paths.
    shop; garden run car --with-needs >/dev/null
    agent 'rename {"path":"engine","name":"Motor","id":"motor"}' 'rename {"path":"motor/start","id":"ignite"}' 'rename {"path":"motor/ignite/cold","name":"In winter","id":"winter"}' >/dev/null
    has "$(garden status)" "Motor (motor): 1 of 1 use cases pass; feature complete"; has "$(garden status)" "Car (car): 1 of 1 use cases pass; feature complete"
    has "$(garden show engine/start/cold)" "In winter (motor/ignite/winter)" ;;
  guardrail) # Slower than the rival isn't ready; faster is.
    shop; agent 'save_app {"id":"car","bench":"bench.toml"}' >/dev/null
    bench() { printf '[[benchmark]]\nname = "lap"\nmetric = "printed"\nwarmup = 0\nsamples = 5\nrun = "echo %s"\n[[benchmark.baseline]]\nname = "rival"\nrun = "echo 5"\n[[guardrail]]\nbenchmark = "lap"\nof = "rival"\n' "$1" > bench.toml; }
    bench 9; code=0; out=$(garden run car) || code=$?; [ $code = 1 ] || fail "exit code $code"; has "$out" "FAILS   lap beats rival"
    bench 1; has "$(garden run car)" "ready to release" ;;
  together) # Eight agents at once: every run is kept and every change to the catalogue survives.
    shop; for i in 1 2 3 4 5 6 7 8; do (agent 'run {"path":"car"}' "save_scenario {\"app\":\"car\",\"id\":\"s$i\",\"name\":\"S$i\"}" > "out$i") & done; wait
    n=$(garden list | grep -c ' car '); [ "$n" = 8 ] || fail "only $n of 8 runs were kept: $(cat out*)"
    n=$(grep -c '^id = "s[0-9]"' catalog.toml); [ "$n" = 8 ] || fail "only $n of 8 changes survived" ;;
  history) # Runs are kept, newest first, and can be carried to another machine.
    shop; garden run car --candidate one >/dev/null; garden run car --candidate two --json run.json >/dev/null
    out=$(agent 'history {"app":"car"}'); has "$out" "two on test"; has "$out" "one on test"
    export GARDEN_DB="$work/other.db"; garden import run.json; has "$(garden list)" "two" ;;
  *) fail "there is no test $1" ;;
esac
echo "$1: ok"
