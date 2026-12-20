"""Measures what the live slice step recovers of the injector's ladder: in noise, in windows of real recordings
that are full of interference, and in real slices.

    python3 measure/completeness.py --noise                 six scans of the checks' noise, 200,000 channels
    python3 measure/completeness.py --windows               the eleven windows of real recordings in checks/real
    python3 measure/completeness.py --slice 186             a real slice, read as slice/fetch.py reads one
    python3 measure/completeness.py --summary               the table as kept, printed again
    python3 measure/completeness.py --take FILE             the sets a run kept in another file, added to this one

Any of the first three may be given together. Each adds its sets to measure/completeness.json, or to the file
--out names, and prints the summary. --rounds N changes how many rounds a set is given. A slice is read through
SECOND_LISTEN_ARCHIVE or from the archive itself, some 300 MB: it is asked for by name and never by default.

How to read a count. Every count is printed with its exact 95% interval, measure/exact.py's: 3 of 3 says no more
than that over 29% are recovered, and 0 of 3 that under 71% are. The interval is the count's alone: lines of one
slice share its interference, so the truth is wider. Three kinds of data are measured and each has its own tables:
the noise, the windows, and each slice by itself. They are different populations and are never added into one
number. A table beside each, `slow`, takes the drifts up to SLOW Hz/s together for each strength, since the cells
are small; it is the one place two cells are added, and the cells stay beside it.

What each kind of data is.
    noise     checks/noise.h5, a recording at 8.4 GHz (its first channel is at 8421.39 MHz and a channel is 2.794
              Hz wide), not this receiver's band. The review of 19 December 2026 found about 52 separate samples
              in one of its time samples where the HIP 17147 slices have 91 to 98, and a more lopsided scatter.
              Its table stands in strengths and says nothing in watts.
    windows   eleven windows of HIP 17147's first cadence, cut where the interference is thickest and around the
              events the slice step found (tools/searches.py). Nine of the eleven held 47 hits or more before any
              planting. They say what the step does there and are not a sample of the band.
    slices    whole slices of HIP 17147's first cadence, 1.1 to 1.9 GHz, each named with its number.
measure/limits.py's watts are for the slices of HIP 17147 alone.

How good a strength is. The noise a strength is counted in is reduce/inject.py's: 1.4826 times the median absolute
deviation of the 2,000 channels either side, a time sample at a time. The review of 19 December 2026 set a planted
10 against the scatter of a scan's sums with the band's slope taken out. In two quiet windows it stood at 9.93 and
9.96. In two windows full of interference it stood at 8.9 and 11.2. So a strength is good to about 1% in quiet data
and to about 12% either way in the windows. No test here holds those four numbers: they are the review's.

The step measured is the live one, imported and not edited: slice/cadence.py's `searched` for each scan and
`judged` over the six, which is all `events(scans, heads)` does. Lines of reduce/inject.py's ladder, six strengths by
four drifts, are added to the three scans on the target and to none off it, each line one transmitter across the
cadence. A line is recovered where the step reports an event, one it did not report before the planting, at the
line's place: within PAD channels of where the line runs in the first scan on the target. `with_its_drift` counts
the recovered lines whose event drifts within DRIFT_WITHIN Hz/s of the line.

What is planted where.
    noise     the six scans slice/kept_test.py makes of the checks' noise. Each round plants a whole ladder, 24
              lines, by inject.plan over the 200,000 channels, seeded by the round.
    windows   each window is 16,384 channels. Each round plants three lines, one in each third of the window's
              middle, at least EDGE channels from its ends; eight rounds are one ladder. Places, signs and the order
              of the cells come from SHA-256, as a plan's do.
    slices    each round is a plan over the slice's 1,048,576 channels: round 0 is the very plan the slice's
              reduction plants, later rounds are seeded by the round too. Each line is planted and judged in a
              window of 16,384 channels about it, cut from the slice's six scans, so a run stays short.

What became of a line that was not recovered is told where it can be. The step's own judging is run again over the
channels within AROUND of the line's whole track, before the planting and after it, and the counts are compared:
    no_hit            no search held a hit there in the first scan on the target
    still, wide, off_target_too, not_again
                      the step's own words for the hit or hits the line made, joined with + where they differ
    among_real_hits   hits stood within AROUND before the planting, so the counts are not the line's alone. After a
                      slash: on_a_real_hit, a search stood above its threshold at the line's own place before the
                      planting; under_threshold, none does after it; beside_a_stronger_hit, one does after it and
                      the step follows no hit there, since a stronger one stands within KEEP_APART; or a_hit, the
                      step follows a hit there, with the counts that changed, or no_change
    beside_a_planted_line  another planted line's track runs within AROUND of this one's, so neither can be told
A line whose track runs within AROUND of an event the step reported before the planting is set aside and counted
nowhere, planted or recovered: what the step says there is no longer the line's alone. The tables say how many.
That judging over a part is the step's own where the step follows every hit. In a whole slice with more than 400
hits of one search the step follows the strongest 400 alone, and a faint line there may go unfollowed: a window of a
slice does not show that, and `hits` of the slice's live answer says whether it is so.

Planting must not change what is counted elsewhere. For each run this records the real events the step reported
before the planting and no longer reports (`real_events_lost`) and the new events that are at no planted line
(`events_elsewhere`). Both are printed, whatever they are. An event the step reported before the planting never
counts as a line recovered.

The strengths are reduce/inject.py's: a line that stayed in one channel would sum to its strength over a scan. The
steady search stands at about 0.7 of that on such a line and lower on one that sweeps (reduce/inject_test.py), so a
strength here is not the height a search reports. measure/limits.py turns a strength into a flux and a power.
"""
import argparse
import json
import math
import os
import sys
import time

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
for folder in ("slice", "reduce", "checks"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import cadence  # noqa: E402
import exact  # noqa: E402
import inject  # noqa: E402
import kept_test  # noqa: E402
import plant  # noqa: E402
import run as step_file  # noqa: E402

PAD = 24  # channels either side of a line's run in the first scan on the target that an event is at its place
AROUND = 700  # channels either side of a line's whole track that its hits are counted in
EDGE = 2200  # channels from a window's ends that no line begins in
WINDOW = 16384  # channels of a window cut from a slice about a line
DRIFT_WITHIN = 0.05  # Hz/s between a line's drift and its event's for the event to have the line's drift
SLOW = 0.2  # Hz/s: the drifts up to this are taken together in the table `slow`
ROUNDS = {"noise": 10, "windows": 16, "slices": 3}
NOISE_IS = ("checks/noise.h5: a recording at 8.4 GHz, its first channel at 8421.39 MHz and a channel 2.794 Hz wide. "
            "It is not this receiver's band, and its table says nothing in watts.")
WINDOWS_ARE = ("eleven windows of HIP 17147's first cadence, cut where the interference is thickest and around the "
               "events the slice step found: what the step does there, and no sample of the band")
STRENGTH_GOOD_TO = ("about 1% in quiet data and about 12% either way in the windows full of interference, by the "
                    "review of 19 December 2026: a planted 10 stood at 9.93 and 9.96 against the slope-free scatter "
                    "of a scan's sums in two quiet windows, and at 8.9 and 11.2 in two windows full of interference")
WATTS_APPLY_TO = "the slices of HIP 17147 alone: measure/limits.py reads no other table"
INTERVALS_ARE = ("exact 95% intervals (Clopper-Pearson) of the share recovered, measure/exact.py's, for the count "
                 "alone: lines of one slice share its interference, so the truth is wider")
NEVER_POOLED = ("the noise, the windows and each slice are different populations: each has its own tables and no "
                "number here adds two of them")
FATES = ("still", "wide", "off_target_too", "not_again")
OUT = os.path.join(HERE, "completeness.json")


def window_lines(name, rnd, heads, width):
    """Three lines for one round of one window: the cells are the ladder shuffled by the window's name, three a
    round, and each line stands in the middle half of its third of the window between the edges."""
    cells = list(range(len(inject.LADDER)))
    lap = rnd // 8
    for i in range(len(cells) - 1, 0, -1):
        j = inject.drawn(f"{name}/lap-{lap}", "deal", i) % (i + 1)
        cells[i], cells[j] = cells[j], cells[i]
    head, third = inject.first_on(heads), (width - 2 * EDGE) / 3.0
    rows = np.zeros(3, dtype=inject.ROW)
    for s in range(3):
        seed = f"{name}/round-{rnd}"
        channel = EDGE + third * (s + 0.25 + 0.5 * inject.share_of_one(seed, "place", s))
        sign = 1.0 if inject.drawn(seed, "sign", s) & 1 else -1.0
        rows[s] = inject.line(cells[3 * (rnd % 8) + s], channel, sign, head)
    return rows


def track(row, heads, on, lo=0):
    """Where a line runs in the first scan on the target, and over all of them: two pairs of channels, counted
    from the window's first channel."""
    first = heads[on[0]]
    ends = [[inject.place(row, heads[i], first, t) - lo for t in (0, 16)] for i in on]
    return (min(ends[0]), max(ends[0])), (min(min(e) for e in ends), max(max(e) for e in ends))


def part_of(found, a, b):
    """What the searches found in each scan, between two channels alone."""
    return [{"steady": (f["steady"][0][a:b], f["steady"][1][a:b]), "curved": f["curved"][a:b],
             "blinking": f["blinking"][a:b], "plain": f["plain"][a:b], "wide": f["wide"][a:b]} for f in found]


def channel_of(event, head):
    """The channel an event's frequency names."""
    return (event["frequency_mhz"] - head["fch1"]) / head["foff"]


def one_run(scans, heads, rows, before, lo=0):
    """One planting judged: the lines added to the scans on the target, the step run, and what became of each line.
    `before` is the scans searched with nothing planted. Returns a row for each line, and what changed elsewhere."""
    on = [i for i, h in enumerate(heads) if h["on"]]
    first, n = heads[on[0]], scans[0].shape[1]
    planted = {i: scans[i].copy() for i in on}
    for i in on:
        noises = [inject.noise(scans[i], lo, heads[i], first, row) for row in rows]  # before anything is added
        for row, sd in zip(rows, noises):
            inject.add(planted[i], lo, heads[i], first, row, sd)
    found = [cadence.searched(planted[i]) if i in planted else before[i] for i in range(len(scans))]
    evs, _counts = cadence.judged(found, heads)
    was, _ = cadence.judged(before, heads)
    old = {e["frequency_mhz"] for e in was}
    new = [e for e in evs if e["frequency_mhz"] not in old]
    hz = first["foff"] * 1e6 / first["tsamp"]
    tracks = [track(row, heads, on, lo) for row in rows]
    hits = {kind: cadence.peaks(cadence.best_of(found[on[0]], kind), cadence.SEARCHES[kind].THRESHOLD,
                                cadence.SEARCHES[kind].KEEP_APART) for kind in cadence.KINDS}
    out, claimed = [], set()
    for k, row in enumerate(rows):
        (a0, b0), (a, b) = tracks[k]
        drift = float(row["drift"]) * hz
        at = [e for e in new if a0 - PAD <= channel_of(e, first) <= b0 + PAD]
        claimed.update(e["frequency_mhz"] for e in at)
        line = {"cell": int(row["id"]), "strength": float(row["strength"]), "drift_hz_s": round(drift, 3),
                "channel": round(float(row["channel"]), 2), "recovered": bool(at), "counted": True}
        ca, cb = max(0, int(a) - AROUND), min(n, int(b) + AROUND + 1)
        part_evs, after = cadence.judged(part_of(found, ca, cb), heads)
        part_was, earlier = cadence.judged(part_of(before, ca, cb), heads)
        alone = all(j == k or tracks[j][1][1] < ca or tracks[j][1][0] > cb for j in range(len(rows)))
        tops_after, tops_before, followed = [], [], False
        pa, pb = max(0, int(a0) - PAD), min(n, int(b0) + PAD + 2)
        for kind in cadence.KINDS:
            least = cadence.SEARCHES[kind].THRESHOLD
            tops_after.append(float(cadence.best_of(found[on[0]], kind)[pa:pb].max()) > least)
            tops_before.append(float(cadence.best_of(before[on[0]], kind)[pa:pb].max()) > least)
            followed = followed or any(pa <= c < pb for c in hits[kind])
        if part_was:
            # A real event stood within AROUND of the line's track before the planting: the line is set aside and
            # counted nowhere, since what the step says there is no longer the line's alone.
            line.update(recovered=False, counted=False, fate="set_aside_beside_a_real_event")
        elif at:
            best = min(at, key=lambda e: abs(e["drift_hz_s"] - drift))
            line.update(fate="event", kind=best["kind"], event_drift_hz_s=best["drift_hz_s"],
                        with_its_drift=bool(abs(best["drift_hz_s"] - drift) <= DRIFT_WITHIN),
                        judged_alike_in_part=bool(len(part_evs) > len(part_was)))
        elif not alone:
            line["fate"] = "beside_a_planted_line"
        elif earlier["hits"]:
            change = [f for f in ("hits",) + FATES if after[f] != earlier[f]]
            change += ["events"] if len(part_evs) != len(part_was) else []
            if any(tops_before):
                said = "on_a_real_hit"
            elif not any(tops_after):
                said = "under_threshold"
            elif not followed:
                said = "beside_a_stronger_hit"
            else:
                said = "a_hit:" + ("+".join(change) or "no_change")
            line["fate"] = "among_real_hits/" + said
        elif not after["hits"]:
            line["fate"] = "no_hit"
        else:
            line["fate"] = "+".join([f for f in FATES if after[f]] + (["event_off_its_place"] if part_evs else []))
        out.append(line)
    kept = {e["frequency_mhz"] for e in evs}
    return out, {"real_events_lost": len(old - kept), "events_elsewhere": len([e for e in new
                                                                              if e["frequency_mhz"] not in claimed])}


def measured(name, group, scans, heads, rounds, plans, say):
    """One set of six scans measured over its rounds: `plans(round)` gives the round's lines."""
    t0 = time.time()
    before = [cadence.searched(x) for x in scans]
    was, counts = cadence.judged(before, heads)
    lines, elsewhere = [], {"real_events_lost": 0, "events_elsewhere": 0}
    for rnd in range(rounds):
        rows, other = one_run(scans, heads, plans(rnd), before)
        lines += [{**r, "round": rnd} for r in rows]
        elsewhere = {k: elsewhere[k] + other[k] for k in elsewhere}
    say(f"{name}: {len(lines)} lines in {rounds} rounds, {sum(r['recovered'] for r in lines)} recovered, "
        f"{round(time.time() - t0)} s")
    return {"group": group, "channels": int(scans[0].shape[1]), "rounds": rounds, "before": counts,
            "events_before": len(was), **elsewhere, "lines": lines}


def noise_set(rounds, say):
    """The six scans of the checks' noise, as slice/kept_test.py makes them, with a whole plan each round."""
    x, attrs, _root = plant.load(os.path.join(ROOT, "checks", "noise.h5"))
    scans, heads, _at = kept_test.cadence_of(x, attrs, None, 77)
    width = scans[0].shape[1]
    return {"noise": measured("noise", "noise", scans, heads, rounds,
                              lambda rnd: inject.plan(f"noise/round-{rnd}", heads, width), say)}


def window_sets(rounds, say):
    """Each window of real recordings in checks/real, three lines a round."""
    folder, out = os.path.join(ROOT, "checks", "real"), {}
    for file in sorted(f for f in os.listdir(folder) if f.endswith(".h5")):
        with h5py.File(os.path.join(folder, file), "r") as h:
            scans = [h[f"scan{i}"][:].astype("<f4") for i in range(6)]
            heads = [{k: (bool(v) if k == "on" else float(v)) for k, v in h[f"scan{i}"].attrs.items()}
                     for i in range(6)]
        name = "window " + file[:-3]
        out[name] = measured(name, "windows", scans, heads, rounds,
                             lambda rnd: window_lines(name, rnd, heads, scans[0].shape[1]), say)
    return out


def slice_set(cadence_name, number, rounds, say):
    """A real slice: each line of each round's plan planted and judged in a window of the slice about it."""
    import fetch

    t0 = time.time()
    scans, heads, samples, cost = fetch.fetch(cadence_name, number)
    say(f"slice {number}: {round(cost['bytes'] / 1e6, 1)} MB read in {round(time.time() - t0)} s")
    on = [i for i, h in enumerate(heads) if h["on"]]
    fine, lines, elsewhere = scans[0].shape[1], [], {"real_events_lost": 0, "events_elsewhere": 0}
    hits_before = 0
    for rnd in range(rounds):
        for row in inject.plan(samples if rnd == 0 else f"{samples}/round-{rnd}", heads, fine):
            lo = min(max(0, int(row["channel"]) - WINDOW // 2), fine - WINDOW)
            part = [x[:, lo:lo + WINDOW] for x in scans]
            here = [{**h, "fch1": h["fch1"] + h["foff"] * lo} for h in heads]
            before = [cadence.searched(x) for x in part]
            rows, other = one_run(part, here, np.array([row]), before, lo)
            hits_before += cadence.judged(before, here)[1]["hits"]
            lines += [{**r, "round": rnd, "window_from": lo} for r in rows]
            elsewhere = {k: elsewhere[k] + other[k] for k in elsewhere}
        say(f"slice {number}, round {rnd}: {sum(r['recovered'] for r in lines)} of {len(lines)} recovered, "
            f"{round(time.time() - t0)} s")
    del on
    return {f"slice {cadence_name} {number}": {
        "group": "slices", "samples": samples, "channels": fine, "rounds": rounds, "window": WINDOW,
        "hits_before_in_the_windows": hits_before, **elsewhere, "lines": lines}}


def table(lines):
    """Planted, recovered and the fates of the rest, for each strength and drift."""
    out = []
    for strength in inject.STRENGTHS:
        for drift in inject.DRIFTS_HZ_S:
            cell = [r for r in lines if r["counted"] and r["strength"] == strength
                    and abs(abs(r["drift_hz_s"]) - drift) < 0.01]
            fates = {}
            for r in cell:
                if not r["recovered"]:
                    fates[r["fate"]] = fates.get(r["fate"], 0) + 1
            out.append({"strength": strength, "drift_hz_s": drift, "planted": len(cell),
                        "recovered": sum(r["recovered"] for r in cell),
                        "interval_95": exact.interval(sum(r["recovered"] for r in cell), len(cell)),
                        "with_its_drift": sum(bool(r.get("with_its_drift")) for r in cell),
                        "set_aside": sum(not r["counted"] and r["strength"] == strength
                                         and abs(abs(r["drift_hz_s"]) - drift) < 0.01 for r in lines),
                        "not_recovered": dict(sorted(fates.items()))})
    return out


def slow_of(rows):
    """A table's cells with the drifts up to SLOW taken together: planted and recovered for each strength, with
    the interval of the share. The one place two cells are added, and never two kinds of data."""
    out = []
    for strength in inject.STRENGTHS:
        cells = [r for r in rows if r["strength"] == strength and r["drift_hz_s"] <= SLOW]
        planted, recovered = sum(r["planted"] for r in cells), sum(r["recovered"] for r in cells)
        out.append({"strength": strength, "drifts_up_to_hz_s": SLOW, "planted": planted, "recovered": recovered,
                    "interval_95": exact.interval(recovered, planted)})
    return out


def grouped(sets):
    """The lines of each group taken together, and of each slice by itself: never two kinds of data as one."""
    out = {}
    for group in ("noise", "windows"):
        lines = [r for s in sets.values() if s["group"] == group for r in s["lines"]]
        if lines:
            out[group] = lines
    for name, s in sets.items():
        if s["group"] == "slices":
            out[name] = s["lines"]
    return out


def tables(sets):
    """A table for each group taken together, and one for each slice."""
    return {name: table(lines) for name, lines in grouped(sets).items()}


def summary(kept):
    """The tables as text: recovered over planted for each strength down and each drift across, then what became of
    the lines not recovered, and what the planting changed elsewhere."""
    text = []
    for name, rows in kept["tables"].items():
        text.append(f"{name}: recovered / planted (95% interval of the share), strength down, drift in Hz/s "
                    "across")
        text.append("  strength " + "".join(f"{d:>22}" for d in inject.DRIFTS_HZ_S))
        for strength in inject.STRENGTHS:
            cells = [r for r in rows if r["strength"] == strength]
            text.append(f"  {strength:>8g} " + "".join(f"{exact.said(r['recovered'], r['planted']):>22}"
                                                        for r in cells))
        text.append(f"  drifts up to {SLOW} Hz/s together: " + "; ".join(
            f"{r['strength']:g}: {exact.said(r['recovered'], r['planted'])}" for r in slow_of(rows)))
        fates = {}
        for r in rows:
            for f, k in r["not_recovered"].items():
                fates[f] = fates.get(f, 0) + k
        text.append("  not recovered: " + (", ".join(f"{k} {f}" for f, k in sorted(fates.items(), key=lambda p: -p[1]))
                                           or "none"))
        sets = [s for n, s in kept["sets"].items() if s["group"] == name or n == name]
        text.append(f"  set aside beside a real event and counted nowhere: {sum(r['set_aside'] for r in rows)}")
        if name == "windows":
            for n, s in kept["sets"].items():
                if s["group"] == name:
                    counted = [r for r in s["lines"] if r["counted"]]
                    text.append(f"    {n}: {exact.said(sum(r['recovered'] for r in counted), len(counted))}, with "
                                f"{s['before']['hits']} hits and {s['events_before']} events before the planting")
        text.append(f"  with its drift: {sum(r['with_its_drift'] for r in rows)} of "
                    f"{sum(r['recovered'] for r in rows)} recovered; real events lost: "
                    f"{sum(s['real_events_lost'] for s in sets)}; events elsewhere: "
                    f"{sum(s['events_elsewhere'] for s in sets)}")
    text.append("The noise, the windows and each slice are different populations: no two are added. The noise is an "
                "8.4 GHz recording, not this receiver's band. A strength is good to about 1% in quiet data and about "
                "12% in the windows. An interval is the count's alone.")
    return "\n".join(text)


def main(argv):
    p = argparse.ArgumentParser(description="What the live slice step recovers of the injector's ladder.")
    p.add_argument("--noise", action="store_true")
    p.add_argument("--windows", action="store_true")
    p.add_argument("--slice", type=int, action="append", default=[])
    p.add_argument("--cadence", default="hip17147-a")
    p.add_argument("--rounds", type=int)
    p.add_argument("--summary", action="store_true")
    p.add_argument("--take", action="append", default=[])
    p.add_argument("--out", default=OUT)
    a = p.parse_args(argv)
    kept = json.load(open(a.out)) if os.path.exists(a.out) else {"sets": {}}
    for file in a.take:
        with open(file) as f:
            kept["sets"].update(json.load(f)["sets"])

    def say(text):
        sys.stderr.write(text + "\n")
        sys.stderr.flush()

    if a.noise:
        kept["sets"].update(noise_set(a.rounds or ROUNDS["noise"], say))
    if a.windows:
        kept["sets"].update(window_sets(a.rounds or ROUNDS["windows"], say))
    for number in a.slice:
        kept["sets"].update(slice_set(a.cadence, number, a.rounds or ROUNDS["slices"], say))
    if not kept["sets"]:
        raise SystemExit(__doc__)
    kept = {
        "what": "What the live slice step recovers of the lines reduce/inject.py plants in the scans on the target: "
                "see measure/completeness.py.",
        "step": step_file.step(), "numpy": np.__version__,
        "strength_is": "the sum over a scan, in units of its noise, of a line that stayed in one channel",
        "strength_is_good_to": STRENGTH_GOOD_TO,
        "recovered_is": f"a new event within {PAD} channels of where the line runs in the first scan on the target",
        "noise_is": NOISE_IS, "windows_are": WINDOWS_ARE, "watts_apply_to": WATTS_APPLY_TO,
        "intervals_are": INTERVALS_ARE, "never_pooled": NEVER_POOLED,
        "tables": tables(kept["sets"]),
        "slow": {name: slow_of(rows) for name, rows in tables(kept["sets"]).items()},
        "sets": kept["sets"]}
    if a.noise or a.windows or a.slice or a.take:
        with open(a.out, "w") as f:
            json.dump(kept, f, indent=1)
    print(summary(kept))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
