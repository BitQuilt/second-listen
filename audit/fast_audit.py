"""Audits a slice's fast product against the archive's own bytes, a window at a time, without reading the slice.

    python3 audit/fast_audit.py <fast product> <product> <source> [--archive <base>] [--mirror] [--manifest <file>]
                                [--draws N --salt <text> [--salt-from <words>]] [--at <scan>,<channel>]...

It is audit/audit.py's audit for the fourth search. The fast product (reduce/fast_reduce.py) says what the fast
search found in a slice, and judge/fast_judge.py reads it alone, so a fast product with a hit taken out or made up
is judged as if it were true. This holds it to the recordings, as audit.py holds the product.

What it does.

1. It holds the three blobs together, with nothing fetched: the product and its source as audit.py's
   `held_together` holds them, then the fast product to both (`fast_held`) and to itself (`consistent`, which says
   each rule). A set that fails is refused, with exit 2.

2. It draws windows of one scan, WINDOW = 2,048 channels each, as audit.py draws them, from the fast product's name,
   the source's name, the salt and the draw's number. Draws with no salt are refused, for audit.py's reason. For
   each it fetches a stamp of the window and MARGIN = 8,192 channels either side, makes the fast sums of it with the
   reduction's own functions, and holds what the fast product says there to them bit for bit: the rows of
   fast_peaks/<scan>, the sums it speaks for with their drifts and levels, and in the first scan on the target the
   hits.

   Why four blocks and not audit.py's three. A whitened value is decided by samples within 6,000 channels of it. The
   fast search's widest track, 58 sixteenths of a channel of 8 a time sample over 16 time samples, reaches 448
   channels, its boxcar 16 more, a level's channel 7 more, and a separate peak is decided by sums within 16: 6,487
   in all, past three blocks and well within four.

3. It checks hits of the slice's own in full (`hit_checked`): every event the fast judge reports, every hit --at
   names by its scan and channel, and the hits left without their windows, all of them where there are LEFT_ALL or
   fewer and else LEFT_DRAWS drawn by the salt. The last are the ones a maker would hide an event among: a hit
   marked `could` 0 is never judged, and the mark is held only here.

   What "bit for bit" rests on is what audit.py says of it: a running mean begun elsewhere can round otherwise in the
   last place. Counted on every other window of one scan of slices 108, 169 and 186, cut as a stamp is cut, 2 fast
   sums of 1,572,864 differed, and none of 7,750 peaks. A difference is marked `one_unit_in_the_last_place` where it
   may be that and no more.

4. It prints one line of JSON as audit.py does, and ends with 0 where all it looked at agreed, 1 where something
   differs and 2 where the set is refused.

What it does not show. All that audit.py says of itself holds here: it is a sample, it does not show who read the
slice, and a copy of the archive is taken at its word. The hits past the list's end, the header's `beyond`, are a
count and no more: that there are so many is not checked, and the judge counts each as unjudged, so the count can
hide no event behind a slice said to be quiet. What the fast product says of the planted lines is held here to the
judge's own rules alone: audit/planted.py makes the windows they were found in again.
"""
import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audit as audits  # noqa: E402  (it puts the reduction, the judges and the archive's readers on the path)
import fast  # noqa: E402
import fast_judge as judges  # noqa: E402
import fast_reduce as reduce  # noqa: E402
from audit import LEFT_ALL, LEFT_DRAWS, MIRROR, WINDOW, Refused, packed, sources, stamps  # noqa: E402

MARGIN = 8192  # channels fetched either side of what is looked at: four blocks
DRAWS = 16  # windows drawn where none is asked for


def fast_held(data, product, header, said):
    """The fast product's header and tables, refused where it does not unpack whole, was not made by this copy's fast
    reduction, or is not of the product and the source beside it: it names the product and has its samples, its
    channels and its heads."""
    mine, tables = audits.whole(data, "fast product")
    if mine.get("reduction") != reduce.named():
        raise Refused(f"the fast product was made by fast reduction {mine.get('reduction')!r} and this copy's is "
                      f"{reduce.named()}")
    if mine.get("product") != packed.name(product):
        raise Refused(f"the fast product names the product {mine.get('product')!r}, not this one")
    if (mine.get("meta") or {}).get("samples") != said["samples"]:
        raise Refused("the fast product is of other samples than the source")
    if mine.get("channels") != header["channels"] or mine.get("heads") != header["heads"]:
        raise Refused("the fast product's channels or heads are not the product's")
    why = judges.refused(mine, tables, len(data))
    if why:
        raise Refused(f"the fast judge does not read the fast product: {why}")
    return mine, tables


