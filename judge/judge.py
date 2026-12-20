"""Judges a slice's product: which hits of the first scan on the target are events, and what became of the rest.

    python3 judge/judge.py <packed product file>    prints the answer as one line of JSON
    python3 judge/judge.py --name                   prints the judge's name: the hash of this file

    judge(header, tables, size=None) -> answer, where size is the packed product's length in bytes

A pure function of the product reduce/reduce.py makes: it reads no file, no network, no clock and no environment, so
a change to the judging reads no slice again. The rules are the live step's, `judged` in slice/cadence.py, to the
letter: the same hits in the same order, the same arithmetic on the same values, so the same events and counts.
judge/equal_test.py holds it to that. The constants below are the live judge's; the next judge is a change to this
one file, and its name changes with it.

The product keeps the searches' sums only around the hits and only above a floor. `Kept` gives them back as the
live judge reads them, with -inf where a channel stood at or under the floor, and refuses a read of a channel the
product does not speak for: reduce/reduce.py says why no rule here can tell the difference. One read is not a read
of sums: whether a plain place is the line itself is answered from fresh_plain, the highest plain sum that is new at
its place, which the reduction made with this file's SKIRT, STANDS, WIDE, STILL and JITTER. A product made with
others is refused. The product keeps each sum exactly, in the narrowest type that holds it (STORED), and `Kept`
gives each back in the type its search made it in (MADE), so the judge reads the live judge's values to the last
bit and does its arithmetic on them in the live judge's types.

What the judge refuses, raising Refused with a sentence and giving no answer: a product of more than LIMIT bytes,
reckoned as reduce/packed.py packs it (`packed_length`), and a size from the caller that is not that length; a
header whose limit, thresholds, floors, cuts, marks or fresh_plain are not this judge's; a head that is not exactly
fch1, foff, tsamp and tstart as 64-bit floats and on as true or false, or whose values are not finite, whose foff is
0, or whose tsamp or tstart is outside TSAMP or TSTART; a sum that is not a number anywhere in the slice
(`not_numbers` above 0), since such a slice is not promised to judge as the live step does; a table missing by
name, of another type or shape than the reduction writes, or a run, a cover or a hit outside the slice or out of
order; a planted table that is not reduce/inject.py's `plan` for the header's samples, heads and channels, so the
ladder is the code's and not the maker's word; a product that leaves a hit of the slice without its windows and is
not full (below); a curved or blinking hit that kept its windows whose own value is not the value its run in the
first scan on the target holds at its channel; and a hit whose judging reads something the product does not hold.
So where the judge answers, `unread` is 0.

Full. The reduction leaves a hit without its windows only where keeping them would take the product over LIMIT
(reduce/reduce.py keeps as many hits' windows as fit, in its order). So where a hit of the slice is left without,
the product is to be within one hit's windows of LIMIT: `room` reckons the most bytes those can be from the reads
`needs` in reduce/reduce.py lists for a hit, each at its widest and kept at its worst, a run for every other channel.
For the scans of a real cadence that is about 105,000 bytes, where the windows of one hit in a full band take some
fifteen thousand. A product further under LIMIT than that is refused. This holds a maker who marks an event's hit
as never an event, and keeps nothing of it, to a product near the limit; one who pads a product to near the limit
with rows this judge does not read is not caught here: audit/audit.py checks the hits of the slice left without
their windows against the archive, their mark `could` among it, all of them where they are few.

A slice too full for its product leaves hits without their windows, and the reduction, which held the whole scans,
marks each such hit: `could` is 0 where the live judge's own rules say it can never be an event, since it is a burst
or something stands off the target where the judge would look, and 1 where it still could be one. This judge counts
a place whose word is a hit marked 0 as `crowded`: the live judge counts it still, wide or off_target_too, none of
which a later search may judge again, so it is treated here as final and no event hides behind it. A place whose
word is a hit marked 1 is `unjudged`: the live judge may have made it an event and the product cannot say. A later
search's hit at a place that is unjudged, or beside one, is not judged either, since what the live judge does with
it rests on the fate that is not known, and where that leaves an open place's fate unknown the place is counted
unjudged too. So where `unjudged` is 0 the events are the live step's, whatever `crowded` is; where it is not, the
events given are still events of the live step, and there may be more. The marks were made with this file's FAINT,
SEEN, STILL, NEAR, WIDE and WIDER, the header's `marked_with`, and a product marked with others is refused.

The answer:
    events    the live step's list: frequency_mhz, drift_hz_s, kind and strength of each, lowest frequency first
    counts    hits, still, wide, off_target_too and not_again as the live step counts them, and two more. crowded:
              the places never an event whose fate among still, wide and off_target_too the product does not tell
              apart; each of those three is the live step's count less its share of crowded. unjudged: the places
              that could have been events and that the product kept nothing to judge by. Both count places, as
              `hits` does: they are not the header's `without_windows`, which counts the hits of the three lists
              left without windows, several of which may stand at one place
    unread    hits whose judging asked for something the product does not hold: always 0, since the judge raises
              where it would not be
    planted   each planted line's fate by the same rules: faint where no search's hit stands at it in the first
              scan on the target, else an event where any of its hits is one, else unjudged where any of its
              places is, else what became of its strongest hit, which may be crowded
"""
import bisect
import hashlib
import json
import os
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d

