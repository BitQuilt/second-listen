"""Measures judge/across.py, the sum across the three scans on the target, on whole slices: an experiment.

    python3 measure/across.py make <slice.npz> <folder> <n>    one slice, kept as slice/fetch.py keeps one, to its
                                                               product and the deeper peaks beside it
    python3 measure/across.py <folder> [slides]                measures every slice made into the folder, writes
                                                               measure/across.json and prints one line of JSON

What `make` writes for slice n.
    product-<n>.bin    the product, by reduce/reduce.py's `reduce` and reduce/packed.py.
    extra-<n>.npz      two things the product does not hold, in the rows of its own peaks tables.
        all_peaks/<scan>/steady           every separate steady peak above 4.0 with no cut at 3,000 rows.
        planted_peaks/<g>/<scan>/steady   the same for the g-th planted line's window in each scan on the target,
                                          from where the window's sums are the whole scan's.
    Why they are needed. The product's peaks tables are the slice's own: a planted line has rows only where its
    first scan crossed the live threshold, which is the very thing this judge is to do without. And a table is cut
    at its 3,000 strongest rows, so a crowded scan's floor is far above 4.0. For this judge to be measured from
    the product alone, the product would have to keep both: about 12 bytes a row, counted below as `deep_rows`.

Two depths are measured, both through the same across().
    kept    the product's own tables and floors. A planted window's peaks are cut at the same scan's floor, so the
            number is what the product would give had it kept the planted windows as deep as it keeps the slice.
    deep    every peak above 4.0, floors of 4.0: what the product would have to keep.

What is counted, for J from 6 to 14 by halves. The task asks for 6 to 10; the rest is there since the background
does not fall to one a slice inside that.
    real       candidates under the header's labels.
    swapped    candidates with scans 1, 3 and 5 counted as on the target.
    slid_off   candidates with the three scans off the target slid together k x STEP channels, for k from 1 to the
               number of slides. The tracks on the target are the real ones and only the veto is broken, so this
               counts what stands on the target at J whatever is off it: a ceiling, not a count of chance.
    slid_on    candidates with the second scan on the target slid k x STEP and the third 2k x STEP. No real line
               keeps its track, so what sums is chance, with each scan's own crowding. This one is not in the
               ask. It is here since it is the one of the three that counts chance alone many times a slice.
`J_star` is the lowest J at which the swapped labels give at most one candidate in the slices measured together.
Each is counted again with a peak asked for in all three scans on the target, judge/across.py's `in_all`, as
`real_whole` and `swapped_whole`, with a J_star, the planted lines found and a gain of its own under `whole`. It
is there since the first run showed what the plain rule's background is: single strong peaks in one scan, each
counted with two floors beside it. The stricter veto, `nothing_off`, was measured once too and moved little.
Three sets are summed: `kept` and `deep` over every slice, and `uncut`, the kept depth over the slices none of
whose steady tables was cut at 3,000 rows.

The planted lines. For each line the scans on the target carry its window's peaks in place of the slice's own, and
a line is found at J where a candidate stands within the product's `planted.near` channels of it. Beside it is the
live judge's word from judge/judge.py: found where the fate is `event`. `half` is the strength at which half the
lines of drifts up to 0.45 Hz/s are found, a straight line between the two strengths of the ladder either side,
and `gain` the live judge's half over this judge's. The ladder has six strengths, so `gain` moves in coarse steps.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "reduce"))
sys.path.insert(0, os.path.join(ROOT, "judge"))
import across as sums  # noqa: E402
import inject  # noqa: E402
import judge  # noqa: E402
import packed  # noqa: E402
import reduce  # noqa: E402

GRID = [6.0 + 0.5 * k for k in range(17)]  # 6 to 14
ASKED = [j for j in GRID if j <= 10.0]
STEP = 3001  # channels a slide moves a scan by, times its number
SLIDES = 20
DEEP = 4.0  # the floor of the deeper tables
REACHED = 0.45  # Hz/s: the fastest drift of the ladder that the steady search covers
MARGIN = 3000  # channels either side of a planted line's places that its tables are cut to
SHOWN = 12  # candidates listed for a slice at most
EVENT_186 = 481944  # the channel of slice 186's one event, a curved line at 1371.880183 MHz


def rows_of(channel, value, drift):
    """Rows of a peaks table."""
    rows = np.zeros(len(channel), dtype=reduce.PEAK)
    rows["channel"], rows["value"], rows["drift"] = channel, value, drift
    return rows


def made(src, folder, n):
    """One slice to its product and the deeper peaks beside it."""
    scans, heads, samples = reduce.loaded(src)
    scans = [np.asarray(x, dtype=np.float32) for x in scans]
    found = [reduce.searched(x) for x in scans]
    header, tables = reduce.reduce(scans, heads, {"samples": samples}, found)
    data = packed.pack(header, tables)
    with open(os.path.join(folder, f"product-{n}.bin"), "wb") as f:
        f.write(data)
    width, heads = int(scans[0].shape[1]), header["heads"]
    on = [i for i, h in enumerate(heads) if h["on"]]
    extra = {}
    for g, w in enumerate(reduce.planted_windows(scans, heads, on, width, inject.plan(samples, heads, width)), 1):
        for i in sorted(w):
            shifted, (lo, hi) = w[i]
            best, drift = shifted["steady"][0][lo:hi], shifted["steady"][1][lo:hi]
            at = separate(best)
            extra[f"planted_peaks/{g}/{i}/steady"] = rows_of(at + lo, best[at], drift[at])
    for i, f in enumerate(found):
        at = separate(f["steady"][0])
        extra[f"all_peaks/{i}/steady"] = rows_of(at, f["steady"][0][at], f["steady"][1][at])
    np.savez(os.path.join(folder, f"extra-{n}.npz"), **extra)
    return {"slice": str(n), "product": packed.name(data), "bytes": len(data)}


def separate(values):
    """The channels of every separate peak above DEEP, by reduce/reduce.py's rule with no cut."""
    top = reduce.maximum_filter1d(values, 2 * reduce.PEAK_APART + 1, mode="constant", cval=-np.inf)
    at = np.flatnonzero((values == top) & (values > np.float32(DEEP)))
    alone = np.ones(len(at), dtype=bool)
    alone[1:] = np.diff(at) > reduce.PEAK_APART
    return at[alone]


