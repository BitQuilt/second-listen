"""Searches one slice of a cadence and keeps what is on the target and not off it.

    python3 slice/cadence.py <slice.npz> <result.json>

A cadence is six scans, the telescope on the target for the first, third and fifth and on another star for the
others. Whatever the telescope picks up from the ground, or from a satellite passing through its sidelobes, is in
the scans off the target too; a signal from the target's direction is in the three on it and none off it.

Each scan is searched with the three pinned searches in search/: steady, for a line that drifts at a steady rate;
curved, for a line whose drift rate changes; blinking, for a line on for three of the sixteen time samples. Each runs
as pinned, its own whitening and all; where a search's whitening is the steady search's to the letter, the one
whitening serves both. A hit of the steady search in the first scan on the target is followed where
its drift carries it: it is an event where it is found again in the third and fifth scans at that place, and where no
scan off the target holds anything there. A steady hit that does not drift is the telescope's own or the ground's,
and is counted and left out. The curved and blinking searches give no drift, so a hit of theirs is looked for within
WIDE channels of where it was, about 840 Hz either way, which a steady drift of half a hertz a second does not leave
across the cadence: it is an event where the same search finds it again there in the third and fifth scans, and where
none of the three searches finds anything there in a scan off the target. Found again is at the hit's own place or
at a place where the first scan held nothing like it: a line that stood beside the hit in the first scan and stands
there still is another line, and a faint hit is not found again in its neighbour. Somewhere in so wide a window
noise alone stands high, so there a search counts as seen only what stands above the height its own noise reaches
in about one such window in a hundred (SEEN). A curved or blinking event's drift is the one the steady search found
best at its place: the straight track that fits it best.

A hit within KEEP_APART channels of a hit of a search before it, in the order steady, curved, blinking, is the same
signal and is counted once. Where the search before it left the signal open, the later search judges it again. A line
that is on for a few samples, or whose drift changes, lifts the steady search's sum too, and the straight track the
steady search lays through it is no measure of its drift: so the steady search's word that such a hit does not
drift, and any search's word that a hit was not found again, is not the last word on it. What a search finds off the
target stands, and so does a later search's finding that a hit has not moved.

Earth turns and goes round the Sun, so the telescope's own motion moves the frequency of anything from the sky: at
these frequencies by some tens of hertz in the twenty minutes between the first scan on the target and the last. A
curved or blinking hit that is still where it was in the third and fifth scans has not moved, and is counted still
and left out as a steady hit that does not drift is: a transmitter that keeps its frequency through the telescope's
motion moves with the telescope, on the ground or standing over the equator as a geostationary satellite does. It is
asked two ways, since a faint line shows in one and not the other: whether the same search holds something there in
both later scans, within what a drift under STILL would carry it, and whether the channel the hit stands highest in,
summed down the whole scan with no drift, stands in the later scans too. This is asked before anything else of such a
hit, since the list of steady hits that are followed is cut at MOST, and in a slice with more still lines than that
the faint ones reach the other two searches untaken.

The searches look for narrow lines, and a burst lifts their sums too. A satellite phone's burst is on for one time
sample and some hundreds of hertz wide, a hundred times a line's width, and its band holds them in every scan, on
the target and off it, at places that have nothing to do with one another: three of them within WIDE of each other
in the three scans on the target, and none so near in the others, read as a blinking line found again. So a curved
or blinking hit is asked how wide it is. Where the scan stands higher at the hit in a box WIDER channels wide, over
three time samples, than in the search's own sum there, the hit is a burst and no line: it is counted wide and left
out, and no hit is found again in one.
"""
import inspect
import json
import os
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "search"))
import blinking  # noqa: E402
import curved  # noqa: E402
import steady  # noqa: E402

