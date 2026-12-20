"""Holds the fast search, reduce/fast.py, to what was measured of it, and holds its grid to integer arithmetic.

    python3 reduce/fast_test.py

What it holds:
    recovery: twenty lines a cell, planted with reduce/inject.py's add() at 1.5 and 4.0 Hz/s and strengths 22, 27,
    33, 40 and 50, their signs alternating, in the arrangement of the checks' noise (checks/plant.py's fresh()) and
    at the places the prototype's measurement of 19 December 2026 used for the same cell, so a cell here is that
    cell. A line is found where the fast sum stands above THRESHOLD within 60 channels of its place at the scan's
    start. Each cell finds at least what the prototype found there (RECOVERED), less one line. On ten lines a cell
    in other arrangements the counts near half recovery move by more than a line or two from run to run of the
    noise, so the cells are the measured ones. They reuse the prototype's own seeds, so they pin the search to what
    the prototype measured, a regression pin, and are not a fresh measurement of it;
    noise: ten fixed arrangements of the noise with nothing planted hold no fast sum above NOISE_TOP, 6.0. The highest
    the prototype measured, in 45 arrangements, was 5.77, so a change that lifts the noise toward THRESHOLD is seen
    before it makes hits. checks/plant.py's fresh() rolls only the middle 70% of each time sample, so arrangements
    share the rest and are not independent scans: those 45 are worth about 32;
    peaks: on a band of 25,000 channels above THRESHOLD and one channel above it far off, every separate hit is
    counted, the ones past `most` as beyond, and the hits kept and beyond are those a plain greedy pass finds;
    the grid: every drift from LOW to HIGH sixteenths either way, once, in the order of its boxcar's width and then
    the drift; every width (|j| + 8) // 16 + PAD; every offset a whole number made from whole numbers; and each level
    the one before it with every two neighbouring channels added, bit for bit;
    a tripwire: reduce/reduce.py's name covers no file of the fast search and imports none, so the three searches'
    product and its name are what they would be without it.

It prints one line of JSON and ends with 0 where all of that held.
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
for folder in ("checks", "search", "reduce"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import fast  # noqa: E402
import inject  # noqa: E402
import plant  # noqa: E402
import steady  # noqa: E402

LINES, NEAR = 20, 60
NOISE_TOP = 6.0  # the most a fast sum of the noise with nothing planted may be: the measured highest is 5.77
# Lines of twenty found by the prototype in noise, by drift and strength, measured on 19 December 2026; and the seed
# of each cell there: 5000 and the cell's place among six drifts (0.6, 1.0, 1.5, 2.0, 3.0, 4.0 Hz/s) by eleven
# strengths (8, 11, 14, 18, 22, 27, 33, 40, 50, 60, 75).
RECOVERED = {1.5: {22: 6, 27: 18, 33: 20, 40: 20, 50: 20}, 4.0: {22: 1, 27: 0, 33: 6, 40: 11, 50: 19}}
DRIFTS_THEN = (0.6, 1.0, 1.5, 2.0, 3.0, 4.0)
STRENGTHS_THEN = (8, 11, 14, 18, 22, 27, 33, 40, 50, 60, 75)


def floor_of(twenty):
    """The fewest of twenty a cell is to find: what the prototype found there, less one, and never below none."""
    return max(0, twenty - 1)


def seed_of(hz_s, strength):
    return 5000 + DRIFTS_THEN.index(hz_s) * len(STRENGTHS_THEN) + STRENGTHS_THEN.index(strength)


def cell(x, head, seed, hz_s, strength):
    """How many of LINES lines at hz_s and a strength the fast search finds in one fresh arrangement of the noise."""
    s = plant.fresh(x, np.random.default_rng(seed))
    n, rows = s.shape[1], []
    for g in range(LINES):
        c = 60000 + g * (n - 120000) // LINES + ((g * 0.618) % 1.0)
        sign = 1.0 if g % 2 else -1.0
        row = inject.line(0, c, sign, head)
        row["strength"] = strength
        row["drift"] = np.float32(sign * hz_s * head["tsamp"] / (head["foff"] * 1e6))
        lo = int(c) - 30000
        w = s[:, lo:lo + 60000].copy()
        inject.add(w, lo, head, head, row)
        s[:, lo:lo + 60000] = w
        rows.append(row)
    best, _drift16, _level = fast.search(steady.whiten(s))
    found = 0
    for row in rows:
        p = int(np.floor(float(row["channel"]) + 0.5))
        found += int(float(best[p - NEAR:p + NEAR + 1].max()) > fast.THRESHOLD)
    return found


def grid_problems():
    """What is wrong with the grid, the offsets and the levels, or nothing."""
    out = []
    js = fast.grid()
    want = sorted((j for j in range(-fast.HIGH, fast.HIGH + 1) if abs(j) >= fast.LOW),
                  key=lambda j: ((abs(j) + 8) // 16 + fast.PAD, j))
    if js != want or len(set(js)) != 2 * (fast.HIGH - fast.LOW + 1):
        out.append("the grid is not every drift from LOW to HIGH either way, once, in its order")
    if any(fast.width(j) != (abs(j) + 8) // 16 + fast.PAD for j in js):
        out.append("a width is not (|j| + 8) // 16 + PAD")
    if any(type(fast.offset(j, t)) is not int for j in js for t in range(16)):
        out.append("an offset is not a whole number")
    if any(fast.offset(j, t) != (j * (2 * t + 1) + 16) // 32 for j in js for t in range(16)):
        out.append("an offset is not the drift at the sample's middle rounded half up")
    z = np.random.default_rng(7).standard_normal((16, 4096)).astype(np.float32)
    levels = fast.scrunched(z)
    before = z
    for k in fast.LEVELS:
        made = before[:, 0::2] + before[:, 1::2]
        if sorted(levels) != list(fast.LEVELS) or levels[k].dtype != np.float32 or \
                levels[k].tobytes() != made.tobytes():
            out.append(f"level {k} is not the level before it with every two neighbours added")
        before = made
    return out


def greedy(best, least, apart):
    """Every separate hit, strongest first and the lower channel first among equals, asked against every hit before
    it: the rule `peaks` keeps, written the slow way."""
    out = []
    for c in sorted(np.flatnonzero(best > least).tolist(), key=lambda c: (-float(best[c]), c)):
        if all(abs(c - h) > apart for h in out):
            out.append(c)
    return out


def peaks_problems():
    """What is wrong where `peaks` loses a hit in a crowded scan, or nothing."""
    best = np.full(1 << 17, -np.inf, dtype=np.float32)
    best[:25000] = 7.0 + (np.arange(25000) % 97).astype(np.float32) / 10.0
    best[100000] = 6.5
    out = []
    for most in (fast.MOST, 50):
        kept, beyond = fast.peaks(best, fast.THRESHOLD, fast.KEEP_APART, most)
        every = greedy(best, fast.THRESHOLD, fast.KEEP_APART)
        if kept != every[:most] or beyond != len(every) - len(kept):
            out.append(f"peaks with most {most} keeps {len(kept)} and counts {beyond} beyond, of {len(every)} hits")
        if most > len(every) and 100000 not in kept:
            out.append("peaks loses the lone hit far from a crowded band")
    return out


def tripwire_problems():
    """What is wrong where the three searches' reduction would be moved by the fast search, or nothing."""
    with open(os.path.join(HERE, "reduce.py"), encoding="utf-8") as f:
        text = f.read()
    sys.path.insert(0, HERE)
    import reduce

    out = []
    if any("fast" in name for name in reduce.NAME_FILES):
        out.append("reduce/reduce.py's name covers a file of the fast search")
    if "import fast" in text:
        out.append("reduce/reduce.py imports the fast search")
    return out


