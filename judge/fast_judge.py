"""Judges a slice's fast product: which fast hits of the first scan on the target are fast events.

    python3 judge/fast_judge.py <packed fast product file>    prints the fast answer as one line of JSON
    python3 judge/fast_judge.py --name                        prints the fast judge's name: the hash of this file

    fast_judge(header, tables, size=None) -> the fast answer, where size is the packed fast product's length in bytes

A pure function of the fast product reduce/fast_reduce.py makes: it reads no file, no network, no clock and no
environment. It is the steady judge's rule with the fast search's sums, place and drift. A fast hit at fine channel c
of the first scan on the target, at level k with drift d16 sixteenths of a fine channel a time sample, stands at the
middle of its level's channel, start = c - c % k, plus k - 1 halves, and is carried by its drift to each later scan:

    off_target_too  where any scan off the target holds a fast sum above FAINT in the window there. The reduction
                    asks this over the whole scans, marks the hit `could` 0, and keeps nothing for it: the word is
                    the judge's first and final
    not_again       where, in a later scan on the target in order, the highest fast sum in the window is not above
                    STRONG, or the drift at its first channel is more than AGREE x k sixteenths from the hit's
    event           otherwise, with its strength in the first scan and in each later one
    unjudged        a hit that could be an event and kept nothing to judge it by, in a slice too full for FAST_LIMIT,
                    and each hit past the fast search's MOST, which the header's `beyond` counts and no row holds

A window is the steady judge's: NEAR fine channels and a SHARE of the drift times the time samples either side of
where the drift carries the hit, each product of floats one Python operation at a time. A fast hit drifts at least
3.625 channels a time sample, so none is still. The three searches' judge never reads a fast hit and this one never
reads a hit of the three.

What the judge refuses, raising Refused with a sentence and giving no answer: a fast product of more than FAST_LIMIT
bytes where the caller says its size; a header whose search, windows or floor are not this judge's; heads that are not
exactly fch1, foff, tsamp and tstart as 64-bit floats and on as true or false; a whitened value that is not a finite
number, which the header's `not_numbers` counts; a `beyond` that is not a whole number of 0 or more; a table
missing, of another type, or with a row outside the slice or out of order; and a hit whose judging reads a channel the
fast product does not speak for.

The answer:
    events    each fast event: its channel, frequency_mhz the middle of its level's channel in the first scan on the
              target to a hertz, drift_hz_s to a hundredth, level, and strength, lowest frequency first
    counts    hits, off_target_too, not_again and unjudged, of the slice's own hits, those past MOST among them
    planted   each planted line's fate: faint where no fast hit stands within the product's near of it in the first
              scan on the target, else an event where any of its hits is one, else unjudged where any of its hits
              is, else what became of the first, its strongest
"""
import bisect
import hashlib
import json
import os
import sys

import numpy as np

if int(np.__version__.split(".")[0]) < 2:
    raise SystemExit("judge/fast_judge.py needs numpy 2 or later: numpy 1 widens 32-bit floats another way")

STRONG = 6.4  # a fast hit, in the first scan on the target and in the later ones: the fast search's threshold
FAINT = 4.8  # enough, in a scan off the target, to say the thing is there too
NEAR = 24  # fine channels either side of where a drift carries a hit, before its uncertainty is added
SHARE = 0.25  # of the drift, times the time samples, added either side: the steady judge's
AGREE = 10  # sixteenths of a fine channel a time sample, times the hit's level: how near a later drift is
FAST_LIMIT = 200000  # bytes: the most a packed fast product is
SEARCH = {"levels": [2, 4, 8], "low": 29, "high": 58, "pad": 1, "threshold": STRONG, "keep_apart": 200, "most": 4000}
JUDGED_WITH = {"faint": FAINT, "near": NEAR, "share": SHARE, "agree": AGREE}
HEAD = ("fch1", "foff", "tsamp", "tstart", "on")
HIT = np.dtype([("group", "<u2"), ("channel", "<u4"), ("value", "<f4"), ("drift16", "<i2"), ("level", "u1"),
                ("kept", "u1"), ("could", "u1")])
