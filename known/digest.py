"""Every value the slice step computes over the recordings kept in this repository, hashed into one name.

    python3 known/digest.py            prints one line of JSON: the name, each table's name, and what it ran on
    python3 known/digest.py --check    compares with known/digests.json and ends with 0 where nothing differs
    python3 known/digest.py --write    writes known/digests.json from this machine's values

Two machines' readings of a slice can stand beside each other only where the two compute the same numbers. This
runs the slice step's own code, `searched`, `judged` and `said` of slice/cadence.py, over bytes every copy of the
repository holds, and names everything it gave:
    noise     checks/noise.h5, one whole scan of 1,048,576 channels: the samples as read, and the six arrays
              `searched` makes of them, which are the steady search's best sums and the drift that gave each, the
              curved and blinking searches' best sums, and the step's plain and wide sums;
    a window  each of the eleven files in checks/real, six scans of 16,384 channels of real recordings: the same
              seven names for each scan, then what the step judged of the window, its events as it says them and
              as a list with their strengths, and its counts of what it left out and why.
An array's name is the SHA-256 of its type, its shape and its bytes, little-endian. A table's name is the SHA-256 of
its rows as JSON with sorted keys, and the one name is the SHA-256 of the tables' names in the same form. Nothing is
rounded: a sum that differs in its last bit anywhere among the twelve million the step makes of the thirty-four
million samples gives another name. The JSON says how many of each it named, as `sums` and `samples`.

What the step judged is named with equal sums in one order. The step lists a scan's hits strongest first with
numpy's default sort, which may put two exactly equal sums either way round and does so differently on different
chips: on 19 December 2026 this check ran on x86-64 machines for the first time, every sum was the known one, and
the one event of window 186 came out one channel from where arm64 machines place it, since the curved search's sums
come in equal pairs. So the hits are listed here with the lower channel first where two sums are equal, which is the
same on every machine, and `as_run` in the JSON says where this machine's own order gives the step another answer.
The live step itself is left as it is; a reading that is to be the same on every machine orders its hits this way.

With --check the first table that differs is named, and in it the first value, with the Python, numpy, scipy and
machine this ran on and the ones the known answers were written on. A machine whose samples differ read other bytes:
the file, or the library that unpacks it. A machine whose samples are the same and whose sums differ computes
differently, and its readings of the sky would differ from every other machine's the same way.

numpy before 2 is refused. numpy 2 changed what a 32-bit array becomes when it meets a 64-bit number (NEP 50): the
searches end by dividing their 32-bit sums by such a number, which numpy 2 does in 64 bits and numpy 1 did in 32, so
the two give different bits for the same recording, and a hit at the edge of a threshold on one can be none on the
other.
"""
import glob
import hashlib
import json
import os
import platform
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
KNOWN = os.path.join(HERE, "digests.json")
ARRAYS = ("steady", "drift", "curved", "blinking", "plain", "wide")
OLD_NUMPY = ("numpy {version} is older than 2, and the slice step's numbers are known for numpy 2 alone: numpy 1 "
             "divides a 32-bit sum by a 64-bit number in 32 bits and numpy 2 does it in 64 (NEP 50), so the same "
             "recording gives other bits here than on every machine whose answers these are held to. "
             "A Python environment with numpy 2 or later gives the known ones.")


def old_numpy(version):
    """The sentence that refuses a numpy before 2, or nothing where the version will do."""
    major = version.split(".")[0]
    return OLD_NUMPY.format(version=version) if major.isdigit() and int(major) < 2 else None


def stack():
    """What the numbers were computed on: the Python, the libraries and the machine."""
    import h5py
    import hdf5plugin
    import numpy
    import scipy

    return {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__,
            "h5py": h5py.__version__, "hdf5plugin": hdf5plugin.version, "machine": platform.machine(),
            "system": platform.system()}


def said_of(on):
    """A stack as one phrase."""
    return (f'Python {on["python"]}, numpy {on["numpy"]}, scipy {on["scipy"]}, h5py {on["h5py"]}, '
            f'hdf5plugin {on["hdf5plugin"]}, {on["machine"]} {on["system"]}')


