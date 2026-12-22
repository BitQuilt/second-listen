"""Audits a slice's product against the archive's own bytes, a window at a time, without reading the slice.

    python3 audit/audit.py <product file> <source file> [--archive <base>] [--mirror] [--manifest <file>]
                           [--draws N --salt <text> [--salt-from <words>]] [--at <scan>,<channel>]...
                           [--events | --no-events]

A reading of a slice keeps two things by hash: its product (reduce/reduce.py), which says what stands above the
noise, and its source (read/source.py), which says which bytes of the archive the slice was read from. A whole
reading fetches about 300 MB and takes several minutes. An audit fetches about 1 MB for each window it looks at.

What it does.

1. It holds the pair together, with nothing fetched. Each file unpacks whole and packs again to the same bytes.
   The source is of the cadence it names as the manifest lays it out: each scan's file, size, `on` and place are
   the manifest's (MANIFEST.json, or the one --manifest names, which may carry a problem's cadences). The product
   was made by this copy's reduction (its `reduction` is `python3 reduce/reduce.py --name`) and its peaks were
   taken with this copy's floors. The product and the source name the same samples hash, the same number of
   channels and the same six heads, and the same cadence, slice and source where the product's `meta` names them.
   A table of peaks is in the order of its channels, holds no channel twice and none past the slice's end, holds
   PEAK_MOST rows where its header says it was capped, and no row under the floor its header says holds. And what
   the judge reads holds together with the peaks (`consistent` below): every peak of the first scan on the target
   above a search's threshold has a hit beside it where the list of hits can hold it, a hit has its own peak's
   value and drift, a hit that kept its windows is spoken for wherever the judge reads of it, and where the
   product speaks for a scan its runs and its peaks agree. So a product with an event's hit taken out, or a hit
   made up, is refused here. A pair that fails any of this is refused, with exit 2, before anything is fetched.

2. It draws windows. A slice is 512 windows of WINDOW = 2,048 channels in each of six scans, 3,072 in all; a window
   is one block of the recording. Draw k is SHA-256 of the product's name, the source's name, the salt and k, each
   on a line of its own, read as one whole number: the scan is that number's remainder by the scans, and the
   window the remainder of the rest by the windows. Draws are made with replacement, and a window drawn twice is
   fetched once.

   The salt is what keeps the maker of a product from knowing which windows will be looked at. With no salt the
   draws follow from the two names alone, and a maker can try products until the draws miss what was made up. So
   draws with no salt are refused, and the salt is to be fixed after the reading is on the record by something
   its maker could not choose: the hash of a later line of the tracker's log, signed by another key, or a number
   the auditor rolls and says. --salt-from says where it came from, and the report repeats it.

3. For each window it fetches a stamp (read/stamp.py) of that one scan: the window and MARGIN = 6,144 channels,
   three blocks, either side, cut at the slice's ends. It makes the reduction's own sums of the stamp
   (`searched` in reduce/reduce.py), takes the separate peaks above the floor exactly as the reduction takes them,
   and holds them to the product's rows of peaks/<scan>/<search> whose channels are in the window: the same
   channels, the same values, the same drifts, bit for bit, in all three searches.

   Why three blocks. The whitening is six running means of 2,001 channels, each made of the one before, so a
   scan's whitened value at a channel is decided by the samples within 6,000 channels of it and no others. The
   searches then reach at most 107 channels (the curved search's tracks), and a peak is decided by the sums within
   16 channels. So the sums a window's peaks rest on are decided by samples within 6,123 channels of the window,
   and the stamp holds 6,144. Two blocks are too few: audit/margin_test.py measures how far in from a stamp's edge
   its sums differ from the whole scan's, 4,518 channels on the checks' noise, and on two real scans it was 5,448.

   The edge of a window. A row belongs to the window its channel is in, and to no other. Whether a channel is a
   peak is decided by its neighbours 16 below and 8 above, wherever they are, in the window or outside it: the
   margin holds them, so a peak on a window's first or last channel is judged as the reduction judged it, and a
   peak just outside the window is left to the window it is in.

   A capped table. Where a scan had more than PEAK_MOST peaks the reduction kept the strongest, and the header's
   `held` is the height of the strongest one left out. Above that height the rows and the archive's peaks are held
   to be the same. At that height exactly, each row must be one of the archive's peaks, and a peak of the
   archive's may be missing. A row under it refuses the product.

4. --at <scan>,<channel> looks at the window that holds that channel of that scan, and it may be given more than
   once. Where the channel is a hit's own place in the first scan on the target, that hit is also checked in full
   (`hit_checked`): everything the product keeps about it, in every scan the judge reads of it, is made again
   from stamps by the reduction's own functions and held value for value, with its mark `could` and its row of
   fresh_plain. Every event the judge reports is checked in full the same way unless --no-events is said; with
   --events, or --at, and no --draws, no window is drawn. A full check of slice 186's one event fetched about
   12 MB in 229 requests. So are the hits of the slice left without their windows (`left_of`), whose mark `could`
   says whether the judge may count them never an event and is held only here: all of them where there are LEFT_ALL
   or fewer, else LEFT_DRAWS drawn by the salt, and none where there are more and no salt. The report's
   `left_without_windows` says how many there were, how many were checked and how they were picked. Before any
   stamp is read, each scan's head is held to its recording's own attributes, and the chunks of each scan looked at
   to the recording's own index (`held_to_recording` in read/source.py).
   An address that is not the cadence's own archive is refused unless --mirror is said, since a stamp is held to
   the lengths of its blocks and to no hash: through a copy an audit shows only that the copy agrees with the
   product, and the report says so.

5. It prints one line of JSON: the two names, the draws and how many agreed, the first difference if any (the
   table, the channel, what the product says and what the archive gives, each as value and drift or null), the
   windows looked at, each as its scan and first channel, and the requests, bytes and seconds it took. It ends
   with 0 only where every draw agrees, with 1 where one differs, and with 2 where the pair is refused.

What an audit shows. Each window looked at is true to the archive, to the last bit, in every peak above the floor.
So it bounds how much of a product can be made up: where a share f of the windows is wrong, N draws the maker could
not foresee all miss them with chance (1 - f)^N. One window in ten made up is caught by 32 draws 96.6 times in a
hundred; one window in a hundred, 27.5 times in a hundred. An audit is a sample, and a product with one false peak
is most likely passed.

What it does not show.
   It does not show that a slice no one audited was read, nor that the key that signed the reading read it: a
   product is a function of public bytes and public code, and once one reading is revealed anyone can copy it.
   It holds the peaks tables to the archive only in the windows it looks at, and what the judge reads only where
   it checks a hit in full: a value in a run beside a hit that is not checked, and that no peak or hit speaks
   for, is held by nothing here.
   It does not hold the samples hash to the archive. The planted table is held to it by the judge, which refuses a
   table that is not reduce/inject.py's plan for the samples the product names, and the source's samples name the
   same hash; what the product says became of those lines is audit/planted.py's to hold, and not held here. That
   the hash is the hash of the slice's samples is held only by a whole read (`read_by` in read/source.py).
   A product that is true to the archive but was judged by other code is not caught here. It is caught by running
   judge/judge.py on the product, which needs no archive at all.
   A stamp's bytes are held to the lengths of their blocks and to no hash, since a source keeps a hash of each
   whole chunk; through the cadence's own archive that is the archive's word, and through a copy it is the copy's.

What "bit for bit" rests on, and where it can fail an honest product. The live step's running means keep one
running sum along a whole scan, in 64-bit floats, and the rounding of that sum at a channel carries something of
every channel before it. A stamp begins elsewhere. So a whitened value made from a stamp can differ from the whole
scan's in the last place of the 32-bit float it is kept as: on two real scans about one value in a million did,
some of them further in than any margin would cover. A peak rests on a hundred or so of those values. Counted
with no archive, on 768 windows of three real scans cut as a stamp is cut (every window of one scan of slice 108,
a quarter of one scan of slices 168 and 186), none of 22,843 peaks differed in any bit. So the chance that a draw
fails an honest product is under one in 250 by that count, and likely far under it. It is not nothing. The report
marks a difference `one_unit_in_the_last_place` where the product holds the peak at that channel with that drift
and the value is the next 32-bit float. Such a difference may be this rounding and not a false product; a whole
reading settles it (`read_by` in read/source.py, then reduce/reduce.py), which is exact. A peak missing, a peak
made up, another drift or a value further off is not this rounding, but for a peak that stands within one unit of
its floor or of an equal neighbour. An audit of the same windows agreed on arm64 and on x86-64, and with Python
3.11 and 3.14.

It needs numpy 2 or later, scipy, h5py and hdf5plugin, as the reading does.
"""
import hashlib
import json
import os
import sys
import time