def spoken_of(tables, n, scan, group=0):
    """What the fast product keeps of a group's sums in one scan, channel by channel: whether it speaks for the
    channel, the sum, -inf where it is in no run, its drift and its level. Group 0 is the slice's own and group g the
    g-th planted line's."""
    spoken = np.zeros(n, dtype=bool)
    values, drifts = np.full(n, -np.inf, dtype=np.float32), np.zeros(n, dtype=np.int32)
    levels = np.zeros(n, dtype=np.uint8)
    cover, runs = tables["fast_cover"], tables["fast_runs"]
    for row in cover[(cover["group"] == group) & (cover["scan"] == scan)]:
        spoken[int(row["lo"]):int(row["hi"])] = True
    begins = np.cumsum(runs["count"], dtype=np.int64) - runs["count"]
    for r in np.flatnonzero((runs["group"] == group) & (runs["scan"] == scan)):
        a, count, at = int(runs["start"][r]), int(runs["count"][r]), int(begins[r])
        values[a:a + count] = tables["fast_values"][at:at + count]
        drifts[a:a + count] = tables["fast_drifts"][at:at + count]
        levels[a:a + count] = tables["fast_levels"][at:at + count]
    return spoken, values, drifts, levels


def rows_of(at, best, drift16, level, base=0):
    """Rows of a table of fast peaks at channels `at` of sums that begin at channel `base` of the scan."""
    rows = np.zeros(len(at), dtype=reduce.PEAK)
    rows["channel"], rows["value"], rows["drift16"], rows["level"] = at + base, best[at], drift16[at], level[at]
    return rows


def said_of(row):
    return None if row is None else {"value": float(row["value"]), "drift16": int(row["drift16"]),
                                     "level": int(row["level"])}


def same(a, b):
    """Whether two rows say one sum: the value bit for bit, the drift and the level."""
    return said_of(a) == said_of(b)


