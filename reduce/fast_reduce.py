"""Reduces a slice's six scans by the fast search to a second small product, the fast product, beside the product.

    python3 reduce/fast_reduce.py --name    the fast reduction's name: one hash over the files that decide a fast
                                            product and the fast fields of a reading made from it (NAME_FILES below)

    fast_product(scans, heads, samples, product, z=None) -> the packed fast product of a slice as read
    fast_reduce(scans, heads, meta, product, z=None) -> (header, tables), to hand to reduce/packed.py

reduce/fast.py finds narrow lines drifting faster than the three searches reach, from about 0.57 to 4.6 Hz/s in
these L-band recordings. Its sums are kept here as reduce/reduce.py keeps the three's, in a blob of their own of at
most FAST_LIMIT bytes, so the three searches' product and what the judge says of it are not moved by it. The
product's name is: the reduction's name covers reading.py, which makes the fast fields. judge/fast_judge.py is a
pure function of the fast product, and judge/fast_equal_test.py holds it to the same rules run over the whole sums.

The name. It covers the files whose change can change a fast product or a fast field of a reading: the packing, the
fast search and this file, the ladder, the steady search whose whitening the fast search reads, and, as the
reduction's name does, reading.py, read/source.py and slice/fetch.py. The fast judge's name is its own file's.

What a fast product holds, its header and its tables, each little-endian with no padding:

    fast_peaks/<scan>   Every separate peak of the scan's fast sums above PEAK_FLOOR: a peak stands where no channel
        within PEAK_APART either side is higher and none within PEAK_APART below it is equal. At most PEAK_MOST rows,
        the strongest kept; the header's `peaks.held` says the floor that then holds and `peaks.capped` that it was
        cut. No judge reads these today: they are for the ones to come.
    fast_hits           The hits of the first scan on the target, `peaks(best, THRESHOLD, KEEP_APART, MOST)` in its
        order, the slice's own as group 0 and each planted line's as its group, with the level and the drift at each.
        Every channel above THRESHOLD is asked; where the slice holds more than MOST hits, the header's `beyond`
        counts the rest, which have no row, and the judge counts each as a hit and unjudged.
        `could` is 0 where a scan off the target holds a fast sum above FAINT in the window the hit's drift carries it
        to there: the judge's first rule, and final, so such a hit keeps nothing. `kept` says whether the product
        holds what the judge reads about a hit that could be an event.
    fast_cover, fast_runs, fast_values, fast_drifts, fast_levels
        What the judge reads around those hits: which channels of which group's scan are spoken for, and within them
        every channel whose fast sum stands above FLOOR, as runs of neighbours, with its value, its drift and its
        level. A channel spoken for and in no run stands at or under FLOOR. The floor and the judge's FAINT are one
        number, held in 64-bit floats on both sides, so the top of a window held against FAINT, or against the
        higher STRONG, is unchanged wherever the answer is yes; and the first channel of a window's top, which the
        judge reads a drift at, is the same, since every channel holding the top value is above the floor and kept.
    fast_planted, fast_windows
        reduce/inject.py's 24 lines, as the product's `planted`, and each line's window in each scan on the target:
        the scan's raw power HALF channels either side of the line's place, its first channel cut down to a multiple
        of 8 and its last so that it holds a multiple of 8, so a level's channels are the whole scan's; the line
        added, the window whitened and fast-searched, and its middle, GUARD in from each edge, taken as the scan's
        own sums there. A line's hits are those of the first scan's middle within PLANT_NEAR of its place, judged
        with its windows on the target and the slice's own sums off it.

Hits keep their windows in this order: the slice's before the planted lines', then the strongest first. Where
FAST_LIMIT is reached, as reduce/reduce.py does, the rest are without, and the judge counts a hit that could be an
event and kept nothing as unjudged. The header's `without_windows` counts the hits left without, by `never_events`
(each hit that could not be an event) and `could_be_events`.

The header's `not_numbers` counts the values of every whitened scan and every planted line's whitened window that are
not finite numbers. A sum over one is never above any other, so it would leave its channels quiet rather than say
so; the judge refuses a fast product where the count is not 0.

Only arithmetic that is the same on every machine decides a value: reduce/fast.py says how for the sums, the windows
are cut by Python's own arithmetic one operation at a time, and equal values are ordered by stable sorts.
"""
import hashlib
import math
import os
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d