import numpy as np
from scipy.ndimage import maximum_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "reduce"))
sys.path.insert(0, os.path.join(HERE, "..", "read"))
sys.path.insert(0, os.path.join(HERE, "..", "judge"))
import judge as judges  # noqa: E402
import packed  # noqa: E402
import reduce  # noqa: E402
import source as sources  # noqa: E402
import stamp as stamps  # noqa: E402

WINDOW = 2048  # channels a draw looks at: one block of the recording
MARGIN = 6144  # channels fetched either side of what is looked at: three blocks
WHITENS = 6000  # channels either side that decide a whitened value: six running means of 2,001 channels
SEARCHES = 107  # channels either side of a whitened value that a search's sum reads, at most: the curved search's
JUDGES = 2 * reduce.PEAK_APART  # channels either side of a sum that decide whether it is a separate peak
DRAWS = 16  # windows drawn where none is asked for
WIDEST = 16 * WINDOW  # channels of one scan a hit's check holds at most: a wider read is not checked by stamps
CONSIDERED = 20000  # the strongest channels above a threshold that `peaks` in reduce/reduce.py takes hits from
LEFT_ALL = 8  # hits of the slice left without their windows that are all checked in full
LEFT_DRAWS = 8  # of those, drawn by the salt where there are more
PRODUCT = "second-listen product 1"
MIRROR = "these bytes were read from a copy of the archive, and nothing here holds a copy's bytes to the archive's"


class Refused(ValueError):
    """A product and a source that do not hold together, or that this copy cannot audit."""


def whole(data, what):
    """A packed file's header and tables, refused where it does not unpack whole and pack again the same."""
    try:
        header, tables = packed.unpack(data)
        same = packed.pack(header, tables) == data
    except Exception as e:  # anything a damaged file can raise in unpacking
        raise Refused(f"the {what} does not unpack: {e}")
    if not same:
        raise Refused(f"the {what} does not pack again to the same bytes")
    return header, tables


def kept_of(tables, what, scan, cache, group=0):
    """Where the product speaks for a group's sums of one kind in one scan, and the runs it keeps there: the covers'
    first and last channels, and each run's first channel, length and place in the values. Group 0 is the slice's
    own and group g the g-th planted line's."""
    if (what, scan, group) not in cache:
        cover, runs = tables[f"cover/{what}"], tables[f"runs/{what}"]
        begins = np.cumsum(runs["count"], dtype=np.int64) - runs["count"]
        c = (cover["group"] == group) & (cover["scan"] == scan)
        r = (runs["group"] == group) & (runs["scan"] == scan)
        cache[(what, scan, group)] = (cover["lo"][c].astype(np.int64), cover["hi"][c].astype(np.int64),
                                      runs["start"][r].astype(np.int64), runs["count"][r].astype(np.int64), begins[r])
    return cache[(what, scan, group)]


def spoken_for(tables, what, scan, lo, hi, cache, group=0):
    """Whether the product speaks for every channel from lo to hi of a group's sums of one kind in a scan."""
    clo, chi = kept_of(tables, what, scan, cache, group)[:2]
    j = int(np.searchsorted(clo, lo, "right")) - 1
    return hi <= lo or (j >= 0 and int(chi[j]) >= hi)


