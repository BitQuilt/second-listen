"""Holds the loop, slice/work.py, to what it does for a problem of the live step and for one of the new reading.

    python3 slice/work_test.py [--port N] [--against <another work.py>]

The loop is run in this process against a fake quilt and a fake tracker, both on this machine, and reads nothing
from any archive. The fake quilt is a small script written to a folder of its own that plays the executable's part
as the loop calls it: next --json, return --seal, reveal, decline and me. It hands the pieces the test queued, and
writes each call to a log, and at a return whether each blob the answer names is at the tracker at that moment; a
return to a piece the test names is refused, as the door refuses one whose readings are in. The fake tracker serves
a problem's body (GET /p/<hash>), its state, and blobs (PUT and GET /b/<hash>) as BitQuilt's tracker does: 202 where
the bytes hash to the name and are at most 1,048,576, else 400 or 413; it writes each request, a GET too, to the
same log. It can be told to answer its next puts with other codes, to take a put and keep nothing, and to redirect
a path. The slice step's answer and reading.py's, with its self test, are stand-ins that read nothing, since what is
held here is the loop. Quilt's home is a folder of the test's own, and the loop waits no time: each wait is counted.

The cases:
    today      a problem whose schema names a step and no reduction, run four ways: the loop on two slices, the
               partner's loop on a slice one other key has sealed, a slice step that fails three times, and a return
               the door refuses. The loop asks the slice step, puts no blob, calls nothing of the new reading, keeps
               nothing under the home, and seals the step's answer on the piece handed, by the same calls as ever
    new        a problem whose schema names a reduction: the self test is run once, before the first slice is read,
               the three blobs, the product, the source and the fast product, are put and read back before the
               return, in that order, they are at the tracker when Quilt is called, the return carries their names,
               and nothing stays kept under the home
    refused    a product the tracker refuses, being over its size: the slice is handed back and nothing is returned
    misnamed   a product whose bytes are not the ones the answer names: handed back, and no blob put
    another    a problem that takes another reduction than this copy's: handed back unread, and the loop stops; and
               the same for one that takes another fast reduction
    partner    the partner's loop on a slice of the new reading that one other key has read: the same, with no claim
    restart    a tracker that answers a put with 502 and then 429 before it takes it: the put is made again after
               half a minute each time, the answer is sealed, and nothing is handed back
    kept       a tracker that answers every put with 503: the put is made 21 times with half a minute between, the
               slice is handed back, and its answer and blobs stay under the home; a second run handed the slice
               again puts the kept blobs and seals the kept answer, and reading.py is asked for no slice
    untested   a machine whose self test fails: one slice is handed back unread, the loop stops with the self test's
               sentence, the self test ran once, and a partner stops the same way with nothing read
    several    two trackers: a blob the first refuses and the second keeps is put, and the first is not asked again;
               where both take it and neither gives it back, the loop says that, and with no tracker says that
    bounds     a blob or an envelope a tracker redirects is not followed, a blob over the bound is not taken though
               its bytes hash to its name, one at the bound is, and a state over its bound is refused

--against names another copy of work.py, an older one, and the four runs of the `today` case are made with both: the
two are to end with the same code, make the same calls to Quilt and the same requests to the tracker, ask the same
of the slice step, and print the same lines. Without --port the tracker takes any free port.
What the loop prints is kept from the output. It prints one line of JSON and ends with 0 where every case held.
It needs a system that runs a script by its first line, so on Windows it says so and holds nothing.
"""
import contextlib
import hashlib
import http.server
import importlib.util
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import envelope  # noqa: E402
import run  # noqa: E402
import work  # noqa: E402

OWNER = "0x" + "ab" * 20
OTHER = "0x" + "cd" * 20
ME = "0x" + "12" * 20
CADENCE = "hip17147-a"
NAMES = {"reduce": "sha256:" + "1" * 64, "judge": "sha256:" + "2" * 64, "fast_reduce": "sha256:" + "3" * 64,
         "fast_judge": "sha256:" + "4" * 64}
LIMIT = 1024 * 1024  # BLOB_MAX in BitQuilt's core: the most bytes a tracker keeps under one hash

