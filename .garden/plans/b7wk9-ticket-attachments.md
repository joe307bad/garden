# Attach screenshots and recordings to a ticket

A person shows an agent a bug by putting a screenshot or a recording on the ticket, from the Mac app, the iPhone app or MCP. The agent gets the picture itself. Attachments are never evidence.

## How they are kept

- **Each attachment is a row of its own** in the synced `tickets` table: its ticket, its file, a note, who added it and when. Two people who add one at the same time both keep theirs.
- **Older versions of Garden leave them alone.** They skip rows that don't read as a ticket, so neither the server nor every device has to be updated at once.
- **The file has the name of its digest,** as evidence does, so the same picture is stored and sent once. It lies beside the database and, with a team, at the server in that team's own folder.
- **What works** is told from a file's first bytes, not its name: PNG, JPEG, HEIC, GIF and WebP pictures, MP4 and MOV recordings, up to 100 MB. Anything else is refused with that sentence.

## On their way

- A file is copied to Garden's folder first, so it is safe even if the app ends. A mark beside it says that the server lacks it.
- It goes in parts of 3 MB, on a thread that nothing waits for. The mark says how many got there, and the page shows it: `Sending, 40%`. After a break it goes on from there.
- Without a network the page says that it waits. The app tries again by itself.
- Removing asks first. The row goes at once, and the file goes from the server when nothing else needs it.

## In the apps

- The ticket's page has a group `Attachments`, below its texts and apart from its gates. A picture shows there; a recording is fetched when it is opened.
- On an iPhone a recording plays over the whole screen, in the system's player. Plasma had none before; videos of test results play there now too.
- Each has a page of its own, where it is large or plays, and where its note is written.
- **Mac:** choose files in the system's panel, drop them on the window, or paste a picture. The sealed app may read only what somebody picked.
- **iPhone:** the system's own pickers for Photos and Files. The app never sees the rest of either.
- All of this is part of Plasma: `mac/files.blood` and `phone/files.blood`.

## For agents

- `add_attachment` puts a file on a ticket, or changes a note.
- `show_ticket` lists what is attached, with its note, who added it and when.
- `show_attachment` gives the picture. HEIC and very large pictures become JPEG. For a recording it gives stills in order, each with its time, and the path of the whole file. ffmpeg makes the stills; a machine without it gets the path, and is told what to install.

## What the tests can't show

- Nobody taps in the system's pickers: the tests see them open, and hand the app files as the pickers do.
- Windows: the code is the same as on Linux, where the tests run it, and is built for Windows. No Windows machine runs it here.
