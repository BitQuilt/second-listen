"""The source of a slice: exactly which bytes of the archive the slice was read from, and a read by those bytes alone.

    python3 read/source.py <cadence> <slice number> <out.source>     reads the slice and writes its source
    python3 read/source.py --read <a source> [<archive>]             reads the slice again by its source alone

A recording keeps each time sample of a slice as one chunk, compressed in blocks of 2,048 channels. A slice's source
says, for each of its six scans, the recording's name and size and the header values a search reads, and for each
chunk where it begins in the recording, how long it is, the SHA-256 of its bytes as the archive serves them, and the
length of each of its blocks. It is packed as reduce/packed.py packs anything kept by hash:

    the header     what, cadence, slice, samples (the slice's own hash, as slice/fetch.py makes it), spectra,
                   channels, chunk and block (channels in a chunk and in a block), and scans: file, bytes and head
    scan<i>/chunks a row a chunk, time sample after time sample: offset u8, length u4, hash as 32 raw bytes
    scan<i>/blocks the lengths of each chunk's blocks, u2, a row a chunk

`source_of` reads a slice as slice/fetch.py does, by the recording's own index, and makes its source in the same
pass: the scans, the heads and the samples hash are what `fetch()` gives. `read_by` reads a slice from its source
and an archive's address with one range request a chunk and no walk of the index, holds each chunk to its hash as
it arrives, and refuses bytes that are not the source's. Which copy of the archive is read is no part of a source:
the same recording at another address has the same source.

What `read_by` shows is that the bytes a source names are in the recordings it names. It does not show that they
are the slice the source says: it reads at the source's own offsets and never asks the recording's index. Two
functions hold a source to the slice it names, and audit/audit.py calls both:

    held_to_cadence(header, manifest)   fetches nothing. The cadence is one the manifest holds, the slice's number
        is one of its slices, and each scan's file, size, `on` and place are the manifest's.
    held_to_recording(header, tables, archive, scan, columns)   asks the recording. Its size is the source's, its
        layout is the source's, the scan's head is what the recording's own attributes and the slice's number give,
        and for every time sample the recording's own index puts the slice's chunk where the source says, as long
        as the source says. A chunk's bytes are not fetched for this: HDF5 is asked for the chunk, and the one
        large read it then makes, which is the chunk, is answered with nothing and its place kept (`Withheld`).
        Through slice/fetch.py's reads of 65,536 bytes, one scan of slice 186 costs 19 requests and 1,179,649
        bytes: 2 requests and 65,537 bytes to open the recording and read its attributes, then about one read
        for each time sample's part of the index.

A chunk is decoded with h5py and hdf5plugin alone: its bytes are written as they are into a dataset in memory that
has the recording's filter, and read back. Nothing here does arithmetic on a sample.
"""
import hashlib
import json
import os
import struct
import sys
import time
import urllib.parse

import h5py
import hdf5plugin
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "slice"))
sys.path.insert(0, os.path.join(HERE, "..", "reduce"))
import fetch  # noqa: E402
import packed  # noqa: E402

if int(np.__version__.split(".")[0]) < 2:
    raise SystemExit("this reads with numpy 2 or later, and this is numpy " + np.__version__)

FINE = fetch.FINE
WHAT = "the source of a slice: the bytes of the archive it was read from"
FILTER = 32008  # bitshuffle, as HDF5 registers it
LZ4 = 2  # the filter's fifth value where a block is compressed with LZ4
CHUNK = np.dtype([("offset", "<u8"), ("length", "<u4"), ("hash", "V32")])
PLACES = 0  # a count that gives each dataset in memory a name of its own


class Refused(ValueError):
    """Bytes that are not what a source says, or a source that does not hold together."""


