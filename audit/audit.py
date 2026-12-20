"""Audits a slice's product against the archive's own bytes, a window at a time, without reading the slice.

    python3 audit/audit.py <product file> <source file> [--archive <base>] [--draws N] [--salt <text>]
                           [--at <scan>,<channel>]

A reading of a slice keeps two things by hash: its product (reduce/reduce.py), which says what stands above the
noise, and its source (read/source.py), which says which bytes of the archive the slice was read from. A whole
reading fetches about 300 MB and takes several minutes. An audit fetches about 1 MB for each window it looks at.

What it does.

1. It holds the pair together. Each file unpacks whole and packs again to the same bytes. The product was made by
   this copy's reduction (its `reduction` is `python3 reduce/reduce.py --name`) and its peaks were taken with this
   copy's floors. The product and the source name the same samples hash, the same number of channels and the same
   six heads, and the same cadence and slice where the product's `meta` names them. A table of peaks is in the
   order of its channels, holds no channel twice and none past the slice's end, holds PEAK_MOST rows where its
   header says it was capped, and no row under the floor its header says holds. A pair that fails any of this is
   refused, with exit 2, before anything is fetched.

2. It draws windows. A slice is 512 windows of WINDOW = 2,048 channels in each of six scans, 3,072 in all; a window
   is one block of the recording. Draw k is SHA-256 of the product's name, the source's name, the salt and k, each
   on a line of its own, read as one whole number: the scan is that number's remainder by the scans, and the
   window the remainder of the rest by the windows. Draws are made with replacement, and a window drawn twice is
   fetched once.

   The salt is what keeps the maker of a product from knowing which windows will be looked at. With no salt the
   draws follow from the two names alone, and a maker can try products until the draws miss what was made up. So
   the salt is fixed after the product is on the record, from something the maker could not have known then: the
   hash of a later line of the record, or a number the auditor rolls and says. An audit with a salt fixed
   beforehand, or with none, shows less than the arithmetic below.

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

4. --at <scan>,<channel> looks at the window that holds that channel of that scan, so a claimed hit or event can be
   recomputed. It may be given more than once. With --at and no --draws, only those windows are looked at; with
   neither, 16 are drawn. An audit of no window is refused.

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
   It does not show that a slice no one audited was read.
   It holds only the peaks tables to the archive. The hits and what is kept around them (hits, cover, runs, values,
   fresh_plain) and the planted lines' tables are not recomputed here; a hit of the first scan above its threshold
   is a peak above the floor unless a stronger one stands within 8 channels, so --at on a hit's channel shows that
   something of that height stands there.
   A product that is true to the archive but was judged by other code is not caught here. It is caught by running
   judge/judge.py on the product, which needs no archive at all.
   It trusts the source for where the slice's blocks lie in the recording. A stamp is held to the lengths of the
   blocks the source names and to no hash, since a source keeps a hash of each whole chunk; a source is held to
   the archive by `read_by` in read/source.py, which reads the whole slice, and to the slice by two readers who
   make the same source on their own.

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
import packed  # noqa: E402
import reduce  # noqa: E402
import source as sources  # noqa: E402
import stamp as stamps  # noqa: E402

WINDOW = 2048  # channels a draw looks at: one block of the recording
MARGIN = 6144  # channels fetched either side of a window: three blocks
WHITENS = 6000  # channels either side that decide a whitened value: six running means of 2,001 channels
SEARCHES = 107  # channels either side of a whitened value that a search's sum reads, at most: the curved search's
JUDGES = 2 * reduce.PEAK_APART  # channels either side of a sum that decide whether it is a separate peak
DRAWS = 16  # windows drawn where none is asked for
PRODUCT = "second-listen product 1"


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


def held_together(product, source):
    """The product's and the source's headers and tables, refused where the two are not one slice's or the product
    is not one this copy's reduction made."""
    header, tables = whole(product, "product")
    try:
        said, _chunks = sources.opened(source)
        whole(source, "source")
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
    if header.get("channels") != said["channels"]:
        raise Refused("the product and the source are not of as many channels")
    heads = sources.heads_of(said)
    if len(header.get("heads", [])) != len(heads):
        raise Refused("the product and the source are not of as many scans")
    for i, (mine, theirs) in enumerate(zip(header["heads"], heads)):
        for key in ("fch1", "foff", "tsamp", "tstart", "on"):
            if mine.get(key) != theirs.get(key):
                raise Refused(f"scan {i}: the product's head says {key} {mine.get(key)} and the source's "
                              f"{theirs.get(key)}")
    for i in range(len(heads)):
        for kind in reduce.KINDS:
            rows = tables.get(f"peaks/{i}/{kind}")
            try:
                floor, capped = peaks["held"][i][kind], peaks["capped"][i][kind]
            except (KeyError, IndexError, TypeError):
                raise Refused(f"the product's header says nothing of peaks/{i}/{kind}")
            if rows is None or rows.dtype != reduce.PEAK or rows.ndim != 1:
                raise Refused(f"the product has no table peaks/{i}/{kind} of channel, value and drift")
            channels = rows["channel"].astype(np.int64)
            if len(rows) and (channels[-1] >= said["channels"] or (np.diff(channels) <= 0).any()):
                raise Refused(f"peaks/{i}/{kind} is not in the order of its channels, each once, within the slice")
            if capped is True and (len(rows) != reduce.PEAK_MOST or not floor >= reduce.PEAK_FLOOR[kind]):
                raise Refused(f"peaks/{i}/{kind} says it was capped and is not {reduce.PEAK_MOST} rows")
            if capped is not True and (capped is not False or floor != reduce.PEAK_FLOOR[kind]
                                       or len(rows) > reduce.PEAK_MOST):
                raise Refused(f"peaks/{i}/{kind} was not capped and does not hold its floor")
            under = ~(rows["value"] >= np.float32(floor)) if capped else ~(rows["value"] > np.float32(floor))
            if under.any():
                raise Refused(f"peaks/{i}/{kind} has a row at channel {int(channels[under][0])} that does not stand "
                              f"above the floor its header says holds")
    return header, tables, said


