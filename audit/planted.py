"""Makes a reading's planted lines again from the archive's own bytes, and holds the products to them.

    python3 audit/planted.py <product file> <source file> [<fast product file>] [--archive <base>] [--mirror]
                             [--manifest <file>] [--lines N --salt <text> [--salt-from <words>]] [--line <g>]...

A reading says how faint a line it would have found: reduce/inject.py plants 24 lines in the slice's scans on the
target, and the reading counts the ones its searches brought back. The windows they were planted in are not in the
product, so audit/audit.py and audit/fast_audit.py hold what is said of them to nothing. This does.

What it does.

1. It holds the files together with nothing fetched, as those two do: `held_together` in audit/audit.py, and
   `fast_held` and `consistent` in audit/fast_audit.py where a fast product is given. The judges refuse a table of
   planted lines that is not the plan for the slice's samples, so where a line goes is not the maker's to say.

2. It picks lines. The 24 are put in the order of SHA-256 of the product's name, the source's name, the salt,
   `planted` and the line's number, and the first N are taken, 4 where nothing is asked. The salt is fixed after the
   reading is on the record, by something its maker could not choose, as in audit/audit.py; without one only the
   lines named with --line are made. --lines 24 makes them all and needs no salt.

3. It makes each line again. It fetches the line's window in each scan on the target, 8,192 channels either side of
   where the line stands, and hands them to the reduction's own `planted_windows`, which adds the line and searches
   the window. The reduction searched the same channels and no others, so nothing here rests on a margin: the sums
   are the same to the last bit. Held to them, for the line's own group: its windows; its rows of planted_peaks; its
   hits, each with its value and its drift, none missing and none made up; each hit's mark `could`; and, where a
   hit kept its windows, every sum the product keeps about it and its row of fresh_plain. The judge reads the scans
   off the target as the slice has them, with no line added, so those are fetched too, with audit/audit.py's margin,
   and held as an audit's window is. The fast product's are held the same way by the fast reduction's own code.

4. It prints one line of JSON: for each line its strength and drift, what each judge says became of it, whether all
   of it agreed, and the first difference. It ends with 0 where every line agrees, 1 where one does not, and 2 where
   the files are refused.

What it shows. A line's fate follows from what is held here by the judge's rules alone, and anyone can run the judge.
So a line that agrees was found, or lost, as the reading says. Where k of the 24 are made up, N lines drawn miss them
all with chance C(24 - k, N) / C(24, N): one line made up of 24 is caught by 4 draws one time in six, and six are
caught three times in four. Making all 24 settles it. Five lines of slice 200 took 25 MB and a minute, so all 24 take
some 120 MB, where the slice is 308.

What it does not show. All that audit/audit.py says of itself holds here. The samples hash decides where the lines go,
and only a whole read holds that hash to the archive: a maker could look for a false one that puts the lines in quiet
places, and the second reading of the slice, which names the true one, is what would show it. A hit left without its
windows is held to its value and its mark and no more; the judge says such a line is unjudged, which counts it as not
found.
"""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audit as audits  # noqa: E402  (it puts the reduction, the judges and the archive's readers on the path)
import fast  # noqa: E402
import fast_audit as fast_audits  # noqa: E402
import fast_judge  # noqa: E402
import fast_reduce  # noqa: E402
from audit import MIRROR, WINDOW, Refused, judges, packed, reduce, same_bits, sources, stamps  # noqa: E402

LINES = 4  # lines made again where nothing is asked


class Scan:
    """One scan of the slice as the reductions read it to plant a line: `x[:, lo:hi]` is those channels, fetched
    from the archive in whole blocks and kept, since the two reductions ask for nearly the same ones."""

    def __init__(self, source, archive, scan, n, cost):
        self.source, self.archive, self.scan, self.n, self.cost = source, archive, scan, n, cost
        self.at, self.x = 0, None

    def __getitem__(self, key):
        lo, hi, _step = key[1].indices(self.n)
        if self.x is None or lo < self.at or hi > self.at + self.x.shape[1]:
            self.at, end = lo - lo % WINDOW, min(self.n, hi + -hi % WINDOW)
            xs, _heads, spent = stamps.stamp(self.source, self.archive, self.at, end, self.scan)
            self.x = np.asarray(xs[0], dtype=np.float32)
            for k in ("requests", "bytes"):
                self.cost[k] += spent[k]
        return self.x[:, lo - self.at:hi - self.at]


def picked(names, salt, lines, of):
    """The lines a salt picks, by their numbers from 1: the first `lines` in the order of their hashes."""
    def place(g):
        return hashlib.sha256(f"{names[0]}\n{names[1]}\n{salt}\nplanted\n{g}\n".encode()).digest()

    return sorted(range(1, of + 1), key=place)[:lines]