def dense(tables, what, scan, lo, hi, cache, group=0):
    """What the product keeps of a group's sums of one kind in channels lo to hi of a scan, as the judge reads it:
    for each channel whether the product speaks for it, its value, -inf where it is in no run, and for the steady
    search its drift."""
    clo, chi, start, count, begin = kept_of(tables, what, scan, cache, group)
    spoken = np.zeros(hi - lo, dtype=bool)
    for j in range(max(0, int(np.searchsorted(clo, lo, "right")) - 1), len(clo)):
        if clo[j] >= hi:
            break
        spoken[max(lo, int(clo[j])) - lo:max(0, min(hi, int(chi[j])) - lo)] = True
    values = np.full(hi - lo, -np.inf, dtype=reduce.MADE[what])
    drifts = np.full(hi - lo, np.nan, dtype=reduce.DRIFTS) if what == "steady" else None
    for r in range(max(0, int(np.searchsorted(start, lo, "right")) - 1), len(start)):
        if start[r] >= hi:
            break
        a, b = max(lo, int(start[r])), min(hi, int(start[r] + count[r]))
        if b > a:
            at = int(begin[r]) + a - int(start[r])
            values[a - lo:b - lo] = tables[f"values/{what}"][at:at + b - a]
            if drifts is not None:
                drifts[a - lo:b - lo] = tables["drifts/steady"][at:at + b - a]
    return spoken, values, drifts


def same_bits(a, b):
    """Whether two floats are the same to the last bit: each is read as a 64-bit float, which holds a 32-bit one
    exactly, so a sum kept as the search made it is held to the search's own."""
    return np.float64(a).tobytes() == np.float64(b).tobytes()


def laid_out(header, tables):
    """Refuses a product whose tables of hits, covers and runs are not laid out as the reduction lays them out."""
    n, scans = header["channels"], len(header["heads"])
    later = sum(1 for h in header["heads"] if h["on"]) - 1
    wanted = {"planted": reduce.PLANTED, "windows": reduce.COVER, "drifts/steady": np.dtype(reduce.DRIFTS)}
    for what in reduce.WHATS:
        wanted.update({f"cover/{what}": reduce.COVER, f"runs/{what}": reduce.RUN,
                       f"values/{what}": np.dtype(reduce.VALUES[what])})
    for kind in reduce.KINDS:
        wanted[f"hits/{kind}"] = reduce.HIT
        if kind != "steady":
            wanted[f"fresh_plain/{kind}"] = np.dtype("<f4")
    for name, dtype in wanted.items():
        if name not in tables or tables[name].dtype != dtype:
            raise Refused(f"the product has no table {name} of the reduction's own type")
    groups = len(tables["planted"])
    for kind in reduce.KINDS:
        rows = tables[f"hits/{kind}"]
        if rows.ndim != 1 or (len(rows) and (int(rows["group"].max()) > groups or int(rows["channel"].max()) >= n
                                             or int(rows["kept"].max()) > 1 or int(rows["could"].max()) > 1)):
            raise Refused(f"hits/{kind} holds a row of no group, no channel of the slice, or no plain mark")
        if kind != "steady" and tables[f"fresh_plain/{kind}"].shape != (len(rows), later):
            raise Refused(f"fresh_plain/{kind} is not a row a hit and a number for each later scan on the target")
    for what in reduce.WHATS:
        cover, runs, values = tables[f"cover/{what}"], tables[f"runs/{what}"], tables[f"values/{what}"]
        if cover.ndim != 1 or runs.ndim != 1 or values.ndim != 1:
            raise Refused(f"the product's tables of {what} are not rows")
        ends = runs["start"].astype(np.int64) + runs["count"]
        for rows, lo, hi, word in ((cover, cover["lo"].astype(np.int64), cover["hi"].astype(np.int64), "cover"),
                                   (runs, runs["start"].astype(np.int64), ends, "runs")):
            if not len(rows):
                continue
            where = rows["group"].astype(np.int64) * 256 + rows["scan"]
            if int(rows["group"].max()) > groups or int(rows["scan"].max()) >= scans or (hi <= lo).any() \
                    or int(hi.max()) > n:
                raise Refused(f"{word}/{what} holds a row outside the slice or of no channels")
            apart = (np.diff(where) > 0) | ((np.diff(where) == 0) & (lo[1:] > hi[:-1]))
            if not apart.all():
                raise Refused(f"{word}/{what} is not in the order of its groups, scans and channels, each row apart")
        if len(runs):
            if not len(cover):
                raise Refused(f"runs/{what} holds a run the product does not speak for")
            keys = (cover["group"].astype(np.int64) * 256 + cover["scan"]) * (1 << 32) + cover["lo"]
            mine = (runs["group"].astype(np.int64) * 256 + runs["scan"]) * (1 << 32) + runs["start"]
            j = np.searchsorted(keys, mine, "right") - 1
            inside = (j >= 0) & (cover["group"][j] == runs["group"]) & (cover["scan"][j] == runs["scan"]) \
                & (ends <= cover["hi"][j].astype(np.int64))
            if not inside.all():
                raise Refused(f"runs/{what} holds a run the product does not speak for")
        if int(runs["count"].astype(np.int64).sum()) != len(values):
            raise Refused(f"values/{what} is not as long as its runs")
        floor = reduce.FLOORS[what]
        if floor is None and len(values) != int((cover["hi"].astype(np.int64) - cover["lo"]).sum()):
            raise Refused(f"values/{what} does not hold every channel the product speaks for")
        if floor is not None and not (values > np.float32(floor)).all():
            raise Refused(f"values/{what} holds a value that does not stand above its floor")
    if len(tables["drifts/steady"]) != len(tables["values/steady"]):
        raise Refused("drifts/steady is not as long as values/steady")
    if "without_windows" in header:
        count = {whose: {"never_events": 0, "could_be_events": 0} for whose in ("slice", "planted")}
        for kind in reduce.KINDS:
            for row in tables[f"hits/{kind}"][tables[f"hits/{kind}"]["kept"] == 0]:
                count["planted" if row["group"] else "slice"]["could_be_events" if row["could"] else
                                                               "never_events"] += 1
        if header["without_windows"] != count:
            raise Refused("the product's header does not count the hits left without their windows as its tables do")


