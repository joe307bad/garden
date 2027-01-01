# Garden's own tests

`tools/test.py` runs them side by side, in a turn that Garden gave. Each group has a copy of the checkout, what was built,
an iPhone, ports, folders, databases and containers to itself.

- `python3 tools/test.py ...` is the full run: all but those that measure how quick Garden is.
- `python3 tools/test.py --speed ...` runs those, one by one. They need a quiet computer: side by side they would measure each other.
- `--plan` says which group runs which test, and `--verdict FOLDER` how a run ended. A test that isn't in its group's results failed.

The groups are in `tools/test.py`. A new test needs no entry there: it runs in the last group of its file.

## How long a full run takes

On a MacBook Pro with macOS 26, from the start of the build to the last result:

| | Tests | Time |
| --- | --- | --- |
| 2026-12-30, one after the other | 113 | 34 minutes |
| 2026-12-31, side by side | 122 | 18 minutes |
| 2026-12-31, `--speed`, without the build | 23 | 22 minutes |
