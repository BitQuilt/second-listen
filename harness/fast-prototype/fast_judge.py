"""A prototype of the fast judge: which fast hits of the first scan on the target are fast events, from each scan's
fast sums, beside the three searches' answer and never among it.

    fast_fate(found, heads, c) -> (fate, again)
    fast_judged(found, heads) -> (events, counts)

`found[i]` is scan i's fast search: (best, drift16, level) at each fine channel, as fast.search gives it. A fast hit
is followed where its drift carries it, as the live judge follows a steady hit: its place at the first scan's start
is the middle of its level's channel, and in scan i it stands at that place plus its drift times the time samples
from the first scan on the target's start to scan i's. It is off_target_too where the fast search holds anything above
FAINT in a scan off the target within the window there; not_again where, in a later scan on the target, the highest
fast sum in the window is not above STRONG or its drift is more than AGREE sixteenths of a fine channel a time sample
from the hit's; else an event. A fast hit drifts at least 3.625 channels a time sample, so none is still.
"""
import numpy as np

import fast

STRONG = fast.THRESHOLD  # a fast hit, in the first scan on the target and in the later ones
FAINT = fast.THRESHOLD - 1.6  # enough, in a scan off the target, to say the thing is there too
NEAR = 24  # fine channels either side of where a drift carries a hit, before its uncertainty is added
SHARE = 0.25  # of the drift, times the time samples, added either side: the steady judge's
AGREE = 10  # sixteenths of a fine channel a time sample, times the hit's level: how near a later drift is


def steps_to(heads, first, i):
    return (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]


def window(heads, first, i, start, k, d16, n):
    """The fine channels of scan i that a fast hit at block `start` of level k, drifting d16 sixteenths, is looked
    for in: the steady judge's window, about the middle of the hit's block."""
    steps = steps_to(heads, first, i)
    d = d16 / 16.0
    p = int(round(start + (k - 1) / 2.0 + d * steps))
    w = int(NEAR + SHARE * abs(d) * abs(steps))
    return max(0, p - w), min(n, max(0, p + w + 1))


def fast_fate(found, heads, c):
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first = on[0]
    best0, d0, lv0 = found[first]
    n = len(best0)
    k = int(lv0[c])
    start = c - c % k
    d16 = int(d0[c])
    for i in off:
        lo, hi = window(heads, first, i, start, k, d16, n)
        if hi > lo and float(found[i][0][lo:hi].max()) > FAINT:
            return "off_target_too", None
    again = []
    for i in on[1:]:
        lo, hi = window(heads, first, i, start, k, d16, n)
        if hi <= lo:
            return "not_again", None
        j = lo + int(np.argmax(found[i][0][lo:hi]))
        if float(found[i][0][j]) > STRONG and abs(int(found[i][1][j]) - d16) <= AGREE * k:
            again.append(float(found[i][0][j]))
        else:
            return "not_again", None
    return "event", again


def fast_judged(found, heads):
    on = [i for i, h in enumerate(heads) if h["on"]]
    first = on[0]
    h = heads[first]
    best0, d0, lv0 = found[first]
    counts = {"hits": 0, "off_target_too": 0, "not_again": 0}
    events = []
    for c in fast.peaks(best0, STRONG, fast.KEEP_APART):
        counts["hits"] += 1
        fate, again = fast_fate(found, heads, c)
        if fate == "event":
            k = int(lv0[c])
            start = c - c % k
            events.append({"channel": c, "frequency_mhz": round(h["fch1"] + h["foff"] * (start + (k - 1) / 2.0), 6),
                           "drift_hz_s": round(int(d0[c]) / 16.0 * h["foff"] * 1e6 / h["tsamp"], 2), "level": k,
                           "strength": [round(float(best0[c]), 1)] + [round(a, 1) for a in again]})
        else:
            counts[fate] += 1
    events.sort(key=lambda e: e["frequency_mhz"])
    return events, counts
