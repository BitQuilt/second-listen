"""The loop a volunteer's machine runs: it asks Quilt for a slice, reads which slice from the piece's brief, fetches
and searches it, and hands the answer back sealed to the piece it was handed for, then asks for the next.

    python3 slice/work.py <quilt executable> <problem> [--max N] [--hold MINUTES] [--partner]

Quilt's environment, QUILT_HOME and QUILT_TRACKERS, is passed on as it is. The loop stops after N slices, ten unless
--max says, when Quilt hands nothing more for this key, or at an error that does not pass, which it prints; --max 0
reads for as long as slices are left. Its first line says what it is about to do, and each slice reads some 300 MB
from the archive. It prints a line when a slice is handed over, when it is read and when its answer is sealed, so a
log that has gone a few minutes without a line is a slice being searched. An answer always goes back to the piece
it was asked for, so a reading cannot land on another slice. An answer the tracker refuses, because the slice's
readings are in from other machines, is said and the loop goes on to the next slice; a tracker that does not answer
is asked again each half minute for up to ten minutes, so the loop rides out a restart. What a tracker serves
is read within a bound and from the tracker alone, as envelope.py says: a redirect is followed nowhere.

With --partner the loop reads only a slice another machine has read or sealed and that still wants its second
reading, and waits where there is none: it is how a machine that is always on, as the maintainers' is, gives each
volunteer's slice its partner within minutes, while the volunteer's answer is still sealed, and reads no slice of
its own accord. It asks the tracker for the problem's state each half minute and takes a slice only when one waits.
It asks Quilt for no slice, since Quilt hands a slice whose first reading is already open after every slice nobody
has touched: it reads what the slice is from the problem's own body and posts its reading to that slice, claiming
nothing, and where a second machine takes the slice meanwhile it posts none.

A reading is a program's work, whichever AI set the machine up, so the loop signs each answer as the slice step:
QUILT_MODEL is set to second-listen/slice-step for what it posts, and the record does not say an AI read a slice.

A problem of slices takes answers from one step alone, the code its schema names. Before a slice is fetched the loop
holds its own code to that name, and where they differ it hands the slice back and stops, saying so: this copy of
the repository is older or newer than the one the problem asks for.

A problem may ask for the new reading instead: its schema then names a reduction, as the field `reduce`, and
may name a judge. The loop reads that from the problem's own body, holds this copy's reduction and judge to the
names before a slice is fetched, as it holds its step, and makes the answer with reading.py at the repository's
root. Before the first slice of such a problem is read, the loop runs reading.py's self test, once a run: a machine
whose numbers are not the others' hands back the slice in hand, says the self test's sentence and stops, and a
partner, which holds no slice, stops the same way.

That answer names three blobs, the slice's product, its source and its fast product, by the hash of their bytes,
and the problem's schema names the fast search's reduction and judge beside the others. The loop puts each blob at
every tracker Quilt is told of (PUT <tracker>/b/<hash>), reads it back from the first tracker that gives it, holds
it to its name, and only then seals the answer. So no answer is sealed whose product no tracker Quilt is told of
gives; with several trackers one that keeps it is enough, and Quilt may post the answer to another of them. A
tracker that answers a put with 400, 404 or 413 has refused the blob and is not asked again. One that does not
answer, or answers anything else, a 408, a 429 or a 502 among them, is asked again each half minute for up to ten
minutes, as Quilt is. A blob no tracker gives back is said, with each tracker's word, and the slice is handed back
as one that could not be read is.

Before the first put the loop keeps the answer and its blobs in a folder of their own under Quilt's home,
<QUILT_HOME>/second-listen/kept/, where the home is QUILT_HOME or, as Quilt finds it, quilt under XDG_CONFIG_HOME
or ~/.config. A loop handed a slice it has kept, by the same code and the same cadence, puts the kept blobs and
seals the kept answer without reading the slice again, so a reading whose blobs could not be put is not lost. The
folder is removed once the answer is sealed, the door refuses it, or a partner finds the slice taken; a blob the
trackers refuse stays kept, so the slice is not read again for the same refusal.

A problem whose schema names no reduction is read as before, by the slice step: nothing of the new reading is
loaded for it, and nothing is kept.

It reads a slice only for a problem owned by the key MANIFEST.json names as `owner`, since anyone may publish a
problem under any name: a slice of another key's problem is handed back unread and the loop stops. Whose a problem is
it reads from the problem's own body, which it asks a tracker for and holds to the hash that names the problem
(envelope.py), since Quilt hands a piece with its owner's name where the key has taken one, and a name is no key.
SECOND_LISTEN_OWNER names another key, for a tracker of one's own. A problem carries its cadences, the six recordings
of each by name, so a star published after this copy was fetched is read without a new copy: the loop takes the hash
of the problem's cadences from that body, holds what a tracker gives to it, and hands it to the fetch, which goes for
the bytes only to an archive this copy's own manifest allows.

Each answer is sealed (QX-28): Quilt posts its commit, which binds the answer and says nothing of it, and keeps the
answer until a second machine has committed on the slice, so neither reads the other's answer first. Quilt reveals
what is due before it hands out the next slice. When Quilt has nothing for this key, the loop does not stop at once:
another machine may hold the last slices for a minute, or have sealed one that waits for a partner. It asks again
every half minute, revealing what is due, until MINUTES pass with no slice handed (10 unless --hold says). A loop
that has read its slices waits up to five minutes for a second machine to seal each reading it still holds sealed,
so that the last slices are read blind as the first were, and then reveals what it still holds, so no reading is
lost when this machine leaves.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import envelope  # noqa: E402
import run  # noqa: E402

ASKS = re.compile(r"(?:slice/run|reading)\.py (\S+) (\d+)")


PASSING = ("ECONNREFUSED", "fetch failed", "timed out", "No answer", "no resolver answered", "socket hang up")
# Who a reading is signed as: the program that made it, not the AI that set the machine up.
AS = "second-listen/slice-step"
MOST = 10
# The minutes a loop that has read its slices waits for a second machine to seal each it still holds sealed.
PAIR = 5
# The minutes a partner leaves alone a slice it could not read.
LEFT = 30
# The most bytes read of a problem's state or of a search: a state lists every piece with each of its readings, so it
# outgrows a blob's bound. EXPANDED_MAX in BitQuilt's tracker, the most a problem's pieces come to laid out.
STATE_MOST = 32 * 1024 * 1024
# What a tracker answers a put with where it refuses the blob. Any other error is a tracker that has not answered.
REFUSES = (400, 404, 413)


def quilt(exe, *args, timeout=900):
    """Quilt once, asked again each half minute for up to ten minutes while the tracker does not answer."""
    for attempt in range(21):
        p = subprocess.run([exe, *args], capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, "QUILT_MODEL": AS})
        out, err = p.stdout.strip(), p.stderr.strip()
        if p.returncode == 0 or not any(s in (err or out) for s in PASSING) or attempt == 20:
            return p.returncode, out, err
        time.sleep(30)


def option(argv, name, default):
    return int(argv[argv.index(name) + 1]) if name in argv else default


def reveal(exe, *flags, timeout=300):
    """What this home holds, revealed where due, or all of it with --all; the number still held, or None on a fault."""
    code, out, err = quilt(exe, "reveal", *flags, timeout=timeout)
    try:
        report = json.loads(out)
    except ValueError:
        print(f"quilt reveal: {(err or out)[:400]}", flush=True)
        return None
    for r in report.get("opened", []):
        print(f"revealed {r['name']}: {r['standing']}", flush=True)
    for r in report.get("gone", []):
        print(f"let go {r['name']}: {r.get('why') or r['standing']}", flush=True)
    return len(report.get("waiting", []))


def board(exe):
    """The board's page for this machine's key, where the manifest names the site and Quilt says the key's address."""
    try:
        site = local_manifest().get("site")
        code, out, err = quilt(exe, "me", timeout=60)
        key = re.search(r"0x[0-9a-fA-F]{40}", out or "")
        return f"{site.rstrip('/')}/board?key={key.group(0)}" if site and key else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def local_manifest():
    with open(os.environ.get("SECOND_LISTEN_MANIFEST") or os.path.join(HERE, "..", "MANIFEST.json")) as f:
        return json.load(f)


