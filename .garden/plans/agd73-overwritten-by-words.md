# Saving a new ticket never overwrites another one that is only called alike

A ticket is found by its whole id, by its code, or by its words alone. `save_ticket` did the last one also when the words were meant for a new ticket.

- **Words alone are enough** as long as the change has the same name and application as the ticket, or doesn't mention them.
- **With another name or application** nothing changes. The answer names the ticket that has these words, and says what to do: give its whole id, or choose other words.
- **Two tickets with the same words** can come from two devices. Then the words alone change neither.
- **The answer says what was replaced,** whole: name, application, goal, what users see, mockups, criteria as they were written, use cases, pull request, branch and plan. An agent can put it back. Of gates only the names are said.
- **A plan's file named only by words,** such as `viewer.md`, doesn't replace the plan of `vfve5-viewer`, unless the file is known as its own: what is in it, or what git has of it, was that ticket's plan once, or the plan was last in this file here. Garden notes the last for each checkout. Both stay as they are. Before, writing the new ticket's plan was enough to lose the other one's.

## Good to know

- A ticket that has no plan yet still takes the one from a file with its words: that is how a plan that is written first finds its new ticket.
- A ticket from before there were codes has only its words, so they are its whole id. They change it, as before, and the answer says what was replaced.
- The check is where agents save tickets. The app always uses whole ids.

Tested in `agents.robot`, with the real `garden mcp`.
