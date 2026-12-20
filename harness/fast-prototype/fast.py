"""A prototype of the fast search: narrow lines drifting from about 0.55 to 4.4 Hz/s, either way, in one whitened scan.

    python3 fast.py <slice.npz or window.h5>     searches each scan and prints its fast hits as one line of JSON

    search(z) -> (best, drift16, level)   z is a scan whitened by search/steady.py's whiten, time samples by channels

The steady search sums along straight tracks up to 3.7 channels a time sample. A line drifting faster smears its
power across more channels in each time sample than one channel holds, so nothing is lost by first summing
neighbouring channels. A level sums k channels to one, exactly: k = 2, 4 and 8, each made from the one before it by
adding two neighbours, so every sum is the same tree of float32 additions on every machine. On each level the steady
search's own sum is run: each time sample smoothed by a boxcar as wide as the track crosses in it, then summed along
every straight track of a grid of drifts. Each level searches the same drifts in its own channels, from LOW to HIGH
sixteenths of a channel a time sample, so the three levels cover the fine channels' drifts from 3.625 to 29 a time
sample in three octaves, each at the same cost per channel of the level.

Everything that decides a value is integer arithmetic or one float32 operation that rounds the same everywhere: a
drift is a whole number of sixteenths of a channel a time sample, a track's offset at a time sample is that drift at
the sample's middle rounded half up by integer division, the boxcar is scipy's uniform_filter1d as the steady search
uses it, and a sum is scaled by one number, sqrt(w) / sqrt(k T), made with Python's correctly rounded sqrt and
division. Equal sums are taken in a stated order: the first drift in the grid's order, then the lowest level.
"""
import json
import math
import os
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d

LEVELS = (2, 4, 8)  # channels summed to one
LOW, HIGH = 29, 58  # sixteenths of a level's channel a time sample: 1.8125 to 3.625
PAD = 1  # channels of a level beyond the track's crossing that a boxcar spans
THRESHOLD = 6.4  # a sum's height, in units of its noise, that is a hit (measured, see DESIGN.md)
KEEP_APART = 200  # fine channels between two hits


def scrunched(z):
    """The scan with every two neighbouring channels added, then every two of those, and so on: {k: values}."""
    out, x, k = {}, z, 1
    while k < LEVELS[-1]:
        x = x[:, 0::2] + x[:, 1::2]  # float32 + float32: the same bits on every machine
        k *= 2
        if k in LEVELS:
            out[k] = x
    return out


def grid():
    """The drifts each level searches, in sixteenths of its channel a time sample, in the order they are tried:
    narrower boxcars first, then the lower drift."""
    js = [j for j in range(-HIGH, HIGH + 1) if abs(j) >= LOW]
    return sorted(js, key=lambda j: (width(j), j))


def width(j):
    """The boxcar's width, in a level's channels, for a drift of j sixteenths: the crossing rounded half up, and PAD."""
    return (abs(j) + 8) // 16 + PAD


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
    sixteenths of a fine channel a time sample, and the level that gave it. A level's channel spans k fine ones,
    which all hold its value."""
    T, N = z.shape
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


def peaks(best, least, apart, most=400):
    """The live judge's peaks with equal sums taken the lower channel first."""
    order = np.argsort(-best, kind="stable")
    order = order[best[order] > least][:20000]
    kept = []
    for c in order:
        if all(abs(int(c) - k) > apart for k in kept):
            kept.append(int(c))
        if len(kept) >= most:
            break
    return kept


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.environ.get("SECOND_LISTEN", "."), "search"))
    import steady  # noqa: E402
    path = sys.argv[1]
    if path.endswith(".npz"):
        f = np.load(path)
        scans = [f[f"scan{i}"] for i in range(6)]
    else:
        import h5py
        with h5py.File(path, "r") as h:
            scans = [h[f"scan{i}"][:] for i in range(6)]
    out = []
    for x in scans:
        b, d, lv = search(steady.whiten(np.asarray(x, dtype=np.float32)))
        out.append([[c, round(float(b[c]), 3), int(d[c]), int(lv[c])] for c in peaks(b, THRESHOLD, KEEP_APART)])
    print(json.dumps({"hits": out}))
