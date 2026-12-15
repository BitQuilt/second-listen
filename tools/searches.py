"""Writes the pattern of the problem of better searches, for `quilt publish`: one code piece for each kind of signal,
each asking for a search/<kind>.py that beats the one pinned there now, at the repository's commit named.

    python3 tools/searches.py <repository address> <commit> [--kinds steady,curved,blinking] [--prev <problem>] > p.json

Each piece is a check piece: a patch to the repository, run by two runners of unrelated keys on ./checks/<kind>,
which plants thirty-six faint signals of the kind from a seed anyone can read and passes where the patched search
finds more of them than the pinned copy in checks/pinned/<kind>.py, with no more false hits than it or one, and at
most one hit on a recording with nothing in it (checks/run_check.py). The owner keeps a hidden test for each piece,
the same check from a seed nobody has seen (tools/hidden.py). A search that passes both is pinned by tools/pin.py, and
the next version of this problem, published with --prev at the commit that pinned it, holds the next search to it.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = {
    "steady": "narrow radio lines that drift at a steady rate, up to half a hertz a second either way",
    "curved": "narrow radio lines whose drift rate changes steadily, so their tracks are curved",
    "blinking": "narrow radio lines at a steady drift that are on for three of a recording's sixteen time samples",
}
BRIEF = (
    "Make search/{kind}.py find more {what} than the search pinned there now. In a clone of Second Listen's "
    "repository at the commit this piece names, ./checks/{kind} plants thirty-six faint signals of this kind in a "
    "radio recording's noise, from a seed anyone can read, runs search/{kind}.py and the pinned copy in "
    "checks/pinned/{kind}.py on them and on a recording with nothing in it, and passes where search/{kind}.py finds "
    "more of the thirty-six than the pinned copy, with no more false hits than it or one, whichever is more, and at "
    "most one hit on the empty recording. It also runs the slice step over windows of real recordings in "
    "checks/real, cut where the interference is thickest and around the events the slice step has found, and "
    "passes only where the slice step with "
    "search/{kind}.py reports no more events there than with the pinned copy. checks/README.md says what the signals "
    "are, how a search is run and how a hit is scored, and python3 checks/plant.py makes practice recordings from any "
    "seed.{extra} Return the unified "
    "diff that changes search/{kind}.py and nothing else, as git diff prints it. The noise comes from the recording "
    "{{rec.name}}, which {{rec.keeper}} publishes, named here by the hash of its bytes, {{rec.sha256}}; the check runs "
    "on no other bytes, and nothing reaches the network while it runs. The owner keeps a hidden test, the same check "
    "from a seed nobody has seen, run on the patch once it makes the square. A search that passes both becomes the "
    "pinned one{after}, and the next search is held to it."
)
STEADY = (
    " The slice step calls search/steady.py itself, so it keeps whiten, search, THRESHOLD and KEEP_APART, with "
    "search(whiten(x)) giving the best sum at each channel in units of the noise and the drift that gave it, and "
    "the check holds it to that."
)
OTHER = (
    " The slice step calls search/{kind}.py itself, so it keeps whiten, search, THRESHOLD, KEEP_APART and WINDOW{pool}, "
    "with search(whiten(x)) giving the best sum in units of the noise{where}."
)


def main(argv):
    repo, commit = argv[0], argv[1]
    kinds = argv[argv.index("--kinds") + 1].split(",") if "--kinds" in argv else list(KINDS)
    prev = argv[argv.index("--prev") + 1] if "--prev" in argv else None
    noise = json.load(open(os.path.join(HERE, "..", "checks", "MANIFEST.json")))["recording"]
    pieces = {}
    for k in kinds:
        other = OTHER.format(kind=k, pool=" and POOL" if k == "curved" else "",
                             where=" at each pooled bin of POOL channels" if k == "curved" else " at each channel")
        brief = BRIEF.format(kind=k, what=KINDS[k], extra=STEADY if k == "steady" else other,
                             after=", and the slice step runs it")
        pieces[k] = {"verifier": "check", "requires": ["shell"], "brief": brief, "data": {"rec": "recording"},
                     "workspace": {"repo": repo, "base": commit}, "check": {"file": f"checks/{k}"}}
    pattern = {
        "title": "Second Listen: better searches, each proven on faint planted signals",
        "done_when": "Each kind of signal has a search that finds more planted signals than the pinned one, passed in "
                     "two runs from unrelated runners, with the owner's hidden test passed on it too.",
        "slug": "second-listen-searches",
        "topics": ["seti", "second-listen", "radio", "signal-search", "code"],
        "settings": {"challenge_window_h": 48, "lease_h": 4, "endgame_at": 1, "budget": len(pieces),
                     "patch_max": 60000},
        "data": {"recording": [{"name": noise["name"], "keeper": "Breakthrough Listen at Berkeley",
                                "sha256": noise["sha256"]}]},
        "pieces": pieces,
    }
    if prev:
        pattern["prev"] = prev
    print(json.dumps(pattern, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
