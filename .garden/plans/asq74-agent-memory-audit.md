# What Garden guarantees, and what an agent has to remember

An investigation. Nothing is changed in this ticket.

## Seen on 2026-12-31, to begin with

| Step | What happened | Depends on the agent? |
|---|---|---|
| Say which gate is being worked on (`start_work`) | Not called, so no dot turned during a full run | Yes |
| Hand in results while holding a turn | Handed in without one, results were filed under `main`'s newest commit instead of the branch's | Yes |
| Hand in results at all (`add_evidence`) | A run nobody hands in shows nowhere | Yes |
| Check gates again (`check_gates`) | A newer commit on the pull request is only noticed when somebody calls it | Yes |
| Post screenshots in the pull request | Garden takes the link that it is given. Does it look at what is there? | To find out |
| Mark a ticket as merged | A person does it by hand, though GitHub knows | Yes |
| Reconnect after an update | An old session went on, and deleted results | Yes. PR #25 makes it say so |
| Take a turn before testing (`start_run`) | The listener runs no test without one, but `robot` without the listener does | Partly |

These are from one day's work, and have to be checked in the code.

## How

1. List the tools of `garden mcp`, what their descriptions ask of an agent, and what the code enforces. `garden/cli/mcp.blood`, `garden/core/gates.blood`, `garden/core/queue.blood`, `garden/cli/listener.blood`, `garden/team/github.blood`.
2. Add what only stands in a README, a project's instructions or an agent's own memory.
3. Leave out one step at a time in an empty project, as `check.sh` does, and write down what Garden shows.

## What to choose from

- **Garden does it:** such as asking GitHub by itself whether a pull request has new commits or was merged.
- **Garden enforces it:** such as refusing results without a turn.
- **Garden reminds:** the answer to one call names the step that is missing.
- **It stays with the agent,** and people can see that it wasn't done.

## Together with

- `ksdd3-where-agent-works`: works out the turning dots from the run.
- `swxe9-main-moved`: tests again when main has moved.
- `f8ka5-old-mcp-deletes-results`: sessions from before an update.
