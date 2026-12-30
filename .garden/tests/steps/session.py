"""One session with `garden mcp`, as an agent has it, on any system: nothing here needs a shell."""
import json
import subprocess


def ask_garden(folder, *calls):
    """Sends each call, "name {arguments}", in one session. Answers what Garden said, as one text."""
    lines = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
    ]
    for n, call in enumerate(calls, 1):
        name, _, arguments = call.partition(" ")
        lines.append({"jsonrpc": "2.0", "id": n, "method": "tools/call",
                      "params": {"name": name, "arguments": json.loads(arguments or "{}")}})
    done = subprocess.run(["garden", "mcp"], cwd=folder, input="".join(json.dumps(x) + "\n" for x in lines),
                          capture_output=True, encoding="utf-8", timeout=60)
    answers = [json.loads(x) for x in done.stdout.splitlines() if x.strip()]
    got = {a["id"]: a for a in answers if "id" in a}
    missing = [n for n in range(1, len(calls) + 1) if "result" not in got.get(n, {})]
    if done.returncode or missing:
        raise AssertionError(f"exit code {done.returncode}, no answer to {missing}: {done.stdout[-800:]}{done.stderr[-800:]}")
    return "\n".join(c.get("text", "") for n in range(1, len(calls) + 1) for c in got[n]["result"]["content"])
