"""The check of one search piece: the candidate, search/<kind>.py in the tree as patched, against the pinned search
kept in checks/pinned/<kind>.py, on the same recordings.

    python3 checks/run_check.py <steady|curved|blinking> <seed>
    python3 checks/run_check.py <steady|curved|blinking> --kept <file that says "seed <number>">

It prints one line of JSON and ends with 0 where the candidate passes. It passes where all of these hold:

1. The candidate finds MARGIN more of the 1,536 planted lines than the pinned search, each counted down to its own
   twentieth false alarm (checks/quiet.py). A twentieth of the lines is several times what a change that improves
   nothing gains by luck (checks/README.md has the measurements).
2. At its own THRESHOLD, which the slice step uses, it raises no more false alarms on those recordings than the pinned
   search or FALSE_AT_THRESHOLD, whichever is more.
3. The slice step run with it keeps as many of 128 lines planted across a real quiet cadence as with the pinned search,
   less SLACK, and reports no more events where nothing was planted than with the pinned search.
4. Over the eleven windows of real recordings where the interference is thickest, the slice step with it reports no more
   events than with the pinned search. Planted lines are not the sky, and a search that finds more of them by letting
   interference through is held back here.

The slice step is the copy in checks/pinned/cadence.py, and a tree whose own slice/cadence.py is not that copy is
refused, since a search patch changes its search alone. The noise and the windows are held to the hashes in
checks/MANIFEST.json. The two searches run side by side, each in a process that can open no file (checks/child.py), and
a candidate has SECONDS in all for the recordings and STEP_SECONDS for the slice step.

A seed kept back is read from its file, and the file is taken out of the tree before either search runs. Everything
under checks/ comes from the clean repository when a runner runs the check, so a patch cannot change the bar it is held
to.
"""
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quiet  # noqa: E402
from child import tell, told  # noqa: E402

KINDS = ("steady", "curved", "blinking")
MARGIN = 77  # of 1,536 lines: a twentieth
FALSE_AT_THRESHOLD = 3
SLACK = 6  # of 128 lines
SECONDS = 270
STEP_SECONDS = 240
WITHIN_MHZ = {"steady": 6e-5, "curved": 4e-4, "blinking": 6e-5}  # how near its line an event of the slice step is


class Failed(Exception):
    """Why a search gave nothing to score."""


class Child:
    """A search, or the slice step with it, in a process of its own (checks/child.py), with so many seconds in all."""

    def __init__(self, what, place, seconds):
        env = {k: os.environ[k] for k in ("PATH", "PYTHONPATH", "SYSTEMROOT") if k in os.environ}
        env.update({k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "PYTHONDONTWRITEBYTECODE")})
        self.errors = tempfile.TemporaryFile()
        self.process = subprocess.Popen([sys.executable, os.path.join(HERE, "child.py"), what, place], env=env,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors)
        self.seconds, self.late = seconds, False
        self.timer = threading.Timer(seconds, self.stop)
        self.timer.daemon = True
        self.timer.start()
        self.started = time.monotonic()
        self.first = self.answer()

    def stop(self):
        self.late = True
        self.process.kill()

    def answer(self):
        try:
            head, arrays = told(self.process.stdout)
        except ValueError:
            head = None
        if head is None:
            self.process.wait()
            if self.late:
                raise Failed("ran past its time")
            self.errors.seek(0, os.SEEK_END)
            self.errors.seek(max(0, self.errors.tell() - 400))
            raise Failed(self.errors.read().decode("utf-8", "replace").strip() or "gave nothing to read")
        return head, arrays

    def ask(self, head, arrays):
        try:
            tell(self.process.stdin, head, arrays)
        except OSError:
            pass  # it has ended, and its answer says why
        return self.answer()

    def end(self):
        self.timer.cancel()
        self.process.kill()
        self.process.wait()
        return round(time.monotonic() - self.started, 1)


