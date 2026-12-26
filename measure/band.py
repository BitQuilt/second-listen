"""How faint a line a reading finds across the band, from slices spread evenly over it.

    python3 measure/band.py <folder> [--out=measure/band.json]
    python3 measure/band.py <folder> --slices=238-261 --out=measure/stretch.json

The folder holds, for each slice of SLICES, product-<n>.bin and fast-<n>.bin: the two products reading.py keeps
(--keep) under their hashes, given their slice's number afterwards. Nothing else is read: no archive and no network.
The slices are of the 303 of hip17147-a: 12 + 25k first, twelve spread evenly over the band, then 25k, the twelve
midway between them, then 6 + 25k and 18 + 25k, the twenty-four between those. Each addition was made to narrow the
intervals, whatever the slices before it said, and its rule was written down before any of its slices was read. No
slice was chosen for what it holds. Each product is judged as the live judges judge it, and what became of each line
planted in it is counted by its drift and its strength, over the slices and slice by slice. A line is found where its
fate is `event`.

A line counts as found only where the whole slice would have given it (`fates`). Each planted line is searched for in a
piece cut around its own place (reduce/reduce.py's HALF), where it stands beside the few hits of that piece. A real line
stands beside all of the slice's. Each live search looks for its hits among the 20,000 highest channels of the first
scan and follows the 400 strongest, and in a crowded slice that list ends far above the noise. So where a list ended,
the line is judged again from its hits above the end alone, and one that was an event in its piece and is none then is
`not_followed`: strong enough to be found, and never looked at. The fast search needs no such rule. It lists 4,000 hits,
and a line it could not keep is unjudged already, since its product keeps the slice's own hits first.

What the counts say. A share's exact 95% interval (measure/exact.py) is the spread of the count alone, as if each
line were a draw of its own, and lines of one slice share its interference, so the truth is wider. The slices are a
sample: `deaf` counts those where not one line of strength 40 drifting up to 0.2 Hz/s came back, and its interval
says how many of the band's slices may still be so.

With --slices, the same counts over every slice of one run of neighbours. Such a run was chosen after the sample showed
where it was deaf, so its counts say where the deafness begins and ends there and nothing about the band.
"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for folder in ("reduce", "judge", "measure"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import exact  # noqa: E402
import fast_judge  # noqa: E402
import inject  # noqa: E402
import judge  # noqa: E402
import packed  # noqa: E402

SLICES = sorted(start + 25 * k for start in (0, 6, 12, 18) for k in range(12))
SLOW = 0.2  # Hz/s: the drifts taken together, as measure/completeness.py's `slow`
SURE = 40.0  # the strength a slice that hears anything gives back
SAMPLE = "second-listen band, the lines planted in forty-eight slices spread evenly over the band"
RUN = "second-listen band, the lines planted in every slice of one run, chosen after the sample was deaf there"


def ends(header, tables):
    """For each live search, the height its own list of the slice's hits ends at, or None where it holds them all. A
    list of MOST rows ended there. A shorter one ended at the 20,000 highest channels where a separate peak above the
    search's threshold stands further than KEEP_APART from every row. A hit above the last row is sure to be followed,
    and one under it is not counted on."""
    first = next(i for i, h in enumerate(header["heads"]) if h["on"])
    out = {}
    for kind in judge.KINDS:
        rows = tables[f"hits/{kind}"]
        rows = rows[rows["group"] == 0]
        peaks = tables[f"peaks/{first}/{kind}"]
        peaks = peaks["channel"][peaks["value"] > judge.THRESHOLD[kind]].astype(np.int64)
        listed = rows["channel"].astype(np.int64)
        left = len(listed) > 0 and any(np.abs(listed - c).min() > judge.KEEP_APART[kind] for c in peaks)
        out[kind] = float(rows["value"].min()) if len(rows) >= judge.MOST or left else None
    return out


def followed(header, tables, end, group):
    """Whether a planted line is an event from its hits above the end of each search's list alone."""
    rows, tops = {}, {}
    for kind in judge.KINDS:
        table = tables[f"hits/{kind}"]
        mine = table["group"] == group
        if end[kind] is not None:
            mine &= table["value"] > end[kind]
        rows[kind] = table[mine]
        if kind != "steady":
            tops[kind] = tables[f"fresh_plain/{kind}"][mine]
    found, heads = judge.scans_of(header, tables), header["heads"]
    scans = [found(group, i) for i in range(len(heads))]
    return bool(judge.judged(scans, heads, rows, tops, header["channels"])[0])


