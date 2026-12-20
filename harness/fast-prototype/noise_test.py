"""Measures the fast search on the checks' noise with nothing planted: seconds a scan, the height of its best sums,
and how many separate peaks stand above each trial threshold, in noise.h5 and in four fresh arrangements of it.

    python3 noise_test.py <repository>
"""
import json
import os
import sys
import time

import numpy as np

REPO = sys.argv[1]
sys.path.insert(0, os.path.join(REPO, "search"))
sys.path.insert(0, os.path.join(REPO, "checks"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fast  # noqa: E402
import plant  # noqa: E402
import steady  # noqa: E402

x, attrs, _root = plant.load(os.path.join(REPO, "checks", "noise.h5"))
scans = [x] + [plant.fresh(x, np.random.default_rng(1000 + s)) for s in range(4)]
out = {"scans": len(scans), "per_scan": []}
tops = []
for s in scans:
    z = steady.whiten(s)
    t0 = time.time()
    b, d, lv = fast.search(z)
    sec = time.time() - t0
    t1 = time.time()
    sb, sd = steady.search(z)
    ssec = time.time() - t1
    fin = b[np.isfinite(b)]
    row = {"seconds_fast": round(sec, 2), "seconds_steady": round(ssec, 2),
           "level_sd": {}, "max": round(float(fin.max()), 2)}
    for k, zk in fast.scrunched(z).items():
        row["level_sd"][k] = round(float(zk.std() / np.sqrt(k)), 4)
    for th in (5.8, 6.0, 6.2, 6.4, 6.6, 6.8, 7.0, 7.2):
        row[f"peaks_over_{th}"] = len(fast.peaks(b, th, fast.KEEP_APART, most=100000))
    row["steady_peaks_over_6.6"] = len(fast.peaks(sb, 6.6, 200, most=100000))
    # the share of fine channels whose fast sum stands above a floor, which sets the bytes kept around a hit
    for fl in (4.5, 4.8, 5.0):
        row[f"share_over_{fl}"] = round(float((b > fl).mean()), 5)
    # the top of each window of 1,000 fine channels, for the height noise reaches off the target
    n = len(b) // 1000
    w = b[:n * 1000].reshape(n, 1000).max(axis=1)
    tops += list(w[np.isfinite(w)])
    out["per_scan"].append(row)
tops = np.array(tops)
out["window_1000_top_median"] = round(float(np.median(tops)), 2)
out["window_1000_top_99"] = round(float(np.quantile(tops, 0.99)), 2)
out["window_1000_top_999"] = round(float(np.quantile(tops, 0.999)), 2)
print(json.dumps(out))
