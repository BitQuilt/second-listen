"""A third party's check of a problem of the new reading, with nothing but a tracker and a copy of the archive.

    python3 harness/loop-check.py <tracker> <problem> [--archive <base>] [--draws N] [--keep <folder>]

It asks the tracker alone: the problem's state (GET /p/<hash>/state), its events as the tracker received them
(GET /p/<hash>/events) and blobs by their names (GET /b/<hash>). For each piece it says:

    readings   how many keys revealed a reading, `same`: whether they are the same field for field, and the answer
    blind      whether every commit on the piece was received before its first reveal (QX-28): a reading was sealed
               until its partner's was bound, so neither machine read the other's answer first
    blobs      the product and the source each reading names, fetched from the tracker: there, the bytes hash to the
               name, and at most 1,000,000 bytes; `one` where every reading names the same two blobs
    judged     judge/judge.py run on the product as fetched: `same` where its events and counts, told as reading.py
               tells them, are the answer's own; `samples_same` where the product and the source name the answer's
               samples; `bound` where the product names the answer's source and the answer's reduction
    audit      audit/audit.py on the two blobs as fetched, where --archive names a copy of the archive: N windows
               drawn (4 unless --draws says) with the hash of the tracker's last line as the salt, each recomputed
               from the archive's own bytes; its one line of JSON as it printed it

The judging reads no network and the audit reads only the archive. It prints one line of JSON and ends with 0 where
every piece has two readings that are the same and blind, both blobs are there under their names, the judge gives the
answer, and each audit that ran agreed. --keep names a folder to keep the fetched blobs in.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import reading  # noqa: E402

BLOBS = ("product", "source")
LIMIT = 1000000


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def main(argv):
    base, problem = argv[0].rstrip("/"), argv[1]
    archive = argv[argv.index("--archive") + 1] if "--archive" in argv else None
    draws = argv[argv.index("--draws") + 1] if "--draws" in argv else "4"
    folder = argv[argv.index("--keep") + 1] if "--keep" in argv else tempfile.mkdtemp(prefix="loop-check-")
    os.makedirs(folder, exist_ok=True)
    code = reading.loaded()
    state = json.loads(get(f"{base}/p/{problem}/state"))
    lines = [json.loads(line) for line in get(f"{base}/p/{problem}/events?since=0").decode().splitlines() if line]
    salt = lines[-1]["hash"]
    pieces, ok = [], True
    for p in state["pieces"]:
        mine = [line for line in lines if line["event"].get("piece") == p["hash"]]
        kinds = [line["event"]["type"] for line in mine]
        reveals = {line["event"]["key"]: line["event"]["body"]["return"] for line in mine
                   if line["event"]["type"] == "reveal"}
        answers = list(reveals.values())
        said = {"name": p["name"], "state": p["state"], "readings": len(reveals), "keys": sorted(reveals),
                "answer": answers[0] if answers else None,
                "state_readings": len(p.get("readings") or []), "still_sealed": int(p.get("sealed") or 0),
                "events_in_order": kinds,
                "same": len(answers) >= 2 and all(a == answers[0] for a in answers),
                "blind": "reveal" in kinds and kinds.count("commit") >= 2 and
                         "commit" not in kinds[kinds.index("reveal"):]}
        blobs, one = {}, len({(a.get("product"), a.get("source")) for a in answers}) == 1
        for what in BLOBS:
            for named in sorted({a[what] for a in answers}):
                try:
                    data = get(f"{base}/b/{named}")
                except OSError as e:
                    blobs[named] = {"what": what, "there": False, "why": str(e)[:100]}
                    continue
                path = os.path.join(folder, named.split(":")[1] + "." + what)
                with open(path, "wb") as f:
                    f.write(data)
                blobs[named] = {"what": what, "there": True, "bytes": len(data), "path": path,
                                "named": "sha256:" + hashlib.sha256(data).hexdigest() == named and len(data) <= LIMIT}
        said["blobs"] = {"one": one, "all": [{"name": k, **{x: y for x, y in v.items() if x != "path"}}
                                             for k, v in blobs.items()]}
        said["judged"], said["audit"] = None, None
        if answers and all(b["there"] and b["named"] for b in blobs.values()) and blobs:
            a = answers[0]
            with open(blobs[a["product"]]["path"], "rb") as f:
                product = f.read()
            with open(blobs[a["source"]]["path"], "rb") as f:
                source = f.read()
            header, tables = code["packed"].unpack(product)
            judged = reading.said(code["judge"].judge(header, tables))
            unlike = [k for k, v in judged.items() if a.get(k) != v]
            where, meta = code["packed"].unpack(source)[0], header.get("meta") or {}
            said["judged"] = {"same": not unlike, "unlike": unlike, "events": judged["events"],
                              "frequencies_mhz": judged["frequencies_mhz"], "hits": judged["hits"],
                              "planted_found": judged["planted_found"], "judge": code["names"]["judge"],
                              "answer_judge": a.get("judge"), "slice": where.get("slice"),
                              "samples_same": where.get("samples") == a.get("samples") == meta.get("samples"),
                              # The product names the samples it was made of, and the source is the blob the
                              # answer names that holds those samples: the two are bound through the samples.
                              "bound": meta.get("samples") == where.get("samples") == a.get("samples") and
                                       code["packed"].name(source) == a.get("source") and
                                       header.get("reduction") == a.get("reduce")}
            if archive and os.path.exists(os.path.join(ROOT, "audit", "audit.py")):
                ran = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "audit", "audit.py"),
                                      blobs[a["product"]]["path"], blobs[a["source"]]["path"], "--archive", archive,
                                      "--draws", draws, "--salt", salt, "--mirror"], capture_output=True, text=True)
                try:
                    said["audit"] = {"exit": ran.returncode, **json.loads(ran.stdout.strip().splitlines()[-1])}
                except (ValueError, IndexError):
                    said["audit"] = {"exit": ran.returncode, "said": (ran.stderr or ran.stdout)[-400:]}
        good = (said["readings"] >= 2 and said["same"] and said["blind"] and one and
                bool(said["judged"]) and said["judged"]["same"] and said["judged"]["samples_same"] and
                said["judged"]["bound"] and
                (said["audit"] is None or said["audit"]["exit"] == 0))
        said["held"] = good
        ok = ok and good
        pieces.append(said)
    print(json.dumps({"held": ok and bool(pieces), "tracker": base, "problem": problem, "salt": salt,
                      "audited": bool(archive), "pieces": pieces}))
    return 0 if ok and pieces else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
