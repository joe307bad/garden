# A static site with a timeline of results and releases

## To decide first

- **Where it is hosted**, and at which address. GitHub Actions is off for this project, so publishing has to run from a Mac.
- **Whether everybody can see it.** Screenshots can show private things, such as names, addresses of servers and other tickets.
- **Whether it is one site for all applications**, or one for each.
- **How a release gets there:** by `tools/release.sh` when it is done, or by hand.

## A first idea

- Each entry is a folder with a small text file and its pictures and videos. A build turns all of them into plain pages and a feed.
- `site/` in this repository already builds a static site, so its tools may do.
- An agent publishes through a tool of `garden mcp`, a person with a button on the ticket's page.

## Together with

- The ticket about how recordings and screenshots are stored: the format and size of videos matter much more on a public page.
