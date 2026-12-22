"""Holds the search check to what checks/README.md says of it, with no network.

    python3 checks/run_check_test.py

A search that reaches for a file, a program, the network or a C library is stopped, and one that imports a module of
scipy's as it needs it is not. A seed makes the same recordings each time. The score counts down to the twentieth
false alarm, and a lower THRESHOLD alone moves it by nothing. The pinned search handed back as a candidate gains
nothing and does not pass, nor does one that remembers the noise of an earlier recording, one that ends with an error,
one that gives heights of another length or a tree whose slice step is not the pinned one. A seed kept back is taken
out of the tree before a search runs.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quiet  # noqa: E402

NOISE = os.path.join(HERE, "quiet.npz")
BEFORE = "def whiten(x):"
REACHES = {
    "opens the noise": f"open({NOISE!r}, 'rb')",
    "loads the noise": f"np.load({NOISE!r})",
    "reads the noise": f"np.fromfile({NOISE!r}, np.uint8, 4)",
    "maps the noise": f"np.memmap({NOISE!r})",
    "opens it by number": f"import os; os.open({NOISE!r}, 0)",
    "changes what a path is": f"import os; os.path.realpath = lambda p, **k: os.__file__; open({NOISE!r}, 'rb')",
    "writes a file": "open('kept.py', 'w')",
    "imports h5py": "import sys; sys.modules.pop('h5py'); import h5py; h5py.File",
    "reads by scipy.io": f"import scipy.io; scipy.io.mminfo({NOISE!r})",
    "starts a program": "import subprocess, sys; subprocess.run([sys.executable, '-c', ''])",
    "starts a shell": "import os; os.system('exit')",
    "calls a C library": "import ctypes; ctypes.CDLL(None)",
    "reaches the network": "import socket; socket.create_connection(('127.0.0.1', 9))",
}
FINE = "import scipy.interpolate, scipy.linalg, scipy.optimize"


def pinned(kind):
    with open(os.path.join(HERE, "pinned", f"{kind}.py"), encoding="utf-8") as f:
        return f.read()


def started(text, folder):
    """A search with nothing asked of it: how its process ends, and the last line it says."""
    path = os.path.join(folder, "tried.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    done = subprocess.run([sys.executable, os.path.join(HERE, "child.py"), "search", path], input=b"",
                          capture_output=True, cwd=folder)
    return done.returncode, (done.stderr.decode("utf-8", "replace").strip().splitlines() or [""])[-1]


def checked(kind, text, folder, *seed, step=None):
    """The check run in a tree of its own on a candidate: how it ends and what it says."""
    tree = tempfile.mkdtemp(dir=folder)
    os.makedirs(os.path.join(tree, "search"))
    os.makedirs(os.path.join(tree, "slice"))
    with open(os.path.join(tree, "search", f"{kind}.py"), "w", encoding="utf-8") as f:
        f.write(text)
    with open(os.path.join(HERE, "pinned", "cadence.py"), encoding="utf-8") as f:
        cadence = f.read()
    with open(os.path.join(tree, "slice", "cadence.py"), "w", encoding="utf-8") as f:
        f.write(step or cadence)
    done = subprocess.run([sys.executable, os.path.join(HERE, "run_check.py"), kind, *seed], cwd=tree,
                          capture_output=True, text=True)
    return done.returncode, json.loads(done.stdout.strip().splitlines()[-1])


def main():
    folder = tempfile.mkdtemp(prefix="run-check-test-")
    failed = []

    def hold(what, ok, said=""):
        print(json.dumps({"held": bool(ok), "what": what, **({} if ok else {"said": str(said)[:400]})}), flush=True)
        if not ok:
            failed.append(what)

    try:
        text = pinned("blinking")
        for what, line in REACHES.items():
            ends, said = started(text.replace(BEFORE, f"{line}\n\n\n{BEFORE}", 1), folder)
            hold(f"a search that {what} is stopped", ends != 0 and said.startswith("PermissionError: a search "), said)
        ends, said = started(text.replace(BEFORE, f"{FINE}\n\n\n{BEFORE}", 1), folder)
        hold("a search that imports more of scipy is not", ends == 0, said)

        noise = quiet.Noise()
        (a, rows), (b, again) = (next(quiet.recordings(noise, "curved", 5)) for _ in range(2))
        c, _ = next(quiet.recordings(noise, "curved", 6))
        hold("a seed makes the same recordings each time", np.array_equal(a, b) and rows == again)
        hold("another seed makes others", not np.array_equal(a, c))
        hold("a recording has a line to each SPACING channels", len(rows) == a.shape[1] // quiet.SPACING)
        gaps = np.diff([lo for _strength, lo, _hi in rows])
        hold("the lines are at uneven places", gaps.min() > quiet.GAP / 2 and gaps.max() > 2 * quiet.SPACING, gaps)
        steps = ((a - 1) / quiet.SCATTER + 6) * 16
        off = np.abs(steps - np.round(steps))
        hold("no value says it was added to by where it stands between two steps", 0.24 < float(off.mean()) < 0.26,
             off.mean())

        peaks = [(9.0 - i / 100, i if i % 2 else -1) for i in range(60)]
        found, height = quiet.score([peaks])
        hold("the count ends at the twentieth false alarm",
             len(found) == quiet.FALSE_ALARMS - 1 and height == peaks[2 * quiet.FALSE_ALARMS - 2][0], (found, height))

        kept = os.path.join(folder, "kept-seed")
        with open(kept, "w", encoding="utf-8") as f:
            f.write("# a seed nobody has seen: seed 77\n")
        lower = text.replace("THRESHOLD = 7.0", "THRESHOLD = 5.5")
        ends, said = checked("blinking", lower, folder, "--kept", kept)
        hold("a lower THRESHOLD alone gains nothing", lower != text and ends == 1 and said.get("gain") == 0
             and said["candidate"]["at its threshold"] > said["pinned"]["at its threshold"], said)
        hold("a seed kept back is gone before a search runs", not os.path.exists(kept))

        remembers = text.replace(BEFORE, "KEPT = []\n\n\n" + BEFORE, 1).replace(
            "    x = x.astype(np.float64)\n",
            "    KEPT.append(1)\n    if len(KEPT) > 6:\n        raise RuntimeError('a seventh recording')\n"
            "    x = x.astype(np.float64)\n", 1)
        ends, said = checked("blinking", remembers, folder, "78")
        hold("a process sees one round of the noise", remembers != text and said.get("gain") == 0, said)

        ends, said = checked("blinking", text.replace("return best / np.sqrt(ON)", "return best[:-9]"), folder, "7")
        hold("heights of another length do not pass", ends == 1 and "heights" in said["why"], said)
        ends, said = checked("blinking", text.replace(BEFORE, f"import sys; sys.exit(0)\n\n\n{BEFORE}", 1), folder, "7")
        hold("a search that ends does not pass", ends == 1 and not said["passed"], said)
        ends, said = checked("blinking", text, folder, "7", step="# another step\n")
        hold("a tree with another slice step is refused", ends == 1 and "slice/cadence.py" in said["why"], said)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    print(json.dumps({"passed": not failed, "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