def main():
    t0, failed, said = time.time(), [], {"cells": {}, "noise_tops": []}
    x, attrs, _root = plant.load(os.path.join(ROOT, "checks", "noise.h5"))
    head = {"fch1": float(attrs["fch1"]), "foff": float(attrs["foff"]), "tsamp": float(attrs["tsamp"]),
            "tstart": float(attrs["tstart"]), "on": True}
    for hz_s, cells in RECOVERED.items():
        for strength, twenty in cells.items():
            found = cell(x, head, seed_of(hz_s, strength), hz_s, strength)
            said["cells"][f"{hz_s}/{strength}"] = found
            if found < floor_of(twenty):
                failed.append(f"{hz_s} Hz/s at strength {strength}: {found} of {LINES}, under {floor_of(twenty)}")
    for n in range(10):
        best, _d, _lv = fast.search(steady.whiten(plant.fresh(x, np.random.default_rng(1000 + n))))
        top = float(best.max())
        said["noise_tops"].append(round(top, 2))
        if top > NOISE_TOP:
            failed.append(f"arrangement {n} of the noise holds a fast sum of {top} with nothing planted")
    failed += grid_problems() + peaks_problems() + tripwire_problems()
    print(json.dumps({"passed": not failed, "failed": failed, **said, "seconds": round(time.time() - t0, 1)}))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
