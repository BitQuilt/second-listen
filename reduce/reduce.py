"""Reduces the six scans of a slice to a small product: what stands above the noise, as rows.

    python3 reduce/reduce.py --name               the reduction's name: one hash over the files that decide a product
                                                  and the fields of a reading made from it (NAME_FILES below)
    python3 reduce/reduce.py <slice.npz> <out>    reduces a slice kept as slice/fetch.py keeps one, and writes the
                                                  packed product: the bytes reading.py makes of the same slice

    product(scans, heads, samples) -> the packed product of a slice as read, which reading.py and this command make
    reduce(scans, heads, meta) -> (header, tables), to hand to reduce/packed.py

The live step searches a slice and judges it in one go, so a change to the judging reads 300 MB again. Here the
searching is done once and kept, and judge/judge.py is a pure function of what is kept. Each scan's sums are the live
step's to the letter: `searched` below is slice/cadence.py's, and the three searches are imported from search/.
It needs numpy 2 or later, where a 32-bit float is not widened by a Python number beside it.

The name. A problem of the new kind fixes two names, the reduction's and the judge's, and compares every field of
a reading. So the reduction's name covers every file but the judge whose change can change a field or a kept blob:
the reduction and its ladder and searches, and beside them reading.py, which makes the reading's fields of what the
judge says, read/source.py, which reads the slice's bytes, makes its samples and its heads and packs its source, and
slice/fetch.py, whose reading of a recording read/source.py uses. These three are in the reduction's name and not in
a third name, so that a reading carries the fields it carried. A name is a string in the answer, and anyone can copy
it: the names tell honest copies of different code apart, so that two readings made by different code are not set
beside each other as the same work, and they do not prove which code ran. That a product is what this code makes of
the slice is held by reading the slice again, or in part by audit/audit.py. The judge's name stays the hash of
judge/judge.py alone, so that a later judge is a change to one file, run over the products already kept.

One slice, one product. The product keeps of the heads exactly what the judge reads, fch1, foff, tsamp and tstart
as 64-bit floats and on as true or false, and of what the caller says of the slice exactly its samples hash, which
seeds the planted lines. `reduce` refuses a head or a meta that is anything else: another key, a 32-bit float, an
`on` of 1, a samples hash that is not one. So the product of a slice is decided by its scans, the five values of
each head and its samples, whoever makes it: `product` takes the heads as read/source.py and slice/fetch.py give
them, with the source's other words, and keeps the five, and this command and reading.py both make a product with
it. Which cadence and slice the samples are, and which bytes of the archive they were read from, is the source's
to say, and the reading names both.

What a product holds, and why each table is enough.

    peaks/<scan>/<search>   For every scan and each search, every separate peak above a floor (steady 4.0, curved
        5.0, blinking 4.5): channel, value, and the steady search's drift at that channel. A peak stands where no
        channel within 8 either side is higher and none within 8 below it is equal. A value is kept exactly as the
        search makes it (STORED below). At most 3,000 rows, the
        strongest kept; the header's `peaks.held` says the floor that then holds, and `peaks.capped` that it was
        cut. Every scan is reduced on its own. No judge reads these today: they are for the ones to come.

    planted_peaks/<search>  The same for the planted lines, so that a judge over the peaks tables is scored on them
        from the product alone. For the g-th planted line and each scan on the target that holds its window, the
        separate peaks of the window's usable middle (`windows` below) with the line added, taken exactly as the
        scan's own are: the same rule, and above the floor that holds in that scan's own table, peaks.held, so a
        table cut at 3,000 rows is matched at its own depth. A row says its line, `group`, and its scan beside
        the channel, the value and the drift. A judge over the peaks tables judges planted line g by the slice's
        peaks with the rows of g's windows in place of the slice's rows there, from each window's `lo` up to its
        `hi`, and the scans off the target as they are: judge/across.py's `with_planted` does that. A planted
        line holds at most PLANTED_PEAKS_MOST rows over its scans and searches. A line whose windows would hold
        more stands in a place too full to keep, has no rows, and is listed in the header's
        `planted.without_peaks`: a judge over the peaks tables is not scored on it.

    hits/<search>           The hits of the first scan on the target as the live judge lists them, `peaks(best,
        THRESHOLD, KEEP_APART)`, in its order but for two equal sums, which are taken the lower channel first
        (`peaks` below says why), with the steady search's drift at each. `kept` says whether the product holds
        what the judge reads about the hit, and `could` whether the hit can still be an event at all (below).
        `group` is 0 for the slice itself and g for the g-th planted line.

    cover/<what>, runs/<what>, values/<what>, drifts/steady
        What the judge reads around the hits. `what` is steady, curved, blinking, wide or plain. cover says which
        channels of which scan are spoken for. Within them, every channel whose sum stands above the floor
        (`floors` in the header) is kept, value for value, as runs of neighbours; a channel spoken for and in no
        run stands at or under the floor. plain has no floor: every channel spoken for is kept. Each value is kept
        exactly as its search makes it. The three searches make 64-bit floats and the plain and wide sums and the
        steady search's drifts are 32-bit floats (MADE below), and `reduce` refuses sums of any other type. A
        table is kept in the narrowest type that holds each of its values exactly (STORED): the blinking search's
        sums, divided by the root of 3, as 64-bit floats; the steady and curved searches', divided by the root of
        a scan's 16 time samples, as 32-bit floats, which hold them exactly, and `reduce` refuses a value its
        table's type does not hold exactly (a scan of other than 16 samples) rather than round it. judge/judge.py
        reads each back in the type its search made it in, so the value it reads is the live judge's to the last
        bit, and the arithmetic it does on it is the live judge's.

        Why rows above a floor are enough. The judge reads these sums four ways, and none can tell a value under
        the floor from any other value under it.
        (1) The top of a window held against a height: the steady search's window where a drift carries a hit,
            against FAINT off the target and STRONG on it; any search within WIDE of a hit off the target, against
            its threshold less SEEN; the hit's own place later, against the threshold less BELOW. Each height is
            above the floor, so the top is kept whenever the answer is yes.
        (2) Whether something later is new at its place (`fresh`): the first scan's top within a few channels, held
            against the larger of half the later value and the threshold less BELOW. The bar is above the floor, so
            a top under the floor is under the bar whatever it is.
        (3) Whether a hit is a burst: the wide sums' top within 32 channels, held against the search's own sum at a
            channel. It matters only where that sum is above the search's threshold, and the wide floor is under
            both thresholds.
        (4) The strongest thing found again: it counts only above the threshold.
        Windows are cut by the judge's own arithmetic (`needs` below), and the judge refuses a read outside cover.

        Where the scans on the target are far apart, a line that has not moved may stand further from its place in
        a later scan than WIDE (`narrow`): a later scan's window is then cut that wide, so the judge's reads of it
        are spoken for however long the gaps are.

    Two reads rows above a floor cannot answer, and what is kept for each.
        The plain sums at the hit. The judge takes the highest plain sum within REACH of a curved or blinking hit
        in the first scan, and the plain sums at that channel later, however low they are. So plain is kept whole
        for REACH + 1 channels either side of such a hit, in each scan on the target.
        Whether that plain place is the line itself. The judge asks whether anything new at its place within WIDE
        stands more than twice as high as a plain sum that may be far under any floor. That is one number: the
        highest plain sum in the window that is new at its place. fresh_plain/<search> keeps it for each hit and
        each later scan on the target (-inf where nothing is new). It is made with SKIRT, STANDS, WIDE, STILL and
        JITTER as the header's `fresh_plain` says, and a judge with other values there must refuse the product.
        One oddity of the live step is kept as it is: a steady hit whose drift carries it below channel 0 gives
        the live judge a window that numpy reads from the far end, nearly the whole scan. The window is cut the
        way numpy cuts it, so the judge reads what the live judge reads.

    planted, windows        The ladder of reduce/inject.py: for each planted line, a window HALF channels either
        side of where it is in each scan on the target, the line added, the same sums made of the window, and the
        same tables kept for its hits under its own group, with the slice's own rows for the scans off the target.
        A window's sums are those of the whole scan with the line added only GUARD channels in from its edges
        (reduce/window_test.py measures how far the difference reaches), so only that middle is used.

The whole packed product is at most LIMIT bytes, and in a crowded slice not every hit's windows fit. So that a
slice too full for its product hides no event, the reduction, which holds the whole scans, first asks of every hit
whether it can be an event at all, with the live judge's own rules and numbers (`could_be` below):
    a steady hit that drifts cannot where the steady search holds something above FAINT in a scan off the target,
        in the window its drift carries it to: the live judge counts it off_target_too, and that word is final;
    a curved or blinking hit cannot where it is a burst in the first scan on the target (the judge's `burst`), or
        where any search holds something within WIDE of it in a scan off the target (the judge's `seen`): the live
        judge counts it still, wide or off_target_too, whichever of its rules comes first, and each is final.
No later search can make such a hit an event: the live judge lets a later search judge a place again only where an
earlier one said not_again, or where the steady search said still, and a hit marked here is neither. A steady hit
that does not drift is still, which a later search may judge again; it needs no windows, so it is always kept.
Hits keep their windows in this order: those that could be events before those that never can, then the slice's
own before the planted lines', the steady search's before the curved search's before the blinking search's, and
the strongest first. A hit left without its windows is marked by `could`, and the judge counts a place whose word
is such a hit's as `crowded` where it never can be an event (its fate among still, wide and off_target_too is not
told apart) and as `unjudged` where it could have been one and the product cannot say. The header's
`without_windows` counts the hits left without, the slice's own and the planted lines', by `never_events` and
`could_be_events`: these are hits of the three lists, and the judge's `crowded` and `unjudged` are places, a place
being one signal however many searches hit it, so the two are not the same numbers. The header's `marked_with`
says the numbers the marks were made with, and a judge with others refuses the product. A sum that is not a number
is never above a floor; the header's `not_numbers` counts them, and a slice with any is not promised to judge as
the live step does.
"""
import hashlib
import inspect
import json
import math
import os
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

