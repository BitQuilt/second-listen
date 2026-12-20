"""Plants fast lines in six scans of the checks' noise, in the three on the target and none off it, each carried by
its own drift from scan to scan, and counts how many the fast judge keeps as events; and runs the same with nothing
planted. The scans and their headers are slice/kept_test.py's (200,000 channels, scans 330 s apart).

    python3 cadence_test.py <repository> <strength factor>

A line's strength is its drift's half-recovery strength from summary.json times the factor.
"""
import json
import os
import sys
import time

import numpy as np

REPO = sys.argv[1]
FACTOR = float(sys.argv[2]) if len(sys.argv) > 2 else 1.5
for folder in ("search", "checks", "reduce", "slice"):
    sys.path.insert(0, os.path.join(REPO, folder))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fast  # noqa: E402
import fast_judge  # noqa: E402
import inject  # noqa: E402
import kept_test  # noqa: E402
import plant  # noqa: E402
import steady  # noqa: E402

x, attrs, _root = plant.load(os.path.join(REPO, "checks", "noise.h5"))
half = json.load(open(os.path.join(HERE, "summary.json")))["half_recovery_strength"]
LINES, BETWEEN = 30, 6400
out = {"factor": FACTOR, "lines_a_drift": LINES, "by_drift": {}}
t0 = time.time()
for n, hz_s in enumerate([None, 1.0, 1.5, 2.0, 3.0, 4.0]):
    scans, heads, _at = kept_test.cadence_of(x, attrs, None, 300 + n)
    first = heads[0]
    rows = []
    if hz_s is not None:
        strength = FACTOR * half[str(hz_s)]
        for g in range(LINES):
            sign = 1.0 if g % 2 else -1.0
            r = inject.line(0, 4000 + BETWEEN * g + (g * 0.618) % 1.0, sign, first)
            r["strength"] = strength
            r["drift"] = np.float32(sign * hz_s * first["tsamp"] / (first["foff"] * 1e6))
            rows.append(r)
        for i in (0, 2, 4):
            s = scans[i]
            for r in rows:
                inject.add(s, 0, heads[i], first, r)
    found = []
    for s in scans:
        found.append(fast.search(steady.whiten(s)))
    events, counts = fast_judge.fast_judged(found, heads)
    kept = 0
    for r in rows:
        if any(abs(e["channel"] - float(r["channel"])) < 100 for e in events):
            kept += 1
    key = "nothing" if hz_s is None else str(hz_s)
    out["by_drift"][key] = {"strength": None if hz_s is None else round(FACTOR * half[str(hz_s)], 1),
                            "planted": len(rows), "kept": kept, "events": len(events), "counts": counts}
out["seconds"] = round(time.time() - t0, 1)
print(json.dumps(out))