if int(np.__version__.split(".")[0]) < 2:
    raise SystemExit("judge/judge.py needs numpy 2 or later: numpy 1 widens 32-bit floats another way")

try:  # the ladder the planted table is held to: reduce/inject.py, in the reduction's name
    import inject
except ImportError:
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reduce"))
    import inject

KINDS = ("steady", "curved", "blinking")
THRESHOLD = {"steady": 6.6, "curved": 6.2, "blinking": 7.0}  # each search's own, a sum's height that is a hit
KEEP_APART = {"steady": 200, "curved": 200, "blinking": 200}  # each search's own, channels between two hits
STRONG = THRESHOLD["steady"]  # a steady hit, in the first scan on the target and in the later ones
FAINT = THRESHOLD["steady"] - 1.6  # enough, in a scan off the target, to say the thing is there too
BELOW = 1.6  # how far under a search's threshold something counts as there, where it is looked for in a narrow place
SEEN = {"steady": 1.6, "curved": 0.8, "blinking": 1.6}  # how far under, anywhere within WIDE, off the target
STILL = 0.105  # channels a time sample: a drift under this is no drift
NEAR = 24  # channels either side of where a drift carries a hit to, before its uncertainty is added
WIDE = 300  # channels either side of a curved or blinking hit that it is looked for in the other scans
JITTER = 2  # channels a curved or blinking search may place the same line apart, from one scan to the next
REACH = 4  # channels either side of a curved or blinking hit that its line is looked for with no drift
SKIRT = 0.5  # a thing under this share of another's height, at the other's place, is its skirt or nothing of it
STANDS = 3.5  # a plain sum's height, in units of its noise, that says something stands at a channel named beforehand
WIDER = 64  # channels: a box many times wider than any track of the searches smears a narrow line across
MOST = 400  # hits of the first scan that are followed, for each search
AGREES = 0.6  # channels a time sample: how near a later steady hit's drift is to the first's, to be the hit again
FATES = ("still", "wide", "off_target_too", "not_again", "crowded", "unjudged")
LIMIT = 1000000  # bytes: the most a packed product is
MOST_DRIFT = 3.7  # channels a time sample: the steady search's largest drift, MOST_DRIFT_CH in search/steady.py
HEADER_SLACK = 1000  # bytes a header can grow by when one more hit keeps its windows: its counts and table offsets
MAGIC = b"second-listen packed 1\n"  # reduce/packed.py's, which the packed length below counts
TSTART = (40000.0, 100000.0)  # a sane start, as a modified Julian date: from 1968 to 2132
TSAMP = (1e-6, 1e6)  # a sane time sample, in seconds
CUT_WITH = {"still": STILL, "near": NEAR, "wide": WIDE, "jitter": JITTER, "reach": REACH, "wider": WIDER}
HEAD = ("fch1", "foff", "tsamp", "tstart", "on")
# The type each search makes its sums in, which the judge reads them in, and the type each table of them is kept in.
MADE = {"steady": "<f8", "curved": "<f8", "blinking": "<f8", "wide": "<f4", "plain": "<f4"}
VALUES = {"steady": "<f4", "curved": "<f4", "blinking": "<f8", "wide": "<f4", "plain": "<f4"}
HIT = np.dtype([("group", "<u2"), ("channel", "<u4"), ("value", "<f8"), ("drift", "<f4"), ("kept", "u1"),
                ("could", "u1")])