def trackers():
    return [t.strip().rstrip("/") for t in os.environ.get("QUILT_TRACKERS", "").split(",") if t.strip()]


def body_of(problem):
    """A problem's own body, from the first tracker Quilt is told of that serves one that hashes to the problem's
    name (envelope.py); None where none does. Its owner is a key's address, and what it carries is named by hash."""
    sys.path.insert(0, HERE)
    import fetch

    for base in trackers():
        body = envelope.read(base, problem, context=fetch.trusted())
        if body is not None:
            return body
    return None


def blob_of(named, most=envelope.MOST):
    """A blob's bytes from the first tracker Quilt is told of that gives the bytes its hash names; None where none
    does. At most `most` bytes are taken from a tracker, and one that gives more or redirects gives nothing."""
    sys.path.insert(0, HERE)
    import fetch

    for base in trackers():
        try:
            blob = envelope.taken(f"{base}/b/{named}", context=fetch.trusted(), most=most)
            if "sha256:" + hashlib.sha256(blob).hexdigest() == named:
                return blob
        except (OSError, ValueError):
            continue
    return None


def carried(body):
    """The cadences a problem carries, by name, held to the hash the problem's body names them by; none where the
    problem carries none or no tracker gives them."""
    named = ((body or {}).get("data") or {}).get("cadences")
    try:
        return {c["name"]: c for c in json.loads(blob_of(named))} if named else {}
    except (ValueError, KeyError, TypeError):
        return {}


