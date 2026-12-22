"""Holds tools/backed.py to a tracker of its own: each reading on the record is said backed or not, and rightly.

    python3 tools/backed_test.py

It serves checks/noise.h5 by byte ranges on port 5331 as two cadences of six scans of the one recording, `noise`
and `noise2`, as read/offline_test.py does, and reads slice 0 of each with its source (read/source.py). It reduces
noise's slice once, as reading.py makes a product, about a minute; a product names no cadence and no source, so it
is noise2's product too. It serves on port 5330 a tracker that holds a problem of the new kind: one piece of slices
that asks for slice 0 of noise, one piece of the slice step, the two cadences carried as the problem's data, and a
log of claims, commits and reveals, served three lines a page. Both servers are stopped at the end. On that piece:

    honest       a reading made as reading.py's `made` makes one, with its three blobs at the tracker: backed, and
                 its product and its fast product each audited with two windows drawn from the noise, and four of
                 its planted lines made again, the salt the hash of the next line, which another key signed
    missing      the honest answer with a product no tracker keeps: not backed, `blobs`
    not_its      the honest answer with one more hit than its product says: not backed, `judged`, naming hits
    other_slice  the honest answer with noise2's source, a pair that holds together, on the piece that asks for
                 noise: not backed, `slice`
    another      the honest answer with its product's header saying another reduction made it: not backed, `held`
    no_fast      the honest answer with a fast product no tracker keeps: not backed, `blobs`
    fast_not_its the honest answer with one more fast hit than its fast product says: not backed, `judged`, naming
                 fast_hits
    broken       the honest answer with a source whose header lacks its `block`: not backed, `held`, with the
                 error's type, and the readings after it still checked
    last         a second honest reading, the last line of the log: backed and not audited, since no line was
                 received after it

and a reveal on the slice step's piece is counted and passed by. The command ends with 1, since some are not backed,
and says the counts. A problem whose body does not hash to the name it is asked by, and one whose schema takes
another reduction, are refused with 2, and so is a problem whose log holds a line that is not an object. It prints
one line of JSON and ends with 0 where all of this holds.
"""
import hashlib
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
os.environ.pop("SECOND_LISTEN_ARCHIVE", None)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "read"))
sys.path.insert(0, os.path.join(ROOT, "slice"))
sys.path.insert(0, HERE)
import envelope  # noqa: E402
import offline_test  # noqa: E402
import pattern  # noqa: E402
import reading  # noqa: E402
import source as sources  # noqa: E402

TRACKER, ARCHIVE = 5330, 5331
PAGE = 3  # lines of a log a page, so the check reads more than one
NOISE = offline_test.NOISE
ON = offline_test.ON