if int(np.__version__.split(".")[0]) < 2:
    raise SystemExit("reduce/fast_reduce.py needs numpy 2 or later: numpy 1 widens 32-bit floats another way")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "search"))
import fast  # noqa: E402
import packed  # noqa: E402
import steady  # noqa: E402

try:
    import inject  # noqa: E402
except ImportError:  # the ladder is another file's; a fast product made without it says so
    inject = None

NAME_FILES = ("reduce/packed.py", "reduce/fast.py", "reduce/fast_reduce.py", "reduce/inject.py", "search/steady.py",
              "reading.py", "read/source.py", "slice/fetch.py")
FAST_LIMIT = 200000  # bytes: the most a packed fast product is
HEAD = ("fch1", "foff", "tsamp", "tstart", "on")  # what the judge reads of a head, and all a fast product keeps of one
META = ("samples",)

PEAK_FLOOR = 5.0  # the separate peaks of every scan stand above this
PEAK_APART = 8  # channels either side that a peak stands highest in
PEAK_MOST = 1000  # rows a scan's peaks hold at most

# What the windows are cut and the hits marked with: fast_judge.py's own numbers.
FAINT = 4.8  # a fast sum off the target above this says the thing is there too
FLOOR = FAINT  # a channel spoken for keeps its sums where its fast sum stands above this
NEAR = 24  # fine channels either side of where a drift carries a hit, before its uncertainty is added
SHARE = 0.25  # of the drift, times the time samples, added either side
AGREE = 10  # sixteenths of a fine channel a time sample, times the hit's level: how near a later drift is

HALF = 8192  # channels either side of a planted line that its window holds
GUARD = 6400  # channels in from a window's edge before its sums are the whole scan's
PLANT_NEAR = 100  # channels from a planted line's place that a hit is taken as the line's

PEAK = np.dtype([("channel", "<u4"), ("value", "<f4"), ("drift16", "<i2"), ("level", "u1")])
HIT = np.dtype([("group", "<u2"), ("channel", "<u4"), ("value", "<f4"), ("drift16", "<i2"), ("level", "u1"),
                ("kept", "u1"), ("could", "u1")])
COVER = np.dtype([("group", "<u2"), ("scan", "u1"), ("lo", "<u4"), ("hi", "<u4")])
RUN = np.dtype([("group", "<u2"), ("scan", "u1"), ("start", "<u4"), ("count", "<u4")])
PLANTED = np.dtype([("id", "<u2"), ("channel", "<f8"), ("drift", "<f4"), ("strength", "<f4")])


def named(root=None):
    """The fast reduction's name: one hash over each file's name, length and bytes, with a line's ending read as a
    line feed, for each of NAME_FILES, as reduce/reduce.py names the reduction. reduce/inject.py where it exists."""
    h = hashlib.sha256()
    for name in NAME_FILES:
        path = os.path.join(root or os.path.join(HERE, ".."), *name.split("/"))
        if name == "reduce/inject.py" and not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            data = f.read().replace(b"\r\n", b"\n")
        h.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
    return "sha256:" + h.hexdigest()


def separate(values, floor, apart=PEAK_APART, most=PEAK_MOST):
    """The channels of the separate peaks above a floor, lowest first, the floor that holds and whether it was cut:
    reduce/reduce.py's rule, with its own numbers."""
    top = maximum_filter1d(values, 2 * apart + 1, mode="constant", cval=-np.inf)
    at = np.flatnonzero((values == top) & (values > np.float32(floor)))
    if len(at) > 1:
        alone = np.ones(len(at), dtype=bool)
        alone[1:] = np.diff(at) > apart
        at = at[alone]
    if len(at) <= most:
        return at, float(floor), False
    order = np.lexsort((at, -values[at].astype(np.float64)))
    return np.sort(at[order[:most]]), float(values[at[order[most]]]), True


def steps_to(heads, first, i):
    """Time samples from the first scan on the target's start to scan i's start."""
    return (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]


def window(heads, first, i, start, k, d16, n):
    """The fine channels of scan i that a fast hit at level channel `start` of level k, drifting d16 sixteenths of a
    fine channel a time sample, is looked for in: judge/fast_judge.py's arithmetic, one operation at a time."""
    steps = steps_to(heads, first, i)
    d = d16 / 16.0
    p = int(round(start + (k - 1) / 2.0 + d * steps))
    w = int(NEAR + SHARE * abs(d) * abs(steps))
    return max(0, p - w), min(n, max(0, p + w + 1))