FAKE_QUILT = r'''
import json, os, sys, urllib.request
folder = os.environ["FAKE_QUILT"]
args = sys.argv[1:]
def log(line):
    with open(os.path.join(folder, "log.jsonl"), "a") as f:
        f.write(json.dumps(line) + "\n")
said = {"quilt": args[0], "args": args[1:], "model": os.environ.get("QUILT_MODEL")}
if args[0] == "next":
    with open(os.path.join(folder, "queue.json")) as f:
        queue = json.load(f)
    log(said)
    if not queue:
        print("nothing for this key on this problem")
        sys.exit(1)
    with open(os.path.join(folder, "queue.json"), "w") as f:
        json.dump(queue[1:], f)
    print(json.dumps(queue[0]))
elif args[0] == "return":
    answer = json.loads(args[3])
    there = {}
    for what in ("product", "source", "fast_product"):
        if what in answer:
            try:
                with urllib.request.urlopen(os.environ["QUILT_TRACKERS"].rstrip("/") + "/b/" + answer[what]) as r:
                    there[what] = len(r.read())
            except OSError:
                there[what] = None
    log({**said, "there": there})
    with open(os.path.join(folder, "refuse.json")) as f:
        if args[2] in json.load(f):
            sys.stderr.write("refused: the piece has its readings\n")
            sys.exit(1)
    print(json.dumps({"readers": 1, "wanted": 2}))
elif args[0] == "reveal":
    log(said)
    print(json.dumps({"opened": [], "gone": [], "waiting": []}))
elif args[0] == "me":
    log(said)
    print("Address: ''' + ME + r'''")
else:
    log(said)
'''


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


class World:
    """A fake tracker and a fake quilt in a folder of their own, with one log of what each was asked."""

    def __init__(self, port):
        self.folder = tempfile.mkdtemp(prefix="work-test-")
        self.problems, self.states, self.blobs = {}, {}, {}
        # What the test tells the tracker: the codes its next puts are answered with, every put answered 503, a put
        # taken and nothing kept, and the paths it redirects, with what it serves at the paths it redirects to.
        self.answers, self.down, self.forgets, self.moved, self.elsewhere = [], False, False, {}, {}
        world = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self, code, body, kind="application/json"):
                self.send_response(code)
                self.send_header("content-type", kind)
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                parts = self.path.strip("/").split("/")
                code, body, kind = 404, b'{"error":"not here"}', "application/json"
                if self.path in world.moved:
                    world.log({"tracker": "GET", "path": self.path, "answered": 302})
                    self.send_response(302)
                    self.send_header("location", world.url + world.moved[self.path])
                    self.send_header("content-length", "0")
                    return self.end_headers()
                if self.path in world.elsewhere:
                    code, body, kind = 200, world.elsewhere[self.path], "application/octet-stream"
                elif parts[0] == "p" and len(parts) == 2 and parts[1] in world.problems:
                    code, body = 200, json.dumps({"problem": world.problems[parts[1]]}).encode()
                elif parts[0] == "p" and len(parts) == 3 and parts[2] == "state" and parts[1] in world.states:
                    code, body = 200, json.dumps(world.states[parts[1]]).encode()
                elif parts[0] == "b" and len(parts) == 2 and parts[1] in world.blobs:
                    code, body, kind = 200, world.blobs[parts[1]], "application/octet-stream"
                world.log({"tracker": "GET", "path": self.path, "answered": code})
                self.answer(code, body, kind)

            def do_PUT(self):
                parts = self.path.strip("/").split("/")
                data = self.rfile.read(int(self.headers.get("content-length") or 0))
                code, why = 202, None
                if world.down or world.answers:
                    code, why = (503 if world.down else world.answers.pop(0)), "not now"
                elif parts[0] != "b" or len(parts) != 2:
                    code, why = 404, "not here"
                elif len(data) > LIMIT:
                    code, why = 413, f"a blob of at most {LIMIT} bytes"
                elif sha(data) != parts[1]:
                    code, why = 400, "the bytes do not match the hash"
                elif not world.forgets:
                    world.blobs[parts[1]] = data
                world.log({"tracker": "PUT", "path": self.path, "bytes": len(data), "answered": code})
                said = {"error": why} if why else {"hash": parts[1], "bytes": len(data)}
                self.answer(code, json.dumps(said).encode())

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.exe = os.path.join(self.folder, "quilt")
        with open(self.exe, "w") as f:
            f.write(f"#!{sys.executable} -I\n" + FAKE_QUILT)
        os.chmod(self.exe, os.stat(self.exe).st_mode | stat.S_IXUSR)
        self.queue([])

    def refuse(self, pieces):
        """The pieces a return to which the fake quilt refuses."""
        with open(os.path.join(self.folder, "refuse.json"), "w") as f:
            json.dump(pieces, f)

    def log(self, line):
        with open(os.path.join(self.folder, "log.jsonl"), "a") as f:
            f.write(json.dumps(line) + "\n")

    def queue(self, pieces):
        with open(os.path.join(self.folder, "queue.json"), "w") as f:
            json.dump(pieces, f)
        with open(os.path.join(self.folder, "log.jsonl"), "w"):
            pass
        if not os.path.exists(os.path.join(self.folder, "refuse.json")):
            self.refuse([])

    def said(self):
        with open(os.path.join(self.folder, "log.jsonl")) as f:
            return [json.loads(line) for line in f]

    def problem(self, runs, properties, numbers):
        """A problem of slices as a tracker holds one, by its own name: its body, the rows it carries, and each
        piece as next --json hands it."""
        rows = json.dumps([{"cadence": CADENCE, "number": n} for n in numbers]).encode()
        self.blobs[sha(rows)] = rows
        schema = {"type": "object", "properties": properties}
        brief = "Slice {s.number}: run python3 " + runs + " {s.cadence} {s.number} and hand back what it prints."
        body = {"quilt": 1, "owner": OWNER, "title": "a test", "data": {"slices": sha(rows)},
                "pieces": {"slice/*": {"count": len(numbers), "verifier": "record:2", "data": {"s": "slices"},
                                       "brief": brief, "schema": schema}}}
        named = envelope.named(body)
        self.problems[named] = body
        pieces = [{"problem": named, "piece": sha(f"{named}/{i}".encode()), "name": f"slice/{i}", "owner": OWNER,
                   "brief": brief.replace("{s.number}", str(n)).replace("{s.cadence}", CADENCE), "schema": schema}
                  for i, n in enumerate(numbers, 1)]
        return named, pieces

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.folder, ignore_errors=True)


