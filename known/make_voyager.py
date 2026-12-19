"""How known/voyager.h5 was cut from the recording Berkeley publishes, so that anyone can cut it again and compare.

    python3 known/make_voyager.py <Voyager1.single_coarse.fine_res.h5> [<voyager.h5 to write>]

The recording is the one checks/MANIFEST.json names, a five-minute Green Bank Telescope observation of the Voyager 1
spacecraft that Breakthrough Listen publishes as a test file, and it is held to the hash given there before it is
opened. The window is CHANNELS of its channels from FIRST on, all sixteen time samples, with nothing changed: the
spacecraft's carrier crosses the middle of it. The samples are hashed as 32-bit floats in the file's own order, and
that hash is the one known/MANIFEST.json gives, whatever container or compression they are written in.

With a second argument the window is written in Breakthrough Listen's own format, as checks/noise.h5 is: the dataset
`data`, sixteen by one by CHANNELS 32-bit floats, compressed with bitshuffle and LZ4, with the header of the cut as
its attributes: `fch1`, the frequency of the window's first channel in MHz, and the recording's `foff`, `tsamp` and
`tstart`. So `python3 search/steady.py known/voyager.h5 hits.csv` runs on it as on any recording. The manifest's
`window` is then written again from the file, and nothing else in the manifest is touched.
"""
import hashlib
import json
import os
import sys

import h5py
import hdf5plugin
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = 739736  # the window's first channel in the recording: the carrier's channel at the first moment, less 8,192
CHANNELS = 16384


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return "sha256:" + h.hexdigest()


def main(argv):
    recording = json.load(open(os.path.join(HERE, "..", "checks", "MANIFEST.json")))["recording"]
    listed_path = os.path.join(HERE, "MANIFEST.json")
    listed = json.load(open(listed_path)) if os.path.exists(listed_path) else {}
    src = argv[0]
    got = sha256_of(src)
    print("the recording's hash:  " + got)
    print("the checks' manifest:  " + recording["sha256"])
    if got != recording["sha256"]:
        print("these are not the bytes the checks' manifest names", file=sys.stderr)
        return 1
    with h5py.File(src, "r") as f:
        d = f["data"]
        x = np.ascontiguousarray(d[:, 0, FIRST:FIRST + CHANNELS], dtype="<f4")
        head = {"fch1": float(d.attrs["fch1"]) + float(d.attrs["foff"]) * FIRST, "foff": float(d.attrs["foff"]),
                "tsamp": float(d.attrs["tsamp"]), "tstart": float(d.attrs["tstart"])}
    samples = "sha256:" + hashlib.sha256(x.tobytes()).hexdigest()
    print("the window's samples:  " + samples)
    known = listed.get("window", {}).get("samples_sha256")
    if known is not None:
        print("this manifest's:       " + known)
        if samples != known:
            print("the samples cut here are not the samples known/MANIFEST.json names", file=sys.stderr)
            return 1
    if len(argv) > 1:
        with h5py.File(argv[1], "w") as b:
            ds = b.create_dataset("data", data=x[:, None, :], chunks=(1, 1, CHANNELS),
                                  **hdf5plugin.Bitshuffle(nelems=0, cname="lz4"))
            for k, v in head.items():
                ds.attrs[k] = v
        listed.setdefault("what", "A window of a real recording with a real transmitter in it, which the searches are "
                                  "held to finding: known/voyager_test.py.")
        listed["window"] = {
            "file": "known/voyager.h5",
            "what": "Sixteen time samples by 16,384 channels of the recording, unchanged, with the Voyager 1 "
                    "spacecraft's carrier crossing the middle and its two sidebands near the edges.",
            "bytes": os.path.getsize(argv[1]),
            "sha256": sha256_of(argv[1]),
            "samples_sha256": samples,
            "recording": recording["name"],
            "recording_sha256": recording["sha256"],
            "from": recording["from"],
            "first_channel": FIRST,
            "channels": CHANNELS,
            "time_samples": int(x.shape[0]),
            **head,
        }
        with open(listed_path, "w") as f:
            json.dump(listed, f, indent=1)
            f.write("\n")
        print("written", argv[1])
    print("the window is cut from the recording the checks' manifest names")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
