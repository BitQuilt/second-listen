"""Says of every reading of the new kind on a problem's record whether it is backed by the three blobs it names.

    python3 tools/backed.py <tracker> <problem> [--archive <base>] [--mirror] [--draws N --salt-from-log]

A tracker's door holds a reading to its schema's shape and no more, so an answer can name blobs that are kept
nowhere, or a product the judge reads another way. This reads, from the tracker alone, the problem's body held to
its name (GET /p/<hash>, as slice/envelope.py reads it), its state (GET /p/<hash>/state), its log as the tracker
received it (GET /p/<hash>/events, page after page, at most LOG_PAGES pages, LOG_LINES lines and LOG_SECONDS
seconds) and the blobs each reading names (GET /b/<hash>). A problem is of the new kind where a piece's schema names
a reduction, the field `reduce`, as tools/pattern.py --reading writes it. Each reveal on such a piece is a reading.

What "backed" means here, and no more: the blobs are there, hash to their names, hold together, are of the slice
the piece asks for, and judge to the answer on the record. Each reading is backed where all of this holds:

    blobs     the product, the source and the fast product it names are all at the tracker, and their bytes hash
              to the names
    held      the pair holds together, as audit/audit.py's held_together says: the source is of its cadence as the
              local manifest lays it out with the cadences the problem carries, the product was made by this copy's
              reduction, the two name one slice's samples, and the product's tables hold together; and the fast
              product unpacks whole, was made by this copy's fast reduction, names the product, and has its samples,
              its channels and its heads
    slice     the source is the slice the piece asks for, the row of the problem's data its name gives, and the
              answer names the source's samples
    judged    this copy's judge over the product and fast judge over the fast product, made into an answer as
              reading.py's `made` makes one, with the names of the code, the samples and the three blobs, is the
              answer on the record field for field
    audit     with --draws, audit/audit.py's audit of that many windows against the archive, and every event the
              judge reports checked in full, with the hits left without their windows as the audit picks them. Its
              salt is the hash of the first line of the problem's log received after the reading's reveal and signed
              by another key, as the tracker serves that line and its hash, and the output says which line it was.
              So, where the tracker is honest, the maker did not know the salt when its reading went on the record,
              and could have a say in it only with a second key of its own posting that line. A backed reading with
              no such line yet is not audited, is counted as not audited, and does not change the exit. The audit
              reads the cadence's own archive, and a copy only with --archive and --mirror.

The checks run in that order, and a reading that fails one is checked no further. A reading whose blobs or answer
make the checks fail in any other way fails the check it was in, with the error's type and message. A reveal on a
piece whose schema names no reduction, a reading of the slice step, is counted and passed by. It refuses, with exit
2, a problem whose body does not hash to its name, one whose schema names another reduction, judge, fast reduction
or fast judge than this copy's, since this copy cannot make that answer (fetch the copy that can), and a state or a
log that is not laid out as a tracker's.

It prints a line of JSON for each reading of the new kind, in the order of the log, then one line with the counts.
Each reading's line names its piece, its key, its line of the log and the slice, says `backed`, and where it is not,
`failed` names the check and `why` says what was found. It ends with 0 where every reading of the new kind is backed
and each audit that ran agreed, and with 1 where one is not.

What it does not show. It does not check a signature or the chain: who signed a line, and each line's hash, are the
tracker's word, and BitQuilt's own verify script is what checks them. So a hostile tracker can say another key made
a reading, and with --draws it serves the line hash the salt is made of. That the key that signed a reading read
the slice: a product is public once it is revealed, so a copy of another key's reading is backed here as well.
Which piece a hash is: the piece's name is the tracker's state's word. A tracker that serves another blob than its
name cannot mislead this.

It posts nothing. It reads the tracker and, with --draws, the archive, and nothing else. The local manifest is
MANIFEST.json, or the file SECOND_LISTEN_MANIFEST names, as slice/work.py reads it.
"""
import hashlib
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "audit"))
sys.path.insert(0, os.path.join(ROOT, "slice"))
import reading  # noqa: E402

reading.loaded()  # the reduction, the judge and the source, before the audit loads them by the same names
import audit as audits  # noqa: E402
import envelope  # noqa: E402
import fetch  # noqa: E402

NAME = re.compile(r"^sha256:[0-9a-f]{64}$")
BLOBS = reading.BLOBS  # the product, the source and the fast product
LOG_MOST = 32 * 1024 * 1024  # the most bytes read of one page of a log, as slice/work.py reads a state
LOG_PAGES = 10000  # the most pages of a log read
LOG_LINES = 1000000  # the most lines of a log read
LOG_SECONDS = 1800  # the most seconds spent reading a log
CHECKS = ("blobs", "held", "slice", "judged", "audit")
CODE = ("reduce", "judge", "fast_reduce", "fast_judge")  # the fields a piece's schema names this copy's code by
WORDS = {"reduce": "reduction", "judge": "judge", "fast_reduce": "fast reduction", "fast_judge": "fast judge"}


