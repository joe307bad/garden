# How recordings and screenshots are stored

An analysis first. Nothing is changed or deleted in this ticket.

## Seen on Joe's Mac on 2026-12-31

| Folder | Size | What it is |
|---|---|---|
| `~/.garden/runs` | 2.6 GB | Robot's own output of each run, with its pictures and videos |
| `~/.garden/files` | 367 MB | What was handed in: 1,188 PNG pictures, 129 MP4 and 67 MOV videos |
| `~/.garden/garden.db` | 3 MB | The records that name those files |

## To look into

- Does anything ever clear `runs`? It is by far the largest, and largely holds what `files` has too.
- Why are some videos MOV and others MP4?
- What does the server keep, and what does an iPhone fetch and keep?
- Which files does no record name any more?

## Where to begin

`keep_file` and `drop_files` in `garden/team/files.blood`, `prune` in `garden/cli/mcp.blood`, `sync/service/files.blood` on the server, and the listener in `garden/cli/listener.blood`.

Related: `f8ka5-old-mcp-deletes-results`.