def named(a):
    """An array's name: the hash of its type, its shape and its bytes, little-endian whatever the machine."""
    import numpy as np

    a = np.ascontiguousarray(a)
    a = a.astype(a.dtype.newbyteorder("<"))
    head = f"{a.dtype.str} {a.shape}\n".encode()
    return "sha256:" + hashlib.sha256(head + a.tobytes()).hexdigest()


def of_json(value):
    """The name of rows or of tables' names: the hash of their JSON with sorted keys."""
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def scan_rows(cadence, x):
    """One scan's seven names, what the searches found in it, and how many sums the six arrays hold."""
    found = cadence.searched(x)
    arrays = {"steady": found["steady"][0], "drift": found["steady"][1], "curved": found["curved"],
              "blinking": found["blinking"], "plain": found["plain"], "wide": found["wide"]}
    rows = {"samples": named(x), **{k: named(arrays[k]) for k in ARRAYS}}
    return rows, found, sum(arrays[k].size for k in ARRAYS)


def lower_first(cadence):
    """The step's own `peaks`, with two equal sums listed the lower channel first: its code to the letter but for
    the sort, which is asked to keep equal values in the order of their channels."""
    import numpy as np

    def peaks(best, least, apart, most=cadence.MOST):
        order = np.argsort(-best, kind="stable")
        order = order[best[order] > least][:20000]
        kept = []
        for c in order:
            if all(abs(int(c) - k) > apart for k in kept):
                kept.append(int(c))
            if len(kept) >= most:
                break
        return kept

    return peaks


def judged_in_one_order(cadence, found, heads):
    """What the step judges of a window with equal sums in one order, and what it judges with this machine's own
    order where that differs: the events as it says them and its counts, or None."""
    mine = cadence.judged(found, heads)
    own = cadence.peaks
    cadence.peaks = lower_first(cadence)
    try:
        evs, counts = cadence.judged(found, heads)
    finally:
        cadence.peaks = own
    same = cadence.said(mine[0]) == cadence.said(evs) and mine[1] == counts
    return evs, counts, None if same else {"events": cadence.said(mine[0]), "counts": mine[1]}


AS_RUN = {}  # where this machine's own order of equal sums gives the step another answer, by window


def tables():
    """Each table's rows, in the order they are compared, and how many sums and how many samples were named."""
    import h5py
    import hdf5plugin  # noqa: F401  (registers the bitshuffle filter)
    import numpy as np

    sys.path.insert(0, os.path.join(ROOT, "slice"))
    import cadence

    out = {}
    with h5py.File(os.path.join(ROOT, "checks", "noise.h5"), "r") as h:
        x = h["data"][:, 0, :].astype(np.float32)
    rows, _found, sums = scan_rows(cadence, x)
    out["noise"], samples = {"scan": rows}, x.size
    del x, _found
    for path in sorted(glob.glob(os.path.join(ROOT, "checks", "real", "*.h5"))):
        scans, heads, found = [], [], []
        with h5py.File(path, "r") as h:
            for i in range(6):
                d = h[f"scan{i}"]
                x = d[:].astype(np.float32)
                rows, f, n = scan_rows(cadence, x)
                scans.append(rows)
                found.append(f)
                sums, samples = sums + n, samples + x.size
                heads.append({k: (bool(d.attrs[k]) if k == "on" else float(d.attrs[k]))
                              for k in ("fch1", "foff", "tsamp", "tstart", "on")})
        evs, counts, mine = judged_in_one_order(cadence, found, heads)
        out[os.path.basename(path)] = {"scans": scans, "events": cadence.said(evs), "list": evs, "counts": counts}
        if mine:
            AS_RUN[os.path.basename(path)] = {"in_one_order": cadence.said(evs), "as_run": mine}
    return out, sums, samples


def digest():
    """The one name, each table's name and rows, the step whose values they are, and what they were computed on."""
    sys.path.insert(0, os.path.join(ROOT, "slice"))
    import run

    rows, sums, samples = tables()
    names = {table: of_json(rows[table]) for table in rows}
    return {"name": of_json(names), "step": run.step(), "sums": sums, "samples": samples, "tables": names,
            "as_run": dict(AS_RUN), "on": stack()}, rows


