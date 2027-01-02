#!/usr/bin/env python3
"""Times how long Garden's pages take to show after a click, on a database of 200 tickets and 2,000 results.
The app presses its own buttons and says how long each page took, from when the press was due until the page
was drawn: a press that had to wait for something else counts that too. On an iPhone a page is drawn as it
begins to slide in.

usage: pages.py mac|phone APP [ROUNDS] [quiet|slow|none] [worst]
`slow` is a team's server that takes 5 seconds to answer everything, `none` is one that can't be reached.
`worst` prints one number: 95 of 100 clicks on the slowest page were at least this quick, in milliseconds.
With WORK=1 it is the time the app itself was working, which other programs hardly change."""
import math, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import device, many, pretend_hub

# garden/app/screens.blood says what these are.
SHOW, VIEW, TICKET, BACK, PART = 1, 3, 4, 19, 24
APPS, TRACK, QUEUES, RELEASES, SETTINGS = 0, 1, 2, 3, 4
RESULTS, PARTS = 6, 8
LIMIT = 100.0


def case(app, scenario, k):
    return app * (1 + many.SCENARIOS * (1 + many.CASES)) + 2 + scenario * (1 + many.CASES) + k


def walk(rounds, phone=False):
    """What is pressed, as (page, kind, arg). Each round opens every page once, in an order a person would."""
    dice, out, one = random.Random(7), [], case(0, 0, 0)
    for _ in range(rounds):
        ticket = dice.randrange(many.APPS * many.TICKETS)
        # Another than the last: Apps opens where it was left, so that one would show already.
        was = one
        while one == was:
            one = case(dice.randrange(many.APPS), dice.randrange(many.SCENARIOS), dice.randrange(many.CASES))
        out += [('Track', VIEW, TRACK), ('A ticket', TICKET, ticket)]
        # An iPhone's Back button is UIKit's own.
        out += [('Back', 0 if phone else BACK, 0)]
        out += [('Apps', VIEW, APPS), ('A use case', SHOW, one), ("A use case's results", PART, one * PARTS + RESULTS)]
        # The app remembers which part was open, so without this the next use case would open at its results.
        out += [('Its details', PART, one * PARTS)]
        out += [('Queues', VIEW, QUEUES), ('Settings', VIEW, SETTINGS)]
    return out


def script(presses, least):
    dice = random.Random(11)
    # Uneven pauses, so presses don't keep step with anything the app does by itself.
    return ','.join(f'{dice.randrange(least, least + 180)} {kind} {arg}' for _, kind, arg in presses)


def server(how):
    # An address that is kept free for examples: nothing answers there, not even to say no.
    return {'quiet': None, 'none': 'http://192.0.2.1:8437'}[how] if how != 'slow' else pretend_hub.Hub(delay=5.0)


def table(presses, said):
    """Milliseconds per page, from the lines the app wrote: click KIND ARG MICROSECONDS drawn|same WORK."""
    lines = [l.split() for l in said if l.startswith('click ')]
    same = [p for p, l in zip(presses, lines) if l[4] != 'drawn']
    if same:
        raise AssertionError(f'{len(same)} presses changed nothing, such as {same[0]}')
    pages = {}
    for (page, _, _), l in zip(presses, lines):
        pages.setdefault(page, []).append(float(l[5 if os.environ.get('WORK') else 3]) / 1000)
    return pages


def share(all, part):
    return sorted(all)[max(0, math.ceil(len(all) * part) - 1)]


def report(pages):
    lines = [f'{"":22} {"half":>9} {"95 of 100":>10} {"slowest":>9}  within {LIMIT:.0f} ms']
    for page, all in pages.items():
        ok = sum(ms <= LIMIT for ms in all)
        lines.append(f'{page:22} {share(all, .5):6.0f} ms {share(all, .95):7.0f} ms {max(all):6.0f} ms  {ok} of {len(all)}')
    return '\n'.join(lines)


def filled(presses, said):
    """On an iPhone, Track has its tickets each time it shows, to the end of the screen: an empty page is drawn sooner."""
    seen = [l.split() for l in said if l.startswith('scrolled ')]
    here = None
    for (page, _, _), l in zip(presses, seen):
        here = 'Track' if page == 'Track' or page == 'Back' and here == 'A ticket' else page
        if here == 'Track' and (int(l[3]) or not int(l[5])):
            raise AssertionError(f'{page}: Track showed with {l[5]} tickets, and {l[3]} points of it empty')


def measure(d, rounds, how):
    d.fill(server(how))
    presses = walk(rounds, isinstance(d, device.Phone))
    d.start('queues', script(presses, d.least))
    try:
        said = d.wait_for(len(presses))
        if isinstance(d, device.Phone):
            filled(presses, said)
        return table(presses, said)
    finally:
        d.stop()


if __name__ == '__main__':
    kind, app, *rest = sys.argv[1:]
    d = device.of(kind, app)
    try:
        pages = measure(d, int(rest[0]) if rest else (8 if kind == 'phone' else 20), rest[1] if len(rest) > 1 else 'quiet')
    finally:
        d.close()
    print(f'{max(share(all, .95) for all in pages.values()):.1f}' if 'worst' in rest else report(pages))
