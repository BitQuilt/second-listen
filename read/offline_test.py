"""Holds the source of a slice, the read by it and the stamp to the checks' own noise, with no archive.

    python3 read/offline_test.py

It serves checks/noise.h5 by byte ranges from this machine, on port 5231, as a cadence of six scans of the one
recording, and stops the server when it ends. The noise is kept as the archive keeps a recording, compressed in
blocks of 2,048 channels, in chunks of 16,384 channels where the archive's are 1,048,576, so a time sample of the
slice is 64 chunks here. It prints one line of JSON and ends with 0 where all of this holds:

    the source      `source_of` gives the scans, the heads and the samples hash slice/fetch.py's `fetch` gives, each
                    scan is h5py's own read of the file value for value, each chunk is where the file's index says
                    and as long, the read took the requests `fetch` takes, and the source packs again the same;
    the read by it  `read_by` gives the same scans and the same hash, with one request a chunk and no other;
    the stamp       a stamp is the same channels of h5py's read value for value: within one block, across blocks,
                    across chunks, at both ends of the slice, and one channel alone;
    refusals        a recording with one byte of a chunk flipped is refused by `read_by`; a recording with a block's
                    own length flipped is refused by the stamp; a source whose blocks do not come to its chunk's
                    length, a block too long for sixteen bits, and bytes that are no source are each refused.

A byte flipped inside a block's compressed bytes is not something a stamp is held to: it is counted here as what
the stamp did with it, and passes either way.
"""
import http.server
import json
import os
import struct
import sys
import tempfile
import threading

import h5py
import hdf5plugin  # noqa: F401  (registers the filter the noise is compressed with)
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.pop("SECOND_LISTEN_ARCHIVE", None)
import source as sources  # noqa: E402
import stamp as stamps  # noqa: E402

PORT = 5231
NOISE = os.path.join(HERE, "..", "checks", "noise.h5")
ON = (True, False, True, False, True, False)
STAMPS = ((100, 900), (2000, 2100), (16000, 17000), (0, 5), (1048570, 1048576), (500000, 512000), (777777, 777778))


def serving(folders):
    """A server of byte ranges on this machine: /<folder's name>/<file> from the folder of that name."""

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            return

        def do_GET(self):
            parts = self.path.strip("/").split("/")
            asked = self.headers.get("Range", "")
            if len(parts) != 2 or parts[0] not in folders or not asked.startswith("bytes="):
                self.send_response(400)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            path = os.path.join(folders[parts[0]], os.path.basename(parts[1]))
            size = os.path.getsize(path)
            a, b = asked[len("bytes="):].split("-", 1)
            a, b = int(a), min(int(b) + 1, size)
            with open(path, "rb") as f:
                f.seek(a)
                body = f.read(b - a)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {a}-{a + len(body) - 1}/{size}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def flipped(folder, name, at):
    """A copy of the noise under a folder of its own, with the one byte at `at` changed."""
    os.makedirs(os.path.join(folder, name))
    data = bytearray(open(NOISE, "rb").read())
    data[at] ^= 0x55
    with open(os.path.join(folder, name, "noise.h5"), "wb") as f:
        f.write(data)
    return os.path.join(folder, name)


def refuses(act):
    try:
        act()
    except sources.Refused:
        return True
    return False


