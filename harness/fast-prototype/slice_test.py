"""On whole real slices: the fast search's hits and events, and reduce/inject.py's ladder scored by the fast judge,
each planted line added to a window of each scan on the target aligned to eight channels, searched, and judged with
the slice's own scans off the target.

    python3 slice_test.py <repository> <slice.npz> ...
"""
import json
import math
import os
import sys
import time

import numpy as np

REPO = sys.argv[1]
for folder in ("search", "reduce"):
    sys.path.insert(0, os.path.join(REPO, folder))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fast  # noqa: E402
import fast_judge  # noqa: E402
import inject  # noqa: E402
import steady  # noqa: E402

HALF, GUARD, PLANT_NEAR = 8192, 6400, 100

out = []
for path in sys.argv[2:]:
    t0 = time.time()
    z = np.load(path)
    heads = json.loads(str(z["heads"]))
    scans = [z[f"scan{i}"] for i in range(len(heads))]
    samples = str(z["name"])
    n = scans[0].shape[1]
    found = [fast.search(steady.whiten(np.asarray(x, dtype=np.float32))) for x in scans]
    seconds_search = round(time.time() - t0, 1)
    events, counts = fast_judge.fast_judged(found, heads)
    uncapped = len(fast.peaks(found[[i for i, h in enumerate(heads) if h["on"]][0]][0], fast_judge.STRONG,
                              fast.KEEP_APART, most=100000))
    on = [i for i, h in enumerate(heads) if h["on"]]
    first = on[0]
    plan = inject.plan(samples, heads, n)
    hz = heads[first]["foff"] * 1e6 / heads[first]["tsamp"]
    ladder = []
    for row in plan:
        mine = [tuple(np.copy(a) for a in f) for f in found]
        inside = True
        for i in on:
            centre = int(math.floor(inject.place(row, heads[i], heads[first], 0) + 0.5))
            lo, hi = max(0, centre - HALF), min(n, centre + HALF + 1)
            lo -= lo % 8
            hi -= (hi - lo) % 8
            core = (lo + GUARD if lo > 0 else 0, hi - GUARD if hi < n else n)
            if not core[0] <= centre < core[1]:
                inside = False
                continue
            x = np.array(scans[i][:, lo:hi], dtype=np.float32)
            inject.add(x, lo, heads[i], heads[first], row)
            b, d, lv = fast.search(steady.whiten(x))
            a0, a1 = core[0] - lo, core[1] - lo
            mine[i][0][core[0]:core[1]] = b[a0:a1]
            mine[i][1][core[0]:core[1]] = d[a0:a1]
            mine[i][2][core[0]:core[1]] = lv[a0:a1]
        place = int(math.floor(float(row["channel"]) + 0.5))
        centre = int(math.floor(inject.place(row, heads[first], heads[first], 0) + 0.5))
        lo = max(0, centre - HALF)
        lo -= lo % 8
        c0, c1 = (lo + GUARD if lo > 0 else 0), min(n, centre + HALF + 1) - GUARD
        hits = [c0 + c for c in fast.peaks(mine[first][0][c0:c1], fast_judge.STRONG, fast.KEEP_APART)
                if abs(c0 + c - place) <= PLANT_NEAR]
        fates = [fast_judge.fast_fate(mine, heads, c)[0] for c in hits]
        fate = "faint" if not hits else "event" if "event" in fates else fates[0]
        ladder.append({"drift_hz_s": round(float(row["drift"]) * hz, 3), "strength": float(row["strength"]),
                       "fate": fate, "sum": round(float(mine[first][0][hits[0]]), 1) if hits else None,
                       "whole_window": inside})
    fast_ladder = [p for p in ladder if abs(abs(p["drift_hz_s"]) - 1.5) < 0.01]
    out.append({"slice": os.path.basename(path), "fast_hits_first_scan": counts["hits"], "uncapped": uncapped,
                "counts": counts,
                "events": events, "seconds_fast_search_six_scans": seconds_search,
                "ladder_at_1.5": sorted([(p["strength"], p["fate"], p["sum"]) for p in fast_ladder]),
                "ladder_others_fates": sorted({(abs(p["drift_hz_s"]), p["fate"]) for p in ladder
                                               if abs(abs(p["drift_hz_s"]) - 1.5) >= 0.01}),
                "seconds": round(time.time() - t0, 1)})
    print(json.dumps(out[-1]), flush=True)
