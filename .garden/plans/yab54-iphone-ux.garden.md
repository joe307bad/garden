# Polish the iPhone app

Small things on the iPhone that look unfinished, gathered in one ticket. The picture shows how Track is today (0.0.8), not how it should be.

## 1. The dots of the tickets in Track line up

**Cause.** `add_line` in Plasma's `phone/draw.blood` gives a dot that is pressed by itself a view 44 points wide, and the others 9.6. The dots, and the arrow after them, are laid over the end of the row, so the title gets what is left.

**The new row.**

1. The title, two lines at most, then an ellipsis.
2. The ID at the left, the dots at the right.

The area for a finger around the pull request's dot goes over the row without moving the dots.

**Still to decide.**

- Where the number of use cases and the age go, such as "4 use cases · 1d". They stand after the ID today, and the new line only names the ID.
- Whether the arrow at the end stays.
- What happens at the largest text sizes, where an ID and four dots may not fit on one line.

## 2. An app's name stays put when its tickets fold

**Cause, from reading the code; not measured yet.** `.Fold` in Plasma's `phone/draw.blood` puts one of two symbols before the name: an arrow that points right when closed, and one that points down when open. The second is wider, and the name begins where the symbol ends.

**The change.** The symbol gets a place of a fixed width, as wide as the wider of the two at the reader's text size, with the symbol in its middle.

## 3. The parts of a use case are a line of links

A use case's page has seven parts: details, scenario, tickets, dependencies, setup, verification and results. On an iPhone they become buttons side by side, one line that slides sideways when it is wider than the screen, as "Sort by" and the filters are above the tickets in Track. The part that shows sits on a pill.

- `.Links` in Plasma's `phone/draw.blood` draws that line for Track already.
- The part that shows must be in view when the page opens, also when it is the last one. That line starts at its left end today.
- The Mac keeps what it has.

## 4. The sort and the filters stay where they were slid to

**Cause, from reading the code.** A tap on one draws the page again. `fill` in Plasma's `phone/app.blood` puts back how far down the page was, but each `.Links` line is a new scroll view, which starts at its left end.

**The change.** `fill` also remembers how far each line of links was slid, by the line's label and its place among the lines, and puts it back before the page shows, without an animation. A line that got shorter shows its end. The same goes for a page that is drawn again because of news.

A caret that appears beside the chosen sort makes that button wider, so the ones after it still move by the caret's width. Room is kept for it on every sort, so nothing moves.

The line of a use case's parts (3) needs the same: a tap on a part keeps the line where it is, unless that part isn't wholly in view.

## Where it changes

Mostly in Plasma, so other lists with dots, other folds, other pages with parts, and Plasma's tour change with it.