def asked_of(body, name):
    """What a piece asks, read from the problem's own body and the rows it carries, with no word from Quilt: the
    cadence, the slice's number, the one step its schema takes, and the names of the new reading where it asks for
    that (`asked_new`). Piece n of a family takes row n of the list the family names, as BitQuilt's core lays a
    family out. None where the body has no such slice."""
    family, _, n = name.rpartition("/")
    try:
        made = body["pieces"][f"{family}/*"]
        rows = json.loads(blob_of(body["data"][next(iter(made["data"].values()))]))
        if int(n) < 1:
            return None
        row = rows[int(n) - 1]
        return str(row["cadence"]), int(row["number"]), asked_step(made), asked_new(made)
    except (KeyError, ValueError, TypeError, IndexError, StopIteration):
        return None


def read_json(url):
    """What a tracker lists, as JSON: a problem's state or a search, within its bound and with no redirect."""
    sys.path.insert(0, HERE)
    import fetch

    return json.loads(envelope.taken(url, context=fetch.trusted(), most=STATE_MOST))


def waits_for_partner(exe, problem, owner):
    """The slices of a problem that have one reading, read or sealed, from another key and no second on its way, each
    by its hash and its name, with the problem's hash before them: the slices a partner is wanted for. The problem
    is found by its hash or by its slug under the owner's key, its state is the tracker's, and this home's own sealed
    answers, which Quilt lists, are left out. None where no tracker answers."""
    code, out, err = quilt(exe, "reveal", timeout=300)
    try:
        mine = {w["piece"] for w in json.loads(out).get("waiting", [])}
    except (ValueError, KeyError, TypeError):
        mine = set()
    code, out, err = quilt(exe, "me", timeout=60)
    key = (re.search(r"0x[0-9a-fA-F]{40}", out or "") or [""])[0].lower()
    for base in trackers():
        try:
            named = problem
            if not problem.startswith("sha256:"):
                listed = read_json(f"{base}/search?q={problem}").get("problems", [])
                named = next(p["problem"] for p in listed
                             if p.get("slug") == problem and (not owner or str(p.get("owner", "")).lower() == owner))
            wanted = []
            for p in read_json(f"{base}/p/{named}/state").get("pieces", []):
                readers = {str(r.get("key", "")).lower() for r in p.get("readings", [])}
                # One reading, read or sealed, and one claim, its reader's own: no second machine has taken it.
                one = len(readers) + int(p.get("sealed") or 0) == 1 and int(p.get("claims") or 0) <= 1
                if one and key not in readers and p.get("hash") not in mine:
                    wanted.append((p["hash"], p["name"]))
            return named, wanted
        except (OSError, ValueError, KeyError, TypeError, StopIteration):
            continue
    return problem, []