def consistent(header, tables):
    """Refuses a product whose own tables do not hold together, with nothing fetched, and says for each search
    whether its list of hits is held whole. What is held, of the slice's own tables (group 0):

    The hits of each search stand above its threshold, strongest first, no two within KEEP_APART, MOST at most.
    A peak of the first scan on the target above the threshold has a hit of the list within KEEP_APART of it. This
    is held for every such peak where the list is whole, and else for the peaks stronger than the list's weakest
    hit. The list is whole where it is shorter than MOST and its hits' neighbourhoods together hold fewer than the
    20,000 channels the reduction takes hits from, so that neither cut can have left a peak out.
    A hit that is a row of the peaks table has that row's value and drift, and a curved or blinking hit that kept
    its windows has the value its own run holds at its channel.
    A hit that kept its windows is spoken for wherever the judge reads about it (`needs` in reduce/reduce.py).
    Where the product speaks for a scan, a peak above the kept floor is in a run with the same value, and the
    steady search's with the same drift, and no run holds a higher value within PEAK_APART of it; and a channel
    that the runs show to be a separate peak, with its neighbours spoken for, is a row of the peaks table."""
    laid_out(header, tables)
    n, heads, cache = header["channels"], header["heads"], {}
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    if not on:
        raise Refused("the product has no scan on the target")
    first, lists = on[0], {}
    for kind in reduce.KINDS:
        s = reduce.SEARCHES[kind]
        rows = tables[f"hits/{kind}"]
        mine = rows[rows["group"] == 0]
        at = mine["channel"].astype(np.int64)
        if len(mine) > reduce.MOST or not (mine["value"] > np.float32(s.THRESHOLD)).all() \
                or (np.diff(mine["value"]) > 0).any():
            raise Refused(f"hits/{kind} is not at most {reduce.MOST} hits above the threshold, the strongest first")
        if len(at) > 1 and int(np.diff(np.sort(at)).min()) <= s.KEEP_APART:
            raise Refused(f"hits/{kind} holds two hits within {s.KEEP_APART} channels of each other")
        peaks = tables[f"peaks/{first}/{kind}"]
        lists[kind] = len(mine) < reduce.MOST and len(mine) * (2 * s.KEEP_APART + 1) < CONSIDERED
        bar = np.float32(s.THRESHOLD) if lists[kind] or not len(mine) else mine["value"].min()
        for row in peaks[peaks["value"] > bar]:
            if not len(at) or int(np.abs(at - int(row["channel"])).min()) > s.KEEP_APART:
                raise Refused(f"peaks/{first}/{kind} holds a peak of {float(row['value'])} at channel "
                              f"{int(row['channel'])}, above what makes a hit, and hits/{kind} holds no hit within "
                              f"{s.KEEP_APART} channels of it")
        j = np.searchsorted(peaks["channel"], mine["channel"])
        for h, k in zip(mine, j):
            c, d = int(h["channel"]), float(h["drift"])
            if k < len(peaks) and int(peaks["channel"][k]) == c and not (
                    same_bits(peaks["value"][k], h["value"]) and peaks["drift"][k].tobytes() == h["drift"].tobytes()):
                raise Refused(f"hits/{kind} and peaks/{first}/{kind} say two things of channel {c}")
            if not h["kept"]:
                continue
            if kind != "steady":
                spoken, values, _ = dense(tables, kind, first, c, c + 1, cache)
                if not spoken[0] or not same_bits(values[0], h["value"]):
                    raise Refused(f"hits/{kind} says {float(h['value'])} at channel {c} and the product's own run "
                                  f"there says {float(values[0])}")
            for i, what, lo, hi in reduce.needs(kind, c, d, heads, on, off, n):
                if not spoken_for(tables, what, i, lo, hi, cache):
                    raise Refused(f"hits/{kind} says the hit at channel {c} kept its windows, and the product does "
                                  f"not speak for channels {lo} to {hi} of scan {i}, which the judge reads of it")
    held = header["peaks"]["held"]
    for i in range(len(heads)):
        for kind in reduce.KINDS:
            clo, chi = kept_of(tables, kind, i, cache)[:2]
            if not len(clo):
                continue
            name, floor = f"peaks/{i}/{kind}", np.float32(reduce.FLOORS[kind])
            peaks = tables[name]
            stands = max(np.float64(floor), np.float64(np.float32(reduce.PEAK_FLOOR[kind])), np.float64(held[i][kind]))
            for a, b in zip(clo.tolist(), chi.tolist()):
                _spoken, values, drifts = dense(tables, kind, i, a, b, cache)
                rows = peaks[np.searchsorted(peaks["channel"], a):np.searchsorted(peaks["channel"], b)]
                for row in rows[rows["value"] > floor]:
                    c = int(row["channel"])
                    if not same_bits(values[c - a], row["value"]) or (
                            kind == "steady" and not same_bits(drifts[c - a], row["drift"])):
                        raise Refused(f"{name} holds a peak of {float(row['value'])} at channel {c}, where the "
                                      f"product speaks for the scan, and its run there says {float(values[c - a])}")
                    if values[max(0, c - a - reduce.PEAK_APART):c - a + reduce.PEAK_APART + 1].max() > row["value"]:
                        raise Refused(f"{name} holds a peak at channel {c} and a run holds a higher value within "
                                      f"{reduce.PEAK_APART} channels of it")
                top = maximum_filter1d(values, 2 * reduce.PEAK_APART + 1, mode="constant", cval=-np.inf)
                for k in np.flatnonzero((values == top) & (values > stands)).tolist():
                    if (k < reduce.PEAK_APART and a > 0) or (k + reduce.PEAK_APART >= b - a and b < n):
                        continue  # a neighbour the product does not speak for may stand higher
                    if (values[max(0, k - reduce.PEAK_APART):k] == values[k]).any():
                        continue  # an equal neighbour below: which of the two is the peak is the reduction's to say
                    if not (rows["channel"] == a + k).any():
                        raise Refused(f"the product's run of {kind} in scan {i} stands as a separate peak of "
                                      f"{float(values[k])} at channel {a + k}, and {name} holds no such row")
    return lists


