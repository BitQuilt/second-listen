"""Holds the reduction and its pure judge to the live step: the same events and the same counts, case by case.

    python3 judge/equal_test.py                         the real windows and the planted cadences
    python3 judge/equal_test.py --slice <slice.npz>     and a whole slice kept as slice/fetch.py keeps one, for each
    python3 judge/equal_test.py --windows               the real windows alone
    python3 judge/equal_test.py --slices --slice <...>  the whole slices named alone
    python3 judge/equal_test.py --whole                 every case searched twice, by the live step and the reduction

The live step lists two equal sums in whatever order numpy's default sort gives on the chip it runs on, so its
answer can differ by a channel between an arm64 machine and an x86-64 one. The reduction takes them the lower
channel first, and its `peaks` is held to be the live judge's in all else; the live judge is then run here with it,
so the live step's answer below is its rules with equal sums in one order.

For each case the live step's answer, slice/cadence.py's events and counts, is set beside
`judge(*unpack(pack(*reduce(...))))`. The events are to be the same list in every case, and `unjudged` 0: no place
that could have been an event is left without what the judge reads. Where nothing is `crowded` the counts are to be
the same numbers. Where something is, the slice being too full for its product, `hits` and `not_again` are to be the
same, each of the live step's still, wide and off_target_too at least the judge's, and the three differences are to
sum to `crowded`: a crowded place is one of those three and never an event. The cases:
    the eleven windows of real recordings in checks/real, each searched by the live step and by the reduction apart;
    the cadences slice/kept_test.py, slice/still_test.py and slice/wide_test.py make, by their own planting code;
    two cases made of kept_test.py's blinking cadence (`edges`): one whose blinking sum in a later scan on the target
    is set to a 64-bit value whose tenth is not its 32-bit float's tenth, so the event's printed strength is the live
    step's only where the product keeps the sum as the search made it; and one whose scans on the target are 80,000 s
    apart, so that a line that has not moved may stand further from its place than WIDE, and the product is to speak
    for every channel the judge reads there;
    each whole slice named with --slice.
A cadence or a whole slice is searched once, by slice/cadence.py's `searched`, and the same sums are handed to the
live judge and to the reduction, unless --whole asks for both: the reduction's `searched` and the functions under it
are held to the text of slice/cadence.py's, so the second search would make the same sums at twice the battery.

It prints one line of JSON: the cases, the differences, the largest product in bytes, the bytes of each window's and
each whole slice's product, the cases with anything crowded and what the product's header says was left without
windows there, the seconds spent, the seconds each whole slice took to reduce with its searching, and `names`, one
hash over every product's name in order, with `window_names`, the same over the eleven windows alone, and each whole
slice's product by name. It ends with 0 where there is no difference and no product is over the limit. Run under
each Python the project is run with, the three `names` are to be the same: the same products, byte for byte.
"""
import ast
import hashlib
import inspect
import json
import os
import sys
import textwrap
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

COPIED = ("same_whitening", "plain", "wide", "best_of", "seen", "narrow", "fresh", "burst")
SHARED = ("FAINT", "SEEN", "STILL", "NEAR", "WIDE", "WIDER")  # the numbers the reduction marks a hit with
THREE = ("still", "wide", "off_target_too")  # what a crowded place is one of
LIVE_COUNTS = ("hits", "still", "wide", "off_target_too", "not_again")
NOISE = os.path.join(ROOT, "checks", "noise.h5")


