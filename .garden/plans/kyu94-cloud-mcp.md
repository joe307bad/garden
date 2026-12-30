# Run Garden on any server

Anyone can download one program, `garden`, run it in the background on their own server, and follow the work of their agents in the Mac and iPhone apps.

**What this ticket proves:** Linux and a Mac, over a private network. Windows, the internet, and agents on separate computers are built but not proven here; they are the ticket `dzeki-windows-and-internet`.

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
- **One script sets up a server.** It starts Garden together with Keycloak in Docker. The site has the instructions.
- **An agent's machine signs in with a link.** Run `garden mcp` there, open the link it gives in any browser, and sign in through Keycloak. A new cloud machine needs this once, also when each session gets a new one.

## Rules

- **The program is one file with no dependencies.** `garden` itself needs no Docker, Postgres, Java or package manager. Keycloak is the only other part, and the install script brings it.
- **Garden doesn't care about the network.** A server is an address. It can be on the internet, a home network, Tailscale or another VPN, and no code, setting or doc step depends on which.
- **The same everywhere.** The server and the MCP do the same on Linux, Windows and Mac.
- **A login is never sent unencrypted,** unless the person who starts the server asks for that.
- **Work goes on without the server.** Each machine keeps its own copy and catches up later.

## How people will use it

### Set up a server

- Run one line from the site on a machine with Docker. It asks for the server's address and starts Garden and Keycloak.
- At the end it prints the address for the apps, and where to add people.
- Without Docker, or with a Keycloak you already have: download `garden` and run `garden service install --login KEYCLOAK-ADDRESS`.

### Connect the apps

- Type the server's address and press Sign In. A page opens in the browser.

### Connect a cloud agent

- Start `garden mcp --server ADDRESS`, or set `GARDEN_SERVER` for the agent.
- If the machine isn't signed in, Garden gives a link. The agent shows it to you, because its first tool call answers with it. In a terminal, `garden mcp` prints it too.
- Paste the link into a browser on any device, sign in through Keycloak, and allow the machine.
- The agent goes on by itself. That machine stays signed in for as long as it exists.

## What we have today

- The MCP works offline, syncs through a hub, and can sign in with a page.
- The apps already sign in through Keycloak, and somebody without a team gets one of their own.
- The apps already show each machine's queue, the running step, results, pictures and gates.
- The command line builds as one file for Linux in CI.
- The code compiles for Windows. GitHub's Windows machine builds and runs it, and `garden mcp` answers there. Tried on 2026-12-29.

## What stands in the way

- Today's hub is five services in one Linux container: Postgres, Sync, Keycloak, a migration and a backup.
- Sync gets its news from Postgres's change stream, so it can't run without Postgres.
- Blood's network library can't go through a web proxy. Claude's cloud machines need the proxy.
- Blood calls its encryption early and unaudited. It works, but on the open internet a well-known web server in front is safer.
- It speaks TLS 1.3 only.
- iOS doesn't tell an app which certificate authorities it trusts.
- The MCP runs its commands through `/bin/sh`, and uses `kill`, `ps`, `uname` and `readlink`. Windows has none of these.
- Garden has a list of private addresses, Tailscale's among them, where it allows plain HTTP.
- Releases have only the Mac app.
- Blood calls its own Windows support experimental.

## Steps

### 1. Give this repository its `.garden` folder

- Done: `.garden/garden.toml` has Garden's use cases and what a machine needs.
- Done: every end-to-end test is a Robot test in `.garden/tests`.
- Left: they run shell scripts in `.garden/tests/steps`, which Windows can't. Write those that Windows needs in Python or as Robot keywords.
- Done: plans are files in `.garden/plans/`. Edit one there or in the app, and Garden changes the other.

### 2. Try the two risky parts first

- Serve HTTPS from a small Blood program, and connect to it from an iPhone.
- Build `garden` on a Windows machine, and run `garden mcp` there.
- If either fails, change this plan before building the rest.
- Done, and both work. With `SYNC_CERT` and `SYNC_CERT_KEY` today's server speaks HTTPS by itself. curl, `garden` and the iPhone app in a simulator connect to it. It hasn't been tried on a real iPhone.
- The iPhone app now brings its own list of authorities, taken from macOS when it is built. One that somebody added to their iPhone themselves isn't on it.
- `SSL_CERT_FILE` names another list, on every system. Step 7 needs that too.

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
- Ship the realm's settings as a file, which the install script imports. It has no ready-made `dev` user.
- Give each person a team of their own at their first sign-in. Build it so that a person can later be in several teams, and a team in an organization.
- When nobody has signed in, every tool of the MCP answers with the link and what to do with it. The next call works as soon as somebody has allowed it, without starting the MCP again.
- A link works once and for ten minutes. After that the MCP gives a new one.
- Show the signed-in machines in the app, and let a person sign one out.
- Take away keys, links with keys, `GARDEN_HUB`, `garden join` and `garden/hub/link.sh`, once our own devices no longer use them.

### 6. Encryption