def held_together(product, source, manifest=None):
    """The product's and the source's headers and tables, refused where the two are not one slice's, where the
    source is not of the cadence it names as the manifest lays it out, where the product is not one this copy's
    reduction made, or where the product's own tables do not hold together. Nothing is fetched."""
    header, tables = whole(product, "product")
    try:
        said, _chunks = sources.opened(source)
        whole(source, "source")
        sources.held_to_cadence(said, manifest)
    except sources.Refused as e:
        raise Refused(f"the source: {e}")
    if header.get("what") != PRODUCT:
        raise Refused("the first file is not a product")
    if header.get("reduction") != reduce.named():
        raise Refused(f"the product was made by reduction {header.get('reduction')} and this copy's is "
                      f"{reduce.named()}: an audit makes the sums with the code the product was made with")
    peaks = header.get("peaks", {})
    if (peaks.get("floors"), peaks.get("apart"), peaks.get("most")) != (reduce.PEAK_FLOOR, reduce.PEAK_APART,
                                                                        reduce.PEAK_MOST):
        raise Refused("the product's peaks were not taken with this copy's floors")
    meta = header.get("meta") or {}
    if meta.get("samples") != said["samples"]:
        raise Refused(f"the product is of samples {meta.get('samples')} and the source of {said['samples']}")
    for key in ("cadence", "slice"):
        if key in meta and meta[key] != said[key]:
            raise Refused(f"the product says {key} {meta[key]} and the source {said[key]}")
    if "source" in meta and meta["source"] != packed.name(source):
        raise Refused(f"the product names the source {meta['source']} and this one is {packed.name(source)}")
    if header.get("channels") != said["channels"]:
        raise Refused("the product and the source are not of as many channels")
    heads = sources.heads_of(said)
    if len(header.get("heads", [])) != len(heads):
        raise Refused("the product and the source are not of as many scans")
    for i, (mine, theirs) in enumerate(zip(header["heads"], heads)):
        for key in sorted({"fch1", "foff", "tsamp", "tstart", "on"} | set(mine)):
            if mine.get(key) != theirs.get(key) or type(mine.get(key)) is not type(theirs.get(key)):
                raise Refused(f"scan {i}: the product's head says {key} {mine.get(key)} and the source's "
                              f"{theirs.get(key)}")
    for i in range(len(heads)):
        for kind in reduce.KINDS:
            rows = tables.get(f"peaks/{i}/{kind}")
            try:
                floor, capped = peaks["held"][i][kind], peaks["capped"][i][kind]
            except (KeyError, IndexError, TypeError):
                raise Refused(f"the product's header says nothing of peaks/{i}/{kind}")
            if rows is None or rows.dtype != reduce.PEAKS[kind] or rows.ndim != 1:
                raise Refused(f"the product has no table peaks/{i}/{kind} of channel, value and drift")
            channels = rows["channel"].astype(np.int64)
            if len(rows) and (channels[-1] >= said["channels"] or (np.diff(channels) <= 0).any()):
                raise Refused(f"peaks/{i}/{kind} is not in the order of its channels, each once, within the slice")
            if capped is True and (len(rows) != reduce.PEAK_MOST or not floor >= reduce.PEAK_FLOOR[kind]):
                raise Refused(f"peaks/{i}/{kind} says it was capped and is not {reduce.PEAK_MOST} rows")
            if capped is not True and (capped is not False or floor != reduce.PEAK_FLOOR[kind]
                                       or len(rows) > reduce.PEAK_MOST):
                raise Refused(f"peaks/{i}/{kind} was not capped and does not hold its floor")
            under = ~(rows["value"] >= np.float64(floor)) if capped else ~(rows["value"] > np.float32(floor))
            if under.any():
                raise Refused(f"peaks/{i}/{kind} has a row at channel {int(channels[under][0])} that does not stand "
                              f"above the floor its header says holds")
    try:
        consistent(header, tables)
    except (KeyError, IndexError, TypeError) as e:
        raise Refused(f"the product's tables are not laid out as the reduction lays them out: {e!r}")
    return header, tables, said


