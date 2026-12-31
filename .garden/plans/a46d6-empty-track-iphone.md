# Track shows its tickets when it is opened from another tab

Found on 2026-12-31 while comparing speeds, with `main` at 6bdf364 and Plasma 0.0.14 on a simulated iPhone with 200 tickets. Not tried on a real iPhone.

## Cause

Plasma makes a long page's lines only as far as the screen needs. It asks the scroll view how high it is, `nears_end` in `phone/app.blood`. On a page that isn't on screen yet, the answer can be 0, so it makes none, and nothing asks again until somebody scrolls.

## Fix

Take the height of the page's own view instead: `window_on`, in Plasma's branch `long-pages`. With only that line taken back, the list is empty again.

## Its price

The page is now timed with all it shows, about 27 ms more than the empty one. Opening a ticket then takes about 115 ms on a simulated iPhone, over the limit of 100: see `srb47-fast-pages`.
