# Going back to a screen returns to where you had scrolled

Scroll down Track, open a ticket, press Back: Track is where you left it, not at its top. The same goes for every page, on the Mac and the iPhone.

## How it is today

Tried on 2026-12-29, on a Mac and a simulated iPhone, before the change.

- **Mac:** each page is built anew when it shows. `run` in Plasma's `mac/app.blood` starts it at the top, unless it has the same title and tab as the page before. Garden remembers which pages were shown (`past` and `future` in `garden/app/screens.blood`), but only their paths, not their positions.
- **iPhone:** the screens below the top one stay alive, and iOS keeps their positions by itself. Track also kept its position when it was drawn again while a ticket was open. The lists that Apps and Settings begin with didn't: a new table replaces them, and it started at the top (`fill_first` in `phone/app.blood`).

## What it will do

- **Back and Forward return to the position the page had when you left it.** Each visit has its own: if Track is in the history twice, each has its own position.
- **Going to a page any other way starts at its top,** as today: a click on a tab, a row or a link.
- **If the page got shorter,** it goes as far down as it can.
- **Positions last while the app is open.** They are not saved to disk or shared with other devices.

## Steps

### 1. Reproduce it

Scroll, open a page, go back, and note the position before and after, on the Mac and in the simulator. On the iPhone, do it with and without new data arriving in between. Done: see above.

### 2. Plasma: a screen says which page it is

`Screen` in `core/view.blood` gets `at: str = ""`, the page's name. Titles don't do, as two pages can have the same one. An app that leaves it out works as before.

### 3. Plasma on the Mac: positions beside the history

`run` keeps two lists of page name and position: what is behind, and what is ahead.

- When the page's name changes, the position of the page being left is kept:
  - After the screen's `back` message, it goes on the list ahead, and the last one behind is taken off and scrolled to.
  - After its `forward` message, the other way round.
  - After anything else that was pressed, it goes on the list behind, and the list ahead is cleared. That is when Garden changes its own history too.
- If the name taken off isn't that of the page now showing, the page starts at its top.
- `scroll_to` does the scrolling. It already builds as much of a long page as it needs, and stops at the end of a shorter one.

### 4. Plasma on the iPhone: lists keep their position

`fill_first` puts a list's position back when it replaces the table, as `fill` does for other pages. Both show the end of a page that got shorter.

### 5. Garden

`screen` in `garden/app/screens.blood` sets `at` to `m.path()`. Garden pins Plasma v0.0.13. Steps 2 to 4 came with v0.0.12, but there an iPhone page can stay half drawn.

## Together with srb47-fast-pages

- That ticket's Plasma work and this one's are both merged (joe307bad/plasma#20 and #19). Its changes to Garden, blood #21, merge before this ticket's, which needs them for the 100 ms.
- That ticket keeps the position when a page changes by itself. This one does Back and Forward. Both change the same lines of `run`.
- Its limit of 100 ms for a page to show holds for Back to a page that was scrolled far down, too. Measured on 2026-12-30 with both tickets together, on a busy Mac, going back 40 times to the end of 200 tickets:
  - Mac: half within 56 ms, 95 of 100 within 68 ms.
  - Simulated iPhone: half within 65 ms, 95 of 100 within 79 ms.
  - Without that ticket's changes to Garden, Back takes longer: opening Track itself is slow then. Returning to the position is about 6 ms of it.

## Tests

- **Unit tests:** which position each step through the history gives, in Plasma; that `at` is the path, in Garden.
- **Robot tests in `apps.robot`,** one for the Mac and one for the iPhone, with pictures before leaving and after coming back. Plasma's `PLASMA_CLICKS` and `-PlasmaClicks` press at set times without taking the screen. The Mac's can already scroll; the iPhone's needs that added. The test database needs enough tickets for Track to be longer than a window.
- **Two new use cases,** `garden/apps/scroll-mac` and `garden/apps/scroll-phone`. They are added when the tests are written: syncing Garden from one branch removes the use cases of other tickets' branches.

## Not in this ticket

- Positions after the app is closed and opened again.
- How far a wide table was scrolled sideways.
- Clicking the tab you are already in, which is nced7-click-page-from-nested.