class Stand:
    """Stand-ins for the slice step's answer and for reading.py, which read nothing and count what they were asked."""

    def __init__(self):
        self.asked = []
        self.product = b"second-listen packed 1\nthe product of slice %d"
        self.misnamed = False
        self.fails = False
        self.slept = []
        self.reading = types.ModuleType("reading")
        self.reading.names = self.names
        self.reading.answer = self.new
        self.reading.selftest = self.selftest

    def selftest(self):
        self.asked.append(("selftest",))
        if self.fails:
            raise RuntimeError("this machine's numerical stack is not the others'. No answer is made here.")
        return {"passed": True, "seconds": 0.0}

    def names(self):
        self.asked.append(("names",))
        return dict(NAMES)

    def live(self, cadence, number, manifest=None, say=None):
        self.asked.append(("live", cadence, number, sorted((manifest or {}).get("cadences", {}))))
        return ({"step": run.step(), "samples": sha(b"samples %d" % number), "events": 0, "frequencies_mhz": [],
                 "drifts_hz_s": [], "kinds": [], "hits": 3, "still": 1, "wide": 0, "off_target": 2, "not_again": 0},
                {"megabytes": 307.2, "fetch_s": 1, "search_s": 1})

    def new(self, cadence, number, manifest=None, say=None):
        self.asked.append(("new", cadence, number, sorted((manifest or {}).get("cadences", {}))))
        product, source = self.product % number, b"second-listen packed 1\nthe source of slice %d" % number
        fast = b"second-listen packed 1\nthe fast product of slice %d" % number
        ret = {**NAMES, "samples": sha(b"samples %d" % number), "source": sha(source),
               "product": sha(b"other bytes") if self.misnamed else sha(product), "fast_product": sha(fast),
               "events": 0, "frequencies_mhz": [], "drifts_hz_s": [], "kinds": [], "hits": 3, "still": 1, "wide": 0,
               "off_target": 2, "not_again": 0, "crowded": 0, "planted": 24, "planted_found": [0, 0, 0, 3, 3, 3],
               "fast_events": 0, "fast_hits": 2, "fast_planted_found": [0, 0, 0, 0, 0, 1]}
        return ret, {"megabytes": 307.2, "fetch_s": 1, "search_s": 1}, {"product": product, "source": source,
                                                                          "fast_product": fast}


def ran(module, world, stand, argv):
    """The loop of one copy of work.py, run as a run of its own, with the stand-ins and no waiting, each wait
    counted: its exit code and what was said."""
    stand.slept.clear()
    quick = types.SimpleNamespace(time=__import__("time").time, sleep=stand.slept.append)
    module.time = quick
    module.run.answer = stand.live
    module.TESTED, module.KEPT = None, {}
    sys.modules["reading"] = stand.reading
    stand.asked.clear()
    stand.printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(stand.printed):
            code = module.main([world.exe, *argv])
    finally:
        sys.modules.pop("reading", None)
    return code, world.said()


def boom(*args, **kwargs):
    raise SystemExit("the archive did not answer")


