# Saving a text doesn't wait for the server

## What went wrong

Save asked the server what others had changed, for up to 3 seconds a request, and only then wrote the text and closed the editor. A server slower than that was given up on, and the text was written over a version that this device hadn't seen: it was lost for everybody.

## Decisions

- **Save keeps the text in its draft** (`saving` in `garden/app/ticket.blood`), closes the editor and shows the text as the ticket's own. That is only local work.
- **It goes into the database once the server has answered.** Then both versions are known, and the other one is kept beside it, as before. Without a team it goes there at once.
- **A server that is away leaves it waiting**, also over the end of the app. Every later look tries again: after 10 seconds, not 60, while a text waits.
- **Until then agents on the same Mac read the older text.** The other way round, somebody's version could be lost.
- **One look at a time.** A save and the usual look could run at once on an iPhone, and each could take the other's news for a fault and fetch everything again.
- **The last press counts.** A second press replaces the text that waits; what is typed after it stays a draft; Discard gives up only that.

## Tests

`garden/editor/quick` in `.garden/tests/speed.robot`, on a Mac and an iPhone, against a server that takes 5 seconds for each answer or hangs up.
