"""The clocks of a recording, named from what its readings kept, and whether an event is a line of one of them.

    python3 look/clocks.py <folder>                        the clocks of the cadence whose products the folder holds
    python3 look/clocks.py <folder> --event <MHz>,<MHz>,<MHz>
                                                           and whether a line that starts at those places, one in each
                                                           scan on the target, is a line of one of them

Nearly every electronic device keeps time with a crystal, and leaks a faint line at each whole multiple of some step,
12.5 MHz say, all through the band. No crystal is exact. One that runs four parts in a million fast puts every one of
its lines four parts in a million high, and as it warms or cools they all move together. So a device is known by its
error: where many multiples of one step are off by the same share in a scan, that is a clock, and its error there says
to a few hertz where each of its lines has to stand.

A slice's event is a line in the three scans on the target and in none off it. A clock's line can pass for one, since
how strongly a device is picked up changes with where the telescope points. The event of slice 186 of HIP 17147 is one:
in each scan on the star it starts within three hertz of the place a clock four parts in a million fast gives it, a
clock whose error the readings of the rest of that recording's band give.

What is read is the `peaks` tables of the products (reduce/reduce.py): every separate steady line of every scan, on the
target and off it. Nothing is read from the archive. The folder holds product-<n>.bin, or the .product files that
`reading.py --keep` writes, of one cadence's slices: the more of the band, the more multiples there are to go by.

How a clock is found. For each step of STEPS, every strong line's error is its distance from the nearest multiple, in
parts per million. The error the most multiples share, within SHARE, is a clock's where more multiples share it than
share any error of MADE_UP steps nobody uses, in every scan, and where it moves by little from one scan to the next.
Its lines are then taken away and the search is made again, so that a strong clock does not hide a weak one. A clock
that shows at several steps is given the widest that holds nearly all its lines.

How an event is named. Divided by a clock's error in the scan, a line of the clock starts at one and the same
frequency in every scan, whatever that frequency is. An event whose three places come together so, within TOGETHER,
moves as the clock does. Where the frequency they come to is a multiple of the clock's step, or stands beside one where
the clock has lines beside others, it is a line of the clock. A comb that holds still moves nothing, so there only the
place counts, and a line at rest is no event anyway.

Why a clock's line passes for an event. Lines of a device a few megahertz apart keep much the same share of one another
from scan to scan. Lines tens of megahertz apart do not: a device can weaken in one part of the band and grow in another
when the telescope turns. So the event is set beside the strongest line its clock has within NEAR of it: the event's
share of that line's height in each scan on the target, and the height the share would leave it in each scan off the
target, where the judge looks for a steady line of FAINT (judge/judge.py) before it strikes an event. The event of slice
186 has a hundredth of the height of the line at 1375 MHz in all three scans on the star. Off the star a hundredth is
3.7, 4.0 and 1.8, and the judge looks for 5.
"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for folder in ("reduce", "judge"):
    sys.path.insert(0, os.path.join(ROOT, folder))
import judge  # noqa: E402
import packed  # noqa: E402

# Steps in MHz that crystals and what divides or multiplies them make in common equipment.
STEPS = (2.5, 3.125, 4, 5, 6, 6.25, 8, 10, 12, 12.5, 13, 15, 15.625, 16, 18.432, 19.2, 20, 22.1184, 24, 24.576, 25, 26,
         27, 30, 30.72, 31.25, 32, 37.5, 40, 45, 48, 50, 52, 54, 60, 62.5, 64, 75, 80, 93.75, 96, 100, 120, 125)
REACH = 100.0  # parts per million: the most a clock is off by. A crystal in common equipment is within this
SHARE = 0.06  # parts per million: how near each other the errors of one clock's lines are, 84 Hz at 1.4 GHz
STRONG = 8.0  # the height of a line that is counted for a clock, in units of the noise
MOVES = 0.15  # parts per million: the most a clock's error changes from one scan to the next
MADE_UP = 24
SKIRT, UNDER = 96, 3.0  # a peak within this many channels of one this many times higher is the other's skirt
APART = 8  # channels: how far apart reduce/reduce.py keeps two peaks
TOGETHER = 12.0  # hertz: how near one frequency an event's places come to, each divided by the clock's error there
WANDERS = 0.05  # parts per million over the recording: a clock that moves less than this holds still
NEAR = 5.0  # MHz: how far from an event the strongest line of its clock is looked for
HERTZ = 1e-6  # in MHz


def products(folder):
    """The products under a folder, by the frequency each begins at, each slice once."""
    got = {}
    for at, _, names in os.walk(folder):
        for name in names:
            if (name.startswith("product-") and name.endswith(".bin")) or name.endswith(".product"):
                with open(os.path.join(at, name), "rb") as f:
                    header, tables = packed.unpack(f.read())
                got[header["heads"][0]["fch1"]] = (header, tables)
    if not got:
        raise SystemExit(f"no product in {folder}")
    starts = {tuple((h["tstart"], h["on"]) for h in header["heads"]) for header, _ in got.values()}
    if len(starts) != 1:
        raise SystemExit(f"{folder} holds the products of {len(starts)} cadences: this reads one")
    return [got[k] for k in sorted(got)]


def not_skirts(channel, value):
    """Which peaks stand by themselves. A strong line that drifts lifts every track that crosses it anywhere down the
    scan, so peaks stand beside it as far as the fastest drift and its own reach, about ninety channels: its skirt."""
    order = np.argsort(channel, kind="stable")
    at, high = channel[order].astype(np.int64), value[order]
    alone = np.ones(len(at), bool)
    for k in range(1, SKIRT // APART + 1):
        near = at[k:] - at[:-k] <= SKIRT
        alone[k:] &= ~(near & (high[:-k] > UNDER * high[k:]))
        alone[:-k] &= ~(near & (high[k:] > UNDER * high[:-k]))
    out = np.empty(len(at), bool)
    out[order] = alone
    return out


def lines(held):
    """Every separate steady line of each scan, in order of frequency: where it starts in MHz, and its height."""
    scans = []
    for i in range(len(held[0][0]["heads"])):
        rows = []
        for header, tables in held:
            head, peaks = header["heads"][i], tables[f"peaks/{i}/steady"]
            peaks = peaks[not_skirts(peaks["channel"], peaks["value"])]
            at = head["fch1"] + head["foff"] * peaks["channel"].astype(np.float64)
            rows.append(np.stack([at, peaks["value"].astype(np.float64)], 1))
        rows = np.concatenate(rows)
        scans.append(rows[np.argsort(rows[:, 0], kind="stable")])
    return scans


def errors(at, step):
    """Each line's distance from the nearest multiple of the step, in parts per million, and which multiple."""
    multiple = np.round(at / step)
    ppm = (at / (np.maximum(multiple, 1) * step) - 1) * 1e6
    near = (np.abs(ppm) < REACH) & (multiple > 0)
    order = np.argsort(ppm[near], kind="stable")
    return ppm[near][order], multiple[near][order].astype(int)