def consistent(header, tables):
    """Refuses a fast product whose own tables do not hold together, with nothing fetched. What is held, of the
    slice's own sums:

    Each scan's table of peaks is in the order of its channels, each once and within the slice, no two within
    PEAK_APART, none under the floor the header says holds, and of PEAK_MOST rows where the header says it was cut.
    The hits stand above the threshold, strongest first and the lower channel first among equals, no two within
    KEEP_APART, each at a drift its level searches. There are at most MOST, and `beyond` is 0 where there are fewer.
    A peak of the first scan on the target above the threshold has a hit within KEEP_APART, or, where there are hits
    beyond the list, stands no higher than the list's last. So a hit taken out is refused while its peak stands.
    A hit that is a row of the peaks says what the row says. A hit that kept its windows is spoken for wherever the
    judge reads of it, could be an event, and is not said to be off the target by the sums kept.
    Where the product speaks for a scan, every value stands above FLOOR, a peak there is the sum kept there, and a
    channel the sums kept show to be a separate peak is a row of the table."""
    n, heads = header["channels"], header["heads"]
    first = next(i for i, h in enumerate(heads) if h["on"])
    said, names = header.get("peaks") or {}, {f"fast_peaks/{i}" for i in range(len(heads))} | set(judges.WANTED)
    if (said.get("floor"), said.get("apart"), said.get("most")) != (reduce.PEAK_FLOOR, reduce.PEAK_APART,
                                                                    reduce.PEAK_MOST):
        raise Refused("the fast product's peaks were not taken with this copy's floor")
    if set(tables) != names or any(len(said.get(k) or ()) != len(heads) for k in ("held", "capped")):
        raise Refused("the fast product does not hold exactly the tables the reduction writes")
    for i in range(len(heads)):
        rows, floor, capped = tables[f"fast_peaks/{i}"], said["held"][i], said["capped"][i]
        if rows.dtype != reduce.PEAK or rows.ndim != 1:
            raise Refused(f"fast_peaks/{i} is not of channel, value, drift16 and level")
        at = rows["channel"].astype(np.int64)
        if len(at) and (at[-1] >= n or (np.diff(at) <= reduce.PEAK_APART).any()):
            raise Refused(f"fast_peaks/{i} is not separate peaks in the order of their channels, within the slice")
        if type(capped) is not bool or type(floor) is not float or len(rows) > reduce.PEAK_MOST or \
                (capped and (len(rows) != reduce.PEAK_MOST or not floor >= reduce.PEAK_FLOOR)) or \
                (not capped and floor != reduce.PEAK_FLOOR):
            raise Refused(f"fast_peaks/{i} is not of the rows and the floor its header says")
        if not (rows["value"] >= np.float32(floor) if capped else rows["value"] > np.float32(floor)).all():
            raise Refused(f"fast_peaks/{i} has a row that does not stand above the floor its header says holds")

    hits, peaks = tables["fast_hits"], tables[f"fast_peaks/{first}"]
    if len(hits) and (np.diff(hits["group"].astype(np.int64)) < 0).any():
        raise Refused("fast_hits is not in the order of its groups")
    mine = hits[hits["group"] == 0]
    at, values = mine["channel"].astype(np.int64), mine["value"]
    falls = (np.diff(values) < 0) | ((np.diff(values) == 0) & (np.diff(at) > 0))
    if len(mine) > fast.MOST or not (values > np.float32(fast.THRESHOLD)).all() or not falls.all():
        raise Refused(f"the fast hits are not at most {fast.MOST} above the threshold, the strongest first")
    if len(at) > 1 and int(np.diff(np.sort(at)).min()) <= fast.KEEP_APART:
        raise Refused(f"fast_hits holds two hits within {fast.KEEP_APART} channels of each other")
    if header["beyond"] and len(mine) != fast.MOST:
        raise Refused(f"the fast product counts hits beyond its list, and its list is not of {fast.MOST}")
    level, drift = mine["level"].astype(np.int64), mine["drift16"].astype(np.int64)
    if len(mine) and ((drift % level != 0) | (np.abs(drift) < fast.LOW * level)
                      | (np.abs(drift) > fast.HIGH * level)).any():
        raise Refused("fast_hits holds a hit at a drift its level does not search")
    bar = values.min() if header["beyond"] else np.float32(fast.THRESHOLD)
    for row in peaks[peaks["value"] > bar]:
        if not len(at) or int(np.abs(at - int(row["channel"])).min()) > fast.KEEP_APART:
            raise Refused(f"fast_peaks/{first} holds a peak of {float(row['value'])} at channel "
                          f"{int(row['channel'])}, above what makes a hit, and fast_hits holds no hit within "
                          f"{fast.KEEP_APART} channels of it")
    where = np.searchsorted(peaks["channel"], mine["channel"])
    for h, k in zip(mine, where):
        if k < len(peaks) and peaks["channel"][k] == h["channel"] and not same(h, peaks[k]):
            raise Refused(f"fast_hits and fast_peaks/{first} say two things of channel {int(h['channel'])}")

    kept = [spoken_of(tables, n, i) for i in range(len(heads))]
    for h in mine[mine["kept"] != 0]:
        c = int(h["channel"])
        if not h["could"]:
            raise Refused(f"the fast hit at channel {c} kept its windows and is marked as never an event")
        for i, lo, hi in reads_of(header, h):
            if not kept[i][0][lo:hi].all():
                raise Refused(f"the fast hit at channel {c} says it kept its windows, and the fast product does not "
                              f"speak for channels {lo} to {hi} of scan {i}, which the judge reads of it")
            if not heads[i]["on"] and float(kept[i][1][lo:hi].max()) > reduce.FAINT:
                raise Refused(f"the fast hit at channel {c} is marked as one that could be an event, and the sums "
                              f"kept of scan {i} say it is off the target too")
    for i, (spoken, values, drifts, levels) in enumerate(kept):
        if not spoken.any():
            continue
        runs = tables["fast_runs"]
        runs = runs[(runs["group"] == 0) & (runs["scan"] == i)]
        inside = np.concatenate(([0], np.cumsum(spoken, dtype=np.int64)))
        start, count = runs["start"].astype(np.int64), runs["count"].astype(np.int64)
        if (inside[start + count] - inside[start] != count).any():
            raise Refused(f"a run of fast sums of scan {i} is where the fast product does not speak for the scan")
        held = np.zeros(n, dtype=bool)
        for a, c in zip(start.tolist(), count.tolist()):
            held[a:a + c] = True
        if not (values[held].astype(np.float64) > reduce.FLOOR).all():
            raise Refused(f"the fast sums kept of scan {i} hold one that does not stand above {reduce.FLOOR}")
        rows = tables[f"fast_peaks/{i}"]
        for row in rows[spoken[rows["channel"]]]:
            c = int(row["channel"])
            if said_of(row) != {"value": float(values[c]), "drift16": int(drifts[c]), "level": int(levels[c])}:
                raise Refused(f"fast_peaks/{i} and the fast sums kept say two things of channel {c}")
        shown, _floor, _cut = reduce.separate(values, said["held"][i], most=n)
        apart = reduce.PEAK_APART
        whole = inside[np.minimum(n, shown + apart + 1)] - inside[np.maximum(0, shown - 2 * apart)] == \
            np.minimum(n, shown + apart + 1) - np.maximum(0, shown - 2 * apart)
        lost = np.setdiff1d(shown[whole], rows["channel"])
        if len(lost):
            raise Refused(f"the fast sums kept of scan {i} show a separate peak at channel {int(lost[0])}, and "
                          f"fast_peaks/{i} has no row there")
    return kept


