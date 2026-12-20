"""Holds the reduction and its pure judge to the live step: the same events and the same counts, case by case.

    python3 judge/equal_test.py                         the real windows and the planted cadences
    python3 judge/equal_test.py --slice <slice.npz>     and a whole slice kept as slice/fetch.py keeps one, for each
    python3 judge/equal_test.py --windows               the real windows alone
    python3 judge/equal_test.py --slices --slice <...>  the whole slices named alone
    python3 judge/equal_test.py --whole                 every case searched twice, by the live step and the reduction

For each case the live step's answer, slice/cadence.py's events and counts, is set beside
`judge(*unpack(pack(*reduce(...))))`, and the two are to be the same list and the same numbers. The cases:
    the eleven windows of real recordings in checks/real, each searched by the live step and by the reduction apart;
    the cadences slice/kept_test.py, slice/still_test.py and slice/wide_test.py make, by their own planting code;
    each whole slice named with --slice.
A cadence or a whole slice is searched once, by slice/cadence.py's `searched`, and the same sums are handed to the
live judge and to the reduction, unless --whole asks for both: the reduction's `searched` and the functions under it
are held to the text of slice/cadence.py's, so the second search would make the same sums at twice the battery.

It prints one line of JSON: the cases, the differences, the largest product in bytes, the bytes of each window's and
each whole slice's product, the seconds spent, and `names`, one hash over every product's name in order. It ends with
0 where there is no difference and no product is over the limit. Run under each Python the project is run with, the
three `names` are to be the same: the same products, byte for byte.
"""
import hashlib
import inspect
import json
import os
import sys
import time

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
for folder in ("slice", "checks", "reduce", "judge"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import cadence  # noqa: E402
import judge  # noqa: E402
import kept_test  # noqa: E402
import packed  # noqa: E402
import plant  # noqa: E402
import reduce  # noqa: E402
import still_test  # noqa: E402
import wide_test  # noqa: E402

COPIED = ("same_whitening", "plain", "wide", "searched", "peaks", "best_of", "narrow", "fresh")
LIVE_COUNTS = ("hits", "still", "wide", "off_target_too", "not_again")
NOISE = os.path.join(ROOT, "checks", "noise.h5")


def samples_of(scans):
    """A case's samples hash, made as slice/fetch.py makes a slice's: the scans as 32-bit floats, one after another."""
    h = hashlib.sha256()
    for x in scans:
        h.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
    return "sha256:" + h.hexdigest()


def windows():
    """The eleven windows of real recordings."""
    folder = os.path.join(ROOT, "checks", "real")
    for name in sorted(f for f in os.listdir(folder) if f.endswith(".h5")):
        with h5py.File(os.path.join(folder, name), "r") as h:
            scans = [h[f"scan{i}"][:].astype(np.float32) for i in range(6)]
            heads = [{k: (bool(v) if k == "on" else float(v)) for k, v in h[f"scan{i}"].attrs.items()}
                     for i in range(6)]
        yield "window " + name[:-3], scans, heads, None


def cadences():
    """The planted cadences of the three tests of the slice step."""
    x, attrs, _root = plant.load(NOISE)
    for kind in kept_test.KINDS:
        scans, heads, _at = kept_test.cadence_of(x, attrs, kind, 77)
        yield "kept " + kind, scans, heads, None
    del x
    scans, heads = still_test.cadence_of(NOISE)
    yield "still", scans, heads, None
    scans, heads = wide_test.cadence_of(NOISE)
    yield "wide", scans, heads, None


def slices(paths):
    """Whole slices kept as slice/fetch.py keeps them."""
    for path in paths:
        scans, heads, samples = reduce.loaded(path)
        yield "slice " + os.path.basename(path), scans, heads, samples


def main(argv):
    whole, only_windows = "--whole" in argv, "--windows" in argv
    paths = [argv[i + 1] for i, a in enumerate(argv) if a == "--slice"]
    unlike = [f for f in COPIED if inspect.getsource(getattr(reduce, f)) != inspect.getsource(getattr(cadence, f))]
    differences = [{"case": "the copied functions", "unlike": unlike}] if unlike else []
    names, sizes, seconds, cases, planted = hashlib.sha256(), {}, {"live": 0.0, "reduce": 0.0, "judge": 0.0}, 0, {}

    def held(sets, twice):
        nonlocal cases
        for name, scans, heads, samples in sets:
            t0 = time.time()
            found = None if twice else [cadence.searched(x) for x in scans]
            searching = time.time() - t0
            t0 = time.time()
            evs, counts = cadence.events(scans, heads) if twice else cadence.judged(found, heads)
            t1 = time.time()
            data = packed.pack(*reduce.reduce(scans, heads, {"samples": samples or samples_of(scans)}, found))
            t2 = time.time()
            answer = judge.judge(*packed.unpack(data))
            t3 = time.time()
            seconds["live"] += searching + t1 - t0
            seconds["reduce"] += searching + t2 - t1
            seconds["judge"] += t3 - t2
            cases += 1
            names.update(packed.name(data).encode())
            sizes[name] = len(data)
            mine = {k: answer["counts"][k] for k in LIVE_COUNTS}
            if answer["events"] != evs or mine != counts or answer["counts"]["crowded"] or answer["unread"]:
                differences.append({"case": name, "live": [evs, counts], "judge": [answer["events"],
                                                                                 answer["counts"], answer["unread"]]})
            if len(data) > reduce.LIMIT:
                differences.append({"case": name, "bytes": len(data)})
            fates = {}
            for p in answer["planted"]:
                fates[p["fate"]] = fates.get(p["fate"], 0) + 1
            planted[name] = fates
            sys.stderr.write(f"{name}: {len(evs)} events, {counts['hits']} hits, {len(data)} bytes\n")

    if "--slices" not in argv:
        held(windows(), True)
    if not only_windows and "--slices" not in argv:
        held(cadences(), whole)
    if not only_windows:
        held(slices(paths), whole)
    passed = not differences
    print(json.dumps({
        "passed": passed, "cases": cases, "differences": differences, "largest_bytes": max(sizes.values()),
        "window_bytes": {k[7:]: v for k, v in sizes.items() if k.startswith("window ")},
        "slice_bytes": {k[6:]: v for k, v in sizes.items() if k.startswith("slice ")},
        "cadence_bytes": {k: v for k, v in sizes.items() if not k.startswith(("window ", "slice "))},
        "planted_fates": planted, "seconds": {k: round(v, 2) for k, v in seconds.items()},
        "searched_once": not whole, "names": "sha256:" + names.hexdigest(), "reduction": reduce.named(),
        "judge": judge.named(), "numpy": np.__version__, "python": sys.version.split()[0]}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
