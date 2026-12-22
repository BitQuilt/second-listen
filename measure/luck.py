"""How much of the search check's score is luck: changes to the pinned searches that improve nothing, scored as the
check scores a candidate (checks/run_check.py), over many seeds.

    python3 measure/luck.py <steady|curved|blinking> <first seed> <how many>

Each change is one number of the pinned search moved a little either way. The gain of each over the pinned search is
printed for each seed, then its mean and its scatter from seed to seed, and the largest gain of all. A change with a
mean above nought is a small improvement, and its scatter is what luck adds to it.
"""
import json
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import child  # noqa: E402
import quiet  # noqa: E402

CHANGES = {
    "steady": [("WINDOW = 2001", "WINDOW = 1601"), ("WINDOW = 2001", "WINDOW = 2601"), ("STEP = 0.07", "STEP = 0.09"),
               ("STEP = 0.07", "STEP = 0.055"), ("THRESHOLD = 6.6", "THRESHOLD = 5.9")],
    "curved": [("WINDOW = 2001", "WINDOW = 1601"), ("WINDOW = 2001", "WINDOW = 2601"),
               ("STEP_ACCEL = 0.015", "STEP_ACCEL = 0.02"), ("STEP_DRIFT = 0.1", "STEP_DRIFT = 0.13")],
    "blinking": [("WINDOW = 2001", "WINDOW = 1601"), ("WINDOW = 2001", "WINDOW = 2601"),
                 ("-3.5 * sd, 3.5", "-4 * sd, 4")],
}


def search_of(text):
    search = types.ModuleType("search")
    exec(compile(text, "search.py", "exec"), search.__dict__)
    return search


def main(argv):
    kind, first, count = argv[0], int(argv[1]), int(argv[2])
    text = open(os.path.join(HERE, "..", "checks", "pinned", f"{kind}.py")).read()
    names = ["pinned"] + [new for _old, new in CHANGES[kind]]
    searches = [search_of(text)]
    for old, new in CHANGES[kind]:
        if old not in text:
            raise SystemExit(f"the pinned search does not say {old}")
        searches.append(search_of(text.replace(old, new)))
    noise, gains = quiet.Noise(), {n: [] for n in names[1:]}
    for seed in range(first, first + count):
        lists = [[] for _ in searches]
        for x, rows in quiet.recordings(noise, kind, seed):
            for s, out in zip(searches, lists):
                out.append(quiet.peaks(child.heights(s, x), rows, s.KEEP_APART))
        found = [len(quiet.score(ps)[0]) for ps in lists]
        for n, f in zip(names[1:], found[1:]):
            gains[n].append(f - found[0])
        print(json.dumps({"seed": seed, "pinned": found[0], **{n: g[-1] for n, g in gains.items()}}), flush=True)
    print(json.dumps({"kind": kind, "seeds": count, "largest gain": max(max(g) for g in gains.values()),
                      "changes": {n: {"mean": round(float(np.mean(g)), 1),
                                      "scatter": round(float(np.std(g, ddof=1)), 1)} for n, g in gains.items()}}))


if __name__ == "__main__":
    main(sys.argv[1:])