def asked_name(handed, field):
    """The one name a slice's schema takes in a field of the answer, or None where it names none or several."""
    named = (((handed.get("schema") or {}).get("properties") or {}).get(field) or {}).get("enum") or []
    return named[0] if len(named) == 1 else None


def asked_step(handed):
    """The one step a slice's schema takes answers from, or None where it names none."""
    return asked_name(handed, "step")


# The new reading: a problem whose schema names a reduction is read by reading.py, and its three blobs are put first.
NEW = ("reduce", "judge", "fast_reduce", "fast_judge")
BLOBS = ("product", "source", "fast_product")
WORDS = {"reduce": "reduction", "judge": "judge", "fast_reduce": "fast reduction", "fast_judge": "fast judge",
         "product": "product", "source": "source", "fast_product": "fast product"}


def made_in(body, name):
    """A piece as the problem's own body makes it: its family's entry, or its own; nothing where the body has
    neither."""
    pieces = (body or {}).get("pieces") or {}
    made = pieces.get(name.rpartition("/")[0] + "/*") or pieces.get(name)
    return made if isinstance(made, dict) else {}


def asked_new(made):
    """The names a piece of the new reading takes answers by: the one reduction its schema names and, where it names
    them, the judge, the fast reduction and the fast judge. None where the schema names no reduction, which is a
    problem read by the slice step."""
    names = {field: asked_name(made, field) for field in NEW}
    return {f: n for f, n in names.items() if n} if names["reduce"] else None


def differs(new):
    """What to say where this copy is not the one a problem of the new reading asks for, or None where it is: its
    reductions and its judges by name, as reading.py loaded them, held to the names the problem takes."""
    sys.path.insert(0, os.path.join(HERE, ".."))
    try:
        import reading

        own = reading.names()
    except (Exception, SystemExit) as e:
        return f"this copy of the repository cannot make the reading the problem asks for: {str(e)[:300]}"
    for field in NEW:
        if new.get(field) and new[field] != own.get(field):
            return (f"this copy of the repository is not the one the problem asks for: its {WORDS[field]} is "
                    f"{own.get(field)} and the problem takes {new[field]}. Fetch the repository again.")
    return None


# What reading.py's self test said on this machine, this run: None before it is run, then (passed, its sentence).
TESTED = None


def untested(say=None):
    """What to say where this machine's numbers are not the others', or None where they are. It is reading.py's self
    test, run once a run whatever it says, before any slice of the new reading is read, so a machine that fails it
    reads nothing and takes no second slice. Where it passes, reading.py is told, and does not run it again."""
    global TESTED
    if TESTED is None:
        sys.path.insert(0, os.path.join(HERE, ".."))
        try:
            import reading

            if say:
                say("checking that this machine's numbers are the others' before a slice is read: the self test "
                    "reduces two kept windows, about half a minute")
            passed = reading.selftest()
            if getattr(reading, "TESTED_HERE", passed) is None:
                reading.TESTED_HERE = passed
            if say:
                say(f"this machine's numbers are the others': the self test took {round(passed['seconds'])} s")
            TESTED = (True, None)
        except (Exception, SystemExit) as e:
            TESTED = (False, f"this machine makes no reading of the kind the problem asks for: {str(e)[:900]}")
    return TESTED[1]


class NotPut(Exception):
    """A blob an answer names is at no tracker."""


