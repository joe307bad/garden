# Mark a ticket as merged

Someone marks a ticket as merged where they see it, in Track, and it leaves the list. A filter brings the merged ones back.

## How it is kept

- A ticket has one more fact, `merged`: when somebody marked it, or empty. It is part of the ticket, so it is saved, sent to the hub, and sent later when the hub is away, like any other change to it, and a new version of the hub isn't needed.
- Nothing works it out from GitHub. A person says so, whatever the gates say, and no gate reads it.
- An agent that saves the ticket leaves it as it is. `tickets` and `show_ticket` say that a ticket is merged.
- **An older Garden drops it.** One from before this doesn't know the fact, and leaves it out when it writes a ticket again. Every machine of a team should update.

## How it shows

- Track shows either the tickets that aren't merged, or with the Merged filter only those that are. What it counts, such as "2 of 5 all green", is about the ones that filter shows.
- The filter is kept on the device beside the others, and works together with them.
- The option is made by Plasma, for any table's line: `acts`. A Mac shows it in a menu for the right button, or Control and Return on the keyboard. An iPhone uncovers it when the line is dragged to the left. VoiceOver offers it as an action. On a merged ticket it has a check mark, and takes the mark away again.
- The app writes to its own database and draws at once. The hub hears of it right after, so nobody waits for the network.

## Steps

1. Plasma: `Line.acts`, drawn on both, with a test in its tour. It is a pull request of its own there.
2. Garden: the fact, the filter, and the two apps.
3. Tests: the apps' own menu and drag, and a team where one app marks a ticket and the other follows.

Garden is pinned to Plasma's commit until Plasma has a release with it. Then the tag takes the commit's place.