def shared(at, step, least):
    """The errors that at least `least` different multiples of the step share: how many, and the error."""
    ppm, multiple = errors(at, step)
    end = np.searchsorted(ppm, ppm + SHARE, side="right")
    first = np.arange(len(ppm))
    used, out = np.zeros(len(ppm), bool), []
    for i in np.argsort(first - end, kind="stable"):
        if end[i] - i < least:
            break
        if not used[i:end[i]].any():
            count = len(np.unique(multiple[i:end[i]]))
            if count >= least:
                out.append((count, float(np.median(ppm[i:end[i]]))))
                used[i:end[i]] = True
    return out


def by_luck(scans, step, dice):
    """The most multiples that share an error where the step is one nobody uses, a little off the one asked."""
    off = dice.uniform(200e-6, 3000e-6, MADE_UP) * dice.choice((-1, 1), MADE_UP)
    return max((shared(at, step * (1 + d), 2) or [(1, 0.0)])[0][0] for d in off for at in (scans[0], scans[-1]))


def followed(scans, step, least):
    """Errors that enough multiples share in every scan, each followed from scan to scan."""
    found, out = [shared(at, step, least) for at in scans], []
    for count, ppm in found[0]:
        chain = [(count, ppm)]
        for sets in found[1:]:
            near = [s for s in sets if abs(s[1] - chain[-1][1]) <= MOVES]
            if not near:
                break
            chain.append(max(near, key=lambda s: (s[0], -abs(s[1] - chain[-1][1]))))
        if len(chain) == len(scans):
            out.append({"step_mhz": step, "multiples": [c for c, _ in chain], "ppm": [round(p, 4) for _, p in chain]})
    return out