def put(named, blob, what):
    """One blob put at every tracker Quilt is told of, then read back from the first that gives it and held to its
    name, as the loop reads any blob. A tracker that refuses it, with 400, 404 or 413, is not asked again. While one
    does not answer, or answers anything else, the blob is put again each half minute for up to ten minutes; where
    each tracker left took it and none gives it back, it is put three times in all. Raises NotPut, with each
    tracker's word, where no tracker gives it back."""
    sys.path.insert(0, HERE)
    import fetch

    if "sha256:" + hashlib.sha256(blob).hexdigest() != named:
        raise NotPut(f"its {what} is not the bytes the answer names, {named}")
    said, refused, rounds = {}, set(), 0
    for attempt in range(21):
        waits = False
        for base in trackers():
            if base in refused:
                continue
            try:
                ask = urllib.request.Request(f"{base}/b/{named}", data=blob, method="PUT",
                                             headers={"content-type": "application/octet-stream"})
                envelope.taken(ask, context=fetch.trusted(), timeout=120)
                said[base] = None
            except urllib.error.HTTPError as e:
                said[base] = f"{base} answered {e.code} {e.read(200).decode('utf-8', 'replace').strip()}"
                if e.code in REFUSES:
                    refused.add(base)
                else:
                    waits = True
            except (OSError, ValueError) as e:
                said[base] = f"{base}: {str(e)[:200]}"
                waits = True
        if blob_of(named, len(blob)) == blob:
            return
        rounds += not waits
        if len(refused) == len(said) or rounds >= 3 or attempt == 20:
            break
        time.sleep(30 if waits else 10)
    if not said:
        why = "Quilt is told of no tracker"
    elif not any(said.values()):
        why = "each tracker took it and none gave it back"
    else:
        why = "; ".join(word or f"{base} took it and did not give it back" for base, word in said.items())
    raise NotPut(f"its {what}, {named}, {len(blob)} bytes, could not be put at a tracker: {why}")


def home():
    """Quilt's home, as Quilt finds it: QUILT_HOME, or quilt under XDG_CONFIG_HOME or ~/.config."""
    return os.environ.get("QUILT_HOME") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"), "quilt")


# The folders of the readings kept this run, by cadence and slice, for the loop to remove once an answer is posted.
KEPT = {}


def kept_at(cadence, number, manifest, names):
    """The folder a reading of a slice is kept in under Quilt's home. Its name is a hash of the slice, the cadence
    as the manifest handed in lays it out, and the names of the code, so a reading kept by other code or of another
    cadence of the same name is not found; and no word of a problem's is part of a path."""
    rows = ((manifest or {}).get("cadences") or {}).get(cadence)
    key = json.dumps([str(cadence), int(number), rows, names], sort_keys=True, default=str).encode("utf-8")
    return os.path.join(home(), "second-listen", "kept", hashlib.sha256(key).hexdigest())


def keep(folder, cadence, number, ret, took, blobs):
    """A reading kept before its blobs are put: the blobs, then the answer, whose file says the folder is whole."""
    os.makedirs(folder, exist_ok=True)
    for what in BLOBS:
        with open(os.path.join(folder, what), "wb") as f:
            f.write(blobs[what])
    with open(os.path.join(folder, "answer.json.part"), "w", encoding="utf-8") as f:
        json.dump({"cadence": str(cadence), "number": int(number), "ret": ret, "took": took}, f)
    os.replace(os.path.join(folder, "answer.json.part"), os.path.join(folder, "answer.json"))


def kept_in(folder, cadence, number, names):
    """A reading kept in a folder, as (ret, took, blobs), where it is whole and still this copy's: the slice is the
    one asked, the answer names this copy's code, and each blob is the bytes the answer names. None, and the folder
    removed, where it is anything else."""
    if not os.path.isdir(folder):
        return None
    try:
        with open(os.path.join(folder, "answer.json"), encoding="utf-8") as f:
            was = json.load(f)
        blobs = {}
        for what in BLOBS:
            with open(os.path.join(folder, what), "rb") as f:
                blobs[what] = f.read()
        ret, took = was["ret"], was["took"]
        whole = (was["cadence"], was["number"]) == (str(cadence), int(number)) and "megabytes" in took and all(
            ret[w] == "sha256:" + hashlib.sha256(blobs[w]).hexdigest() for w in BLOBS) and all(
            ret.get(field) == name for field, name in names.items())
    except (OSError, ValueError, KeyError, TypeError):
        whole = False
    if not whole:
        shutil.rmtree(folder, ignore_errors=True)
        return None
    return ret, took, blobs


def forget(cadence, number):
    """The kept reading of a slice removed, where this run kept or found one: its answer is posted or never will
    be."""
    folder = KEPT.pop((str(cadence), int(number)), None)
    if folder:
        shutil.rmtree(folder, ignore_errors=True)