def unlike(table, scan, channel, theirs, mine):
    """A difference as the report gives it: what the product says and what the archive gives."""
    return {"table": table, "scan": scan, "channel": None if channel is None else int(channel), "product": theirs,
            "archive": mine}


def rows_differ(table, scan, theirs, mine, fields):
    """The first difference between two tables' rows, in their order and bit for bit, or None. A value is held as
    the same number at the same width, so 5.6 and the next 32-bit float are two values."""
    def said(rows, k):
        return {f: rows[f][k].item() for f in fields} if k < len(rows) else None

    for k in range(max(len(theirs), len(mine))):
        a, b = said(theirs, k), said(mine, k)
        if a is None or b is None or any(not same_bits(a[f], b[f]) for f in fields):
            return unlike(table, scan, (a or b)["channel"], a, b)
    return None


def cores_differ(table, rows, g, cores):
    """The first difference between a line's windows as a product lists them and as they are cut, or None."""
    theirs = [(int(r["scan"]), int(r["lo"]), int(r["hi"])) for r in rows[rows["group"] == g]]
    mine = [(i, int(lo), int(hi)) for i, (lo, hi) in cores]
    return None if theirs == mine else unlike(table, None, None, theirs, mine)


def line_checked(header, tables, source, archive, cache, scans, g, cost):
    """The first difference between what the product says of its g-th planted line and the line made again, or
    None."""
    n, heads = header["channels"], header["heads"]
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first, row = on[0], tables["planted"][g - 1]
    windows = reduce.planted_windows(scans, heads, on, n, [row])[0]
    differs = cores_differ("windows", tables["windows"], g, [(i, windows[i][1]) for i in sorted(windows)])
    if differs:
        return differs

    # The line's separate peaks, as `reduce` takes them.
    made = {kind: [] for kind in reduce.KINDS}
    for i in sorted(windows):
        shifted, (core_lo, core_hi) = windows[i]
        for kind in reduce.KINDS:
            values, lo = reduce.best_of(shifted, kind).values, shifted["plain"].lo
            at = reduce.separate(values, header["peaks"]["held"][i][kind])[0]
            at = at[(at + lo >= core_lo) & (at + lo < core_hi)]
            rows = np.zeros(len(at), dtype=reduce.PLANTED_PEAKS[kind])
            rows["group"], rows["scan"], rows["channel"] = g, i, at + lo
            rows["value"] = reduce.exactly(values[at], reduce.STORED[kind])
            rows["drift"] = shifted["steady"][1].values[at]
            made[kind].append(rows)
    many = sum(len(rows) for kind in reduce.KINDS for rows in made[kind]) > reduce.PLANTED_PEAKS_MOST
    if many != (g in header["planted"]["without_peaks"]):
        return unlike("planted.without_peaks", None, None, g in header["planted"]["without_peaks"], many)
    for kind in reduce.KINDS:
        theirs = tables[f"planted_peaks/{kind}"]
        differs = rows_differ(f"planted_peaks/{kind}", None, theirs[theirs["group"] == g],
                              np.concatenate(made[kind][:0 if many else None] or
                                             [np.zeros(0, dtype=reduce.PLANTED_PEAKS[kind])]),
                              ("scan", "channel", "value", "drift"))
        if differs:
            return differs

    # The line's hits, in `reduce`'s order, and every channel the judge reads of them.
    hits = []
    for kind in reduce.KINDS:
        rows = tables[f"hits/{kind}"]
        theirs, mine = np.flatnonzero(rows["group"] == g), []
        if first in windows:
            shifted, (core_lo, core_hi) = windows[first]
            place, s = int(math.floor(float(row["channel"]) + 0.5)), reduce.SEARCHES[kind]
            best = reduce.best_of(shifted, kind)
            mine = [core_lo + c for c in reduce.peaks(best[core_lo:core_hi], s.THRESHOLD, s.KEEP_APART)]
            mine = [c for c in mine if abs(c - place) <= reduce.PLANT_NEAR]
        again = np.zeros(len(mine), dtype=reduce.HIT)
        for k, c in enumerate(mine):
            again[k] = (g, c, best[c], shifted["steady"][1][c], 0, 0)
        differs = rows_differ(f"hits/{kind}", first, rows[theirs], again, ("channel", "value", "drift"))
        if differs:
            return differs
        hits += [(kind, int(r), rows[r]) for r in theirs]
    reads = {(kind, r): reduce.needs(kind, int(h["channel"]), float(h["drift"]), heads, on, off, n)
             for kind, r, h in hits}
    spans = {}
    for asked in reads.values():
        for i, _what, lo, hi in asked:
            if i not in windows and hi > lo:
                spans[i] = (min(lo, spans[i][0]), max(hi, spans[i][1])) if i in spans else (lo, hi)

    # The scans with no line in them are the slice's own, held as a window of audit/audit.py's is.
    sums = {i: windows[i][0] for i in windows}
    for i in sorted(spans):
        lo, hi = spans[i]
        at, found = audits.sums_of(source, archive, i, lo, hi, n, cost)
        differs = audits.differs_in(header, tables, cache, i, lo, hi, at, found)
        if differs:
            return differs
        sums[i] = {k: reduce.Shifted(found[k], at, n) for k in ("curved", "blinking", "plain", "wide")}
        sums[i]["steady"] = tuple(reduce.Shifted(v, at, n) for v in found["steady"][:2])
    for i in sorted(windows):
        shifted, lo = windows[i][0], windows[i][0]["plain"].lo
        found = {k: shifted[k].values for k in ("curved", "blinking", "plain", "wide")}
        found["steady"] = tuple(v.values for v in shifted["steady"])
        differs = audits.kept_differs(tables, cache, i, lo, lo + len(found["plain"]), lo, found, g)
        if differs:
            return differs

    for kind, r, h in hits:
        c, d = int(h["channel"]), float(h["drift"])
        could = bool(reduce.could_be(kind, c, d, heads, on, off, n, lambda i: sums[i]))
        if could != bool(h["could"]):
            return unlike(f"hits/{kind}", first, c, {"could": bool(h["could"])}, {"could": could})
        if not h["kept"]:
            continue
        for i, what, lo, hi in reads[(kind, r)]:
            if not audits.spoken_for(tables, what, i, lo, hi, cache, g if i in windows else 0):
                return unlike(f"cover/{what}", i, lo, None, "channels the judge reads of a hit that kept its windows")
        for t, i in enumerate(on[1:] if kind != "steady" else ()):
            lo, hi = max(0, c - reduce.WIDE), min(n, c + reduce.WIDE + 1)
            after, before = sums[i]["plain"], sums[first]["plain"]
            new = after[lo:hi][reduce.fresh(after, before, lo, hi, reduce.narrow(heads, on, i), reduce.STANDS)]
            top = np.float32(new.max() if len(new) else -np.inf)
            if not same_bits(top, tables[f"fresh_plain/{kind}"][r, t]):
                return unlike(f"fresh_plain/{kind}", i, c, float(tables[f"fresh_plain/{kind}"][r, t]), float(top))
    return None


