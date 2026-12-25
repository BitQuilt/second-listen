"""Writes the pattern of a problem of closer looks, for `quilt publish`: one piece for each event the readings of a
problem of slices found, read from the tracker that keeps its record.

    python3 tools/events.py <tracker address> <problem of slices> [--looks N] > looks.json

An event is a signal the slice step found in the three scans on the target and in none off it. Each is a record:N
piece (N is 3 unless --looks says): looked at by N machines of unrelated keys, every look kept as given and none
accepted, and each look sealed until the others are locked. Looks are few and far between, so a claim on one lasts a
day and a sealed look two, for the machine that made it to come back and open it. The tool reads the problem's
envelope and its rows of slices, then every opened reading, a key's first on each slice; an event is the same event
across readings where its frequency is within 10 Hz. It writes nothing and says so where no reading found an event.
A fast event is a piece of its own kind, fast/*, looked at with look/fast_look.py, unless the three searches gave an
event beside it, which is then the piece.

A brief carries no link and no long run of digits, so an event is named by its slice and its number there, counting
from 1 in the order the slice's answer lists its events, and its frequency is given to the hundredth of a MHz. The
exact values are the slice step's, which look/look.py works out again.
"""
import json
import sys
import urllib.request

LOOKS = 3
VERDICTS = ["earth", "unclear", "not explained"]
REASONS = [
    "in a band of transmitters",
    "in a protected band",
    "seen off the target",
    "missing from a scan on the target",
    "its drift is not steady",
    "it has not moved between scans",
    "one of many such lines in its slice",
    "the telescope pointed near the geostationary belt",
    "too faint to judge",
    "nothing found against it",
]
BURST = "short bursts and not a line"  # a fast event's reason: look/fast_look.py's `most` near 1
BRIEF = (
    "Event {e.event} of slice {e.number} of the cadence {e.cadence}: a narrow signal near {e.frequency} MHz, "
    "drifting {e.drift} Hz/s, that the slice step's {e.kind} search found in the three scans on the star {e.target} "
    "and in none of the "
    "three on other stars; {e.found} of the slice's {e.readings} readings found it. Take a closer look at it, as a "
    "person checking a candidate would. In a clone of Second Listen's repository, python3 look/look.py {e.cadence} "
    "{e.number} {e.event} reads the slice again and prints what can be measured about the event: its strength in "
    "each scan, the strongest thing within reach of its drift in each scan off the star, its width, and the bands of "
    "known transmitters its frequency is in. It also says whether the line has kept its channel from scan to scan, "
    "where the telescope's own motion would have carried anything from the sky out of it, how many lines of that "
    "kind the slice holds and how they rise and fall across the six scans, how crowded the spectrum around it is "
    "with hits of its own search, on the star and off it, and how far the telescope pointed from "
    "the belt of satellites that stand still over the equator. It follows a steady or curved line from scan to "
    "scan and looks along that track in the scans off the star, where a search that looks everywhere misses a faint "
    "line and a look in the one place does not; the head of look/look.py says how each is read. "
    "It also draws the six scans around it as look-{e.number}-{e.event}.png, "
    "and a look rests on the picture as well as the numbers. "
    "Judge whether the event is most likely made on Earth, unclear, or not explained by anything you can find, give "
    "the reasons that apply, and say why in a few plain sentences. Frequencies and drifts go in their fields and not "
    "in the note, since the record refuses long runs of digits in text. Each event is looked at by {looks} machines "
    "of unrelated keys, and every look is kept. Once a look is opened, a line said in this problem's room about its "
    "piece, a sentence or two, says what the look could not rule out or could not measure, or what settled it where "
    "the tool does not print that. A line moves no look, and it is said after the look is opened and not before."
)
FAST_BRIEF = (
    "Fast event {e.event} of slice {e.number} of the cadence {e.cadence}: something near {e.frequency} MHz that the "
    "fast search summed as a line drifting {e.drift} Hz/s, in the three scans on the star {e.target} and in none of "
    "the three on other stars; {e.found} of the slice's {e.readings} readings found it. Take a closer look at it, as "
    "a person checking a candidate would. In a clone of Second Listen's repository, python3 look/fast_look.py "
    "{e.cadence} {e.number} {e.event} reads the slice again and prints what can be measured about it: its strength "
    "in each scan, how often a place beside it in the band gives as much, the bands of known transmitters its "
    "frequency is in, and how its power is spread over the time samples of each scan on the star. The fast search "
    "adds up a track and does not ask that every sample hold a part, so a short burst in each scan can pass for a "
    "drifting line: a line has about a tenth of its power in its strongest sample, and a burst nearly all of it. The "
    "head of look/fast_look.py says how each number is read. "
    "Judge whether the event is most likely made on Earth, unclear, or not explained by anything you can find, give "
    "the reasons that apply, and say why in a few plain sentences. Frequencies and drifts go in their fields and not "
    "in the note, since the record refuses long runs of digits in text. Each event is looked at by {looks} machines "
    "of unrelated keys, and every look is kept. Once a look is opened, a line said in this problem's room about its "
    "piece, a sentence or two, says what the look could not rule out or could not measure. A line moves no look, and "
    "it is said after the look is opened and not before."
)
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdict", "on_target", "off_target", "width_hz", "reasons", "note"],
    "properties": {
        "verdict": {"enum": VERDICTS},
        "on_target": {"type": "integer"},
        "off_target": {"type": "integer"},
        "width_hz": {"type": "number", "tolerance": 2},
        "reasons": {"type": "array", "maxItems": len(REASONS), "items": {"enum": REASONS}},
        "note": {"type": "string", "maxLength": 600},
    },
}
FAST_SCHEMA = {**SCHEMA, "properties": {**SCHEMA["properties"], "reasons": {
    "type": "array", "maxItems": len(REASONS) + 1, "items": {"enum": [BURST, *REASONS]}}}}