COVER = np.dtype([("group", "<u2"), ("scan", "u1"), ("lo", "<u4"), ("hi", "<u4")])
RUN = np.dtype([("group", "<u2"), ("scan", "u1"), ("start", "<u4"), ("count", "<u4")])
PLANTED = np.dtype([("id", "<u2"), ("channel", "<f8"), ("drift", "<f4"), ("strength", "<f4")])
WANTED = {"fast_hits": HIT, "fast_cover": COVER, "fast_runs": RUN, "fast_values": np.dtype("<f4"),
          "fast_drifts": np.dtype("<i2"), "fast_levels": np.dtype("u1"), "fast_planted": PLANTED,
          "fast_windows": COVER}


class Refused(ValueError):
    """A fast product this judge does not answer for: the sentence says why."""


class Unread(Exception):
    """A read of channels the fast product does not speak for."""


class Kept:
    """One scan's fast sums or drifts as the fast product keeps them: the kept value where a run holds the channel,
    `low` where the product speaks for the channel and keeps nothing, and Unread where it does not speak for it."""

    def __init__(self, n, cover, starts, counts, begins, values, low):
        self.n, self.values, self.low = n, values, low
        self.lo, self.hi = [int(c) for c in cover["lo"]], [int(c) for c in cover["hi"]]
        self.starts, self.counts, self.begins = [int(s) for s in starts], counts, begins

    def __getitem__(self, key):
        lo, hi, _ = key.indices(self.n)
        out = np.full(max(0, hi - lo), self.low, dtype=self.values.dtype)
        if hi <= lo:
            return out
        j = bisect.bisect_right(self.lo, lo) - 1
        if j < 0 or self.hi[j] < hi:
            raise Unread(f"channels {lo} to {hi}")
        r = max(0, bisect.bisect_right(self.starts, lo) - 1)
        while r < len(self.starts) and self.starts[r] < hi:
            a, b = max(lo, self.starts[r]), min(hi, self.starts[r] + int(self.counts[r]))
            if b > a:
                at = int(self.begins[r]) + a - self.starts[r]
                out[a - lo:b - lo] = self.values[at:at + b - a]
            r += 1
        return out


def steps_to(heads, first, i):
    return (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]


def window(heads, first, i, start, k, d16, n):
    """The fine channels of scan i that a fast hit at level channel `start` of level k, drifting d16 sixteenths, is
    looked for in: the steady judge's window, about the middle of the hit's level channel."""
    steps = steps_to(heads, first, i)
    d = d16 / 16.0
    p = int(round(start + (k - 1) / 2.0 + d * steps))
    w = int(NEAR + SHARE * abs(d) * abs(steps))
    return max(0, p - w), min(n, max(0, p + w + 1))


