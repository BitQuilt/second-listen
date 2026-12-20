"""Holds the loop, slice/work.py, to what it does for a problem of the live step and for one of the new reading.

    python3 slice/work_test.py [--port N] [--against <another work.py>]

The loop is run in this process against a fake quilt and a fake tracker, both on this machine, and reads nothing
from any archive. The fake quilt is a small script written to a folder of its own that plays the executable's part
as the loop calls it: next --json, return --seal, reveal, decline and me. It hands the pieces the test queued, and
writes each call to a log, and at a return whether each blob the answer names is at the tracker at that moment. The
fake tracker serves a problem's body (GET /p/<hash>), its state, and blobs (PUT and GET /b/<hash>) as BitQuilt's
tracker does: 202 where the bytes hash to the name and are at most 1,048,576, else 400 or 413; it writes to the
same log. The slice step's answer and reading.py's are stand-ins that read nothing, since what is held here is the loop.

The cases:
    today      a problem whose schema names a step and no reduction: the loop asks the slice step, puts no blob, calls
               nothing of the new reading, and seals the step's answer on the piece handed, by the same calls as ever
    new        a problem whose schema names a reduction: both blobs are put and read back before the return, they are
               at the tracker when Quilt is called, and the return carries their names
    refused    a product the tracker refuses, being over its size: the slice is handed back and nothing is returned
    misnamed   a product whose bytes are not the ones the answer names: handed back, and no blob put
    another    a problem that takes another reduction than this copy's: handed back unread, and the loop stops
    partner    the partner's loop on a slice of the new reading that one other key has read: the same, with no claim

--against names another copy of work.py, an older one, and the `today` case is run with both: the two are to make
the same calls to Quilt and the same requests to the tracker. Without --port the tracker takes any free port.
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
NAMES = {"reduce": "sha256:" + "1" * 64, "judge": "sha256:" + "2" * 64}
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
    for what in ("product", "source"):
        if what in answer:
            try:
                with urllib.request.urlopen(os.environ["QUILT_TRACKERS"].rstrip("/") + "/b/" + answer[what]) as r:
                    there[what] = len(r.read())
            except OSError:
                there[what] = None
    log({**said, "there": there})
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
                if parts[0] == "p" and len(parts) == 2 and parts[1] in world.problems:
                    return self.answer(200, json.dumps({"problem": world.problems[parts[1]]}).encode())
                if parts[0] == "p" and len(parts) == 3 and parts[2] == "state" and parts[1] in world.states:
                    return self.answer(200, json.dumps(world.states[parts[1]]).encode())
                if parts[0] == "b" and len(parts) == 2 and parts[1] in world.blobs:
                    return self.answer(200, world.blobs[parts[1]], "application/octet-stream")
                self.answer(404, b'{"error":"not here"}')

            def do_PUT(self):
                parts = self.path.strip("/").split("/")
                data = self.rfile.read(int(self.headers.get("content-length") or 0))
                code, why = 202, None
                if parts[0] != "b" or len(parts) != 2:
                    code, why = 404, "not here"
                elif len(data) > LIMIT:
                    code, why = 413, f"a blob of at most {LIMIT} bytes"
                elif sha(data) != parts[1]:
                    code, why = 400, "the bytes do not match the hash"
                else:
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

    def log(self, line):
        with open(os.path.join(self.folder, "log.jsonl"), "a") as f:
            f.write(json.dumps(line) + "\n")

    def queue(self, pieces):
        with open(os.path.join(self.folder, "queue.json"), "w") as f:
            json.dump(pieces, f)
        with open(os.path.join(self.folder, "log.jsonl"), "w"):
            pass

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
        self.reading = types.ModuleType("reading")
        self.reading.names = self.names
        self.reading.answer = self.new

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
        ret = {**NAMES, "samples": sha(b"samples %d" % number), "source": sha(source),
               "product": sha(b"other bytes") if self.misnamed else sha(product), "events": 0, "frequencies_mhz": [],
               "drifts_hz_s": [], "kinds": [], "hits": 3, "still": 1, "wide": 0, "off_target": 2, "not_again": 0,
               "crowded": 0, "planted": 24, "planted_found": [0, 0, 0, 3, 3, 3]}
        return ret, {"megabytes": 307.2, "fetch_s": 1, "search_s": 1}, {"product": product, "source": source}


def ran(module, world, stand, argv):
    """The loop of one copy of work.py, run with the stand-ins and no waiting: its exit code and what was said."""
    quick = types.SimpleNamespace(time=__import__("time").time, sleep=lambda s: None)
    module.time = quick
    module.run.answer = stand.live
    sys.modules["reading"] = stand.reading
    stand.asked.clear()
    stand.printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(stand.printed):
            code = module.main([world.exe, *argv])
    finally:
        sys.modules.pop("reading", None)
    return code, world.said()


def calls(said):
    return [[s["quilt"], *s["args"]] for s in said if "quilt" in s]


def puts(said):
    return [(s["path"], s["answered"]) for s in said if s.get("tracker") == "PUT"]


def main(argv):
    if os.name == "nt":
        print(json.dumps({"held": None, "why": "this test runs a script by its first line, which Windows does not"}))
        return 0
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 0
    against = argv[argv.index("--against") + 1] if "--against" in argv else None
    world, stand, faults, cases = World(port), Stand(), [], {}
    kept = {k: os.environ.get(k) for k in ("QUILT_TRACKERS", "SECOND_LISTEN_OWNER", "FAKE_QUILT")}
    os.environ.update(QUILT_TRACKERS=world.url + "/", SECOND_LISTEN_OWNER=OWNER, FAKE_QUILT=world.folder)
    real_answer = run.answer

    def hold(case, what, ok):
        cases.setdefault(case, True)
        if not ok:
            cases[case] = False
            faults.append(f"{case}: {what}")

    try:
        # today: a problem of the live step.
        step = {"step": {"enum": [run.step()]}, "samples": {"type": "string"}}
        named, pieces = world.problem("slice/run.py", step, [7])
        world.queue(pieces)
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        answer = json.dumps(stand.live(CADENCE, 7)[0], separators=(",", ":"))
        seal = ["return", named, pieces[0]["piece"], answer, "--seal"]
        today = [["next", named, "--json"], seal, ["next", named, "--json"], ["reveal"], ["reveal", "--all"], ["me"]]
        hold("today", "the loop ended with 0", code == 0)
        hold("today", f"the calls to Quilt were {calls(said)}", calls(said) == today)
        hold("today", "nothing was put at the tracker", puts(said) == [])
        hold("today", "only the slice step was asked", [a[0] for a in stand.asked[:-1]] == ["live"])
        hold("today", "the step was handed the cadence", stand.asked[0][1:3] == (CADENCE, 7) and
             CADENCE in stand.asked[0][3])
        hold("today", "each call was signed as the slice step", all(s.get("model") == work.AS for s in said))
        if against:
            spec = importlib.util.spec_from_file_location("work_before", against)
            before = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(before)
            before.HERE = HERE  # the other copy reads the manifest and the step of this repository
            world.queue(pieces)
            code_before, said_before = ran(before, world, stand, [named, "--max", "0", "--hold", "0"])
            hold("today", "the other copy of work.py made the same calls and the same requests",
                 (code_before, said_before) == (code, said))
            cases["today_against"] = os.path.abspath(against)

        # new: a problem of the new reading.
        new = {"reduce": {"enum": [NAMES["reduce"]]}, "judge": {"enum": [NAMES["judge"]]}}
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
            hold("new", f"slice {i}: both blobs were put and taken before the return",
                 before_it == [(f"/b/{ret['product']}", 202), (f"/b/{ret['source']}", 202)])
            hold("new", f"slice {i}: both blobs were at the tracker when Quilt was called",
                 s["there"] == {w: len(world.blobs.get(ret[w], b"")) for w in work.BLOBS} and all(s["there"].values()))
            hold("new", f"slice {i}: the answer names the bytes the tracker holds and the code that made it",
                 all(sha(world.blobs[ret[w]]) == ret[w] for w in work.BLOBS) and ret["reduce"] == NAMES["reduce"])
        hold("new", "nothing was declined", not [c for c in calls(said) if c[0] == "decline"])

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

        # misnamed: a product that is not the bytes the answer names.
        named, pieces = world.problem("reading.py", new, [15])
        world.queue(pieces)
        stand.misnamed = True
        code, said = ran(work, world, stand, [named, "--max", "0", "--hold", "0"])
        stand.misnamed = False
        hold("misnamed", "no blob was put, the slice was handed back and nothing returned", puts(said) == [] and
             [c[0] for c in calls(said) if c[0] in ("decline", "return")] == ["decline"])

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
            hold("partner", "both blobs were put before the return and were there when Quilt was called",
                 puts(said[:said.index(returns[0])]) == [(f"/b/{ret['product']}", 202), (f"/b/{ret['source']}", 202)]
                 and all(returns[0]["there"].values()))
        hold("partner", "reading.py was asked for the slice the problem's own rows name",
             [a[:3] for a in stand.asked if a[0] in ("new", "live")] == [("new", CADENCE, 19)])
    finally:
        run.answer = real_answer
        for k, v in kept.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        world.close()
    print(json.dumps({"held": not faults, "cases": cases, "faults": faults}))
    return 0 if not faults else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