def drawn(product_name, source_name, salt, k, scans, windows):
    """Draw k: a scan and a window, from SHA-256 of the two names, the salt and k."""
    text = f"{product_name}\n{source_name}\n{salt}\n{k}\n".encode()
    number = int.from_bytes(hashlib.sha256(text).digest(), "big")
    return number % scans, (number // scans) % windows


def peaks_in(values, drifts, at, lo, hi, floor, kind="steady"):
    """The rows of the separate peaks above `floor` whose channels are from lo to hi, hi left out, from sums that
    begin at channel `at` of the scan: `separate` in reduce/reduce.py with no cap, line for line, then the window
    cut out. A peak stands where no channel within PEAK_APART either side is higher and none within PEAK_APART
    below it is equal."""
    top = maximum_filter1d(values, 2 * reduce.PEAK_APART + 1, mode="constant", cval=-np.inf)
    found = np.flatnonzero((values == top) & (values > np.float32(floor)))
    if len(found) > 1:
        alone = np.ones(len(found), dtype=bool)
        alone[1:] = np.diff(found) > reduce.PEAK_APART
        found = found[alone]
    found = found[(found + at >= lo) & (found + at < hi)]
    rows = np.zeros(len(found), dtype=reduce.PEAKS[kind])
    rows["channel"], rows["value"], rows["drift"] = found + at, values[found], drifts[found]
    return rows


def said_of(row):
    """A row as the report gives it: its value and drift, each the 32-bit float written as a 64-bit one."""
    return None if row is None else {"value": float(row["value"]), "drift": float(row["drift"])}


def unlike(table, said, mine, floor, capped):
    """The first difference between a table's rows in a window and the archive's peaks there, or None. Where the
    table was capped, a peak of the archive's at the floor exactly may be missing from the table."""
    theirs = {int(r["channel"]): r for r in said}
    ours = {int(r["channel"]): r for r in mine}
    for c in sorted(set(theirs) | set(ours)):
        a, b = theirs.get(c), ours.get(c)
        if a is not None and b is not None and a.tobytes() == b.tobytes():
            continue
        if a is None and capped and not b["value"] > np.float64(floor):
            continue
        last = (a is not None and b is not None and a["drift"].tobytes() == b["drift"].tobytes()
                and np.nextafter(a["value"], b["value"]) == b["value"])
        return {"table": table, "channel": c, "product": said_of(a), "archive": said_of(b),
                "one_unit_in_the_last_place": bool(last)}
    return None


def sums_of(source, archive, scan, lo, hi, n, cost):
    """A scan's sums around channels lo to hi, from a stamp of them and MARGIN channels either side, cut at the
    slice's ends: the stamp's first channel, which is even as the curved search's pairs are, and `searched` in
    reduce/reduce.py of the stamp. `cost` is added to."""
    at, end = max(0, lo - MARGIN), min(n, hi + MARGIN)
    at -= at % 2
    xs, _heads, spent = stamps.stamp(source, archive, at, end, scan)
    cost["requests"] += spent["requests"]
    cost["bytes"] += spent["bytes"]
    return at, reduce.searched(np.asarray(xs[0], dtype=np.float32))


def kept_differs(tables, cache, scan, lo, hi, at, found, group=0):
    """The first difference between the sums the product keeps of a group in channels lo to hi of a scan and the
    same sums made again, which begin at channel `at`, or None. Where the product speaks for a channel, its kept
    value is the sum where that stands above the kind's floor and nothing where it does not, and the steady search's
    drift is beside it."""
    for what in reduce.WHATS:
        spoken, values, drifts = dense(tables, what, scan, lo, hi, cache, group)
        if not spoken.any():
            continue
        sums, drift = reduce.arrays(found, what)
        sums = np.ascontiguousarray(sums[lo - at:hi - at], dtype=reduce.MADE[what])
        floor = reduce.FLOORS[what]
        mine = sums if floor is None else np.where(sums > np.float32(floor), sums, sums.dtype.type(-np.inf))
        bits = np.uint64 if mine.dtype.itemsize == 8 else np.uint32
        wrong = np.flatnonzero(spoken & (mine.view(bits) != values.view(bits)))
        if len(wrong):
            k = int(wrong[0])
            return {"table": f"values/{what}", "scan": scan, "channel": lo + k, "product": float(values[k]),
                    "archive": float(mine[k]),
                    "one_unit_in_the_last_place": bool(np.nextafter(values[k], mine[k]) == mine[k])}
        if what == "steady":
            theirs = np.ascontiguousarray(drift[lo - at:hi - at], dtype=reduce.DRIFTS)
            wrong = np.flatnonzero(spoken & (mine > -np.inf) & (theirs.view(np.uint32) != drifts.view(np.uint32)))
            if len(wrong):
                k = int(wrong[0])
                return {"table": "drifts/steady", "scan": scan, "channel": lo + k, "product": float(drifts[k]),
                        "archive": float(theirs[k]), "one_unit_in_the_last_place": False}
    return None


def differs_in(header, tables, cache, scan, lo, hi, at, found):
    """The first difference between what the product says of channels lo to hi of a scan and the archive's sums
    there, which begin at channel `at`, or None. Held, in this order: the rows of the three peaks tables; then,
    where the product speaks for the slice's own sums of any kind, each channel's kept value, which is the sum where
    it stands above the kind's floor and nothing where it does not, and the steady search's drift beside it; then,
    in the first scan on the target, the value and the drift of each hit of the slice's own."""
    for kind in reduce.KINDS:
        name = f"peaks/{scan}/{kind}"
        rows = tables[name]
        said = rows[(rows["channel"] >= lo) & (rows["channel"] < hi)]
        floor, capped = header["peaks"]["held"][scan][kind], header["peaks"]["capped"][scan][kind]
        mine = peaks_in(reduce.best_of(found, kind), found["steady"][1], at, lo, hi, reduce.PEAK_FLOOR[kind], kind)
        differs = unlike(name, said, mine, floor, capped)
        if differs:
            return {"scan": scan, **differs}
    differs = kept_differs(tables, cache, scan, lo, hi, at, found)
    if differs:
        return differs
    first = next(i for i, h in enumerate(header["heads"]) if h["on"])
    for kind in reduce.KINDS if scan == first else ():
        rows = tables[f"hits/{kind}"]
        for row in rows[(rows["group"] == 0) & (rows["channel"] >= lo) & (rows["channel"] < hi)]:
            k = int(row["channel"]) - at
            sums, drift = reduce.best_of(found, kind)[k], found["steady"][1][k]
            if not same_bits(sums, row["value"]) or not same_bits(drift, row["drift"]):
                return {"table": f"hits/{kind}", "scan": scan, "channel": int(row["channel"]),
                        "product": said_of(row), "archive": {"value": float(sums), "drift": float(drift)},
                        "one_unit_in_the_last_place": bool(same_bits(drift, row["drift"]) and
                                                           np.nextafter(row["value"], sums) == sums)}
    return None


def reads_of(header, kind, row):
    """What a full check of one hit of the slice's own holds: for each scan, the channels from the lowest to the
    highest the product keeps anything about the hit in (`needs` in reduce/reduce.py), and in the first scan on the
    target the hit's own neighbourhood of KEEP_APART channels either side. With them, the reads themselves."""
    n, heads = header["channels"], header["heads"]
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    c, apart = int(row["channel"]), reduce.SEARCHES[kind].KEEP_APART
    reads = [r for r in reduce.needs(kind, c, float(row["drift"]), heads, on, off, n) if r[3] > r[2]]
    spans = {on[0]: [max(0, c - apart), min(n, c + apart + 1)]}
    for i, _what, lo, hi in reads:
        spans[i] = [min(lo, spans[i][0]), max(hi, spans[i][1])] if i in spans else [lo, hi]
    return spans, reads


def hit_checked(header, tables, source, archive, cache, kind, r, cost):
    """One hit of the slice's own checked in full against the archive: row r of hits/<kind>. Everything the product
    keeps about the hit is made again from stamps, by the reduction's own functions, and held value for value: in
    every scan its windows touch, all that `differs_in` holds, from the lowest channel the judge reads of the hit
    to the highest; that the product speaks for each of those reads where the hit kept its windows; that no
    stronger sum stands within KEEP_APART of the hit but one a stronger hit of the list accounts for; the mark
    `could`, asked again with `could_be`; and the hit's row of fresh_plain. What it says: the scans looked at,
    whether all of it agreed, and the first difference."""
    t0, spent = time.time(), dict(cost)
    n, heads = header["channels"], header["heads"]
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first, later, row, s = on[0], on[1:], tables[f"hits/{kind}"][r], reduce.SEARCHES[kind]
    c, d = int(row["channel"]), float(row["drift"])
    spans, reads = reads_of(header, kind, row)
    out = {"kind": kind, "channel": c, "scans": sorted(spans), "agreed": False, "difference": None}

    def done(difference=None, why=None):
        out.update({"agreed": difference is None and why is None, "difference": difference,
                    "requests": cost["requests"] - spent["requests"], "bytes": cost["bytes"] - spent["bytes"],
                    "seconds": round(time.time() - t0, 2)})
        if why:
            out["not_checked"] = why
        return out

    if any(hi - lo > WIDEST for lo, hi in spans.values()):
        return done(why=f"the judge reads more than {WIDEST} channels of one scan about this hit, which is more "
                        "than stamps are fetched for: a whole reading checks it")
    shifted = {}
    for i in sorted(spans):
        lo, hi = spans[i]
        at, found = sums_of(source, archive, i, lo, hi, n, cost)
        differs = differs_in(header, tables, cache, i, lo, hi, at, found)
        if differs:
            return done(differs)
        shifted[i] = {k: reduce.Shifted(found[k], at, n) for k in ("curved", "blinking", "plain", "wide")}
        shifted[i]["steady"] = (reduce.Shifted(found["steady"][0], at, n), reduce.Shifted(found["steady"][1], at, n))
    if row["kept"]:
        for i, what, lo, hi in reads:
            if not spoken_for(tables, what, i, lo, hi, cache):
                return done({"table": f"cover/{what}", "scan": i, "channel": lo, "product": None, "archive": None,
                             "why": "the product does not speak for channels the judge reads about this hit"})
    best = reduce.best_of(shifted[first], kind)
    rows = tables[f"hits/{kind}"]
    others = rows[(rows["group"] == 0) & (rows["value"] > row["value"])]["channel"].astype(np.int64)
    lo, hi = spans[first]
    for k in (lo + np.flatnonzero(best[lo:hi] > row["value"])).tolist():
        if not len(others) or int(np.abs(others - k).min()) > s.KEEP_APART:
            return done({"table": f"hits/{kind}", "scan": first, "channel": k, "product": None,
                         "archive": {"value": float(best[k])},
                         "why": "a stronger sum stands within KEEP_APART of the hit and no stronger hit of the list "
                                "accounts for it"})
    could = bool(reduce.could_be(kind, c, d, heads, on, off, n, lambda i: shifted[i]))
    if could != bool(row["could"]):
        return done({"table": f"hits/{kind}", "scan": first, "channel": c, "product": {"could": bool(row["could"])},
                     "archive": {"could": could}})
    if kind != "steady" and row["kept"]:
        for t, i in enumerate(later):
            after, before = shifted[i]["plain"], shifted[first]["plain"]
            lo, hi = max(0, c - reduce.WIDE), min(n, c + reduce.WIDE + 1)
            new = after[lo:hi][reduce.fresh(after, before, lo, hi, reduce.narrow(heads, on, i), reduce.STANDS)]
            top = np.float32(new.max() if len(new) else -np.inf)
            if not same_bits(top, tables[f"fresh_plain/{kind}"][r, t]):
                return done({"table": f"fresh_plain/{kind}", "scan": i, "channel": c,
                             "product": float(tables[f"fresh_plain/{kind}"][r, t]), "archive": float(top),
                             "one_unit_in_the_last_place": False})
    return done()


def events_of(header, tables):
    """The hits the judge says are events, each as its search and its row of hits/<search>."""
    try:
        events = judges.judge(header, tables)["events"]
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise Refused(f"the judge does not read the product: {e}")
    first = next(h for h in header["heads"] if h["on"])
    out = []
    for e in events:
        rows = tables[f"hits/{e['kind']}"]
        mine = np.flatnonzero(rows["group"] == 0)
        place = (e["frequency_mhz"] - first["fch1"]) / first["foff"]
        near = np.abs(rows["channel"][mine].astype(np.float64) - place) if len(mine) else np.array([np.inf])
        if near.min() > 1:
            raise Refused(f"the judge gives an event at {e['frequency_mhz']} MHz and hits/{e['kind']} holds no hit "
                          "there")
        out.append((e["kind"], int(mine[int(np.argmin(near))])))
    return out


def left_of(tables, names, salt):
    """The hits of the slice's own left without their windows, as (search, row of hits/<search>), the ones of them
    checked in full, and how those were picked: all of them where there are LEFT_ALL or fewer, else LEFT_DRAWS drawn
    with replacement from SHA-256 of the two names, the salt, `left` and k, as the windows are drawn, and none where
    there are more and no salt, since a draw with no salt is the maker's to foresee."""
    left = [(kind, int(r)) for kind in reduce.KINDS
            for r in np.flatnonzero((tables[f"hits/{kind}"]["group"] == 0) & (tables[f"hits/{kind}"]["kept"] == 0))]
    if len(left) <= LEFT_ALL:
        return left, left, "all"
    if not salt:
        return left, [], "none: there are more than LEFT_ALL and no salt to draw them by"
    picked = []
    for k in range(LEFT_DRAWS):
        number = int.from_bytes(hashlib.sha256(f"{names[0]}\n{names[1]}\n{salt}\nleft\n{k}\n".encode()).digest(), "big")
        if left[number % len(left)] not in picked:
            picked.append(left[number % len(left)])
    return left, picked, f"{LEFT_DRAWS} drawn by the salt"


def read_from(said, manifest, archive=None, mirror=False):
    """Where an audit reads the recordings, and whether that is a copy of the archive. The cadence's own archive is
    the one its manifest names, held to the places the manifest lists. Any other address, named with `archive` or
    by SECOND_LISTEN_ARCHIVE, is a copy, and is refused unless `mirror` says a copy may be read."""
    c = manifest["cadences"][said["cadence"]]
    own = c["archive"].rstrip("/")
    if not sources.fetch.allowed(c["archive"], manifest):
        raise Refused(f"the cadence {said['cadence']} is kept at {own}, which is no archive this copy reads from")
    address = (archive or os.environ.get("SECOND_LISTEN_ARCHIVE") or own).rstrip("/")
    if address != own and not mirror:
        raise Refused(f"{address} is not the cadence's own archive, {own}. A stamp is held to the lengths of its "
                      "blocks and to no hash, so an audit through a copy shows only that the copy agrees with the "
                      "product. Say --mirror to read a copy all the same; the report then says so.")
    return address, address != own


def audit(product, source, archive=None, draws=None, salt="", at=(), events=None, mirror=False, manifest=None,
          salt_from=None):
    """A product audited against the archive by its source: what the one line of JSON says. `at` is pairs of scan
    and channel to look at, and where a pair is a hit's own place in the first scan on the target the hit is
    checked in full. `draws` windows are drawn besides, 16 where neither `at` nor `events` asks for something else.
    `events` says whether each event the judge reports is checked in full: yes where it is None or True, and with
    True and nothing else asked no window is drawn. Draws need a salt. Raises Refused where the pair does not hold
    together, where draws are asked with no salt, or where the address is a copy and `mirror` is not set."""
    t0 = time.time()
    manifest = manifest or sources.fetch.load_manifest()
    header, tables, said = held_together(product, source, manifest)
    lists = consistent(header, tables)
    chunks = sources.opened(source)[1]
    names = packed.name(product), packed.name(source)
    scans, windows, n = len(said["scans"]), -(-said["channels"] // WINDOW), said["channels"]
    if said["block"] != WINDOW or said["channels"] % 2:
        raise Refused(f"this audits windows of one block of {WINDOW} channels, and the source's are {said['block']}")
    first = next(i for i, h in enumerate(header["heads"]) if h["on"])
    draws = (0 if at or events is True else DRAWS) if draws is None else draws
    if draws and not salt:
        raise Refused("windows are drawn from the two names and a salt, and with no salt the product's maker knew "
                      "the draws before the product was kept. Give --salt, fixed after the reading was on the "
                      "record by something its maker could not choose, or ask only for --at or --events.")
    wanted, hits = [], []
    for scan, channel in at:
        if not (0 <= scan < scans and 0 <= channel < n):
            raise Refused(f"scan {scan}, channel {channel} is not in the slice")
        wanted.append((scan, channel // WINDOW))
        for kind in reduce.KINDS if scan == first else ():
            rows = tables[f"hits/{kind}"]
            hits += [(kind, int(r), "at") for r in np.flatnonzero((rows["group"] == 0) & (rows["channel"] == channel))]
    wanted += [drawn(*names, salt, k, scans, windows) for k in range(draws)]
    if events is not False:
        hits += [(kind, r, "event") for kind, r in events_of(header, tables) if (kind, r, "at") not in hits]
    left, picked, how = left_of(tables, names, salt)
    hits += [(kind, r, "left") for kind, r in picked if (kind, r, "at") not in hits]
    if not wanted and not hits and events is not True:
        raise Refused("an audit looks at one window at least")
    address, copy = read_from(said, manifest, archive, mirror)
    cost, cache, held = {"requests": 0, "bytes": 0}, {}, {"requests": 0, "bytes": 0}
    looked_at = {scan for scan, _ in wanted}
    for kind, r, _why in hits:
        looked_at |= set(reads_of(header, kind, tables[f"hits/{kind}"][r])[0])
    try:
        for scan in range(scans):  # every head is held to its recording, and the chunks of each scan looked at
            spent = sources.held_to_recording(said, chunks, address, scan, None if scan in looked_at else ())
            held = {k: held[k] + spent[k] for k in held}
    except sources.Refused as e:
        raise Refused(f"the source: {e}")
    seen, agreed, first_difference = {}, 0, None
    for scan, window in wanted:
        if (scan, window) not in seen:
            lo, hi = window * WINDOW, min(n, (window + 1) * WINDOW)
            start, found = sums_of(source, address, scan, lo, hi, n, cost)
            seen[(scan, window)] = differs_in(header, tables, cache, scan, lo, hi, start, found)
        differs = seen[(scan, window)]
        agreed += differs is None
        first_difference = first_difference or differs
    checked = []
    for kind, r, why in hits:
        checked.append({"asked_by": why, **hit_checked(header, tables, source, address, cache, kind, r, cost)})
        first_difference = first_difference or checked[-1]["difference"]
    said_out = {"product": names[0], "source": names[1], "cadence": said["cadence"], "slice": said["slice"],
                "read_from": address, "mirror": copy, "salt": salt,
                "salt_from": (salt_from or "not said") if draws else None,
                "draws": len(wanted), "agreed": agreed, "hits_checked": len(checked),
                "hits_agreed": sum(1 for h in checked if h["agreed"]), "first_difference": first_difference,
                "windows": [[scan, window * WINDOW] for scan, window in wanted], "fetched_windows": len(seen),
                "hits": checked, "lists_held_whole": lists,
                "left_without_windows": {"hits": len(left), "checked": len(picked), "how": how},
                "source_held": {"heads": scans, "chunks_of_scans": sorted(looked_at), **held},
                "requests": cost["requests"] + held["requests"], "bytes": cost["bytes"] + held["bytes"],
                "seconds": round(time.time() - t0, 2)}
    if copy:
        said_out["mirror_says"] = MIRROR
    said_out["all_agreed"] = agreed == len(wanted) and all(h["agreed"] for h in checked)
    return said_out


def main(argv):
    opts = {"--archive": None, "--draws": None, "--salt": "", "--salt-from": None, "--manifest": None}
    flags, files, at, i = set(), [], [], 0
    while i < len(argv):
        if argv[i] in ("--events", "--no-events", "--mirror"):
            flags.add(argv[i])
            i += 1
        elif argv[i] in opts or argv[i] == "--at":
            if i + 1 >= len(argv):
                raise SystemExit(__doc__)
            if argv[i] == "--at":
                if not all(v.strip().isdigit() for v in argv[i + 1].split(",")):
                    raise SystemExit(__doc__)
                at.append(tuple(int(v) for v in argv[i + 1].split(",")))
            else:
                opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            files.append(argv[i])
            i += 1
    if len(files) != 2 or any(len(a) != 2 for a in at) or not (opts["--draws"] or "0").isdigit() \
            or {"--events", "--no-events"} <= flags:
        raise SystemExit(__doc__)
    product, source = (open(f, "rb").read() for f in files)
    events = True if "--events" in flags else False if "--no-events" in flags else None
    try:
        manifest = sources.fetch.load_manifest()
        if opts["--manifest"]:
            with open(opts["--manifest"], encoding="utf-8") as f:
                manifest = json.load(f)
        said = audit(product, source, opts["--archive"], None if opts["--draws"] is None else int(opts["--draws"]),
                     opts["--salt"], at, events, "--mirror" in flags, manifest,
                     opts["--salt-from"] or ("the command line" if opts["--salt"] else None))
    except (Refused, sources.Refused) as e:
        print(json.dumps({"refused": str(e)}))
        return 2
    print(json.dumps(said))
    return 0 if said["all_agreed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
