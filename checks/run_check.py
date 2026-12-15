"""The check of one search piece: the candidate, search/<kind>.py in the tree as patched, against the pinned search
kept in checks/pinned/<kind>.py, on the same recordings.

    python3 checks/run_check.py <steady|curved|blinking> <seed>
    python3 checks/run_check.py <steady|curved|blinking> --kept <file that says "seed <number>">

It first holds checks/noise.h5 to the hash checks/MANIFEST.json gives it, and runs on no other bytes. It plants the
kind's eighteen faint signals from the seed and eighteen more from the seed after it, makes a recording with nothing
in it from the seed after that, and runs both programs on all three. It passes where the candidate finds more of the
thirty-six planted signals than the pinned search, with no more false hits than the pinned search or one, whichever
is more, and at most one hit on the empty recording. The steady search is also the one the slice step calls, so a
steady candidate keeps what it calls: whiten, search, THRESHOLD and KEEP_APART, with search(whiten(x)) giving two
arrays as long as the recording has channels.

Planted signals are not the sky. So the check also runs the slice step itself over the windows of real recordings in
checks/real/, cut from Breakthrough Listen's archive where the interference is thickest and around the events the
slice step has found (tools/windows.py), once with the candidate in its kind's place and once with the pinned
searches, and passes only where the candidate's slice step reports no more events there than the pinned one's: a
search that finds more planted signals by letting interference through as events is held back. The slice step it runs is the copy in checks/pinned/cadence.py, and a tree whose own
slice/cadence.py is not that copy is refused, since a search patch changes its search alone. Each window is held to
the hash checks/real/MANIFEST.json gives it.

A seed kept back is read from its file, and the file is taken out of the tree before either program runs. Everything
under checks/ comes from the clean repository when a runner runs the check, so a patch cannot change the bar it is
held to.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plant  # noqa: E402
import score  # noqa: E402

KINDS = ("steady", "curved", "blinking")
SECONDS = 150
REAL = os.path.join(HERE, "real")

# The slice step over the windows of real recordings, with the searches in the folder named first, as one line of JSON.
SLICE_STEP = """
import json, sys
sys.path.insert(0, sys.argv[1])
import h5py, hdf5plugin, numpy as np
import cadence
out = {"events": 0, "hits": 0, "windows": 0}
for path in sys.argv[2:]:
    with h5py.File(path, "r") as h:
        names = sorted(k for k in h.keys() if k.startswith("scan"))
        scans = [h[k][...].astype(np.float32) for k in names]
        heads = [{k: (bool(v) if k == "on" else float(v)) for k, v in h[n].attrs.items()} for n in names]
    evs, counts = cadence.events(scans, heads)
    out["events"] += len(evs)
    out["hits"] += counts["hits"]
    out["windows"] += 1
