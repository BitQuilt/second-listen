"""Shows that a planted line's window is searched as the whole scan would be, in the middle the reduction uses.

    python3 reduce/window_test.py

The reduction does not search a whole scan again for each planted line: it cuts a window HALF channels either side
of the line, adds the line and searches the window. The whitening looks some thousands of channels either side, so
near its edges a window's sums are not the whole scan's. This takes the checks' noise as one scan, adds LINES lines
of a plan to it at once, searches the whole of it, then cuts each line's window as the reduction does and searches
that. It prints, as one line of JSON, how many channels in from a window's edge the last difference stands, over
every sum the reduction keeps, and ends with 0 where no value differs further in than GUARD: the middle of every
window is then value for value the whole scan's. The separate peaks the reduction keeps for a planted line are taken
from that middle, so they are held to the whole scan's too: for each search, the peaks of the window that stand in
its middle are to be the peaks of the whole scan there, channel for channel and value for value.

A neighbouring line stands at least 8,700 channels off, outside the window, and what it changes reaches the
window's edge and not its middle; it is counted among the differences all the same, so the reach printed is no less
than a window's own.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import inject  # noqa: E402
import plant  # noqa: E402
import reduce  # noqa: E402

LINES = 6  # lines of the plan that are tried, spread over the ladder
SAMPLES = "sha256:" + "5" * 64  # the name the plan is made for
AROUND = 64  # channels either side of a window's middle that the whole scan's peaks are taken with


def parts(found):
    """A scan's sums by name, the steady search's drifts among them."""
    return {"steady": found["steady"][0], "drift": found["steady"][1], "curved": found["curved"],
            "blinking": found["blinking"], "plain": found["plain"], "wide": found["wide"]}


def main():
    x, attrs, _root = plant.load(os.path.join(HERE, "..", "checks", "noise.h5"))
    x = np.asarray(x, dtype=np.float32)
    n = x.shape[1]
    head = {"on": True, "fch1": float(attrs["fch1"]), "foff": float(attrs["foff"]), "tsamp": float(attrs["tsamp"]),
            "tstart": 61000.5}
    plan = inject.plan(SAMPLES, [head], n)
    rows = plan[::len(plan) // LINES][:LINES]
    whole, cut = x.copy(), []
    for row in rows:  # each line's window is cut from the scan before any line is added, as the reduction cuts it
        centre = int(np.floor(inject.place(row, head, head, 0) + 0.5))
        lo, hi = max(0, centre - reduce.HALF), min(n, centre + reduce.HALF + 1)
        lo -= lo % 2
        window = x[:, lo:hi].copy()
        inject.add(window, lo, head, head, row)
        cut.append((lo, hi, window))
        inject.add(whole[:, lo:hi], lo, head, head, row)
    all_of = parts(reduce.searched(whole))
    reach, unlike_inside, compared, peaks_compared, peaks_unlike = 0, 0, 0, 0, 0
    for lo, hi, window in cut:
        mine = parts(reduce.searched(window))
        for name, values in mine.items():
            differs = np.flatnonzero(values != all_of[name][lo:hi])
            if len(differs):
                depth = np.minimum(differs if lo > 0 else n, (hi - lo - 1 - differs) if hi < n else n)
                reach = max(reach, int(depth.max()) + 1)
                unlike_inside += int((depth >= reduce.GUARD).sum())
            compared += max(0, hi - lo - 2 * reduce.GUARD)
        # The separate peaks of the middle, as the reduction takes a planted line's: the window's and the scan's.
        core = (lo + reduce.GUARD if lo > 0 else 0, hi - reduce.GUARD if hi < n else n)
        a, b = max(0, core[0] - AROUND), min(n, core[1] + AROUND)
        for kind in reduce.KINDS:
            of_window = reduce.separate(mine[kind], reduce.PEAK_FLOOR[kind])[0] + lo
            of_scan = reduce.separate(all_of[kind][a:b], reduce.PEAK_FLOOR[kind])[0] + a
            of_window = of_window[(of_window >= core[0]) & (of_window < core[1])]
            of_scan = of_scan[(of_scan >= core[0]) & (of_scan < core[1])]
            same = len(of_window) == len(of_scan) and bool((of_window == of_scan).all()) and bool(
                (mine[kind][of_window - lo] == all_of[kind][of_scan]).all())
            peaks_compared += len(of_scan)
            peaks_unlike += 0 if same else 1
    passed = unlike_inside == 0 and peaks_unlike == 0 and peaks_compared > 0
    print(json.dumps({"passed": passed, "windows": len(cut), "half": reduce.HALF, "guard": reduce.GUARD,
                      "difference_reaches_in": reach, "values_compared_in_the_middle": compared,
                      "unlike_in_the_middle": unlike_inside, "peaks_compared_in_the_middle": peaks_compared,
                      "tables_of_peaks_unlike": peaks_unlike}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