def code_of(f):
    """A function's code with its docstring left out, as Python reads it."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(f)))
    body = tree.body[0].body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        tree.body[0].body = body[1:]
    return ast.unparse(tree)


def peaks_in_one_order():
    """Whether the reduction's `peaks` is the live judge's but for its sort, which keeps equal sums in the order of
    their channels; and then the live judge is run here with it. The live judge's own sort orders equal sums by the
    chip it runs on, so its answer is not one answer: run with the lower channel first, it is the live step's rules
    with equal sums in one order, which is what the live step gives wherever its sort happens to put them so."""
    same = code_of(reduce.peaks) == code_of(cadence.peaks).replace("np.argsort(-best)",
                                                                   "np.argsort(-best, kind='stable')")
    if same:
        cadence.peaks = reduce.peaks
    return same


def searched_but_for_z():
    """Whether the reduction's `searched` is the live step's but for taking the whitened scan where the caller made
    it already: reading.py whitens each scan once and hands the same `z` to the fast search."""
    live = code_of(cadence.searched).replace("def searched(x):", "def searched(x, z=None):").replace(
        "z = steady.whiten(x)", "z = steady.whiten(x) if z is None else z")
    return code_of(reduce.searched) == live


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


def at_a_tenth():
    """A 64-bit value the blinking search can make, a 32-bit sum over the root of 3, whose tenth is not the tenth of
    the same value as a 32-bit float, near 7.35."""
    s = np.float32(7.35 * np.sqrt(3))
    for step in range(-3, 4):
        t = s
        for _ in range(abs(step)):
            t = np.nextafter(t, np.float32(np.inf if step > 0 else -np.inf))
        v = t / np.sqrt(3)
        if round(float(v), 1) != round(float(np.float32(v)), 1):
            return v
    raise SystemExit("no blinking sum near 7.35 parts from its 32-bit float at the tenth")


def edges():
    """The two cases made of kept_test.py's blinking cadence, each with its sums handed in: a blinking sum at a
    tenth's boundary, and scans on the target far apart."""
    x, attrs, _root = plant.load(NOISE)
    scans, heads, _at = kept_test.cadence_of(x, attrs, "blinking", 77)
    del x
    found = [cadence.searched(s) for s in scans]
    evs, _counts = cadence.judged(found, heads)
    events = [e for e in evs if e["kind"] == "blinking"]
    if not events:
        raise SystemExit("kept_test.py's blinking cadence has no blinking event to set a sum beside")
    c = int(round((events[0]["frequency_mhz"] - heads[0]["fch1"]) / heads[0]["foff"]))
    on = [i for i, h in enumerate(heads) if h["on"]]
    b = found[on[1]]["blinking"]
    lo, hi = max(0, c - 320), min(len(b), c + 321)
    j = lo + int(np.argmax(b[lo:hi]))
    b[lo:hi] = np.minimum(b[lo:hi], 6.5)
    b[j] = at_a_tenth()
    yield "blinking at a tenth", scans, heads, None, found
    far = [dict(h) for h in heads]
    for k, i in enumerate(on[1:], 1):
        far[i]["tstart"] = heads[on[0]]["tstart"] + k * 80000.0 / 86400.0
    yield "far apart", scans, far, None, None


def slices(paths):
    """Whole slices kept as slice/fetch.py keeps them."""
    for path in paths:
        scans, heads, samples = reduce.loaded(path)
        yield "slice " + os.path.basename(path), scans, heads, samples