KINDS = ("steady", "curved", "blinking")
SEARCHES = {"steady": steady, "curved": curved, "blinking": blinking}
STRONG = steady.THRESHOLD  # a steady hit, in the first scan on the target and in the later ones
FAINT = steady.THRESHOLD - 1.6  # enough, in a scan off the target, to say the thing is there too
BELOW = 1.6  # how far under a search's threshold something counts as there, where it is looked for in a narrow place
# How far under its threshold each search counts something anywhere within WIDE of a hit, in a scan off the target, as
# the thing seen there: down to the height the pinned search's own noise reaches in about one such window in a
# hundred, measured on the checks' noise (slice/kept_test.py --noise). A search pinned in place of one of these is
# measured again.
SEEN = {"steady": 1.6, "curved": 0.8, "blinking": 1.6}
STILL = 0.105  # channels a time sample: a drift under this is no drift
NEAR = 24  # channels either side of where a drift carries a hit to, before its uncertainty is added
WIDE = 300  # channels either side of a curved or blinking hit that it is looked for in the other scans
JITTER = 2  # channels a curved or blinking search may place the same line apart, from one scan to the next
REACH = 4  # channels either side of a curved or blinking hit that its line is looked for with no drift
SKIRT = 0.5  # a thing under this share of another's height, at the other's place, is its skirt or nothing of it
STANDS = 3.5  # a plain sum's height, in units of its noise, that says something stands at a channel named beforehand
WIDER = 64  # channels: a box many times wider than any track of the searches smears a narrow line across
SHORT = 3  # time samples a burst's box is summed over: as many as a blinking line is on for
MOST = 400  # hits of the first scan that are followed, for each search


def same_whitening(a, b):
    """Whether two searches whiten a scan the same way: the same code over the same window."""
    return inspect.getsource(a.whiten) == inspect.getsource(b.whiten) and a.WINDOW == b.WINDOW


SHARED = {kind: same_whitening(SEARCHES[kind], steady) for kind in KINDS}


def plain(z):
    """Each channel's sum down the whole of a whitened scan with no drift, over the three channels centred on it, in
    units of its noise: what a line that keeps its frequency stands highest in."""
    column = z.sum(axis=0, dtype=np.float64) / np.sqrt(z.shape[0])
    return (np.convolve(column, np.ones(3), "same") / np.sqrt(3.0)).astype(np.float32)


def wide(z):
    """Each channel's best sum over SHORT consecutive time samples of a whitened scan, in a box WIDER channels wide
    centred on it, in units of its noise: what a burst far wider than a line stands highest in."""
    box = uniform_filter1d(z, WIDER, axis=1, mode="constant") * np.float32(np.sqrt(WIDER))
    best = np.full(z.shape[1], -np.inf, dtype=np.float32)
    for s in range(z.shape[0] - SHORT + 1):
        np.maximum(best, box[s:s + SHORT].sum(axis=0), out=best)
    return (best / np.float32(np.sqrt(SHORT))).astype(np.float32)


def searched(x):
    """A scan searched by the three searches: for each, its best sum at each channel in units of its noise, and for
    steady the drift that gave it; and beside them the scan's plain sums with no drift and its wide ones."""
    z = steady.whiten(x)
    best, drift = steady.search(z)
    n = len(best)
    c = curved.search(z if SHARED["curved"] else curved.whiten(x))
    c = np.repeat(c, curved.POOL)[:n]
    c = np.concatenate([c, np.full(n - len(c), -np.inf, dtype=np.float32)]) if len(c) < n else c
    b = blinking.search(z if SHARED["blinking"] else blinking.whiten(x))
    return {"steady": (best, drift), "curved": c, "blinking": b, "plain": plain(z), "wide": wide(z)}


def peaks(best, least, apart, most=MOST):
    """The channels where the best sum stands above `least`, strongest first, no two within `apart`."""
    order = np.argsort(-best)
    order = order[best[order] > least][:20000]
    kept = []
    for c in order:
        if all(abs(int(c) - k) > apart for k in kept):
            kept.append(int(c))
        if len(kept) >= most:
            break
    return kept


def best_of(found, kind):
    """A scan's best sums for one search."""
    return found[kind][0] if kind == "steady" else found[kind]


def seen(found, lo, hi):
    """Whether any of the three searches holds something between channels lo and hi of a scan, a window as wide as
    WIDE spans: above the height its own noise reaches there about one time in a hundred."""
    for kind in KINDS:
        if hi > lo and float(best_of(found, kind)[lo:hi].max()) > SEARCHES[kind].THRESHOLD - SEEN[kind]:
            return True
    return False


def narrow(heads, on, i):
    """How many channels either side of a hit's place a line that has not moved may stand in a later scan: what a
    drift under STILL would carry it by then, and JITTER channels more."""
    steps = (heads[i]["tstart"] - heads[on[0]]["tstart"]) * 86400.0 / heads[on[0]]["tsamp"]
    return int(STILL * abs(steps)) + JITTER


