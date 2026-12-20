"""Measures the margin an audit fetches either side of a window: three blocks are enough, and two are too few.

    python3 audit/margin_test.py

An audit (audit/audit.py) makes a scan's sums from a stamp, a window of 2,048 channels and MARGIN channels either
side, and holds the peaks in the window to the product's, which were made from the whole scan. Near its edges a
stamp's sums are not the whole scan's, since the whitening looks some thousands of channels either side. This takes
the first CHANNELS channels of the checks' noise as a whole scan, with six lines added so that something stands
above the noise, searches it, and then for each window tried cuts the stamp an audit would fetch with a margin of
one, two and three blocks and searches that.

It prints one line of JSON. For each margin: in how many windows a peak differed from the whole scan's, in channel,
value or drift, in any bit; and how many channels in from the stamp's edge the last difference stands in any sum
the peaks are taken from. It ends with 0 where, at the audit's own MARGIN, no window's peaks differ and no sum
differs within 16 channels of a window, the neighbours that decide a peak. With two blocks the sums differ inside
the window itself, further in than 4,096 channels, though in this noise no peak happened to stand where they did.

It needs nothing but the repository. What it cannot show is in audit/audit.py's last paragraph: on a whole slice
the running means carry their rounding along a million channels, and this scan is short.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import audit as audits  # noqa: E402
import plant  # noqa: E402
from audit import reduce  # noqa: E402

CHANNELS = 32 * audits.WINDOW  # the scan this measures on
WINDOWS = (0, 1, 3, 4, 9, 15, 16, 22, 28, 30, 31)  # at the scan's ends, beside them, and in its middle
LINES = ((7000, 9.0, 0.0), (18431, 12.0, 0.4), (18432, 8.0, -0.2), (32770, 30.0, 1.1), (45055, 7.0, 0.05),
         (59000, 15.0, -2.0))  # channel, height in units of the noise, channels a time sample; two at a block's edge


def scan():
    """The noise's first channels with a few lines added: plain arithmetic, the same wherever it runs."""
    x, _attrs, _root = plant.load(os.path.join(HERE, "..", "checks", "noise.h5"))
    x = np.array(x[:, :CHANNELS], dtype=np.float32)
    level = np.float32(np.sqrt(np.mean((x - x.mean(dtype=np.float64)) ** 2, dtype=np.float64)))
    for channel, height, drift in LINES:
        for t in range(x.shape[0]):
            x[t, int(channel + drift * t)] += np.float32(height) * level / np.float32(4.0)
    return x


def main():
    x = scan()
    n = x.shape[1]
    whole = reduce.searched(x)
    said = {}
    for blocks in (1, 2, 3):
        margin, unlike, reach, rows = blocks * audits.WINDOW, 0, 0, 0
        for w in WINDOWS:
            lo, hi = w * audits.WINDOW, (w + 1) * audits.WINDOW
            at, end = max(0, lo - margin), min(n, hi + margin)
            found = reduce.searched(np.array(x[:, at:end], dtype=np.float32))
            differs = False
            for kind in reduce.KINDS:
                floor = reduce.PEAK_FLOOR[kind]
                mine = audits.peaks_in(reduce.best_of(found, kind), found["steady"][1], at, lo, hi, floor)
                theirs = audits.peaks_in(reduce.best_of(whole, kind), whole["steady"][1], 0, lo, hi, floor)
                rows += len(theirs)
                differs = differs or audits.unlike(kind, theirs, mine, floor, False) is not None
                for a, b in ((reduce.best_of(found, kind), reduce.best_of(whole, kind)),
                             (found["steady"][1], whole["steady"][1])):
                    d = np.flatnonzero(a != b[at:end])
                    if len(d):
                        depth = np.minimum(d if at > 0 else n, (end - at - 1 - d) if end < n else n)
                        reach = max(reach, int(depth.max()) + 1)
            unlike += differs
        said[str(margin)] = {"windows_with_a_peak_unlike": unlike, "of": len(WINDOWS), "peaks_compared": rows,
                             "difference_reaches_in": reach}
    mine = said[str(audits.MARGIN)]
    passed = mine["windows_with_a_peak_unlike"] == 0 and mine["difference_reaches_in"] <= audits.MARGIN - audits.JUDGES
    print(json.dumps({"passed": passed, "margin": audits.MARGIN, "channels": n, "by_margin": said,
                      "decided_within": audits.WHITENS + audits.SEARCHES + audits.JUDGES}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
