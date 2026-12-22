"""Measures judge/across.py, the sum across the three scans on the target, on whole slices: an experiment.

    python3 measure/across.py make <slice.npz> <folder> <n>    one slice, kept as slice/fetch.py keeps one, to its
                                                               product and the deeper peaks beside it
    python3 measure/across.py <folder> [slides] [--out=FILE]   measures every slice made into the folder, writes
                                                               measure/across.json, or the file named, and prints
                                                               one line of JSON
    python3 measure/across.py --rule <rule.json> <folder> [slides] [--out=FILE]
                                                               holds a rule written down beforehand to the slices
                                                               it names, from their products alone, writes
                                                               measure/across-<first>-<last>.json, or the file
                                                               named, and prints one line of JSON

What `--rule` reads and gives. The folder holds product-<n>.bin for each slice the rule names, as reduce/reduce.py
writes one, and nothing else is read: no extra peaks, no archive. The rule file gives the height J and the slices,
and the rest is as measure/across-rule.json says it: a candidate is judge/across.py's with in_all, and with not_busy
where the rule file says so, the lines are the planted lines of drifts up to 0.45 Hz/s judged through
`with_planted`, the live rule finds a line where its fate is `event`, and a gain is claimed where the low end of the
ratio's 95% interval is above 1 and the swapped labels give at most one candidate over the slices. Nothing here
chooses a height. The background is this rule's candidates with the labels swapped, and with the second and third
scans on the target slid k x STEP and 2k x STEP for k up to the slides, beside the live rule's events under the real
labels. The answer keeps the rule file's hash and each product's name, and the two judges' finds line by line, as
pairs. The ratio's interval is from numpy's generator (`spread`), which no rule here holds to be the same on every
machine: the whole answer for slice 169 alone was the same under the three Pythons it was run with on 20 December
2026.

What `make` writes for slice n.
    product-<n>.bin    the product, by reduce/reduce.py's `reduce` and reduce/packed.py.
    extra-<n>.npz      what the deep measure below reads and the product does not hold, in the rows of its own
                       peaks tables. The kept measure reads none of it.
        all_peaks/<scan>/steady           every separate steady peak above 4.0 with no cut at 3,000 rows.
        planted_peaks/<g>/<scan>/steady   the same for the g-th planted line's window in each scan on the target,
                                          from where the window's sums are the whole scan's.

Two depths are measured, both through the same across().
    kept    the product alone. The slice's own peaks tables and floors, and each planted line judged by
            judge/across.py's `with_planted`: the product's planted_peaks/steady, the line's window in each scan
            on the target at the depth of that scan's own table, in place of the slice's rows there. A planted line
            the product kept no peaks for, its place being too full (the header's planted.without_peaks), is not
            scored by either rule at this depth, and is counted as `lines_left_out_without_peaks`.
    deep    every peak above 4.0, floors of 4.0, from extra-<n>.npz: what a product with no cut at 3,000 rows
            would give. A table is cut at its 3,000 strongest rows, so a crowded scan's floor is far above 4.0;
            keeping every row would cost about 12 bytes each, counted below as `deep_rows`.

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
`J_star` is the lowest J, more than CLEAR above the floors' sum, at which the swapped labels give at most one
candidate in the slices measured together. Three scans with no peak sum to their floors over the square root of
three, 6.93 where the floors are 4.0. Within CLEAR of that a candidate is any three peaks barely over their floors,
and one peak barely over a floor off the target vetoes a line: such a J is counted and never chosen.
Each is counted again with a peak asked for in all three scans on the target, judge/across.py's `in_all`, as
`real_whole` and `swapped_whole`, with a J_star, the planted lines found and a gain of its own under `whole`. It
is there since the first run showed what the plain rule's background is: single strong peaks in one scan, each
counted with two floors beside it. The stricter veto, `nothing_off`, was measured once too and moved little.
Three sets are summed: `kept` and `deep` over every slice, and `uncut`, the kept depth over the slices none of
whose steady tables was cut at 3,000 rows.

The planted lines. For each line the scans on the target carry its window's peaks in place of the slice's own, and
a line is found at J where a candidate stands within the product's `planted.near` channels of it. Beside it is the
live judge's word from judge/judge.py: found where the fate is `event`. A line whose fate is `crowded` is counted
as not found by the live rule: the reduction marked every hit at it as one that can never be an event. A line whose
fate is `unjudged` could have been one and the product cannot say, so it is left out of both sides and counted as
`lines_left_out_unjudged`. `half` is the strength at which half the lines of drifts up to 0.45 Hz/s are found, a
straight line between the two strengths of the ladder either side. For every J that may be chosen, `ratio` is the
live judge's half over this judge's: `of_the_halves` from the counts, and beside it the 95% interval the counts
allow, each strength's count drawn again for each judge (`spread`).

What this table does not show. It does not show that summing across the scans finds fainter lines. The first run,
over two uncut slices with six lines a strength, gave a ratio of 1.58 at J = 8.5 and of 1.69 at J = 7.0, and the
review of 19 December 2026 found the first could be anything from about 0.8 to 2.6. An ideal sum of three equal
scans gains at most the square root of three, 1.73. The gain is not resolved, and the JSON says so itself, under
`stands`. Four things stand in the way, and the table records each.
    The lines are few. Every count of lines found carries the exact 95% interval of its share (measure/exact.py):
    3 of 6 is anything from 0.12 to 0.88.
    The rule was chosen on the slices it is scored on. `in_all` was added, and the height picked, after this
    background was seen. `rule` says what the rule is, how J_star is chosen, and that neither was fixed beforehand.
    The two judges are not compared at one rate of false candidates. Where this judge finds fainter lines it also
    passes candidates the live judge does not. `candidates_a_slice_at_J_star` gives this judge's candidates a slice
    under the real labels, the swapped labels and the slides on the target, and the live judge's under the real
    labels, each with its interval as a Poisson count. The live judge was not run with labels swapped or scans slid.
    The veto costs lines. `whole_vetoed_by_strength` counts the planted lines that stood in all three scans at J
    and were vetoed by what stands off the target along their track.
What would resolve it: a rule and a height fixed beforehand, on slices other than the ones scored; at least 30
lines a strength, which is ten uncut slices of this ladder, or fewer with a finer ladder between 6 and 14; the two
judges' counts taken as pairs, line by line; and slides enough to bound chance, since none in 40 runs says only
that there is under about 0.09 a slice.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "reduce"))
sys.path.insert(0, os.path.join(ROOT, "judge"))
import across as sums  # noqa: E402
import exact  # noqa: E402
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
CLEAR = 1.0  # no J is chosen within this of the floors' sum
DRAWS = 20000  # times each strength's count is drawn again for a ratio's spread
SEED = 19122026  # of numpy's generator for those draws
UNDER = 1.2  # the share of draws with a ratio under this is given
RULE = {
    "candidate": "a track that is not still, sums to J or more over the three scans on the target, and to under J "
                 "over the three off it",
    "whole": "the same, with a peak in all three scans on the target (judge/across.py's in_all)",
    "J_star": f"the lowest J more than {CLEAR} above the floors' sum at which the swapped labels give at most one "
              "candidate over the slices measured together",
    "chosen_on": "the slices it is scored on: in_all was added, and the height picked, after this background was "
                 "seen",
    "fixed_beforehand": False,
}
STANDS = {
    "gain_resolved": False,
    "why": [
        "the lines are few: each ratio is given with the 95% interval its counts allow, and `holds_1` says where "
        "that interval holds no gain at all",
        "the rule and the height were chosen on the slices they are scored on",
        "the two judges are not at one rate of false candidates: candidates_a_slice_at_J_star gives both",
        "the swapped labels' count does not fall steadily as J rises, so the lowest J with at most one may be "
        "where the count happened to dip",
        "an ideal sum of three equal scans gains at most the square root of three, 1.73",
    ],
    "what_would_resolve_it": [
        "a rule and a height fixed beforehand, on slices other than the ones scored",
        "at least 30 lines a strength: ten uncut slices of this ladder, or fewer with a finer ladder between 6 "
        "and 14 (6, 7, 8, 9, 10, 11, 12, 14)",
        "the two judges' counts taken as pairs, line by line",
        "slides enough to bound chance: none in 40 runs says only that there is under about 0.09 a slice",
    ],
}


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


def planted_found(header, peaks, tables, extra=None):
    """For each planted line, the lowest sum a candidate's J can be for the line to be found: the grid's values at
    which a candidate stands within `near` channels of it, as a list of true and false. With no `extra` the line is
    judged from the product alone, by judge/across.py's `with_planted`, and `scored` is false where the product
    kept no peaks for it. With `extra` it is judged at the deep depth, its windows' rows taken from there."""
    heads, out = header["heads"], []
    on = [i for i, h in enumerate(heads) if h["on"]]
    near = header["planted"]["near"]
    steps = [inject.steps_to(h, heads[on[0]]) for h in heads]
    for g, row in enumerate(tables["planted"], 1):
        places = [float(row["channel"]) + float(row["drift"]) * steps[i] for i in range(len(heads))]
        a, b = min(places) - MARGIN, max(places) + MARGIN
        whole = sums.with_planted(header, tables, g) if extra is None else {}
        if whole is None:
            out.append({"id": int(row["id"]), "scored": False, "found": [False] * len(GRID),
                        "found_whole": [False] * len(GRID), "vetoed_whole": [False] * len(GRID),
                        "sum": None, "in_scans": 0, "off": None, "still": None})
            continue
        mine = {}
        for i in range(len(heads)):
            rows = whole[f"peaks/{i}/steady"] if extra is None else peaks[f"peaks/{i}/steady"]
            core = [w for w in tables["windows"] if int(w["group"]) == g and int(w["scan"]) == i]
            if extra is not None and core and f"planted_peaks/{g}/{i}/steady" in extra:
                lo, hi = int(core[0]["lo"]), int(core[0]["hi"])
                inside = extra[f"planted_peaks/{g}/{i}/steady"]
                rows = np.concatenate([rows[(rows["channel"] < lo) | (rows["channel"] >= hi)], inside])
            rows = rows[(rows["channel"] >= a) & (rows["channel"] <= b)]
            mine[f"peaks/{i}/steady"] = rows[np.argsort(rows["channel"], kind="stable")]
        tracks = [t for t in sums.across(header, mine, least=GRID[0])
                  if abs(t["channel"] - float(row["channel"])) <= near]
        best = max(tracks, key=lambda t: t["sum"]) if tracks else None
        out.append({"id": int(row["id"]), "scored": True, "found": [bool(sums.candidates(tracks, j)) for j in GRID],
                    "found_whole": [bool(sums.candidates(tracks, j, in_all=True)) for j in GRID],
                    "vetoed_whole": [vetoed(tracks, j) for j in GRID],
                    "sum": round(best["sum"], 2) if best else None, "in_scans": best["found"] if best else 0,
                    "off": round(best["off"], 2) if best else None, "still": best["still"] if best else None})
    return out