def first_difference(here, there, at=""):
    """Where two tables' rows first differ, as a path and the two values."""
    if isinstance(here, dict) and isinstance(there, dict):
        for k in list(there) + [k for k in here if k not in there]:
            if here.get(k) != there.get(k):
                return first_difference(here.get(k), there.get(k), f"{at}.{k}" if at else str(k))
    if isinstance(here, list) and isinstance(there, list) and len(here) == len(there):
        for i, (a, b) in enumerate(zip(here, there)):
            if a != b:
                return first_difference(a, b, f"{at}[{i}]")
    return at, here, there


def samples_of(rows):
    """The names of a table's samples, scan by scan, each with where it is in the rows."""
    if not isinstance(rows, dict):
        return []
    if "scan" in rows:
        return [("scan.samples", rows["scan"].get("samples"))]
    return [(f"scans[{i}].samples", scan.get("samples")) for i, scan in enumerate(rows.get("scans", []))]


def check(got, rows, known):
    """Nothing where every table is the known one; else the lines that say which is not, and on what. Where a
    table's samples differ, that is the difference named, since every sum made of them differs after it."""
    differ = [t for t in known["tables"] if got["tables"].get(t) != known["tables"][t]["name"]]
    differ += [t for t in got["tables"] if t not in known["tables"]]
    if not differ and got["name"] == known["name"]:
        return []
    table = differ[0]
    ran = ["this ran on " + said_of(got["on"]) + ".",
           "the known answers were written on " + said_of(known["written_on"]) + "."]
    if table not in rows or table not in known["tables"]:
        where = "is among the known answers and was not made here" if table not in rows else \
            "was made here and is not among the known answers"
        return [f"the table `{table}` {where}: this copy's checks/noise.h5 and checks/real are not the files the "
                "known answers are of."] + ran
    here_rows, known_rows = rows[table], known["tables"][table]["rows"]
    read_otherwise = [(at, a, b) for (at, a), (_, b) in zip(samples_of(here_rows), samples_of(known_rows)) if a != b]
    at, here, there = read_otherwise[0] if read_otherwise else first_difference(here_rows, known_rows)
    lines = [f"the table `{table}` is not the known one (tables that differ: {len(differ)} of "
             f"{len(known['tables'])}).",
             f"its first value that differs is `{at}`:", f"  here   {json.dumps(here)}",
             f"  known  {json.dumps(there)}"] + ran
    if read_otherwise:
        lines.append("the samples themselves differ: this machine read other bytes from the file than the known ones, "
                     "so look to the file and to h5py and hdf5plugin before the arithmetic.")
    else:
        lines.append("the samples read are the same and what was computed from them is not: this machine's numpy, "
                     "scipy or processor computes otherwise than the machines the known answers were written on.")
    if got["step"] != known["step"]:
        lines.append(f"the code is another step than the known answers are of: {got['step']} here, {known['step']} "
                     "there. Where the code was changed on purpose, `python3 known/digest.py --write` on a machine "
                     "that agreed before writes the answers of the new step.")
    return lines


def main(argv):
    import numpy

    if argv not in ([], ["--check"], ["--write"]):
        print(__doc__, file=sys.stderr)
        return 2
    refused = old_numpy(numpy.__version__)
    if refused:
        print("known/digest.py: " + refused, file=sys.stderr)
        return 2
    if argv == ["--check"] and not os.path.exists(KNOWN):
        print("known/digest.py: there is no known/digests.json in this copy to compare with", file=sys.stderr)
        return 2
    got, rows = digest()
    if argv == ["--write"]:
        known = {"what": "The known answers of the slice step over checks/noise.h5 and the eleven windows of "
                         "checks/real, as known/digest.py names them. Written by `python3 known/digest.py --write`.",
                 "name": got["name"], "step": got["step"], "sums": got["sums"], "samples": got["samples"],
                 "written_on": got["on"],
                 "tables": {t: {"name": got["tables"][t], "rows": rows[t]} for t in rows}}
        with open(KNOWN, "w", encoding="utf-8") as f:
            json.dump(known, f, indent=1)
            f.write("\n")
    elif argv == ["--check"]:
        with open(KNOWN, encoding="utf-8") as f:
            lines = check(got, rows, json.load(f))
        if lines:
            print("known/digest.py: " + "\n".join(lines), file=sys.stderr)
        print(json.dumps({**got, "same": not lines}))
        return 1 if lines else 0
    print(json.dumps(got))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