def refused(heads, meta):
    """Why a fast product cannot keep these heads and this meta, or None: reduce/reduce.py's rules."""
    if not isinstance(heads, (list, tuple)) or not heads:
        return "the heads are a list of the scans' heads"
    for i, h in enumerate(heads):
        if not isinstance(h, dict) or sorted(h) != sorted(HEAD):
            return f"scan {i}'s head does not hold exactly {HEAD}"
        if not all(isinstance(h[k], float) and math.isfinite(h[k]) for k in HEAD[:4]) or not h["tsamp"] > 0:
            return f"scan {i}'s fch1, foff, tsamp and tstart are not finite 64-bit floats, tsamp above 0"
        if not isinstance(h["on"], (bool, np.bool_)):
            return f"scan {i}'s on is {h['on']!r}, and it is true or false"
    if not any(h["on"] for h in heads):
        return "no scan is on the target"
    if not isinstance(meta, dict) or set(meta) - set(META):
        return f"a meta holds {META} alone"
    samples = meta.get("samples")
    if samples is not None and not (isinstance(samples, str) and len(samples) == 71 and samples.startswith("sha256:")
                                    and all(ch in "0123456789abcdef" for ch in samples[7:])):
        return f"the samples are {samples!r}, and a samples hash is sha256: and 64 lowercase hex characters"
    return None


def searched(x, z=None):
    """A scan's fast sums, from its raw power or from its whitening where the caller has made it, and how many values
    of the whitened scan are not finite numbers: a sum over one of those is never above any sum, so it hides nothing
    from `best` and has to be counted here."""
    z = np.asarray(z if z is not None else steady.whiten(np.asarray(x, dtype=np.float32)), dtype=np.float32)
    return fast.search(z), int(z.size - np.count_nonzero(np.isfinite(z)))


def planted_windows(scans, heads, on, n, plan):
    """For each planted line, its window in each scan on the target with the line added and fast-searched:
    {scan: (lo, (core_lo, core_hi), (best, drift16, level), values not finite)}, with no entry where the line has
    left the slice."""
    first, out = on[0], []
    for row in plan:
        windows = {}
        for i in on:
            centre = int(math.floor(inject.place(row, heads[i], heads[first], 0) + 0.5))
            lo, hi = max(0, centre - HALF), min(n, centre + HALF + 1)
            lo -= lo % 8
            hi -= (hi - lo) % 8
            core = (lo + GUARD if lo > 0 else 0, hi - GUARD if hi < n else n)
            if core[1] - core[0] <= 0 or not core[0] <= centre < core[1]:
                continue
            x = np.array(scans[i][:, lo:hi], dtype=np.float32)
            inject.add(x, lo, heads[i], heads[first], row)
            sums, bad = searched(x)
            windows[i] = (lo, core, sums, bad)
        out.append(windows)
    return out


def above(values, lo, hi):
    """The runs of neighbouring channels from lo to hi whose fast sum stands above FLOOR, held in 64-bit floats."""
    v = values[lo:hi].astype(np.float64) > FLOOR
    edges = np.flatnonzero(np.diff(np.concatenate(([False], v, [False])).astype(np.int8)))
    return [(lo + int(a), lo + int(b)) for a, b in zip(edges[::2], edges[1::2])]


def merged(spans):
    """Spans of channels joined where they touch or overlap, lowest first."""
    out = []
    for lo, hi in sorted(s for s in spans if s[1] > s[0]):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return out