def reads_of(header, row):
    """What the judge reads about one hit of the slice's own, as (scan, lo, hi), where a scan holds any of it."""
    n, heads = header["channels"], header["heads"]
    on, off = ([i for i, h in enumerate(heads) if bool(h["on"]) is want] for want in (True, False))
    k, d16 = int(row["level"]), int(row["drift16"])
    start, out = int(row["channel"]) - int(row["channel"]) % k, []
    for i in off + on[1:]:
        lo, hi = reduce.window(heads, on[0], i, start, k, d16, n)
        if hi > lo:
            out.append((i, lo, hi))
        elif i not in off:
            break  # the judge says not_again here and reads no later scan
    return out


def sums_of(source, archive, scan, lo, hi, n, cost):
    """A scan's fast sums around channels lo to hi, from a stamp of them and MARGIN channels either side, cut at the
    slice's ends and to whole channels of the widest level: the stamp's first channel, and (best, drift16, level)."""
    wide = fast.LEVELS[-1]
    at, end = max(0, lo - MARGIN), min(n, hi + MARGIN)
    at, end = at - at % wide, min(n, end + -end % wide)
    xs, _heads, spent = stamps.stamp(source, archive, at, end, scan)
    cost["requests"] += spent["requests"]
    cost["bytes"] += spent["bytes"]
    sums, bad = reduce.searched(np.asarray(xs[0], dtype=np.float32))
    if bad:
        raise Refused(f"the archive's own samples about channel {lo} of scan {scan} whiten to values that are not "
                      "finite numbers, and a fast product of them is refused by the judge")
    return at, sums


