"""The fast search's highest sum in each of many fresh arrangements of the checks' noise, with nothing planted, and
how many separate peaks stand above each trial threshold in all of them.

    python3 noise_more.py <repository> <arrangements>
"""
import json
import os
import sys

import numpy as np

REPO = sys.argv[1]
for folder in ("search", "checks"):
    sys.path.insert(0, os.path.join(REPO, folder))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fast  # noqa: E402
import plant  # noqa: E402
import steady  # noqa: E402

x, _attrs, _root = plant.load(os.path.join(REPO, "checks", "noise.h5"))
tops, over = [], {th: 0 for th in (5.6, 5.8, 6.0, 6.2, 6.4)}
for s in range(int(sys.argv[2])):
    b = fast.search(steady.whiten(plant.fresh(x, np.random.default_rng(2000 + s))))[0]
    tops.append(float(b[np.isfinite(b)].max()))
    for th in over:
        over[th] += len(fast.peaks(b, th, fast.KEEP_APART, most=100000))
t = np.array(tops)
print(json.dumps({"scans": len(t), "max": round(float(t.max()), 2), "median_top": round(float(np.median(t)), 2),
                  "tops_sorted_last5": [round(v, 2) for v in sorted(tops)[-5:]],
                  "peaks_over": {str(k): v for k, v in over.items()}}))
