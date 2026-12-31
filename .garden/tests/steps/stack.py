#!/usr/bin/env python3
"""Reads what stack.m noted, and ends badly if a thread of Garden's iPhone app came near the end of its stack.
usage: stack.py STACK_TXT [KIND...]   each KIND is a message that must have been worked on beside a page"""
import sys

# What an iPhone gives a thread, and how much of it may be used: a quarter stays free, for what a test didn't
# happen to do. The app ends at once where it ends, without a word.
ROOM = {'beside': 544 * 1024, 'main': 1024 * 1024}
MOST = 0.75


def deepest(path):
    """{(thread, kind): bytes}, the most that was used."""
    out = {}
    for line in open(path):
        where, kind, used = line.split()
        if where in ROOM:
            out[where, int(kind)] = max(out.get((where, int(kind)), 0), int(used))
    return out


def check(path, kinds=()):
    all = deepest(path)
    lines = [f'{where:7} {kind:>10} {used / 1024:5.0f} of {ROOM[where] // 1024} KB' for (where, kind), used in sorted(all.items(), key=lambda x: -x[1])]
    said = '\n'.join(lines)
    lacking = [k for k in kinds if ('beside', k) not in all]
    if lacking:
        raise AssertionError(f'nothing was done beside a page for {lacking}\n{said}')
    over = [k for k, used in all.items() if used > MOST * ROOM[k[0]]]
    if over:
        raise AssertionError(f'more than {MOST:.0%} of the stack was used for {over}\n{said}')
    return said


if __name__ == '__main__':
    try:
        print(check(sys.argv[1], [int(k) for k in sys.argv[2:]]))
    except AssertionError as e:
        sys.exit(str(e))
