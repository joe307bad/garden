# See where a ticket's results come from

## The looks

Colour stays for how a gate stands. Two more things say the same and more, so nobody needs the colour:

| | What it shows |
| --- | --- |
| Inside | full: passed. A cross cut out: failed. Hollow: no results at this commit, or none yet. |
| Form | round: a person's own machine, or nothing is known. Square: a cloud agent's. Round on the left and square on the right: both. |
| Outline, while tests run | the same three forms, for the machine they run on now. A round one turns; in the others the gap runs around. |

A line under Track says what they mean, and VoiceOver says each in words: "Scenario passed: failed, on a cloud agent's machine: …".

Joe was asleep when this was built, so he hasn't chosen it. The other way would be a small cloud beside the dot; at 9.6 points on an iPhone it is hard to see, and it has no form for "both". To change it, only `form_of` in garden/app/screens.blood and Plasma's `core/dots.blood` have to change.

A gate that lacks results was red like a failed one. It is now yellow and hollow, like one that was never checked, as nothing failed.

## Whose machine it is

`machine_kind` in garden/core/origin.blood. A machine is a cloud agent's if its environment says so: `CLAUDE_CODE_REMOTE`, `CODESPACES` or `GITHUB_ACTIONS` is `true`. `GARDEN_MACHINE_KIND=own` or `cloud` goes before that, for other clouds. Otherwise it is a person's own.

Each recording, result and piece of evidence keeps its kind and its agent's name. Results from before this don't have them: the kind is then taken from the machine's row, if it has one, and otherwise the dot is round and nothing is said of the machine.

## Who runs a gate's tests now

Agents that said so with `start_work`, as before, and now also whoever's turn has a run going for the ticket, without saying anything.

## The ticket's page

Under each gate: agent, machine and its kind, how many tests, time and commit, one line for each agent, machine and commit. Results from another commit come last and say so.

## Plasma

Needs `form`, `fill` and `around` of `Cell.Dot`, on Plasma's branch `dot-looks`, which stands on `phone-rows`. package.blood pins its commit by `rev:`. Pin the release once it is out.

## Tests

.garden/tests/where.robot. Two agents hand in real runs of Robot, one with `CLAUDE_CODE_REMOTE=true` as Claude Code sets it. The dots' forms are measured in the apps' pictures by how light they are, not by their colours.