def answer_new(cadence, number, manifest=None, say=None):
    """A slice's answer by the new reading, with its product, its source and its fast product put at the trackers
    and found there before the answer is handed on. It answers as run.answer does, so the loop calls the one or the
    other. The reading is kept under Quilt's home before the first put, and a kept one is put again with nothing
    read."""
    sys.path.insert(0, os.path.join(HERE, ".."))
    import reading

    names = reading.names()
    folder = kept_at(cadence, number, manifest, names)
    found = kept_in(folder, cadence, number, names)
    if found:
        ret, took, blobs = found
        took = {**took, "megabytes": 0.0}
        if say:
            say(f"slice {number} of {cadence}: this machine read it on an earlier run and kept its answer and its "
                f"blobs in {folder}, so nothing is read again")
    else:
        ret, took, blobs = reading.answer(cadence, number, manifest, say=say)
        try:
            # A blob that is not the bytes its answer names is put nowhere, so it is not kept either.
            if all(ret[w] == "sha256:" + hashlib.sha256(blobs[w]).hexdigest() for w in BLOBS):
                keep(folder, cadence, number, ret, took, blobs)
        except (OSError, ValueError, TypeError) as e:
            if say:
                say(f"slice {number} of {cadence}: its reading could not be kept in {folder}: {str(e)[:200]}")
    KEPT[(str(cadence), int(number))] = folder
    for what in BLOBS:
        put(ret[what], blobs[what], what)
    if say:
        say(f"slice {number} of {cadence}: its " + ", its ".join(f"{WORDS[w]} {ret[w]}" for w in BLOBS) +
            " are at the tracker")
    return ret, took


def counted(ret):
    """An answer's events and hits as numbers to say, whichever reading made it."""
    events = ret.get("events")
    hits = ret.get("hits", (ret.get("counts") or {}).get("hits", "?"))
    return (len(events) if isinstance(events, list) else events), hits


class Stopped(BaseException):
    """The machine was told to stop: its terminal closed, or the loop was sent a signal to end."""


def stopped(*_):
    raise Stopped()


def main(argv):
    """The loop, and then its end whatever stopped it: what this home still holds is revealed, so no reading is
    lost to a fault, and the board's page for this key is said. A loop told to stop by a signal ends the same way,
    where the signal is one a program can answer."""
    exe = argv[0]
    done = [0]
    code = 1
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), stopped)
    try:
        if "--partner" in argv:
            code = partner(argv, done)
        else:
            code = loop(argv, done)
            held = reveal(exe) if code == 0 else 0
            if held:
                print(f"{held} of this machine's readings are still sealed; waiting up to {PAIR} minutes for a second "
                      "machine to seal its own reading of each, so that neither saw the other's", flush=True)
                reveal(exe, "--wait", str(PAIR), timeout=PAIR * 60 + 120)
    except Stopped:
        print("told to stop; what this machine still holds is revealed first", flush=True)
    finally:
        ok = reveal(exe, "--all") is not None
        where = board(exe)
        if done[0] and where:
            print(f"this machine's readings, as the record shows them: {where}", flush=True)
    return code if code or ok else 1