def clocks(scans):
    """The clocks of the scans, the surest first. `scans` is what `lines` gives."""
    left = [rows[rows[:, 1] >= STRONG][:, 0] for rows in scans]
    dice = np.random.default_rng(20261225)
    luck = {step: by_luck(left, step, dice) for step in STEPS}
    out = []
    while True:
        seen = []
        for step in STEPS:
            for c in followed(left, step, luck[step] + 1):
                over = np.mean(c["multiples"]) - luck[step]
                seen.append({**c, "by_luck": luck[step], "sure": float(over / np.sqrt(luck[step]))})
        seen = [c for c in seen if np.mean(c["multiples"]) >= c["by_luck"] + 3]
        if not seen:
            return out
        best = max(seen, key=lambda c: c["sure"])
        same = [c for c in seen if all(abs(a - b) <= SHARE / 2 for a, b in zip(c["ppm"], best["ppm"]))]
        most = max(np.mean(c["multiples"]) for c in same)
        own = max((c for c in same if np.mean(c["multiples"]) >= 0.8 * most), key=lambda c: c["step_mhz"])
        out.append({**own, "sure": round(best["sure"], 1)})
        for i, ppm in enumerate(best["ppm"]):
            for step in {c["step_mhz"] for c in same}:
                multiple = np.maximum(np.round(left[i] / step), 1)
                left[i] = left[i][np.abs((left[i] / (multiple * step) - 1) * 1e6 - ppm) > SHARE]


def riders(scans, ppm, least=5):
    """The frequencies, divided by the clock's error, that hold a line in at least `least` scans: what moves with it."""
    own = [np.sort(rows[rows[:, 1] >= STRONG][:, 0] / (1 + p * 1e-6)) for rows, p in zip(scans, ppm)]
    every = np.sort(np.concatenate(own))
    count = np.zeros(len(every), int)
    for at in own:
        after = np.clip(np.searchsorted(at, every), 1, len(at) - 1)
        count += np.minimum(np.abs(at[after] - every), np.abs(at[after - 1] - every)) <= TOGETHER / 2 * HERTZ
    out = []
    for f in every[count >= least]:
        if out and f - out[-1][-1] <= TOGETHER * HERTZ:
            out[-1].append(f)
        else:
            out.append([f])
    return [float(np.median(g)) for g in out]


def wanders(clock):
    return max(clock["ppm"]) - min(clock["ppm"]) >= WANDERS


def beside(clock, found, least=3):
    """How far from a multiple of its step a clock has other lines, in MHz: a distance that `least` riders share. They
    are made by whatever the device divides its clock down to, so they tell one device from another."""
    step = clock["step_mhz"]
    off = sorted(abs(f - step * round(f / step)) for f in found)
    out, i = [], 0
    while i < len(off):
        j = i
        while j + 1 < len(off) and off[j + 1] - off[i] <= TOGETHER * HERTZ:
            j += 1
        if j - i + 1 >= least and off[i] > 1e-3:
            out.append(round(float(np.median(off[i:j + 1])), 6))  # to a hertz: a line is matched within TOGETHER
        i = j + 1
    return out


def named(places, scans, found):
    """Which of the clocks a line is one of, by where it starts in each scan on the target. `places` is a frequency in
    MHz for each scan, None where it was not measured; `found` is what `session` gives. For the nearest clock: its place
    in `found`, how far the line is from the clock's place in each scan, and the highest line within TOGETHER of its
    place in the others."""
    best = None
    for number, clock in enumerate(found):
        at = [(f / (1 + p * 1e-6)) for f, p in zip(places, clock["ppm"]) if f is not None]
        own, step = float(np.mean(at)), clock["step_mhz"]
        round_number = step * round(own / step)
        spots = [round_number] + [round_number + k * b for b in clock["beside_mhz"] for k in (-3, -2, -1, 1, 2, 3)]
        spot = min(spots, key=lambda x: abs(x - own))
        apart = [None if f is None else round((f - spot * (1 + p * 1e-6)) / HERTZ, 1)
                 for f, p in zip(places, clock["ppm"])]
        worst = max(abs(a) for a in apart if a is not None)
        if worst <= TOGETHER and (best is None or worst < best["worst_hz"]):
            best = {"number": number, "step_mhz": step, "line_mhz": round(spot, 6), "apart_hz": apart,
                    "worst_hz": worst, "others": []}
            for f, p, rows in zip(places, clock["ppm"], scans):
                near = rows[np.abs(rows[:, 0] - spot * (1 + p * 1e-6)) <= TOGETHER * HERTZ]
                best["others"].append(None if f is not None or not len(near) else round(float(near[:, 1].max()), 1))
    return best