if int(np.__version__.split(".")[0]) < 2:
    raise SystemExit("reduce/reduce.py needs numpy 2 or later: numpy 1 widens 32-bit floats another way")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "search"))
import blinking  # noqa: E402
import curved  # noqa: E402
import packed  # noqa: E402
import steady  # noqa: E402

try:
    import inject  # noqa: E402
except ImportError:  # the ladder is another file's; a product made without it says so
    inject = None

# The files that decide a product or a field of a reading made from it, in the order they are hashed: the
# docstring's "The name" says why reading.py, read/source.py and slice/fetch.py are among them.
NAME_FILES = ("reduce/packed.py", "reduce/reduce.py", "reduce/inject.py", "search/steady.py", "search/curved.py",
              "search/blinking.py", "reading.py", "read/source.py", "slice/fetch.py")
LIMIT = 1000000  # bytes: the most a packed product is, and the most a tracker keeps under one hash
KINDS = ("steady", "curved", "blinking")
SEARCHES = {"steady": steady, "curved": curved, "blinking": blinking}
WHATS = KINDS + ("wide", "plain")
# The type each search makes its sums in, and the type each table of them is kept in: the narrowest that holds every
# value made exactly. A value the kept type does not hold exactly is refused, never rounded.
MADE = {"steady": "<f8", "curved": "<f8", "blinking": "<f8", "wide": "<f4", "plain": "<f4"}
STORED = {"steady": "<f4", "curved": "<f4", "blinking": "<f8", "wide": "<f4", "plain": "<f4"}
VALUES = STORED  # the values/<what> tables
DRIFTS = "<f4"  # the steady search's drifts
HEAD = ("fch1", "foff", "tsamp", "tstart", "on")  # what the judge reads of a head, and all a product keeps of one
META = ("samples",)  # what the caller says of a slice, and all a product keeps of it