def differs_in(header, tables, kept, scan, lo, hi, at, sums):
    """The first difference between what the fast product says of channels lo to hi of a scan and the archive's fast
    sums there, which begin at channel `at`, or None: the rows of its peaks, then the sums it speaks for with their
    drifts and levels, then, in the first scan on the target, the hits of the slice's own."""
    best, drift16, level = sums

    def unlike(table, c, theirs, mine):
        near = theirs and mine and (theirs["drift16"], theirs["level"]) == (mine["drift16"], mine["level"]) and \
            np.nextafter(np.float32(theirs["value"]), np.float32(mine["value"])) == np.float32(mine["value"])
        return {"table": table, "scan": scan, "channel": int(c), "product": theirs, "archive": mine,
                "one_unit_in_the_last_place": bool(near)}

    def archive_at(c):
        return {"value": float(best[c - at]), "drift16": int(drift16[c - at]), "level": int(level[c - at])}

    name, floor = f"fast_peaks/{scan}", header["peaks"]["held"][scan]
    rows = tables[name]
    theirs = {int(r["channel"]): r for r in rows[(rows["channel"] >= lo) & (rows["channel"] < hi)]}
    found, _floor, _cut = reduce.separate(best, reduce.PEAK_FLOOR, most=len(best))
    ours = {int(r["channel"]): r for r in rows_of(found[(found + at >= lo) & (found + at < hi)], *sums, base=at)}
    for c in sorted(set(theirs) | set(ours)):
        a, b = theirs.get(c), ours.get(c)
        if a is None and header["peaks"]["capped"][scan] and float(b["value"]) <= floor:
            continue  # a capped table holds the strongest, and at its floor exactly a peak may be missing
        if a is None or b is None or not same(a, b):
            return unlike(name, c, said_of(a), said_of(b))
    spoken, values, drifts, levels = (v[lo:hi] for v in kept[scan])
    mine = slice(lo - at, hi - at)
    stands = best[mine].astype(np.float64) > reduce.FLOOR
    wrong = np.flatnonzero(spoken & np.where(
        stands, (values != best[mine]) | (drifts != drift16[mine]) | (levels != level[mine]), values != -np.inf))
    if len(wrong):
        k = int(wrong[0])
        says = {"value": float(values[k]), "drift16": int(drifts[k]), "level": int(levels[k])}
        return unlike("fast_values", lo + k, says if values[k] > -np.inf else None,
                      archive_at(lo + k) if stands[k] else None)
    if scan == next(i for i, h in enumerate(header["heads"]) if h["on"]):
        hits = tables["fast_hits"]
        for row in hits[(hits["group"] == 0) & (hits["channel"] >= lo) & (hits["channel"] < hi)]:
            c = int(row["channel"])
            if said_of(row) != archive_at(c):
                return unlike("fast_hits", c, said_of(row), archive_at(c))
    return None


def hit_checked(header, tables, kept, source, archive, r, cost):
    """One hit of the slice's own checked in full against the archive: row r of fast_hits. Held: the hit's own sum,
    and that no sum within KEEP_APART of it comes before it in the hits' order but one an earlier hit of the list
    accounts for; then its mark `could`, asked again of the scans off the target; and, where it could be an event,
    all the fast product says in every channel the judge reads of it. Where the mark says a scan off the target holds
    it too, the scans are asked in the order the fast product's own peaks make likely, and one that does settles it."""
    t0, spent = time.time(), dict(cost)
    n, heads = header["channels"], header["heads"]
    first = next(i for i, h in enumerate(heads) if h["on"])
    hits = tables["fast_hits"]
    row = hits[r]
    c, value = int(row["channel"]), row["value"]
    out = {"channel": c, "could": bool(row["could"]), "kept": bool(row["kept"]), "scans": []}

    def done(difference=None):
        return {**out, "agreed": difference is None, "difference": difference,
                "requests": cost["requests"] - spent["requests"], "bytes": cost["bytes"] - spent["bytes"],
                "seconds": round(time.time() - t0, 2)}

    def looked(i, lo, hi):
        out["scans"].append(i)
        at, sums = sums_of(source, archive, i, lo, hi, n, cost)
        return differs_in(header, tables, kept, i, lo, hi, at, sums), sums[0][lo - at:hi - at]

    lo, hi = max(0, c - fast.KEEP_APART), min(n, c + fast.KEEP_APART + 1)
    differs, best = looked(first, lo, hi)
    if differs:
        return done(differs)
    earlier = hits[:r]["channel"].astype(np.int64)  # the slice's own hits are the list's first, in its order
    channels = np.arange(lo, hi)
    for k in channels[(best > value) | ((best == value) & (channels < c))].tolist():
        if not len(earlier) or int(np.abs(earlier - k).min()) > fast.KEEP_APART:
            return done({"table": "fast_hits", "scan": first, "channel": k, "product": None,
                         "archive": {"value": float(best[k - lo])},
                         "why": "a sum that comes before the hit stands within KEEP_APART of it, and no earlier hit "
                                "accounts for it"})

    def likely(read):
        i, lo, hi = read
        rows = tables[f"fast_peaks/{i}"]
        near = rows["value"][(rows["channel"] >= lo) & (rows["channel"] < hi)]
        return -float(near.max()) if len(near) else 0.0

    reads = reads_of(header, row)
    off = [read for read in reads if not heads[read[0]]["on"]]
    for i, lo, hi in off if row["could"] else sorted(off, key=likely):
        differs, best = looked(i, lo, hi)
        if differs:
            return done(differs)
        if float(best.max()) > reduce.FAINT:
            return done({"table": "fast_hits", "scan": i, "channel": c, "product": {"could": True},
                         "archive": {"could": False}} if row["could"] else None)
    if not row["could"]:
        return done({"table": "fast_hits", "scan": first, "channel": c, "product": {"could": False},
                     "archive": {"could": True}})
    for i, lo, hi in reads:
        if heads[i]["on"]:
            differs, _best = looked(i, lo, hi)
            if differs:
                return done(differs)
    return done()


