"""Holds the source of a real slice, the read by it and the stamp to the live step's own answer for that slice.

    SECOND_LISTEN_ARCHIVE=<a copy nearby> python3 read/archive_test.py <cadence> <slice> <the live answer.json> \
        [<out.source>] [<stamp lo> <stamp hi>]

It reads the slice whole twice, once to make its source and once by the source, some 300 megabytes each time, so it
is for a slice a copy of the archive nearby already holds. The live answer is what `python3 slice/run.py <cadence>
<slice>` printed. It prints one line of JSON and ends with 0 where all of this holds:

    the source      its samples hash is the live answer's `samples`, and it packs again the same;
    the read by it  `read_by` gives the same six scans, the same heads and the same hash, with one request a chunk
                    of the slice, 96, and no other;
    the stamp       a stamp of the channels given, 473000 to 474500 where none are, and one of 12,000 channels
                    about the same middle, are those channels of the slice value for value.

It says the source's size and name, and the requests, bytes and seconds of each read. With an <out.source> it
writes the packed source there, for read/stamp.py.
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import source as sources  # noqa: E402
import stamp as stamps  # noqa: E402

NETWORK = True  # it reads a slice from a copy of the archive, so the check on every push leaves it out

WIDE = 12000  # channels: what recomputing a hit with its whitening would need


def main():
    cadence, number, live = sys.argv[1], int(sys.argv[2]), json.load(open(sys.argv[3]))
    out = sys.argv[4] if len(sys.argv) > 4 else None
    lo, hi = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (473000, 474500)
    archive = sources.archive_of(cadence)
    t0 = time.time()
    packed_source, xs, heads, samples, cost = sources.made(cadence, number)
    t1 = time.time()
    if out:
        with open(out, "wb") as f:
            f.write(packed_source)
    header, tables = sources.opened(packed_source)
    chunks = sum(len(tables[f"scan{i}/chunks"]) for i in range(len(header["scans"])))
    said = {"cadence": cadence, "slice": number, "source": {
        "name": sources.packed.name(packed_source), "bytes": len(packed_source), "chunks": chunks,
        "samples": samples, "as_live": samples == live["samples"],
        "packs_again_the_same": sources.packed.pack(header, tables) == packed_source,
        "requests": cost["requests"], "megabytes": round(cost["bytes"] / 1e6, 1), "seconds": round(t1 - t0, 1)}}
    t0 = time.time()
    rx, rheads, rsamples, rcost = sources.read_by(packed_source, archive)
    said["read_by"] = {"same": rsamples == samples and rheads == heads and len(rx) == len(xs)
                       and all(np.array_equal(a, b) for a, b in zip(rx, xs)),
                       "requests": rcost["requests"], "a_request_a_chunk": rcost["requests"] == chunks,
                       "megabytes": round(rcost["bytes"] / 1e6, 1), "seconds": round(time.time() - t0, 1)}
    del rx
    middle = (lo + hi) // 2
    wide = max(0, min(middle - WIDE // 2, header["channels"] - WIDE))
    for key, (a, b) in (("stamp", (lo, hi)), ("stamp_wide", (wide, wide + WIDE))):
        t0 = time.time()
        sx, sheads, scost = stamps.stamp(packed_source, archive, a, b)
        seconds = round(time.time() - t0, 2)
        same = len(sx) == len(xs) and all(np.array_equal(s, x[:, a:b]) for s, x in zip(sx, xs)) and all(
            h["fch1"] == f["fch1"] + f["foff"] * a for h, f in zip(sheads, heads))
        said[key] = {"lo": a, "hi": b, "same": same, "requests": scost["requests"], "bytes": scost["bytes"],
                     "seconds": seconds}
    ok = (said["source"]["as_live"] and said["source"]["packs_again_the_same"] and said["read_by"]["same"]
          and said["read_by"]["a_request_a_chunk"] and said["stamp"]["same"] and said["stamp_wide"]["same"])
    print(json.dumps({"ok": bool(ok), **said}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
