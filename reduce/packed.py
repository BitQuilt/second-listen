"""A header and named tables as one run of bytes, the same on every machine.

What a reading keeps on the record beside its answer is kept this way and named by the hash of these bytes: the
product of a slice's reduction, and the source that says which bytes of the archive the slice was read from. Two
machines that hold the same header and the same tables write the same bytes, so the same name.

    pack(header, tables)   the bytes
    unpack(data)           the header and the tables again, refused where they do not pack again to the same bytes
    name(data)             "sha256:" and the hash of the bytes

The layout: MAGIC, the header's length as four bytes little-endian, the header as JSON with its keys sorted and no
space, then each table's bytes in the order of the tables' names. The header says where each table is under
`tables`: its name, its type as numpy describes it, its shape, and where its bytes begin and how many they are. A
table is little-endian and laid out with no padding. A header holds no NaN and no infinity, since JSON has none, and a
float in it is written the shortest way that reads back as the same float, as Python writes one on any machine.

So one header and its tables have one run of bytes, and `unpack` takes no other: bytes with more after the last
table, a header whose keys are not in order or that is spaced, a table out of its place, each is refused with a
sentence, since a name is to say one product and no two runs of bytes are to read as the same one.
"""
import hashlib
import json
import struct
import sys

import numpy as np

MAGIC = b"second-listen packed 1\n"


def described(dtype):
    """A table's type as JSON keeps it: numpy's own description, refused where a field is big-endian or padded."""
    dtype = np.dtype(dtype)
    descr = dtype.descr if dtype.fields else dtype.str
    fields = [f[1] for f in descr] if dtype.fields else [descr]
    if any(f.startswith(">") for f in fields) or (dtype.fields and any(f[0] == "" for f in descr)):
        raise ValueError(f"a table is little-endian with no padding, and {dtype} is not")
    return [list(f) for f in descr] if dtype.fields else descr


def pack(header, tables):
    """The bytes of a header and its tables."""
    if "tables" in header:
        raise ValueError("`tables` is the header's own word for where the tables are")
    said, body, at = [], [], 0
    for key in sorted(tables):
        table = np.ascontiguousarray(tables[key])
        raw = table.tobytes()
        said.append([key, described(table.dtype), list(table.shape), at, len(raw)])
        body.append(raw)
        at += len(raw)
    text = json.dumps({**header, "tables": said}, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return MAGIC + struct.pack("<I", len(text)) + text + b"".join(body)


def unpack(data):
    """The header and the tables of packed bytes. The tables are read in place and cannot be written to. Refused,
    with a ValueError that says why, where the bytes are not packed bytes or do not pack again to the same bytes."""
    data = bytes(data)
    if data[:len(MAGIC)] != MAGIC or len(data) < len(MAGIC) + 4:
        raise ValueError("these are not packed bytes")
    (n,) = struct.unpack("<I", data[len(MAGIC):len(MAGIC) + 4])
    start = len(MAGIC) + 4
    try:
        header = json.loads(data[start:start + n])
        body, tables = memoryview(data)[start + n:], {}
        for key, descr, shape, at, size in header.pop("tables"):
            dtype = np.dtype([tuple(f) for f in descr]) if isinstance(descr, list) else np.dtype(descr)
            tables[key] = np.frombuffer(body[at:at + size], dtype=dtype).reshape(shape)
        again = pack(header, tables)
    except (ValueError, TypeError, KeyError, AttributeError) as e:
        raise ValueError(f"these packed bytes do not unpack: {e}")
    if again != data:
        raise ValueError("these bytes do not pack again to the same bytes: something is after the last table, or "
                         "the header or a table is not where or as pack writes it")
    return header, tables


def name(data):
    """The name of packed bytes: the hash a blob is kept under."""
    return "sha256:" + hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    rows = np.zeros(3, dtype=[("channel", "<u4"), ("value", "<f4"), ("drift", "<f4")])
    rows["channel"], rows["value"] = [5, 70, 900], [6.5, 7.25, 9.0]
    once = pack({"what": "a test", "floor": 4.0, "heads": [{"fch1": 1371.9034109881186}]},
                {"b/steady": rows, "a/lengths": np.arange(6, dtype="<u2").reshape(2, 3)})
    header, tables = unpack(once)
    again = pack(header, tables)
    same = once == again and tables["b/steady"]["value"][1] == np.float32(7.25) and tables["a/lengths"].shape == (2, 3)
    refused = []
    for wrong in (once + b"\0", once[:-1], once.replace(b'"floor":4.0', b'"floor":4.00'),
                  once.replace(b'{"floor"', b'{ "floor"')):
        try:
            unpack(wrong)
        except ValueError:
            refused.append(True)
    print(json.dumps({"bytes": len(once), "name": name(once), "packs_again_the_same": bool(same),
                      "refuses_other_bytes": len(refused) == 4}))
    sys.exit(0 if same and len(refused) == 4 else 1)