COVER = np.dtype([("group", "<u2"), ("scan", "u1"), ("lo", "<u4"), ("hi", "<u4")])
RUN = np.dtype([("group", "<u2"), ("scan", "u1"), ("start", "<u4"), ("count", "<u4")])
PLANTED = np.dtype([("id", "<u2"), ("channel", "<f8"), ("drift", "<f4"), ("strength", "<f4")])


class Refused(ValueError):
    """A product this judge does not answer for: the sentence says why."""


class Unread(Exception):
    """A read of channels the product does not speak for."""


class Kept:
    """One scan's values of one kind as the product keeps them, read as the live judge reads an array: the kept
    value where a run holds the channel, -inf where the product speaks for the channel and keeps nothing, and
    Unread where it does not speak for it."""

    def __init__(self, n, cover, starts, counts, begins, values, made=np.float32):
        self.n, self.values, self.made = n, values, np.dtype(made)
        self.lo, self.hi = [int(c) for c in cover["lo"]], [int(c) for c in cover["hi"]]
        self.starts, self.counts, self.begins = [int(s) for s in starts], counts, begins

    def __len__(self):
        return self.n

    def __getitem__(self, key):
        if not isinstance(key, slice):
            return self[int(key):int(key) + 1][0]
        lo, hi, _ = key.indices(self.n)
        out = np.full(max(0, hi - lo), -np.inf, dtype=self.made)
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


def best_of(found, kind):
    """A scan's best sums for one search."""
    return found[kind][0] if kind == "steady" else found[kind]


def seen(found, lo, hi):
    """Whether any of the three searches holds something between channels lo and hi of a scan, a window as wide as
    WIDE spans: above the height its own noise reaches there about one time in a hundred."""
    for kind in KINDS:
        if hi > lo and float(best_of(found, kind)[lo:hi].max()) > THRESHOLD[kind] - SEEN[kind]:
            return True
    return False


def narrow(heads, on, i):
    """How many channels either side of a hit's place a line that has not moved may stand in a later scan: what a
    drift under STILL would carry it by then, and JITTER channels more."""
    steps = (heads[i]["tstart"] - heads[on[0]]["tstart"]) * 86400.0 / heads[on[0]]["tsamp"]
    return int(STILL * abs(steps)) + JITTER


def fresh(values, before, lo, hi, w, least):
    """For each channel from lo to hi of a later scan, whether what stands there is new at its place: the first scan
    held nothing within w channels of it that stood SKIRT as high, or what it held was under `least`, the height
    that says something stands in so narrow a place and not noise."""
    n = len(before)
    a, b = max(0, lo - w), min(n, hi + w)
    was = maximum_filter1d(before[a:b], 2 * w + 1, mode="nearest")[lo - a:hi - a]
    return was < np.maximum(SKIRT * values[lo:hi], least)