def depth(header, tables, extra, deep):
    """A product's header and peaks tables at one depth."""
    if not deep:
        return header, {k: v for k, v in tables.items() if k.startswith("peaks/")}
    h = json.loads(json.dumps(header))
    for held in h["peaks"]["held"]:
        held["steady"] = DEEP
    return h, {f"peaks/{i}/steady": extra[f"all_peaks/{i}/steady"] for i in range(len(header["heads"]))}


def counted(tracks, strict=False):
    """How many candidates a set of tracks gives at each J of the grid."""
    return [len(sums.candidates(tracks, j, in_all=strict)) for j in GRID]


def planted_found(header, peaks, tables, extra):
    """For each planted line, the lowest sum a candidate's J can be for the line to be found: the grid's values at
    which a candidate stands within `near` channels of it, as a list of true and false."""
    heads, out = header["heads"], []
    on = [i for i, h in enumerate(heads) if h["on"]]
    floors = [float(h["steady"]) for h in header["peaks"]["held"]]
    near = header["planted"]["near"]
    steps = [inject.steps_to(h, heads[on[0]]) for h in heads]
    for g, row in enumerate(tables["planted"], 1):
        places = [float(row["channel"]) + float(row["drift"]) * steps[i] for i in range(len(heads))]
        a, b = min(places) - MARGIN, max(places) + MARGIN
        mine = {}
        for i in range(len(heads)):
            rows = peaks[f"peaks/{i}/steady"]
            core = [w for w in tables["windows"] if int(w["group"]) == g and int(w["scan"]) == i]
            if core and f"planted_peaks/{g}/{i}/steady" in extra:
                lo, hi = int(core[0]["lo"]), int(core[0]["hi"])
                inside = extra[f"planted_peaks/{g}/{i}/steady"]
                inside = inside[inside["value"] > np.float32(floors[i])]
                rows = np.concatenate([rows[(rows["channel"] < lo) | (rows["channel"] >= hi)], inside])
            rows = rows[(rows["channel"] >= a) & (rows["channel"] <= b)]
            mine[f"peaks/{i}/steady"] = rows[np.argsort(rows["channel"], kind="stable")]
        tracks = [t for t in sums.across(header, mine, least=GRID[0])
                  if abs(t["channel"] - float(row["channel"])) <= near]
        best = max(tracks, key=lambda t: t["sum"]) if tracks else None
        out.append({"id": int(row["id"]), "found": [bool(sums.candidates(tracks, j)) for j in GRID],
                    "found_whole": [bool(sums.candidates(tracks, j, in_all=True)) for j in GRID],
                    "sum": round(best["sum"], 2) if best else None, "in_scans": best["found"] if best else 0,
                    "off": round(best["off"], 2) if best else None, "still": best["still"] if best else None})
    return out