- With the install script, the web server in front does this, so the script doesn't wait for the rest of this step.
- Without the script, `garden serve` serves HTTPS with a certificate you give it, or lets a cloud host or reverse proxy do it.
- Without a domain name it makes its own certificate. The app shows its fingerprint once, and the person confirms it.
- Remove the list of private addresses. Plain HTTP works only when the server was started with a flag for it, and the app says so.

### 7. Go through web proxies

- Use `HTTPS_PROXY` and `NO_PROXY` for the server, for Keycloak and for GitHub, and trust the machine's own certificates.
- A proxy that opens the encryption will refuse a server's own certificate. So Claude's cloud machines probably need a server with a domain name and a normal certificate. Test this early.

### 8. Run in the background

- `garden service install`, `status`, `logs` and `remove`.
- Use systemd on Linux, a task that starts with the machine on Windows, and launchd on a Mac. A real Windows service must answer Windows' own calls, which a Blood program can't do yet.
- `garden serve` alone runs in the foreground, for containers and other systems.
- `garden update` works on all three, and checks the download before using it.

### 9. The server in the apps

- One Server page on the Mac and iPhone: its address, whether it is connected, who is signed in, and which team is showing.
- Change Server warns that everything on the device is deleted, asks, deletes it, and signs in to the new one.
- Show which machines and agents are working, each machine's system, what it is running, and which step it is on.
- Say "server" everywhere, not "hub".

### 10. One script that sets up a server

- `install.sh` for Linux and Mac, and `install.ps1` for Windows. Each needs only Docker, and says how to get it if it is missing.
- It asks for the address, makes every password itself, and keeps them in one folder that only its owner can read.
- It starts Garden, Keycloak, Keycloak's database and a small web server in front. With a domain name, that web server gets a normal certificate by itself and renews it.
- Garden and Keycloak share one address, so there is one name to set up and one port to open.
- It imports Garden's realm, makes the first person's account, and prints how they sign in.
- Without a domain name it still works on a private network. It says plainly what isn't encrypted then.
- Running it again updates everything and keeps the data. It can also show the status, make a backup, restore one and remove everything, and it asks before it deletes data.

### 11. Release it

- Every GitHub release has `garden` for Linux x86_64 and arm64, Windows x86_64 and Mac, with checksums.
- Each release also has a Docker image for Linux x86_64 and arm64, which the script uses.
- Linux builds in a container on this Mac. Windows needs a Windows machine for the last step, so GitHub's Windows runner builds it.

### 12. Instructions on the site

- **Host Garden yourself:** the one line to run, what the script does, what the machine needs, and adding people.
- **Look after it:** updates, backups, restoring, moving to another machine, and removing it.
- **Without the script:** the `garden` file as a service, with your own Keycloak.
- **Connect the apps,** and what changing the server deletes.
- **Connect a cloud agent:** `garden mcp`, the link and the browser, with a Claude cloud environment as the example.
- Replace the pages about hubs, links and keys.
- Check the instructions by following them word for word on a clean machine.

### 13. Move our own hub

- This waits until the pull request is merged and released. Links with keys, `garden join` and `GARDEN_HUB` go away right after it, because our own devices still use them.
- Copy the tickets, results and pictures from jbhs into `garden serve`, and check that nothing is missing. Its Keycloak stays, with the same people.
- Move the Mac and iPhone over, keep the old hub stopped for a month, then remove it.

## How we prove it

- Run the install script on a clean Linux machine with Docker, and sign in from the iPhone within ten minutes of starting.
- Start the server without the script on a clean Linux machine, with nothing installed but `garden`, and a Keycloak elsewhere.
- Run an agent on Linux and one on a Mac at the same time, against one server on a Mac. The Linux machine is a container.
- Sign in as two people on one server, and see that neither finds anything of the other's.
- Do it over a private network. No test uses a public tunnel.
- Start a Claude cloud session with the Mac asleep, and see its results arrive.

## Proposed acceptance criteria

- One script on a clean machine with Docker starts Garden and Keycloak, ready to sign in.
- Running the script again updates the server and keeps its data.
- The site explains how to host Garden, and a person who follows it needs nothing else.
- Without the script, one downloaded file runs the server on a clean Linux machine, with only a Keycloak address to give it.
- On Linux, the server starts again by itself after a restart, with nothing lost.
- The Mac and iPhone apps connect with the server's address and a sign-in, and no key.
- On a new cloud machine, `garden mcp` gives a link. Once somebody opens it in a browser and signs in through Keycloak, the agent goes on without a restart.
- A person's first sign-in gives them a team of their own, and other teams can't see into it.
- Changing the server asks first, then leaves nothing of the old one on the device.
- `garden mcp` works on Linux and a Mac against the same server, over a private network.
- What an agent does shows in both apps within 10 seconds, including the running step.
- An agent on Linux and one on a Mac can each hand in a test result with a screenshot.
- The same setup works over a private network.
- A machine that was signed out is refused, and the others keep working.
- With the server down, work goes on and is sent later.

## What it won't do

- Run Mac and iPhone tests on Linux or Windows. Those need a Mac.
- Start agents. People start them, and Garden shows what they do.
- Manage teams and organizations. That is its own ticket.
- Set up the production server.
- Prove Windows, the internet, or agents on separate computers. That is `dzeki-windows-and-internet`.