# The separate peaks of every scan.
PEAK_FLOOR = {"steady": 4.0, "curved": 5.0, "blinking": 4.5}
PEAK_APART = 8  # channels either side that a peak stands highest in
PEAK_MOST = 3000  # rows a table holds at most

# What is kept around the hits: the floor a channel's sum stands above to be kept. plain is kept whole.
FLOORS = {"steady": 4.9, "curved": 4.5, "blinking": 5.3, "wide": 6.0, "plain": None}

# What the windows are cut with: the live judge's own numbers, from slice/cadence.py.
STILL = 0.105  # channels a time sample: a drift under this is no drift
NEAR = 24  # channels either side of where a drift carries a hit to, before its uncertainty is added
WIDE = 300  # channels either side of a curved or blinking hit that it is looked for in the other scans
JITTER = 2  # channels a curved or blinking search may place the same line apart, from one scan to the next
REACH = 4  # channels either side of a curved or blinking hit that its line is looked for with no drift
SKIRT = 0.5  # a thing under this share of another's height, at the other's place, is its skirt or nothing of it
STANDS = 3.5  # a plain sum's height, in units of its noise, that says something stands at a channel named beforehand
WIDER = 64  # channels: a box many times wider than any track of the searches smears a narrow line across
SHORT = 3  # time samples a burst's box is summed over: as many as a blinking line is on for
MOST = 400  # hits of the first scan that are followed, for each search

# What a hit is asked with, whether it can be an event at all: the live judge's own numbers, from slice/cadence.py.
FAINT = steady.THRESHOLD - 1.6  # enough, in a scan off the target, to say the thing is there too
SEEN = {"steady": 1.6, "curved": 0.8, "blinking": 1.6}  # how far under, anywhere within WIDE, off the target

# The planted lines' windows.
HALF = 8192  # channels either side of a planted line that its window holds
GUARD = 6400  # channels in from a window's edge before its sums are the whole scan's
PLANT_NEAR = 100  # channels from a planted line's place that a hit is taken as the line's
PLANTED_PEAKS_MOST = 600  # rows of separate peaks a planted line holds at most, over its scans and searches

PEAKS = {kind: np.dtype([("channel", "<u4"), ("value", STORED[kind]), ("drift", "<f4")]) for kind in KINDS}
PLANTED_PEAKS = {kind: np.dtype([("group", "<u2"), ("scan", "u1"), ("channel", "<u4"), ("value", STORED[kind]),
                                 ("drift", "<f4")]) for kind in KINDS}
PEAK, PLANTED_PEAK = PEAKS["steady"], PLANTED_PEAKS["steady"]  # the steady and curved searches' rows
HIT = np.dtype([("group", "<u2"), ("channel", "<u4"), ("value", "<f8"), ("drift", "<f4"), ("kept", "u1"),
                ("could", "u1")])
COVER = np.dtype([("group", "<u2"), ("scan", "u1"), ("lo", "<u4"), ("hi", "<u4")])
RUN = np.dtype([("group", "<u2"), ("scan", "u1"), ("start", "<u4"), ("count", "<u4")])
PLANTED = np.dtype([("id", "<u2"), ("channel", "<f8"), ("drift", "<f4"), ("strength", "<f4")])


def named(root=None):
    """The reduction's name: one hash over each file's name, length and bytes, with a line's ending read as a line
    feed, as slice/run.py names the step, for each of NAME_FILES. reduce/inject.py is hashed where it exists."""
    h = hashlib.sha256()
    for name in NAME_FILES:
        path = os.path.join(root or os.path.join(HERE, ".."), *name.split("/"))
        if name == "reduce/inject.py" and not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            data = f.read().replace(b"\r\n", b"\n")
        h.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
    return "sha256:" + h.hexdigest()