def fates(header, tables, got):
    """What became of each planted line in the slice as a whole, in the order of the judge's answer: the judge's word,
    or `not_followed` for an event of its piece that the slice's own lists would have left out."""
    end = ends(header, tables)
    full = any(e is not None for e in end.values())
    return ["not_followed" if p["fate"] == "event" and full and not followed(header, tables, end, group)
            else p["fate"] for group, p in enumerate(got["planted"], 1)]


def read(folder, name):
    with open(os.path.join(folder, name), "rb") as f:
        return f.read()


def share(lines):
    k = sum(x["fate"] == "event" for x in lines)
    return {"found": k, "of": len(lines), "interval_95": exact.interval(k, len(lines))}


def table(lines):
    """The share found by drift and strength: the slow drifts together, then each other drift by itself."""
    drifts = sorted({x["drift_hz_s"] for x in lines if x["drift_hz_s"] > SLOW})
    rows = {f"up to {SLOW} Hz/s": [x for x in lines if x["drift_hz_s"] <= SLOW]}
    rows.update({f"{d} Hz/s": [x for x in lines if x["drift_hz_s"] == d] for d in drifts})
    return {name: {f"{s:g}": share([x for x in row if x["strength"] == s]) for s in inject.STRENGTHS}
            for name, row in rows.items() if row}


def measured(folder, slices=SLICES, what=SAMPLE):
    lines, fast, per = [], [], {}
    for n in slices:
        data, quick = read(folder, f"product-{n}.bin"), read(folder, f"fast-{n}.bin")
        header, tables = packed.unpack(data)
        got = judge.judge(header, tables)
        fast_header, fast_tables = packed.unpack(quick)
        got_fast = fast_judge.fast_judge(fast_header, fast_tables)
        first = header["heads"][0]
        middle = first["fch1"] + first["foff"] * header["channels"] / 2.0
        mine = [{"slice": n, "strength": inject.LADDER[p["id"]][0], "drift_hz_s": inject.LADDER[p["id"]][1],
                 "fate": fate} for p, fate in zip(got["planted"], fates(header, tables, got))]
        quickly = [{"slice": n, "strength": inject.LADDER[p["id"]][0], "drift_hz_s": inject.LADDER[p["id"]][1],
                    "fate": p["fate"]} for p in got_fast["planted"]]
        lines += mine
        fast += quickly
        sure = [x for x in mine if x["drift_hz_s"] <= SLOW and x["strength"] == SURE]
        per[str(n)] = {"middle_mhz": round(middle, 1), "product": packed.name(data), "fast_product": packed.name(quick),
                       "counts": got["counts"], "events": len(got["events"]), "fast_events": len(got_fast["events"]),
                       "found": sum(x["fate"] == "event" for x in mine),
                       "deaf": not any(x["fate"] == "event" for x in sure)}
    deaf = sum(p["deaf"] for p in per.values())
    # every slice of a run is counted, so its share is no estimate and has no interval
    sampled = {"interval_95": exact.interval(deaf, len(slices))} if what == SAMPLE else {}
    return {"what": what, "cadence": "hip17147-a", "slices": slices, "judge": judge.named(),
            "fast_judge": fast_judge.named(),
            "deaf": {"slices": deaf, "of": len(slices)} | sampled,
            "live": table(lines), "fast": table(fast), "per_slice": per, "planted": lines, "fast_planted": fast}


def main(argv):
    rest = [a for a in argv if not a.startswith(("--out=", "--slices="))]
    run = next((a[9:].split("-") for a in argv if a.startswith("--slices=")), None)
    out = next((a[6:] for a in argv if a.startswith("--out=")), os.path.join(ROOT, "measure", "band.json"))
    if len(rest) != 1 or (run and (len(run) != 2 or out.endswith("band.json"))):
        raise SystemExit(__doc__)
    got = measured(rest[0], list(range(int(run[0]), int(run[1]) + 1)), RUN) if run else measured(rest[0])
    with open(out, "w") as f:
        json.dump(got, f, indent=1)
        f.write("\n")
    print(json.dumps({k: got[k] for k in ("deaf", "live", "fast")} | {"numpy": np.__version__}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
