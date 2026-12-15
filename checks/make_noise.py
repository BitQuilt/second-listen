"""How checks/noise.h5 was made from the recording Berkeley publishes, so that anyone can make it again and compare.

    python3 checks/make_noise.py <Voyager1.single_coarse.fine_res.h5> [<noise.h5 to write>]

The recording is held to the hash checks/MANIFEST.json gives it. Its samples are then changed in three ways, so that
nothing the telescope really received is left: the tenth of the band that holds the spacecraft's signal is covered
with a quiet tenth, the spike at the middle channel is covered with the noise beside it, and each time sample's
middle seven tenths of the band is rolled round by an offset of its own. The samples that come out are hashed as
32-bit floats in the file's own order, and that hash is the one the manifest gives for the noise, whatever container
or compression they are written in.
"""
import hashlib
import json
import os
import sys

import h5py
import hdf5plugin
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
manifest = json.load(open(os.path.join(HERE, "MANIFEST.json")))
src = sys.argv[1]
h = hashlib.sha256()
with open(src, "rb") as f:
    for block in iter(lambda: f.read(1 << 20), b""):
        h.update(block)
print("the recording's hash:  sha256:" + h.hexdigest())
print("the manifest's:       ", manifest["recording"]["sha256"])
if "sha256:" + h.hexdigest() != manifest["recording"]["sha256"]:
    sys.exit("these are not the bytes the manifest names")

with h5py.File(src, "r") as f:
    d = f["data"]
    x = d[:, 0, :].astype(np.float32)
    root, attrs = dict(f.attrs.items()), dict(d.attrs.items())
T, N = x.shape
rng = np.random.default_rng(71)
x[:, 700000:800000] = x[:, 250000:350000]
x[:, N // 2 - 100:N // 2 + 101] = x[:, N // 2 + 900:N // 2 + 1101]
lo, hi = int(0.15 * N), int(0.85 * N)
for n in range(T):
    x[n, lo:hi] = np.roll(x[n, lo:hi], int(rng.integers(20000, hi - lo - 20000)))
samples = "sha256:" + hashlib.sha256(np.ascontiguousarray(x, dtype="<f4").tobytes()).hexdigest()
print("the noise's samples:  ", samples)
print("the manifest's:       ", manifest["noise"]["samples_sha256"])
if samples != manifest["noise"]["samples_sha256"]:
    sys.exit("the samples made here are not the samples the manifest names")
if len(sys.argv) > 2:
    with h5py.File(sys.argv[2], "w") as b:
        for k, v in root.items():
            b.attrs[k] = v
        ds = b.create_dataset("data", data=x[:, None, :], chunks=(1, 1, 16384), **hdf5plugin.Bitshuffle(nelems=0, cname="lz4"))
        for k, v in attrs.items():
            ds.attrs[k] = v
        ds.attrs["source_name"] = "TARGET"
        ds.attrs["rawdatafile"] = "guppi_57650_67573_TARGET_0002.0000.raw"
    print("written", sys.argv[2])
print("the noise is made from the recording the manifest names")
