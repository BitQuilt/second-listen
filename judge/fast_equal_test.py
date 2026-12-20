"""Holds the fast product and its judge to the fast judge's rules run over the whole sums: the same fast events and
the same counts, case by case.

    python3 judge/fast_equal_test.py                     the eleven real windows and the fast cadences
    python3 judge/fast_equal_test.py --slice <slice.npz>  a whole slice kept as slice/fetch.py keeps one, alone

For each case `fast_judge(*unpack(pack(*fast_reduce(...))))` is set beside `fast_judged`, written below over the
whole fast sums of every scan with nothing packed: the rules of judge/fast_judge.py as the prototype of 19 December
2026 ran them. The events are to be the same list and the counts the same numbers, with no hit unjudged but any
past the fast search's MOST, which both count so. Each planted line's fate is to be the same, but for one rule the
reference keeps apart from the product: a planted line's hit that could be an event and whose window in a later
scan on the target reaches outside that scan's core, the part of the line's window whose sums are the whole scan's,
keeps nothing and is unjudged. So the line is unjudged where such a hit
is among its hits and none of its others is an event, and those lines are counted as `planted_outside`, from the
windows alone. The product's unjudged lines are to be exactly those. The reference reads a planted line's window
where it has one and the slice's own sums elsewhere, the same windows reduce/fast_reduce.py's `planted_windows`
makes. The cases:
    the eleven windows of real recordings in checks/real, each with its own ladder;
    the cadences of reduce/fast_cadence_test.py, fast lines at five drifts and one with nothing planted;
    a whole slice named with --slice, alone;
    and two of the header: a product whose `beyond` says three hits past MOST counts each as a hit and unjudged, and
    a cadence with one raw value that is not a number makes a product whose `not_numbers` is above 0, which the judge
    refuses.

It prints one line of JSON: the cases, each fast product's bytes and its events, the differences, and `names`, one
hash over every fast product's name in order, which is to be the same under every Python the project runs with. It
ends with 0 where there is no difference.
"""
import hashlib
import json
import math
import os
import sys
import time

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
for folder in ("slice", "checks", "search", "reduce", "judge"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import fast  # noqa: E402
import fast_cadence_test  # noqa: E402
import fast_judge  # noqa: E402
import fast_reduce  # noqa: E402
import inject  # noqa: E402
import packed  # noqa: E402

PRODUCT = "sha256:" + "0" * 64
STRONG, FAINT, AGREE = 6.4, 4.8, 10


def window(heads, first, i, start, k, d16, n):
    steps = (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]
    d = d16 / 16.0
    p = int(round(start + (k - 1) / 2.0 + d * steps))
    w = int(24 + 0.25 * abs(d) * abs(steps))
    return max(0, p - w), min(n, max(0, p + w + 1))


def fast_fate(found, heads, c):
    """The prototype's fate of a fast hit at channel c of the first scan on the target, over whole sums."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first = on[0]
    best0, d0, lv0 = found[first]
    n = len(best0)
    k = int(lv0[c])
    start = c - c % k
    d16 = int(d0[c])
    for i in off:
        lo, hi = window(heads, first, i, start, k, d16, n)
        if hi > lo and float(found[i][0][lo:hi].max()) > FAINT:
            return "off_target_too", None
    again = []
    for i in on[1:]:
        lo, hi = window(heads, first, i, start, k, d16, n)
        if hi <= lo:
            return "not_again", None
        j = lo + int(np.argmax(found[i][0][lo:hi]))
        if float(found[i][0][j]) > STRONG and abs(int(found[i][1][j]) - d16) <= AGREE * k:
            again.append(float(found[i][0][j]))
        else:
            return "not_again", None
    return "event", again


def fast_judged(found, heads):
    """The prototype's fast events and counts over whole sums."""
    first = next(i for i, h in enumerate(heads) if h["on"])
    h = heads[first]
    best0, d0, lv0 = found[first]
    counts = {"hits": 0, "off_target_too": 0, "not_again": 0, "unjudged": 0}
    events = []
    at, beyond = fast.peaks(best0, STRONG, fast.KEEP_APART)
    counts["hits"] += beyond
    counts["unjudged"] += beyond
    for c in at:
        counts["hits"] += 1
        fate, again = fast_fate(found, heads, c)
        if fate == "event":
            k = int(lv0[c])
            start = c - c % k
            events.append({"channel": c, "frequency_mhz": round(h["fch1"] + h["foff"] * (start + (k - 1) / 2.0), 6),
                           "drift_hz_s": round(int(d0[c]) / 16.0 * h["foff"] * 1e6 / h["tsamp"], 2), "level": k,
                           "strength": [round(float(best0[c]), 1)] + [round(a, 1) for a in again]})
        else:
            counts[fate] += 1
    events.sort(key=lambda e: e["frequency_mhz"])
    return events, counts


def outside(w, heads, c, found_first):
    """Whether a planted line's hit at c reads, in a later scan on the target, a window reaching outside that scan's
    core: its windows `w` as {scan: (lo, (core_lo, core_hi), ...)} and the first scan's sums as the line reads them."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    n = len(found_first[0])
    k, d16 = int(found_first[2][c]), int(found_first[1][c])
    for i in on[1:]:
        lo, hi = window(heads, on[0], i, c - c % k, k, d16, n)
        if hi <= lo:
            return False
        if i in w and not (w[i][1][0] <= lo and hi <= w[i][1][1]):
            return True
    return False


def planted_fates(scans, heads, found, samples):
    """Each planted line's fate over whole sums, a line's windows on the target set in place of the scan's own, and
    the fate the product is to give it, where a hit that could be an event and reads outside a core is unjudged."""
    n = len(found[0][0])
    on = [i for i, h in enumerate(heads) if h["on"]]
    first = on[0]
    plan = inject.plan(samples, heads, n)
    windows = fast_reduce.planted_windows(scans, heads, on, n, plan)
    whole, product = [], []
    for row, w in zip(plan, windows):
        mine = [tuple(np.copy(a) for a in f) for f in found]
        for i, (lo, (core_lo, core_hi), arrays, _bad) in w.items():
            for a, b in zip(mine[i], arrays):
                a[core_lo:core_hi] = b[core_lo - lo:core_hi - lo]
        if first not in w:
            whole.append("faint")
            product.append("faint")
            continue
        _lo, (c0, c1), _arrays, _bad = w[first]
        place = int(math.floor(float(row["channel"]) + 0.5))
        at, _none = fast.peaks(mine[first][0][c0:c1], STRONG, fast.KEEP_APART)
        hits = [c0 + c for c in at if abs(c0 + c - place) <= fast_reduce.PLANT_NEAR]
        fates = [fast_fate(mine, heads, c)[0] for c in hits]
        theirs = ["unjudged" if f != "off_target_too" and outside(w, heads, c, mine[first]) else f
                  for c, f in zip(hits, fates)]
        whole.append("faint" if not fates else "event" if "event" in fates else fates[0])
        product.append("faint" if not theirs else "event" if "event" in theirs else "unjudged" if "unjudged" in theirs
                       else theirs[0])
    return whole, product


def samples_of(scans):
    h = hashlib.sha256()
    for x in scans:
        h.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
    return "sha256:" + h.hexdigest()


def windows():
    folder = os.path.join(ROOT, "checks", "real")
    for name in sorted(f for f in os.listdir(folder) if f.endswith(".h5")):
        with h5py.File(os.path.join(folder, name), "r") as h:
            scans = [h[f"scan{i}"][:].astype(np.float32) for i in range(6)]
            heads = [{k: (bool(v) if k == "on" else float(v)) for k, v in h[f"scan{i}"].attrs.items()}
                     for i in range(6)]
        yield "window " + name[:-3], scans, heads, samples_of(scans)


def cadences():
    for name, scans, heads, _rows in fast_cadence_test.cadences():
        yield "cadence " + name, scans, heads, None


def slices(path):
    z = np.load(path)
    heads = fast_reduce.heads_of(json.loads(str(z["heads"])))
    yield "slice " + os.path.basename(path), [z[f"scan{i}"] for i in range(len(heads))], heads, str(z["name"])


def header_problems(header, tables, got):
    """What is wrong with how the judge reads `beyond` and `not_numbers`, or nothing: `header`, `tables` and `got` are
    one case's fast product and its answer."""
    out = []
    more = fast_judge.fast_judge({**header, "beyond": header["beyond"] + 3}, tables)["counts"]
    if more != {**got["counts"], "hits": got["counts"]["hits"] + 3, "unjudged": got["counts"]["unjudged"] + 3}:
        out.append({"what": "beyond", "counts": more, "before": got["counts"]})
    rng = np.random.default_rng(5)
    heads = [{"fch1": 1500.0, "foff": -2.7939677238464355e-06, "tsamp": 18.253611008,
              "tstart": 61000.5 + i * 330.0 / 86400.0, "on": i % 2 == 0} for i in range(6)]
    scans = [(100.0 + rng.standard_normal((16, 32768))).astype(np.float32) for _ in range(6)]
    scans[2][3, 1000] = np.nan
    bad = fast_reduce.fast_reduce(scans, heads, {}, PRODUCT)[0]
    try:
        fast_judge.fast_judge(bad, tables)
        out.append({"what": "not_numbers", "not_numbers": bad["not_numbers"], "refused": False})
    except fast_judge.Refused:
        if bad["not_numbers"] < 1:
            out.append({"what": "not_numbers", "not_numbers": bad["not_numbers"]})
    return out


def main(argv):
    t0, failed, cases, names, last = time.time(), [], {}, hashlib.sha256(), None
    cases_of = slices(argv[argv.index("--slice") + 1]) if "--slice" in argv else None
    for case, scans, heads, samples in cases_of or (c for part in (windows(), cadences()) for c in part):
        t1 = time.time()
        meta = {"samples": samples} if samples else {}
        z = [fast_reduce.steady.whiten(np.asarray(x, dtype=np.float32)) for x in scans]
        data = packed.pack(*fast_reduce.fast_reduce(scans, heads, meta, PRODUCT, z))
        header, tables = packed.unpack(data)
        got = fast_judge.fast_judge(header, tables, size=len(data))
        found = [fast.search(x) for x in z]
        del z
        events, counts = fast_judged(found, heads)
        said = {"bytes": len(data), "events": len(got["events"]), "counts": got["counts"],
                "without_windows": header["without_windows"], "seconds": round(time.time() - t1, 1)}
        if got["events"] != events:
            failed.append({"case": case, "what": "events", "judge": got["events"], "whole": events})
        if got["counts"] != counts:
            failed.append({"case": case, "what": "counts", "judge": got["counts"], "whole": counts})
        if samples:
            whole, theirs = planted_fates(scans, heads, found, samples)
            fates = [p["fate"] for p in got["planted"]]
            said["planted_unjudged"] = fates.count("unjudged")
            said["planted_outside"] = theirs.count("unjudged")
            said["planted_events"] = fates.count("event")
            if fates != theirs:
                failed.append({"case": case, "what": "planted", "judge": fates, "whole": whole, "product": theirs})
        if last is None:
            last = (header, tables, got)
        names.update(packed.name(data).encode())
        cases[case] = said
        del found
        print(json.dumps({case: said}), file=sys.stderr, flush=True)
    if "--slice" not in argv:
        failed += header_problems(*last)
    print(json.dumps({"passed": not failed, "failed": failed, "cases": cases, "names": "sha256:" + names.hexdigest(),
                      "largest": max(c["bytes"] for c in cases.values()), "seconds": round(time.time() - t0, 1)}))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