def vetoed(tracks, J):
    """Whether a planted line is lost to the veto at J: a track at it is not still and stands in all three scans on
    the target at J or more, what stands off the target along it reaches J too, and no candidate is left there."""
    return bool(not sums.candidates(tracks, J, in_all=True)
                and any(not t["still"] and t["found"] >= 3 and t["sum"] >= J and t["off"] >= J for t in tracks))


def shares(found, of):
    """The exact 95% interval of each strength's share found."""
    return [exact.interval(a, b) for a, b in zip(found, of)]


def a_run(count, runs):
    """A count over some runs as a count a run, with its interval as a Poisson count. Slides of one slice share its
    peaks and candidates come in clusters, so the truth is wider."""
    return {"count": int(count), "runs": int(runs), "a_run": float(f"{count / runs:.4g}"),
            "interval_95": exact.rate(count, runs)}


def spread(live_by, mine_by, of):
    """The spread of the live judge's half over this judge's that the counts allow. Each strength's count is drawn
    again DRAWS times for each judge apart: a share from the count's own spread, a beta of found + 1/2 and missed
    + 1/2, then a count of as many lines at that share. The two judges read the same lines, so their counts are
    paired and these draws are not: no paired count was made. The draws are numpy's generator's from SEED. They are
    kept by no hash and decide nothing."""
    n = np.array(of, dtype=np.int64)
    if not len(n) or not n.all():
        return None
    rng = np.random.default_rng(SEED)

    def drawn(by):
        by = np.array(by, dtype=np.float64)
        return rng.binomial(n, rng.beta(by + 0.5, n - by + 0.5, size=(DRAWS, len(n)))) / n

    ratios, none = [], 0
    for a, b in zip(drawn(live_by), drawn(mine_by)):
        ha, hb = half(list(a)), half(list(b))
        if ha is None or hb is None:
            none += 1
        else:
            ratios.append(ha / hb)
    if not ratios:
        return None
    r = np.array(ratios)
    low, mid, high = (round(float(x), 2) for x in np.percentile(r, [2.5, 50.0, 97.5]))
    return {"interval_95": [low, high], "median_of_draws": mid, "holds_1": bool(low <= 1.0 <= high),
            "share_of_draws_under_1.2": round(float((r < UNDER).mean()), 3),
            "share_of_draws_at_or_under_1": round(float((r <= 1.0).mean()), 3),
            "draws": DRAWS, "draws_with_no_half": none, "draws_are": "each judge's counts apart, not as pairs"}


