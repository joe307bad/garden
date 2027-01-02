# A sign-in that ends as an editor opens loses no text

Changing the server deletes what came from the old one, once somebody has signed in at the new one. They agreed to that, but only to what there was then.

- **What was agreed is kept, text by text**, beside the database: what is written and not saved, and what is saved and not sent.
- **Opening an editor takes the agreement back** for its text, before a letter is typed.
- **The sign-in looks once more before it deletes**, in one turn with whoever keeps what is typed. If there is anything that nobody agreed to, nothing is deleted, and the page Server asks "Change Server?" again, naming it. The login was used up, so the person signs in once more.
- **An editor that opens a moment too late doesn't open**: its ticket is gone, and the page shows that.

The same holds for `garden login --delete-old` and `garden mcp`, which finish a sign-in through the same function.

Proved by a test in `.garden/tests/editor.robot`, on a Mac and an iPhone: a pretended server gives no answer until something is typed.