def burst(found, kind, lo, hi):
    """For each channel from lo to hi of a scan, whether what a curved or blinking search holds there is a burst
    wider than a line: the scan stands higher in a box WIDER channels wide that holds the channel, over three time
    samples, than in the search's own sum at it."""
    n = len(found["wide"])
    a, b = max(0, lo - WIDER // 2), min(n, hi + WIDER // 2)
    around = maximum_filter1d(found["wide"][a:b], WIDER + 1, mode="nearest")[lo - a:hi - a]
    return around > best_of(found, kind)[lo:hi]


def stays(found, heads, on, c, kind, tops):
    """Whether a curved or blinking hit at channel c of the first scan on the target has not moved by the later
    scans on the target, asked the live judge's two ways. `tops` is the hit's row of fresh_plain: for each later
    scan, the highest plain sum within WIDE of the hit that is new at its place."""
    first, later, n = on[0], on[1:], len(best_of(found[on[0]], kind))
    if not later:
        return False
    lo_w, hi_w = max(0, c - WIDE), min(n, c + WIDE + 1)

    def itself(i, here, values, before, least):
        new = fresh(values, before, lo_w, hi_w, narrow(heads, on, i), least)
        return not bool((new & (values[lo_w:hi_w] * SKIRT > here)).any())

    def held(i):
        w, least = narrow(heads, on, i), THRESHOLD[kind] - BELOW
        best = best_of(found[i], kind)
        here = float(best[max(0, c - w):min(n, c + w + 1)].max())
        return here > least and itself(i, here, best, best_of(found[first], kind), least)

    if all(held(i) for i in later):
        return True
    lo, hi = max(0, c - REACH), min(n, c + REACH + 1)
    k = lo + int(np.argmax(found[first]["plain"][lo:hi]))
    there = []
    for t, i in enumerate(later):
        here = float(found[i]["plain"][max(0, k - 1):k + 2].max())
        # The live judge's `itself` over the plain sums: something new at its place stands more than twice as high.
        if bool(np.float32(tops[t]) * np.float32(SKIRT) > np.float32(here)):
            return False
        there.append(here)
    return bool(sum(there) / np.sqrt(len(there)) > FAINT)


def again_in(found, heads, on, c, kind, i):
    """The strongest thing the same search holds within WIDE of a curved or blinking hit in a later scan on the
    target that can be the hit found again: at the hit's own place, or new at its place, and a line there and no
    burst."""
    best = best_of(found[i], kind)
    n, w = len(best), narrow(heads, on, i)
    lo, hi = max(0, c - WIDE), min(n, c + WIDE + 1)
    own = np.abs(np.arange(lo, hi) - c) <= w
    may = own | fresh(best, best_of(found[on[0]], kind), lo, hi, w, THRESHOLD[kind] - BELOW)
    may &= ~burst(found[i], kind, lo, hi)
    return float(best[lo:hi][may].max()) if may.any() else float("-inf")


def judged(found, heads, hits, tops, n):
    """The events among one group's hits, the counts of what was left out and why, and each hit's place with its
    fate: the live judge's loop, with each hit's own sum and drift taken from its row. `hits` is each search's rows
    in the live judge's order and `tops` each search's rows of fresh_plain beside them."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first = on[0]
    h = heads[first]
    out, counts, unread = [], {"hits": 0, **{fate: 0 for fate in FATES}}, 0
    places = []  # each hit of the first scan: its channel, what became of it, and the search that said so

    def steady_fate(c, d):
        if abs(d) < STILL:
            return "still", None

        def window(i):
            steps = (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]
            p = int(round(c + d * steps))
            w = int(NEAR + 0.25 * abs(d) * abs(steps))
            return max(0, p - w), min(n, p + w + 1)

        if any(float(found[i]["steady"][0][slice(*window(i))].max(initial=-np.inf)) > FAINT for i in off):
            return "off_target_too", None
        again = []
        for i in on[1:]:
            lo, hi = window(i)
            if hi <= lo:
                break
            k = lo + int(np.argmax(found[i]["steady"][0][lo:hi]))
            if float(found[i]["steady"][0][k]) > STRONG and abs(float(found[i]["steady"][1][k]) - d) < AGREES:
                again.append(float(found[i]["steady"][0][k]))
        if len(again) < len(on) - 1:
            return "not_again", None
        return "event", again

    def other_fate(c, kind, top):
        if stays(found, heads, on, c, kind, top):
            return "still", None
        if bool(burst(found[first], kind, c, c + 1)[0]):
            return "wide", None
        lo, hi = max(0, c - WIDE), min(n, c + WIDE + 1)
        if any(seen(found[i], lo, hi) for i in off):
            return "off_target_too", None
        again = [again_in(found, heads, on, c, kind, i) for i in on[1:]]
        if not all(a > THRESHOLD[kind] for a in again):
            return "not_again", None
        return "event", again

    def fate_of(row, kind, top):
        """A hit's fate by its search's rule. Where the product kept nothing to judge it by, it is crowded where the
        reduction marked it as never an event and unjudged where it could have been one."""
        if not row["kept"]:
            return ("unjudged" if row["could"] else "crowded"), None
        if kind == "steady":
            fate, again = steady_fate(int(row["channel"]), float(row["drift"]))
        else:
            fate, again = other_fate(int(row["channel"]), kind, top)
        if not row["could"] and fate in ("event", "not_again"):
            raise ValueError("the product marks a hit as never an event, and what it keeps of the hit says otherwise")
        return fate, again

    for kind in KINDS:
        for r, row in enumerate(hits[kind]):
            c = int(row["channel"])
            top = tops[kind][r] if kind != "steady" else None
            near = [p for p in places if abs(c - p["c"]) <= KEEP_APART[kind]] if kind != "steady" else []
            try:
                if near:
                    # The same signal as a hit of a search before it. It is judged again only where that search left
                    # it open: the steady search's word that it does not drift, or any search's that it was not
                    # found again. A crowded place is one of still, wide and off_target_too by a search that is the
                    # last word, and an unjudged one is not known: neither is open, and each stays as it is.
                    p = min(near, key=lambda q: abs(c - q["c"]))
                    left_open = p["fate"] == "not_again" or (p["fate"] == "still" and p["kind"] == "steady")
                    if not left_open or any(q["fate"] == "event" for q in near):
                        continue
                    if any(q["fate"] == "unjudged" for q in near):
                        # The live judge takes this hit up only where no place near it is an event, and one of them
                        # is not known. So what became of the open place is not known either.
                        counts[p["fate"]] -= 1
                        counts["unjudged"] += 1
                        p["fate"] = "unjudged"
                        continue
                    fate, again = fate_of(row, kind, top)
                    counts[p["fate"]] -= 1
                    p["fate"], p["kind"], p["value"] = fate, kind, float(row["value"])
                else:
                    fate, again = fate_of(row, kind, top)
                    places.append({"c": c, "fate": fate, "kind": kind, "value": float(row["value"])})
                    counts["hits"] += 1
            except Unread:
                unread += 1
                continue
            if fate == "event":
                out.append({"frequency_mhz": round(h["fch1"] + h["foff"] * c, 6),
                            "drift_hz_s": round(float(row["drift"]) * h["foff"] * 1e6 / h["tsamp"], 2), "kind": kind,
                            "strength": [round(float(row["value"]), 1)] + [round(a, 1) for a in again]})
            else:
                counts[fate] += 1

    out.sort(key=lambda e: e["frequency_mhz"])
    return out, counts, places, unread


def refused_tables(header, tables):
    """Why a product's tables cannot be read rightly, or nothing: each is there by name, of the reduction's type and
    shape, and its rows within the slice and in the order the judge reads them in."""
    n, later = header["channels"], sum(1 for h in header["heads"] if h["on"]) - 1
    wanted = {"planted": PLANTED, "windows": COVER, "drifts/steady": np.dtype("<f4")}
    for what in KINDS + ("wide", "plain"):
        wanted.update({f"cover/{what}": COVER, f"runs/{what}": RUN, f"values/{what}": np.dtype(VALUES[what])})
    for kind in KINDS:
        wanted[f"hits/{kind}"] = HIT
        if kind != "steady":
            wanted[f"fresh_plain/{kind}"] = np.dtype("<f4")
    for name, dtype in wanted.items():
        if name not in tables:
            return f"the product has no table {name}"
        if tables[name].dtype != dtype or tables[name].ndim != (2 if name.startswith("fresh_plain/") else 1):
            return f"the product's table {name} is not of the type the reduction writes it in, {dtype}"
    groups = len(tables["planted"])
    for kind in KINDS:
        rows = tables[f"hits/{kind}"]
        if len(rows) and (int(rows["group"].max()) > groups or int(rows["channel"].max()) >= n):
            return f"hits/{kind} holds a hit of no planted line or outside the slice"
        if kind != "steady" and tables[f"fresh_plain/{kind}"].shape != (len(rows), later):
            return f"fresh_plain/{kind} is not a row a hit and a number for each later scan on the target"
    for what in KINDS + ("wide", "plain"):
        cover, runs = tables[f"cover/{what}"], tables[f"runs/{what}"]
        if int(runs["count"].astype(np.int64).sum()) != len(tables[f"values/{what}"]):
            return f"values/{what} is not as long as its runs"
        ends = runs["start"].astype(np.int64) + runs["count"]
        for rows, lo, hi, word in ((cover, cover["lo"].astype(np.int64), cover["hi"].astype(np.int64), "cover"),
                                   (runs, runs["start"].astype(np.int64), ends, "runs")):
            if not len(rows):
                continue
            where = rows["group"].astype(np.int64) * 256 + rows["scan"]
            if int(rows["group"].max()) > groups or int(rows["scan"].max()) >= len(header["heads"]) \
                    or (hi <= lo).any() or int(hi.max()) > n:
                return f"{word}/{what} holds a row outside the slice or of no channels"
            if not ((np.diff(where) > 0) | ((np.diff(where) == 0) & (lo[1:] >= hi[:-1]))).all():
                return f"{word}/{what} is not in the order of its groups, scans and channels"
    if len(tables["drifts/steady"]) != len(tables["values/steady"]):
        return "drifts/steady is not as long as values/steady"
    samples = (header.get("meta") or {}).get("samples")
    plan = inject.plan(samples, header["heads"], n) if samples else []
    if tables["planted"].tobytes() != (np.array(plan, dtype=PLANTED) if len(plan) else np.zeros(0, PLANTED)).tobytes():
        return "the planted table is not reduce/inject.py's plan for the product's samples, heads and channels"
    return None


def packed_length(header, tables):
    """The length reduce/packed.py's pack gives a header and its tables: MAGIC, four bytes, the header as JSON with
    where each table is, then the tables' bytes."""
    said, at = [], 0
    for key in sorted(tables):
        dtype = tables[key].dtype
        descr = [list(f) for f in dtype.descr] if dtype.fields else dtype.str
        said.append([key, descr, list(tables[key].shape), at, tables[key].nbytes])
        at += tables[key].nbytes
    text = json.dumps({**header, "tables": said}, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return len(MAGIC) + 4 + len(text.encode()) + at


def kept_most(what, channels):
    """The most bytes the reduction keeps of one read of `channels` channels of one kind: its cover row, a run for
    every other channel at most, since two runs stand apart by a channel at or under the floor (plain, kept whole,
    is one run), and each channel's value, with the steady search's drift beside it."""
    runs = 1 if what == "plain" else (channels + 1) // 2
    value = np.dtype(VALUES[what]).itemsize + (4 if what == "steady" else 0)
    return COVER.itemsize + RUN.itemsize * runs + channels * value


def room(heads, n):
    """The most bytes the windows of one hit of the slice add to a product: the reads reduce/reduce.py's `needs`
    lists for it, each at its widest, kept at kept_most, and HEADER_SLACK. A curved or blinking hit reads its own
    search within WIDE and narrow of it in each scan on the target, the wide sums WIDER further, the plain ones
    REACH, and the three searches within WIDE of it in each scan off the target; a steady hit reads, in each other
    scan, NEAR and a quarter of how far its drift, at most MOST_DRIFT, carries it. Not counted: a steady hit near the
    slice's first channel whose window numpy reads from the far end of a scan (reduce/reduce.py, the oddity kept)."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first, later = on[0], on[1:]
    most = 0
    for kind in ("curved", "blinking"):
        w = max([narrow(heads, on, i) for i in later], default=0)
        reads = [(kind, 2 * WIDE + 1 + 2 * w), ("wide", WIDER + 1), ("plain", 2 * REACH + 1)]
        for i in later:
            reads += [(kind, 2 * max(WIDE, narrow(heads, on, i)) + 1), ("wide", 2 * WIDE + 1 + WIDER),
                      ("plain", 2 * REACH + 3)]
        reads += [(k, 2 * WIDE + 1) for i in off for k in KINDS]
        most = max(most, sum(kept_most(what, min(c, n)) for what, c in reads))
    steps = [(heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"] for i in off + later]
    most = max(most, sum(kept_most("steady", min(2 * int(NEAR + 0.25 * MOST_DRIFT * abs(s)) + 1, n)) for s in steps))
    return most + HEADER_SLACK


def refused_full(header, tables, size):
    """Why a product that leaves a hit of the slice without its windows is not one the reduction makes, or nothing.
    The reduction leaves a hit without its windows only where keeping them would take the product over LIMIT, so
    such a product is within `room` of LIMIT."""
    left = sum(int(((t["group"] == 0) & (t["kept"] == 0)).sum()) for t in (tables[f"hits/{k}"] for k in KINDS))
    if left and size <= LIMIT - room(header["heads"], header["channels"]):
        return (f"the product leaves {left} of the slice's hits without their windows and is {size} bytes, further "
                f"under the limit of {LIMIT} than the {room(header['heads'], header['channels'])} bytes one hit's "
                "windows can take: the reduction keeps every hit's windows where they fit")
    return None


def refused(header, tables=None, size=None):
    """Why this judge cannot read a product, or nothing: the product's searches, floors, cuts, marks and fresh_plain
    are to be the ones the rules here were written against, its heads what the judge reads, its sums all numbers,
    its size within the limit where the caller says it, and its tables, where they are handed in, laid out as the
    reduction lays them out."""
    if not isinstance(header, dict) or header.get("what") != "second-listen product 1":
        return "this is not a product of reduce/reduce.py"
    if size is not None and size > LIMIT:
        return f"the product is {size} bytes, over the limit of {LIMIT}"
    if header.get("limit") != LIMIT:
        return f"the product says its limit is {header.get('limit')}, and a product is at most {LIMIT} bytes"
    if header.get("not_numbers") != 0:
        return (f"{header.get('not_numbers')} of the slice's sums are not numbers, and a slice with any is not "
                "promised to judge as the live step does")
    heads = header.get("heads")
    if not isinstance(heads, list) or not heads or not all(
            isinstance(h, dict) and sorted(h) == sorted(HEAD) and type(h["on"]) is bool
            and all(type(h[k]) is float for k in HEAD[:4]) for h in heads) or not any(h["on"] for h in heads):
        return "the product's heads are not exactly fch1, foff, tsamp, tstart and on, with a scan on the target"
    for i, h in enumerate(heads):
        if not all(np.isfinite(h[k]) for k in HEAD[:4]) or h["foff"] == 0:
            return f"scan {i}'s head holds a value that is not a finite number, or a foff of 0"
        if not TSAMP[0] < h["tsamp"] < TSAMP[1] or not TSTART[0] < h["tstart"] < TSTART[1]:
            return (f"scan {i}'s tsamp {h['tsamp']} or tstart {h['tstart']} is outside the sane range: a time "
                    f"sample of {TSAMP[0]} to {TSAMP[1]} seconds and a start of MJD {TSTART[0]} to {TSTART[1]}")
    if type(header.get("channels")) is not int or header["channels"] < 1:
        return "the product does not say its channels"
    if header.get("cut_with") != CUT_WITH:
        return "the product's windows were cut with other values than this judge's"
    searches = {k: {"threshold": THRESHOLD[k], "keep_apart": KEEP_APART[k]} for k in KINDS}
    if header["searches"] != searches or header["most"] != MOST:
        return "the product's hits were listed with other thresholds than this judge's"
    if header["fresh_plain"] != {"skirt": SKIRT, "stands": STANDS, "wide": WIDE, "still": STILL, "jitter": JITTER}:
        return "the product's fresh_plain was made with other values than this judge's"
    if header.get("marked_with") != {"faint": FAINT, "seen": SEEN, "still": STILL, "near": NEAR, "wide": WIDE,
                                     "wider": WIDER}:
        return "the product's hits were marked as ones that can or cannot be events with other values than this judge's"
    floors = header["floors"]
    least = {"steady": min(FAINT, THRESHOLD["steady"] - SEEN["steady"]),
             "curved": min(THRESHOLD["curved"] - BELOW, THRESHOLD["curved"] - SEEN["curved"]),
             "blinking": min(THRESHOLD["blinking"] - BELOW, THRESHOLD["blinking"] - SEEN["blinking"]),
             "wide": min(THRESHOLD["curved"], THRESHOLD["blinking"])}
    if floors["plain"] is not None or any(not floors[k] < least[k] for k in least):
        return "the product's floors are not under every height this judge holds a sum against"
    if tables is None:
        return None
    return refused_tables(header, tables) or (refused_full(header, tables, size) if size is not None else None)


def scans_of(header, tables):
    """The sums of each group and scan as the product keeps them: `found(group, i)` is a scan as the live judge
    reads one, a planted line's window where it has one and the slice's own sums elsewhere."""
    n, kept = header["channels"], {}
    for what in KINDS + ("wide", "plain"):
        cover, runs = tables[f"cover/{what}"], tables[f"runs/{what}"]
        begins = np.cumsum(runs["count"], dtype=np.int64) - runs["count"]
        for group, i in sorted({(int(g), int(i)) for g, i in zip(cover["group"], cover["scan"])}):
            c = cover[(cover["group"] == group) & (cover["scan"] == i)]
            r = (runs["group"] == group) & (runs["scan"] == i)
            parts = (n, c, runs["start"][r], runs["count"][r], begins[r])
            kept[(what, group, i)] = Kept(*parts, tables[f"values/{what}"], MADE[what])
            if what == "steady":
                kept[("drift", group, i)] = Kept(*parts, tables["drifts/steady"])
    nothing = Kept(n, np.zeros(0, dtype=[("lo", "<u4"), ("hi", "<u4")]), [], [], [], np.zeros(0, dtype=np.float32))
    windows = {(int(w["group"]), int(w["scan"])) for w in tables["windows"]}

    def found(group, i):
        g = group if (group, i) in windows else 0
        scan = {what: kept.get((what, g, i), nothing) for what in ("curved", "blinking", "wide", "plain")}
        scan["steady"] = (kept.get(("steady", g, i), nothing), kept.get(("drift", g, i), nothing))
        return scan

    return found


def judge(header, tables, size=None):
    """The answer for a slice from its product, `size` its packed length where the caller has it. Refused, with
    the sentence, where the docstring says."""
    try:
        length = packed_length(header, tables)
        if size is not None and size != length:
            raise Refused(f"the caller says the product is {size} bytes, and it packs to {length}")
        why = refused(header, tables, length)
    except Refused:
        raise
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError, ZeroDivisionError) as e:
        why = f"the product's header is not laid out as the reduction lays it out: {e!r}"
    if why:
        raise Refused(why)
    n, heads = header["channels"], header["heads"]
    found = scans_of(header, tables)
    first_on = next(i for i, h in enumerate(heads) if h["on"])
    for kind in ("curved", "blinking"):
        for row in tables[f"hits/{kind}"]:
            if not row["kept"]:
                continue
            c = int(row["channel"])
            try:
                own = found(int(row["group"]), first_on)[kind][c:c + 1]
            except Unread:
                own = np.zeros(0, dtype=np.float64)
            if own.tobytes() != np.asarray([row["value"]], dtype=MADE[kind]).tobytes():
                raise Refused(f"the {kind} hit at channel {c} kept its windows, and its value "
                              f"{float(row['value'])} is not the value its run in the first scan on the target "
                              "holds at its channel")

    def group_of(g):
        rows = {kind: tables[f"hits/{kind}"] for kind in KINDS}
        mine = {kind: rows[kind]["group"] == g for kind in KINDS}
        tops = {kind: tables[f"fresh_plain/{kind}"][mine[kind]] for kind in KINDS if kind != "steady"}
        scans = [found(g, i) for i in range(len(heads))]
        return judged(scans, heads, {kind: rows[kind][mine[kind]] for kind in KINDS}, tops, n)

    events, counts, _places, unread = group_of(0)
    if unread:
        raise Refused(f"{unread} of the slice's hits are judged by reading channels the product does not hold")
    first = next(h for h in heads if h["on"])
    hz = first["foff"] * 1e6 / first["tsamp"]
    planted = []
    for g, row in enumerate(tables["planted"], 1):
        evs, _counts, places, lost = group_of(g)
        if lost:
            raise Refused(f"{lost} hits of planted line {g} are judged by reading channels the product does not hold")
        strongest = max(places, key=lambda p: p["value"]) if places else None
        fate = "faint" if not places else "event" if evs else strongest["fate"]
        if places and not evs and any(p["fate"] == "unjudged" for p in places):
            fate = "unjudged"
        planted.append({"id": int(row["id"]), "channel": float(row["channel"]),
                        "drift_hz_s": round(float(row["drift"]) * hz, 4), "strength": float(row["strength"]),
                        "fate": fate, "kind": (evs[0]["kind"] if evs else strongest["kind"]) if places else None,
                        "sum": round(strongest["value"], 1) if places else None, "unread": lost})
    return {"events": events, "counts": counts, "unread": unread, "planted": planted}


def named():
    """The judge's name: the hash of this file, with a line's ending read as a line feed."""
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
        answer = judge(*packed.unpack(data), size=len(data))
    except ValueError as e:  # Refused, and bytes packed.unpack refuses
        raise SystemExit(f"judge/judge.py: {e}")
    print(json.dumps({"judge": named(), "product": packed.name(data), **answer}, separators=(",", ":")))
