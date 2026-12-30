# Garden on Windows, and over the internet

**None of this is proven at the current version.** It was part of `kyu94-cloud-mcp`, which now covers Linux and a Mac on a private network. The code for it is there; what is missing is a place to test it. GitHub Actions gave us Windows machines and a second network, and we don't use it any more.

## When each last passed

| What | Last passed at |
|---|---|
| An agent on Windows, the server as one file on Windows, and its restart | `83b8440`, 2026-12-30 |
| Linux, Windows and a Mac with one server over the internet, each on a network of its own | `9c5c824`, 2026-12-29 |

Garden's command line and core have changed since both, so neither says anything about today's version.

## What is needed

- **A Windows machine**, real or virtual, on which somebody can be administrator. Only Windows can link `garden.exe`.
- **A server on the internet** with an address of its own, and agents on at least two other networks. Tests use no public tunnel, such as pinggy.io or ngrok.

## Steps

### 1. Windows

- Install Blood with `.github/blood.ps1` and open a Visual Studio developer prompt. Then `blood pkg fetch` and `blood build garden.cli.main -o target/bin/garden.exe`.
- With `target\bin` on the PATH and Robot Framework 7.5.1, as administrator: `python -m robot --variable BUILD:no --include windows .garden/tests/server.robot`. Those are the two Windows tests, with the steps they always had.

### 2. Three systems

- `.garden/tests/systems.robot` runs a Mac and Linux. Add Windows: `python systems.py join ADDRESS.json WORK` is what each machine runs. The version at `652334b` did that with all three.

### 3. The internet and separate computers

- Run the install script on a machine on the internet with a domain name, and sign agents in from other networks.
- Write the tests for `garden/elsewhere/internet` and `garden/elsewhere/computers`. They have none now.

## Also never tested

- `install.ps1`, the script for Windows with Docker.
- The Intel Linux program over the last changes: it is built, but on an Apple Mac the tests run the ARM one.

## Proposed acceptance criteria

- `garden` builds on Windows, and an agent there plans work with `garden mcp`.
- One downloaded file runs the server on a clean Windows machine, with only a Keycloak address to give it.
- On Windows, the server starts again by itself, with nothing lost.
- An agent on Windows works with the same server as agents on Linux and a Mac.
- An agent on Windows hands in a test result with a screenshot.
- The same setup works over the internet.
- Agents on separate computers, each on a network of its own, work with the same server.