# The per-scan sums: slice/cadence.py's, copied so that the reduction stands alone. judge/equal_test.py holds each
# function here to the text of the one it was copied from.


def same_whitening(a, b):
    """Whether two searches whiten a scan the same way: the same code over the same window."""
    return inspect.getsource(a.whiten) == inspect.getsource(b.whiten) and a.WINDOW == b.WINDOW


SHARED = {kind: same_whitening(SEARCHES[kind], steady) for kind in KINDS}


def plain(z):
    """Each channel's sum down the whole of a whitened scan with no drift, over the three channels centred on it, in
    units of its noise: what a line that keeps its frequency stands highest in."""
    column = z.sum(axis=0, dtype=np.float64) / np.sqrt(z.shape[0])
    return (np.convolve(column, np.ones(3), "same") / np.sqrt(3.0)).astype(np.float32)


def wide(z):
    """Each channel's best sum over SHORT consecutive time samples of a whitened scan, in a box WIDER channels wide
    centred on it, in units of its noise: what a burst far wider than a line stands highest in."""
    box = uniform_filter1d(z, WIDER, axis=1, mode="constant") * np.float32(np.sqrt(WIDER))
    best = np.full(z.shape[1], -np.inf, dtype=np.float32)
    for s in range(z.shape[0] - SHORT + 1):
        np.maximum(best, box[s:s + SHORT].sum(axis=0), out=best)
    return (best / np.float32(np.sqrt(SHORT))).astype(np.float32)


def searched(x, z=None):
    """A scan searched by the three searches: for each, its best sum at each channel in units of its noise, and for
    steady the drift that gave it; and beside them the scan's plain sums with no drift and its wide ones. `z` is the
    scan as steady.whiten makes it, where the caller has made it already: reading.py whitens each scan once and hands
    the same `z` to the fast search."""
    z = steady.whiten(x) if z is None else z
    best, drift = steady.search(z)
    n = len(best)
    c = curved.search(z if SHARED["curved"] else curved.whiten(x))
    c = np.repeat(c, curved.POOL)[:n]
    c = np.concatenate([c, np.full(n - len(c), -np.inf, dtype=np.float32)]) if len(c) < n else c
    b = blinking.search(z if SHARED["blinking"] else blinking.whiten(x))
    return {"steady": (best, drift), "curved": c, "blinking": b, "plain": plain(z), "wide": wide(z)}


def peaks(best, least, apart, most=MOST):
    """The channels where the best sum stands above `least`, strongest first, no two within `apart`: the live judge's
    own `peaks`, with two equal sums taken the lower channel first. The live judge leaves the order of equal sums to
    numpy's default sort, which orders them differently on different chips, and the curved search's sums come in
    equal pairs, so its hits, and an event's frequency, can differ by a channel between an arm64 machine and an
    x86-64 one (known/README.md). Taken the lower channel first, they are the same on every machine."""
    order = np.argsort(-best, kind="stable")
    order = order[best[order] > least][:20000]
    kept = []
    for c in order:
        if all(abs(int(c) - k) > apart for k in kept):
            kept.append(int(c))
        if len(kept) >= most:
            break
    return kept


def best_of(found, kind):
    """A scan's best sums for one search."""
    return found[kind][0] if kind == "steady" else found[kind]


