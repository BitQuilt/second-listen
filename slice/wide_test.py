"""Tries the slice step's rule for a burst wider than a line, on the checks' noise with bursts planted in it.

    python3 slice/wide_test.py

Six scans are made from checks/noise.h5, 200,000 channels of it, on the target and off it in turn, and three things
are planted in the scans on the target and in none off it:
    bursts   three bursts, one in each scan on the target, each on for one time sample and some 250 Hz wide, at
             places within the slice step's wide window of one another and otherwise unrelated, as a satellite
             phone's band holds them: before this rule a blinking line found again, and an event;
    alone    a blinking line in the first scan on the target and in no other, with a burst near it in each of the
             later two: before this rule found again in the bursts, and an event;
    line     a blinking line drifting a tenth of a hertz a second the whole cadence through, as the telescope's own
             motion makes a line from the sky drift at these frequencies.
The slice step is to find one event, the line. Asked of each place directly, the rule is to say the first burst is
a burst and the two lines are not. It prints one line of JSON and ends with 0 where all of that holds.

The places and the seeds are slice/still_test.py's, where the noise off the target is quiet for 300 channels either
side; a search pinned in place of one of these may need the places and strengths found again.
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
import still_test  # noqa: E402

BURST_HZ = 250.0  # a burst's full width at half its top
TOP = 12.0  # a burst's top, in units of the noise of one channel in one time sample
BLINK = still_test.BLINK
LINE = {"drift": -0.1, "samples": BLINK}
# Each thing by the scan on the target it is in, first, second and third: a burst as (channels from its place, time
# sample), a line as its strength, summed along its track over its samples in units of the noise, or nothing.
THINGS = {
    "bursts": {"channel": 38841, "bursts": ((0, 9), (170, 3), (-220, 12)), "strength": (None, None, None)},
    "alone": {"channel": 159427, "bursts": (None, (150, 4), (-200, 10)), "strength": (11, None, None)},
    "line": {"channel": 97523, "bursts": (None, None, None), "strength": (11, 11, 11)},
}


def plant_burst(out, noise, c, sample, foff):
    """One burst in one scan: on for one time sample, BURST_HZ wide at half its top, its top TOP times the noise."""
    sigma_f = BURST_HZ / (2 * np.sqrt(2 * np.log(2)))
    local = noise[:, max(0, c - 2000):c + 2000]
    sigma = 1.4826 * float(np.median(np.abs(local - np.median(local))))
    k = np.arange(max(0, c - 400), min(out.shape[1], c + 401))
    out[sample, k] += TOP * sigma * np.exp(-(((k - c) * abs(foff) * 1e6) ** 2) / (2 * sigma_f**2))


def cadence_of(noise_path):
    """The six scans and their headers."""
    x, attrs, _root = plant.load(noise_path)
    foff, tsamp = float(attrs["foff"]), float(attrs["tsamp"])
    scans, heads = [], []
    for i in range(6):
        noise = plant.fresh(x, np.random.default_rng(8100 + i))[:, still_test.FROM:still_test.FROM + still_test.WIDE]
        out = noise.astype(np.float64)
        if still_test.ON[i]:
            for thing in THINGS.values():
                if thing["bursts"][i // 2]:
                    apart, sample = thing["bursts"][i // 2]
                    plant_burst(out, noise, thing["channel"] + apart, sample, foff)
                if thing["strength"][i // 2]:
                    line, seconds = {"channel": thing["channel"], **LINE}, i * still_test.APART_S
                    still_test.plant_line(out, noise, line, thing["strength"][i // 2], seconds, foff, tsamp)
        scans.append(out.astype(np.float32))
        heads.append({"fch1": still_test.TOP_MHZ, "foff": foff, "tsamp": tsamp,
                      "tstart": 61000.5 + i * still_test.APART_S / 86400.0, "on": still_test.ON[i]})
    return scans, heads


def main():
    scans, heads = cadence_of(os.path.join(HERE, "..", "checks", "noise.h5"))
    found = [cadence.searched(x) for x in scans]
    evs, counts = cadence.judged(found, heads)
    h = heads[0]
    at = {name: h["fch1"] + h["foff"] * thing["channel"] for name, thing in THINGS.items()}
    asked = {name: bool(cadence.burst(found[0], "blinking", thing["channel"], thing["channel"] + 1)[0])
             for name, thing in THINGS.items()}
    one = len(evs) == 1 and abs(evs[0]["frequency_mhz"] - at["line"]) < 3e-5 and evs[0]["kind"] == "blinking"
    passed = bool(one and asked == {"bursts": True, "alone": False, "line": False}
                  and counts["wide"] >= 1 and counts["not_again"] >= 1)
    print(json.dumps({"passed": passed, "events": cadence.said(evs), "counts": counts, "is_a_burst": asked,
                      "planted_mhz": {k: round(v, 6) for k, v in at.items()}}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
