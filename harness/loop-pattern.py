"""Writes the pattern of a rehearsal's problem of the new reading, for `quilt publish` on a tracker of one's own.

    python3 harness/loop-pattern.py <cadence> <slice number> [<slice number> ...] > pattern.json

It is tools/pattern.py's pattern for the slices named, with the piece changed by hand to ask for the new reading:
the brief names reading.py where it named slice/run.py, and the schema is the answer reading.py makes, with the one
reduction and the one judge this tree holds as the fields `reduce` and `judge`, and the names of the two blobs,
`source` and `product`. The loop, slice/work.py, reads a problem whose schema names a reduction the new way.
It reads the header of the cadence's first scan from the archive, as tools/pattern.py does, so SECOND_LISTEN_ARCHIVE
names the copy to read. Where tools/pattern.py has a mode of its own for the new reading, use that for a real
problem: this file is the rehearsal's.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import pattern  # noqa: E402
import reading  # noqa: E402

NAMED = {"type": "string", "minLength": 71, "maxLength": 71}
WHOLE = ("events", "hits", "still", "wide", "off_target", "not_again", "crowded", "planted", "planted_faint",
         "planted_still", "planted_wide", "planted_off_target", "planted_not_again", "planted_crowded")


def schema():
    """The answer reading.py makes, as a schema: every field asked for, and no other taken."""
    names = reading.names()
    live = pattern.SCHEMA["properties"]
    properties = {
        "reduce": {"enum": [names["reduce"]]},
        "judge": {"enum": [names["judge"]]},
        "samples": NAMED,
        "source": NAMED,
        "product": NAMED,
        "frequencies_mhz": live["frequencies_mhz"],
        "drifts_hz_s": live["drifts_hz_s"],
        "kinds": live["kinds"],
        "planted_found": {"type": "array", "maxItems": 6, "items": {"type": "integer"}},
        **{field: {"type": "integer"} for field in WHOLE},
    }
    return {"type": "object", "additionalProperties": False, "required": sorted(properties), "properties": properties}


def main(args):
    cadence, numbers = args[0], [int(a) for a in args[1:]]
    made = pattern.main([cadence, "--first", str(min(numbers)), "--count", str(max(numbers) - min(numbers) + 1)])
    rows = [r for r in made["data"]["slices"] if r["number"] in numbers]
    piece = made["pieces"]["slice/*"]
    piece.update(count=len(rows), schema=schema(), brief=piece["brief"].replace("slice/run.py", "reading.py"),
                 agree=["samples", "source", "product", "events", "frequencies_mhz", "drifts_hz_s", "kinds"])
    made["data"]["slices"] = rows
    made["settings"]["budget"] = len(rows)
    made["slug"] = "second-listen-rehearsal"
    made["title"] = "A rehearsal of Second Listen's new reading: " + made["title"]
    return made


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), indent=1))
