# Run Garden on any server

Anyone can download one program, `garden`, run it in the background on their own server, and follow the work of their agents in the Mac and iPhone apps. It runs on Linux, Windows and Mac, and needs nothing else installed.

## The parts

- **The server:** `garden serve`, running in the background on a machine that is always on. It holds the tickets, results, pictures and queues.
- **The MCP:** `garden mcp`, started by an agent on the machine where it works. It is the same program, on Linux, Windows or Mac.
- **The apps:** Garden on the Mac and iPhone. You add the server to them once.

The MCP and the apps connect out to the server. Nothing connects in to them, so an agent's machine needs no open port. The server and an agent can share one machine.

## Rules

- **One file, no dependencies.** No Docker, Postgres, Keycloak, Java or package manager.
- **Garden doesn't care about the network.** A server is an address and a key. It can be on the internet, a home network, Tailscale or another VPN, and no code, setting or doc step depends on which.
- **The same everywhere.** The server and the MCP do the same on Linux, Windows and Mac.
- **A key is never sent unencrypted,** unless the person who starts the server asks for that.
- **Work goes on without the server.** Each machine keeps its own copy and catches up later.

## How people will use it

- On the server: download `garden`, then run `garden service install`. It starts now and after every restart, and prints a link.
- In the app: choose Add Server and paste the link, or scan it with the iPhone.
- For an agent: `garden mcp --server LINK`, or set `GARDEN_SERVER`.
- `garden key add NAME`, `garden key list` and `garden key remove NAME` say who may connect.

## What we have today

- The MCP already works offline, syncs through a hub, and joins by itself from an environment variable.
- The apps already show each machine's queue, the running step, results, pictures and gates.
- The command line builds as one file for Linux in CI.
- The code compiles for Windows. It was only linked on a Mac, which lacks Windows' linker, so it has never run there. Tried on 2026-12-29.

## What stands in the way

- Today's hub is five services in a Linux container: Postgres, Sync, Keycloak, a migration and a backup.
- Sync gets its news from Postgres's change stream, so it can't run without Postgres.
- Blood's network library can't serve HTTPS, and can't go through a web proxy. Claude's cloud machines need the proxy.
- The MCP runs its commands through `/bin/sh`, and uses `kill`, `ps`, `uname` and `readlink`. Windows has none of these.
- Garden has a list of private addresses, Tailscale's among them, where it allows plain HTTP.
- One key can't be revoked without ending all of them.
- Releases have only the Mac app.
- Blood calls its own Windows support experimental.

## Steps

### 1. Give this repository its `.garden` folder

- Write `.garden/garden.toml` with Garden's use cases and what a machine needs.
- Write `.garden/tests/garden.robot`, starting from the checks in `garden/e2e/check.sh`. Robot tests also run on Windows, which that shell script can't.
- Done: plans are files in `.garden/plans/`. Edit one there or in the app, and Garden changes the other.

### 2. Try the two risky parts first

- Serve HTTPS from a small Blood program, and connect to it from an iPhone.
- Build `garden` on a Windows machine, and run `garden mcp` there.
- If either fails, change this plan before building the rest.

### 3. Make the command line cross-platform

- Start `git` and other programs directly, without a shell.
- Ask the system itself for the machine's name, its kind, and whether a process is still running.
- Handle Windows paths, and keep Garden's files where each system expects them.
- Record tests on Linux and Windows too. Where video isn't possible, keep screenshots and say so.

### 4. Build `garden serve`

- Keep everything in one SQLite file, with pictures and videos in a folder beside it.
- Read changes from that file in place of Postgres's change stream. Keep the protocol, so today's apps can still talk to it.
- Make a daily backup of the file, and keep the newest 14.
- Restarting it loses nothing, and devices don't download everything again.

### 5. Keys instead of accounts

- Each device or agent has its own key, with a name, an end date and the time it was last used.
- Removing a key ends only that one, at once.
- A key can be for everything or for a single application.
- Wrong keys are slowed down.
- Signing in with Keycloak goes away.

### 6. Encryption without extra software

- The server makes its own certificate, and the link carries its fingerprint, so apps and agents know it is the right server. No domain name is needed.
- With a domain name, give it a normal certificate, or let a cloud host or reverse proxy handle HTTPS.
- Remove the list of private addresses. Plain HTTP works only when the server was started with a flag for it, and the link says so.

### 7. Go through web proxies

- Use `HTTPS_PROXY` and `NO_PROXY` for the server and for GitHub, and trust the machine's own certificates.
- A proxy that opens the encryption will refuse a server's own certificate. So Claude's cloud machines probably need a server with a domain name and a normal certificate. Test this early.

### 8. Run in the background

- `garden service install`, `status`, `logs` and `remove`.
- Use systemd on Linux, a Windows service on Windows, and launchd on a Mac.
- `garden serve` alone runs in the foreground, for containers and other systems.
- `garden update` works on all three, and checks the download before using it.

### 9. Add a server in the apps and the MCP

- Replace Hub Address and Sign In with Add Server on the Mac and iPhone.
- Show the server's name, whether it is connected, and which machines and agents are using it.
- Show each machine's system, what it is running, and which step it is on.
- Say "server" everywhere, not "hub". `GARDEN_HUB` keeps working.

### 10. Release it

- Every GitHub release has `garden` for Linux x86_64 and arm64, Windows x86_64 and Mac, with checksums.
- Linux builds in a container on this Mac. Windows needs a Windows machine for the last step, so GitHub's Windows runner builds it.
- Docs: put it on a server, connect an agent, and set up a Claude cloud environment.

### 11. Move our own hub

- Copy the tickets, results and pictures from jbhs into `garden serve`, and check that nothing is missing.
- Move the Mac and iPhone over, keep the old hub stopped for a month, then remove it.

## How we prove it

- Start the server on a clean Linux machine and a clean Windows machine, with nothing installed but `garden`.
- Run an agent on Linux and one on Windows at the same time, and follow both on the iPhone and the Mac.
- Do it once over the internet and once over a private network, with the same steps.
- Start a Claude cloud session with the Mac asleep, and see its results arrive.

## Proposed acceptance criteria

- One downloaded file runs the server on clean Linux and Windows machines, with nothing else installed.
- The server starts again by itself after a restart, with nothing lost.
- A server is added to the Mac and iPhone apps with one link.
- `garden mcp` works on Linux, Windows and Mac against the same server.
- What an agent does shows in both apps within 10 seconds, including the running step.
- An agent on Linux and one on Windows can each hand in a test result with a screenshot.
- The same setup works over the internet and over a private network.
- A removed key is refused, and the others keep working.
- With the server down, work goes on and is sent later.

## What it won't do

- Run Mac and iPhone tests on Linux or Windows. Those need a Mac.
- Start agents. People start them, and Garden shows what they do.

## Decisions for Joe

- Can the app have several servers at once? This plan starts with one, because the apps now hold one team's data at a time.
- Can signing in with an account go away for keys? This plan says yes. It would also drop the idea of signing in with Google.
