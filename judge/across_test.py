"""Holds judge/across.py to three things a sum across the scans is for, on products made from the checks' noise.

    python3 judge/across_test.py    one line of JSON, and 0 where everything holds

It needs no network: six windows of checks/noise.h5 stand for the six scans of a cadence, lines are planted through
reduce/inject.py, the product is made by reduce/reduce.py, and both judges read the product alone.

Four lines are planted, each drifting DRIFT channels a time sample, one transmitter each across the whole cadence.
    faint     in the three scans on the target, at strength FAINT. The steady search's sum is under its threshold
              in at least one of them, so today's judge, judge/judge.py, gives no event there. The sum across the
              three scans is to find it: a candidate at J within NEAR_BY channels, found in all three scans.
    both      in all six scans, at strength CLEAR. The same sum off the target reaches J, so it is vetoed: a track
              stands there and it is no candidate.
    off       in the three scans off the target only, at strength FAINT. It is no candidate under the real labels.
              Under the labels swapped it is one, and `faint` is not.
    The slide. With the three scans off the target slid SLIDE channels, `both` is a candidate: the tie between its
    place on the target and off it is broken, which is what a slide is for.
    The crowd. With CROWD peaks put beside the faint line's place in one scan off the target, none of them on its
    track, the line is a candidate as before, its place is busy, and with `not_busy` it is no candidate. With the
    same peaks put in a scan on the target its place is not busy, since a strong line may raise its own.
Last, the same product is judged twice and the two answers are to be equal, value for value.

The planted lines, scored from the product alone. The cadence is reduced again with a samples name, so the ladder of
reduce/inject.py is planted, and for TRIED of its lines the tables judge/across.py's `with_planted` gives are held
to the same tables made from the scans themselves: the line added to each whole scan on the target, the scan
searched, its separate peaks taken above the floor of the scan's own table, and those rows put in place of the
slice's from the window's `lo` up to its `hi`. The two are to be the same rows, value for value, and the scans off
the target the slice's own.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "reduce"))
sys.path.insert(0, os.path.join(ROOT, "checks"))
import across  # noqa: E402
import inject  # noqa: E402
import judge  # noqa: E402
import packed  # noqa: E402
import plant  # noqa: E402
import reduce  # noqa: E402

NOISE = os.path.join(ROOT, "checks", "noise.h5")
WIDTH = 16384  # channels a scan of the test holds
FROM = (100000, 250000, 400000, 550000, 700000, 850000)  # where each scan's window begins in the noise
BETWEEN = 0.004  # days from one scan's start to the next
DRIFT = 0.5  # channels a time sample
FAINT, CLEAR = 8.5, 14.0
PLACES = {"faint": 3000.0, "both": 7000.0, "off": 11000.0}
J = 9.0
NEAR_BY = 60  # channels from a line's place that a track is the line's
SLIDE = 3000
CROWD = 60  # peaks put within a thousand channels of the faint line, in one scan
SAMPLES = "sha256:" + "7" * 64  # the name the ladder is planted for
TRIED = 3  # planted lines whose tables are made a second time from the scans


def cadence():
    """Six scans of noise with the three lines planted, their headers, and the first scan on the target's."""
    x, attrs, _root = plant.load(NOISE)
    scans = [np.array(x[:, a:a + WIDTH], dtype=np.float32) for a in FROM]
    del x
    heads = [{"fch1": float(attrs["fch1"]), "foff": float(attrs["foff"]), "tsamp": float(attrs["tsamp"]),
              "tstart": float(attrs["tstart"]) + i * BETWEEN, "on": i % 2 == 0} for i in range(6)]
    for name, strength, into in (("faint", FAINT, (0, 2, 4)), ("both", CLEAR, range(6)), ("off", FAINT, (1, 3, 5))):
        row = np.zeros((), dtype=inject.ROW)
        row["channel"], row["drift"], row["strength"] = PLACES[name], DRIFT, strength
        for i in into:
            inject.add(scans[i], 0, heads[i], heads[0], row)
    return scans, heads


def at(tracks, place):
    """The tracks within NEAR_BY channels of a place."""
    return [t for t in tracks if abs(t["channel"] - place) <= NEAR_BY]


def from_scans(scans, heads, header, tables, g):
    """The steady peaks tables the g-th planted line is judged by, made from the scans and not from the product's
    planted_peaks: the line added to each whole scan on the target that holds a window of it."""
    out = {}
    for i in range(len(heads)):
        rows = np.array(tables[f"peaks/{i}/steady"])
        for w in tables["windows"]:
            if int(w["group"]) != g or int(w["scan"]) != i:
                continue
            x = scans[i].copy()
            inject.add(x, 0, heads[i], heads[0], tables["planted"][g - 1])
            best, drift = reduce.searched(x)["steady"]
            at = reduce.separate(best, header["peaks"]["held"][i]["steady"])[0]
            at = at[(at >= int(w["lo"])) & (at < int(w["hi"]))]
            put = np.zeros(len(at), dtype=reduce.PEAK)
            put["channel"], put["value"], put["drift"] = at, best[at], drift[at]
            rows = np.concatenate([rows[(rows["channel"] < int(w["lo"])) | (rows["channel"] >= int(w["hi"]))], put])
            rows = rows[np.argsort(rows["channel"], kind="stable")]
        out[f"peaks/{i}/steady"] = rows
    return out