def archive_of(cadence, manifest=None):
    """Where a cadence's recordings are read from, as slice/fetch.py decides it: SECOND_LISTEN_ARCHIVE where the
    machine's own person named a copy, else the manifest's archive, held to the places the manifest lists."""
    manifest = manifest or fetch.load_manifest()
    c = manifest["cadences"][cadence]
    if "SECOND_LISTEN_ARCHIVE" not in os.environ and not fetch.allowed(c["archive"], manifest):
        raise SystemExit(f"the cadence {cadence} is kept at {c['archive']}, which is no archive this copy reads from")
    return os.environ.get("SECOND_LISTEN_ARCHIVE", c["archive"]).rstrip("/")


class Spans(fetch.Ranged):
    """Byte spans of an archive's files, each asked for exactly, one after another over one connection. The
    connection, the resolver's fallback, the retries and what a request says of who asks are slice/fetch.py's."""

    def __init__(self, archive):
        self.base = urllib.parse.urlsplit(archive.rstrip("/"))
        self.u = self.base
        self.conn, self.requests, self.fetched = None, 0, 0
        self.agent = fetch.asks_as()

    def span(self, file, start, length, size=None):
        """The `length` bytes of a file from `start`, refused where the archive's file is not `size` bytes."""
        self.u = self.base._replace(path=f"{self.base.path}/{file}")
        body, said = self._get(start, start + length - 1)
        if len(body) != length:
            raise Refused(f"{file}: asked for {length} bytes at {start} and was sent {len(body)}")
        if size is not None and int(said.split("/")[1]) != size:
            raise Refused(f"{file}: the source says {size} bytes and the archive {said.split('/')[1]}")
        return body

    def cost(self):
        return {"requests": self.requests, "bytes": self.fetched}

    def done(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None


class Watched(fetch.Ranged):
    """A recording read as slice/fetch.py reads one, which remembers where each read began, by the hash of the bytes
    it gave. HDF5 reads a chunk whole in one read, so the read that gave a chunk's bytes says where the chunk is."""

    def __init__(self, url):
        self.seen = {}
        super().__init__(url)

    def readinto(self, b):
        at = self.pos
        n = super().readinto(b)
        if n:
            self.seen[hashlib.sha256(memoryview(b)[:n]).digest()] = at
        return n


class Withheld(fetch.Ranged):
    """A recording read as slice/fetch.py reads one, but for its large reads, which are not fetched: where each
    began and how long it was is kept, and nothing is given for it. HDF5 reads a chunk whole in one read, so asking
    it for a chunk says where the recording's own index puts the chunk, and the chunk's bytes are never asked for."""

    def __init__(self, url):
        self.large = []
        super().__init__(url)

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n < 4 * fetch.SMALL:
            return super().readinto(b)
        self.large.append((self.pos, n))
        b[:n] = bytes(n)
        self.pos += n
        return n


def blocks_of(raw, channels, block=None):
    """The lengths of a chunk's blocks and the channels in a block, from the chunk's bytes: eight bytes of its size
    uncompressed, four of a block's size, then each block as four bytes of its length and that many bytes. Refused
    where the chunk is not `channels` 32-bit samples in whole blocks of `block` channels, where a length does not
    fit sixteen bits, or where the blocks do not come to the chunk's length."""
    if len(raw) < 12:
        raise Refused("a chunk is shorter than its own first twelve bytes")
    size, wide = struct.unpack_from(">QI", raw, 0)
    if size != channels * 4:
        raise Refused(f"a chunk holds {size} bytes uncompressed, not {channels} samples of four")
    if wide == 0 or wide % 32 or (channels * 4) % wide or (block is not None and wide != block * 4):
        raise Refused(f"a chunk's blocks are {wide} bytes, which is not what this reads")
    lengths, at = np.zeros(channels * 4 // wide, dtype="<u2"), 12
    for i in range(len(lengths)):
        if at + 4 > len(raw):
            raise Refused("a chunk's blocks run past its end")
        (k,) = struct.unpack_from(">I", raw, at)
        if k > 65535:
            raise Refused(f"a block of {k} bytes does not fit the sixteen bits a source keeps its length in")
        lengths[i] = k
        at += 4 + k
    if at != len(raw):
        raise Refused(f"a chunk's blocks come to {at} bytes and the chunk is {len(raw)}")
    return lengths, wide // 4


def decoded(raws, rows, across, channels):
    """Chunks decoded: `rows` time samples of `across` chunks each, a chunk `channels` samples, given row after row
    as the archive keeps them, back as 32-bit floats [rows, across x channels]. Each chunk's bytes are written as
    they are into a dataset in memory with the recording's filter, and HDF5 reads them back."""
    global PLACES
    PLACES += 1
    with h5py.File(f"second-listen-decoded-{os.getpid()}-{PLACES}", "w", driver="core", backing_store=False) as f:
        d = f.create_dataset("data", shape=(rows, across * channels), chunks=(1, channels), dtype="<f4",
                             **hdf5plugin.Bitshuffle(nelems=0, cname="lz4"))
        for k, raw in enumerate(raws):
            d.id.write_direct_chunk((k // across, (k % across) * channels), raw)
        return d[...].astype("<f4", copy=False)


def head_of(a, number):
    """The header values a search reads, from a recording's attributes, as slice/fetch.py's `scan` makes them."""
    head = {"fch1": float(a["fch1"]) + float(a["foff"]) * number * FINE, "foff": float(a["foff"]),
            "tsamp": float(a["tsamp"]), "tstart": float(a["tstart"]), "source": str(a["source_name"])}
    if "telescope_id" in a:
        head["telescope"] = int(a["telescope_id"])
    if "src_raj" in a and "src_dej" in a:
        head["header_ra_deg"], head["header_dec_deg"] = float(a["src_raj"]) * 15.0, float(a["src_dej"])
    return head


def layout(d, number, url):
    """How a recording keeps a slice: its time samples and the channels in a chunk, refused where the recording is
    not 32-bit floats, little-endian, in chunks of one time sample that the one filter compressed with LZ4."""
    made = d.id.get_create_plist()
    if d.ndim != 3 or d.shape[1] != 1 or d.dtype != np.dtype("<f4") or d.chunks is None or d.chunks[:2] != (1, 1):
        raise Refused(f"{url} is not time samples of 32-bit floats, a chunk a time sample")
    if made.get_nfilters() != 1 or made.get_filter(0)[0] != FILTER or tuple(made.get_filter(0)[2])[4:5] != (LZ4,):
        raise Refused(f"{url} is not compressed by bitshuffle with LZ4 and nothing else")
    if FINE % d.chunks[2] or (number * FINE) % d.chunks[2]:
        raise Refused(f"{url} keeps chunks of {d.chunks[2]} channels, which a slice is not a whole number of")
    if (number + 1) * FINE > d.shape[2]:
        raise SystemExit(f"slice {number} is past the end of {url}")
    return d.shape[0], d.chunks[2]


def made(cadence, number, manifest=None):
    """A slice read from the archive and its source made in the same pass: the packed source, the six scans, their
    heads, the slice's hash, and what the read cost. The chunks are found as slice/fetch.py finds them, by HDF5
    through the recording's own index, and each is read once, whole, as the archive keeps it; where a chunk begins
    is where the read that gave its bytes began."""
    manifest = manifest or fetch.load_manifest()
    base, c = archive_of(cadence, manifest), manifest["cadences"][cadence]
    said, tables, xs, heads, cost, h = [], {}, [], [], {"requests": 0, "bytes": 0}, hashlib.sha256()
    block = spectra = chunk = None
    for i, s in enumerate(c["scans"]):
        url = f"{base}/{s['file']}"
        f = Watched(url)
        if "bytes" in s and int(s["bytes"]) != f.size:
            raise Refused(f"{url} is {f.size} bytes and the manifest says {s['bytes']}")
        with h5py.File(f, "r") as recording:
            d = recording["data"]
            if (spectra, chunk) not in ((None, None), layout(d, number, url)):
                raise Refused(f"{url} is not laid out as the cadence's first recording is")
            spectra, chunk = layout(d, number, url)
            across = FINE // chunk
            head = head_of(d.attrs, number)
            rows, raws = np.zeros(spectra * across, dtype=CHUNK), []
            lengths = np.zeros((spectra * across, 0), dtype="<u2")
            for k in range(spectra * across):
                at = (k // across, 0, number * FINE + (k % across) * chunk)
                f.seen.clear()
                mask, raw = d.id.read_direct_chunk(at)
                if mask != 0:
                    raise Refused(f"{url}: the chunk at {at} is not compressed as the others are")
                name = hashlib.sha256(raw).digest()
                begins = f.seen.get(name)
                if begins is None:  # not read whole in one read: the index is asked, which walks all of it
                    begins = d.id.get_chunk_info_by_coord(at).byte_offset
                    if begins is None or f._get(begins, begins + len(raw) - 1)[0] != raw:
                        raise Refused(f"{url}: the chunk at {at} is not where its index says")
                one, block = blocks_of(raw, chunk, block)
                if lengths.shape[1] == 0:
                    lengths = np.zeros((spectra * across, len(one)), dtype="<u2")
                rows[k] = (begins, len(raw), name)
                lengths[k] = one
                raws.append(raw)
        x = decoded(raws, spectra, across, chunk)
        head["on"] = s["on"]
        if "ra_deg" in s and "dec_deg" in s:
            head["ra_deg"], head["dec_deg"] = float(s["ra_deg"]), float(s["dec_deg"])
        said.append({"file": s["file"], "bytes": f.size, "head": head})
        tables[f"scan{i}/chunks"], tables[f"scan{i}/blocks"] = rows, lengths
        xs.append(x)
        heads.append(head)
        h.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
        cost = {"requests": cost["requests"] + f.requests, "bytes": cost["bytes"] + f.fetched}
    samples = "sha256:" + h.hexdigest()
    header = {"what": WHAT, "cadence": cadence, "slice": number, "samples": samples, "spectra": spectra,
              "channels": FINE, "chunk": chunk, "block": block, "scans": said}
    return packed.pack(header, tables), xs, heads, samples, cost


def source_of(cadence, number, manifest=None):
    """A slice's packed source, its six scans, their heads and its hash: `made` without the cost."""
    return made(cadence, number, manifest)[:4]


def starts(lengths):
    """Where each block of a chunk begins within the chunk, and where the last ends: the twelve bytes at the
    chunk's head, then each block's four bytes of length and its bytes."""
    out = np.zeros(len(lengths) + 1, dtype=np.int64)
    out[0] = 12
    out[1:] = 12 + np.cumsum(lengths.astype(np.int64) + 4)
    return out


def opened(source):
    """A source's header and tables, refused where it is not a source or does not hold together: a table for each
    scan, a row for each chunk, and each chunk's blocks coming to the chunk's length."""
    try:
        header, tables = packed.unpack(source)
    except (ValueError, KeyError, TypeError, struct.error) as e:
        raise Refused(f"these bytes are not a packed source: {e}")
    if header.get("what") != WHAT:
        raise Refused("these packed bytes are not the source of a slice")
    chunk, block, spectra, channels = (header[k] for k in ("chunk", "block", "spectra", "channels"))
    if min(chunk, block, spectra, channels) < 1 or channels % chunk or chunk % block:
        raise Refused("a source's chunks are whole blocks and its slice whole chunks")
    for i in range(len(header["scans"])):
        rows, lengths = tables.get(f"scan{i}/chunks"), tables.get(f"scan{i}/blocks")
        if rows is None or lengths is None or rows.dtype != CHUNK or lengths.dtype != np.dtype("<u2"):
            raise Refused(f"a source has a table of chunks and a table of blocks for scan {i}")
        if rows.shape != (spectra * (channels // chunk),) or lengths.shape != (len(rows), chunk // block):
            raise Refused(f"scan {i}'s tables are not a row a chunk and a length a block")
        if not np.array_equal(12 + (lengths.astype(np.int64) + 4).sum(axis=1), rows["length"].astype(np.int64)):
            raise Refused(f"scan {i}: a chunk's blocks do not come to the chunk's length")
        if int((rows["offset"].astype(np.int64) + rows["length"]).max()) > header["scans"][i]["bytes"]:
            raise Refused(f"scan {i}: a chunk runs past the end of its recording")
    return header, tables


def heads_of(header):
    """The six heads a source keeps, as slice/fetch.py's `fetch` gives them."""
    return [dict(s["head"]) for s in header["scans"]]


def held_to_cadence(header, manifest=None):
    """Refuses a source that is not of the cadence it names, as a manifest lays the cadence out: the cadence is the
    manifest's, the slice's number is one of its slices, and each scan's file, size, `on` and place are the
    manifest's. It fetches nothing. The manifest is MANIFEST.json where none is handed in; the loop hands in the
    one with the cadences a problem carries."""
    manifest = manifest or fetch.load_manifest()
    c = (manifest.get("cadences") or {}).get(header.get("cadence"))
    if c is None:
        raise Refused(f"the source names the cadence {header.get('cadence')}, which the manifest does not hold")
    number = header.get("slice")
    if not isinstance(number, int) or isinstance(number, bool) or number < 0 or number >= int(c.get("slices", 1 << 62)):
        raise Refused(f"the source names slice {number}, which is no slice of {header['cadence']}")
    if header.get("channels") != FINE or len(header["scans"]) != len(c["scans"]):
        raise Refused("the source is not a slice of as many channels and scans as the cadence's")
    for i, (mine, theirs) in enumerate(zip(header["scans"], c["scans"])):
        head = mine.get("head") or {}
        wanted = {"file": (mine.get("file"), theirs["file"]), "on": (head.get("on"), theirs["on"])}
        if "bytes" in theirs:
            wanted["bytes"] = (mine.get("bytes"), int(theirs["bytes"]))
        if "ra_deg" in theirs and "dec_deg" in theirs:
            wanted["ra_deg"] = (head.get("ra_deg"), float(theirs["ra_deg"]))
            wanted["dec_deg"] = (head.get("dec_deg"), float(theirs["dec_deg"]))
        elif "ra_deg" in head or "dec_deg" in head:
            raise Refused(f"scan {i}: the source gives a place and the manifest gives none")
        for key, (said, known) in wanted.items():
            if said != known or type(said) is not type(known):
                raise Refused(f"scan {i}: the source says {key} {said} and the manifest {known}")


def held_to_recording(header, tables, archive, scan, columns=None):
    """Refuses a source whose scan is not the slice it names in the recording itself, and gives the requests and
    bytes the asking took. The recording at `archive` is as many bytes as the source says and laid out as the
    source says; the scan's head is what the recording's attributes and the slice's number give, with nothing
    beside it but `on` and the place, which `held_to_cadence` holds; and for each time sample, the recording's own
    index puts each of the slice's chunks named in `columns` (all of them where none is named) at the source's
    offset with the source's length. No chunk's bytes are fetched."""
    s, number, chunk = header["scans"][scan], header["slice"], header["chunk"]
    across, rows = header["channels"] // chunk, tables[f"scan{scan}/chunks"]
    url = f"{archive.rstrip('/')}/{s['file']}"
    f = Withheld(url)
    try:
        if f.size != s["bytes"]:
            raise Refused(f"{url} is {f.size} bytes and the source says {s['bytes']}")
        with h5py.File(f, "r") as recording:
            d = recording["data"]
            try:
                laid = layout(d, number, url)
            except SystemExit as e:
                raise Refused(str(e))
            if laid != (header["spectra"], chunk):
                raise Refused(f"{url} is not laid out as the source says: {laid} and not "
                              f"{(header['spectra'], chunk)}")
            head = head_of(d.attrs, number)
            mine = dict(s["head"])
            for key in ("on", "ra_deg", "dec_deg"):
                mine.pop(key, None)
            if mine != head or any(type(mine[k]) is not type(head[k]) for k in head):
                unlike = sorted(k for k in set(mine) | set(head) if mine.get(k) != head.get(k))
                raise Refused(f"scan {scan}: the source's head is not what the recording's attributes and slice "
                              f"{number} give: {', '.join(unlike) or 'a type'} differs")
            for t in range(header["spectra"]):
                for j in (range(across) if columns is None else columns):
                    at, k = (t, 0, number * FINE + j * chunk), t * across + j
                    f.large.clear()
                    mask, _raw = d.id.read_direct_chunk(at)
                    if len(f.large) == 1:
                        place = f.large[0]
                    else:  # not read whole in one large read: the index is asked outright, which walks more of it
                        info = d.id.get_chunk_info_by_coord(at)
                        place = (info.byte_offset, info.size)
                    if mask != 0 or place != (int(rows["offset"][k]), int(rows["length"][k])):
                        raise Refused(f"scan {scan}: the recording's index puts time sample {t} of slice {number} at "
                                      f"byte {place[0]}, {place[1]} bytes, and the source says byte "
                                      f"{int(rows['offset'][k])}, {int(rows['length'][k])} bytes")
        return {"requests": f.requests, "bytes": f.fetched}
    finally:
        if f.conn is not None:
            f.conn.close()


def read_by(source, archive=None):
    """A slice read by its source alone: one range request a chunk, no walk of the recording's index, each chunk
    held to the source's hash as it arrives and refused where it differs. The six scans, their heads, the slice's
    hash, and what the read cost. `archive` is the address the recordings are under; with none it is the cadence's
    own, as `archive_of` gives it. It shows that the source's bytes are in the recordings, and not that they are
    the slice the source names: `held_to_recording` asks the index that."""
    header, tables = opened(source)
    asked = Spans(archive or archive_of(header["cadence"]))
    across, xs, h = header["channels"] // header["chunk"], [], hashlib.sha256()
    try:
        for i, s in enumerate(header["scans"]):
            raws = []
            for k, row in enumerate(tables[f"scan{i}/chunks"]):
                raw = asked.span(s["file"], int(row["offset"]), int(row["length"]), s["bytes"])
                if hashlib.sha256(raw).digest() != row["hash"].tobytes():
                    raise Refused(f"{s['file']}: chunk {k} of scan {i} is not the bytes the source names")
                raws.append(raw)
            x = decoded(raws, header["spectra"], across, header["chunk"])
            xs.append(x)
            h.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
    finally:
        asked.done()
    samples = "sha256:" + h.hexdigest()
    if samples != header["samples"]:
        raise Refused(f"the chunks decode to {samples} and the source says {header['samples']}")
    return xs, heads_of(header), samples, asked.cost()


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "--read":
        source = open(sys.argv[2], "rb").read()
        xs, heads, samples, cost = read_by(source, sys.argv[3] if len(sys.argv) > 3 else None)
        said = {"source": packed.name(source), "samples": samples}
    else:
        cadence, number, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
        source, xs, heads, samples, cost = made(cadence, number)
        with open(out, "wb") as f:
            f.write(source)
        said = {"cadence": cadence, "slice": number, "source": packed.name(source), "source_bytes": len(source),
                "samples": samples}
    print(json.dumps({**said, "requests": cost["requests"], "megabytes": round(cost["bytes"] / 1e6, 1),
                      "seconds": round(time.time() - t0, 1)}))
