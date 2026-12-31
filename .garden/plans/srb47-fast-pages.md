# Moving between pages is instant

A click shows the next page within 100 ms in 95 of 100 tries, with 200 tickets and 2,000 results, on a Mac and an iPhone, also while a slow server answers and without a network.

## What was done, and where it is

1. **The Mac, and most of the iPhone** (blood #21, plasma #20, merged): the server is asked on a thread of its own, a page opens before its pictures are here, and gates are worked out once.
2. **Opening a ticket on an iPhone** (this pull request, with joe307bad/plasma#32) was the one page still over the limit.
   - A page that slides in was laid out before it was in the window, and again once UIKit moved it in. Now it is put behind the page that shows first, and is laid out once.
   - Every page followed the keyboard's edge, which is much of what UIKit does for a new page. Now only pages with something to type in do.
   - A page was laid out again at each step of a scroll. Now it is only once it was scrolled far enough to need it.

## How it is measured

The apps press their own buttons at set times and write how long each page took (`steps/pages.py`), in `speed.robot`, one test at a time on a quiet Mac. Builds are compared on one simulated iPhone, taking turns, because two iPhones, or one that has just started, differ by more than what is measured.

| A ticket opens, simulated iPhone | half | 95 of 100 |
|---|---|---|
| before (measured earlier, not in turns) | 123 ms | 134 ms |
| laid out again only when scrolled | 93 ms | 112 ms |
| laid out once, the keyboard only where needed | 80 ms | 88 ms |

## What is left alone

- UIKit's own slide takes about half of what remains.
- The database is read for each page, which takes about 4 ms.
- A real iPhone was not measured.