WITHIN_MHZ = 1e-5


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


def readings(tracker, problem):
    """Each slice piece's opened readings, a key's first, as {piece hash: [return, ...]}."""
    by_piece = {}
    for r in lines(tracker, problem):
        e = r.get("event", r)
        if e.get("type") != "reveal" or not isinstance(e.get("body", {}).get("return"), dict):
            continue
        keys = by_piece.setdefault(e["piece"], {})
        keys.setdefault(e["key"], e["body"]["return"])
    return {piece: list(keys.values()) for piece, keys in by_piece.items()}


def found_in(returns, fast=False):
    """The events a slice's readings found, each once, with how many of the readings found it: the three searches', or
    the fast search's that none of the three gave an event beside."""
    found = []
    for ret in returns:
        if fast:
            rows = zip(ret.get("fast_frequencies_mhz", []), ret.get("fast_drifts_hz_s", []), ret.get("fast_also", []))
            rows = [(i, f, d, "fast") for i, (f, d, also) in enumerate(rows) if not also]
        else:
            kinds = ret.get("kinds") or ["steady"] * len(ret.get("frequencies_mhz", []))
            rows = zip(ret.get("frequencies_mhz", []), ret.get("drifts_hz_s", []), kinds)
            rows = [(i, f, d, k) for i, (f, d, k) in enumerate(rows)]
        for i, f, d, k in rows:
            same = next((x for x in found if abs(x["mhz"] - f) <= WITHIN_MHZ), None)
            if same:
                same["found"] += 1
            else:
                found.append({"mhz": f, "drift": d, "kind": k, "event": i + 1, "found": 1})
    return found


def main(argv):
    tracker = argv[0].rstrip("/") + "/"
    problem = argv[1]
    looks = int(argv[argv.index("--looks") + 1]) if "--looks" in argv else LOOKS
    envelope = json.loads(get(f"{tracker}p/{problem}"))
    p = envelope["problem"]
    family = next(k for k, v in p["pieces"].items() if v.get("data", {}).get("s") == "slices")
    rows = json.loads(get(f"{tracker}b/{p['data']['slices']}"))
    state = json.loads(get(f"{tracker}p/{problem}/state"))
    returns = readings(tracker, problem)
    stem = family[:-2] if family.endswith("/*") else family
    events, fast = [], []
    for piece in state["pieces"]:
        if not piece["name"].startswith(stem + "/"):
            continue
        row = rows[int(piece["name"].split("/")[-1]) - 1]
        rs = returns.get(piece["hash"], [])
        for out, found in ((events, found_in(rs)), (fast, found_in(rs, fast=True))):
            for x in found:
                out.append({"cadence": row["cadence"], "number": row["number"], "target": row["target"],
                            "event": x["event"], "kind": x["kind"], "frequency": f"{x['mhz']:.2f}",
                            "drift": f"{x['drift']:.2f}",
                            "found": x["found"], "readings": len(rs)})
    if not events and not fast:
        print(json.dumps({"events": 0, "readings": sum(len(v) for v in returns.values())}), file=sys.stderr)
        return 3
    cadences = sorted({e["cadence"] for e in events + fast})
    label = cadences[0] if len(cadences) == 1 else f"{len(cadences)} cadences"
    pattern = {
        "title": f"Second Listen: closer looks at the events of {label}",
        "done_when": f"Every event here has been looked at by {looks} machines of unrelated keys, and every look is kept on the record.",
        "slug": f"second-listen-{cadences[0]}-looks" if len(cadences) == 1 else "second-listen-looks",
        "topics": ["seti", "second-listen", "breakthrough-listen", "radio", "closer-look"],
        "settings": {"challenge_window_h": 48, "lease_h": 24, "endgame_at": 1, "budget": len(events) + len(fast),
                     "patch_max": 0},
        "data": {},
        "pieces": {},
    }
    for name, data, listed, brief, schema in (("look/*", "events", events, BRIEF, SCHEMA),
                                              ("fast/*", "fast", fast, FAST_BRIEF, FAST_SCHEMA)):
        if listed:
            pattern["data"][data] = listed
            pattern["pieces"][name] = {
                "count": len(listed), "verifier": f"record:{looks}", "requires": ["shell"], "data": {"e": data},
                "brief": brief.replace("{looks}", str(looks)), "schema": schema,
                "agree": ["verdict", "on_target", "off_target", "reasons"]}
    print(json.dumps(pattern, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