def highest(rows, at):
    """The height of the highest line within TOGETHER of a place, or None where there is none."""
    low, high = np.searchsorted(rows[:, 0], [at - TOGETHER * HERTZ, at + TOGETHER * HERTZ])
    return float(rows[low:high, 1].max()) if high > low else None


def strongest(places, clock, line_mhz, scans):
    """An event that is a line of a clock, set beside the strongest line the clock has within NEAR of it, of those there
    in every scan on the target. `heights` is that line's in each scan and `event` the event's own; `share` is the
    event's part of it where both are there; `left` is the height the middle share gives the event in each scan off the
    target. None where the clock has no such line."""
    step, on = clock["step_mhz"], [i for i, f in enumerate(places) if f is not None]
    spots = {round(m * step + k * b, 6) for b in (0, *clock["beside_mhz"]) for k in range(-3, 4)
             for m in range(int((line_mhz - 2 * NEAR) / step), int((line_mhz + 2 * NEAR) / step) + 2)}
    best = None
    # the multiples first, so that one is not named by a side line of its neighbour that falls on the same place
    for spot in sorted(spots, key=lambda x: (abs(x - step * round(x / step)) > 1e-6, x)):
        if not 1e-3 < abs(spot - line_mhz) <= NEAR:
            continue
        got = [highest(rows, spot * (1 + p * 1e-6)) for rows, p in zip(scans, clock["ppm"])]
        if all(got[i] is not None for i in on) and (best is None or sum(got[i] for i in on) > best[0]):
            best = (sum(got[i] for i in on), spot, got)
    if best is None:
        return None
    _, spot, high = best
    own = [None if f is None else highest(rows, f) for f, rows in zip(places, scans)]
    share = [None if a is None or b is None else a / b for a, b in zip(own, high)]
    known = [s for s in share if s is not None]
    left = [None if i in on or h is None or not known else round(float(np.median(known)) * h, 1)
            for i, h in enumerate(high)]
    return {"line_mhz": spot, "heights": [None if h is None else round(h, 1) for h in high],
            "event": [None if h is None else round(h, 1) for h in own],
            "share": [None if s is None else round(s, 4) for s in share], "left": left,
            "struck_from": round(judge.FAINT, 1)}


def session(scans):
    """The clocks of the scans, each with the lines it has beside its multiples where it wanders enough to show them."""
    out = []
    for clock in clocks(scans):
        moves = wanders(clock)
        ride = riders(scans, clock["ppm"]) if moves else []
        out.append({**clock, "wanders": moves, "beside_mhz": beside(clock, ride)})
    return out


def main(argv):
    event = None
    if "--event" in argv:
        i = argv.index("--event")
        try:
            event = [float(x) for x in argv[i + 1].split(",")]
        except (IndexError, ValueError):
            raise SystemExit(__doc__) from None
        argv = argv[:i] + argv[i + 2:]
    if len(argv) != 1:
        raise SystemExit(__doc__)
    held = products(argv[0])
    heads = held[0][0]["heads"]
    on = [i for i, h in enumerate(heads) if h["on"]]
    if event and len(event) != len(on):
        raise SystemExit(f"--event wants a place for each of the {len(on)} scans on the target")
    scans = lines(held)
    got = {"what": "second-listen clocks 1", "slices": len(held), "scans": [{"on": h["on"], "tstart": h["tstart"]}
                                                                           for h in heads], "clocks": session(scans)}
    if event:
        places = [event[on.index(i)] if i in on else None for i in range(len(heads))]
        is_one = named(places, scans, got["clocks"])
        got["event"] = {"places_mhz": event, "clock": is_one}
        if is_one:
            got["event"]["strongest"] = strongest(places, got["clocks"][is_one["number"]], is_one["line_mhz"], scans)
    print(json.dumps(got, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
