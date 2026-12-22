"""An experiment: judges a slice by one sum across its three scans on the target, from the product alone.

    python3 judge/across.py <packed product file> [J]    prints the tracks that stand at J or above (9.5 unless said)
                                                         and how many planted lines are candidates there

    across(header, tables, on=None, slide=None, least=None) -> tracks
    candidates(tracks, J) -> the tracks that are candidates at the height J
    with_planted(header, tables, g) -> the peaks tables the g-th planted line is judged by
    planted_tracks(header, tables, g, least=None) -> the tracks that stand at the g-th planted line

This is not the answer a reading gives. judge/judge.py is. It is here to be measured: measure/across.py does that.

Today's judge wants the steady search to cross its full threshold in each scan on the target separately. Here the
three are summed, so a line too faint for any one scan can still stand. It reads only peaks/<scan>/steady, every
scan's separate peaks above a floor, and the header: no sums around the hits, no archive.

A track is a line through the cadence: a channel at the first moment of the first scan on the target, and a drift.
    Every steady peak of every scan on the target seeds one, not the first scan's alone. Its drift is followed to
    the other two scans on the target: the place is the live judge's, round(channel + drift x samples between), and
    so is the width either side, NEAR + a quarter of the drift x samples between. The strongest peak there whose
    own drift is within AGREES of the seed's is the line again.
    The statistic, `sum`, is the three values added and divided by the square root of three.
    A scan with no such peak is counted as its table's floor, the header's peaks.held, with nothing taken off.
    That is the most the scan can hold there, so `sum` is a ceiling wherever `found` is under 3. It is fair in one
    sense only: the labels swapped and the slides are counted the same way, so a height J means the same number of
    chance tracks whatever the rule gives a lone peak. It is not a measurement of the line. Where a table was cut
    at 3,000 rows its floor is high, and three empty scans already sum to the floor x the square root of three:
    under that height the product cannot tell a line from nothing, and `candidates` gives none.
    The veto, `off`, is the same statistic through the three scans off the target along the same track, a scan
    with no peak counted as its floor. A track is vetoed at J where `off` reaches J: what would be a candidate off
    the star is a line off the star. A ceiling vetoes too, so nothing passes under the floors' own sum.
    `candidates` has a stricter veto beside it, with no height: any agreeing peak off the target along the track.
    What the floor rule costs. One strong peak in one scan sums high with the floor counted twice beside it, so a
    burst in a single scan is a candidate at any J. measure/across.py found those to be nearly all of the
    background, so `candidates` can also ask for a peak in all three scans, `in_all`.
    Busy places. What then passes that is not there stands in crowds: at a few frequencies each scan holds ten
    peaks or more where it would hold two, on the target and off it alike, as something of ours a few hundred hertz
    wide gives. A crowd sums high along some drift or other, and the veto along the one track misses it. So each
    track says whether its place is `busy`: whether the three scans not counted as on the target hold, within
    BUSY_WITHIN channels of the track's place, more peaks than their tables' own mean there by BUSY_BY times its
    square root. Only the other scans are counted, since a strong line raises peaks beside itself in its own. With
    `not_busy`, `candidates` leaves such places out. It needs the whole tables: cut ones have another mean.
    The ground. A seed whose drift is under STILL is still, the live judge's rule for a steady hit. So is a track
    whose places in the first and last scans that hold it lie nearer than STILL x the samples between: it has not
    moved, whatever one scan's drift said.
    One track a place. Tracks are taken strongest first and none within the steady search's keep_apart channels of
    one taken, as the live judge lists its hits. A still track holds its place like any other.

The planted lines are judged from the product alone too. The product keeps each planted line's separate peaks,
planted_peaks/steady: the peaks of the line's window in each scan on the target, the line added, taken as the scan's
own are and above the floor that holds in the scan's own table. `with_planted` gives the tables planted line g is
judged by: the slice's own, with the rows of g's windows in place of the slice's rows there, from each window's `lo`
up to its `hi`, and the scans off the target as they are. `planted_tracks` runs `across` over them and gives the
tracks within the header's planted.near channels of the line. A line in a place too full to keep its peaks, the
header's planted.without_peaks, is not scored: both give None for it.

`on` is which scans count as on the target: the header's labels unless given. Any other three give a background,
as do slides: `slide` maps a scan to a number of channels its peaks are moved by, wrapped at the slice's end, which
breaks the tie between a line's places in two scans and keeps each scan's own crowding.

Only +, -, x, /, the square root of three, comparisons and exact selections decide anything here, in 64-bit floats,
so the same product gives the same tracks on every machine. STILL, NEAR and keep_apart are read from the product's
header; AGREES is judge/judge.py's.
"""
import bisect
import json
import os
import sys

import numpy as np

if int(np.__version__.split(".")[0]) < 2:
    raise SystemExit("judge/across.py needs numpy 2 or later: numpy 1 widens 32-bit floats another way")