def fast_line_checked(header, tables, kept, source, archive, scans, g, cost):
    """The first difference between what the fast product says of its g-th planted line and the line made again, or
    None."""
    n, heads = header["channels"], header["heads"]
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first, row, rows = on[0], tables["fast_planted"][g - 1], tables["fast_hits"]
    windows = fast_reduce.planted_windows(scans, heads, on, n, [row])[0]
    differs = cores_differ("fast_windows", tables["fast_windows"], g, [(i, windows[i][1]) for i in sorted(windows)])
    if differs:
        return differs
    theirs, again = rows[rows["group"] == g], np.zeros(0, dtype=fast_reduce.HIT)
    if first in windows:
        lo, (core_lo, core_hi), (best, drift16, level), _bad = windows[first]
        place = int(math.floor(float(row["channel"]) + 0.5))
        at = [core_lo + c for c in fast.peaks(best[core_lo - lo:core_hi - lo], fast.THRESHOLD, fast.KEEP_APART)[0]]
        at = [c for c in at if abs(c - place) <= fast_reduce.PLANT_NEAR]
        again = np.zeros(len(at), dtype=fast_reduce.HIT)
        for k, c in enumerate(at):
            again[k] = (g, c, best[c - lo], drift16[c - lo], level[c - lo], 0, 0)
    differs = rows_differ("fast_hits", first, theirs, again, ("channel", "value", "drift16", "level"))
    if differs:
        return differs
    mine = {}
    for i in sorted(windows):
        lo, _core, (best, drift16, level), _bad = windows[i]
        hi = lo + len(best)
        mine[i] = fast_audits.spoken_of(tables, n, i, g)
        spoken, values, drifts, levels = (v[lo:hi] for v in mine[i])
        stands = best.astype(np.float64) > fast_reduce.FLOOR
        wrong = np.flatnonzero(spoken & np.where(
            stands, (values != best) | (drifts != drift16) | (levels != level), values != -np.inf))
        if len(wrong):
            k = int(wrong[0])
            return unlike("fast_values", i, lo + k, float(values[k]), float(best[k]) if stands[k] else None)
    for h in theirs:
        c, could = int(h["channel"]), True
        for i, lo, hi in fast_audits.reads_of(header, h):
            if i in off and could:
                at, sums = fast_audits.sums_of(source, archive, i, lo, hi, n, cost)
                differs = fast_audits.differs_in(header, tables, kept, i, lo, hi, at, sums)
                if differs:
                    return differs
                could = not float(sums[0][lo - at:hi - at].max()) > fast_reduce.FAINT
            if h["kept"] and not (mine[i] if i in windows else kept[i])[0][lo:hi].all():
                return unlike("fast_cover", i, lo, None, "channels the judge reads of a hit that kept its windows")
        if could != bool(h["could"]):
            return unlike("fast_hits", first, c, {"could": bool(h["could"])}, {"could": could})
    return None


