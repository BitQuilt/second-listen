"""Plants lines with reduce/inject.py's add() in fresh arrangements of the checks' noise, one scan of twenty lines a
cell, and records the fast search's and the steady search's best sum at each line, with the drift the fast search
gives there. Writes recover.json; summary.py reads it.

    python3 recover_test.py <repository> [lines a cell]
"""
import json
import os
import sys
import time

import numpy as np

REPO = sys.argv[1]
LINES = int(sys.argv[2]) if len(sys.argv) > 2 else 20
for folder in ("search", "checks", "reduce"):
    sys.path.insert(0, os.path.join(REPO, folder))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fast  # noqa: E402
import inject  # noqa: E402
import plant  # noqa: E402
import steady  # noqa: E402

x, attrs, _root = plant.load(os.path.join(REPO, "checks", "noise.h5"))
head = {"fch1": float(attrs["fch1"]), "foff": float(attrs["foff"]), "tsamp": float(attrs["tsamp"]),
        "tstart": float(attrs["tstart"]), "on": True}
N = x.shape[1]
NEAR = 60  # channels about a line's place at the scan's start that its sum is read in

FAST_CELLS = [(d, s) for d in (0.6, 1.0, 1.5, 2.0, 3.0, 4.0) for s in (8, 11, 14, 18, 22, 27, 33, 40, 50, 60, 75)]
STEADY_CELLS = [(0.2, s) for s in (4, 5, 6, 7, 8, 9, 10, 12)]


def cell(seed, hz_s, strength, want_fast, want_steady):
    rng = np.random.default_rng(seed)
    s = plant.fresh(x, rng)
    rows = []
    for g in range(LINES):
        c = 60000 + g * (N - 120000) // LINES + ((g * 0.618) % 1.0)
        sign = 1.0 if g % 2 else -1.0
        r = inject.line(0, c, sign, head)
        r["strength"] = strength
        r["drift"] = np.float32(sign * hz_s * head["tsamp"] / (head["foff"] * 1e6))
        lo = int(c) - 30000
        w = s[:, lo:lo + 60000].copy()
        inject.add(w, lo, head, head, r)
        s[:, lo:lo + 60000] = w
        rows.append(r)
    z = steady.whiten(s)
    out = []
    fb = fd = sb = None
    if want_fast:
        fb, fd, flv = fast.search(z)
    if want_steady:
        sb, sd = steady.search(z)
    for r in rows:
        p = int(np.floor(float(r["channel"]) + 0.5))
        a, b = p - NEAR, p + NEAR + 1
        row = {"channel": float(r["channel"]), "drift_ch": float(r["drift"])}
        if want_fast:
            k = a + int(np.argmax(fb[a:b]))
            row.update(fast=float(fb[k]), fast_drift_ch=int(fd[k]) / 16.0, fast_level=int(flv[k]), fast_at=k - p)
        if want_steady:
            k = a + int(np.argmax(sb[a:b]))
            row.update(steady=float(sb[k]), steady_drift_ch=float(sd[k]))
        out.append(row)
    return out


t0 = time.time()
result = {"lines": LINES, "tsamp": head["tsamp"], "foff": head["foff"], "fast": {}, "steady": {}}
for n, (d, s) in enumerate(FAST_CELLS):
    result["fast"][f"{d}/{s}"] = cell(5000 + n, d, s, True, d <= 1.0)
for n, (d, s) in enumerate(STEADY_CELLS):
    result["steady"][f"{d}/{s}"] = cell(6000 + n, d, s, True, True)
result["seconds"] = round(time.time() - t0, 1)
json.dump(result, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "recover.json"), "w"))
print(json.dumps({"seconds": result["seconds"], "cells": len(FAST_CELLS) + len(STEADY_CELLS)}))
