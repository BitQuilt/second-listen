"""Counts how many planted lines that move as the sky moves them the slice step keeps as events, kind by kind.

    python3 slice/kept_test.py            forty lines of each kind, held to KEEP of the forty
    python3 slice/kept_test.py --noise    the height each search's noise reaches, for the slice step's SEEN

A search is proven on one recording at a time (checks/), and a slice is six. A line a search finds in each scan can
still be lost between them: seen off the target where only noise stood, taken by another search whose rule does not
fit it, or not found again. So for each kind this plants forty lines in the checks' noise, 200,000 channels of it,
in the three scans on the target and in none off it, each carried a tenth of a hertz a second down the band from
scan to scan, as the telescope's own motion carries a line from the sky at these frequencies:
    steady    on for the whole of each scan, drifting at that rate within it too;
    curved    on for the whole of each scan, its drift changing through the scan, the same bend in every scan;
    blinking  on for three time samples of each scan, a different three in each.
It prints one line of JSON a kind and ends with 0 where the slice step keeps at least KEEP of each forty and reports
no event where nothing was planted. The first whole cadence's slice step kept 40, 4 and 10 of these.

With --noise it searches the six scans with nothing planted and prints, for each search, how high its best sum
stands in a window as wide as the slice step's WIDE spans: the median of the windows' tops and the height one
window in a hundred reaches. SEEN in slice/cadence.py is each search's threshold less that height, taken down to a
tenth and never under 0.8 nor over 1.6, and is measured again when a search is pinned in place of one of these. It
ends with 0 where SEEN is what that rule gives.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import cadence  # noqa: E402
import plant  # noqa: E402

FROM, WIDTH = 300000, 200000  # the channels of the noise recording the scans are cut from
TOP_MHZ = 1500.0
APART_S = 330.0  # seconds from the start of one scan to the start of the next
SKY = -0.1  # Hz/s: what the telescope's own motion gives a line from the sky at these frequencies
ON = (True, False, True, False, True, False)
LINES = 40
BETWEEN = 4800  # channels from one planted line to the next
KEEP = 34  # of the forty, the fewest the slice step is to keep
# Each kind: a line's strength in a scan, summed along its track over the samples it is on in units of the noise, its
# drift within a scan in Hz/s and how fast that changes in Hz/s a second, and how near an event is to be, in MHz.
KINDS = {
    "steady": {"strength": 12.0, "drift": SKY, "bend": 0.0, "within_mhz": 6e-5},
    "curved": {"strength": 22.0, "drift": 0.1, "bend": -0.006, "within_mhz": 4e-4},
    "blinking": {"strength": 13.0, "drift": SKY, "bend": 0.0, "within_mhz": 6e-5},
}


def plant_line(out, noise, c, kind, seconds, samples, foff, tsamp):
    """One line in one scan: at channel c when the cadence begins, carried SKY Hz/s to the scan's start, then along
    its kind's drift and bend within the scan, on for its samples."""
    k = KINDS[kind]
    df = abs(foff) * 1e6
    sigma_f = plant.WIDTH_HZ / (2 * np.sqrt(2 * np.log(2)))
    local = noise[:, max(0, c - 2000):c + 2000]
    sigma = 1.4826 * float(np.median(np.abs(local - np.median(local))))
    level = k["strength"] * sigma / np.sqrt(len(samples))

    def hz(t):
        return SKY * seconds + k["drift"] * t + k["bend"] * t * t / 2

    for n in samples:
        a, b = hz(n * tsamp), hz((n + 1) * tsamp)
        for s in range(plant.SUB):
            p = c + (a + (b - a) * s / plant.SUB) / (foff * 1e6)
            j = np.arange(int(np.floor(p)) - 8, int(np.floor(p)) + 10)
            j = j[(j >= 0) & (j < out.shape[1])]
            out[n, j] += level / plant.SUB * np.exp(-(((j - p) * df) ** 2) / (2 * sigma_f**2))


def cadence_of(x, attrs, kind, seed):
    """Six scans with the kind's forty lines in the three on the target, or with nothing where the kind is None."""
    foff, tsamp = float(attrs["foff"]), float(attrs["tsamp"])
    rng = np.random.default_rng(seed)
    places = [5000 + BETWEEN * j for j in range(LINES)]
    scans, heads = [], []
    for i in range(6):
        noise = plant.fresh(x, np.random.default_rng(seed * 10 + i))[:, FROM:FROM + WIDTH]
        out = noise.astype(np.float64)
        if kind and ON[i]:
            for c in places:
                if kind == "blinking":
                    first = int(rng.integers(1, x.shape[0] - 3))
                    samples = range(first, first + 3)
                else:
                    samples = range(x.shape[0])
                plant_line(out, noise, c, kind, i * APART_S, samples, foff, tsamp)
        scans.append(out.astype(np.float32))
        heads.append({"fch1": TOP_MHZ, "foff": foff, "tsamp": tsamp, "tstart": 61000.5 + i * APART_S / 86400.0,
                      "on": ON[i]})
    return scans, heads, [TOP_MHZ + foff * c for c in places]


def noise_heights(x, attrs):
    """For each search, the tops of its best sums over windows as wide as WIDE spans, in six scans of noise."""
    scans, _heads, _at = cadence_of(x, attrs, None, 77)
    width = 2 * cadence.WIDE + 1
    tops = {kind: [] for kind in cadence.KINDS}
    for s in scans:
        found = cadence.searched(s)
        for kind in cadence.KINDS:
            best = cadence.best_of(found, kind)
            n = len(best) // width
            tops[kind] += list(best[:n * width].reshape(n, width).max(axis=1))
    out = {}
    for kind in cadence.KINDS:
        t, threshold = np.array(tops[kind]), cadence.SEARCHES[kind].THRESHOLD
        hundredth = float(np.quantile(t, 0.99))
        out[kind] = {"windows": len(t), "median_top": round(float(np.median(t)), 2),
                     "one_in_a_hundred": round(hundredth, 2), "threshold": threshold, "seen": cadence.SEEN[kind],
                     "noise_over_seen": round(float((t > threshold - cadence.SEEN[kind]).mean()), 4),
                     "seen_by_the_rule": float(min(1.6, max(0.8, np.floor((threshold - hundredth) * 10) / 10)))}
    return out


def main(argv):
    x, attrs, _root = plant.load(os.path.join(HERE, "..", "checks", "noise.h5"))
    if "--noise" in argv:
        heights = noise_heights(x, attrs)
        print(json.dumps(heights))
        return 0 if all(h["seen"] == h["seen_by_the_rule"] for h in heights.values()) else 1
    ok = True
    for kind, k in KINDS.items():
        scans, heads, at = cadence_of(x, attrs, kind, 77)
        evs, counts = cadence.events(scans, heads)
        kept = sum(any(abs(e["frequency_mhz"] - f) < k["within_mhz"] for e in evs) for f in at)
        other = sum(not any(abs(e["frequency_mhz"] - f) < k["within_mhz"] for f in at) for e in evs)
        passed = kept >= KEEP and other == 0
        ok = ok and passed
        print(json.dumps({"planted": kind, "lines": LINES, "kept": kept, "other_events": other, "counts": counts,
                          "passed": passed}), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