def planted_audit(product, source, data=None, archive=None, lines=None, salt="", named=(), mirror=False,
                  manifest=None, salt_from=None):
    """Planted lines made again from the archive: what the one line of JSON says. `data` is the fast product, where
    it is to be held too, `lines` how many a salt picks and `named` the ones asked for by number. Raises Refused
    where the files do not hold together or the lines were the maker's to foresee."""
    t0 = time.time()
    manifest = manifest or sources.fetch.load_manifest()
    header, tables, said = audits.held_together(product, source, manifest)
    names, n, of = (packed.name(product), packed.name(source)), header["channels"], len(tables["planted"])
    try:
        fates = [judges.judge(header, tables)["planted"]]
        if data is not None:
            fast_header, fast_tables = fast_audits.fast_held(data, product, header, said)
            kept = fast_audits.consistent(fast_header, fast_tables)
            fates.append(fast_judge.fast_judge(fast_header, fast_tables)["planted"])
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise Refused(f"the judges do not read the products: {e}")
    lines = (0 if named else LINES) if lines is None else lines
    if any(not 1 <= g <= of for g in named) or lines > of:
        raise Refused(f"the product holds {of} planted lines, numbered from 1")
    if 0 < lines < of and not salt:
        raise Refused("lines are picked by the two names and a salt, and with no salt the product's maker knew which "
                      "would be made again. Give --salt, fixed after the reading was on the record by something its "
                      "maker could not choose, or ask for all of them, or for lines by number.")
    asked = list(dict.fromkeys([*named, *picked(names, salt, lines, of)]))
    address, copy = audits.read_from(said, manifest, archive, mirror)
    chunks, cost, cache = sources.opened(source)[1], {"requests": 0, "bytes": 0}, {}
    try:
        for scan in range(len(header["heads"])):
            spent = sources.held_to_recording(said, chunks, address, scan)
            cost = {k: cost[k] + spent[k] for k in cost}
    except sources.Refused as e:
        raise Refused(f"the source: {e}")
    out = []
    for g in asked:
        scans = [Scan(source, address, i, n, cost) for i in range(len(header["heads"]))]
        differs = line_checked(header, tables, source, address, cache, scans, g, cost)
        if differs is None and data is not None:
            differs = fast_line_checked(fast_header, fast_tables, kept, source, address, scans, g, cost)
        fate = fates[0][g - 1]
        out.append({"line": g, "strength": fate["strength"], "drift_hz_s": fate["drift_hz_s"], "fate": fate["fate"],
                    **({"fast_fate": fates[1][g - 1]["fate"]} if data is not None else {}),
                    "agreed": differs is None, "difference": differs})
    differences = [line["difference"] for line in out if line["difference"]]
    answer = {"product": names[0], "source": names[1], "fast_product": packed.name(data) if data is not None else None,
              "cadence": said["cadence"], "slice": said["slice"], "read_from": address, "mirror": copy, "salt": salt,
              "salt_from": (salt_from or "not said") if salt else None, "planted": of, "made_again": len(out),
              "agreed": sum(line["agreed"] for line in out), "lines": out,
              "first_difference": differences[0] if differences else None, **cost,
              "seconds": round(time.time() - t0, 2)}
    if copy:
        answer["mirror_says"] = MIRROR
    answer["all_agreed"] = not differences
    return answer


def main(argv):
    opts = {"--archive": None, "--lines": None, "--salt": "", "--salt-from": None, "--manifest": None}
    files, named, mirror, i = [], [], False, 0
    while i < len(argv):
        if argv[i] == "--mirror":
            mirror, i = True, i + 1
        elif argv[i] == "--line" or argv[i] in opts:
            if i + 1 >= len(argv) or (argv[i] in ("--line", "--lines") and not argv[i + 1].isdigit()):
                raise SystemExit(__doc__)
            if argv[i] == "--line":
                named.append(int(argv[i + 1]))
            else:
                opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            files.append(argv[i])
            i += 1
    if len(files) not in (2, 3) or any(f.startswith("--") for f in files):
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
        said = planted_audit(*blobs, archive=opts["--archive"], salt=opts["--salt"], named=named, mirror=mirror,
                             lines=None if opts["--lines"] is None else int(opts["--lines"]), manifest=manifest,
                             salt_from=opts["--salt-from"] or ("the command line" if opts["--salt"] else None))
    except (Refused, sources.Refused) as e:
        print(json.dumps({"refused": str(e)}))
        return 2
    print(json.dumps(said))
    return 0 if said["all_agreed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