def ratio(live_half, mine_half, live_by, mine_by, of):
    """The live judge's half over this judge's, from the counts, and the spread the counts allow."""
    out = spread(live_by, mine_by, of)
    if out is None:
        return None
    return {"of_the_halves": round(live_half / mine_half, 2) if live_half and mine_half else None, **out}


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
    the slices at one depth. Within CLEAR of the largest `empty` of those slices no J is chosen: under it the
    product cannot tell a line from nothing, and just over it three peaks barely over their floors are a candidate.
    A planted line whose live fate is `unjudged` could have been an event and the product cannot say, and one the
    product kept no peaks for is not scored at the kept depth: each is left out of both sides. A line whose fate is
    `crowded` can never be an event by the live rule, and is counted there as not found. Every count of lines has
    the interval of its share, every count of candidates its interval a run, and every ratio its spread."""
    per = [out["slices"][n][name] for n in names]
    total = {k: [sum(p[k][j] for p in per) for j in range(len(GRID))]
             for k in ("real", "swapped", "real_whole", "swapped_whole", "slid_off", "slid_on", "slid_off_whole",
                       "slid_on_whole")}
    runs = {k: len(names) * (slides if k.startswith("slid") else 1) for k in total}
    least = max([max(p["empty_on"], p["empty_off"]) for p in per], default=0.0)
    tried = [j for j, J in enumerate(GRID) if J > least + CLEAR]
    star = next((GRID[j] for j in tried if total["swapped"][j] <= 1), None)
    strict_star = next((GRID[j] for j in tried if total["swapped_whole"][j] <= 1), None)
    star_slid = next((GRID[j] for j in tried if total["slid_on"][j] * 3 <= len(names) * slides), None)
    mine = [x for x in lines if x["slice"] in names]
    reached = [x for x in mine if x["drift_hz_s"] <= REACHED and x["live"] != "unjudged" and x["scored"]]
    of = [sum(1 for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
    live_by = [sum(x["live"] == "event" for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
    live_half = half([a / max(1, b) for a, b in zip(live_by, of)])
    live_events = sum(len(out["slices"][n]["live"]["events"]) for n in names)
    recovery = {}
    for j, J in enumerate(GRID):
        by = [sum(x["found"][j] for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
        strict = [sum(x["found_whole"][j] for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
        lost = [sum(x["vetoed_whole"][j] for x in reached if x["strength"] == s) for s in inject.STRENGTHS]
        row = {"may_be_chosen": j in tried,
               "found_by_strength": by, "found_interval_95": shares(by, of),
               "half": half([a / max(1, b) for a, b in zip(by, of)]),
               "whole_found_by_strength": strict, "whole_found_interval_95": shares(strict, of),
               "whole_half": half([a / max(1, b) for a, b in zip(strict, of)]),
               "whole_vetoed_by_strength": lost, "whole_vetoed_share": round(sum(lost) / max(1, sum(of)), 3)}
        if j in tried:
            row["ratio"] = ratio(live_half, row["half"], live_by, by, of)
            row["whole_ratio"] = ratio(live_half, row["whole_half"], live_by, strict, of)
        recovery[str(J)] = row

    def beside(j, real, swapped, slid):
        """Both judges' candidates a slice at one J, each with its interval."""
        return {"this_judge": {"real_labels": a_run(total[real][j], runs[real]),
                               "swapped_labels": a_run(total[swapped][j], runs[swapped]),
                               "slides_on_the_target": a_run(total[slid][j], runs[slid])},
                "live_judge": {"real_labels": a_run(live_events, len(names)), "swapped_labels": None,
                               "slides_on_the_target": None,
                               "not_measured": "the live judge was not run with the labels swapped or the scans "
                                               "slid"}}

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
            cell = [x for x in mine if x["strength"] == s and x["drift_hz_s"] == d and x["live"] != "unjudged"
                    and x["scored"]]
            cells.append({"strength": s, "drift_hz_s": d, "lines": len(cell),
                          "across": sum(x["found"][j] for x in cell),
                          "across_interval_95": exact.interval(sum(x["found"][j] for x in cell), len(cell)),
                          "live": sum(x["live"] == "event" for x in cell),
                          "live_interval_95": exact.interval(sum(x["live"] == "event" for x in cell), len(cell))})
        for n in names:
            p = out["slices"][n][name]
            cands = sums.candidates(p["_real"], star)
            fresh = [t for t in cands if all(abs(t["channel"] - c) > 200 for c in p["_live_at"])]
            new[n] = {"candidates": len(cands), "not_todays": len(fresh), "listed": [shown(t) for t in fresh[:SHOWN]]}
    js = GRID.index(strict_star) if strict_star is not None else None
    return {
        "depth": name, "slices": list(names), "slide_runs": len(names) * slides, "floors_sum": least,
        "no_J_chosen_at_or_under": round(least + CLEAR, 3),
        "J_counted_and_never_chosen": [J for j, J in enumerate(GRID) if j not in tried],
        "counts_by_J": {str(J): {k: total[k][j] for k in total} for j, J in enumerate(GRID)},
        "a_run_by_J": {str(J): {k: a_run(total[k][j], runs[k]) for k in total} for j, J in enumerate(GRID)}
        if names else {},
        "a_run_is": "a count over its runs: the slices for real and swapped, the slices times the slides for the "
                    "slid. The interval is a Poisson count's and the truth is wider.",
        "J_star": star, "swapped_at_J_star": total["swapped"][GRID.index(star)] if star is not None else None,
        "J_one_in_three_slid_on": star_slid, "strengths": list(inject.STRENGTHS), "lines_by_strength": of,
        "lines_left_out_unjudged": sum(1 for x in mine if x["drift_hz_s"] <= REACHED and x["live"] == "unjudged"),
        "lines_left_out_without_peaks": sum(1 for x in mine if x["drift_hz_s"] <= REACHED and not x["scored"]
                                            and x["live"] != "unjudged"),
        "lines_crowded_counted_not_found": sum(1 for x in mine if x["drift_hz_s"] <= REACHED and x["scored"]
                                               and x["live"] == "crowded"),
        "live_found_by_strength": live_by, "live_found_interval_95": shares(live_by, of), "live_half": live_half,
        "recovery_by_J": recovery,
        "half_at_J_star": at_star["half"] if at_star else None,
        "ratio_at_J_star": at_star["ratio"] if at_star else None,
        "candidates_a_slice_at_J_star": beside(GRID.index(star), "real", "swapped", "slid_on")
        if star is not None else None,
        "gain_resolved": False,
        "cells_at_J_star": cells, "new_at_J_star": new,
        "whole": {
            "J_star": strict_star,
            "swapped_at_J_star": total["swapped_whole"][js] if js is not None else None,
            "real_at_J_star": total["real_whole"][js] if js is not None else None,
            "slid_on_at_J_star": total["slid_on_whole"][js] if js is not None else None,
            "found_by_strength_at_J_star": at_strict["whole_found_by_strength"] if at_strict else None,
            "found_interval_95_at_J_star": at_strict["whole_found_interval_95"] if at_strict else None,
            "vetoed_by_strength_at_J_star": at_strict["whole_vetoed_by_strength"] if at_strict else None,
            "half_at_J_star": at_strict["whole_half"] if at_strict else None,
            "ratio_at_J_star": at_strict["whole_ratio"] if at_strict else None,
            "candidates_a_slice_at_J_star": beside(js, "real_whole", "swapped_whole", "slid_on_whole")
            if js is not None else None,
            "gain_resolved": False,
            "new_at_J_star": strict_new,
        },
        "planted": mine,
    }