def today(module, world, stand):
    """A problem of today's kind run four ways by one copy of work.py: each run's exit code, what was said to Quilt
    and the tracker, what the stand-ins were asked and what the loop printed, with the problem and its pieces."""
    step = {"step": {"enum": [run.step()]}, "samples": {"type": "string"}}
    out = {}

    def one(label, numbers, argv, state=None, refuse=(), live=None):
        named, pieces = world.problem("slice/run.py", step, numbers)
        if state is not None:
            world.states[named] = {"pieces": [{"hash": pieces[i]["piece"], "name": pieces[i]["name"], **s}
                                              for i, s in state.items()]}
        world.queue([] if state is not None else pieces)
        world.refuse([pieces[i]["piece"] for i in refuse])
        kept, stand.live = stand.live, live or stand.live
        try:
            code, said = ran(module, world, stand, [named, *argv])
        finally:
            stand.live = kept
            world.refuse([])
        out[label] = {"code": code, "said": said, "asked": list(stand.asked), "printed": stand.printed.getvalue(),
                      "named": named, "pieces": pieces}

    one("loop", [7, 8], ["--max", "0", "--hold", "0"])
    one("partner", [19, 20], ["--max", "1", "--partner"], state={1: {"claims": 1, "sealed": 1, "readings": []}})
    one("faults", [1, 2, 3, 4], ["--max", "0", "--hold", "0"], live=boom)
    one("door", [5, 6], ["--max", "0", "--hold", "0"], refuse=(0,))
    return out


def kept_under(home):
    """The folders of readings kept under a home."""
    folder = os.path.join(home, "second-listen", "kept")
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


def calls(said):
    return [[s["quilt"], *s["args"]] for s in said if "quilt" in s]


def puts(said):
    return [(s["path"], s["answered"]) for s in said if s.get("tracker") == "PUT"]


def gets(said):
    return [s["path"] for s in said if s.get("tracker") == "GET"]