def main(argv):
    whole, only_windows = "--whole" in argv, "--windows" in argv
    paths = [argv[i + 1] for i, a in enumerate(argv) if a == "--slice"]
    unlike = [f for f in COPIED if inspect.getsource(getattr(reduce, f)) != inspect.getsource(getattr(cadence, f))]
    unlike += [] if peaks_in_one_order() else ["peaks"]
    unlike += [] if searched_but_for_z() else ["searched"]
    differences = [{"case": "the copied functions", "unlike": unlike}] if unlike else []
    unlike = [k for k in SHARED if not getattr(reduce, k) == getattr(cadence, k) == getattr(judge, k)]
    if unlike:
        differences.append({"case": "the numbers a hit is marked with", "unlike": unlike})
    names, sizes, seconds, cases, planted = hashlib.sha256(), {}, {"live": 0.0, "reduce": 0.0, "judge": 0.0}, 0, {}
    crowded, each, without, of_windows, slice_products = {}, {}, {}, hashlib.sha256(), {}

    def held(sets, twice):
        nonlocal cases
        for name, scans, heads, samples, *given in sets:
            t0 = time.time()
            found = given[0] if given and given[0] is not None else None
            twice = twice and found is None
            found = found if found is not None or twice else [cadence.searched(x) for x in scans]
            searching = time.time() - t0
            t0 = time.time()
            evs, counts = cadence.events(scans, heads) if twice else cadence.judged(found, heads)
            t1 = time.time()
            data = reduce.product(scans, heads, samples or samples_of(scans), found)
            t2 = time.time()
            answer = judge.judge(*packed.unpack(data), size=len(data))
            t3 = time.time()
            seconds["live"] += searching + t1 - t0
            seconds["reduce"] += searching + t2 - t1
            seconds["judge"] += t3 - t2
            cases += 1
            names.update(packed.name(data).encode())
            if name.startswith("window "):
                of_windows.update(packed.name(data).encode())
            if name.startswith("slice "):
                slice_products[name[6:]] = packed.name(data)
            sizes[name] = len(data)
            mine = {k: answer["counts"][k] for k in LIVE_COUNTS}
            full, unjudged = answer["counts"]["crowded"], answer["counts"]["unjudged"]
            short = {k: counts[k] - mine[k] for k in LIVE_COUNTS}
            same = (short["hits"] == 0 and short["not_again"] == 0 and all(short[k] >= 0 for k in THREE)
                    and sum(short[k] for k in THREE) == full)
            if answer["events"] != evs or not same or unjudged or answer["unread"]:
                differences.append({"case": name, "live": [evs, counts], "judge": [answer["events"],
                                                                                 answer["counts"], answer["unread"]]})
            header = packed.unpack(data)[0]
            if full or any(v for w in header["without_windows"].values() for v in w.values()):
                crowded[name] = {"crowded": full, "unjudged": unjudged, "live_less_judge": short,
                                 "without_windows": header["without_windows"]}
            each[name] = round(searching + t2 - t1, 1)
            if len(data) > reduce.LIMIT:
                differences.append({"case": name, "bytes": len(data)})
            fates = {}
            for p in answer["planted"]:
                fates[p["fate"]] = fates.get(p["fate"], 0) + 1
            planted[name] = fates
            if header["planted"]["without_peaks"]:
                without[name] = len(header["planted"]["without_peaks"])
            sys.stderr.write(f"{name}: {len(evs)} events, {counts['hits']} hits, {len(data)} bytes\n")

    if "--slices" not in argv:
        held(windows(), True)
    if not only_windows and "--slices" not in argv:
        held(cadences(), whole)
        held(edges(), whole)
    if not only_windows:
        held(slices(paths), whole)
    passed = not differences
    print(json.dumps({
        "passed": passed, "cases": cases, "differences": differences, "largest_bytes": max(sizes.values()),
        "window_bytes": {k[7:]: v for k, v in sizes.items() if k.startswith("window ")},
        "slice_bytes": {k[6:]: v for k, v in sizes.items() if k.startswith("slice ")},
        "cadence_bytes": {k: v for k, v in sizes.items() if not k.startswith(("window ", "slice "))},
        "crowded": crowded, "planted_without_peaks": without,
        "planted_fates": planted, "seconds": {k: round(v, 2) for k, v in seconds.items()},
        "slice_reduce_seconds": {k[6:]: v for k, v in each.items() if k.startswith("slice ")},
        "searched_once": not whole, "names": "sha256:" + names.hexdigest(),
        "window_names": "sha256:" + of_windows.hexdigest() if "--slices" not in argv else None,
        "slice_products": slice_products, "reduction": reduce.named(),
        "judge": judge.named(), "numpy": np.__version__, "python": sys.version.split()[0]}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
