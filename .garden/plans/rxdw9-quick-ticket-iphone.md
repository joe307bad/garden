# A ticket on an iPhone opens with time to spare

95 of 100 clicks on a ticket took 97 to 104 ms, and the limit is 100. All of it is the app's own work, so a quicker iPhone isn't what it waits for.

| What | Of a ticket's 90 ms |
| --- | --- |
| UIKit goes through the views of both pages as one slides over the other | half |
| The ticket's page is made and laid out | 20 ms |
| The database is read | 12 ms |

What helps is fewer views on both pages, so the change is in Plasma (`waiting-text`, ticket bwxx4-waiting-text there):

- A page that nobody scrolls keeps the lines that show and a quarter of a screen more. The others leave their height behind and are put back before the next picture once it is scrolled.
- A long text on a card, such as a plan, is laid out only where it is nearly in sight.

Garden takes that Plasma. Measured on one iPhone with the old and the new app in turns: 95 of 100 within 89 ms instead of 97, and Back within 45 instead of 50.

That left 95 of 100 within 92 to 97 ms in the three test runs, which isn't time to spare. So the page of a ticket also reads less: only the tests and runs of its own application, of the applications that run tests now, and the one test that ran last of all, as the dot leads there. A unit test compares the page with the one that reads everything, for each of nine tickets.

The 200 tickets of the tests are made a second apart. Track sorts by whole seconds, so their order depended on how quickly the Mac made them.

Tests: .garden/tests/speed.robot, on an iPhone with a server, with a slow one and without a network, and the two about scrolling through 200 tickets.
