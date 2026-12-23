"""Tries the closer look at a fast event, on the checks' noise with a line and with bursts planted in it.

    python3 look/fast_look_test.py

Six scans are made from checks/noise.h5, 120,000 channels of it, on the target and off it in turn, with two things in
the scans on the target alone:
    line    a narrow line drifting 2 Hz/s the whole cadence through, in every time sample;
    bursts  in one time sample of each scan, a burst 128 channels wide, each beside where a line drifting 2 Hz/s would
            be: what slice 103 of hip17147-a holds, where satellite phones transmit.
The fast judge is to take the line for an event, and only it. The bursts are handed to the look as an event of the
line's drift, since whether a judge takes them for one is chance: in a crowded band it does now and then, as it did in
slice 103. The look is to tell them apart: the line's strongest sample holds under a fifth of its power in every scan,
and a burst's over half, many times wider than a line is. It
prints one line of JSON and ends with 0 where all of that holds.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for folder in (".", "../slice", "../checks"):
    sys.path.insert(0, os.path.join(HERE, folder))
import fast_look  # noqa: E402
import plant  # noqa: E402
import still_test  # noqa: E402

WIDE = 120000
DRIFT = 2.0  # Hz/s
LINE, BURSTS = 80000, 40000  # the channels they start at
STRENGTH = 60.0  # the line's, in units of the noise, before its drift smears it
SAMPLES = {0: 4, 2: 13, 4: 9}  # the time sample of each scan on the target its burst is in
WIDTH = 128  # a burst's, in channels
BURST = 113.0  # its height over them, in units of the noise: 40 over the sixteen a track reads, as slice 103's have


def cadence():
    x, attrs, _root = plant.load(os.path.join(HERE, "..", "checks", "noise.h5"))
    foff, tsamp = float(attrs["foff"]), float(attrs["tsamp"])
    drift = DRIFT * tsamp / (foff * 1e6)
    xs, heads = [], []
    for i in range(6):
        noise = plant.fresh(x, np.random.default_rng(9100 + i))[:, :WIDE].astype(np.float64)
        sd = noise.std(axis=1)
        out, steps, on = noise.copy(), i * still_test.APART_S / tsamp, i % 2 == 0
        if on:
            for t in range(noise.shape[0]):
                a, b = sorted(LINE + drift * (steps + t + e) for e in (0, 1))
                k = np.arange(int(np.floor(a + 0.5)), int(np.floor(b + 0.5)) + 1)
                share = np.clip((np.minimum(b, k + 0.5) - np.maximum(a, k - 0.5)) / (b - a), 0, 1)
                out[t, k] += STRENGTH / np.sqrt(noise.shape[0]) * sd[t] * share
            t = SAMPLES[i]
            lo = int(BURSTS + drift * (steps + t + 0.5)) - WIDTH // 2
            out[t, lo:lo + WIDTH] += BURST / np.sqrt(WIDTH) * sd[t]
        xs.append(out.astype(np.float32))
        heads.append({"fch1": float(attrs["fch1"]), "foff": foff, "tsamp": tsamp, "on": on,
                      "tstart": 57000.0 + i * still_test.APART_S / 86400.0})
    return xs, heads


def main():
    xs, heads = cadence()
    events = fast_look.events_of(xs, heads)
    if len(events) != 1 or abs(events[0]["channel"] - LINE) > 100:
        print(json.dumps({"events": events, "passed": False}))
        return 1
    said, passed = {}, True
    for name, event in (("line", events[0]), ("bursts", {**events[0], "channel": BURSTS, "level": 8})):
        got = fast_look.looked(xs, heads, event)
        most, width = [s["most"] for s in got["samples"]], [s["burst_hz"] for s in got["samples"]]
        said[name] = {"most": most, "burst_hz": width, "drift_hz_s": got["event"]["drift_hz_s"],
                      "off": [s["strongest"] for s in got["scans"] if not s["on"]]}
        passed = passed and len(most) == 3 and (max(most) < 0.2 if name == "line" else
                                                min(most) > 0.5 and min(width) >= 4 * max(said["line"]["burst_hz"]))
    print(json.dumps({**said, "passed": passed}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
