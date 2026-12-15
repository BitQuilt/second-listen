"""Cuts windows of real recordings for the search check: the stretches of a slice where the three pinned searches find
the most hits in the first scan on the target, or the stretch around an event the slice step found, each kept with all
six scans, so a search can be held to how many events it reports where the interference is thickest and where
something came closest to passing for a signal.

    python3 tools/windows.py <cadence> <slice> [--count N] [--width CHANNELS] [--out checks/real]
    python3 tools/windows.py <cadence> <slice> --at <MHz> [--width CHANNELS] [--out checks/real]

It reads the slice as the slice step does (SECOND_LISTEN_ARCHIVE and SECOND_LISTEN_RESOLVE as there), searches its
first scan on the target with the pinned searches, and takes the N windows of the given width (2 and 16,384 unless
said) with the most hits, no two overlapping. With --at it takes one window instead, centred on that frequency in the
first scan on the target, such as an event's frequency as the slice step gives it. Each is written to the folder as
<cadence>-<slice>-<first channel>.h5: the datasets scan0 to scan5, each sixteen time samples by the window's channels
as 32-bit floats, compressed with bitshuffle and LZ4, each with its header: fch1 at the window's first channel, foff,
tsamp, tstart and on. The folder's MANIFEST.json gets a line for each, with the hash of its bytes, where in Berkeley's
recordings it was cut from, how many hits the pinned searches found in it, and the frequency it is centred on where
--at gave one.
"""
import hashlib
import json
import os
import sys

import h5py
import hdf5plugin
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "slice"))
import cadence  # noqa: E402
import fetch  # noqa: E402


def option(argv, name, default):
    return argv[argv.index(name) + 1] if name in argv else default


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return "sha256:" + h.hexdigest()


def main(argv):
    name, number = argv[0], int(argv[1])
    count = int(option(argv, "--count", 2))
    width = int(option(argv, "--width", 16384))
    out = option(argv, "--out", os.path.join(HERE, "..", "checks", "real"))
    os.makedirs(out, exist_ok=True)
    manifest = fetch.load_manifest()
    xs, heads, samples, _cost = fetch.fetch(name, number, manifest)
    first = next(i for i, h in enumerate(heads) if h["on"])
    found = cadence.searched(xs[first])
    hits = []
    for kind in cadence.KINDS:
        s = cadence.SEARCHES[kind]
        hits += cadence.peaks(cadence.best_of(found, kind), s.THRESHOLD, s.KEEP_APART)
    marks = np.zeros(xs[first].shape[1], dtype=np.int32)
    for c in hits:
        marks[c] += 1
    # The hits in each window of the width, every 1,024 channels, the densest taken first and none overlapping.
    starts = np.arange(0, len(marks) - width + 1, 1024)
    totals = np.array([int(marks[s:s + width].sum()) for s in starts])
    chosen = []
    for k in np.argsort(-totals, kind="stable"):
        s = int(starts[k])
        if totals[k] == 0 or len(chosen) >= count:
            break
        if all(abs(s - t) >= width for t, _ in chosen):
            chosen.append((s, int(totals[k])))
    at = option(argv, "--at", None)
    if at is not None:
        h = heads[first]
        c = int(round((float(at) - h["fch1"]) / h["foff"]))
        if not 0 <= c < len(marks):
            print(f"{at} MHz is not in slice {number} of {name}", file=sys.stderr)
            return 2
        s = min(max(0, c - width // 2), len(marks) - width)
        chosen = [(s, int(marks[s:s + width].sum()))]
    listed_path = os.path.join(out, "MANIFEST.json")
    listed = json.load(open(listed_path)) if os.path.exists(listed_path) else {
        "what": "Windows of real recordings from Breakthrough Listen's open archive, cut by tools/windows.py where the "
                "pinned searches found the most hits, for the search check to count the events a search reports there.",
        "windows": []}
    c = manifest["cadences"][name]
    for s, total in chosen:
        file = f"{name}-{number}-{s}.h5"
        path = os.path.join(out, file)
        with h5py.File(path, "w") as h:
            for i, (x, head) in enumerate(zip(xs, heads)):
                d = h.create_dataset(f"scan{i}", data=np.ascontiguousarray(x[:, s:s + width], dtype="<f4"),
                                     chunks=(1, min(width, 16384)), **hdf5plugin.Bitshuffle(nelems=0, cname="lz4"))
                d.attrs["fch1"] = head["fch1"] + head["foff"] * s
                d.attrs["foff"] = head["foff"]
                d.attrs["tsamp"] = head["tsamp"]
                d.attrs["tstart"] = head["tstart"]
                d.attrs["on"] = bool(head["on"])
        listed["windows"] = [w for w in listed["windows"] if w["file"] != file] + [{
            "file": file,
            "sha256": sha256_of(path),
            "cadence": name,
            "slice": number,
            "slice_samples": samples,
            "first_channel": s,
            "channels": width,
            "recordings": [scan["file"] for scan in c["scans"]],
            "archive": c["archive"],
            "hits_in_first_scan_on_target": total,
            **({"around_mhz": float(at)} if at is not None else {}),
        }]
        print(f"{file}: {total} hits, {os.path.getsize(path) / 1e6:.1f} MB", flush=True)
    with open(listed_path, "w") as f:
        json.dump(listed, f, indent=1)
        f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