def planted_held(scans, heads):
    """Whether `with_planted` gives, for TRIED planted lines, the tables made from the scans, and how many rows were
    set beside each other in the lines' windows."""
    header, tables = packed.unpack(packed.pack(*reduce.reduce(scans, heads, {"samples": SAMPLES})))
    scored = [g for g in range(1, len(tables["planted"]) + 1) if g not in header["planted"]["without_peaks"]]
    same, rows = bool(scored), 0
    for g in scored[::max(1, len(scored) // TRIED)][:TRIED]:
        mine, theirs = across.with_planted(header, tables, g), from_scans(scans, heads, header, tables, g)
        for i, h in enumerate(heads):
            a, b = mine[f"peaks/{i}/steady"], theirs[f"peaks/{i}/steady"]
            same = same and a.dtype == b.dtype and a.tobytes() == b.tobytes()
            same = same and (h["on"] or a.tobytes() == np.array(tables[f"peaks/{i}/steady"]).tobytes())
        rows += int((tables["planted_peaks/steady"]["group"] == g).sum())
    none = [g for g in header["planted"]["without_peaks"] if across.with_planted(header, tables, g) is not None]
    return same and rows > 0 and not none, {"lines": len(tables["planted"]), "scored": len(scored), "rows": rows}


def crowded(header, tables, scan):
    """The tracks at the faint line with CROWD peaks at the floor put beside it in one scan, each with a drift no
    track there has."""
    mine = dict(tables)
    rows = mine[f"peaks/{scan}/steady"]
    put = np.zeros(CROWD, dtype=rows.dtype)
    put["channel"] = PLACES["faint"] + 300 + 10 * np.arange(CROWD)
    put["value"], put["drift"] = header["peaks"]["held"][scan]["steady"], 90.0
    rows = np.concatenate([rows, put])
    mine[f"peaks/{scan}/steady"] = rows[np.argsort(rows["channel"], kind="stable")]
    return at(across.across(header, mine), PLACES["faint"])


def main():
    scans, heads = cadence()
    data = packed.pack(*reduce.reduce(scans, heads, {}))
    header, tables = packed.unpack(data)
    steps = (heads[1]["tstart"] - heads[0]["tstart"]) * 86400.0 / heads[0]["tsamp"]
    swapped_place = {k: v + DRIFT * steps for k, v in PLACES.items()}  # a track's channel is at scan 1's start then

    today = judge.judge(header, tables)
    first = heads[0]
    events_at = [e for e in today["events"]
                 if abs((e["frequency_mhz"] - first["fch1"]) / first["foff"] - PLACES["faint"]) <= 200]
    real = across.across(header, tables)
    swapped = across.across(header, tables, on=[1, 3, 5])
    slid = across.across(header, tables, slide={1: SLIDE, 3: SLIDE, 5: SLIDE})
    faint = at(across.candidates(real, J), PLACES["faint"])
    both = at(real, PLACES["both"])
    crowd = crowded(header, tables, 1)
    threshold = header["searches"]["steady"]["threshold"]

    held = {
        "today's judge gives no event at the faint line": not events_at,
        "the faint line is under the threshold in a scan": bool(faint) and faint[0]["found"] == 3
        and min(faint[0]["values"]) < threshold,
        "the sum finds the faint line": len(faint) == 1,
        "the line in all six scans is a track": len(both) == 1 and both[0]["sum"] >= J,
        "and is vetoed": not at(across.candidates(real, J), PLACES["both"]) and bool(both) and both[0]["off"] >= J,
        "the line off the target is no candidate": not at(across.candidates(real, J), PLACES["off"]),
        "swapped labels find the line off the target": len(at(across.candidates(swapped, J),
                                                              swapped_place["off"])) == 1,
        "and not the one on it": not at(across.candidates(swapped, J), swapped_place["faint"]),
        "a slide frees the vetoed line": len(at(across.candidates(slid, J), PLACES["both"])) == 1,
        "the faint line's place is not busy": bool(faint) and not faint[0]["busy"],
        "a crowd off the target makes it busy, and only not_busy leaves it out": (
            len(across.candidates(crowd, J, in_all=True)) == 1
            and not across.candidates(crowd, J, in_all=True, not_busy=True)),
        "a crowd on the target does not": len(across.candidates(crowded(header, tables, 2), J, in_all=True,
                                                                not_busy=True)) == 1,
        "nothing else is a candidate": len(across.candidates(real, J)) == 1,
        "the same product gives the same tracks": across.across(header, tables) == real,
        "the floor is the one asked for": all(h["steady"] == reduce.PEAK_FLOOR["steady"]
                                              for h in header["peaks"]["held"]),
    }
    held["a planted line's tables from the product are the ones made from the scans"], planted = planted_held(
        scans, heads)
    passed = all(held.values())
    print(json.dumps({
        "passed": passed, "held": held, "J": J, "product": packed.name(data), "bytes": len(data),
        "faint": [{k: t[k] for k in ("channel", "sum", "values", "off", "found")} for t in faint],
        "both": [{k: t[k] for k in ("channel", "sum", "off", "off_found")} for t in both],
        "empty": round(across.empty(header, [0, 2, 4]), 3),
        "candidates": {"real": len(across.candidates(real, J)), "swapped": len(across.candidates(swapped, J)),
                       "slid": len(across.candidates(slid, J))},
        "planted": planted, "tracks": len(real), "numpy": np.__version__, "python": sys.version.split()[0]}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