class Refused(Exception):
    """Nothing can be said of the problem's readings: the sentence says why."""


def taken(base, path, most=envelope.MOST):
    """The bytes a tracker answers a path with, within the bound and with no redirect, as slice/envelope.py reads."""
    return envelope.taken(f"{base}{path}", context=fetch.trusted(), most=most)


def log_of(base, problem):
    """The problem's log as the tracker received it, every page: each line with its seq, its hash and its event.
    Refused where a line is not an object, or where the log runs past LOG_PAGES pages, LOG_LINES lines or
    LOG_SECONDS seconds."""
    lines, since, t0 = [], 0, time.time()
    for _ in range(LOG_PAGES):
        page = [json.loads(t) for t in taken(base, f"/p/{problem}/events?since={since}", LOG_MOST).decode().split("\n")
                if t.strip()]
        if not all(isinstance(line, dict) for line in page):
            raise Refused("the tracker's log holds a line that is not an object")
        page = [line for line in page if type(line.get("seq")) is int and line["seq"] > since]
        if not page:
            return lines
        lines += page
        since = max(line["seq"] for line in page)
        if len(lines) > LOG_LINES or time.time() - t0 > LOG_SECONDS:
            break
    raise Refused(f"the tracker's log runs past {LOG_PAGES} pages, {LOG_LINES} lines or {LOG_SECONDS} seconds")


def asked_name(made, field):
    """The one name a piece's schema takes in a field, or None where it names none or several (slice/work.py)."""
    named = (((made.get("schema") or {}).get("properties") or {}).get(field) or {}).get("enum") or []
    return named[0] if len(named) == 1 else None


def blob(base, named):
    """A blob's bytes from the tracker where they hash to its name, else the sentence that says why not."""
    if not isinstance(named, str) or not NAME.match(named):
        return None, f"{str(named)[:80]!r} is not the name of a blob"
    try:
        data = taken(base, f"/b/{named}")
    except (OSError, ValueError) as e:
        return None, f"{named} is not at the tracker: {str(e)[:120]}"
    if "sha256:" + hashlib.sha256(data).hexdigest() != named:
        return None, f"the tracker's bytes for {named} hash to another name"
    return data, None


def problem_of(base, problem):
    """What the checks need of a problem: its body, the rows of each family that names a reduction, the manifest with
    the cadences it carries, and the name of each piece by its hash, from the state."""
    body = envelope.read(base, problem, context=fetch.trusted())
    if body is None:
        raise Refused(f"the tracker gives no body for {problem} that hashes to its name")

    def carried(field):
        named = (body.get("data") or {}).get(field)
        data, why = blob(base, named) if named else (None, None)
        if why:
            raise Refused(f"the problem's data {field}: {why}")
        return json.loads(data) if data else []

    families, code = {}, reading.names()
    for key, made in (body.get("pieces") or {}).items():
        if not (isinstance(made, dict) and key.endswith("/*") and asked_name(made, "reduce")):
            continue
        for field in CODE:
            if asked_name(made, field) != code[field]:
                raise Refused(f"the problem's pieces {key} take the {WORDS[field]} {asked_name(made, field)} and this "
                              f"copy's is {code[field]}, so this copy cannot make their answers. Fetch the copy that "
                              "can.")
        families[key[:-2]] = carried(next(iter((made.get("data") or {"": None}).values())))
    path = os.environ.get("SECOND_LISTEN_MANIFEST") or os.path.join(ROOT, "MANIFEST.json")
    with open(path, encoding="utf-8") as f:
        manifest = json.load(f)
    theirs = {c["name"]: {k: v for k, v in c.items() if k != "name"} for c in carried("cadences")} if families else {}
    manifest["cadences"] = {**manifest.get("cadences", {}), **theirs}
    state = json.loads(taken(base, f"/p/{problem}/state", LOG_MOST))
    if not isinstance(state, dict) or not isinstance(state.get("pieces", []), list):
        raise Refused("the tracker's state is not an object with a list of pieces")
    names = {p.get("hash"): p.get("name") for p in state.get("pieces", []) if isinstance(p, dict)
             and isinstance(p.get("hash"), str) and isinstance(p.get("name"), str)}
    return families, manifest, names


def salt_of(lines, at, key):
    """The first line received after line `at` and signed by another key than `key`, or None where there is none."""
    def signer(line):
        return str(line["event"].get("key", "")).lower() if isinstance(line.get("event"), dict) else ""

    return next((line for line in lines if line["seq"] > at and signer(line) != key), None)