def loop(argv, count):
    exe, problem = argv[0], argv[1]
    most = option(argv, "--max", MOST)
    hold = option(argv, "--hold", 10)
    mine = run.loaded()[2]
    manifest = local_manifest()
    owner = (os.environ.get("SECOND_LISTEN_OWNER") or manifest.get("owner") or "").lower()
    print(f"reading {'every slice left' if not most else f'up to {most} slices'} of {problem}, each some 300 MB from "
          f"the archive and a few minutes; this copy's step is {mine}", flush=True)
    done = 0
    faults = 0
    idle_since = None
    known = {}
    while not most or done < most:
        code, out, err = quilt(exe, "next", problem, "--json")
        try:
            handed = json.loads(out)
        except ValueError:
            said = (out or err)[:400]
            if code != 0 and "nothing for this key" not in said:
                print(f"quilt next: {said}", flush=True)
                return 1
            # Nothing for this key now: ask again until the hold has passed with nothing handed.
            if idle_since is None:
                idle_since = time.time()
                print(f"quilt next: {said}; asking again for up to {hold} minutes", flush=True)
            if time.time() - idle_since >= hold * 60:
                break
            if reveal(exe) is None:
                return 1
            time.sleep(30)
            continue
        idle_since = None
        m = ASKS.search(handed.get("brief") or "")
        if not m:
            print(f"the piece handed, {handed.get('name')}, is no slice", flush=True)
            return 1
        cadence, number = m.group(1), int(m.group(2))
        if handed["problem"] not in known:
            # The problem's own body, asked for three times where a tracker is slow to give it.
            body = None
            for attempt in range(3):
                body = body_of(handed["problem"])
                if body is not None:
                    break
                time.sleep(10)
            if body is not None:
                known[handed["problem"]] = (body, carried(body))
        body, theirs = known.get(handed["problem"], (None, {}))
        if owner and body is None:
            quilt(exe, "decline", handed["problem"], handed["piece"], "cannot")
            print(f"no tracker gave the problem {handed['problem']} as its name holds it, so whose it is could not be "
                  f"read. Slice {number} was handed back unread.", flush=True)
            return 1
        if owner and str(body.get("owner", "")).lower() != owner:
            quilt(exe, "decline", handed["problem"], handed["piece"], "cannot")
            print(f"the problem {handed['problem']} is owned by {body.get('owner')}, not by the key that publishes "
                  f"Second Listen's problems, {owner}. Slice {number} was handed back unread.", flush=True)
            return 1
        wants = asked_step(handed)
        if wants and wants != mine:
            quilt(exe, "decline", handed["problem"], handed["piece"], "cannot")
            print(f"this copy of the repository is not the one the problem asks for: its step is {mine} and the "
                  f"problem takes {wants}. Slice {number} was handed back unread. Fetch the repository again.",
                  flush=True)
            return 1
        new = asked_new(made_in(body, handed.get("name") or "") or handed)
        unfit = new and (differs(new) or untested(lambda line: print(line, flush=True)))
        if unfit:
            quilt(exe, "decline", handed["problem"], handed["piece"], "cannot")
            print(f"{unfit} Slice {number} was handed back unread.", flush=True)
            return 1
        cadences = {**manifest.get("cadences", {}), **theirs}
        if cadence not in cadences:
            quilt(exe, "decline", handed["problem"], handed["piece"], "cannot")
            print(f"this copy does not know the cadence {cadence}, and no tracker gave the problem's own. Slice "
                  f"{number} was handed back unread. Fetch the repository again.", flush=True)
            return 1
        print(f"slice {number} of {cadence}: handed over, reading it from the archive", flush=True)
        try:
            ret, took = (answer_new if new else run.answer)(cadence, number, {**manifest, "cadences": cadences},
                                                            say=lambda line: print(line, flush=True))
        except (Exception, SystemExit) as e:
            # A slice that could not be read is handed back, so another machine is not kept from it for the lease,
            # and the loop tries the next; three in a row and it stops, since the fault is this machine's or the
            # archive's and not the slice's.
            quilt(exe, "decline", handed["problem"], handed["piece"], "cannot")
            faults += 1
            print(f"slice {number} of {cadence} could not be read and was handed back: {str(e)[:300]}", flush=True)
            if faults >= 3:
                print("three slices in a row could not be read; stopping", flush=True)
                return 1
            time.sleep(20)
            continue
        faults = 0
        answer = json.dumps(ret, separators=(",", ":"))
        code, out, err = quilt(exe, "return", handed["problem"], handed["piece"], answer, "--seal")
        if code != 0 and "refused" in (err or out):
            forget(cadence, number)
            print(f"quilt return on slice {number}: {(err or out)[:400]}; on to the next slice", flush=True)
            continue
        if code != 0:
            print(f"quilt return on slice {number}: {(err or out)[:400]}", flush=True)
            return 1
        forget(cadence, number)
        sealed = json.loads(out)
        done += 1
        count[0] = done
        events, hits = counted(ret)
        print(f"slice {number} of {cadence}: {events} events of {hits} hits, {took['megabytes']} MB "
              f"read, sealed on {handed['piece']}, {sealed['readers']} of {sealed['wanted']} machines reading it",
              flush=True)
    if most and done >= most:
        print(f"stopped after {done} slices, as --max says; run it again for more, or with --max 0 for every slice "
              "left", flush=True)
    return 0