def events_of(header, tables):
    """The rows of fast_hits the fast judge says are events."""
    try:
        events = judges.fast_judge(header, tables)["events"]
    except ValueError as e:
        raise Refused(f"the fast judge does not read the fast product: {e}")
    hits = tables["fast_hits"]
    rows = {int(hits["channel"][r]): int(r) for r in np.flatnonzero(hits["group"] == 0)}
    return [rows[e["channel"]] for e in events]


def left_of(tables, names, salt):
    """The hits of the slice's own left without their windows, the ones of them checked in full and how those were
    picked, by audit.py's rule: all where there are LEFT_ALL or fewer, else LEFT_DRAWS drawn by the salt."""
    hits = tables["fast_hits"]
    left = np.flatnonzero((hits["group"] == 0) & (hits["kept"] == 0)).tolist()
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


def fast_audit(data, product, source, archive=None, draws=None, salt="", at=(), mirror=False, manifest=None,
               salt_from=None):
    """A fast product audited against the archive by its source: what the one line of JSON says. `at` is pairs of
    scan and channel to look at, and `draws` windows are drawn besides, DRAWS where `at` asks for none. Raises
    Refused where the three blobs do not hold together, where draws are asked with no salt, or where the address is
    a copy and `mirror` is not set."""
    t0 = time.time()
    manifest = manifest or sources.fetch.load_manifest()
    header, _tables, said = audits.held_together(product, source, manifest)
    header, tables = fast_held(data, product, header, said)
    kept = consistent(header, tables)
    chunks, names = sources.opened(source)[1], (packed.name(data), packed.name(source))
    scans, n = len(said["scans"]), said["channels"]
    if said["block"] != WINDOW or n % fast.LEVELS[-1]:
        raise Refused(f"this audits windows of one block of {WINDOW} channels, and the source's are {said['block']}")
    draws = (0 if at else DRAWS) if draws is None else draws
    if draws and not salt:
        raise Refused("windows are drawn from the two names and a salt, and with no salt the fast product's maker "
                      "knew the draws before it was kept. Give --salt, fixed after the reading was on the record by "
                      "something its maker could not choose, or ask only for --at.")
    first, wanted, asked = next(i for i, h in enumerate(header["heads"]) if h["on"]), [], []
    hits = tables["fast_hits"]
    for scan, channel in at:
        if not (0 <= scan < scans and 0 <= channel < n):
            raise Refused(f"scan {scan}, channel {channel} is not in the slice")
        wanted.append((scan, channel // WINDOW))
        if scan == first:
            asked += [("at", int(r)) for r in np.flatnonzero((hits["group"] == 0) & (hits["channel"] == channel))]
    wanted += [audits.drawn(*names, salt, k, scans, -(-n // WINDOW)) for k in range(draws)]
    left, picked, how = left_of(tables, names, salt)
    for why, rows in (("event", events_of(header, tables)), ("left", picked)):
        asked += [(why, r) for r in rows if r not in [other for _why, other in asked]]
    address, copy = audits.read_from(said, manifest, archive, mirror)
    cost, held = {"requests": 0, "bytes": 0}, {"requests": 0, "bytes": 0}
    looked_at = {scan for scan, _window in wanted}
    for _why, r in asked:
        looked_at |= {first} | {i for i, _lo, _hi in reads_of(header, hits[r])}
    try:
        for scan in range(scans):  # every head is held to its recording, and the chunks of each scan looked at
            spent = sources.held_to_recording(said, chunks, address, scan, None if scan in looked_at else ())
            held = {k: held[k] + spent[k] for k in held}
    except sources.Refused as e:
        raise Refused(f"the source: {e}")
    seen = {}
    for scan, window in wanted:
        if (scan, window) not in seen:
            lo, hi = window * WINDOW, min(n, (window + 1) * WINDOW)
            seen[(scan, window)] = differs_in(header, tables, kept, scan, lo, hi,
                                              *sums_of(source, address, scan, lo, hi, n, cost))
    agreed = sum(seen[w] is None for w in wanted)
    checked = [{"asked_by": why, **hit_checked(header, tables, kept, source, address, r, cost)} for why, r in asked]
    differences = [seen[w] for w in wanted if seen[w]] + [h["difference"] for h in checked if h["difference"]]
    out = {"fast_product": names[0], "product": packed.name(product), "source": names[1], "cadence": said["cadence"],
           "slice": said["slice"], "read_from": address, "mirror": copy, "salt": salt,
           "salt_from": (salt_from or "not said") if salt else None, "draws": len(wanted), "agreed": agreed,
           "hits_checked": len(checked), "hits_agreed": sum(h["agreed"] for h in checked),
           "first_difference": differences[0] if differences else None,
           "windows": [[scan, window * WINDOW] for scan, window in wanted], "fetched_windows": len(seen),
           "hits": checked, "beyond": header["beyond"],
           "left_without_windows": {"hits": len(left), "checked": len(picked), "how": how},
           "source_held": {"heads": scans, "chunks_of_scans": sorted(looked_at), **held},
           "requests": cost["requests"] + held["requests"], "bytes": cost["bytes"] + held["bytes"],
           "seconds": round(time.time() - t0, 2)}
    if copy:
        out["mirror_says"] = MIRROR
    out["all_agreed"] = not differences
    return out


def main(argv):
    opts = {"--archive": None, "--draws": None, "--salt": "", "--salt-from": None, "--manifest": None}
    files, at, mirror, i = [], [], False, 0
    while i < len(argv):
        if argv[i] == "--mirror":
            mirror, i = True, i + 1
        elif argv[i] == "--at" or argv[i] in opts:
            if i + 1 >= len(argv):
                raise SystemExit(__doc__)
            if argv[i] == "--at":
                pair = argv[i + 1].split(",")
                if len(pair) != 2 or not all(v.isdigit() for v in pair):
                    raise SystemExit(__doc__)
                at.append(tuple(int(v) for v in pair))
            else:
                opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            files.append(argv[i])
            i += 1
    if len(files) != 3 or any(f.startswith("--") for f in files) or not (opts["--draws"] or "0").isdigit():
        raise SystemExit(__doc__)
    blobs = []
    for f in files:
        with open(f, "rb") as opened:
            blobs.append(opened.read())
    manifest = None
    if opts["--manifest"]:
        with open(opts["--manifest"], encoding="utf-8") as f:
            manifest = json.load(f)
    try:
        said = fast_audit(*blobs, opts["--archive"], None if opts["--draws"] is None else int(opts["--draws"]),
                          opts["--salt"], at, mirror, manifest,
                          opts["--salt-from"] or ("the command line" if opts["--salt"] else None))
    except (Refused, sources.Refused) as e:
        print(json.dumps({"refused": str(e)}))
        return 2
    print(json.dumps(said))
    return 0 if said["all_agreed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
