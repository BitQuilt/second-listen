"""Packs the recordings the search check runs on, in a form numpy alone reads, and names their bytes in MANIFEST.json.

    python3 checks/pack.py <folder of slice-<n>.npz>

The folder holds eight slices of the cadence hip17147-a, 169 to 176, as slice/fetch.py keeps a slice. Two files are
written beside this one:

quiet.npz is the receiver's own noise. From each slice, whose band is 1400 to 1427 MHz, the one kept clear of
transmitters for the hydrogen line, one stretch of 65,536 channels is taken in all six scans: a stretch in which none
of the three pinned searches found anything in any scan. Each time sample is divided by its median over the stretch,
and what is left is kept in steps of a sixteenth of the noise's scatter, one byte a value.

windows.npz is the eleven windows of checks/real/, cut where the interference is thickest and around the events the
slice step found, each value kept to 11 bits of its fraction, which is a four-hundredth of the noise or less.
"""
import glob
import hashlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WIDTH = 65536
STRETCHES = {169: 2, 170: 11, 171: 3, 172: 1, 173: 2, 174: 2, 175: 1, 176: 9}  # the slice, and which stretch of it


def sha256_of(path):
    with open(path, "rb") as f:
        return "sha256:" + hashlib.sha256(f.read()).hexdigest()


def quiet(folder):
    kept, heads = {}, {}
    for n, k in STRETCHES.items():
        with np.load(os.path.join(folder, f"slice-{n}.npz")) as z:
            heads[str(n)] = json.loads(str(z["heads"]))
            for h in heads[str(n)]:
                h["fch1"] += h["foff"] * k * WIDTH
            for i in range(6):
                x = z[f"scan{i}"][:, k * WIDTH:(k + 1) * WIDTH].astype(np.float64)
                x = x / np.median(x, axis=1, keepdims=True) - 1
                scatter = 1.4826 * float(np.median(np.abs(x)))
                kept[f"{n}-{i}"] = np.clip(np.round(x / scatter * 16 + 96), 0, 255).astype(np.uint8)
    np.savez_compressed(os.path.join(HERE, "quiet.npz"), heads=json.dumps(heads), **kept)


def windows():
    import h5py
    import hdf5plugin  # noqa: F401

    kept, heads = {}, {}
    for path in sorted(glob.glob(os.path.join(HERE, "real", "*.h5"))):
        name = os.path.basename(path)[:-3]
        with h5py.File(path, "r") as h:
            heads[name] = []
            for i in range(6):
                d = h[f"scan{i}"]
                heads[name].append({k: (bool(v) if k == "on" else float(v)) for k, v in d.attrs.items()})
                bits = d[...].astype("<f4").view("<u4")
                bits = (bits + (1 << 11)) >> 12 << 4  # rounded to 11 bits of fraction, the low byte let go
                kept[f"{name}-{i}"] = np.stack([(bits >> s & 255).astype(np.uint8) for s in (0, 8, 16)])
    np.savez_compressed(os.path.join(HERE, "windows.npz"), heads=json.dumps(heads), **kept)


def main(argv):
    quiet(argv[0])
    windows()
    path = os.path.join(HERE, "MANIFEST.json")
    manifest = json.load(open(path))
    manifest["quiet"] = {
        "file": "checks/quiet.npz",
        "what": "Eight stretches of 65,536 channels in all six scans of Breakthrough Listen's cadence on HIP 17147, "
                "1402 to 1424 MHz, where no pinned search found anything, as checks/pack.py makes it.",
        "stretches": {f"slice {n}": f"channels {k * WIDTH} to {(k + 1) * WIDTH - 1}" for n, k in STRETCHES.items()},
        "bytes": os.path.getsize(os.path.join(HERE, "quiet.npz")), "sha256": sha256_of(os.path.join(HERE, "quiet.npz")),
    }
    manifest["windows"] = {
        "file": "checks/windows.npz",
        "what": "The eleven windows of checks/real, as checks/pack.py makes it.",
        "bytes": os.path.getsize(os.path.join(HERE, "windows.npz")),
        "sha256": sha256_of(os.path.join(HERE, "windows.npz")),
    }
    with open(path, "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