def main(argv):
    if os.name == "nt":
        print(json.dumps({"held": None, "why": "this test runs a script by its first line, which Windows does not"}))
        return 0
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 0
    against = argv[argv.index("--against") + 1] if "--against" in argv else None
    world, stand, faults, cases = World(port), Stand(), [], {}
    kept = {k: os.environ.get(k) for k in ("QUILT_TRACKERS", "SECOND_LISTEN_OWNER", "FAKE_QUILT", "QUILT_HOME")}
    home = os.path.join(world.folder, "home")
    os.environ.update(QUILT_TRACKERS=world.url + "/", SECOND_LISTEN_OWNER=OWNER, FAKE_QUILT=world.folder,
                      QUILT_HOME=home)
    second = None
    real_answer = run.answer

    def hold(case, what, ok):
        cases.setdefault(case, True)
        if not ok:
            cases[case] = False
            faults.append(f"{case}: {what}")

    try:
        # today: a problem of the live step, run four ways.
        runs = today(work, world, stand)
        r = runs["loop"]
        named, pieces, said = r["named"], r["pieces"], r["said"]
        seals = [["return", named, p["piece"], json.dumps(stand.live(CADENCE, n)[0], separators=(",", ":")), "--seal"]
                 for p, n in zip(pieces, (7, 8))]
        nxt = ["next", named, "--json"]
        hold("today", "the loop ended with 0", r["code"] == 0)
        hold("today", f"the calls to Quilt were {calls(said)}",
             calls(said) == [nxt, seals[0], nxt, seals[1], nxt, ["reveal"], ["reveal", "--all"], ["me"]])
        hold("today", "nothing was put at the tracker", puts(said) == [])
        hold("today", "only the slice step was asked", [a[0] for a in r["asked"]] == ["live", "live"])
        hold("today", "the step was handed the cadence", r["asked"][0][1:3] == (CADENCE, 7) and
             CADENCE in r["asked"][0][3])
        hold("today", "each call was signed as the slice step",
             all(s.get("model") == work.AS for s in said if "quilt" in s))
        r = runs["partner"]
        returns = [c for c in calls(r["said"]) if c[0] == "return"]
        hold("today", "the partner ended with 0, asked Quilt for no slice and declined nothing",
             r["code"] == 0 and not [c for c in calls(r["said"]) if c[0] in ("next", "decline")])
        hold("today", "the partner sealed the step's answer on the slice that waited, the second",
             returns == [["return", r["named"], r["pieces"][1]["piece"],
                          json.dumps(stand.live(CADENCE, 20)[0], separators=(",", ":")), "--seal"]])
        hold("today", "the partner asked the slice step alone, for the slice the problem's own rows name, and put "
             "nothing", [a[:3] for a in r["asked"]] == [("live", CADENCE, 20)] and puts(r["said"]) == [])
        r = runs["faults"]
        hold("today", "three slices that could not be read were handed back, the loop stopped with 1 and took no "
             "fourth", r["code"] == 1 and [c[0] for c in calls(r["said"])] ==
             ["next", "decline"] * 3 + ["reveal", "me"] and "three slices in a row" in r["printed"] and
             r["printed"].count("the archive did not answer") == 3)
        r = runs["door"]
        hold("today", "a return the door refused was said, and the loop went on to seal the next slice",
             r["code"] == 0 and [c[0] for c in calls(r["said"])][:5] == ["next", "return", "next", "return", "next"]
             and "refused: the piece has its readings; on to the next slice" in r["printed"] and
             "slice 6 of " + CADENCE + ": 0 events of 3 hits" in r["printed"] and
             "slice 5 of " + CADENCE + ": 0 events" not in r["printed"])
        hold("today", "nothing of the new reading was asked, and nothing was kept under the home",
             not [a for r in runs.values() for a in r["asked"] if a[0] != "live"] and kept_under(home) == [])
        if against:
            spec = importlib.util.spec_from_file_location("work_before", against)
            before = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(before)
            before.HERE = HERE  # the other copy reads the manifest and the step of this repository
            runs_before = today(before, world, stand)
            for label in runs:
                for what in ("code", "said", "asked", "printed"):
                    hold("today", f"{label}: the other copy of work.py gave another {what}",
                         runs_before[label][what] == runs[label][what])
            hold("today", "the runs printed lines to compare", all(len(r["printed"].splitlines()) >= 3
                                                                 for r in runs.values()))
            cases["today_against"] = os.path.abspath(against)

        # new: a problem of the new reading.
        new = {field: {"enum": [NAMES[field]]} for field in ("reduce", "judge", "fast_reduce", "fast_judge")}
        named, pieces = world.problem("reading.py", new, [9, 11])
        world.queue(pieces)
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        hold("new", "the loop ended with 0", code == 0)
        hold("new", "reading.py was asked for both slices and the slice step for none",
             [a[:3] for a in stand.asked if a[0] in ("new", "live")] == [("new", CADENCE, 9), ("new", CADENCE, 11)])
        returns = [s for s in said if s.get("quilt") == "return"]
        hold("new", "two answers were returned, sealed", len(returns) == 2 and all(s["args"][3:] == ["--seal"]
                                                                                 for s in returns))
        at = 0
        for i, s in enumerate(returns):
            ret = json.loads(s["args"][2])
            where = said.index(s)
            before_it = puts(said[at:where])
            at = where
            hold("new", f"slice {i}: the piece returned to is the piece handed",
                 s["args"][:2] == [named, pieces[i]["piece"]])
            hold("new", f"slice {i}: the three blobs were put and taken before the return, the fast product last",
                 before_it == [(f"/b/{ret['product']}", 202), (f"/b/{ret['source']}", 202),
                               (f"/b/{ret['fast_product']}", 202)])
            hold("new", f"slice {i}: the fast product read back is the bytes the answer names",
                 f"/b/{ret['fast_product']}" in gets(said) and sha(world.blobs[ret["fast_product"]]) ==
                 ret["fast_product"] and ret["fast_reduce"] == NAMES["fast_reduce"])
            hold("new", f"slice {i}: the three blobs were at the tracker when Quilt was called",
                 s["there"] == {w: len(world.blobs.get(ret[w], b"")) for w in work.BLOBS} and all(s["there"].values()))
            hold("new", f"slice {i}: the answer names the bytes the tracker holds and the code that made it",
                 all(sha(world.blobs[ret[w]]) == ret[w] for w in work.BLOBS) and ret["reduce"] == NAMES["reduce"])
        hold("new", "nothing was declined", not [c for c in calls(said) if c[0] == "decline"])
        order = [a[0] for a in stand.asked if a[0] in ("selftest", "new")]
        hold("new", f"the self test ran once, before the first slice was read: {order}",
             order == ["selftest", "new", "new"])
        hold("new", "nothing stays kept under the home once both answers are sealed", kept_under(home) == [])

        # refused: a product over the tracker's size.
        named, pieces = world.problem("reading.py", new, [13])
        world.queue(pieces)
        stand.product = b"second-listen packed 1\n%d" + b"\0" * LIMIT
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        stand.product = b"second-listen packed 1\nthe product of slice %d"
        hold("refused", "the tracker refused the product", [p[1] for p in puts(said)] == [413])
        hold("refused", "the slice was handed back and nothing returned",
             [c for c in calls(said) if c[0] in ("decline", "return")] == [["decline", named, pieces[0]["piece"],
                                                                         "cannot"]])
        hold("refused", "the loop went on and ended with 0", code == 0 and calls(said)[2] == ["next", named, "--json"])
        hold("refused", "the loop said that the product could not be put, and the tracker's word",
             "could not be put at a tracker" in stand.printed.getvalue() and "413" in stand.printed.getvalue())
        hold("refused", "the tracker was asked once, with no wait before the loop went on", stand.slept == [20])
        hold("refused", "the reading the tracker refused stays kept under the home", len(kept_under(home)) == 1)
        shutil.rmtree(os.path.join(home, "second-listen"), ignore_errors=True)

        # misnamed: a product that is not the bytes the answer names.
        named, pieces = world.problem("reading.py", new, [15])
        world.queue(pieces)
        stand.misnamed = True
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        stand.misnamed = False
        hold("misnamed", "no blob was put, the slice was handed back and nothing returned", puts(said) == [] and
             [c[0] for c in calls(said) if c[0] in ("decline", "return")] == ["decline"])
        hold("misnamed", "nothing was kept under the home", kept_under(home) == [])

        # another: a problem that takes another reduction than this copy's.
        other = {"reduce": {"enum": ["sha256:" + "9" * 64]}}
        named, pieces = world.problem("reading.py", other, [17])
        world.queue(pieces)
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        hold("another", "the slice was handed back unread and the loop stopped with 1",
             code == 1 and calls(said)[:2] == [["next", named, "--json"], ["decline", named, pieces[0]["piece"],
                                                                         "cannot"]])
        hold("another", "the loop said which reduction the problem takes",
             "its reduction is " + NAMES["reduce"] in stand.printed.getvalue())
        hold("another", "no slice was read and nothing put or returned", puts(said) == [] and
             not [a for a in stand.asked if a[0] in ("new", "live")] and "return" not in [c[0] for c in calls(said)])
        other = {**new, "fast_reduce": {"enum": ["sha256:" + "8" * 64]}}
        named, pieces = world.problem("reading.py", other, [18])
        world.queue(pieces)
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        hold("another", "a problem that takes another fast reduction: handed back unread, the loop stopped with 1",
             code == 1 and calls(said)[:2] == [["next", named, "--json"], ["decline", named, pieces[0]["piece"],
                                                                         "cannot"]] and puts(said) == [])
        hold("another", "the loop said which fast reduction the problem takes",
             "its fast reduction is " + NAMES["fast_reduce"] in stand.printed.getvalue())

        # partner: the partner's loop on a slice of the new reading that one other key has read.
        named, pieces = world.problem("reading.py", new, [19])
        world.states[named] = {"pieces": [{"hash": pieces[0]["piece"], "name": "slice/1", "claims": 1, "sealed": 0,
                                           "readings": [{"key": OTHER}]}]}
        world.queue([])
        code, said = ran(work, world, stand, [named, "--max", "1", "--partner"])
        returns = [s for s in said if s.get("quilt") == "return"]
        hold("partner", "the loop ended with 0 and asked Quilt for no slice",
             code == 0 and "next" not in [c[0] for c in calls(said)])
        hold("partner", "one answer was returned, sealed, to the slice that waited",
             len(returns) == 1 and returns[0]["args"][:2] == [named, pieces[0]["piece"]] and
             returns[0]["args"][3:] == ["--seal"])
        if returns:
            ret = json.loads(returns[0]["args"][2])
            hold("partner", "the three blobs were put before the return and were there when Quilt was called",
                 puts(said[:said.index(returns[0])]) == [(f"/b/{ret['product']}", 202), (f"/b/{ret['source']}", 202),
                                                         (f"/b/{ret['fast_product']}", 202)]
                 and all(returns[0]["there"].values()))
        hold("partner", "reading.py was asked for the slice the problem's own rows name",
             [a[:3] for a in stand.asked if a[0] in ("new", "live")] == [("new", CADENCE, 19)])

        # restart: a tracker that answers a put with 502, then 429, then takes it.
        named, pieces = world.problem("reading.py", new, [21])
        world.queue(pieces)
        world.answers = [502, 429]
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        world.answers = []
        hold("restart", f"the product was put three times, the source and the fast product once: "
             f"{[p[1] for p in puts(said)]}",
             [p[1] for p in puts(said)] == [502, 429, 202, 202, 202] and len({p[0] for p in puts(said)[:3]}) == 1)
        hold("restart", f"the loop waited half a minute before each new put: {stand.slept}", stand.slept == [30, 30])
        hold("restart", "the answer was sealed and nothing handed back",
             code == 0 and [c[0] for c in calls(said) if c[0] in ("decline", "return")] == ["return"])
        hold("restart", "nothing stays kept", kept_under(home) == [])

        # kept: a tracker that answers every put with 503, then a second run once it is back.
        named, pieces = world.problem("reading.py", new, [23])
        world.queue(pieces)
        world.down = True
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        world.down = False
        hold("kept", f"the product was put 21 times, each answered 503: {len(puts(said))}",
             [p[1] for p in puts(said)] == [503] * 21)
        hold("kept", "the loop waited half a minute between the puts, ten minutes in all",
             stand.slept[:20] == [30] * 20)
        hold("kept", "the slice was handed back, nothing returned, and the loop said the tracker's word",
             [c[0] for c in calls(said) if c[0] in ("decline", "return")] == ["decline"] and
             "could not be put at a tracker" in stand.printed.getvalue() and "503" in stand.printed.getvalue())
        folders = kept_under(home)
        hold("kept", f"the reading is kept under the home, in one folder: {folders}", len(folders) == 1 and
             sorted(os.listdir(os.path.join(home, "second-listen", "kept", folders[0]))) ==
             ["answer.json", "fast_product", "product", "source"])
        world.queue(pieces)
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        returns = [s for s in said if s.get("quilt") == "return"]
        hold("kept", "the second run asked reading.py for no slice",
             not [a for a in stand.asked if a[0] in ("new", "live")])
        hold("kept", "the second run said that nothing is read again",
             "nothing is read again" in stand.printed.getvalue())
        hold("kept", "the second run put the three kept blobs and sealed the kept answer on the piece handed",
             code == 0 and [p[1] for p in puts(said)] == [202, 202, 202] and len(returns) == 1 and
             returns[0]["args"][:2] == [named, pieces[0]["piece"]] and
             json.loads(returns[0]["args"][2]) == stand.new(CADENCE, 23)[0] and all(returns[0]["there"].values()))
        hold("kept", "nothing stays kept once the answer is sealed", kept_under(home) == [])
        # A kept reading whose blob is not the bytes its answer names is not used. The tracker forgets the blobs
        # first, since a blob it gives back is put, whatever it answers the put with.
        for what in work.BLOBS:
            world.blobs.pop(stand.new(CADENCE, 23)[0][what], None)
        world.queue(pieces)
        world.down = True
        ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        world.down = False
        for folder in kept_under(home):
            with open(os.path.join(home, "second-listen", "kept", folder, "product"), "ab") as f:
                f.write(b"!")
        hold("kept", "the reading was kept again", len(kept_under(home)) == 1)
        world.queue(pieces)
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        hold("kept", "a kept blob that is not the bytes its answer names is not used: the slice is read again",
             [a[:3] for a in stand.asked if a[0] in ("new", "live")] == [("new", CADENCE, 23)] and
             len([s for s in said if s.get("quilt") == "return"]) == 1 and kept_under(home) == [])

        # untested: a machine whose self test fails.
        named, pieces = world.problem("reading.py", new, [25, 26, 27])
        world.queue(pieces)
        stand.fails = True
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        hold("untested", "one slice was handed back unread and the loop stopped with 1",
             code == 1 and [c for c in calls(said) if c[0] in ("next", "decline", "return")] ==
             [["next", named, "--json"], ["decline", named, pieces[0]["piece"], "cannot"]])
        hold("untested", "the self test ran once and no slice was read",
             [a[0] for a in stand.asked if a[0] in ("selftest", "new", "live")] == ["selftest"])
        hold("untested", "the loop said the self test's sentence",
             "this machine's numerical stack is not the others'" in stand.printed.getvalue() and
             "Slice 25 was handed back unread." in stand.printed.getvalue())
        world.states[named] = {"pieces": [{"hash": pieces[0]["piece"], "name": "slice/1", "claims": 1, "sealed": 0,
                                           "readings": [{"key": OTHER}]}]}
        world.queue([])
        code, said = ran(work, world, stand, [named, "--max", "1", "--partner"])
        stand.fails = False
        hold("untested", "a partner stops with 1 and the sentence, with nothing read, returned or handed back",
             code == 1 and [a[0] for a in stand.asked if a[0] in ("selftest", "new", "live")] == ["selftest"] and
             not [c for c in calls(said) if c[0] in ("decline", "return")] and
             "this machine's numerical stack is not the others'" in stand.printed.getvalue() and
             "Nothing was read." in stand.printed.getvalue())

        # several: two trackers.
        second = World(0)
        os.environ["QUILT_TRACKERS"] = f"{world.url},{second.url}"
        blob = b"second-listen packed 1\na product for two trackers"
        world.queue([])
        second.queue([])
        world.answers = [413]
        stand.slept.clear()
        try:
            work.put(sha(blob), blob, "product")
            put = "put"
        except work.NotPut as e:
            put = str(e)
        hold("several", f"a blob the first refuses and the second keeps is put: {put}",
             put == "put" and [p[1] for p in puts(world.said())] == [413] and
             [p[1] for p in puts(second.said())] == [202] and sha(blob) in second.blobs)
        blob = b"second-listen packed 1\na product nobody keeps"
        world.queue([])
        second.queue([])
        world.forgets = second.forgets = True
        try:
            work.put(sha(blob), blob, "product")
            put = "put"
        except work.NotPut as e:
            put = str(e)
        world.forgets = second.forgets = False
        hold("several", f"where both take it and neither gives it back, that is said after three puts: {put}",
             put.endswith("could not be put at a tracker: each tracker took it and none gave it back") and
             [p[1] for p in puts(world.said())] == [202] * 3 and [p[1] for p in puts(second.said())] == [202] * 3)
        world.queue([])
        second.queue([])
        world.answers, second.forgets = [413], True
        try:
            work.put(sha(blob), blob, "product")
            put = "put"
        except work.NotPut as e:
            put = str(e)
        second.forgets = False
        hold("several", f"where one refuses and the other keeps nothing, each tracker's word is said: {put}",
             f"{world.url} answered 413" in put and f"{second.url} took it and did not give it back" in put and
             [p[1] for p in puts(world.said())] == [413])
        os.environ["QUILT_TRACKERS"] = ""
        try:
            work.put(sha(blob), blob, "product")
            put = "put"
        except work.NotPut as e:
            put = str(e)
        hold("several", f"with no tracker, that is said: {put}", put.endswith("Quilt is told of no tracker"))
        os.environ["QUILT_TRACKERS"] = world.url + "/"

        # bounds: no redirect is followed, and no more than the bound is taken.
        blob = b"a blob another address holds"
        world.queue([])
        world.moved[f"/b/{sha(blob)}"] = f"/elsewhere/{sha(blob)}"
        world.elsewhere[f"/elsewhere/{sha(blob)}"] = blob
        got = work.blob_of(sha(blob))
        hold("bounds", f"a blob a tracker redirects is not followed: {gets(world.said())}",
             got is None and gets(world.said()) == [f"/b/{sha(blob)}"])
        named, pieces = world.problem("slice/run.py", {"step": {"enum": [run.step()]}}, [29])
        hold("bounds", "the envelope is read where the tracker serves it",
             envelope.read(world.url, named) == world.problems[named] and work.body_of(named) == world.problems[named])
        world.queue([])
        world.moved[f"/p/{named}"] = f"/elsewhere/{named}"
        world.elsewhere[f"/elsewhere/{named}"] = json.dumps({"problem": world.problems[named]}).encode()
        hold("bounds", "an envelope a tracker redirects is not followed",
             envelope.read(world.url, named) is None and work.body_of(named) is None and
             gets(world.said()) == [f"/p/{named}"] * 2)
        most = b"\0" * envelope.MOST
        world.blobs[sha(most)] = most
        world.blobs[sha(most + b"\0")] = most + b"\0"
        hold("bounds", "a blob at the bound is taken, and one a byte over is not, though it hashes to its name",
             work.blob_of(sha(most)) == most and work.blob_of(sha(most + b"\0")) is None)
        del world.blobs[sha(most)], world.blobs[sha(most + b"\0")], most
        world.states[named] = {"pieces": [{"hash": "x" * 64, "name": "slice/1"}]}
        listed = work.read_json(f"{world.url}/p/{named}/state")
        bound, work.STATE_MOST = getattr(work, "STATE_MOST", None), 16
        try:
            work.read_json(f"{world.url}/p/{named}/state")
            over = "read"
        except ValueError as e:
            over = str(e)
        work.STATE_MOST = bound
        hold("bounds", f"a state within its bound is read, and one over it is refused: {over}",
             listed == world.states[named] and over == "more than 16 bytes")
    finally:
        run.answer = real_answer
        for k, v in kept.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        world.close()
        if second:
            second.close()
    print(json.dumps({"held": not faults, "cases": cases, "faults": faults}))
    return 0 if not faults else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