def fast_reduce(scans, heads, meta, product, z=None):
    """The fast product of a slice: its header and its tables. `scans` are the six scans as 32-bit floats, time
    samples by channels, `heads` their heads, each exactly fch1, foff, tsamp, tstart and on, `meta` {"samples": its
    samples hash}, which seeds the planted lines, and `product` the name of the three searches' product of the same
    slice, so the two are one reading. `z` is each scan whitened where the caller has made it. A ValueError where the
    heads or the meta are anything else, or where the fast product cannot be made within FAST_LIMIT."""
    why = refused(heads, meta) or (None if len(scans) == len(heads) else "there are not as many scans as heads")
    if not (isinstance(product, str) and len(product) == 71 and product.startswith("sha256:")):
        why = why or f"the product is named {product!r}, and a name is sha256: and 64 hex characters"
    if why:
        raise ValueError(why)
    n = int(scans[0].shape[1])
    heads = [{**{k: float(h[k]) for k in HEAD[:4]}, "on": bool(h["on"])} for h in heads]
    meta = {k: str(meta[k]) for k in META if k in meta}
    found, not_numbers = [], 0
    for i, x in enumerate(scans):
        sums, bad = searched(x, None if z is None else z[i])
        found.append(sums)
        not_numbers += bad
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first = on[0]
    tables, held, capped = {}, [], []

    for i, (best, drift16, level) in enumerate(found):
        at, floor, cut = separate(best, PEAK_FLOOR)
        rows = np.zeros(len(at), dtype=PEAK)
        rows["channel"], rows["value"], rows["drift16"], rows["level"] = at, best[at], drift16[at], level[at]
        tables[f"fast_peaks/{i}"] = rows
        held.append(floor)
        capped.append(cut)

    plan = inject.plan(meta.get("samples"), heads, n) if inject is not None and meta.get("samples") else []
    windows = planted_windows(scans, heads, on, n, plan) if len(plan) else []

    def sums(group, i):
        """The sums a group reads in scan i, with the first channel they begin at and the channels they are good
        for: a planted line's window where it has one, else the slice's own."""
        if group and i in windows[group - 1]:
            lo, core, arrays, _bad = windows[group - 1][i]
            return group, lo, core, arrays
        return 0, 0, (0, n), found[i]

    def could_be(group, start, k, d16):
        """Whether a hit can still be an event: no scan off the target holds a fast sum above FAINT in its window."""
        for i in off:
            _g, lo0, _core, (best, _d, _lv) = sums(group, i)
            lo, hi = window(heads, first, i, start, k, d16, n)
            if hi > lo and float(best[lo - lo0:hi - lo0].max()) > FAINT:
                return False
        return True

    def reads_of(group, start, k, d16):
        """What the judge reads about a hit, as (group, scan, lo, hi); None where a planted line's window does not
        hold one of them."""
        out = []
        for i in off + on[1:]:
            g, _lo0, (core_lo, core_hi), _arrays = sums(group, i)
            lo, hi = window(heads, first, i, start, k, d16, n)
            if hi <= lo:
                if i in off:
                    continue
                break  # the judge says not_again here and reads no later scan
            if g and not (core_lo <= lo and hi <= core_hi):
                return None
            out.append((g, i, lo, hi))
        return out

    not_numbers += sum(w[i][3] for w in windows for i in w)
    hits = []  # each: group, channel, value, drift16, level, could, reads
    for g in range(len(plan) + 1):
        if g == 0:
            best, drift16, level = found[first]
            at, beyond = fast.peaks(best, fast.THRESHOLD, fast.KEEP_APART)
            base = 0
        else:
            if first not in windows[g - 1]:
                continue
            lo0, (core_lo, core_hi), (best, drift16, level), _bad = windows[g - 1][first]
            place = int(math.floor(float(plan[g - 1]["channel"]) + 0.5))
            # A core spans at most 2 HALF + 1 channels, so it holds far fewer than MOST hits KEEP_APART apart: none is
            # ever beyond.
            at, _none = fast.peaks(best[core_lo - lo0:core_hi - lo0], fast.THRESHOLD, fast.KEEP_APART)
            at = [core_lo + c for c in at]
            at = [c for c in at if abs(c - place) <= PLANT_NEAR]
            base = lo0
        for c in at:
            k, d16 = int(level[c - base]), int(drift16[c - base])
            start = c - c % k
            could = could_be(g, start, k, d16)
            hits.append({"group": g, "c": c, "value": best[c - base], "drift16": d16, "level": k, "could": could,
                         "reads": reads_of(g, start, k, d16) if could else None})

    # Which hits keep their reads where not all fit: the slice's own before the planted lines', the strongest first.
    order = sorted((j for j in range(len(hits)) if hits[j]["could"] and hits[j]["reads"] is not None),
                   key=lambda j: (hits[j]["group"] != 0, -float(hits[j]["value"]), j))

    def built(count):
        """The header and tables with the reads of the first `count` hits in that order kept."""
        out, kept = dict(tables), set(order[:count])
        spans = {}
        for j in kept:
            for g, i, lo, hi in hits[j]["reads"]:
                spans.setdefault((g, i), []).append((lo, hi))
        cover, runs, values, drifts, levels = [], [], [], [], []
        for g, i in sorted(spans):
            _g, lo0, _core, (best, drift16, level) = sums(g, i)
            for lo, hi in merged(spans[(g, i)]):
                cover.append((g, i, lo, hi))
                for a, b in above(best, lo - lo0, hi - lo0):
                    runs.append((g, i, a + lo0, b - a))
                    values.append(np.asarray(best[a:b], dtype="<f4"))
                    drifts.append(np.asarray(drift16[a:b], dtype="<i2"))
                    levels.append(np.asarray(level[a:b], dtype="u1"))
        out["fast_cover"] = np.array(cover, dtype=COVER)
        out["fast_runs"] = np.array(runs, dtype=RUN)
        out["fast_values"] = np.concatenate(values) if values else np.zeros(0, dtype="<f4")
        out["fast_drifts"] = np.concatenate(drifts) if drifts else np.zeros(0, dtype="<i2")
        out["fast_levels"] = np.concatenate(levels) if levels else np.zeros(0, dtype="u1")
        rows = np.zeros(len(hits), dtype=HIT)
        for r, h in enumerate(hits):
            rows[r] = (h["group"], h["c"], h["value"], h["drift16"], h["level"], r in kept, h["could"])
        out["fast_hits"] = rows
        out["fast_planted"] = np.array(plan, dtype=PLANTED) if len(plan) else np.zeros(0, dtype=PLANTED)
        cores = [(g, i, w[i][1][0], w[i][1][1]) for g, w in enumerate(windows, 1) for i in sorted(w)]
        out["fast_windows"] = np.array(cores, dtype=COVER)
        without = {whose: {"never_events": 0, "could_be_events": 0} for whose in ("slice", "planted")}
        for j, h in enumerate(hits):
            if j not in kept:
                whose = "planted" if h["group"] else "slice"
                without[whose]["could_be_events" if h["could"] else "never_events"] += 1
        header = {
            "what": "second-listen fast product 1",
            "reduction": named(),
            "product": product,
            "meta": meta,
            "heads": heads,
            "channels": n,
            "limit": FAST_LIMIT,
            "search": {"levels": list(fast.LEVELS), "low": fast.LOW, "high": fast.HIGH, "pad": fast.PAD,
                       "threshold": fast.THRESHOLD, "keep_apart": fast.KEEP_APART, "most": fast.MOST},
            "judged_with": {"faint": FAINT, "near": NEAR, "share": SHARE, "agree": AGREE},
            "peaks": {"floor": PEAK_FLOOR, "apart": PEAK_APART, "most": PEAK_MOST, "held": held, "capped": capped},
            "floor": FLOOR,
            "not_numbers": not_numbers,
            "beyond": beyond,
            "without_windows": without,
            "planted": {"lines": len(plan), "half": HALF, "guard": GUARD, "near": PLANT_NEAR,
                        "by": "reduce/inject.py" if inject is not None else None},
        }
        return header, out

    header, out = built(len(order))
    if len(packed.pack(header, out)) <= FAST_LIMIT:
        return header, out
    fits, over = 0, len(order)
    while over - fits > 1:
        middle = (fits + over) // 2
        fits, over = (middle, over) if len(packed.pack(*built(middle))) <= FAST_LIMIT else (fits, middle)
    header, out = built(fits)
    size = len(packed.pack(header, out))
    if size > FAST_LIMIT:
        raise ValueError(f"a fast product of {size} bytes with no hit's windows kept: over the limit of {FAST_LIMIT}")
    return header, out


def heads_of(heads):
    """Of each head as read/source.py or slice/fetch.py gives it, the five values the judge reads."""
    return [{k: h[k] for k in HEAD if k in h} for h in heads]


def fast_product(scans, heads, samples, product, z=None):
    """The packed fast product of a slice as read: its scans, its heads as read/source.py or slice/fetch.py gives
    them, its samples hash and the name of its product."""
    return packed.pack(*fast_reduce(scans, heads_of(heads), {"samples": samples}, product, z))


if __name__ == "__main__":
    if sys.argv[1:] == ["--name"]:
        print(named())
        sys.exit(0)
    raise SystemExit(__doc__)
