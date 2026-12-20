"""Runs the fast search and the fast judge on the eleven windows of real recordings in checks/real, and on whole
slices kept as slice/fetch.py keeps them, and prints for each: fast hits a scan, the steady search's hits a scan
beside them, the fast judge's fates and events, and what a product's fast tables would cost in bytes.

    python3 real_test.py <repository> [slice.npz ...]
"""
import glob
import hashlib
import json
import os
import sys
import time

import h5py
import numpy as np

REPO = sys.argv[1]
for folder in ("search", "reduce"):
    sys.path.insert(0, os.path.join(REPO, folder))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fast  # noqa: E402
import fast_judge  # noqa: E402
import steady  # noqa: E402

PEAK_FLOOR = 5.0  # the separate peaks every scan keeps, as reduce.py keeps the three's
PEAK_APART, PEAK_MOST = 8, 1000
FAST_PEAK = 4 + 4 + 2 + 1  # channel, value, drift16, level
FAST_HIT = 2 + 4 + 4 + 2 + 1 + 1 + 1  # group, channel, value, drift16, level, kept, could
SPAN = 2 + 1 + 4 + 4  # a cover row or a run row
KEPT = 4 + 2 + 1  # a value kept in a run, with its drift16 and level


def separate(values, floor):
    """reduce.py's `separate`: the separate peaks above a floor, at most PEAK_MOST."""
    from scipy.ndimage import maximum_filter1d
    top = maximum_filter1d(values, 2 * PEAK_APART + 1, mode="constant", cval=-np.inf)
    at = np.flatnonzero((values == top) & (values > np.float32(floor)))
    if len(at) > 1:
        alone = np.ones(len(at), dtype=bool)
        alone[1:] = np.diff(at) > PEAK_APART
        at = at[alone]
    return at[:PEAK_MOST] if len(at) <= PEAK_MOST else at, len(at) > PEAK_MOST


def costs(found, heads):
    """The bytes a product's fast tables would take: every scan's separate peaks, the hits of the first scan on the
    target, and the runs above FAINT inside every window the judge reads for each hit."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    first = on[0]
    peaks_rows = sum(min(PEAK_MOST, len(separate(f[0], PEAK_FLOOR)[0])) for f in found)
    hits = fast.peaks(found[first][0], fast_judge.STRONG, fast.KEEP_APART)
    n = len(found[first][0])
    off = [i for i, h in enumerate(heads) if not h["on"]]
    spans, could = {}, 0
    for c in hits:
        k = int(found[first][2][c])
        d16 = int(found[first][1][c])
        never = False
        for i in off:
            lo, hi = fast_judge.window(heads, first, i, c - c % k, k, d16, n)
            if hi > lo and float(found[i][0][lo:hi].max()) > fast_judge.FAINT:
                never = True
        if never:
            continue  # off_target_too over the whole scans: final, so the product keeps no windows for it
        could += 1
        for i in range(len(heads)):
            if i == first:
                continue
            spans.setdefault(i, []).append(fast_judge.window(heads, first, i, c - c % k, k, int(found[first][1][c]), n))
    cover = runs = kept = 0
    for i, ss in spans.items():
        merged = []
        for lo, hi in sorted(ss):
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], hi)
            elif hi > lo:
                merged.append([lo, hi])
        cover += len(merged)
        for lo, hi in merged:
            above = found[i][0][lo:hi] > np.float32(fast_judge.FAINT)
            edges = np.flatnonzero(np.diff(np.concatenate(([False], above, [False])).astype(np.int8)))
            runs += len(edges) // 2
            kept += int(above.sum())
    return {"peak_rows": peaks_rows, "hits": len(hits), "could_be": could,
            "bytes": peaks_rows * FAST_PEAK + len(hits) * FAST_HIT + (cover + runs) * SPAN + kept * KEPT,
            "bytes_without_peaks": len(hits) * FAST_HIT + (cover + runs) * SPAN + kept * KEPT}


def one(scans, heads, name):
    t0 = time.time()
    found, steady_hits = [], []
    for x in scans:
        z = steady.whiten(np.asarray(x, dtype=np.float32))
        found.append(fast.search(z))
        b, _d = steady.search(z)
        steady_hits.append(len(fast.peaks(b, steady.THRESHOLD, steady.KEEP_APART, most=100000)))
    events, counts = fast_judge.fast_judged(found, heads)
    h = hashlib.sha256()
    for f in found:
        for a in f:
            h.update(np.ascontiguousarray(a).tobytes())
    return {"name": name, "fast_hits_a_scan": [len(fast.peaks(f[0], fast.THRESHOLD, fast.KEEP_APART, most=100000))
                                               for f in found],
            "steady_hits_a_scan": steady_hits, "counts": counts, "events": events, "costs": costs(found, heads),
            "sums_hash": "sha256:" + h.hexdigest(), "seconds": round(time.time() - t0, 1)}


out = []
for path in sorted(glob.glob(os.path.join(REPO, "checks", "real", "*.h5"))):
    with h5py.File(path, "r") as f:
        scans = [f[f"scan{i}"][:] for i in range(6)]
        heads = [{k: (bool(v) if k == "on" else float(v)) for k, v in f[f"scan{i}"].attrs.items()} for i in range(6)]
    out.append(one(scans, heads, os.path.basename(path)))
for path in sys.argv[2:]:
    z = np.load(path)
    heads = json.loads(str(z["heads"]))
    out.append(one([z[f"scan{i}"] for i in range(len(heads))], heads, os.path.basename(path)))
whole = hashlib.sha256("".join(o["sums_hash"] for o in out).encode()).hexdigest()
print(json.dumps({"numpy": np.__version__, "all_sums": "sha256:" + whole, "cases": out}))