def fresh(values, before, lo, hi, w, least):
    """For each channel from lo to hi of a later scan, whether what stands there is new at its place: the first scan
    held nothing within w channels of it that stood SKIRT as high, or what it held was under `least`, the height
    that says something stands in so narrow a place and not noise. A line that stood at its place in the first scan
    too has not come from anywhere, and is another line than a hit that stood elsewhere."""
    n = len(before)
    a, b = max(0, lo - w), min(n, hi + w)
    was = maximum_filter1d(before[a:b], 2 * w + 1, mode="nearest")[lo - a:hi - a]
    return was < np.maximum(SKIRT * values[lo:hi], least)


def burst(found, kind, lo, hi):
    """For each channel from lo to hi of a scan, whether what a curved or blinking search holds there is a burst
    wider than a line: the scan stands higher in a box WIDER channels wide that holds the channel, over three time
    samples, than in the search's own sum at it."""
    n = len(found["wide"])
    a, b = max(0, lo - WIDER // 2), min(n, hi + WIDER // 2)
    around = maximum_filter1d(found["wide"][a:b], WIDER + 1, mode="nearest")[lo - a:hi - a]
    return around > best_of(found, kind)[lo:hi]


def stays(found, heads, on, c, kind):
    """Whether a curved or blinking hit at channel c of the first scan on the target has not moved by the later
    scans on the target, asked two ways. The same search holds something, a little under its threshold, in each
    later scan within what a drift under STILL would carry it by then, and JITTER channels more. Or the channel the
    hit stands highest in with no drift, within REACH of c in the first scan, stands in the later scans too: their
    plain sums there, taken together, above FAINT. Either way what stands at the place is the line and not a skirt:
    a strong line that has moved leaves a skirt where its track crosses the old place, so the place does not count
    where something new at its own place stands within WIDE of it and more than twice as high."""
    first, later, n = on[0], on[1:], len(best_of(found[on[0]], kind))
    if not later:
        return False
    lo_w, hi_w = max(0, c - WIDE), min(n, c + WIDE + 1)

    def itself(i, here, values, before, least):
        new = fresh(values, before, lo_w, hi_w, narrow(heads, on, i), least)
        return not bool((new & (values[lo_w:hi_w] * SKIRT > here)).any())

    def held(i):
        w, least = narrow(heads, on, i), SEARCHES[kind].THRESHOLD - BELOW
        best = best_of(found[i], kind)
        here = float(best[max(0, c - w):min(n, c + w + 1)].max())
        return here > least and itself(i, here, best, best_of(found[first], kind), least)

    if all(held(i) for i in later):
        return True
    lo, hi = max(0, c - REACH), min(n, c + REACH + 1)
    k = lo + int(np.argmax(found[first]["plain"][lo:hi]))
    there = []
    for i in later:
        here = float(found[i]["plain"][max(0, k - 1):k + 2].max())
        if not itself(i, here, found[i]["plain"], found[first]["plain"], STANDS):
            return False
        there.append(here)
    return bool(sum(there) / np.sqrt(len(there)) > FAINT)


def again_in(found, heads, on, c, kind, i):
    """The strongest thing the same search holds within WIDE of a curved or blinking hit in a later scan on the
    target that can be the hit found again: at the hit's own place, or new at its place, and a line there and no
    burst. A line that stood where it stands in the first scan too is another line, and a hit is not found again in
    its neighbour."""
    best = best_of(found[i], kind)
    n, w = len(best), narrow(heads, on, i)
    lo, hi = max(0, c - WIDE), min(n, c + WIDE + 1)
    own = np.abs(np.arange(lo, hi) - c) <= w
    may = own | fresh(best, best_of(found[on[0]], kind), lo, hi, w, SEARCHES[kind].THRESHOLD - BELOW)
    may &= ~burst(found[i], kind, lo, hi)
    return float(best[lo:hi][may].max()) if may.any() else float("-inf")


def judged(found, heads):
    """The events of a slice from what the searches found in each of its scans, with the counts of what was left out
    and why: each hit of the first scan on the target counted once, under what the last search to judge it said."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    off = [i for i, h in enumerate(heads) if not h["on"]]
    first = on[0]
    h = heads[first]
    best0, drift0 = found[first]["steady"]
    n = len(best0)
    out, counts = [], {"hits": 0, "still": 0, "wide": 0, "off_target_too": 0, "not_again": 0}
    places = []  # each hit of the first scan: its channel, what became of it, and the search that said so

    def steady_fate(c):
        """What becomes of a steady hit: still, seen off the target or not found again where its drift carries it,
        or an event with its strength in the later scans."""
        d = float(drift0[c])
        if abs(d) < STILL:
            return "still", None

        def window(i):
            steps = (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]
            p = int(round(c + d * steps))
            w = int(NEAR + 0.25 * abs(d) * abs(steps))
            return max(0, p - w), min(n, p + w + 1)

        if any(float(found[i]["steady"][0][slice(*window(i))].max(initial=-np.inf)) > FAINT for i in off):
            return "off_target_too", None
        again = []
        for i in on[1:]:
            lo, hi = window(i)
            if hi <= lo:
                break
            k = lo + int(np.argmax(found[i]["steady"][0][lo:hi]))
            if float(found[i]["steady"][0][k]) > STRONG and abs(float(found[i]["steady"][1][k]) - d) < 0.6:
                again.append(float(found[i]["steady"][0][k]))
        if len(again) < len(on) - 1:
            return "not_again", None
        return "event", again

    def other_fate(c, kind):
        """What becomes of a curved or blinking hit: one that has not moved, a burst wider than a line, one seen off
        the target within WIDE of it, one the same search does not find again there in every later scan on the
        target, or an event. Found again is at its own place or somewhere new, not in a line that stood beside it
        all along."""
        if stays(found, heads, on, c, kind):
            return "still", None
        if bool(burst(found[first], kind, c, c + 1)[0]):
            return "wide", None
        lo, hi = max(0, c - WIDE), min(n, c + WIDE + 1)
        if any(seen(found[i], lo, hi) for i in off):
            return "off_target_too", None
        again = [again_in(found, heads, on, c, kind, i) for i in on[1:]]
        if not all(a > SEARCHES[kind].THRESHOLD for a in again):
            return "not_again", None
        return "event", again

    def event(c, kind, again):
        out.append({"frequency_mhz": round(h["fch1"] + h["foff"] * c, 6),
                    "drift_hz_s": round(float(drift0[c]) * h["foff"] * 1e6 / h["tsamp"], 2), "kind": kind,
                    "strength": [round(float(best_of(found[first], kind)[c]), 1)] + [round(a, 1) for a in again]})

    for kind in KINDS:
        s = SEARCHES[kind]
        for c in peaks(best_of(found[first], kind), s.THRESHOLD, s.KEEP_APART):
            near = [p for p in places if abs(c - p["c"]) <= s.KEEP_APART] if kind != "steady" else []
            if near:
                # The same signal as a hit of a search before it. It is judged again only where that search left it
                # open: the steady search's word that it does not drift, or any search's that it was not found again.
                p = min(near, key=lambda q: abs(c - q["c"]))
                left_open = p["fate"] == "not_again" or (p["fate"] == "still" and p["kind"] == "steady")
                if not left_open or any(q["fate"] == "event" for q in near):
                    continue
                fate, again = other_fate(c, kind)
                counts[p["fate"]] -= 1
                p["fate"], p["kind"] = fate, kind
            else:
                fate, again = steady_fate(c) if kind == "steady" else other_fate(c, kind)
                places.append({"c": c, "fate": fate, "kind": kind})
                counts["hits"] += 1
            if fate == "event":
                event(c, kind, again)
            else:
                counts[fate] += 1

    out.sort(key=lambda e: e["frequency_mhz"])
    return out, counts


def events(scans, heads):
    """The events of a slice, with the counts of what was left out and why."""
    return judged([searched(x) for x in scans], heads)


def said(evs):
    """The events as one line, the same on any machine that found the same events."""
    if not evs:
        return "none"
    return "; ".join(f'{e["frequency_mhz"]:.6f} MHz at {e["drift_hz_s"]:+.2f} Hz/s ({e["kind"]})' for e in evs)


if __name__ == "__main__":
    z = np.load(sys.argv[1])
    heads = json.loads(str(z["heads"]))
    scans = [z[f"scan{i}"] for i in range(len(heads))]
    evs, counts = events(scans, heads)
    result = {"samples": str(z["name"]), "events": said(evs), "counts": counts, "list": evs}
    json.dump(result, open(sys.argv[2], "w"), indent=1)
    print(json.dumps(result))