def half(share):
    """The strength at which half the lines are found: a straight line between the ladder's two strengths either
    side of the first crossing, or nothing where half are never found. `share` is by strength, lowest first."""
    strengths = list(inject.STRENGTHS)
    for k, s in enumerate(share):
        if s >= 0.5:
            if k == 0:
                return strengths[0]
            before = share[k - 1]
            return round(strengths[k - 1] + (0.5 - before) / (s - before) * (strengths[k] - strengths[k - 1]), 2)
    return None


def shown(t):
    """A track as the record keeps it."""
    return {"channel": t["channel"], "frequency_mhz": t["frequency_mhz"], "drift_hz_s": t["drift_hz_s"],
            "sum": round(t["sum"], 2), "found": t["found"], "values": [None if v is None else round(v, 2)
                                                                       for v in t["values"]],
            "off": round(t["off"], 2), "off_found": t["off_found"], "still": t["still"]}


def summed(out, lines, name, names, slides):
    """The counts, the height J_star, the planted lines found and the candidates that are not today's, over some of
    the slices at one depth. Under the largest `empty` of those slices no J is tried: the product cannot tell a
    line from nothing there, and every count is 0 for that reason alone. A planted line whose live fate is
    `crowded` was not judged by the live rule, the product having kept nothing to judge it by, and is left out of
    both sides."""
    per = [out["slices"][n][name] for n in names]
    total = {k: [sum(p[k][j] for p in per) for j in range(len(GRID))]
             for k in ("real", "swapped", "real_whole", "swapped_whole", "slid_off", "slid_on", "slid_off_whole",
                       "slid_on_whole")}
    least = max([max(p["empty_on"], p["empty_off"]) for p in per], default=0.0)
    tried = [j for j, J in enumerate(GRID) if J > least]
    star = next((GRID[j] for j in tried if total["swapped"][j] <= 1), None)
    strict_star = next((GRID[j] for j in tried if total["swapped_whole"][j] <= 1), None)
    star_slid = next((GRID[j] for j in tried if total["slid_on"][j] * 3 <= len(names) * slides), None)
    mine = [x for x in lines if x["slice"] in names]
    reached = [x for x in mine if x["drift_hz_s"] <= REACHED and x["live"] != "crowded"]
    of = [sum(1 for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
    recovery = {}
    for j, J in enumerate(GRID):
        by = [sum(x["found"][j] for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
        strict = [sum(x["found_whole"][j] for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
        recovery[str(J)] = {"found_by_strength": by, "half": half([a / max(1, b) for a, b in zip(by, of)]),
                            "whole_found_by_strength": strict,
                            "whole_half": half([a / max(1, b) for a, b in zip(strict, of)])}
    live_by = [sum(x["live"] == "event" for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
    live_half = half([a / max(1, b) for a, b in zip(live_by, of)])
    at_star = recovery[str(star)] if star is not None else None
    at_strict = recovery[str(strict_star)] if strict_star is not None else None
    strict_new = {}
    for n in names if strict_star is not None else []:
        p = out["slices"][n][name]
        cands = sums.candidates(p["_real"], strict_star, in_all=True)
        fresh = [t for t in cands if all(abs(t["channel"] - c) > 200 for c in p["_live_at"])]
        strict_new[n] = {"candidates": len(cands), "not_todays": len(fresh),
                         "listed": [shown(t) for t in fresh[:SHOWN]]}
    cells, new = [], {}
    if star is not None:
        j = GRID.index(star)
        for s, d in inject.LADDER:
            cell = [x for x in mine if x["strength"] == s and x["drift_hz_s"] == d and x["live"] != "crowded"]
            cells.append({"strength": s, "drift_hz_s": d, "lines": len(cell),
                          "across": sum(x["found"][j] for x in cell),
                          "live": sum(x["live"] == "event" for x in cell)})
        for n in names:
            p = out["slices"][n][name]
            cands = sums.candidates(p["_real"], star)
            fresh = [t for t in cands if all(abs(t["channel"] - c) > 200 for c in p["_live_at"])]
            new[n] = {"candidates": len(cands), "not_todays": len(fresh), "listed": [shown(t) for t in fresh[:SHOWN]]}
    return {
        "depth": name, "slices": list(names), "slide_runs": len(names) * slides, "no_J_tried_at_or_under": least,
        "counts_by_J": {str(J): {k: total[k][j] for k in total} for j, J in enumerate(GRID)},
        "J_star": star, "swapped_at_J_star": total["swapped"][GRID.index(star)] if star is not None else None,
        "J_one_in_three_slid_on": star_slid, "strengths": list(inject.STRENGTHS), "lines_by_strength": of,
        "lines_left_out_crowded": sum(1 for x in mine if x["drift_hz_s"] <= REACHED and x["live"] == "crowded"),
        "live_found_by_strength": live_by, "live_half": live_half, "recovery_by_J": recovery,
        "half_at_J_star": at_star["half"] if at_star else None,
        "gain": round(live_half / at_star["half"], 2) if at_star and at_star["half"] and live_half else None,
        "cells_at_J_star": cells, "new_at_J_star": new,
        "whole": {
            "J_star": strict_star,
            "swapped_at_J_star": total["swapped_whole"][GRID.index(strict_star)] if strict_star is not None else None,
            "real_at_J_star": total["real_whole"][GRID.index(strict_star)] if strict_star is not None else None,
            "slid_on_at_J_star": total["slid_on_whole"][GRID.index(strict_star)] if strict_star is not None else None,
            "found_by_strength_at_J_star": at_strict["whole_found_by_strength"] if at_strict else None,
            "half_at_J_star": at_strict["whole_half"] if at_strict else None,
            "gain": round(live_half / at_strict["whole_half"], 2)
            if at_strict and at_strict["whole_half"] and live_half else None,
            "new_at_J_star": strict_new,
        },
        "planted": mine,
    }


def measured(folder, slides):
    """Everything measured over the slices made into a folder."""
    names = sorted(f[8:-4] for f in os.listdir(folder) if f.startswith("product-") and f.endswith(".bin"))
    out = {"what": "second-listen across 1", "slices": {}, "grid": GRID, "slides": slides, "step": STEP,
           "judge": judge.named(), "reduction": reduce.named()}
    lines = {"kept": [], "deep": []}  # every planted line of every slice: its cell, the live fate, found by J
    for n in names:
        with open(os.path.join(folder, f"product-{n}.bin"), "rb") as f:
            data = f.read()
        header, tables = packed.unpack(data)
        extra = np.load(os.path.join(folder, f"extra-{n}.npz"))
        today = judge.judge(header, tables)
        first = next(h for h in header["heads"] if h["on"])
        live_at = [(e["frequency_mhz"] - first["fch1"]) / first["foff"] for e in today["events"]]
        on = [i for i, h in enumerate(header["heads"]) if h["on"]]
        off = [i for i in range(len(header["heads"])) if i not in on]
        said = {"product": packed.name(data), "bytes": len(data), "live": {"events": today["events"],
                                                                           "counts": today["counts"]},
                "capped": header["peaks"]["capped"],
                "deep_rows": [int(len(extra[f"all_peaks/{i}/steady"])) for i in range(len(header["heads"]))],
                "planted_rows": int(sum(len(extra[k]) for k in extra.files if k.startswith("planted_peaks/")))}
        for name in ("kept", "deep"):
            h, peaks = depth(header, tables, extra, name == "deep")
            real = sums.across(h, peaks, least=GRID[0])
            swapped = sums.across(h, peaks, on=off, least=GRID[0])
            runs_off = [sums.across(h, peaks, slide={i: k * STEP for i in off}, least=GRID[0])
                        for k in range(1, slides + 1)]
            runs_on = [sums.across(h, peaks, slide={on[1]: k * STEP, on[2]: 2 * k * STEP}, least=GRID[0])
                       for k in range(1, slides + 1)]
            slid_off, slid_on = [counted(t) for t in runs_off], [counted(t) for t in runs_on]
            whole_off, whole_on = [counted(t, True) for t in runs_off], [counted(t, True) for t in runs_on]
            found = planted_found(h, peaks, tables, extra)
            for p, live in zip(found, today["planted"]):
                strength, hz_s = inject.LADDER[p["id"]]
                lines[name].append({"slice": n, "id": p["id"], "strength": strength, "drift_hz_s": hz_s,
                                    "live": live["fate"], "found": p["found"], "found_whole": p["found_whole"],
                                    "sum": p["sum"],
                                    "in_scans": p["in_scans"], "off": p["off"], "still": p["still"]})
            said[name] = {
                "floors": [float(x["steady"]) for x in h["peaks"]["held"]],
                "empty_on": round(sums.empty(h, on), 3), "empty_off": round(sums.empty(h, off), 3),
                "tracks": len(real), "real": counted(real), "swapped": counted(swapped),
                "real_whole": counted(real, True), "swapped_whole": counted(swapped, True),
                "slid_off": [sum(c[k] for c in slid_off) for k in range(len(GRID))],
                "slid_on": [sum(c[k] for c in slid_on) for k in range(len(GRID))],
                "slid_off_whole": [sum(c[k] for c in whole_off) for k in range(len(GRID))],
                "slid_on_whole": [sum(c[k] for c in whole_on) for k in range(len(GRID))],
                "_real": real, "_live_at": live_at,
            }
        out["slices"][n] = said

    uncut = [n for n in names if not any(c["steady"] for c in out["slices"][n]["capped"])]
    for title, name, some in (("kept", "kept", names), ("deep", "deep", names), ("uncut", "kept", uncut)):
        out[title] = summed(out, lines[name], name, some, slides)
    # The one real event of slice 186, where that slice was measured: every track within 300 channels of it.
    if "186" in out["slices"]:
        for name in ("kept", "deep"):
            p = out["slices"]["186"][name]
            out[name]["event_186"] = [shown(t) for t in p["_real"] if abs(t["channel"] - EVENT_186) <= 300]
    for n in names:
        for name in ("kept", "deep"):
            del out["slices"][n][name]["_real"], out["slices"][n][name]["_live_at"]
    return out


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "make":
        print(json.dumps(made(sys.argv[2], sys.argv[3], sys.argv[4])))
        sys.exit(0)
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    result = measured(sys.argv[1], int(sys.argv[2]) if len(sys.argv) == 3 else SLIDES)
    with open(os.path.join(HERE, "across.json"), "w") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    print(json.dumps({name: {k: result[name][k] for k in ("slices", "slide_runs", "no_J_tried_at_or_under", "J_star",
                                                         "swapped_at_J_star", "J_one_in_three_slid_on",
                                                         "lines_by_strength", "live_found_by_strength", "live_half",
                                                         "half_at_J_star", "gain", "whole")}
                      for name in ("kept", "deep", "uncut")}, separators=(",", ":")))