def named(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def tracker(problems, blobs):
    """A tracker of the routes tools/backed.py reads: GET /p/<hash>, /p/<hash>/state, /p/<hash>/events?since=N and
    /b/<hash>. `problems` maps a name to (body, state, lines)."""

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            return

        def answer(self, code, body, kind="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path, _, query = self.path.partition("?")
            parts = path.strip("/").split("/")
            if parts[0] == "b" and len(parts) == 2 and parts[1] in blobs:
                return self.answer(200, blobs[parts[1]], "application/octet-stream")
            if parts[0] == "p" and len(parts) >= 2 and parts[1] in problems:
                body, state, lines = problems[parts[1]]
                if len(parts) == 2:
                    return self.answer(200, json.dumps({"problem": body, "sig": "0x"}).encode())
                if parts[2:] == ["state"]:
                    return self.answer(200, json.dumps(state).encode())
                if parts[2:] == ["events"]:
                    since = int(query.partition("since=")[2] or 0)
                    page = [line for line in lines if not isinstance(line, dict) or line["seq"] > since][:PAGE]
                    return self.answer(200, "".join(json.dumps(x) + "\n" for x in page).encode(),
                                       "application/x-ndjson")
            self.answer(404, b'{"error":"no such route"}')

    server = http.server.ThreadingHTTPServer(("127.0.0.1", TRACKER), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def problem(names, cadences, blobs, reduce_name=None, title="backed_test"):
    """A problem's body of one piece of slices and one of the slice step, its data kept as blobs, and its name."""
    rows = json.dumps([{"cadence": "noise", "number": 0}]).encode()
    carried = json.dumps(cadences).encode()
    blobs.update({named(rows): rows, named(carried): carried})
    schema = pattern.reading_schema({**names, **({"reduce": reduce_name} if reduce_name else {})})
    step = json.loads(json.dumps(pattern.SCHEMA))
    step["properties"]["step"]["enum"] = ["sha256:" + "5" * 64]
    body = {"title": title, "owner": "0x" + "1" * 40,
            "data": {"slices": named(rows), "cadences": named(carried)},
            "pieces": {"slice/*": {"count": 1, "verifier": "record:2", "data": {"s": "slices"}, "schema": schema},
                       "step/*": {"count": 1, "verifier": "record:2", "data": {"s": "slices"}, "schema": step}}}
    return body, envelope.named(body)


def run(*args):
    done = subprocess.run([sys.executable, os.path.join(HERE, "backed.py"), *args], capture_output=True, text=True,
                          errors="replace", timeout=900)
    lines = [json.loads(t) for t in done.stdout.splitlines() if t.startswith("{")]
    return done.returncode, lines, done.stderr[-600:]


def main():
    t0 = time.time()
    code = reading.loaded()
    names = reading.names()
    base = f"http://127.0.0.1:{ARCHIVE}/good"
    scans = [{"file": "noise.h5", "on": on, "bytes": os.path.getsize(NOISE)} for on in ON]
    cadences = [{"name": c, "archive": base, "slices": 1, "scans": scans} for c in ("noise", "noise2")]
    with open(os.path.join(ROOT, "MANIFEST.json"), encoding="utf-8") as f:
        local = json.load(f)
    local["archives"] = list(local.get("archives") or []) + [f"http://127.0.0.1:{ARCHIVE}/"]
    manifest = {**local, "cadences": {c["name"]: {k: v for k, v in c.items() if k != "name"} for c in cadences}}
    said, ok = {}, True
    offline_test.PORT = ARCHIVE  # read/offline_test.py's server of byte ranges, on this test's own port
    archive, served = offline_test.serving({"good": os.path.dirname(NOISE)}), None
    try:
        source, xs, heads, samples, _ = sources.made("noise", 0, manifest)
        source2 = sources.made("noise2", 0, manifest)[0]
        product, fast, kept = reading.made(xs, heads, samples)
        del xs
        header, tables = code["packed"].unpack(product)
        header["reduction"] = "sha256:" + "0" * 64
        another = code["packed"].pack(header, tables)
        honest = {**names, "samples": samples, "source": named(source), "product": named(product),
                  "fast_product": named(fast), **kept}
        said_of = sources.opened(source)[0]
        broken = code["packed"].pack({k: v for k, v in said_of.items() if k not in ("block", "tables")}, {})
        blobs = {named(b): b for b in (product, source, source2, another, fast, broken)}
        body, name = problem(names, cadences, blobs)
        slice_piece, step_piece = "sha256:" + "a" * 64, "sha256:" + "b" * 64
        state = {"pieces": [{"hash": slice_piece, "name": "slice/1", "state": "needs_verify"},
                            {"hash": step_piece, "name": "step/1", "state": "open"}]}
        keys = ["0x" + format(k, "x") * 40 for k in range(2, 16)]
        events = [
            (keys[0], "claim", slice_piece, None), (keys[0], "commit", slice_piece, None),
            (keys[0], "reveal", slice_piece, honest),
            (keys[1], "claim", slice_piece, None), (keys[1], "reveal", slice_piece, {**honest, "product": named(b"x")}),
            (keys[2], "reveal", slice_piece, {**honest, "hits": honest["hits"] + 1}),
            (keys[3], "reveal", slice_piece, {**honest, "source": named(source2)}),
            (keys[6], "reveal", slice_piece, {**honest, "product": named(another)}),
            (keys[7], "reveal", slice_piece, {**honest, "fast_product": named(b"y")}),
            (keys[8], "reveal", slice_piece, {**honest, "fast_hits": honest["fast_hits"] + 1}),
            (keys[9], "reveal", slice_piece, {**honest, "source": named(broken)}),
            (keys[4], "reveal", step_piece, {"step": "sha256:" + "5" * 64}),
            (keys[5], "reveal", slice_piece, honest), (keys[5], "claim", slice_piece, None),
        ]
        lines = [{"seq": i + 1, "hash": named(f"line {i + 1}".encode()),
                  "event": {"type": kind, "key": key, "piece": piece, "body": {"return": ret} if ret else {}}}
                 for i, (key, kind, piece, ret) in enumerate(events)]
        other_body, _ = problem(names, cadences, blobs, "sha256:" + "0" * 64)
        odd_body, odd_name = problem(names, cadences, blobs, title="backed_test, a log with a line not an object")
        problems = {name: (body, state, lines), "sha256:" + "c" * 64: (body, state, lines),
                    envelope.named(other_body): (other_body, state, lines),
                    odd_name: (odd_body, state, lines[:1] + [{"seq": 2, "event": "x"}, ["a list"]])}
        served = tracker(problems, blobs)
        os.environ["SECOND_LISTEN_MANIFEST"] = os.path.join(tempfile.mkdtemp(prefix="backed-"), "MANIFEST.json")
        with open(os.environ["SECOND_LISTEN_MANIFEST"], "w", encoding="utf-8") as f:
            json.dump(local, f)
        at = f"http://127.0.0.1:{TRACKER}"
        exit_code, out, err = run(at, name, "--draws", "2", "--salt-from-log")
        readings, counts = out[:-1], (out[-1] if out else {})
        by = {r["line"]: r for r in readings}
        want = {3: None, 5: "blobs", 6: "judged", 7: "slice", 8: "held", 9: "blobs", 10: "judged", 11: "held",
                13: None}
        said["readings"] = {r["line"]: [r["failed"], r.get("why", "")[:140]] for r in readings}
        said["each"] = sorted(by) == sorted(want) and all(by[k]["failed"] == v and by[k]["backed"] == (v is None)
                                                          for k, v in want.items())
        said["not_its"] = by.get(6, {}).get("unlike") == ["hits"] and by.get(10, {}).get("unlike") == ["fast_hits"]
        said["broken"] = by.get(11, {}).get("why", "").startswith("KeyError")
        audit3 = by.get(3, {}).get("audit") or {}
        fast3 = by.get(3, {}).get("fast_audit") or {}
        lines3 = by.get(3, {}).get("planted_audit") or {}
        said["audited"] = {"draws": audit3.get("draws"), "agreed": audit3.get("agreed"),
                           "salt_is_next_line": audit3.get("salt") == lines[3]["hash"],
                           "salt_from": audit3.get("salt_from"), "last": by.get(13, {}).get("audit")}
        said["audit"] = audit3.get("all_agreed") is True and audit3.get("draws") == 2 and \
            lines3.get("all_agreed") is True and lines3.get("made_again") == 4 and \
            lines3.get("salt") == audit3["salt"] and fast3.get("all_agreed") is True and \
            fast3.get("draws") == 2 and fast3.get("salt") == audit3["salt"] and \
            said["audited"]["salt_is_next_line"] and (by.get(13, {}).get("audit") or {}).get("ran") is False
        said["counts"] = {k: counts.get(k) for k in ("readings", "backed", "unbacked", "failed", "audited",
                                                     "not_audited", "of_the_slice_step")}
        said["counted"] = exit_code == 1 and said["counts"] == {
            "readings": 9, "backed": 2, "unbacked": 7, "audited": 1, "not_audited": 1, "of_the_slice_step": 1,
            "failed": {"blobs": 2, "held": 2, "slice": 1, "judged": 2, "audit": 0}}
        not_named, out2, _ = run(at, "sha256:" + "c" * 64)
        other_code, out3, _ = run(at, envelope.named(other_body))
        odd_code, out4, _ = run(at, odd_name)
        said["refused"] = [not_named, other_code, odd_code]
        said["refusals"] = not_named == 2 and other_code == 2 and "hashes to its name" in out2[-1].get("refused", "") \
            and "reduction" in out3[-1].get("refused", "") and odd_code == 2 \
            and "not an object" in out4[-1].get("refused", "")
        ok = all(said[k] for k in ("each", "not_its", "broken", "audit", "counted", "refusals"))
        if not ok:
            said["stderr"] = err
    finally:
        if served:
            served.shutdown()
            served.server_close()
        archive.shutdown()
        archive.server_close()
    print(json.dumps({"passed": ok, "code": names, "seconds": round(time.time() - t0, 1), **said}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
