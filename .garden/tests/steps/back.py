"""How quick going back is to a page that was left at its end, timed as pages.py times every page: from when the
press was due until the page was drawn. A page that comes back quickly but somewhere else doesn't count."""
import os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import device, many, pages

END = 99999    # further down than any page is long
LONG = 3000    # points: Track with 200 tickets is longer than this


def presses(rounds, phone=False):
    """Scrolls Track to its end, then opens a ticket and goes back, so many times. Back leaves Track at its end again."""
    dice, out = random.Random(5), [('To the end', 'scroll' if phone else 0, END)]
    for _ in range(rounds):
        out += [('A ticket', pages.TICKET, dice.randrange(many.APPS * many.TICKETS)), ('Back', 0 if phone else pages.BACK, 0)]
    return out


def read(asked, said):
    """Milliseconds each Back took, and where it should have led: the end of the page. The app writes
    `click KIND ARG MICROSECONDS drawn|same WORK`, then `scrolled Y`."""
    clicks, places = [l.split() for l in said if l.startswith('click ')], [int(l.split()[1]) for l in said if l.startswith('scrolled ')]
    if len(clicks) < len(asked) or len(places) < len(asked):
        raise AssertionError(f'{len(clicks)} presses and {len(places)} places for {len(asked)}')
    end, took = places[0], []
    if end < LONG:
        raise AssertionError(f'Track ends {end} points down, so it is too short to tell')
    for n, ((page, _, arg), click, place) in enumerate(zip(asked, clicks, places)):
        if n == 0:
            continue
        if click[4] != 'drawn':
            raise AssertionError(f'press {n}, {page} {arg}, changed nothing')
        if place != (end if page == 'Back' else 0):
            raise AssertionError(f'press {n}, {page} {arg}, shows {place} points down; Track was left {end} down')
        if page == 'Back':
            took.append(float(click[3]) / 1000)
    return took, end


def measure(d, rounds):
    d.fill()
    asked = presses(rounds, isinstance(d, device.Phone))
    # A moment for the first page to be there, then uneven pauses.
    d.start('track', '1500 ' + pages.script(asked, d.least).split(' ', 1)[1])
    try:
        return read(asked, d.wait_for(len(asked)))
    finally:
        d.stop()