print(json.dumps(out))
"""

# The steady search's place in the slice step, tried on the planted recording's first 131,072 channels.
INTERFACE = """
import importlib.util, json, sys
import h5py, hdf5plugin, numpy as np
spec = importlib.util.spec_from_file_location("candidate", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
with h5py.File(sys.argv[2], "r") as h:
    x = h["data"][:, 0, :131072].astype(np.float32)
best, drift = m.search(m.whiten(x))
ok = (np.shape(best) == (x.shape[1],) and np.shape(drift) == (x.shape[1],)
      and isinstance(float(m.THRESHOLD), float) and int(m.KEEP_APART) == m.KEEP_APART)
print(json.dumps({"ok": bool(ok)}))
"""


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def run(program, recording, hits):
    """A program on one recording: its hits, or None and why where it failed or ran out of time."""
    env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "/tmp")}
    try:
        done = subprocess.run([sys.executable, program, recording, hits], timeout=SECONDS, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.TimeoutExpired:
        return None, f"ran past {SECONDS} seconds"
    if done.returncode != 0 or not os.path.exists(hits):
        return None, (done.stderr or b"").decode("utf-8", "replace")[-400:] or f"exit {done.returncode}, no hits file"
    return score.read_hits(hits), ""


def keeps_interface(program, recording):
    """Whether a steady candidate keeps what the slice step calls, and why not."""
    try:
        done = subprocess.run([sys.executable, "-c", INTERFACE, program, recording], timeout=SECONDS,
                              capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return False, f"search(whiten(x)) ran past {SECONDS} seconds"
    try:
        return bool(json.loads(done.stdout.strip().splitlines()[-1])["ok"]), ""
    except (ValueError, IndexError, KeyError):
        return False, (done.stderr or "")[-400:] or "search(whiten(x)) gave nothing to read"


def real_windows():
    """The windows of real recordings, each held to its hash: their paths, or None and why one does not match."""
    path = os.path.join(REAL, "MANIFEST.json")
    if not os.path.exists(path):
        return [], ""
    out = []
    for w in json.load(open(path))["windows"]:
        f = os.path.join(REAL, w["file"])
        if not os.path.exists(f) or "sha256:" + sha256_of(f) != w["sha256"]:
            return None, f"checks/real/{w['file']} is not the bytes checks/real/MANIFEST.json names"
        out.append(f)
    return out, ""


def real_events(kind, candidate, windows, tmp, tag):
    """The slice step over the windows, with the candidate in its kind's place, or with the pinned searches where it is
    None: its events and hits there, or None and why it could not run."""
    d = os.path.join(tmp, f"step-{tag}")
    os.makedirs(d)
    shutil.copyfile(os.path.join(HERE, "pinned", "cadence.py"), os.path.join(d, "cadence.py"))
    for k in KINDS:
        shutil.copyfile(candidate if candidate and k == kind else os.path.join(HERE, "pinned", f"{k}.py"),
                        os.path.join(d, f"{k}.py"))
    try:
        done = subprocess.run([sys.executable, "-c", SLICE_STEP, d, *windows], timeout=SECONDS * 4,
                              capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return None, f"the slice step ran past {SECONDS * 4} seconds on the windows of real recordings"
    try:
        return json.loads(done.stdout.strip().splitlines()[-1]), ""
    except (ValueError, IndexError):
        return None, (done.stderr or "")[-400:] or "the slice step gave nothing to read"


def tally(program, recordings, tmp, tag):
    """One program over the planted recordings and the empty one: found, false hits, hits on the empty, or a failure."""
    found = false_hits = empty = 0
    for i, (path, rows) in enumerate(recordings):
        hits, why = run(program, path, os.path.join(tmp, f"hits-{tag}-{i}.csv"))
        if hits is None:
            return None, why
        if rows is None:
            empty = len(hits)
            continue
        result = score.score(rows, hits)
        found += result["found"]
        false_hits += result["false hits"]
    return {"found": found, "false hits": false_hits, "hits on the empty recording": empty}, ""


def main():
    kind = sys.argv[1]
    if kind not in KINDS:
        print(json.dumps({"passed": False, "why": f"no such kind: {kind}"}))
        return 2
    if sys.argv[2] == "--kept":
        kept = sys.argv[3]
        seed = int(open(kept).read().split("seed", 1)[1].split()[0])
        os.remove(kept)
    else:
        seed = int(sys.argv[2])
    manifest = json.load(open(os.path.join(HERE, "MANIFEST.json")))
    noise = os.path.join(HERE, "noise.h5")
    if "sha256:" + sha256_of(noise) != manifest["noise"]["sha256"]:
        print(json.dumps({"passed": False, "why": "checks/noise.h5 is not the bytes the manifest names"}))
        return 2
    candidate = os.path.join("search", f"{kind}.py")
    pinned = os.path.join(HERE, "pinned", f"{kind}.py")
    if not os.path.exists(candidate):
        print(json.dumps({"passed": False, "why": f"no {candidate}"}))
        return 1
    step = os.path.join("slice", "cadence.py")
    if os.path.exists(step) and sha256_of(step) != sha256_of(os.path.join(HERE, "pinned", "cadence.py")):
        print(json.dumps({"passed": False, "why": f"a search patch changes search/{kind}.py alone, and this tree's "
                                                  "slice/cadence.py is not the slice step the check runs"}))
        return 1
    windows, why = real_windows()
    if windows is None:
        print(json.dumps({"passed": False, "why": why}))
        return 2
    tmp = tempfile.mkdtemp(prefix=".check-", dir=".")
    try:
        recordings = []
        for i, s in enumerate((seed, seed + 1)):
            x, rows, attrs, root = plant.make(noise, kind, s)
            path = os.path.join(tmp, f"recording-{i}.h5")
            plant.save(path, x, attrs, root)
            recordings.append((path, rows))
        x, _none, attrs, root = plant.make(noise, "empty", seed + 2)
        path = os.path.join(tmp, "empty.h5")
        plant.save(path, x, attrs, root)
        recordings.append((path, None))
        if kind == "steady":
            ok, why = keeps_interface(candidate, recordings[0][0])
            if not ok:
                print(json.dumps({"passed": False, "why": f"search/steady.py does not keep what the slice step calls"
                                  f"{': ' + why if why else ''}"}))
                return 1
        theirs, why = tally(pinned, recordings, tmp, "pinned")
        if theirs is None:
            print(json.dumps({"passed": False, "why": f"the pinned search failed: {why}"}))
            return 2
        ours, why = tally(candidate, recordings, tmp, "candidate")
        if ours is None:
            print(json.dumps({"passed": False, "why": why}))
            return 1
        passed = (ours["found"] > theirs["found"]
                  and ours["false hits"] <= max(1, theirs["false hits"])
                  and ours["hits on the empty recording"] <= 1)
        real = None
        if windows:
            mine, why = real_events(kind, candidate, windows, tmp, "candidate")
            if mine is None:
                print(json.dumps({"passed": False, "why": f"the slice step could not run search/{kind}.py on the "
                                                          f"windows of real recordings: {why}"}))
                return 1
            base, why = real_events(kind, None, windows, tmp, "pinned")
            if base is None:
                print(json.dumps({"passed": False, "why": f"the slice step failed with the pinned searches: {why}"}))
                return 2
            real = {"windows": len(windows), "candidate": mine, "pinned": base}
            passed = passed and mine["events"] <= base["events"]
        print(json.dumps({"passed": passed, "planted": 36, "candidate": ours, "pinned": theirs, "real": real}))
        return 0 if passed else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
