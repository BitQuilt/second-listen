"""The intervals the measurements print beside their counts, written out with whole numbers and floats.

    interval(k, n)     the exact 95% interval (Clopper-Pearson) of a share, for k found of n planted
    rate(k, runs)      the exact 95% interval (Garwood) of a count a run, for k counted over `runs` runs
    said(k, n)         a count with its interval as text, 3/3 (0.29-1.00)

    python3 measure/exact_test.py      holds both to values worked by hand and by the review of 19 December 2026

Each bound is found by halving: the share, or the mean, at which the count seen or one further out has a chance of
0.025. Nothing here is kept by hash or decides anything: a bound is printed to three places and no more is meant.

What an interval is not. It is the spread of the count alone, as if every line and every run were a separate draw.
Lines of one slice share its interference and slides of one slice share its peaks, so the truth is wider.
"""
import math

import numpy as np

LEVEL = 0.95
HALVINGS = 60


def at_most(k, n, p):
    """The chance of k or fewer of n, each with chance p."""
    return sum(math.comb(n, i) * p ** i * (1.0 - p) ** (n - i) for i in range(k + 1))


def halved(falls, lo, hi, tail):
    """Where a function that falls from above `tail` to below it crosses it, between lo and hi."""
    for _ in range(HALVINGS):
        mid = (lo + hi) / 2.0
        if falls(mid) > tail:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def interval(k, n, level=LEVEL):
    """The exact interval of a share for k of n: [low, high], each to four places. Nothing planted says nothing."""
    k, n, tail = int(k), int(n), (1.0 - level) / 2.0
    if n <= 0:
        return [0.0, 1.0]
    low = 0.0 if k == 0 else halved(lambda p: at_most(k - 1, n, p), 0.0, 1.0, 1.0 - tail)
    high = 1.0 if k == n else halved(lambda p: at_most(k, n, p), 0.0, 1.0, tail)
    return [round(low, 4), round(high, 4)]


def rate(k, runs, level=LEVEL):
    """The exact interval of a count a run, for k counted over `runs` runs: [low, high], each to four significant
    figures. The count is taken as a Poisson one."""
    k, tail = int(k), (1.0 - level) / 2.0
    logs = np.concatenate([[0.0], np.cumsum(np.log(np.arange(1, k + 1, dtype=np.float64)))])  # log of i!
    i = np.arange(k + 1, dtype=np.float64)

    def most(m, upto):
        return float(np.exp(-m + i[:upto + 1] * math.log(m) - logs[:upto + 1]).sum())

    top = k + 10.0 * math.sqrt(k + 1.0) + 20.0
    low = 0.0 if k == 0 else halved(lambda m: most(m, k - 1), 1e-12, top, 1.0 - tail)
    high = halved(lambda m: most(m, k), 1e-12, top, tail)
    return [float(f"{low / runs:.4g}"), float(f"{high / runs:.4g}")]


def said(k, n):
    """A count with its interval, as text."""
    low, high = interval(k, n)
    return f"{k}/{n} ({low:.2f}-{high:.2f})"
