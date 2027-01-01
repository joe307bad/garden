# Working on Garden

[Build, test and release](site/content/docs/development.mdx) has every command. The rules are few:

1. **Say what must work first.** A change that people can notice has a use case in [`.garden/garden.toml`](.garden/garden.toml), in the same pull request.
2. **Prove it from outside.** Each use case has a Robot test in [`.garden/tests`](.garden/tests), tagged `case:garden/SCENARIO/CASE`. Unit tests stand beside the code they test.
3. **Run everything on the newest commit:** `python3 tools/test.py --out target/results`. Results from before the last change don't count.
4. **Show it.** Put the screenshots of the passing tests in the pull request.
5. **Say what you don't know.** A skipped test, a number you didn't measure and a system you didn't try belong in the description.

No workflow runs on GitHub, and tests never take over the screen of the machine they run on.

Packages declare what they may touch. Keep `garden.core` and `garden.app` without any capability: what reads other people's files and what decides about gates can do nothing else.