def seen(found, lo, hi):
    """Whether any of the three searches holds something between channels lo and hi of a scan, a window as wide as
    WIDE spans: above the height its own noise reaches there about one time in a hundred."""
    for kind in KINDS:
        if hi > lo and float(best_of(found, kind)[lo:hi].max()) > SEARCHES[kind].THRESHOLD - SEEN[kind]:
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
    that says something stands in so narrow a place and not noise. A line that stood at its place in the first scan
    too has not come from anywhere, and is another line than a hit that stood elsewhere."""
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


# What is new here.


def separate(values, floor):
    """The channels of the separate peaks above a floor, lowest first, and the floor that holds: a peak stands where
    no channel within PEAK_APART either side is higher and none within PEAK_APART below it is equal. Past PEAK_MOST
    the strongest are kept, the lower channel first among equals, and the floor is the strongest one left out."""
    top = maximum_filter1d(values, 2 * PEAK_APART + 1, mode="constant", cval=-np.inf)
    at = np.flatnonzero((values == top) & (values > np.float32(floor)))
    if len(at) > 1:
        alone = np.ones(len(at), dtype=bool)
        alone[1:] = np.diff(at) > PEAK_APART
        at = at[alone]
    if len(at) <= PEAK_MOST:
        return at, float(floor), False
    order = np.lexsort((at, -values[at].astype(np.float64)))
    return np.sort(at[order[:PEAK_MOST]]), float(values[at[order[PEAK_MOST]]]), True


def carried(heads, first, i, c, d, n):
    """The channels of scan i that a steady hit at channel c of the first scan, drifting d, is looked for in."""
    steps = (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]
    p = int(round(c + d * steps))
    w = int(NEAR + 0.25 * abs(d) * abs(steps))
    return max(0, p - w), min(n, p + w + 1)


def needs(kind, c, d, heads, on, off, n):
    """What the judge reads about one hit of the first scan on the target, as (scan, what, lo, hi): the live judge's
    reads, each cut by its own arithmetic. c is the hit's channel and d the steady search's drift there."""
    first, later, out = on[0], on[1:], []
    if kind == "steady":
        if abs(d) < STILL:
            return out
        for i in off:  # read with no guard, so cut as numpy cuts it, a negative end counted from the far end
            lo, hi, _ = slice(*carried(heads, first, i, c, d, n)).indices(n)
            out.append((i, "steady", lo, hi))
        for i in later:
            lo, hi = carried(heads, first, i, c, d, n)
            if hi <= lo:
                break
            out.append((i, "steady", lo, hi))
        return out
    lo, hi = max(0, c - WIDE), min(n, c + WIDE + 1)
    w = max([narrow(heads, on, i) for i in later], default=0)
    out.append((first, kind, max(0, lo - w), min(n, hi + w)))
    out.append((first, "wide", max(0, c - WIDER // 2), min(n, c + 1 + WIDER // 2)))
    out.append((first, "plain", max(0, c - REACH), min(n, c + REACH + 1)))
    for i in later:
        far = max(WIDE, narrow(heads, on, i))  # the judge reads a later scan within narrow of the hit, and within WIDE
        out.append((i, kind, max(0, c - far), min(n, c + far + 1)))
        out.append((i, "wide", max(0, lo - WIDER // 2), min(n, hi + WIDER // 2)))
        out.append((i, "plain", max(0, c - REACH - 1), min(n, c + REACH + 2)))
    for i in off:
        out += [(i, k, lo, hi) for k in KINDS]
    return out


def could_be(kind, c, d, heads, on, off, n, scan):
    """Whether a hit of the first scan on the target can still be an event, asked with the live judge's own rules
    over the whole scans. `scan(i)` is scan i's sums as the hit's group reads them. A steady hit that drifts cannot
    where the steady search holds something above FAINT off the target where its drift carries it. A curved or
    blinking hit cannot where it is a burst in the first scan on the target, or where any search holds something
    within WIDE of it off the target. Whatever else the judge would ask, each of these is its last word on the hit
    and none of them is an event. A steady hit that does not drift is asked nothing: it needs no windows."""
    first = on[0]
    if kind == "steady":
        if abs(d) < STILL:
            return True
        return not any(float(scan(i)["steady"][0][slice(*carried(heads, first, i, c, d, n))].max(initial=-np.inf))
                       > FAINT for i in off)
    if bool(burst(scan(first), kind, c, c + 1)[0]):
        return False
    lo, hi = max(0, c - WIDE), min(n, c + WIDE + 1)
    return not any(seen(scan(i), lo, hi) for i in off)


class Shifted:
    """A window's values under the channel numbers of the whole scan."""

    def __init__(self, values, lo, n):
        self.values, self.lo, self.n = values, lo, n

    def __len__(self):
        return self.n

    def __getitem__(self, key):
        if not isinstance(key, slice):
            return self.values[int(key) - self.lo]
        a, b, _ = key.indices(self.n)
        if b <= a:
            return self.values[:0]
        if a < self.lo or b > self.lo + len(self.values):
            raise IndexError("a read outside a planted line's window")
        return self.values[a - self.lo:b - self.lo]


def arrays(source, what):
    """One scan's values for one table, and the steady search's drifts where the table is steady's."""
    if what == "steady":
        return source["steady"][0], source["steady"][1]
    return source[what], None


def runs_of(values, lo, hi, floor):
    """The runs of neighbouring channels from lo to hi that stand above the floor, as (start, end) pairs."""
    v = values[lo:hi]
    above = np.ones(len(v), dtype=bool) if floor is None else v > np.float32(floor)
    edges = np.flatnonzero(np.diff(np.concatenate(([False], above, [False])).astype(np.int8)))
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


def exactly(values, dtype):
    """Values in a narrower type, refused where the type does not hold one of them exactly: a sum is never rounded."""
    out = np.asarray(values, dtype=dtype)
    if not np.array_equal(out.astype(np.float64), np.asarray(values, dtype=np.float64), equal_nan=True):
        raise ValueError(f"a sum is not held exactly by {np.dtype(dtype)}, the type the product keeps it in: the "
                         "steady and curved searches make 32-bit values only where a scan has 16 time samples")
    return out


def heads_of(heads):
    """The heads a product keeps, from heads as read/source.py or slice/fetch.py gives them: of each, the five values
    the judge reads, and none of the source's other words. A value of another type is left for `reduce` to refuse."""
    return [{k: h[k] for k in HEAD if k in h} for h in heads]