def fast_held(fast, header, said):
    """The fast product's header and tables, where it unpacks whole, was made by this copy's fast reduction and is
    of the product beside it: it names the product, and has its samples, its channels and its heads. Else the
    sentence that says why not."""
    code = reading.loaded()
    try:
        fast_header, fast_tables = code["packed"].unpack(fast)
    except ValueError as e:
        return None, None, f"the fast product does not unpack: {e}"
    if fast_header.get("reduction") != code["names"]["fast_reduce"]:
        return None, None, (f"the fast product was made by fast reduction {fast_header.get('reduction')!r} and this "
                            f"copy's is {code['names']['fast_reduce']}")
    if fast_header.get("product") != code["packed"].name(said["product_bytes"]):
        return None, None, f"the fast product names the product {fast_header.get('product')!r}, not this one"
    if (fast_header.get("meta") or {}).get("samples") != said["samples"]:
        return None, None, "the fast product is of other samples than the source"
    if fast_header.get("channels") != header["channels"] or fast_header.get("heads") != header["heads"]:
        return None, None, "the fast product's channels or heads are not the product's"
    return fast_header, fast_tables, None


def checked(base, ret, asks, manifest, audit_with=None):
    """One reading held to its blobs, its slice and the judges, and audited where `audit_with` says how: a dict with
    `failed` the check it failed and `why`, or `failed` None. Anything the blobs or the answer make go wrong fails
    the reading in the check it was in, with the error's type and message, and stops no other reading."""
    stage = ["judged"]
    try:
        return checks(base, ret, asks, manifest, audit_with, stage)
    except Exception as e:  # a hostile blob or answer: this reading fails, and the others are still checked
        return {"failed": stage[0], "why": f"{type(e).__name__}: {str(e)[:300]}"}


def checks(base, ret, asks, manifest, audit_with, stage):
    """The checks of `checked`, in order, each named in stage[0] while it runs."""
    if not isinstance(ret, dict):
        return {"failed": "judged", "why": "the reading is no answer of fields"}
    got = {}
    stage[0] = "blobs"
    for what in BLOBS:
        got[what], why = blob(base, ret.get(what))
        if why:
            return {"failed": "blobs", "why": f"the {what}: {why}"}
    stage[0] = "held"
    try:
        header, tables, said = audits.held_together(got["product"], got["source"], manifest)
    except (audits.Refused, audits.sources.Refused) as e:
        return {"failed": "held", "why": str(e)}
    fast_header, fast_tables, why = fast_held(got["fast_product"], header, {**said, "product_bytes": got["product"]})
    if why:
        return {"failed": "held", "why": why}
    stage[0] = "slice"
    if [said["cadence"], said["slice"]] != list(asks):
        return {"failed": "slice", "why": f"the source is slice {said['slice']} of {said['cadence']}, and the piece "
                                          f"asks for slice {asks[1]} of {asks[0]}"}
    if ret.get("samples") != said["samples"]:
        return {"failed": "slice", "why": f"the answer names the samples {ret.get('samples')} and the source is of "
                                          f"{said['samples']}"}
    stage[0] = "judged"
    code = reading.loaded()
    try:  # as reading.py's `made` judges a product, with its size
        judged = code["judge"].judge(header, tables, size=len(got["product"]))
    except ValueError as e:
        return {"failed": "judged", "why": f"the judge gives no answer for this product: {e}"}
    try:  # and the fast product, with its size
        fast_judged = code["fast_judge"].fast_judge(fast_header, fast_tables, size=len(got["fast_product"]))
    except ValueError as e:
        return {"failed": "judged", "why": f"the fast judge gives no answer for this fast product: {e}"}
    head = next(h for h in fast_header["heads"] if h["on"])
    made = {**reading.names(), "samples": said["samples"], **{what: ret[what] for what in BLOBS},
            **reading.said(judged), **reading.fast_said(fast_judged, judged, head)}
    unlike = sorted(k for k in set(made) | set(ret) if ret.get(k, ...) != made.get(k, ...))
    if unlike:
        return {"failed": "judged", "why": "the judge over the product does not give the answer on the record in "
                                           + ", ".join(unlike), "unlike": unlike,
                "judged": {k: made.get(k) for k in unlike}}
    out = {"failed": None, "events": made["events"]}
    if audit_with:
        stage[0] = "audit"
        try:
            ran = audits.audit(got["product"], got["source"], audit_with["archive"], audit_with["draws"],
                               audit_with["salt"], (), None, audit_with["mirror"], manifest, audit_with["salt_from"])
        except (audits.Refused, audits.sources.Refused) as e:
            return {**out, "failed": "audit", "why": f"the audit refused the pair: {e}"}
        out["audit"] = {k: ran.get(k) for k in ("salt", "salt_from", "read_from", "mirror", "draws", "agreed",
                                                "hits_checked", "hits_agreed", "first_difference", "all_agreed",
                                                "bytes", "seconds")}
        if not ran["all_agreed"]:
            return {**out, "failed": "audit", "why": "the archive's bytes do not give what the product says where "
                                                     "the audit looked", "first_difference": ran["first_difference"]}
    return out


