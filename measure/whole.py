"""What a reading hears in every slice of a recording: a map of the band, and not a sample of it.

    python3 measure/whole.py <folder> [--out=measure/whole.json]

The folder holds, for each of the 303 slices of hip17147-a, product-<n>.bin and fast-<n>.bin, the two products
reading.py keeps (--keep), and nothing else is read: no archive and no network. Each product is judged as the
live judges judge it. A slice's `lines` says what became of each of the 24 lines planted in it, in the order of
reduce/inject.py's ladder, a letter each (FATES), and `fast` the same for its six lines at 1.5 Hz/s in the fast
search. Every slice is here, so the counts are counts and have no interval: they are of this ladder, planted once, in
this one recording.

`deaf` is measure/band.py's word: a slice where neither line of strength 40 drifting up to 0.2 Hz/s came back.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for folder in ("reduce", "judge", "measure"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import band  # noqa: E402
import fast_judge  # noqa: E402
import inject  # noqa: E402
import judge  # noqa: E402
import packed  # noqa: E402

SLICES = 303
QUICK = 1.5  # Hz/s: the ladder's drift the fast search is scored on
FATES = {"event": "e", "faint": "f", "still": "s", "wide": "w", "off_target_too": "o", "not_again": "n",
         "crowded": "c", "unjudged": "u"}


def one(folder, n):
    data, quick = band.read(folder, f"product-{n}.bin"), band.read(folder, f"fast-{n}.bin")
    header, tables = packed.unpack(data)
    got = judge.judge(header, tables)
    got_fast = fast_judge.fast_judge(*packed.unpack(quick))
    head = header["heads"][0]
    fates = {p["id"]: FATES[p["fate"]] for p in got["planted"]}
    fast = {p["id"]: FATES[p["fate"]] for p in got_fast["planted"]}
    lines = "".join(fates[i] for i in range(len(inject.LADDER)))
    sure = [i for i, (s, d) in enumerate(inject.LADDER) if s == band.SURE and d <= band.SLOW]
    return {"slice": n, "mhz": round(head["fch1"] + head["foff"] * header["channels"] / 2.0, 1), "lines": lines,
            "fast": "".join(fast[i] for i, (s, d) in enumerate(inject.LADDER) if d == QUICK),
            "deaf": not any(lines[i] == "e" for i in sure), "hits": got["counts"]["hits"],
            "events": len(got["events"]), "fast_events": len(got_fast["events"]), "product": packed.name(data),
            "fast_product": packed.name(quick)}


def runs(numbers):
    """Whole numbers as runs of neighbours: [[241, 241], [243, 245]]."""
    out = []
    for n in numbers:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def measured(folder, slices):
    per = [one(folder, n) for n in slices]
    found = {}
    for i, (s, d) in enumerate(inject.LADDER):
        found.setdefault(f"{d:g} Hz/s", {})[f"{s:g}"] = sum(p["lines"][i] == "e" for p in per)
    strengths = [f"{s:g}" for s in inject.STRENGTHS]
    deaf = [p["slice"] for p in per if p["deaf"]]
    return {"what": "second-listen whole, the lines planted in every slice of a recording", "cadence": "hip17147-a",
            "judge": judge.named(), "fast_judge": fast_judge.named(), "slices": len(per), "fates": FATES,
            "strengths": list(inject.STRENGTHS), "drifts_hz_s": list(inject.DRIFTS_HZ_S), "found": found,
            "fast_found": {s: sum(p["fast"][i] == "e" for p in per) for i, s in enumerate(strengths)},
            "events": sum(p["events"] + p["fast_events"] for p in per), "deaf": len(deaf), "deaf_runs": runs(deaf),
            "per_slice": per}


def main(argv):
    rest = [a for a in argv if not a.startswith("--out=")]
    out = next((a[6:] for a in argv if a.startswith("--out=")), os.path.join(ROOT, "measure", "whole.json"))
    if len(rest) != 1:
        raise SystemExit(__doc__)
    missing = [n for n in range(SLICES) if not os.path.exists(os.path.join(rest[0], f"product-{n}.bin"))]
    if missing:
        raise SystemExit(f"{len(missing)} of the {SLICES} slices are not in {rest[0]}: {runs(missing)}")
    got = measured(rest[0], range(SLICES))
    with open(out, "w") as f:
        rows = ",\n  ".join(json.dumps(p) for p in got.pop("per_slice"))
        f.write(json.dumps(got, indent=1)[:-2] + ',\n "per_slice": [\n  ' + rows + "\n ]\n}\n")
    print(json.dumps(got))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