def measured(folder, slides):
    """Everything measured over the slices made into a folder."""
    names = sorted(f[8:-4] for f in os.listdir(folder) if f.startswith("product-") and f.endswith(".bin"))
    out = {"what": "second-listen across 3", "rule": RULE, "stands": STANDS,
           "intervals_are": "exact 95% intervals, measure/exact.py's: a share's for lines found of lines planted, "
                            "a Poisson count's for candidates a run. Each is the count's alone and the truth is "
                            "wider. A ratio's is the spread of draws from both judges' counts.",
           "slices": {}, "grid": GRID, "slides": slides, "step": STEP,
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
                "capped": header["peaks"]["capped"], "without_windows": header["without_windows"],
                "planted_without_peaks": header["planted"]["without_peaks"],
                "planted_peaks_rows_kept": int(len(tables["planted_peaks/steady"])),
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
            found = planted_found(h, peaks, tables, extra if name == "deep" else None)
            for p, live in zip(found, today["planted"]):
                strength, hz_s = inject.LADDER[p["id"]]
                lines[name].append({"slice": n, "id": p["id"], "strength": strength, "drift_hz_s": hz_s,
                                    "live": live["fate"], "scored": p["scored"], "found": p["found"],
                                    "found_whole": p["found_whole"], "vetoed_whole": p["vetoed_whole"],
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


def rule_hash(path):
    """The hash of a rule file's bytes, with a line's ending read as a line feed."""
    import hashlib
    with open(path, "rb") as f:
        return "sha256:" + hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def tested(path, folder, slides=SLIDES):
    """A rule written down beforehand, held to the slices it names, from their products alone: the planted lines
    each judge finds, the halves and their ratio, the background, and the verdict by the rule's own criterion.
    The rule file is read for its height, for whether busy places are left out, and for its slices; what else a
    candidate is, which lines are scored and what counts as a gain are fixed here as that file says them, and nothing
    here chooses a height."""
    with open(path) as f:
        rule = json.load(f)
    J, quiet = float(rule["rule"]["J"]), bool(rule["rule"].get("not_busy", False))

    def passed(tracks):
        return sums.candidates(tracks, J, in_all=True, not_busy=quiet)

    names = [s.split()[-1] for s in rule["scored_on"]]
    missing = [n for n in names if not os.path.exists(os.path.join(folder, f"product-{n}.bin"))]
    if missing:
        raise SystemExit(f"no product in {folder} for slices {missing}: measure/across.py's --rule reads each")
    per, lines = {}, []
    for n in names:
        with open(os.path.join(folder, f"product-{n}.bin"), "rb") as f:
            data = f.read()
        header, tables = packed.unpack(data)
        today = judge.judge(header, tables, size=len(data))
        first = next(h for h in header["heads"] if h["on"])
        live_at = [(e["frequency_mhz"] - first["fch1"]) / first["foff"] for e in today["events"]]
        on = [i for i, h in enumerate(header["heads"]) if h["on"]]
        off = [i for i in range(len(header["heads"])) if i not in on]
        real = passed(sums.across(header, tables, least=J))
        swapped = passed(sums.across(header, tables, on=off, least=J))
        slid = [len(passed(sums.across(header, tables, slide={on[1]: k * STEP, on[2]: 2 * k * STEP}, least=J)))
                for k in range(1, slides + 1)]
        made_with, reduction = os.path.join(folder, f"made-{n}.json"), None
        if os.path.exists(made_with):  # the line reduce/reduce.py printed when it made the product, where kept
            with open(made_with) as f:
                reduction = json.load(f)["reduction"]
        per[n] = {"product": packed.name(data), "bytes": len(data), "made_with_reduction": reduction,
                  "capped": header["peaks"]["capped"], "planted_without_peaks": header["planted"]["without_peaks"],
                  "live": {"events": today["events"], "counts": today["counts"]},
                  "real": len(real), "real_not_todays": [shown(t) for t in real
                                                         if all(abs(t["channel"] - c) > 200 for c in live_at)],
                  "swapped": len(swapped), "swapped_listed": [shown(t) for t in swapped],
                  "slid_on": sum(slid), "slid_on_by_slide": slid}
        for g, (row, live) in enumerate(zip(tables["planted"], today["planted"]), 1):
            strength, hz_s = inject.LADDER[int(row["id"])]
            if hz_s > REACHED:
                continue
            tracks = sums.planted_tracks(header, tables, g, least=J)
            lines.append({"slice": n, "id": int(row["id"]), "strength": strength, "drift_hz_s": hz_s,
                          "live": live["fate"], "scored": tracks is not None,
                          "across": bool(tracks and passed(tracks))})
    scored = [x for x in lines if x["scored"] and x["live"] != "unjudged"]
    of = [sum(1 for x in scored if x["strength"] == s) for s in inject.STRENGTHS]
    live_by = [sum(x["live"] == "event" for x in scored if x["strength"] == s) for s in inject.STRENGTHS]
    mine_by = [sum(x["across"] for x in scored if x["strength"] == s) for s in inject.STRENGTHS]
    live_half = half([a / max(1, b) for a, b in zip(live_by, of)])
    mine_half = half([a / max(1, b) for a, b in zip(mine_by, of)])
    paired = {kind: [sum(1 for x in scored if x["strength"] == s and test(x)) for s in inject.STRENGTHS]
              for kind, test in (("both", lambda x: x["across"] and x["live"] == "event"),
                                 ("across_alone", lambda x: x["across"] and x["live"] != "event"),
                                 ("live_alone", lambda x: not x["across"] and x["live"] == "event"),
                                 ("neither", lambda x: not x["across"] and x["live"] != "event"))}
    the_ratio = ratio(live_half, mine_half, live_by, mine_by, of) if live_half and mine_half else None
    swapped_total = sum(p["swapped"] for p in per.values())
    low = the_ratio["interval_95"][0] if the_ratio else None
    claimed = bool(low is not None and low > 1.0 and swapped_total <= 1)
    why = []
    if low is None:
        why.append("a half was not reached by one of the judges, so there is no ratio")
    elif not low > 1.0:
        why.append(f"the low end of the ratio's 95% interval is {low}, not above 1")
    if swapped_total > 1:
        why.append(f"the swapped labels give {swapped_total} candidates over the {len(names)} slices, more than one")
    return {
        "what": "second-listen across, the rule tested on slices it was not chosen on",
        "rule_file": os.path.relpath(path, ROOT), "rule_hash": rule_hash(path), "rule": rule,
        "J": J, "in_all": True, "not_busy": quiet, "slices": names, "slides": slides, "step": STEP,
        "judge": judge.named(), "reduction_when_scored": reduce.named(),
        "products": {n: p["product"] for n, p in per.items()},
        "intervals_are": "exact 95% intervals, measure/exact.py's: a share's for lines found of lines planted, a "
                         "Poisson count's for candidates a run. Each is the count's alone and the truth is wider. "
                         "The ratio's is the spread of draws from both judges' counts, each apart (`spread`).",
        "lines_are": "the planted lines of drifts up to 0.45 Hz/s. A line the product kept no peaks for, or whose "
                     "live fate is unjudged, is left out of both sides; one whose live fate is crowded is counted "
                     "as not found by the live rule, as measure/across.py has always counted them",
        "strengths": list(inject.STRENGTHS), "lines_by_strength": of,
        "lines_left_out_without_peaks": sum(1 for x in lines if not x["scored"]),
        "lines_left_out_unjudged": sum(1 for x in lines if x["scored"] and x["live"] == "unjudged"),
        "lines_crowded_counted_not_found": sum(1 for x in scored if x["live"] == "crowded"),
        "across_found_by_strength": mine_by, "across_found_interval_95": shares(mine_by, of),
        "live_found_by_strength": live_by, "live_found_interval_95": shares(live_by, of),
        "across_half": mine_half, "live_half": live_half, "ratio": the_ratio,
        "paired_by_strength": paired,
        "background": {
            "this_rule_swapped_labels": a_run(swapped_total, len(names)),
            "this_rule_slid_on_the_target": a_run(sum(p["slid_on"] for p in per.values()), len(names) * slides),
            "this_rule_real_labels": a_run(sum(p["real"] for p in per.values()), len(names)),
            "live_rule_events_real_labels": a_run(sum(len(p["live"]["events"]) for p in per.values()), len(names)),
            "a_run_is": "a count over its runs: the slices for the labels, the slices times the slides for the slid",
        },
        "verdict": "a gain claimed" if claimed else "no gain shown",
        "verdict_why": why or ["the low end of the ratio's 95% interval is above 1 and the swapped labels give at "
                               "most one candidate"],
        "criterion": rule["a_gain_is_claimed_where"],
        "per_slice": per, "planted": lines,
    }


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--out=")]
    named = [a[6:] for a in sys.argv[1:] if a.startswith("--out=")]
    if len(args) in (3, 4) and args[0] == "--rule":
        result = tested(args[1], args[2], int(args[3]) if len(args) == 4 else SLIDES)
        first, last = result["slices"][0], result["slices"][-1]
        with open(named[0] if named else os.path.join(HERE, f"across-{first}-{last}.json"), "w") as f:
            json.dump(result, f, indent=1)
            f.write("\n")
        print(json.dumps({k: result[k] for k in ("rule_hash", "J", "slices", "lines_by_strength",
                                                 "lines_left_out_without_peaks", "lines_left_out_unjudged",
                                                 "across_found_by_strength", "live_found_by_strength",
                                                 "across_half", "live_half", "ratio", "background", "verdict",
                                                 "verdict_why")}, separators=(",", ":")))
        sys.exit(0)
    if len(args) == 4 and args[0] == "make":
        print(json.dumps(made(args[1], args[2], args[3])))
        sys.exit(0)
    if len(args) not in (1, 2) or len(named) > 1:
        raise SystemExit(__doc__)
    result = measured(args[0], int(args[1]) if len(args) == 2 else SLIDES)
    with open(named[0] if named else os.path.join(HERE, "across.json"), "w") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    brief = ("slices", "slide_runs", "floors_sum", "no_J_chosen_at_or_under", "J_star", "swapped_at_J_star",
             "J_one_in_three_slid_on", "lines_by_strength", "lines_left_out_unjudged", "lines_left_out_without_peaks",
             "lines_crowded_counted_not_found", "live_found_by_strength", "live_found_interval_95", "live_half",
             "half_at_J_star", "ratio_at_J_star", "gain_resolved")
    print(json.dumps({"gain_resolved": False, "rule_fixed_beforehand": RULE["fixed_beforehand"],
                      **{name: {**{k: result[name][k] for k in brief},
                                "half_by_J": {J: r["half"] for J, r in result[name]["recovery_by_J"].items()},
                                "found_by_J": {J: r["found_by_strength"]
                                               for J, r in result[name]["recovery_by_J"].items()},
                                "whole": {k: v for k, v in result[name]["whole"].items() if k != "new_at_J_star"}}
                         for name in ("kept", "deep", "uncut")}}, separators=(",", ":")))
