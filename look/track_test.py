"""Tries the closer look's track, on the checks' noise with lines planted in it.

    python3 look/track_test.py

Six scans are made from checks/noise.h5, 200,000 channels of it, on the target and off it in turn, and two lines are
planted, each drifting a little over a tenth of a hertz a second the whole cadence through:
    star     in the three scans on the target and in none off it, as a signal from the target's direction is;
    ground   in the three scans on the target, and in the three off it at a third of that strength, under what any
             search counts as seen there: a transmitter the telescope picks up more faintly when it points away, as
             the one event left of the first whole cadence was.
The slice step is to take both for events, since it looks everywhere within reach and a line so faint is under what
counts there. The track is to follow each through the three scans on the target as one line moving smoothly, to
find nothing above its noise where it puts the star's line in the scans off the target, and to find the ground's
line there in at least two of the three. It prints one line of JSON and ends with 0 where all of that holds.

The places and the seeds are slice/still_test.py's; a search pinned in place of one of these changes nothing here,
since the track is the look's own sum and no search's.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "slice"))
sys.path.insert(0, os.path.join(HERE, "..", "search"))
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import cadence  # noqa: E402
import look  # noqa: E402
import plant  # noqa: E402
import steady  # noqa: E402
import still_test  # noqa: E402

DRIFT = 0.12  # Hz/s
# Each line: the channel it starts at, and its strength on the target and off it, summed along its track down a scan
# in units of the noise.
LINES = {
    "star": {"channel": 38841, "on": 14.0, "off": None},
    "ground": {"channel": 97523, "on": 14.0, "off": 4.7},
}
FOLLOWED = 10.0  # a height that says a scan on the target holds the line along the track
SMOOTH = 0.2  # channels a time sample: the three scans' own drifts within this of the track's


def cadence_of(noise_path):
    """The six scans and their headers."""
    x, attrs, _root = plant.load(noise_path)
    foff, tsamp = float(attrs["foff"]), float(attrs["tsamp"])
    scans, heads = [], []
    for i in range(6):
        noise = plant.fresh(x, np.random.default_rng(8200 + i))[:, still_test.FROM:still_test.FROM + still_test.WIDE]
        out = noise.astype(np.float64)
        for thing in LINES.values():
            strength = thing["on"] if still_test.ON[i] else thing["off"]
            if strength:
                line = {"channel": thing["channel"], "drift": DRIFT, "samples": tuple(range(noise.shape[0]))}
                still_test.plant_line(out, noise, line, strength, i * still_test.APART_S, foff, tsamp)
        scans.append(out.astype(np.float32))
        heads.append({"fch1": still_test.TOP_MHZ, "foff": foff, "tsamp": tsamp,
                      "tstart": 61000.5 + i * still_test.APART_S / 86400.0, "on": still_test.ON[i]})
    return scans, heads


def main():
    scans, heads = cadence_of(os.path.join(HERE, "..", "checks", "noise.h5"))
    evs, _counts = cadence.events(scans, heads)
    at = sorted(heads[0]["fch1"] + heads[0]["foff"] * thing["channel"] for thing in LINES.values())
    both = len(evs) == len(at) and all(abs(e["frequency_mhz"] - f) < 3e-5 for e, f in zip(evs, at))
    zs = [steady.whiten(x) for x in scans]  # as the look whitens them
    on = [i for i, h in enumerate(heads) if h["on"]]
    d = DRIFT * heads[0]["tsamp"] / (heads[0]["foff"] * 1e6)
    said, held = {}, {}
    for name, thing in LINES.items():
        t, _lines = look.track(zs, heads, on, thing["channel"], d, "steady")
        said[name] = t
        seen = [o["height"] is not None and o["height"] > o["noise"] for o in t["off"]]
        held[name] = {"followed": all(o["height"] > FOLLOWED for o in t["on"]), "smooth": t["fits"] < SMOOTH,
                      "seen_off": int(sum(seen))}
    passed = bool(both and all(h["followed"] and h["smooth"] for h in held.values())
                  and held["star"]["seen_off"] == 0 and held["ground"]["seen_off"] >= 2)
    print(json.dumps({"passed": passed, "events": cadence.said(evs), "held": held, "track": said}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
