"""How faint a line a reading finds across the band, from slices spread evenly over it.

    python3 measure/band.py <folder> [--out=measure/band.json]
    python3 measure/band.py <folder> --slices=238-261 --out=measure/stretch.json

The folder holds, for each slice of SLICES, product-<n>.bin and fast-<n>.bin, the two products reading.py keeps
(--keep), and nothing else is read: no archive and no network. The slices are of the 303 of hip17147-a: 12 + 25k
first, twelve spread evenly over the band, then 25k, the twelve midway between them, then 6 + 25k and 18 + 25k, the
twenty-four between those. Each addition was made to narrow the intervals, whatever the slices before it said, and
its rule was written down before any of its slices was read. No slice was chosen for what it holds.
Each product is judged as the live judges judge it, and what became of each line planted in it is counted by its
drift and its strength, over the slices and slice by slice. A line is found where its fate is `event`.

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
                 "fate": p["fate"]} for p in got["planted"]]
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
