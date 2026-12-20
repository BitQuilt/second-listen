"""Reads recover.json and prints recovery a cell, the strength at half recovery for each drift, and how far the fast
search's drift is from the planted one; writes summary.json.

    python3 summary.py [threshold]
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TH = float(sys.argv[1]) if len(sys.argv) > 1 else 6.4
STEADY_TH = 6.6
r = json.load(open(os.path.join(HERE, "recover.json")))


def half(points):
    """The strength at which recovery crosses a half, by straight lines between the cells about it."""
    points = sorted(points)
    for (s0, f0), (s1, f1) in zip(points, points[1:]):
        if f0 < 0.5 <= f1:
            return round(s0 + (0.5 - f0) * (s1 - s0) / (f1 - f0), 1)
    return None


out = {"threshold": TH, "lines_a_cell": r["lines"], "fast": {}, "steady_at_0.6_and_1": {}, "steady_0.2": {},
       "half_recovery_strength": {}, "drift_error_16ths_per_level": {}, "place_error_fine": {}}
by_drift = {}
for key, rows in r["fast"].items():
    d, s = key.split("/")
    got = sum(1 for x in rows if x["fast"] > TH)
    out["fast"][key] = got
    by_drift.setdefault(d, []).append((float(s), got / len(rows)))
    if "steady" in rows[0]:
        out["steady_at_0.6_and_1"][key] = sum(1 for x in rows if x["steady"] > STEADY_TH)
    for x in rows:
        if x["fast"] > TH:
            err16 = abs(x["fast_drift_ch"] - abs(x["drift_ch"]) * np.sign(x["fast_drift_ch"])) * 16
            sign_ok = np.sign(x["fast_drift_ch"]) == np.sign(x["drift_ch"])
            out["drift_error_16ths_per_level"].setdefault(d, []).append(
                round(err16 / x["fast_level"], 2) if sign_ok else "sign")
            out["place_error_fine"].setdefault(d, []).append(x["fast_at"])
for d, pts in by_drift.items():
    out["half_recovery_strength"][d] = half(pts)
steady_pts = []
for key, rows in r["steady"].items():
    d, s = key.split("/")
    got = sum(1 for x in rows if x["steady"] > STEADY_TH)
    out["steady_0.2"][key] = got
    steady_pts.append((float(s), got / len(rows)))
out["half_recovery_strength"]["steady_0.2"] = half(steady_pts)
for d in list(out["drift_error_16ths_per_level"]):
    v = [e for e in out["drift_error_16ths_per_level"][d] if e != "sign"]
    signs = sum(1 for e in out["drift_error_16ths_per_level"][d] if e == "sign")
    out["drift_error_16ths_per_level"][d] = {"max": max(v) if v else None,
                                             "p95": float(np.quantile(v, 0.95)) if v else None, "wrong_sign": signs}
    p = out["place_error_fine"][d]
    out["place_error_fine"][d] = {"min": min(p), "max": max(p)}
# the ideal sum of a line smeared evenly over |d| channels, for comparison: strength / sqrt(|d| in channels)
hz = r["foff"] * 1e6 / r["tsamp"]
out["ideal_half_strength_at_threshold"] = {d: round(TH * float(np.sqrt(max(1.0, float(d) / abs(hz)))), 1)
                                           for d in by_drift}
json.dump(out, open(os.path.join(HERE, "summary.json"), "w"), indent=1)
print(json.dumps({k: out[k] for k in ("threshold", "fast", "half_recovery_strength", "steady_0.2",
                                      "steady_at_0.6_and_1", "drift_error_16ths_per_level", "place_error_fine",
                                      "ideal_half_strength_at_threshold")}))
