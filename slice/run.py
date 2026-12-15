"""The one command a volunteer's machine runs for a slice: it fetches the slice from the archive, searches it across
the cadence, and prints the answer to hand back, as one line of JSON.

    python3 slice/run.py <cadence> <slice number>

It needs numpy, scipy, h5py, hdf5plugin and certifi, about a gigabyte of memory, and the network for some 300 MB
read from the archive by byte ranges. SECOND_LISTEN_ARCHIVE names another copy of the archive to read from; the
answer's `samples`, the hash of the slice's samples, says whether that copy served the same bytes.

    python3 slice/run.py --step

prints the name of the code that makes an answer and reads nothing: the hash of the files in STEP_FILES, the fetch,
the step across the cadence and the three searches it calls. Every answer carries it, and a problem of slices names
the one step whose answers it takes, so a reading made by other code is refused at the door and never stands beside
one made by this. A better search is a new step, and the problem's next version asks for every slice again.

The answer's fields:
    step             the name of the code that made the answer
    samples          the hash of the slice's samples, the six scans in the order the telescope took them
    events           how many signals were on the target and not off it, moving as a signal from far away moves
    frequencies_mhz  where each event was at the first moment of the first scan, lowest first
    drifts_hz_s      how fast each one drifted, in the same order: for a curved or blinking event, the straight
                     track that fits it best
    kinds            which search found each one first, in the same order: steady, curved or blinking
    hits             the hits of the first scan on the target that were followed, of the three searches
    still            of those, the ones that did not drift, or had not moved by the later scans on the target: the
                     telescope's own, the ground's, or a geostationary satellite's
    wide             the ones that were bursts far wider than a narrow line, as a satellite phone's are
    off_target       the ones also seen with the telescope on another star
    not_again        the ones not found again in the later scans on the target
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MOST_EVENTS = 50
# The files an answer is made by, in the order they are hashed.
STEP_FILES = ("slice/fetch.py", "slice/cadence.py", "slice/run.py", "search/steady.py", "search/curved.py",
              "search/blinking.py")


def step(root=None):
    """The name of the code that makes an answer: one hash over each file's name, length and bytes, with a line's
    ending read as a line feed, so a copy checked out on Windows has the same name."""
    h = hashlib.sha256()
    for name in STEP_FILES:
        with open(os.path.join(root or os.path.join(HERE, ".."), *name.split("/")), "rb") as f:
            data = f.read().replace(b"\r\n", b"\n")
        h.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
    return "sha256:" + h.hexdigest()


LOADED = None


def loaded():
    """The step's code, loaded once, with the name it had when it was loaded: an answer names the code that ran, so
    the files are hashed before the modules are read and again after, and a copy changed in between is refused. The
    searches load numpy and scipy, which naming the step alone does not need."""
    global LOADED
    if LOADED is None:
        name = step()
        sys.path.insert(0, HERE)
        import cadence
        import fetch

        if step() != name:
            raise SystemExit("the slice step's files changed while they were being loaded; run it again")
        LOADED = (cadence, fetch, name)
    return LOADED


def answer(name, number, manifest=None, say=None):
    """The answer for one slice, and what it took. The cadence is read from the manifest handed in, as the loop hands
    the one a problem carries, or from MANIFEST.json. `say` is told when the slice is read and the search begins."""
    cadence, fetch, made_by = loaded()
    t0 = time.time()
    xs, heads, samples, cost = fetch.fetch(name, number, manifest)
    t1 = time.time()
    if say:
        say(f"slice {number} of {name}: {round(cost['bytes'] / 1e6, 1)} MB read in {round(t1 - t0)} s, searching")
    evs, counts = cadence.events(xs, heads)
    evs = sorted(sorted(evs, key=lambda e: -e["strength"][0])[:MOST_EVENTS], key=lambda e: e["frequency_mhz"])
    ret = {
        "step": made_by,
        "samples": samples,
        "events": len(evs),
        "frequencies_mhz": [e["frequency_mhz"] for e in evs],
        "drifts_hz_s": [e["drift_hz_s"] for e in evs],
        "kinds": [e["kind"] for e in evs],
        "hits": counts["hits"],
        "still": counts["still"],
        "wide": counts["wide"],
        "off_target": counts["off_target_too"],
        "not_again": counts["not_again"],
    }
    took = {"megabytes": round(cost["bytes"] / 1e6, 1), "fetch_s": round(t1 - t0), "search_s": round(time.time() - t1)}
    return ret, took


if __name__ == "__main__":
    if sys.argv[1:] == ["--step"]:
        print(step())
        sys.exit(0)
    ret, took = answer(sys.argv[1], int(sys.argv[2]))
    sys.stderr.write(f"read {took['megabytes']} MB in {took['fetch_s']} s, searched in {took['search_s']} s, "
                     f"{ret['events']} events\n")
    print(json.dumps(ret, separators=(",", ":")))