def backed(base, problem, archive=None, draws=None, mirror=False, say=print):
    """Each reading of the new kind on the problem's record checked and said, then the counts, which it returns."""
    base = base.rstrip("/")
    families, manifest, names = problem_of(base, problem)
    lines = log_of(base, problem)
    counts = {"readings": 0, "backed": 0, "unbacked": 0, "failed": {c: 0 for c in CHECKS}, "audited": 0,
              "not_audited": 0, "of_the_slice_step": 0}
    for line in lines:
        event = line.get("event") if isinstance(line.get("event"), dict) else {}
        if event.get("type") != "reveal":
            continue
        name = (names.get(event["piece"]) if isinstance(event.get("piece"), str) else None) or ""
        family, _, n = name.rpartition("/")
        rows = families.get(family)
        if rows is None:
            counts["of_the_slice_step"] += 1
            continue
        counts["readings"] += 1
        key = str(event.get("key", "")).lower()
        said = {"piece": name, "hash": event.get("piece"), "key": key, "line": line["seq"]}
        try:
            row = rows[int(n) - 1] if int(n) >= 1 else None
            asks = (str(row["cadence"]), int(row["number"]))
        except (ValueError, TypeError, KeyError, IndexError):
            asks = None
        said["slice"] = list(asks) if asks else None
        how = None
        if draws and asks:
            after = salt_of(lines, line["seq"], key)
            if after is None:
                said["audit"] = {"ran": False, "why": "no line signed by another key was received after this reveal"}
            else:
                how = {"archive": archive, "draws": draws, "mirror": mirror, "salt": str(after.get("hash")),
                       "salt_from": f"the hash of line {after['seq']} of the problem's log as the tracker serves it, "
                                    f"the first received after the reveal at line {line['seq']} and signed by another "
                                    "key as the tracker says"}
        if asks is None:
            result = {"failed": "slice", "why": f"the piece {name!r} names no slice of the problem's data"}
        else:
            body = event.get("body") if isinstance(event.get("body"), dict) else {}
            result = checked(base, body.get("return"), asks, manifest, how)
        said.update(result)
        said["backed"] = result["failed"] is None
        counts["backed" if said["backed"] else "unbacked"] += 1
        if result["failed"]:
            counts["failed"][result["failed"]] += 1
        if "audit" in result:
            counts["audited"] += 1
        elif draws and said["backed"]:
            counts["not_audited"] += 1  # backed as far as the record goes, with no line yet to salt its audit
        say(json.dumps(said))
    counts = {"tracker": base, "problem": problem, "new_kind": bool(families), **counts, **reading.names(),
              "who_read": "unchecked: a product is public once revealed, so nothing here shows that the key that "
                          "signed a reading read the slice",
              "who_signed": "the tracker's word: no signature and no line's hash is checked here, so a hostile "
                            "tracker can say another key made a reading; BitQuilt's verify script checks them"}
    say(json.dumps(counts))
    return counts


def main(argv):
    opts, flags, rest, i = {"--archive": None, "--draws": None}, [], [], 0
    while i < len(argv):
        if argv[i] in opts and i + 1 < len(argv):
            opts[argv[i]] = argv[i + 1]
            i += 2
        else:
            (flags if argv[i] in ("--mirror", "--salt-from-log") else rest).append(argv[i])
            i += 1
    draws = opts["--draws"]
    if len(rest) != 2 or any(a.startswith("--") for a in rest) or (draws is not None and not draws.isdigit()) \
            or bool(draws) != ("--salt-from-log" in flags):
        raise SystemExit(__doc__)
    try:
        counts = backed(rest[0], rest[1], opts["--archive"], int(draws) if draws else None, "--mirror" in flags)
    except (Refused, OSError, ValueError) as e:
        print(json.dumps({"refused": str(e)}))
        return 2
    except (TypeError, KeyError, AttributeError, IndexError) as e:  # a body, a state or data not laid out as asked
        why = f"the tracker's answers are not laid out as a problem's: {type(e).__name__}: {e}"
        print(json.dumps({"refused": why}))
        return 2
    return 0 if counts["unbacked"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
