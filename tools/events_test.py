"""Tries tools/events.py on a made record: which events get a closer look, and which look.

    python3 tools/events_test.py

Three slices: one where two readings found one event of the three searches and one of them a fast event beside it, one
where both found a fast event alone, and one with nothing. The pattern is to ask for a look at the first event, the
look that knows bursts at the fast event alone, and nothing else. It prints one line of JSON and ends with 0 where
that holds.
"""
import contextlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import events  # noqa: E402

NONE = {"frequencies_mhz": [], "drifts_hz_s": [], "kinds": [], "fast_frequencies_mhz": [], "fast_drifts_hz_s": [],
        "fast_also": []}
ONE = {**NONE, "frequencies_mhz": [1400.5], "drifts_hz_s": [0.4], "kinds": ["steady"]}
BESIDE = {**ONE, "fast_frequencies_mhz": [1400.500004], "fast_drifts_hz_s": [0.6], "fast_also": ["steady"]}
FAST = {**NONE, "fast_frequencies_mhz": [1500.25, 1619.9], "fast_drifts_hz_s": [1.0, 4.02], "fast_also": ["curved", ""]}
READ = {"a": [ONE, BESIDE], "b": [FAST, FAST], "c": [NONE, NONE]}
ROWS = [{"cadence": "made", "number": n, "target": "HIP1"} for n in (7, 8, 9)]


def main():
    envelope = {"problem": {"pieces": {"slice/*": {"data": {"s": "slices"}}}, "data": {"slices": "rows"}}}
    state = {"pieces": [{"name": f"slice/{i}", "hash": h} for i, h in enumerate("abc", 1)]}
    events.get = lambda url: json.dumps(
        state if url.endswith("/state") else ROWS if url.endswith("/b/rows") else envelope).encode()
    events.readings = lambda tracker, problem: READ
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = events.main(["https://tracker.example/", "sha256:made"])
    made = json.loads(said.getvalue())
    row = {"cadence": "made", "target": "HIP1", "found": 2, "readings": 2}
    passed = (code == 0 and made["data"] == {
        "events": [{**row, "number": 7, "event": 1, "kind": "steady", "frequency": "1400.50", "drift": "0.40"}],
        "fast": [{**row, "number": 8, "event": 2, "kind": "fast", "frequency": "1619.90", "drift": "4.02"}]}
        and {k: v["count"] for k, v in made["pieces"].items()} == {"look/*": 1, "fast/*": 1}
        and "look/look.py" in made["pieces"]["look/*"]["brief"]
        and "look/fast_look.py" in made["pieces"]["fast/*"]["brief"]
        and events.BURST in made["pieces"]["fast/*"]["schema"]["properties"]["reasons"]["items"]["enum"]
        and events.BURST not in made["pieces"]["look/*"]["schema"]["properties"]["reasons"]["items"]["enum"]
        and made["settings"]["budget"] == 2)
    events.readings = lambda tracker, problem: {"c": [NONE]}
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
        passed = passed and events.main(["https://tracker.example/", "sha256:made"]) == 3
    print(json.dumps({"looks": made["data"], "passed": passed}))
    if passed and "--pattern" in sys.argv:
        print(json.dumps(made), file=sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
