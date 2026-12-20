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
there. A better search changes the step, and the pattern written from that tree with `--prev <problem>` is the
problem's next version, which asks for every slice again. Without --reading or --prev the output is what it was,
byte for byte.

    python3 tools/pattern.py --reading --prev <problem> <cadence> [<cadence> ...] [--first N] [--count N] > p.json

writes the pattern of a problem whose slices are read the new way, by reading.py: read once, reduced once to a small
product kept by its hash, and judged from the product. Its schema names the one reduction whose products the problem
takes, as the answer's `reduce`, so a reading made by another reduction is refused at the door. READING_SCHEMA says
why it names the one judge too, and the fast search's reduction and judge beside them.

Such a pattern is the next version of a problem already published, the one `--prev` names by its hash, and is refused
without it: a star's first version is the slice step's, and every problem of the new reading follows one. A version
keeps its problem's slug and is published from the key that owns the problem it follows, since a tracker takes a
version only from that key. Without `prev` the same slug would be a second problem beside the first, and Quilt, handed
the slug by a volunteer, would find two problems where it looks for one.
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
READING_BRIEF = (
    "Slice {s.number} of the cadence {s.cadence}: the six scans the Green Bank Telescope took for Breakthrough Listen "
    "on {s.date}, three on the star {s.target} and three on other stars, each cut to the same run of fine channels, "
    "from {s.top} down to {s.bottom} MHz. A slice of this problem is read with Second Listen's loop: in a clone of its "
    "repository, python3 slice/work.py, handed the path to quilt and this problem's slug, takes the slice and runs "
    "reading.py {s.cadence} {s.number}, which first shows that this machine's numbers are every other machine's, then "
    "reads only this slice from the archive, some 300 MB, reduces it to a product of at most a megabyte and judges the "
    "product. "
    "The loop then puts the product, the slice's source and its fast product at the tracker, each under the hash of "
    "its bytes, reads them back, and hands the answer back sealed. An answer handed back by hand puts none of the "
    "three, so it names bytes nobody can read. The answer names the slice by the hash of its samples, the bytes of "
    "the archive it was read from by its source, and what was found in it by its product. It names the reduction "
    "that made the product, which is the one reduction this problem takes products from, and the judge that read it. "
    "Beside them it names the fast search's own product, of lines drifting faster than the three searches reach, and "
    "its reduction and judge. Each slice is read on two machines of unrelated keys, and both readings are kept."
)
# The schema of a reading made by reading.py. A name is `sha256:` and sixty-four hex characters, 71 in all.
#
# `reduce` is fixed: a product is what one reduction makes of a slice, and two products stand beside each other only
# where the same reduction made both, so the door refuses a reading made by any other. The reduction's name covers
# every file but the judge whose change can change a field or a kept blob: the reduction with its ladder and searches,
# and reading.py, which makes the fields of what the judge says, read/source.py, which reads the slice and makes its
# samples and its source, and slice/fetch.py, which read/source.py reads a recording with (NAME_FILES in
# reduce/reduce.py). They are in this name and not in a third one, so a reading keeps the fields it had, and one made
# by other code than these files is refused here as one made by another reduction.
#
# `judge` is fixed too. The events and the counts of a reading are one judge's word on its product, and two readings
# of a slice are compared field by field, so both are to be the same judge's: with the judge left open, a reading by
# a changed judge would be taken at the door and stand beside an honest one as a reading that differs. Fixing it
# costs a later judge nothing. A later judge is no new reading and no new version of the problem: it is run over the
# products already kept, each named by a reading's `product`, and what it says is published beside the record. A
# pattern written from a tree with a later judge is another schema, so other pieces, and would ask for every slice
# again: write a problem's next version only for a new reduction.
#
# No number carries a tolerance: two machines that pass the self test make the same product, so every field is the
# same on both, and `agree` is every field.
#
# `crowded` and `unjudged` are what a slice too full for its product leaves unsaid: the places that can never be
# events whose fate is not told apart, and the places that could have been events and were not judged. A reading
# whose `unjudged` is not 0 says itself that it may hold fewer events than the slice does.
#
# The fast fields are the fast search's, beside the three and never among them: `fast_reduce` and `fast_judge` are
# fixed as `reduce` and `judge` are, for the same reasons, and `fast_product` names the third blob. `events` stays the
# three searches' alone. `fast_also` names, for each fast event, the kinds of the three's events beside it, at most
# "steady,curved,blinking".
READING_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["reduce", "judge", "samples", "source", "product", "events", "frequencies_mhz", "drifts_hz_s",
                 "kinds", "hits", "still", "wide", "off_target", "not_again", "crowded", "unjudged", "planted",
                 "planted_found", "planted_faint", "planted_still", "planted_wide", "planted_off_target",
                 "planted_not_again", "planted_crowded", "planted_unjudged", "fast_reduce", "fast_judge",
                 "fast_product", "fast_events", "fast_frequencies_mhz", "fast_drifts_hz_s", "fast_also", "fast_hits",
                 "fast_off_target", "fast_not_again", "fast_unjudged", "fast_planted_found", "fast_planted_faint",
                 "fast_planted_off_target", "fast_planted_not_again", "fast_planted_unjudged"],
    "properties": {
        "reduce": {"enum": ["<the reduction of this tree>"]},
        "judge": {"enum": ["<the judge of this tree>"]},
        "samples": {"type": "string", "minLength": 71, "maxLength": 71},
        "source": {"type": "string", "minLength": 71, "maxLength": 71},
        "product": {"type": "string", "minLength": 71, "maxLength": 71},
        "events": {"type": "integer"},
        "frequencies_mhz": {"type": "array", "maxItems": 50, "items": {"type": "number"}},
        "drifts_hz_s": {"type": "array", "maxItems": 50, "items": {"type": "number"}},
        "kinds": {"type": "array", "maxItems": 50, "items": {"enum": ["steady", "curved", "blinking"]}},
        "hits": {"type": "integer"},
        "still": {"type": "integer"},
        "wide": {"type": "integer"},
        "off_target": {"type": "integer"},
        "not_again": {"type": "integer"},
        "crowded": {"type": "integer"},
        "unjudged": {"type": "integer"},
        "planted": {"type": "integer"},
        "planted_found": {"type": "array", "maxItems": 6, "items": {"type": "integer"}},
        "planted_faint": {"type": "integer"},
        "planted_still": {"type": "integer"},
        "planted_wide": {"type": "integer"},
        "planted_off_target": {"type": "integer"},
        "planted_not_again": {"type": "integer"},
        "planted_crowded": {"type": "integer"},
        "planted_unjudged": {"type": "integer"},
        "fast_reduce": {"enum": ["<the fast reduction of this tree>"]},
        "fast_judge": {"enum": ["<the fast judge of this tree>"]},
        "fast_product": {"type": "string", "minLength": 71, "maxLength": 71},
        "fast_events": {"type": "integer"},
        "fast_frequencies_mhz": {"type": "array", "maxItems": 50, "items": {"type": "number"}},
        "fast_drifts_hz_s": {"type": "array", "maxItems": 50, "items": {"type": "number"}},
        "fast_also": {"type": "array", "maxItems": 50, "items": {"type": "string", "maxLength": 22}},
        "fast_hits": {"type": "integer"},
        "fast_off_target": {"type": "integer"},
        "fast_not_again": {"type": "integer"},
        "fast_unjudged": {"type": "integer"},
        "fast_planted_found": {"type": "array", "maxItems": 6, "items": {"type": "integer"}},
        "fast_planted_faint": {"type": "integer"},
        "fast_planted_off_target": {"type": "integer"},
        "fast_planted_not_again": {"type": "integer"},
        "fast_planted_unjudged": {"type": "integer"},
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


def is_hash(v):
    """Whether `v` names a problem: sha256: and 64 lowercase hex characters."""
    return (isinstance(v, str) and len(v) == 71 and v.startswith("sha256:")
            and all(ch in "0123456789abcdef" for ch in v[7:]))


def reading_schema(names=None):
    """The schema of a reading with the four names filled in: the ones handed in, {"reduce": ..., "judge": ...,
    "fast_reduce": ..., "fast_judge": ...}, or the names of the code in this tree, which loads the reductions and
    the judges."""
    if names is None:
        sys.path.insert(0, os.path.join(HERE, ".."))
        import reading

        names = reading.names()
    schema = json.loads(json.dumps(READING_SCHEMA))
    schema["properties"]["reduce"]["enum"] = [names["reduce"]]
    schema["properties"]["judge"]["enum"] = [names["judge"]]
    schema["properties"]["fast_reduce"]["enum"] = [names["fast_reduce"]]
    schema["properties"]["fast_judge"]["enum"] = [names["fast_judge"]]
    return schema


def main(args):
    first = int(args[args.index("--first") + 1]) if "--first" in args else 0
    count = int(args[args.index("--count") + 1]) if "--count" in args else None
    prev = args[args.index("--prev") + 1] if "--prev" in args else None
    if "--reading" in args and not is_hash(prev):
        raise SystemExit("--reading writes a problem's next version: --prev names the version it follows, as "
                         "sha256: and 64 lowercase hex characters, so that the slug stays one line of versions")
    if prev is not None and not is_hash(prev):
        raise SystemExit("--prev names a problem by its hash, sha256: and 64 lowercase hex characters")
    valued = ("--first", "--count", "--prev")
    names = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in valued)]
    m = fetch.load_manifest()
    rows = []
    for name in names:
        c = m["cadences"][name]
        fch1, foff, nchans = band(c)
        last = nchans // fetch.FINE
        for k in range(first, min(last, first + count) if count else last):
            rows.append({"cadence": name, "number": k, "target": c["target"], "date": date(c["scans"][0]["mjd"]),
                         "top": f"{fch1 + foff * k * fetch.FINE:.2f}",
                         "bottom": f"{fch1 + foff * ((k + 1) * fetch.FINE - 1):.2f}"})
    one = m["cadences"][names[0]]
    label = (f"{one['target'].replace('HIP', 'HIP ')}, recorded {date(one['scans'][0]['mjd'])}" if len(names) == 1
             else f"{len(names)} cadences")
    if "--reading" in args:
        brief, schema = READING_BRIEF, reading_schema()
        agree = list(schema["required"])
    else:
        brief, schema = BRIEF, json.loads(json.dumps(SCHEMA))
        schema["properties"]["step"]["enum"] = [run.step()]
        agree = ["samples", "events", "frequencies_mhz", "drifts_hz_s", "kinds"]
    pattern = {
        "title": f"Second Listen: {label}, searched again slice by slice",
        "done_when": "Every slice here has been searched on two machines of unrelated keys, and both readings of each "
                     "are kept on the record.",
        "slug": f"second-listen-{names[0]}" if len(names) == 1 else "second-listen",
        "topics": ["seti", "second-listen", "breakthrough-listen", "radio", "green-bank"],
        "settings": {"challenge_window_h": 48, "lease_h": 2, "endgame_at": 1, "budget": len(rows), "patch_max": 0},
        "data": {"slices": rows, "cadences": [{"name": name, **m["cadences"][name]} for name in names]},
        "pieces": {"slice/*": {"count": len(rows), "verifier": "record:2", "requires": ["shell"],
                               "data": {"s": "slices"}, "brief": brief, "schema": schema, "agree": agree}},
    }
    if prev:
        pattern["prev"] = prev
    return pattern


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), indent=1))
