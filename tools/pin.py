"""Pins a search that made its square: the accepted patch, read from the tracker's record, applied to this
repository, and the search copied to checks/pinned/, so the next search is held to it and, for steady, the slice step
runs it.

    python3 tools/pin.py <tracker address> <problem of searches> <kind> [--anyway]

The patch is the one two runners of unrelated keys passed the check on, as the tracker's state calls the piece
accepted. Its text is the reveal's, or the blob's its hash names. Without --anyway it pins only where the owner's hidden
test passed on the patch (QX-26). It changes the working tree and commits nothing: the change is looked over and
committed, and the next version of the problem of searches is published at that commit (tools/searches.py --prev).

A pinned search has its own noise, and the slice step's SEEN is measured on it: after a pin,
`python3 slice/kept_test.py --noise` says whether SEEN still fits the search, and `python3 slice/kept_test.py`
whether the slice step still keeps planted lines of every kind across a cadence.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def lines(tracker, problem):
    """The problem's log as the tracker holds it, every page: a page holds 500 lines, and the x-quilt-next-since header
    says where the next one starts, as Quilt's resolver reads it."""
    since = 0
    while True:
        with urllib.request.urlopen(f"{tracker}p/{problem}/events?since={since}", timeout=60) as r:
            page = r.read().decode()
            after = r.headers.get("x-quilt-next-since")
        for line in page.splitlines():
            if line.strip():
                yield json.loads(line)
        if not after:
            return
        since = int(after)


def digest(ret):
    """The hash a run names a return by: sha256 over the return's canonical JSON (RFC 8785), which for a return of
    one string field is the field's name and its JSON string, with no space."""
    if set(ret) != {"patch"} or not isinstance(ret["patch"], str):
        return None
    text = '{"patch":' + json.dumps(ret["patch"], ensure_ascii=False) + "}"
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def main(argv):
    tracker, problem, kind = argv[0].rstrip("/") + "/", argv[1], argv[2]
    state = json.loads(get(f"{tracker}p/{problem}/state"))
    piece = next((p for p in state["pieces"] if p["name"] == kind), None)
    if piece is None:
        print(f"no piece named {kind} on that problem", file=sys.stderr)
        return 2
    if piece["state"] not in ("accepted", "accepted_provisional"):
        print(f"{kind} is {piece['state']}, not accepted", file=sys.stderr)
        return 1
    if piece.get("hidden_test") != "passed" and "--anyway" not in argv:
        print(f"the owner's hidden test on {kind} is {piece.get('hidden_test') or 'not revealed'}; --anyway pins it "
              "all the same", file=sys.stderr)
        return 1
    reveals, runs = {}, {}
    for e in lines(tracker, problem):
        e = e.get("event", e)
        if e.get("piece") != piece["hash"]:
            continue
        if e["type"] == "reveal" and isinstance(e["body"].get("return"), dict):
            d = digest(e["body"]["return"])
            if d:
                reveals[d] = e["body"]["return"]["patch"]
        if e["type"] == "run" and e["body"].get("exit") == 0:
            runs.setdefault(e["body"]["digest"], set()).add(e["key"])
    passed = [d for d, keys in runs.items() if len(keys) >= 2 and d in reveals]
    if len(passed) != 1:
        print(f"{len(passed)} patches on {kind} passed two runs; one is pinned", file=sys.stderr)
        return 1
    patch = reveals[passed[0]]
    if patch.startswith("sha256:") and len(patch) == 71:
        patch = get(f"{tracker}b/{patch}").decode("utf-8")
    touched = sorted({line[6:] for line in patch.splitlines() if line.startswith("+++ b/")})
    if touched != [f"search/{kind}.py"]:
        print(f"the patch changes {', '.join(touched) or 'nothing'}, not search/{kind}.py alone", file=sys.stderr)
        return 1
    with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False) as f:
        f.write(patch if patch.endswith("\n") else patch + "\n")
    try:
        subprocess.run(["git", "apply", f.name], cwd=ROOT, check=True)
    finally:
        os.remove(f.name)
    shutil.copyfile(os.path.join(ROOT, "search", f"{kind}.py"), os.path.join(ROOT, "checks", "pinned", f"{kind}.py"))
    print(json.dumps({"pinned": kind, "digest": passed[0], "runners": sorted(runs[passed[0]]),
                      "hidden_test": piece.get("hidden_test"),
                      "changed": [f"search/{kind}.py", f"checks/pinned/{kind}.py"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