def fast_fate(found, heads, c, k, d16, n):
    """What becomes of a hit that could be an event: (fate, its strength in each later scan). `found(i)` is scan
    i's fast sums and drifts as (best, drift16), each read by a slice of channels."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first, start = on[0], c - c % k
    for i in off:
        lo, hi = window(heads, first, i, start, k, d16, n)
        if hi > lo and float(found(i)[0][lo:hi].max()) > FAINT:
            return "off_target_too", None
    again = []
    for i in on[1:]:
        lo, hi = window(heads, first, i, start, k, d16, n)
        if hi <= lo:
            return "not_again", None
        best = found(i)[0][lo:hi]
        j = int(np.argmax(best))
        if float(best[j]) > STRONG and abs(int(found(i)[1][lo + j:lo + j + 1][0]) - d16) <= AGREE * k:
            again.append(float(best[j]))
        else:
            return "not_again", None
    return "event", again


def refused(header, tables, size=None):
    """Why this judge cannot read a fast product, or nothing."""
    if not isinstance(header, dict) or header.get("what") != "second-listen fast product 1":
        return "this is not a fast product of reduce/fast_reduce.py"
    if size is not None and size > FAST_LIMIT:
        return f"the fast product is {size} bytes, over the limit of {FAST_LIMIT}"
    if header.get("limit") != FAST_LIMIT:
        return f"the fast product says its limit is {header.get('limit')}, and one is at most {FAST_LIMIT} bytes"
    if header.get("search") != SEARCH:
        return "the fast product's hits were found with another fast search than this judge's"
    if header.get("judged_with") != JUDGED_WITH or header.get("floor") != FAINT:
        return "the fast product's windows were cut or kept with other values than this judge's"
    if header.get("not_numbers") != 0:
        return f"{header.get('not_numbers')} of the slice's whitened values are not finite numbers"
    if type(header.get("beyond")) is not int or header["beyond"] < 0:
        return f"the fast product says {header.get('beyond')!r} hits are beyond its rows, and that is a whole number"
    heads = header.get("heads")
    if not isinstance(heads, list) or not heads or not all(
            isinstance(h, dict) and sorted(h) == sorted(HEAD) and type(h["on"]) is bool
            and all(type(h[k]) is float for k in HEAD[:4]) for h in heads) or not any(h["on"] for h in heads):
        return "the fast product's heads are not exactly fch1, foff, tsamp, tstart and on, with a scan on the target"
    n = header.get("channels")
    if type(n) is not int or n < 1:
        return "the fast product does not say its channels"
    for name, dtype in WANTED.items():
        if name not in tables:
            return f"the fast product has no table {name}"
        if tables[name].dtype != dtype or tables[name].ndim != 1:
            return f"the fast product's table {name} is not of the type the reduction writes it in, {dtype}"
    runs, cover, hits = tables["fast_runs"], tables["fast_cover"], tables["fast_hits"]
    total = int(runs["count"].astype(np.int64).sum())
    if not total == len(tables["fast_values"]) == len(tables["fast_drifts"]) == len(tables["fast_levels"]):
        return "fast_values, fast_drifts and fast_levels are not as long as fast_runs says"
    groups = len(tables["fast_planted"])
    if len(hits) and (int(hits["group"].max()) > groups or int(hits["channel"].max()) >= n
                      or not set(int(v) for v in hits["level"]) <= {2, 4, 8}):
        return "fast_hits holds a hit of no planted line, outside the slice or of no level"
    for word, rows, lo, hi in (("fast_cover", cover, cover["lo"].astype(np.int64), cover["hi"].astype(np.int64)),
                               ("fast_runs", runs, runs["start"].astype(np.int64),
                                runs["start"].astype(np.int64) + runs["count"])):
        if not len(rows):
            continue
        where = rows["group"].astype(np.int64) * 256 + rows["scan"]
        if int(rows["group"].max()) > groups or int(rows["scan"].max()) >= len(heads) or (hi <= lo).any() \
                or int(hi.max()) > n:
            return f"{word} holds a row outside the slice or of no channels"
        if not ((np.diff(where) > 0) | ((np.diff(where) == 0) & (lo[1:] >= hi[:-1]))).all():
            return f"{word} is not in the order of its groups, scans and channels"
    return None


def scans_of(header, tables):
    """`found(group, i)`: scan i's fast sums and drifts as the group reads them, a planted line's window where it has
    one and the slice's own sums elsewhere."""
    n, kept = header["channels"], {}
    cover, runs = tables["fast_cover"], tables["fast_runs"]
    begins = np.cumsum(runs["count"], dtype=np.int64) - runs["count"]
    for group, i in sorted({(int(g), int(i)) for g, i in zip(cover["group"], cover["scan"])}):
        c = cover[(cover["group"] == group) & (cover["scan"] == i)]
        r = (runs["group"] == group) & (runs["scan"] == i)
        parts = (n, c, runs["start"][r], runs["count"][r], begins[r])
        kept[(group, i)] = (Kept(*parts, tables["fast_values"], -np.inf), Kept(*parts, tables["fast_drifts"], 0))
    nothing = Kept(n, np.zeros(0, dtype=COVER), [], [], [], np.zeros(0, dtype="<f4"), -np.inf)
    windows = {(int(w["group"]), int(w["scan"])) for w in tables["fast_windows"]}

    def found(group, i):
        g = group if (group, i) in windows else 0
        return kept.get((g, i), (nothing, nothing))

    return found


