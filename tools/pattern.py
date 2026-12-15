"""Writes the pattern of a problem of slices, for `quilt publish`, from cadences in MANIFEST.json.

    python3 tools/pattern.py <cadence> [<cadence> ...] [--first N] [--count N] > pattern.json

Each slice is a record:2 piece: read on two machines of unrelated keys, both readings kept. The header of each
cadence's first scan is read from the archive by byte ranges, a few kilobytes, for the band and the number of slices.
`--first` and `--count` take part of each cadence; without them every slice is a piece. A brief carries no link, so
where the repository is kept is said on the join page.

The problem carries its cadences: the manifest's entry for each, the six recordings by name with their sizes and
MD5s, as the data `cadences`. So the record says which bytes a slice is, and a machine reads a new star without a
new copy of this repository: the loop reads the entry from the tracker and goes for the bytes only to an archive its
own manifest allows.

The schema names the one step whose answers the problem takes: the name `slice/run.py --step` gives the code in this
tree, as the answer's `step`. The door holds an answer to the schema, so a reading made by other code is refused
there. A better search changes the step, and the pattern written from that tree is the problem's next version, which
asks for every slice again.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "slice"))
import fetch  # noqa: E402
import h5py  # noqa: E402
import run  # noqa: E402

BRIEF = (
    "Slice {s.number} of the cadence {s.cadence}: the six scans the Green Bank Telescope took for Breakthrough Listen "
    "on {s.date}, three on the star {s.target} and three on other stars, each cut to the same run of fine channels, "
    "from {s.top} down to {s.bottom} MHz. In a clone of Second Listen's repository, run python3 slice/run.py "
    "{s.cadence} {s.number}, which reads only this slice from the archive, some 300 MB, and searches it, and hand back "
    "the one line of JSON it prints, as it was printed. The answer names the slice by the hash of its samples, so two "
    "machines that read the same bytes give the same samples, and it names the code that made it, which is the one "
    "step this problem takes answers from. Each slice is read on two machines of unrelated keys, and both readings "
    "are kept."
)
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["step", "samples", "events", "frequencies_mhz", "drifts_hz_s", "kinds", "hits", "still", "wide",
                 "off_target", "not_again"],
    "properties": {
        "step": {"enum": ["<the step of this tree>"]},
        "samples": {"type": "string", "minLength": 71, "maxLength": 71},
        "events": {"type": "integer"},
        "frequencies_mhz": {"type": "array", "maxItems": 50, "items": {"type": "number", "tolerance": 0.00001}},
        "drifts_hz_s": {"type": "array", "maxItems": 50, "items": {"type": "number", "tolerance": 0.05}},
        "kinds": {"type": "array", "maxItems": 50, "items": {"enum": ["steady", "curved", "blinking"]}},
        "hits": {"type": "integer"},
        "still": {"type": "integer"},
        "wide": {"type": "integer"},
        "off_target": {"type": "integer"},
        "not_again": {"type": "integer"},
    },
}
MONTHS = "January February March April May June July August September October November December".split()


def band(c):
    """The first scan's top frequency, channel width and channel count, from its header."""
    base = os.environ.get("SECOND_LISTEN_ARCHIVE", c["archive"]).rstrip("/")
    with h5py.File(fetch.Ranged(f"{base}/{c['scans'][0]['file']}"), "r") as h:
        a = h["data"].attrs
        return float(a["fch1"]), float(a["foff"]), int(h["data"].shape[2])


def date(mjd):
    import datetime

    d = datetime.date(1858, 11, 17) + datetime.timedelta(days=int(mjd))
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def main(args):
    first = int(args[args.index("--first") + 1]) if "--first" in args else 0
    count = int(args[args.index("--count") + 1]) if "--count" in args else None
    names = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in ("--first", "--count"))]
    m = fetch.load_manifest()
    rows = []
    for name in names:
        c = m["cadences"][name]
        fch1, foff, nchans = band(c)
        last = nchans // fetch.FINE
        for k in range(first, min(last, first + count) if count else last):
            rows.append({"cadence": name, "number": k, "target": c["target"], "date": date(c["scans"][0]["mjd"]),
                         "top": f"{fch1 + foff * k * fetch.FINE:.2f}", "bottom": f"{fch1 + foff * ((k + 1) * fetch.FINE - 1):.2f}"})
    one = m["cadences"][names[0]]
    label = (f"{one['target'].replace('HIP', 'HIP ')}, recorded {date(one['scans'][0]['mjd'])}" if len(names) == 1
             else f"{len(names)} cadences")
    schema = json.loads(json.dumps(SCHEMA))
    schema["properties"]["step"]["enum"] = [run.step()]
    return {
        "title": f"Second Listen: {label}, searched again slice by slice",
        "done_when": "Every slice here has been searched on two machines of unrelated keys, and both readings of each are kept on the record.",
        "slug": f"second-listen-{names[0]}" if len(names) == 1 else "second-listen",
        "topics": ["seti", "second-listen", "breakthrough-listen", "radio", "green-bank"],
        "settings": {"challenge_window_h": 48, "lease_h": 2, "endgame_at": 1, "budget": len(rows), "patch_max": 0},
        "data": {"slices": rows, "cadences": [{"name": name, **m["cadences"][name]} for name in names]},
        "pieces": {"slice/*": {"count": len(rows), "verifier": "record:2", "requires": ["shell"], "data": {"s": "slices"},
                               "brief": BRIEF, "schema": schema,
                               "agree": ["samples", "events", "frequencies_mhz", "drifts_hz_s", "kinds"]}},
    }


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), indent=1))
