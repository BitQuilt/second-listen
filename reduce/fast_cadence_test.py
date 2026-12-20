"""Holds the fast search and its judge, end to end, to lines drifting faster than the three searches reach.

    python3 reduce/fast_cadence_test.py

Six scans of the checks' noise as slice/kept_test.py makes them (200,000 channels, 330 s apart), thirty lines in the
three scans on the target and none off it, each carried by its own drift from scan to scan, at 1.5 times its drift's
half-recovery strength in the noise (HALF_RECOVERY, measured with the prototype of reduce/fast.py on 19 December 2026:
half of such lines came back at that strength in one scan). One cadence for each drift of 1.0, 1.5, 2.0, 3.0 and 4.0
Hz/s, their signs alternating, and one with nothing planted. Each is reduced by reduce/fast_reduce.py, packed, and
judged from the bytes by judge/fast_judge.py.

What it holds: at least KEPT of the 30 lines of each drift come back as fast events, within 100 channels of where
they were planted; with nothing planted there is no fast event; and nothing is left unjudged.

It prints one line of JSON and ends with 0 where all of that held.
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
for folder in ("slice", "checks", "judge", "search", "reduce"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import fast_judge  # noqa: E402
import fast_reduce  # noqa: E402
import inject  # noqa: E402
import kept_test  # noqa: E402
import packed  # noqa: E402
import plant  # noqa: E402

HALF_RECOVERY = {1.0: 18.0, 1.5: 23.7, 2.0: 26.4, 3.0: 34.4, 4.0: 38.6}  # strength, by drift in Hz/s
FACTOR = 1.5
LINES, BETWEEN, FROM = 30, 6400, 4000
KEPT = 28  # of each 30
DRIFTS = (None, 1.0, 1.5, 2.0, 3.0, 4.0)
PRODUCT = "sha256:" + "0" * 64  # the name of a product of the three, which these cases have none of


def cadence_of(x, attrs, hz_s, seed):
    """Six scans of the noise with LINES lines at hz_s in the scans on the target, or nothing where hz_s is None:
    (scans, heads, rows)."""
    scans, heads, _at = kept_test.cadence_of(x, attrs, None, seed)
    first, rows = heads[0], []
    if hz_s is not None:
        for g in range(LINES):
            sign = 1.0 if g % 2 else -1.0
            row = inject.line(0, FROM + BETWEEN * g + (g * 0.618) % 1.0, sign, first)
            row["strength"] = FACTOR * HALF_RECOVERY[hz_s]
            row["drift"] = np.float32(sign * hz_s * first["tsamp"] / (first["foff"] * 1e6))
            rows.append(row)
        for i, h in enumerate(heads):
            if h["on"]:
                for row in rows:
                    inject.add(scans[i], 0, h, first, row)
    return scans, heads, rows


def cadences():
    """Each case: its name, scans, heads and planted rows."""
    x, attrs, _root = plant.load(os.path.join(ROOT, "checks", "noise.h5"))
    for n, hz_s in enumerate(DRIFTS):
        scans, heads, rows = cadence_of(x, attrs, hz_s, 300 + n)
        yield ("nothing" if hz_s is None else str(hz_s)), scans, heads, rows


def main():
    t0, failed, out = time.time(), [], {}
    for name, scans, heads, rows in cadences():
        data = packed.pack(*fast_reduce.fast_reduce(scans, heads, {}, PRODUCT))
        answer = fast_judge.fast_judge(*packed.unpack(data), size=len(data))
        back = sum(1 for r in rows if any(abs(e["channel"] - float(r["channel"])) < 100 for e in answer["events"]))
        out[name] = {"planted": len(rows), "kept": back, "events": len(answer["events"]), "counts": answer["counts"],
                     "bytes": len(data)}
        if rows and back < KEPT:
            failed.append(f"{name} Hz/s: {back} of {len(rows)} came back as fast events, under {KEPT}")
        if not rows and answer["events"]:
            failed.append(f"nothing planted, and {len(answer['events'])} fast events")
        if answer["counts"]["unjudged"]:
            failed.append(f"{name}: {answer['counts']['unjudged']} hits unjudged")
    print(json.dumps({"passed": not failed, "failed": failed, "by_drift": out, "factor": FACTOR,
                      "seconds": round(time.time() - t0, 1)}))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
