"""Tries the slice step's rule for a line that has not moved, on the checks' noise with lines planted in it.

    python3 slice/still_test.py

Six scans are made from checks/noise.h5, 200,000 channels of it, on the target and off it in turn, and three lines
are planted in the three on the target and in none off it:
    kept     a blinking line that keeps its frequency from scan to scan, as a transmitter on the ground or a
             geostationary satellite does: found by the blinking search in every scan on the target, and before this
             rule an event;
    moving   a blinking line drifting a tenth of a hertz a second the whole cadence through, as the telescope's own
             motion makes a line from the sky drift at these frequencies;
    fading   a steady line that keeps its frequency and fades from scan to scan, too faint by the last for a search
             to hold it there, as the first whole cadence's event in the weather satellites' band was.
The slice step is to find one event, the moving line. Asked of each line directly, the rule is to say the kept line
and the fading one have not moved, each by one of its two ways, and the moving one has. It prints one line of JSON
and ends with 0 where all of that holds.

The lines are planted where the noise off the target is quiet for 300 channels either side, since the slice step sets
a curved or blinking hit aside where any search holds something there off the target, and their strengths are ones
only the blinking search takes as hits. The seeds are fixed, so the same scans are made on any machine; a search
pinned in place of one of these may need the places and strengths found again.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import cadence  # noqa: E402
import plant  # noqa: E402

FROM, WIDE = 300000, 200000  # the channels of the noise recording the scans are cut from
TOP_MHZ = 1500.0
APART_S = 330.0  # seconds from the start of one scan to the start of the next
ON = (True, False, True, False, True, False)
BLINK = (5, 6, 7)  # the time samples a blinking line is on, in each scan
# Each line: the channel it starts at, its drift in Hz/s, the time samples it is on, and its strength in each scan on
# the target, summed along its track over those samples in units of the noise.
LINES = {
    "kept": {"channel": 38841, "drift": 0.0, "samples": BLINK, "strength": (10.5, 10.5, 10.5)},
    "moving": {"channel": 97523, "drift": -0.1, "samples": BLINK, "strength": (11, 11, 11)},
    "fading": {"channel": 159427, "drift": 0.0, "samples": tuple(range(16)), "strength": (12, 6.5, 5)},
}


def plant_line(out, noise, line, strength, seconds, foff, tsamp):
    """One line planted in one scan, on for its samples: its track is its first frequency and its drift times the
    seconds since the cadence began."""
    df = abs(foff) * 1e6
    sigma_f = plant.WIDTH_HZ / (2 * np.sqrt(2 * np.log(2)))
    c = line["channel"]
    local = noise[:, max(0, c - 2000):c + 2000]
    sigma = 1.4826 * float(np.median(np.abs(local - np.median(local))))
    level = strength * sigma / np.sqrt(len(line["samples"]))
    for n in line["samples"]:
        a = line["drift"] * (seconds + n * tsamp)
        b = line["drift"] * (seconds + (n + 1) * tsamp)
        for s in range(plant.SUB):
            p = c + (a + (b - a) * s / plant.SUB) / (foff * 1e6)
            k = np.arange(int(np.floor(p)) - 8, int(np.floor(p)) + 10)
            k = k[(k >= 0) & (k < out.shape[1])]
            out[n, k] += level / plant.SUB * np.exp(-(((k - p) * df) ** 2) / (2 * sigma_f**2))


def cadence_of(noise_path):
    """The six scans and their headers."""
    x, attrs, _root = plant.load(noise_path)
    foff, tsamp = float(attrs["foff"]), float(attrs["tsamp"])
    scans, heads = [], []
    for i in range(6):
        noise = plant.fresh(x, np.random.default_rng(8100 + i))[:, FROM:FROM + WIDE]
        out = noise.astype(np.float64)
        if ON[i]:
            for line in LINES.values():
                plant_line(out, noise, line, line["strength"][i // 2], i * APART_S, foff, tsamp)
        scans.append(out.astype(np.float32))
        heads.append({"fch1": TOP_MHZ, "foff": foff, "tsamp": tsamp, "tstart": 61000.5 + i * APART_S / 86400.0,
                      "on": ON[i]})
    return scans, heads


def main():
    scans, heads = cadence_of(os.path.join(HERE, "..", "checks", "noise.h5"))
    evs, counts = cadence.events(scans, heads)
    found = [cadence.searched(x) for x in scans]
    on = [i for i, h in enumerate(heads) if h["on"]]
    h = heads[0]
    at = {name: h["fch1"] + h["foff"] * line["channel"] for name, line in LINES.items()}
    asked = {
        "kept": cadence.stays(found, heads, on, LINES["kept"]["channel"], "blinking"),
        "moving": cadence.stays(found, heads, on, LINES["moving"]["channel"], "blinking"),
        "fading": cadence.stays(found, heads, on, LINES["fading"]["channel"], "curved"),
    }
    one = len(evs) == 1 and abs(evs[0]["frequency_mhz"] - at["moving"]) < 3e-5 and evs[0]["kind"] == "blinking"
    passed = bool(one and asked == {"kept": True, "moving": False, "fading": True} and counts["still"] >= 2)
    print(json.dumps({"passed": passed, "events": cadence.said(evs), "counts": counts, "has_not_moved": asked,
                      "planted_mhz": {k: round(v, 6) for k, v in at.items()}}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