def side_by_side(*jobs):
    """Each job run in a thread of its own: what each gave, or the reason it failed."""
    out = [None] * len(jobs)

    def do(i):
        try:
            out[i] = jobs[i]()
        except Failed as why:
            out[i] = why

    threads = [threading.Thread(target=do, args=(i,)) for i in range(len(jobs))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out


def scored(program, made):
    """A search over the recordings as they are made: the lines it found, and what it did at its own THRESHOLD. Each
    round of the noise has a process of its own, so that nothing remembered from one helps in the next."""
    child, lists, seconds = None, [], 0.0
    try:
        for x, rows in iter(made.get, None):
            if len(lists) % quiet.A_ROUND == 0:
                seconds += child.end() if child else 0
                child = Child("search", program, SECONDS - seconds)
                apart, threshold = child.first[0]["apart"], child.first[0]["threshold"]
                if not 1 <= apart <= 1000:
                    raise Failed("KEEP_APART is not between 1 and 1000 channels")
            _head, arrays = child.ask({}, [x])
            if len(arrays) != 1 or arrays[0].shape != (x.shape[1],):
                raise Failed("the heights are not one for each channel")
            lists.append(quiet.peaks(arrays[0], rows, apart))
    except Failed:
        # Whoever makes the recordings waits for room, so what is left of them is taken and let go.
        threading.Thread(target=lambda: [None for _ in iter(made.get, None)], daemon=True).start()
        raise
    finally:
        seconds += child.end() if child else 0
    found, height = quiet.score(lists)
    return {"found": found, "says": {
        "found": len(found), "down to": round(height, 2), "seconds": round(seconds, 1),
        "at its threshold": len({(r, q) for r, ps in enumerate(lists) for h, q in ps if q >= 0 and h > threshold}),
        "false alarms at its threshold": sum(1 for ps in lists for h, q in ps if q < 0 and h > threshold)}}


def step_folder(kind, program, tmp, tag):
    """The slice step with a search in its kind's place, in a folder of its own."""
    d = os.path.join(tmp, tag)
    os.makedirs(d)
    shutil.copyfile(os.path.join(HERE, "pinned", "cadence.py"), os.path.join(d, "cadence.py"))
    for k in KINDS:
        shutil.copyfile(program if k == kind else os.path.join(HERE, "pinned", f"{k}.py"), os.path.join(d, f"{k}.py"))
    return d


def stepped(kind, folder, planted, windows):
    """The slice step over the quiet cadence with lines planted in it, and over the windows of real recordings."""
    child = None
    try:
        child = Child("step", folder, STEP_SECONDS)
        scans, heads, at = planted
        head, _ = child.ask({"heads": heads}, scans)
        near = [[abs(e - f) <= WITHIN_MHZ[kind] for f in at] for e in head["events"]]
        real = [child.ask({"heads": hs}, xs)[0] for xs, hs in windows]
    finally:
        seconds = child.end() if child else 0
    return {"kept": sum(map(any, zip(*near))), "events on no line": sum(not any(row) for row in near),
            "events in interference": sum(len(r["events"]) for r in real),
            "hits in interference": sum(r["hits"] for r in real), "seconds": seconds}


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def refused(kind, candidate):
    """Why the check does not run at all, and how it ends then, or None."""
    manifest = json.load(open(os.path.join(HERE, "MANIFEST.json")))
    for name in ("quiet", "windows"):
        if "sha256:" + sha256_of(os.path.join(HERE, f"{name}.npz")) != manifest[name]["sha256"]:
            return f"checks/{name}.npz is not the bytes the manifest names", 2
    if not os.path.exists(candidate):
        return f"no search/{kind}.py", 1
    step = os.path.join("slice", "cadence.py")
    if os.path.exists(step) and sha256_of(step) != sha256_of(os.path.join(HERE, "pinned", "cadence.py")):
        return (f"a search patch changes search/{kind}.py alone, and this tree's slice/cadence.py is not the slice step "
                "the check runs"), 1
    return None


def check(kind, seed, candidate, tmp):
    """The verdict, as what is printed, and how the check ends."""
    pinned = os.path.join(HERE, "pinned", f"{kind}.py")
    noise = quiet.Noise()
    waiting = [queue.Queue(maxsize=2), queue.Queue(maxsize=2)]

    def make():
        for recording in quiet.recordings(noise, kind, seed):
            for q in waiting:
                q.put(recording)
        for q in waiting:
            q.put(None)

    threading.Thread(target=make, daemon=True).start()
    ours, theirs = side_by_side(lambda: scored(candidate, waiting[0]), lambda: scored(pinned, waiting[1]))
    if isinstance(theirs, Failed):
        return {"passed": False, "why": f"the pinned search failed: {theirs}"}, 2
    if isinstance(ours, Failed):
        return {"passed": False, "why": f"search/{kind}.py: {ours}"}, 1
    gain = len(ours["found"]) - len(theirs["found"])
    said = {"passed": False, "planted": len(quiet.STRENGTHS[kind]) * 192, "gain": gain, "needed": MARGIN,
            "found by it alone": len(ours["found"] - theirs["found"]),
            "found by the pinned search alone": len(theirs["found"] - ours["found"]),
            "candidate": ours["says"], "pinned": theirs["says"]}
    if gain < MARGIN:
        return {**said, "why": f"{gain} more lines than the pinned search, and {MARGIN} are needed"}, 1
    fa = "false alarms at its threshold"
    if ours["says"][fa] > max(FALSE_AT_THRESHOLD, theirs["says"][fa]):
        return {**said, "why": f"{ours['says'][fa]} false alarms at its own THRESHOLD"}, 1
    planted, windows = quiet.cadence(noise, kind, seed + 1), list(quiet.windows())
    mine, base = side_by_side(
        lambda: stepped(kind, step_folder(kind, candidate, tmp, "candidate"), planted, windows),
        lambda: stepped(kind, step_folder(kind, pinned, tmp, "pinned"), planted, windows))
    if isinstance(base, Failed):
        return {**said, "why": f"the slice step failed with the pinned searches: {base}"}, 2
    if isinstance(mine, Failed):
        return {**said, "why": f"the slice step with search/{kind}.py: {mine}"}, 1
    said["slice step"] = {"candidate": mine, "pinned": base}
    if mine["kept"] < base["kept"] - SLACK:
        return {**said, "why": f"the slice step keeps {mine['kept']} planted lines with it and {base['kept']} without"}, 1
    for what in ("events on no line", "events in interference"):
        if mine[what] > base[what]:
            return {**said, "why": f"the slice step reports {mine[what]} {what} with it and {base[what]} without"}, 1
    return {**said, "passed": True}, 0


def main(argv):
    kind = argv[0]
    if kind not in KINDS:
        print(json.dumps({"passed": False, "why": f"no such kind: {kind}"}))
        return 2
    if argv[1] == "--kept":
        seed = int(re.search(r"\bseed (\d+)", open(argv[2]).read()).group(1))
        os.remove(argv[2])
    else:
        seed = int(argv[1])
    candidate = os.path.join("search", f"{kind}.py")
    said = refused(kind, candidate)
    if said:
        print(json.dumps({"passed": False, "why": said[0]}))
        return said[1]
    tmp = tempfile.mkdtemp(prefix="check-")
    try:
        said, ends = check(kind, seed, candidate, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(said))
    return ends


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
