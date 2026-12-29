# Run Garden on any server

Anyone can download one program, `garden`, run it in the background on their own server, and follow the work of their agents in the Mac and iPhone apps. It runs on Linux, Windows and Mac.

## The parts

- **The server:** `garden serve`, running in the background on a machine that is always on. It holds the tickets, results, pictures and queues of every team on it.
- **Keycloak:** where people sign in. The server is told its address.
- **The MCP:** `garden mcp`, started by an agent on the machine where it works. It is the same program as the server, on Linux, Windows or Mac.
- **The apps:** Garden on the Mac and iPhone.

The MCP and the apps connect out to the server. Nothing connects in to them, so an agent's machine needs no open port. The server and an agent can share one machine.

## Decided

- **One server at a time.** An app or MCP belongs to one central server: your own, or later a production server that we run. That one doesn't exist yet.
- **Changing the server deletes everything on the device** that came from the old one. The app says so and asks first, and names anything that hasn't been sent yet. The old server keeps its data.
- **Many teams on one server,** on your own and on the production one. A team sees only its own things.
- **People sign in with Keycloak. There are no keys or links with keys in them.**
- **Everybody gets a team of their own** the first time they sign in. Managing teams, and organizations above them, is a separate ticket.

## Rules

- **The program is one file with no dependencies.** No Docker, Postgres, Java or package manager is needed to run `garden`. Keycloak is the only other part.
- **Garden doesn't care about the network.** A server is an address. It can be on the internet, a home network, Tailscale or another VPN, and no code, setting or doc step depends on which.
- **The same everywhere.** The server and the MCP do the same on Linux, Windows and Mac.
- **A login is never sent unencrypted,** unless the person who starts the server asks for that.
- **Work goes on without the server.** Each machine keeps its own copy and catches up later.

## How people will use it

- On the server: download `garden`, then run `garden service install --login KEYCLOAK-ADDRESS`. It starts now and after every restart.
- In the app: type the server's address and press Sign In. A page opens in the browser.
- For an agent: `garden login ADDRESS` prints a page. Open it on any device, sign in and allow it. From then on `garden mcp` on that machine is signed in.
- `garden mcp --server ADDRESS`, or `GARDEN_SERVER`, says which server it is. If nobody has signed in there yet, its tools answer with the page to open.

## What we have today

- The MCP works offline, syncs through a hub, and can sign in with a page.
- The apps already sign in through Keycloak, and somebody without a team gets one of their own.
- The apps already show each machine's queue, the running step, results, pictures and gates.
- The command line builds as one file for Linux in CI.
- The code compiles for Windows. It was only linked on a Mac, which lacks Windows' linker, so it has never run there. Tried on 2026-12-29.

## What stands in the way

- Today's hub is five services in one Linux container: Postgres, Sync, Keycloak, a migration and a backup.
- Sync gets its news from Postgres's change stream, so it can't run without Postgres.
- Blood's network library can't serve HTTPS, and can't go through a web proxy. Claude's cloud machines need the proxy.
- The MCP runs its commands through `/bin/sh`, and uses `kill`, `ps`, `uname` and `readlink`. Windows has none of these.
- Garden has a list of private addresses, Tailscale's among them, where it allows plain HTTP.
- Links with keys are still how a cloud agent joins.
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

- Keep everything in one SQLite file, with pictures and videos in a folder beside it, apart for each team.
- Read changes from that file in place of Postgres's change stream. Keep the protocol, so today's apps can still talk to it.
- Make a daily backup of the file, and keep the newest 14.
- Restarting it loses nothing, and devices don't download everything again.

### 5. Sign in with Keycloak only

- `garden serve` takes the address of a Keycloak realm, and checks each login against it.
- Ship the realm's settings as a file, so setting up Keycloak is one import. It has no ready-made `dev` user.
- Give each person a team of their own at their first sign-in. Build it so that a person can later be in several teams, and a team in an organization.
- Let the MCP offer the sign-in page in its answers, so an agent can ask a person to open it.
- Show the signed-in machines in the app, and let a person sign one out.
- Take away keys, links with keys, `GARDEN_HUB`, `garden join` and `garden/hub/link.sh`, once our own devices no longer use them.