def refused_heads(heads):
    """Why a product cannot keep these heads, or None: each is to hold exactly fch1, foff, tsamp and tstart as 64-bit
    floats, finite, tsamp above 0, and on as true or false, at least one scan on the target."""
    if not isinstance(heads, (list, tuple)) or not heads:
        return "the heads are a list of the scans' heads"
    for i, h in enumerate(heads):
        if not isinstance(h, dict) or sorted(h) != sorted(HEAD):
            return f"scan {i}'s head holds {sorted(h) if isinstance(h, dict) else h}, and a head holds exactly {HEAD}"
        for k in HEAD[:4]:
            if not isinstance(h[k], float) or not math.isfinite(h[k]):
                return f"scan {i}'s {k} is {h[k]!r}, and it is a finite 64-bit float"
        if not h["tsamp"] > 0:
            return f"scan {i}'s tsamp is {h['tsamp']}, and a time sample lasts more than nothing"
        if not isinstance(h["on"], (bool, np.bool_)):
            return f"scan {i}'s on is {h['on']!r}, and it is true or false"
    if not any(h["on"] for h in heads):
        return "no scan is on the target"
    return None


def refused_meta(meta):
    """Why a product cannot keep this meta, or None: it holds the samples hash, `sha256:` and 64 lowercase hex
    characters, or nothing, and no other key."""
    if not isinstance(meta, dict) or set(meta) - set(META):
        return f"the meta holds {sorted(meta) if isinstance(meta, dict) else meta}, and a meta holds {META} alone"
    samples = meta.get("samples")
    if samples is not None and not (isinstance(samples, str) and len(samples) == 71 and samples.startswith("sha256:")
                                    and all(ch in "0123456789abcdef" for ch in samples[7:])):
        return f"the samples are {samples!r}, and a samples hash is sha256: and 64 lowercase hex characters"
    return None


def planted_windows(scans, heads, on, n, rows):
    """For each planted line, its window in each scan on the target with the line added and searched: the sums
    under the whole scan's channel numbers, and the middle of the window where they are the whole scan's."""
    first, out = on[0], []
    for row in rows:
        windows = {}
        for i in on:
            centre = int(math.floor(inject.place(row, heads[i], heads[first], 0) + 0.5))
            lo, hi = max(0, centre - HALF), min(n, centre + HALF + 1)
            lo -= lo % 2  # the curved search pools channels in twos from the scan's first
            core = (lo + GUARD if lo > 0 else 0, hi - GUARD if hi < n else n)
            if core[1] - core[0] <= 0 or not core[0] <= centre < core[1]:
                continue  # the line has left the slice by this scan: the slice's own sums are the truth there
            x = np.array(scans[i][:, lo:hi], dtype=np.float32)
            inject.add(x, lo, heads[i], heads[first], row)
            found = searched(x)
            shifted = {k: Shifted(found[k], lo, n) for k in ("curved", "blinking", "plain", "wide")}
            shifted["steady"] = (Shifted(found["steady"][0], lo, n), Shifted(found["steady"][1], lo, n))
            windows[i] = (shifted, core)
        out.append(windows)
    return out


