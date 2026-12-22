"""Writes the pattern of the problem of better searches, for `quilt publish`: one code piece for each kind of signal,
each asking for a search/<kind>.py that beats the one pinned there now, at the repository's commit named.

    python3 tools/searches.py <repository address> <commit> [--kinds steady,curved,blinking] [--prev <problem>] > p.json

Each piece is a check piece: a patch to the repository, run by two runners of unrelated keys on ./checks/<kind>,
which plants 1,536 faint lines of the kind from a seed anyone can read, in the receiver's own noise, and passes where
the patched search finds a twentieth of them more than the pinned copy in checks/pinned/<kind>.py at the same number of
false alarms, and the slice step loses nothing by it (checks/run_check.py). It names the image a check runs in, Vercel's
Python 3.13, and the check carries numpy and scipy itself (checks/stack.py). The owner keeps a hidden test for each
piece, the same check from a seed nobody has seen (tools/hidden.py). A search that passes both is pinned by
tools/pin.py, and the next version of this problem, published with --prev at the commit that pinned it, holds the next
search to it.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import run_check  # noqa: E402

KINDS = {
    "steady": "narrow radio lines that drift at a steady rate, up to half a hertz a second either way",
    "curved": "narrow radio lines whose drift rate changes steadily, so their tracks are curved",
    "blinking": "narrow radio lines at a steady drift that are on for three of a recording's sixteen time samples",
}
BRIEF = (
    "Make search/{kind}.py find more faint lines than the search pinned there now: {what}. In a clone of Second "
    "Listen's repository at the commit this piece names, ./checks/{kind} plants 1,536 faint lines of this kind in "
    "noise this receiver recorded, from a seed anyone can read, and runs search/{kind}.py and the pinned copy in "
    "checks/pinned/{kind}.py on them. Each search is counted down its own peaks, strongest first, to its twentieth "
    "false alarm, and the lines found by then are its score, so a lower THRESHOLD alone gains nothing. The check "
    "passes where search/{kind}.py finds at least {margin} lines more than the pinned copy, raises no more false "
    "alarms at its own THRESHOLD than it or {alarms}, whichever is more, and costs the slice step nothing: run with "
    "it, the slice step keeps as many lines planted across a quiet cadence, less {slack}, and reports no more "
    "events on that cadence's noise or in the eleven windows of real recordings where the interference is thickest. "
    "checks/README.md says how each part is measured and what the pinned search scores. python3 checks/run_check.py "
    "{kind} 7 is the same check from another seed, for practice, and any number may stand for the 7. The slice step calls search/{kind}.py "
    "itself, so it keeps whiten, search, THRESHOLD, KEEP_APART and WINDOW{pool}, with search(whiten(x)) giving "
    "{gives}. It uses numpy and scipy and nothing else outside Python's standard library, opens no file while it "
    "runs, and has {seconds} seconds for the planted lines on two CPUs and 4 GB, which the pinned one does in about "
    "{takes}. Return the unified diff that changes search/{kind}.py and nothing else, as git diff prints it. The noise is from the "
    "cadence {{rec.name}}, which {{rec.keeper}} publishes, as packed in checks/quiet.npz, {{rec.sha256}}. The owner "
    "keeps a hidden test, the same check from a seed nobody has seen, run on the patch once it makes the square, and "
    "reads the patch. A search that passes becomes the pinned one, and the next search is held to it."
)
GIVES = {
    "steady": "the best sum at each channel in units of the noise and the drift that gave it",
    "curved": "the best sum at each bin of POOL channels in units of the noise",
    "blinking": "the best sum at each channel in units of the noise",
}
TAKES = {"steady": 100, "curved": 160, "blinking": 100}  # seconds on a runner's machine, both searches running


def main(argv):
    repo, commit = argv[0], argv[1]
    kinds = argv[argv.index("--kinds") + 1].split(",") if "--kinds" in argv else list(KINDS)
    prev = argv[argv.index("--prev") + 1] if "--prev" in argv else None
    noise = json.load(open(os.path.join(HERE, "..", "checks", "MANIFEST.json")))["quiet"]
    pieces = {}
    for k in kinds:
        brief = BRIEF.format(kind=k, what=KINDS[k], margin=run_check.MARGIN, alarms=run_check.FALSE_AT_THRESHOLD,
                             slack=run_check.SLACK, pool=" and POOL" if k == "curved" else "", gives=GIVES[k],
                             seconds=run_check.SECONDS, takes=TAKES[k])
        pieces[k] = {"verifier": "check", "requires": ["shell"], "brief": brief, "data": {"rec": "recording"},
                     "workspace": {"repo": repo, "base": commit},
                     "check": {"file": f"checks/{k}", "image": "python3.13"}}
    pattern = {
        "title": "Second Listen: better searches, each proven on faint planted signals",
        "done_when": "Each kind of signal has a search that finds more planted signals than the pinned one, passed in "
                     "two runs from unrelated runners, with the owner's hidden test passed on it too.",
        "slug": "second-listen-searches",
        "topics": ["seti", "second-listen", "radio", "signal-search", "code"],
        "settings": {"challenge_window_h": 48, "lease_h": 4, "endgame_at": 1, "budget": len(pieces),
                     "patch_max": 60000},
        "data": {"recording": [{"name": "hip17147-a", "keeper": "Breakthrough Listen at Berkeley",
                                "sha256": noise["sha256"]}]},
        "pieces": pieces,
    }
    if prev:
        pattern["prev"] = prev
    print(json.dumps(pattern, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