def drawn(product_name, source_name, salt, k, scans, windows):
    """Draw k: a scan and a window, from SHA-256 of the two names, the salt and k."""
    text = f"{product_name}\n{source_name}\n{salt}\n{k}\n".encode()
    number = int.from_bytes(hashlib.sha256(text).digest(), "big")
    return number % scans, (number // scans) % windows


def peaks_in(values, drifts, at, lo, hi, floor):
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
    rows = np.zeros(len(found), dtype=reduce.PEAK)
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
        if a is None and capped and not b["value"] > np.float32(floor):
            continue
        last = (a is not None and b is not None and a["drift"].tobytes() == b["drift"].tobytes()
                and np.nextafter(a["value"], b["value"]) == b["value"])
        return {"table": table, "channel": c, "product": said_of(a), "archive": said_of(b),
                "one_unit_in_the_last_place": bool(last)}
    return None


def looked(header, tables, source, archive, scan, window, cost):
    """One window of one scan looked at: the first difference between the product and the archive there, or None.
    `cost` is added to."""
    n = header["channels"]
    lo, hi = window * WINDOW, min(n, (window + 1) * WINDOW)
    at, end = max(0, lo - MARGIN), min(n, hi + MARGIN)
    xs, _heads, spent = stamps.stamp(source, archive, at, end, scan)
    cost["requests"] += spent["requests"]
    cost["bytes"] += spent["bytes"]
    found = reduce.searched(np.asarray(xs[0], dtype=np.float32))
    for kind in reduce.KINDS:
        name = f"peaks/{scan}/{kind}"
        rows = tables[name]
        said = rows[(rows["channel"] >= lo) & (rows["channel"] < hi)]
        floor, capped = header["peaks"]["held"][scan][kind], header["peaks"]["capped"][scan][kind]
        mine = peaks_in(reduce.best_of(found, kind), found["steady"][1], at, lo, hi, reduce.PEAK_FLOOR[kind])
        differs = unlike(name, said, mine, floor, capped)
        if differs:
            return differs
    return None


def audit(product, source, archive=None, draws=None, salt="", at=()):
    """A product audited against the archive by its source: what the one line of JSON says. `at` is pairs of scan
    and channel to look at; `draws` windows are drawn besides, 16 where neither is given. Raises Refused where the
    pair does not hold together."""
    t0 = time.time()
    header, tables, said = held_together(product, source)
    names = packed.name(product), packed.name(source)
    scans, windows = len(said["scans"]), -(-said["channels"] // WINDOW)
    if said["block"] != WINDOW or said["channels"] % 2:
        raise Refused(f"this audits windows of one block of {WINDOW} channels, and the source's are {said['block']}")
    draws = (0 if at else DRAWS) if draws is None else draws
    wanted = []
    for scan, channel in at:
        if not (0 <= scan < scans and 0 <= channel < said["channels"]):
            raise Refused(f"scan {scan}, channel {channel} is not in the slice")
        wanted.append((scan, channel // WINDOW))
    wanted += [drawn(*names, salt, k, scans, windows) for k in range(draws)]
    if not wanted:
        raise Refused("an audit looks at one window at least")
    cost, seen, agreed, first = {"requests": 0, "bytes": 0}, {}, 0, None
    for scan, window in wanted:
        if (scan, window) not in seen:
            seen[(scan, window)] = looked(header, tables, source, archive, scan, window, cost)
        differs = seen[(scan, window)]
        agreed += differs is None
        first = first or differs
    return {"product": names[0], "source": names[1], "cadence": said["cadence"], "slice": said["slice"],
            "salt": salt, "draws": len(wanted), "agreed": agreed, "first_difference": first,
            "windows": [[scan, window * WINDOW] for scan, window in wanted], "fetched_windows": len(seen),
            "requests": cost["requests"], "bytes": cost["bytes"], "seconds": round(time.time() - t0, 2)}


def main(argv):
    opts, files, at, i = {"--archive": None, "--draws": None, "--salt": ""}, [], [], 0
    while i < len(argv):
        if argv[i] in opts or argv[i] == "--at":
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
    if len(files) != 2 or any(len(a) != 2 for a in at) or not (opts["--draws"] or "0").isdigit():
        raise SystemExit(__doc__)
    product, source = (open(f, "rb").read() for f in files)
    try:
        said = audit(product, source, opts["--archive"], None if opts["--draws"] is None else int(opts["--draws"]),
                     opts["--salt"], at)
    except (Refused, sources.Refused) as e:
        print(json.dumps({"refused": str(e)}))
        return 2
    print(json.dumps(said))
    return 0 if said["agreed"] == said["draws"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
