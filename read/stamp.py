"""A stamp: a few channels of a slice, in every time sample of all six scans, read from the archive by the slice's
source without reading the slice.

    python3 read/stamp.py <source file> <lo> <hi> <out.npz> [<archive>]

A recording compresses each time sample of a slice in blocks of 2,048 channels, and a slice's source (read/source.py)
keeps the length of every block, so where a block begins in the recording is a sum. A stamp asks for the blocks that
hold channels lo to hi and no others: one range request for each time sample of each scan, 96 for a cadence, each
the run of neighbouring blocks that covers the channels. A run is decoded alone, with h5py and hdf5plugin: twelve
bytes that say how many bytes it holds and how long a block is are put before it, and HDF5 reads it back through
the recording's filter. Channels are numbered within the slice as slice/fetch.py numbers them, from 0 at the top
of the slice's band, and hi is the first channel left out.

It gives six arrays of 32-bit floats [16, hi - lo], the six heads, and what the read cost. A stamp's head is the
slice's with `fch1` moved to the stamp's first channel, so the stamp reads as a narrow slice of its own.

What a stamp is held to: each block's own four bytes of length are the source's, and each run is as long as the
source says. A source keeps a hash of each whole chunk and none of a block, so a stamp's samples are not held to a
hash: `read_by` in read/source.py is the read that is.
"""
import json
import os
import struct
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import source as sources  # noqa: E402


def stamp(source, archive, lo, hi, scan=None):
    """Channels lo to hi of a slice, hi left out, from its packed source and an archive's address: six arrays
    [spectra, hi - lo], the heads with `fch1` at channel lo, and the requests and bytes the read took. With no
    archive it is the cadence's own, as read/source.py's `archive_of` gives it. With `scan`, that scan alone is
    read, and the one array is its."""
    header, tables = sources.opened(source)
    chunk, block, spectra = header["chunk"], header["block"], header["spectra"]
    if not 0 <= lo < hi <= header["channels"]:
        raise sources.Refused(f"a stamp is channels within the slice, and {lo} to {hi} is not")
    across = header["channels"] // chunk
    asked = sources.Spans(archive or sources.archive_of(header["cadence"]))
    xs = []
    try:
        for i, s in enumerate(header["scans"]):
            if scan is not None and i != scan:
                continue
            rows, lengths = tables[f"scan{i}/chunks"], tables[f"scan{i}/blocks"]
            parts = []
            for j in range(lo // chunk, (hi - 1) // chunk + 1):
                first = max(lo, j * chunk) - j * chunk
                last = min(hi, (j + 1) * chunk) - j * chunk
                b0, b1 = first // block, (last - 1) // block + 1
                runs = []
                for t in range(spectra):
                    k = t * across + j
                    at = sources.starts(lengths[k])
                    begins = int(rows["offset"][k]) + int(at[b0])
                    raw = asked.span(s["file"], begins, int(at[b1] - at[b0]), s["bytes"])
                    p = 0
                    for b in range(b0, b1):
                        if struct.unpack_from(">I", raw, p)[0] != int(lengths[k, b]):
                            raise sources.Refused(f"{s['file']}: chunk {k} has a block that is not the source's length")
                        p += 4 + int(lengths[k, b])
                    runs.append(struct.pack(">QI", (b1 - b0) * block * 4, block * 4) + raw)
                x = sources.decoded(runs, spectra, 1, (b1 - b0) * block)
                parts.append(x[:, first - b0 * block:last - b0 * block])
            xs.append(np.ascontiguousarray(np.concatenate(parts, axis=1), dtype="<f4"))
    finally:
        asked.done()
    heads = sources.heads_of(header)
    for head in heads:
        head["fch1"] = head["fch1"] + head["foff"] * lo
    return xs, heads, asked.cost()


if __name__ == "__main__":
    lo, hi, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    data = open(sys.argv[1], "rb").read()
    t0 = time.time()
    xs, heads, cost = stamp(data, sys.argv[5] if len(sys.argv) > 5 else None, lo, hi)
    np.savez(out, **{f"scan{i}": x for i, x in enumerate(xs)}, heads=json.dumps(heads), lo=lo, hi=hi,
             source=sources.packed.name(data))
    print(json.dumps({"source": sources.packed.name(data), "lo": lo, "hi": hi, "requests": cost["requests"],
                      "bytes": cost["bytes"], "seconds": round(time.time() - t0, 2)}))
