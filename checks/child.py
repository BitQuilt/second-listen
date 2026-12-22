"""Runs a search for the check, in a process of its own that can read nothing.

    python3 checks/child.py search <file of the search>     heights of one recording after another
    python3 checks/child.py step <folder of the step>       events of one slice after another

What it is given comes in on its input and what it finds goes out on its output, each a line of JSON and then arrays of
32-bit floats. The planted lines are never told to it.

Within one process no stretch of noise is given twice, so a search that remembers what it was given learns nothing: the
check starts a process afresh for each round of the noise.

The recordings a check plants its lines in are made from files in the repository, and a program that could read those
files could take the noise away and be left with the lines. So once numpy, scipy and the search's own file are
read, this process may open no file but a module of Python's own or of numpy's or scipy's, start no program, reach no
network and call no C library by name. It is a fence and not a wall: Python code set on getting past it may, which is
one reason a patch is read by the owner before its search is pinned.
"""
import json
import os
import sys
import types

import numpy as np
import scipy.fft  # noqa: F401
import scipy.ndimage  # noqa: F401
import scipy.signal  # noqa: F401
import scipy.special  # noqa: F401
import scipy.stats  # noqa: F401

DENIED = ("subprocess.", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "socket.", "ctypes.",
          "shutil.", "os.remove", "os.rename", "os.chmod", "os.link", "os.symlink",
          "os.truncate", "mmap.", "sys.addaudithook", "sys._current_frames", "gc.")
# Modules whose own C code opens files, which the audit events above do not show.
BARRED = ("h5py", "scipy.io", "sqlite3", "_sqlite3", "dbm", "_dbm", "_gdbm", "_posixsubprocess")
MODULES = (".py", ".pyc", ".so", ".pyd", ".dylib")


def fence(folder=None):
    """From here on: no file opened but a module's under Python's, numpy's or scipy's own folders, or under `folder`."""
    allowed = {os.path.realpath(p) for p in (sys.prefix, sys.base_prefix, os.path.dirname(os.__file__),
                                             os.path.dirname(os.path.dirname(np.__file__)),
                                             os.path.dirname(os.path.dirname(scipy.__file__)))}
    if folder:
        allowed.add(os.path.realpath(folder))
    # Kept as this function's own, so nothing the search changes in a module changes what is asked.
    real, begins, ends = os.path.realpath, tuple(p + os.sep for p in allowed), MODULES
    denied = DENIED

    def watch(event, args):
        if event == "open":
            path = args[0]
            if isinstance(path, int):
                return
            path = path.decode("utf-8", "replace") if isinstance(path, bytes) else str(path)
            if not (real(path).startswith(begins) and path.endswith(ends)):
                raise PermissionError(f"a search opens no file: {os.path.basename(path)}")
        elif event == "import":
            if args[0].startswith(BARRED):
                raise PermissionError(f"a search does not import {args[0]}")
        elif event.startswith(denied):
            raise PermissionError(f"a search does not do this: {event}")

    sys.addaudithook(watch)


def stand_ins():
    """The searches name h5py and hdf5plugin at their head, for the command line, which is not used here."""
    for name in ("h5py", "hdf5plugin"):
        sys.modules[name] = types.ModuleType(name)


def told(stream):
    """What comes in: a line of JSON and the arrays it gives the shapes of, or None at the end."""
    line = stream.readline()
    if not line.strip():
        return None, []
    head = json.loads(line)
    arrays = []
    for shape in head["shapes"]:
        size = int(np.prod(shape)) * 4
        arrays.append(np.frombuffer(stream.read(size), dtype="<f4").reshape(shape).copy())
    return head, arrays


def tell(stream, head, arrays=()):
    stream.write(json.dumps({**head, "shapes": [list(a.shape) for a in arrays]}).encode() + b"\n")
    for a in arrays:
        stream.write(np.ascontiguousarray(a, dtype="<f4").tobytes())
    stream.flush()


def heights(search, x):
    """A search's best sum at every channel, asked for as the slice step asks for it (slice/cadence.py, searched)."""
    n = x.shape[1]
    best = search.search(search.whiten(x))
    if isinstance(best, tuple):
        best, drift = best
        if np.shape(drift) != (n,):
            raise ValueError("the drifts are not one for each channel")
    pool = int(getattr(search, "POOL", 1))
    best = np.repeat(np.asarray(best), pool)[:n]
    if best.ndim != 1 or len(best) <= n - max(pool, 1):
        raise ValueError(f"the heights are not one for each {'bin of POOL channels' if pool > 1 else 'channel'}")
    best = np.concatenate([best, np.full(n - len(best), -np.inf)])
    return np.where(np.isnan(best), -np.inf, best).astype(np.float32)


def main(argv):
    asked = sys.stdin.buffer
    said = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)  # what a search prints goes with its errors
    stand_ins()
    what, place = argv
    if what == "search":
        with open(place) as f:
            code = compile(f.read(), "search.py", "exec")
        fence()
        search = types.ModuleType("search")
        exec(code, search.__dict__)
        int(search.WINDOW)  # the slice step asks for it too
        tell(said, {"threshold": float(search.THRESHOLD), "apart": int(search.KEEP_APART)})
        while True:
            head, arrays = told(asked)
            if head is None:
                return 0
            tell(said, {}, [heights(search, arrays[0])])
    sys.path.insert(0, place)
    fence(place)
    import cadence

    tell(said, {})
    while True:
        head, arrays = told(asked)
        if head is None:
            return 0
        events, counts = cadence.events(arrays, head["heads"])
        tell(said, {"events": [e["frequency_mhz"] for e in events], "hits": int(counts["hits"])})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