def reduce(scans, heads, meta, found=None):
    """The product of a slice: its header and its tables. `scans` are the six scans as 32-bit floats, time samples
    by channels, `heads` their headers, each exactly fch1, foff, tsamp, tstart and on, and `meta` what the caller says
    of the slice, {"samples": its samples hash} or nothing: the hash seeds the planted lines. Both are kept in the
    header, and anything else is refused with a ValueError (the docstring's "One slice, one product"). `found` is each
    scan's sums where the caller has made them already with `searched`."""
    why = refused_heads(heads) or refused_meta(meta) or (None if len(scans) == len(heads) else
                                                          "there are not as many scans as heads")
    if why:
        raise ValueError(why)
    n = int(scans[0].shape[1])
    heads = [{**{k: float(h[k]) for k in HEAD[:4]}, "on": bool(h["on"])} for h in heads]
    meta = {k: str(meta[k]) for k in META if k in meta}
    found = found if found is not None else [searched(np.asarray(x, dtype=np.float32)) for x in scans]
    for i, f in enumerate(found):
        for what in WHATS:
            if arrays(f, what)[0].dtype != np.dtype(MADE[what]):
                raise ValueError(f"scan {i}'s {what} sums are {arrays(f, what)[0].dtype}, and the searches make them "
                                 f"{np.dtype(MADE[what])}")
        if f["steady"][1].dtype != np.dtype(DRIFTS):
            raise ValueError(f"scan {i}'s drifts are {f['steady'][1].dtype}, and the steady search makes them "
                             f"{np.dtype(DRIFTS)}")
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first, later = on[0], on[1:]
    tables, held, capped = {}, [], []

    for i, f in enumerate(found):
        held.append({})
        capped.append({})
        for kind in KINDS:
            at, floor, cut = separate(best_of(f, kind), PEAK_FLOOR[kind])
            rows = np.zeros(len(at), dtype=PEAKS[kind])
            rows["channel"], rows["drift"] = at, f["steady"][1][at]
            rows["value"] = exactly(best_of(f, kind)[at], STORED[kind])
            tables[f"peaks/{i}/{kind}"] = rows
            held[i][kind], capped[i][kind] = floor, cut

    # The sources a group's reads come from: the slice's own sums, or a planted line's window where it has one.
    plan = inject.plan(meta.get("samples"), heads, n) if inject is not None and meta.get("samples") else []
    windows = planted_windows(scans, heads, on, n, plan) if len(plan) else []

    def source(group, i):
        if group and i in windows[group - 1]:
            return group, windows[group - 1][i][0]
        return 0, found[i]

    # Each planted line's separate peaks: its windows' middles, taken as the scan's own are and above the floor that
    # holds in the scan's own table. A line whose windows hold more than PLANTED_PEAKS_MOST rows keeps none.
    planted_peaks, without_peaks = {kind: [] for kind in KINDS}, []
    for g, w in enumerate(windows, 1):
        mine = {kind: [] for kind in KINDS}
        for i in sorted(w):
            shifted, (core_lo, core_hi) = w[i]
            lo = shifted["plain"].lo
            for kind in KINDS:
                values = best_of(shifted, kind).values
                at = separate(values, held[i][kind])[0]
                at = at[(at + lo >= core_lo) & (at + lo < core_hi)]
                rows = np.zeros(len(at), dtype=PLANTED_PEAKS[kind])
                rows["group"], rows["scan"], rows["channel"] = g, i, at + lo
                rows["value"], rows["drift"] = exactly(values[at], STORED[kind]), shifted["steady"][1].values[at]
                mine[kind].append(rows)
        if sum(len(rows) for kind in KINDS for rows in mine[kind]) > PLANTED_PEAKS_MOST:
            without_peaks.append(g)
            continue
        for kind in KINDS:
            planted_peaks[kind] += mine[kind]
    for kind in KINDS:
        rows = planted_peaks[kind]
        tables[f"planted_peaks/{kind}"] = np.concatenate(rows) if rows else np.zeros(0, dtype=PLANTED_PEAKS[kind])

    # The hits of the first scan on the target, group by group, and what the judge reads about each.
    hits = []  # each: group, kind, channel, value, drift, and its reads as (group, scan, what, lo, hi), or None
    for kind in KINDS:
        s = SEARCHES[kind]
        best, drift = best_of(found[first], kind), found[first]["steady"][1]
        for c in peaks(best, s.THRESHOLD, s.KEEP_APART):
            reads = [(0, *r) for r in needs(kind, c, float(drift[c]), heads, on, off, n)]
            could = could_be(kind, c, float(drift[c]), heads, on, off, n, lambda i: found[i])
            hits.append({"group": 0, "kind": kind, "c": c, "value": best[c], "drift": drift[c], "reads": reads,
                         "could": could})
    for g, row in enumerate(plan, 1):
        if first not in windows[g - 1]:
            continue
        shifted, (core_lo, core_hi) = windows[g - 1][first]
        place = int(math.floor(float(row["channel"]) + 0.5))
        for kind in KINDS:
            s = SEARCHES[kind]
            best, drift = best_of(shifted, kind)[core_lo:core_hi], shifted["steady"][1]
            for c in (core_lo + c for c in peaks(best, s.THRESHOLD, s.KEEP_APART)):
                if abs(c - place) > PLANT_NEAR:
                    continue
                reads = []
                for i, what, lo, hi in needs(kind, c, float(drift[c]), heads, on, off, n):
                    group = source(g, i)[0]
                    inside = not group or (windows[g - 1][i][1][0] <= lo and hi <= windows[g - 1][i][1][1])
                    reads = None if reads is None or not inside else reads + [(group, i, what, lo, hi)]
                could = could_be(kind, c, float(drift[c]), heads, on, off, n, lambda i, g=g: source(g, i)[1])
                hits.append({"group": g, "kind": kind, "c": c, "value": best[c - core_lo], "drift": drift[c],
                             "reads": reads, "could": could})

    # Which hits keep their reads first where not all fit: the ones that could be events before the ones that never
    # can, so that no event hides in a slice too full; then the slice's own before the planted lines', then the
    # steady search's before the curved search's before the blinking search's, as the judge takes them; then the
    # strongest. A steady hit's reads are a few hundred bytes and a curved or blinking hit's in a full band some
    # fifteen thousand. A hit that reads nothing, a steady hit that does not drift, is kept whatever the room.
    order = sorted(range(len(hits)), key=lambda j: (not hits[j]["could"], hits[j]["group"] != 0,
                                                    KINDS.index(hits[j]["kind"]), -float(hits[j]["value"]), j))
    free = [j for j in order if hits[j]["reads"] == []]
    order = [j for j in order if hits[j]["reads"]]

    def built(count):
        """The header and tables with the reads of the first `count` hits in that order kept."""
        out, kept = dict(tables), set(free) | set(order[:count])
        spans = {}
        for j in kept:
            for group, i, what, lo, hi in hits[j]["reads"]:
                spans.setdefault((what, group, i), []).append((lo, hi))
        for what in WHATS:
            cover, runs, values, drifts = [], [], [], []
            for (_what, group, i) in sorted(k for k in spans if k[0] == what):
                v, d = arrays(source(group, i)[1], what)
                for lo, hi in merged(spans[(what, group, i)]):
                    cover.append((group, i, lo, hi))
                    for a, b in runs_of(v, lo, hi, FLOORS[what]):
                        runs.append((group, i, a, b - a))
                        values.append(exactly(v[a:b], STORED[what]))
                        if d is not None:
                            drifts.append(np.asarray(d[a:b], dtype=DRIFTS))
            out[f"cover/{what}"] = np.array(cover, dtype=COVER)
            out[f"runs/{what}"] = np.array(runs, dtype=RUN)
            out[f"values/{what}"] = np.concatenate(values) if values else np.zeros(0, dtype=VALUES[what])
            if what == "steady":
                out["drifts/steady"] = np.concatenate(drifts) if drifts else np.zeros(0, dtype=DRIFTS)
        for kind in KINDS:
            mine = [j for j in range(len(hits)) if hits[j]["kind"] == kind]
            rows = np.zeros(len(mine), dtype=HIT)
            tops = np.full((len(mine), len(later)), -np.inf, dtype="<f4")
            for r, j in enumerate(mine):
                h = hits[j]
                rows[r] = (h["group"], h["c"], h["value"], h["drift"], j in kept, h["could"])
                if kind == "steady" or j not in kept:
                    continue
                before = source(h["group"], first)[1]["plain"]
                for t, i in enumerate(later):
                    after = source(h["group"], i)[1]["plain"]
                    lo, hi = max(0, h["c"] - WIDE), min(n, h["c"] + WIDE + 1)
                    new = after[lo:hi][fresh(after, before, lo, hi, narrow(heads, on, i), STANDS)]
                    tops[r, t] = new.max() if len(new) else -np.inf
            out[f"hits/{kind}"] = rows
            if kind != "steady":
                out[f"fresh_plain/{kind}"] = tops
        out["planted"] = np.array(plan, dtype=PLANTED) if len(plan) else np.zeros(0, dtype=PLANTED)
        cores = [(g, i, w[i][1][0], w[i][1][1]) for g, w in enumerate(windows, 1) for i in sorted(w)]
        out["windows"] = np.array(cores, dtype=COVER)
        without = {whose: {"never_events": 0, "could_be_events": 0} for whose in ("slice", "planted")}
        for j in range(len(hits)):
            if j not in kept:
                whose = "planted" if hits[j]["group"] else "slice"
                without[whose]["could_be_events" if hits[j]["could"] else "never_events"] += 1
        header = {
            "what": "second-listen product 1",
            "reduction": named(),
            "meta": meta,
            "heads": heads,
            "channels": n,
            "limit": LIMIT,
            "without_windows": without,
            "marked_with": {"faint": FAINT, "seen": SEEN, "still": STILL, "near": NEAR, "wide": WIDE,
                            "wider": WIDER},
            "not_numbers": int(sum(int(np.isnan(arrays(f, w)[0]).sum()) for f in found for w in WHATS)),
            "searches": {k: {"threshold": SEARCHES[k].THRESHOLD, "keep_apart": SEARCHES[k].KEEP_APART}
                         for k in KINDS},
            "most": MOST,
            "peaks": {"floors": PEAK_FLOOR, "apart": PEAK_APART, "most": PEAK_MOST, "held": held, "capped": capped},
            "floors": FLOORS,
            "cut_with": {"still": STILL, "near": NEAR, "wide": WIDE, "jitter": JITTER, "reach": REACH,
                         "wider": WIDER},
            "fresh_plain": {"skirt": SKIRT, "stands": STANDS, "wide": WIDE, "still": STILL, "jitter": JITTER},
            "planted": {"lines": len(plan), "half": HALF, "guard": GUARD, "near": PLANT_NEAR,
                        "peaks_most": PLANTED_PEAKS_MOST, "without_peaks": without_peaks,
                        "by": "reduce/inject.py" if inject is not None else None},
        }
        return header, out

    # Every hit's reads where they fit, else as many of the strongest as fit: the size grows with each hit kept.
    header, out = built(len(order))
    if len(packed.pack(header, out)) <= LIMIT:
        return header, out
    fits, over = 0, len(order)
    while over - fits > 1:
        middle = (fits + over) // 2
        fits, over = (middle, over) if len(packed.pack(*built(middle))) <= LIMIT else (fits, middle)
    header, out = built(fits)
    size = len(packed.pack(header, out))
    if size > LIMIT:
        raise ValueError(f"a product of {size} bytes with no hit's windows kept: over the limit of {LIMIT}")
    return header, out


def product(scans, heads, samples, found=None):
    """The packed product of a slice as read: its scans, its heads as read/source.py or slice/fetch.py gives them,
    and its samples hash. reading.py and this file's command both make a product here, so the same slice has the
    same product whichever makes it."""
    return packed.pack(*reduce(scans, heads_of(heads), {"samples": samples}, found))


def loaded(path):
    """A slice kept as slice/fetch.py keeps one: its scans, the heads a product keeps of theirs, and its samples
    hash."""
    z = np.load(path)
    heads = json.loads(str(z["heads"]))
    return [z[f"scan{i}"] for i in range(len(heads))], heads_of(heads), str(z["name"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--name"]:
        print(named())
        sys.exit(0)
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    scans, heads, samples = loaded(sys.argv[1])
    data = product(scans, heads, samples)
    with open(sys.argv[2], "wb") as f:
        f.write(data)
    print(json.dumps({"product": packed.name(data), "bytes": len(data), "reduction": named()}))