AGREES = 0.6  # channels a time sample: how near a peak's drift is to the seed's, to be the line again (judge.py's)
BUSY_WITHIN = 1000  # channels either side of a track's place that its neighbours off the target are counted in
BUSY_BY = 3.0  # square roots of the mean count over it at which a place is busy
ROOT3 = float(np.sqrt(np.float64(3.0)))
PEAK = np.dtype([("channel", "<u4"), ("value", "<f4"), ("drift", "<f4")])  # a row of a peaks table


def table(rows, n, shift):
    """One scan's steady peaks, lowest channel first, each moved `shift` channels and wrapped at the slice's end."""
    channel = (rows["channel"].astype(np.int64) + int(shift)) % n
    order = np.lexsort((rows["value"].astype(np.float64), channel))
    return (channel[order], rows["value"].astype(np.float64)[order], rows["drift"].astype(np.float64)[order])


def looked(scan, c, d, between, near):
    """For each seed at channel c drifting d, the strongest peak of a scan `between` time samples later that stands
    where the drift carries the seed and whose own drift agrees: its value and channel, -inf and -1 where none."""
    channel, value, drift = scan
    p = np.rint(c + d * between).astype(np.int64)
    w = np.floor(near + 0.25 * np.abs(d) * abs(between)).astype(np.int64)
    lo, hi = np.searchsorted(channel, p - w, "left"), np.searchsorted(channel, p + w, "right")
    best, at = np.full(len(c), -np.inf), np.full(len(c), -1, dtype=np.int64)
    k = 0
    while True:
        live = np.flatnonzero(lo + k < hi)
        if not len(live):
            return best, at
        j = lo[live] + k
        better = (np.abs(drift[j] - d[live]) < AGREES) & (value[j] > best[live])
        best[live[better]], at[live[better]] = value[j[better]], channel[j[better]]
        k += 1


def busy(scans, n, c):
    """Whether the place at channel c is a crowd in these scans, given as `table` gives them: more peaks within
    BUSY_WITHIN of it, over the scans together, than the mean of their tables by BUSY_BY times its square root."""
    count = sum(int(np.searchsorted(channel, c + BUSY_WITHIN, "right") - np.searchsorted(channel, c - BUSY_WITHIN))
                for channel, _value, _drift in scans)
    mean = sum(len(channel) for channel, _value, _drift in scans) * (2 * BUSY_WITHIN + 1) / n
    return bool(count >= mean + BUSY_BY * float(np.sqrt(np.float64(mean))))


def across(header, tables, on=None, slide=None, least=None):
    """The tracks of a slice, strongest first, one a place: each with its sum over the scans counted as on the
    target, the same sum off it, and whether it is still. `least` leaves out the tracks whose sum is under it."""
    heads, n = header["heads"], int(header["channels"])
    on = sorted(int(i) for i in (on if on is not None else [i for i, h in enumerate(heads) if h["on"]]))
    off = [i for i in range(len(heads)) if i not in on]
    if len(on) != 3 or len(off) != 3:
        raise ValueError("three scans on the target and three off it are wanted")
    still, near = float(header["cut_with"]["still"]), float(header["cut_with"]["near"])
    apart = int(header["searches"]["steady"]["keep_apart"])
    floors = [float(h["steady"]) for h in header["peaks"]["held"]]
    first = heads[on[0]]
    steps = [(float(h["tstart"]) - float(first["tstart"])) * 86400.0 / float(first["tsamp"]) for h in heads]
    scans = [table(tables[f"peaks/{i}/steady"], n, (slide or {}).get(i, 0)) for i in range(len(heads))]

    parts = []
    for s in on:
        c, v, d = (a.copy() for a in scans[s])
        c = c.astype(np.float64)
        values, places = np.zeros((len(c), 3)), np.full((len(c), 3), -1, dtype=np.int64)
        for t, i in enumerate(on):
            if i == s:
                values[:, t], places[:, t] = v, scans[s][0]
            else:
                values[:, t], places[:, t] = looked(scans[i], c, d, steps[i] - steps[s], near)
        beside = np.stack([looked(scans[i], c, d, steps[i] - steps[s], near)[0] for i in off], axis=1)
        parts.append((np.full(len(c), s), c - d * steps[s], d, values, places, beside))
    seed = np.concatenate([p[0] for p in parts])
    c0, d = np.concatenate([p[1] for p in parts]), np.concatenate([p[2] for p in parts])
    values, places = np.concatenate([p[3] for p in parts]), np.concatenate([p[4] for p in parts])
    beside = np.concatenate([p[5] for p in parts])

    there, there_off = values > -np.inf, beside > -np.inf
    filled = np.where(there, values, np.array([floors[i] for i in on]))
    filled_off = np.where(there_off, beside, np.array([floors[i] for i in off]))
    total = (filled[:, 0] + filled[:, 1] + filled[:, 2]) / ROOT3
    total_off = (filled_off[:, 0] + filled_off[:, 1] + filled_off[:, 2]) / ROOT3

    # Has not moved: the first and last scans that hold the track, and the samples between them.
    t_first, t_last = np.argmax(there, axis=1), 2 - np.argmax(there[:, ::-1], axis=1)
    rows = np.arange(len(seed))
    moved = np.abs(places[rows, t_last] - places[rows, t_first]).astype(np.float64)
    span = np.abs(np.array([steps[i] for i in on])[t_last] - np.array([steps[i] for i in on])[t_first])
    stays = (np.abs(d) < still) | ((t_last > t_first) & (moved < still * span))

    order = np.lexsort((seed, c0, -total))
    if least is not None:
        order = order[total[order] >= least]
    hz = float(first["foff"]) * 1e6 / float(first["tsamp"])
    taken, out = [], []
    for r in order:
        c = float(c0[r])
        k = bisect.bisect_left(taken, c)
        if (k < len(taken) and taken[k] - c <= apart) or (k and c - taken[k - 1] <= apart):
            continue
        taken.insert(k, c)
        out.append({
            "channel": round(c, 2),
            "frequency_mhz": round(float(first["fch1"]) + float(first["foff"]) * c, 6),
            "drift": float(d[r]),
            "drift_hz_s": round(float(d[r]) * hz, 4),
            "sum": float(total[r]),
            "found": int(there[r].sum()),
            "values": [float(x) if x > -np.inf else None for x in values[r]],
            "places": [int(x) for x in places[r]],
            "off": float(total_off[r]),
            "off_found": int(there_off[r].sum()),
            "off_values": [float(x) if x > -np.inf else None for x in beside[r]],
            "still": bool(stays[r]),
            "busy": busy([scans[i] for i in off], n, c),
            "seed": int(seed[r]),
        })
    return out