def main():
    good = f"http://127.0.0.1:{PORT}/good"
    manifest = {"cadences": {"noise": {"archive": good, "scans": [{"file": "noise.h5", "on": on} for on in ON]}}}
    with h5py.File(NOISE, "r") as f:
        truth = f["data"][:, 0, :].astype("<f4")
    said, ok = {}, True
    with tempfile.TemporaryDirectory() as folder:
        server = serving({"good": os.path.dirname(NOISE)})
        try:
            packed_source, xs, heads, samples, cost = sources.made("noise", 0, manifest)
            fx, fheads, fsamples, fcost = sources.fetch.fetch("noise", 0, manifest)
            header, tables = sources.opened(packed_source)
            chunks = sum(len(tables[f"scan{i}/chunks"]) for i in range(6))
            with h5py.File(NOISE, "r") as f:
                index = [f["data"].id.get_chunk_info_by_coord((k // 64, 0, (k % 64) * 16384)) for k in range(1024)]
            placed = all(
                [int(r["offset"]) for r in tables[f"scan{i}/chunks"]] == [c.byte_offset for c in index]
                and [int(r["length"]) for r in tables[f"scan{i}/chunks"]] == [c.size for c in index] for i in range(6))
            said["source"] = {
                "bytes": len(packed_source), "name": sources.packed.name(packed_source), "chunks": chunks,
                "as_fetch": samples == fsamples and heads == fheads and sources.heads_of(header) == fheads
                and all(np.array_equal(a, b) for a, b in zip(xs, fx)),
                "chunks_where_the_index_says": placed,
                "as_h5py": len(xs) == 6 and all(np.array_equal(x, truth) for x in xs),
                "packs_again_the_same": sources.packed.pack(header, tables) == packed_source,
                "requests": cost["requests"], "fetch_requests": fcost["requests"]}
            del fx
            rx, rheads, rsamples, rcost = sources.read_by(packed_source, good)
            said["read_by"] = {"same": rsamples == samples and rheads == fheads
                               and all(np.array_equal(a, b) for a, b in zip(rx, xs)),
                               "requests": rcost["requests"], "a_request_a_chunk": rcost["requests"] == chunks,
                               "bytes": rcost["bytes"]}
            del rx, xs
            same, least = True, None
            for lo, hi in STAMPS:
                sx, sheads, scost = stamps.stamp(packed_source, good, lo, hi)
                moved = all(h["fch1"] == f["fch1"] + f["foff"] * lo for h, f in zip(sheads, fheads))
                same = same and moved and len(sx) == 6 and all(
                    x.dtype == np.dtype("<f4") and x.shape == (16, hi - lo) and np.array_equal(x, truth[:, lo:hi])
                    for x in sx)
                least = scost if (lo, hi) == STAMPS[0] else least
            said["stamp"] = {"same": same, "stamps": len(STAMPS), "of_800_channels": least}

            # One byte of a chunk's compressed bytes, a block's own length, and a byte within a block, each flipped.
            row, lengths = tables["scan0/chunks"][5], tables["scan0/blocks"][5]
            at = sources.starts(lengths)
            within = int(row["offset"]) + int(at[2]) + 4 + int(lengths[2]) // 2
            length = int(row["offset"]) + int(at[2]) + 3
            server.shutdown()
            server.server_close()
            server = serving({"good": os.path.dirname(NOISE), "within": flipped(folder, "within", within),
                              "length": flipped(folder, "length", length)})
            there = f"http://127.0.0.1:{PORT}"
            lo, hi = 5 * 16384 + 2 * 2048, 5 * 16384 + 3 * 2048
            try:
                unheld = "the same" if np.array_equal(stamps.stamp(packed_source, there + "/within", lo, hi)[0][0],
                                                      truth[:, lo:hi]) else "other samples"
            except Exception as e:  # noqa: BLE001  (HDF5 may refuse bytes LZ4 cannot read)
                unheld = "refused: " + type(e).__name__
            short = dict(tables)
            short["scan3/blocks"] = tables["scan3/blocks"].copy()
            short["scan3/blocks"][7, 1] += 1
            long = struct.pack(">QI", 16384 * 4, 8192) + struct.pack(">I", 70000) + bytes(70000)
            said["refusals"] = {
                "read_by_a_flipped_byte": refuses(lambda: sources.read_by(packed_source, there + "/within")),
                "read_by_a_flipped_length": refuses(lambda: sources.read_by(packed_source, there + "/length")),
                "stamp_a_flipped_length": refuses(lambda: stamps.stamp(packed_source, there + "/length", lo, hi)),
                "blocks_that_do_not_sum": refuses(lambda: sources.opened(sources.packed.pack(header, short))),
                "a_block_past_sixteen_bits": refuses(lambda: sources.blocks_of(long, 16384)),
                "bytes_that_are_no_source": refuses(lambda: sources.opened(b"not a source")),
                "a_stamp_past_the_slice": refuses(lambda: stamps.stamp(packed_source, good, 10, 1 << 21))}
            said["stamp"]["a_byte_flipped_within_a_block_gives"] = unheld
        finally:
            server.shutdown()
            server.server_close()
    src = said["source"]
    ok = (src["chunks_where_the_index_says"] and src["as_fetch"] and src["as_h5py"] and src["packs_again_the_same"]
          and src["requests"] == src["fetch_requests"] and said["read_by"]["same"]
          and said["read_by"]["a_request_a_chunk"] and said["stamp"]["same"] and all(said["refusals"].values()))
    print(json.dumps({"ok": bool(ok), **said}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