def partner(argv, count):
    """The loop of a machine that only gives slices their second reading. It asks Quilt for no slice, since Quilt
    hands a slice whose first reading is already open after every slice nobody has touched: it reads the problem's
    state, takes a slice that one other machine has read or sealed and no second has claimed, reads what the slice
    is from the problem's own body, and posts its reading sealed to that slice. It claims nothing, so where a second
    machine takes the slice while this one reads it, the pair is theirs and this reading is not posted."""
    exe, problem = argv[0], argv[1]
    most = option(argv, "--max", MOST)
    mine = run.loaded()[2]
    manifest = local_manifest()
    owner = (os.environ.get("SECOND_LISTEN_OWNER") or manifest.get("owner") or "").lower()
    print(f"as a partner on {problem}: a slice is read only where one machine has read or sealed it and no second "
          f"has taken it, and none where none waits; this copy's step is {mine}", flush=True)
    done = 0
    faults = 0
    known = {}
    left = {}
    while not most or done < most:
        named, wanted = waits_for_partner(exe, problem, owner)
        wanted = [w for w in wanted if time.time() - left.get(w[0], 0) > LEFT * 60]
        if not wanted:
            time.sleep(30)
            continue
        piece, name = wanted[0]
        if named not in known:
            body = body_of(named)
            if body is None:
                time.sleep(30)
                continue
            known[named] = (body, carried(body), {})
        body, theirs, asks = known[named]
        if owner and str(body.get("owner", "")).lower() != owner:
            print(f"the problem {named} is owned by {body.get('owner')}, not by the key that publishes Second "
                  f"Listen's problems, {owner}. Nothing was read.", flush=True)
            return 1
        if name not in asks:
            asks[name] = asked_of(body, name)
        if asks[name] is None:
            print(f"{name} is no slice the problem's own rows name; left alone", flush=True)
            left[piece] = time.time()
            continue
        cadence, number, wants, new = asks[name]
        if wants and wants != mine:
            print(f"this copy of the repository is not the one the problem asks for: its step is {mine} and the "
                  f"problem takes {wants}. Nothing was read. Fetch the repository again.", flush=True)
            return 1
        unfit = new and (differs(new) or untested(lambda line: print(line, flush=True)))
        if unfit:
            print(f"{unfit} Nothing was read.", flush=True)
            return 1
        cadences = {**manifest.get("cadences", {}), **theirs}
        if cadence not in cadences:
            print(f"this copy does not know the cadence {cadence}, and no tracker gave the problem's own. Nothing "
                  "was read. Fetch the repository again.", flush=True)
            return 1
        print(f"slice {number} of {cadence}: one machine has read it and no second has taken it; reading it from "
              "the archive", flush=True)
        try:
            ret, took = (answer_new if new else run.answer)(cadence, number, {**manifest, "cadences": cadences},
                                                            say=lambda line: print(line, flush=True))
        except (Exception, SystemExit) as e:
            faults += 1
            left[piece] = time.time()
            print(f"slice {number} of {cadence} could not be read and is left for {LEFT} minutes: {str(e)[:300]}",
                  flush=True)
            if faults >= 3:
                print("three slices in a row could not be read; stopping", flush=True)
                return 1
            time.sleep(20)
            continue
        faults = 0
        # A second machine may have taken the slice while this one read it: then the pair is theirs.
        if piece not in {h for h, _ in waits_for_partner(exe, problem, owner)[1]}:
            forget(cadence, number)
            print(f"slice {number} of {cadence}: a second machine took it meanwhile, so this reading is not posted",
                  flush=True)
            continue
        answer = json.dumps(ret, separators=(",", ":"))
        code, out, err = quilt(exe, "return", named, piece, answer, "--seal")
        if code != 0 and "refused" in (err or out):
            forget(cadence, number)
            left[piece] = time.time()
            print(f"quilt return on slice {number}: {(err or out)[:400]}; on to the next", flush=True)
            continue
        if code != 0:
            print(f"quilt return on slice {number}: {(err or out)[:400]}", flush=True)
            return 1
        forget(cadence, number)
        sealed = json.loads(out)
        done += 1
        count[0] = done
        events, hits = counted(ret)
        print(f"slice {number} of {cadence}: {events} events of {hits} hits, {took['megabytes']} MB "
              f"read, sealed on {piece}, {sealed['readers']} of {sealed['wanted']} machines reading it", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
