"""A closer look at one fast event of a slice: a narrow line drifting faster than look/look.py's three searches reach.

    python3 look/fast_look.py <cadence> <slice number> <event number>

The event's number counts from 1 in the order the slice's answer lists its fast events, lowest frequency first. The
slice is read again, the same 300 MB, and the fast search and the fast judge are run on it as the reading runs them.
It prints one line of JSON:

    event    the event as the fast judge gives it: its frequency at the first moment of the first scan on the target,
             its drift, the level that found it, and its strength in each scan on the target, in units of the noise
    scans    for each of the six scans in order: whether it is on the target, `strongest`, the highest fast sum within
             the judge's reach of where the drift carries the event, and the drift of that sum; and `others`, the
             share of a hundred windows as wide beside it that hold a sum as high as the judge asks for there, 6.4 on
             the target and 4.8 off it. Where `others` is high a crowded band gives such sums by chance
    samples  for each scan on the target, `heights`: the power along that sum's track in each time sample of the scan,
             in units of the noise, over the channels the track crosses in it. `most` is the strongest sample's share
             of what stands above zero. A steady line is in every sample, and its strongest holds about a tenth. A
             burst that lasts a moment is in one, and its share is near 1: the fast search sums along a track and
             does not ask that every sample hold a part, so one strong burst in each scan on the target can pass for
             a drifting line, as three did in slice 103 of hip17147-a. `burst_hz` is the width of that strongest
             sample's power: of the box it stands highest in, among boxes of 1, 2, 4 and so on to 1,024 channels
             about the track. A line drifting at 4 Hz/s is about 72 Hz wide in one sample
    bands    the bands from look/bands.json the frequency is in

It names no cause. look/fast_look_test.py holds it to a planted line and to planted bursts.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for folder in ("slice", "search", "reduce", "judge"):
    sys.path.insert(0, os.path.join(HERE, "..", folder))
import fast  # noqa: E402
import fast_judge  # noqa: E402
import fast_reduce  # noqa: E402
import fetch  # noqa: E402
import steady  # noqa: E402

BOXES = [2 ** k for k in range(11)]
AROUND = 50  # windows either side of an event's own


def events_of(xs, heads):
    """The slice's fast events as its answer lists them, with no line planted: the planted lines move none."""
    return fast_judge.fast_judge(*fast_reduce.fast_reduce(xs, fast_reduce.heads_of(heads), {}, "sha256:" + "0" * 64))[
        "events"]


def along(z, middle, drift, level):
    """A track's power in each time sample, in units of the noise, and the width in channels of the strongest."""
    heights, centres = [], []
    box = int(round(abs(drift))) + level
    for t in range(z.shape[0]):
        centre = middle + drift * (t + 0.5)
        lo = int(round(centre - box / 2.0))
        cut = z[t, max(0, lo):max(0, lo + box)]
        heights.append(float(cut.sum() / np.sqrt(box)) if len(cut) else 0.0)
        centres.append(int(round(centre)))
    t = int(np.argmax(heights))
    top, width = -np.inf, None
    for w in BOXES:
        for lo in {centres[t] - w // 2, centres[t] - box // 2, centres[t] + box // 2 - w}:
            if 0 <= lo and lo + w <= z.shape[1]:
                height = float(z[t, lo:lo + w].sum() / np.sqrt(w))
                if height > top:
                    top, width = height, w
    return heights, width


def looked(xs, heads, event):
    """What can be measured of a fast event in the slice's six scans."""
    first = next(i for i, h in enumerate(heads) if h["on"])
    head, n, level = heads[first], xs[first].shape[1], event["level"]
    hz = head["foff"] * 1e6  # a channel
    start = event["channel"] - event["channel"] % level
    d16 = int(round(event["drift_hz_s"] * head["tsamp"] / hz * 16))
    scans, samples = [], []
    for i, (x, h) in enumerate(zip(xs, heads)):
        z = steady.whiten(np.asarray(x, dtype=np.float32))
        best, drift16, levels = fast.search(z)
        lo, hi = (start, start + level) if i == first else fast_judge.window(heads, first, i, start, level, d16, n)
        if hi <= lo:
            scans.append({"on": h["on"], "strongest": None, "drift_hz_s": None, "others": None})
            continue
        least = fast_judge.STRONG if h["on"] else fast_judge.FAINT
        wide = hi - lo if i != first else 2 * fast_judge.NEAR + 1
        others = [float(best[a:a + wide].max()) > least for k in range(-AROUND, AROUND + 1) if k
                  for a in [lo + k * wide] if 0 <= a and a + wide <= n]
        c = lo + int(np.argmax(best[lo:hi]))
        k = int(levels[c]) or level
        drift = int(drift16[c]) / 16.0
        scans.append({"on": h["on"], "strongest": round(float(best[c]), 1),
                      "drift_hz_s": round(drift * hz / h["tsamp"], 2),
                      "others": round(float(np.mean(others)), 2) if others else None})
        if h["on"]:
            heights, width = along(z, c - c % k + (k - 1) / 2.0, drift, k)
            above = sum(v for v in heights if v > 0)
            samples.append({"scan": i + 1, "heights": [round(v, 1) for v in heights],
                            "most": round(max(heights) / above, 2) if above else None,
                            "burst_hz": round(width * abs(hz), 1) if width else None})
    return {"event": {k: v for k, v in event.items() if k != "channel"}, "scans": scans, "samples": samples}


def bands_at(mhz):
    with open(os.path.join(HERE, "bands.json")) as f:
        listed = json.load(f)["bands"]
    return [{"name": b["name"], "kind": b["kind"]} for b in listed if b["low_mhz"] <= mhz <= b["high_mhz"]]


def main(argv):
    if len(argv) != 3 or not argv[1].isdigit() or not argv[2].isdigit():
        raise SystemExit(__doc__)
    name, number, which = argv[0], int(argv[1]), int(argv[2])
    xs, heads, samples, _cost = fetch.fetch(name, number)
    found = events_of(xs, heads)
    if not 1 <= which <= len(found):
        print(json.dumps({"error": f"slice {number} of {name} has {len(found)} fast events, so there is no fast "
                                   f"event {which}"}))
        return 1
    event = found[which - 1]
    print(json.dumps({"cadence": name, "slice": number, "number": which, "samples_hash": samples,
                      **looked(xs, heads, event), "bands": bands_at(event["frequency_mhz"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