def with_planted(header, tables, g):
    """The steady peaks tables the g-th planted line is judged by, from the product alone: the slice's own, with the
    rows of the line's windows in place of the slice's rows there in each scan on the target that holds one, and the
    scans off the target as they are. None where the product kept no peaks for the line, its place being too full."""
    if int(g) in [int(x) for x in header["planted"]["without_peaks"]]:
        return None
    mine = tables["planted_peaks/steady"]
    mine = mine[mine["group"] == g]
    out = {}
    for i in range(len(header["heads"])):
        rows = tables[f"peaks/{i}/steady"]
        for w in tables["windows"]:
            if int(w["group"]) != g or int(w["scan"]) != i:
                continue
            inside = mine[mine["scan"] == i]
            put = np.zeros(len(inside), dtype=PEAK)
            for field in PEAK.names:
                put[field] = inside[field]
            outside = (rows["channel"] < int(w["lo"])) | (rows["channel"] >= int(w["hi"]))
            rows = np.concatenate([rows[outside].astype(PEAK), put])
            rows = rows[np.argsort(rows["channel"], kind="stable")]
        out[f"peaks/{i}/steady"] = rows
    return out


def planted_tracks(header, tables, g, least=None):
    """The tracks that stand within the header's planted.near channels of the g-th planted line, the line judged by
    `with_planted`: None where the product kept no peaks for the line."""
    peaks = with_planted(header, tables, g)
    if peaks is None:
        return None
    place, near = float(tables["planted"][g - 1]["channel"]), float(header["planted"]["near"])
    return [t for t in across(header, peaks, least=least) if abs(t["channel"] - place) <= near]


def empty(header, scans):
    """What three scans with no peak sum to: the floors of their tables over the square root of three. Under this
    height the product cannot tell a line from nothing in them."""
    return sum(float(header["peaks"]["held"][i]["steady"]) for i in scans) / ROOT3


def candidates(tracks, J, nothing_off=False, in_all=False, not_busy=False):
    """The tracks that are candidates at the height J: not still, a sum of J or more on the target, under J off.
    With `nothing_off` the veto is stricter and has no height: any peak off the target along the track vetoes.
    With `in_all` a track is to hold a peak in all three scans on the target, so its sum is a measurement and no
    ceiling: one strong peak in one scan, with the floor counted twice beside it, is then no candidate. With
    `not_busy` a track in a busy place is none either."""
    return [t for t in tracks if not t["still"] and t["sum"] >= J and t["off"] < J
            and not (nothing_off and t["off_found"]) and not (in_all and t["found"] < 3)
            and not (not_busy and t["busy"])]


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reduce"))
    import packed

    with open(sys.argv[1], "rb") as f:
        data = f.read()
    J = float(sys.argv[2]) if len(sys.argv) == 3 else 9.5
    header, tables = packed.unpack(data)
    tracks = across(header, tables, least=J)
    lines = [planted_tracks(header, tables, g, least=J) for g in range(1, len(tables["planted"]) + 1)]
    print(json.dumps({"product": packed.name(data), "J": J, "tracks": len(tracks),
                      "candidates": candidates(tracks, J),
                      "planted": {"lines": len(lines), "not_scored": sum(1 for t in lines if t is None),
                                  "candidates": sum(1 for t in lines if t and candidates(t, J))}},
                     separators=(",", ":")))