### 6. Encryption

- `garden serve` serves HTTPS with a certificate you give it, or lets a cloud host or reverse proxy do it.
- Without a domain name it makes its own certificate. The app shows its fingerprint once, and the person confirms it.
- Remove the list of private addresses. Plain HTTP works only when the server was started with a flag for it, and the app says so.

### 7. Go through web proxies

- Use `HTTPS_PROXY` and `NO_PROXY` for the server, for Keycloak and for GitHub, and trust the machine's own certificates.
- A proxy that opens the encryption will refuse a server's own certificate. So Claude's cloud machines probably need a server with a domain name and a normal certificate. Test this early.

### 8. Run in the background

- `garden service install`, `status`, `logs` and `remove`.
- Use systemd on Linux, a Windows service on Windows, and launchd on a Mac.
- `garden serve` alone runs in the foreground, for containers and other systems.
- `garden update` works on all three, and checks the download before using it.

### 9. The server in the apps

- One Server page on the Mac and iPhone: its address, whether it is connected, who is signed in, and which team is showing.
- Change Server warns that everything on the device is deleted, asks, deletes it, and signs in to the new one.
- Show which machines and agents are working, each machine's system, what it is running, and which step it is on.
- Say "server" everywhere, not "hub".

### 10. Release it

- Every GitHub release has `garden` for Linux x86_64 and arm64, Windows x86_64 and Mac, with checksums.
- Linux builds in a container on this Mac. Windows needs a Windows machine for the last step, so GitHub's Windows runner builds it.
- Docs: put it on a server, set up Keycloak, connect an agent, and set up a Claude cloud environment.

### 11. Move our own hub

- Copy the tickets, results and pictures from jbhs into `garden serve`, and check that nothing is missing. Its Keycloak stays, with the same people.
- Move the Mac and iPhone over, keep the old hub stopped for a month, then remove it.

## How we prove it

- Start the server on a clean Linux machine and a clean Windows machine, with nothing installed but `garden`, and a Keycloak elsewhere.
- Run an agent on Linux and one on Windows at the same time, and follow both on the iPhone and the Mac.
- Sign in as two people on one server, and see that neither finds anything of the other's.
- Do it once over the internet and once over a private network, with the same steps.
- Start a Claude cloud session with the Mac asleep, and see its results arrive.

## Proposed acceptance criteria

- One downloaded file runs the server on clean Linux and Windows machines, with only a Keycloak address to give it.
- The server starts again by itself after a restart, with nothing lost.
- The Mac and iPhone apps connect with the server's address and a sign-in, and no key.
- An agent's machine signs in with a page that is opened on another device.
- A person's first sign-in gives them a team of their own, and other teams can't see into it.
- Changing the server asks first, then leaves nothing of the old one on the device.
- `garden mcp` works on Linux, Windows and Mac against the same server.
- What an agent does shows in both apps within 10 seconds, including the running step.
- An agent on Linux and one on Windows can each hand in a test result with a screenshot.
- The same setup works over the internet and over a private network.
- A machine that was signed out is refused, and the others keep working.
- With the server down, work goes on and is sent later.

## What it won't do

- Run Mac and iPhone tests on Linux or Windows. Those need a Mac.
- Start agents. People start them, and Garden shows what they do.
- Manage teams and organizations. That is its own ticket.
- Set up the production server.

## Decisions for Joe

- Keycloak is a Java program with a database of its own, so it can't be inside the `garden` file. This plan has people who host Garden run Keycloak themselves, and give Garden its address. Is that fine?
- A Claude cloud session can start on a new machine each time. Without keys, somebody has to open the sign-in page for each new machine. Is that fine to start with?