def fast_judge(header, tables, size=None):
    """The fast answer for a slice from its fast product, `size` its packed length where the caller has it."""
    try:
        why = refused(header, tables, size)
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        why = f"the fast product's header is not laid out as the reduction lays it out: {e!r}"
    if why:
        raise Refused(why)
    n, heads = header["channels"], header["heads"]
    found = scans_of(header, tables)
    first = next(h for h in heads if h["on"])
    hits = tables["fast_hits"]

    def fate_of(row):
        """A hit's fate and its strength in each later scan."""
        if not row["could"]:
            return "off_target_too", None
        if not row["kept"]:
            return "unjudged", None
        g = int(row["group"])
        try:
            return fast_fate(lambda i: found(g, i), heads, int(row["channel"]), int(row["level"]),
                             int(row["drift16"]), n)
        except Unread as e:
            raise Refused(f"the fast hit at channel {int(row['channel'])} of group {g} is judged by reading "
                          f"{e}, which the fast product does not hold")

    beyond = header["beyond"]  # the slice's hits past MOST: each a hit with nothing kept to judge it by
    counts = {"hits": beyond, "off_target_too": 0, "not_again": 0, "unjudged": beyond}
    events = []
    for row in hits[hits["group"] == 0]:
        counts["hits"] += 1
        fate, again = fate_of(row)
        if fate != "event":
            counts[fate] += 1
            continue
        c, k = int(row["channel"]), int(row["level"])
        start = c - c % k
        events.append({"channel": c, "frequency_mhz": round(first["fch1"] + first["foff"] * (start + (k - 1) / 2.0), 6),
                       "drift_hz_s": round(int(row["drift16"]) / 16.0 * first["foff"] * 1e6 / first["tsamp"], 2),
                       "level": k, "strength": [round(float(row["value"]), 1)] + [round(a, 1) for a in again]})
    events.sort(key=lambda e: (e["frequency_mhz"], e["channel"]))
    hz = first["foff"] * 1e6 / first["tsamp"]
    planted = []
    for g, row in enumerate(tables["fast_planted"], 1):
        mine = hits[hits["group"] == g]
        fates = [fate_of(h)[0] for h in mine]
        fate = "faint" if not fates else "event" if "event" in fates else "unjudged" if "unjudged" in fates \
            else fates[0]
        planted.append({"id": int(row["id"]), "channel": float(row["channel"]),
                        "drift_hz_s": round(float(row["drift"]) * hz, 4), "strength": float(row["strength"]),
                        "fate": fate, "sum": round(float(mine[0]["value"]), 1) if len(mine) else None})
    return {"events": events, "counts": counts, "planted": planted}


def named():
    """The fast judge's name: the hash of this file, with a line's ending read as a line feed."""
    with open(os.path.abspath(__file__), "rb") as f:
        return "sha256:" + hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


if __name__ == "__main__":
    if sys.argv[1:] == ["--name"]:
        print(named())
        sys.exit(0)
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reduce"))
    import packed

    with open(sys.argv[1], "rb") as f:
        data = f.read()
    try:
        answer = fast_judge(*packed.unpack(data), size=len(data))
    except ValueError as e:
        raise SystemExit(f"judge/fast_judge.py: {e}")
    print(json.dumps({"fast_judge": named(), "fast_product": packed.name(data), **answer}, separators=(",", ":")))
