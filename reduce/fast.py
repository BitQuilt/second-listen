"""The fast search: narrow lines drifting from about 0.57 to 4.6 Hz/s, either way, in one whitened scan.

    search(z) -> (best, drift16, level)    z is a scan whitened by search/steady.py's whiten, time samples by channels
    peaks(best, least, apart, most)        the channels of its first `most` hits, strongest first, the lower channel
                                           first among equals, and how many hits there are beyond them

It is not a command: reduce/fast_reduce.py runs it over a slice's scans, and reduce/fast_test.py holds it.

The steady search sums along straight tracks up to 3.7 channels a time sample. A line drifting faster smears its
power across more channels in each time sample than one channel holds, so little is lost by first summing
neighbouring channels. A level sums k channels to one: k = 2, 4 and 8, each made from the one before it by adding two
neighbours, so every sum is the same tree of 32-bit additions on every machine. On each level the steady search's own
sum is run: each time sample smoothed by a boxcar as wide as the track crosses in it, then summed along every
straight track of a grid of drifts. Each level searches the same drifts in its own channels, from LOW to HIGH
sixteenths of a channel a time sample, so the three levels cover the fine channels' drifts from 3.625 to 29 a time
sample in three octaves. With the L-band recordings' channels and time samples that is 0.571 to 4.57 Hz/s, and the
steady search's grid ends at 3.65 channels a time sample, so the two meet with no gap.

Everything that decides a value is integer arithmetic or one 32-bit operation that rounds the same everywhere: a
drift is a whole number of sixteenths of a channel a time sample, a track's offset at a time sample is that drift at
the sample's middle rounded half up by integer division, the boxcar is scipy's uniform_filter1d as the steady search
uses it, and a sum is scaled by one number, sqrt(w) / sqrt(k T), made with Python's correctly rounded sqrt and
division. Equal sums are taken in a stated order: the first drift in the grid's order, then the lowest level, and
among hits the lower channel first.

What it gives at each fine channel: `best`, the highest sum as a 32-bit float in units of its noise, -inf where no
track of any level stays inside the scan; `drift16`, the drift that gave it in sixteenths of a fine channel a time
sample, a whole number signed as the steady search's drift is (channels, not hertz); and `level`, 2, 4 or 8. A level's
channel spans k fine ones, which all hold its value.
"""
import bisect
import math

import numpy as np
from scipy.ndimage import uniform_filter1d

LEVELS = (2, 4, 8)  # channels summed to one
LOW, HIGH = 29, 58  # sixteenths of a level's channel a time sample: 1.8125 to 3.625
PAD = 1  # channels of a level beyond the track's crossing that a boxcar spans
THRESHOLD = 6.4  # a sum's height, in units of its noise, that is a hit
KEEP_APART = 200  # fine channels between two hits
MOST = 4000  # hits of the first scan on the target that are listed


def scrunched(z):
    """The scan with every two neighbouring channels added, then every two of those, and so on: {k: values}."""
    out, x, k = {}, z, 1
    while k < LEVELS[-1]:
        x = x[:, 0::2] + x[:, 1::2]  # float32 + float32: the same bits on every machine
        k *= 2
        if k in LEVELS:
            out[k] = x
    return out


def width(j):
    """The boxcar's width, in a level's channels, for a drift of j sixteenths: the crossing rounded half up, and PAD."""
    return (abs(j) + 8) // 16 + PAD


def grid():
    """The drifts each level searches, in sixteenths of its channel a time sample, in the order they are tried:
    narrower boxcars first, then the lower drift."""
    js = [j for j in range(-HIGH, HIGH + 1) if abs(j) >= LOW]
    return sorted(js, key=lambda j: (width(j), j))


def offset(j, t):
    """Where a track of drift j sixteenths stands at the middle of time sample t, in channels, rounded half up."""
    return (j * (2 * t + 1) + 16) // 32


def level_search(zk, k):
    """One level's best sum at each of its channels, in units of the noise, and the drift j that gave it."""
    T, N = zk.shape
    best = np.full(N, -np.inf, dtype=np.float32)
    best_j = np.zeros(N, dtype=np.int16)
    acc = np.empty(N, dtype=np.float32)
    cache = {}
    for j in grid():
        w = width(j)
        if w not in cache:
            cache.clear()
            cache[w] = uniform_filter1d(zk, w, axis=1, mode="constant")
        zs = cache[w]
        offs = [offset(j, t) for t in range(T)]
        lo, hi = max(0, -min(offs)), N - max(0, max(offs))
        acc[:] = 0
        for t in range(T):
            acc[lo:hi] += zs[t, lo + offs[t]:hi + offs[t]]
        acc *= np.float32(math.sqrt(w) / math.sqrt(k * T))
        acc[:lo] = -np.inf
        acc[hi:] = -np.inf
        better = acc > best
        best[better] = acc[better]
        best_j[better] = j
    return best, best_j


def search(z):
    """The fast search of one whitened scan, at each fine channel: the best sum over the levels, its drift in
    sixteenths of a fine channel a time sample, and the level that gave it. The channels are a multiple of 8."""
    z = np.asarray(z, dtype=np.float32)
    T, N = z.shape
    if N % LEVELS[-1]:
        raise ValueError(f"a scan the fast search reads holds a multiple of {LEVELS[-1]} channels, and this one {N}")
    best = np.full(N, -np.inf, dtype=np.float32)
    drift16 = np.zeros(N, dtype=np.int32)
    level = np.zeros(N, dtype=np.uint8)
    for k, zk in scrunched(z).items():
        b, j = level_search(zk, k)
        r = np.repeat(b, k)
        better = r > best
        best[better] = r[better]
        drift16[better] = np.repeat(j.astype(np.int32) * k, k)[better]
        level[better] = k
    return best, drift16, level


def peaks(best, least, apart, most=MOST):
    """The channels where the best sum stands above `least`, strongest first, no two within `apart`: the live judge's
    rule, with equal sums taken the lower channel first by a stable sort, and every channel above `least` asked.
    Gives (the first `most` hits, how many more hits there are), so a hit past `most` is counted and not lost."""
    at = np.flatnonzero(best > least)
    order = at[np.argsort(-best[at], kind="stable")]  # at is in channel order, so equal sums keep the lower channel
    kept, near, beyond = [], [], 0  # near: every hit so far in channel order, to ask only the two beside
    for c in order.tolist():
        i = bisect.bisect_left(near, c)
        if (i == len(near) or near[i] - c > apart) and (i == 0 or c - near[i - 1] > apart):
            near.insert(i, c)
            if len(kept) < most:
                kept.append(c)
            else:
                beyond += 1
    return kept, beyond
