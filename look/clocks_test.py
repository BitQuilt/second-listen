"""Tries the naming of a recording's clocks on six made scans, where what is there is known.

    python3 look/clocks_test.py

Each scan holds 60,000 separate lines at places drawn at random between 1100 and 1900 MHz, the same share of them at
rest from scan to scan as moved, and three devices:
    first    12.5 MHz steps, 9 parts in a million low, moving 0.04 from scan to scan, on 40 multiples: strong, each of
             its lines with a skirt, peaks a tenth as high as the line out to the reach of the fastest drift
    second   62.5 MHz steps, 4 parts high and moving the other way, on 10 multiples, with lines SIDE MHz to each side
             of six of them, a distance that four decimals do not hold, which the first would hide if its lines were
             not taken away. At 1375 MHz it is strong, four times stronger in the scans on the target than off it, and
             one line beside is a hundredth of it throughout
    still    10 MHz steps with no error, on 30 multiples, as what keeps the observatory's own time does
Held to: the three are found and nothing else, each at its step, its error within 0.005 of what was made in every scan;
the skirt is no clock; the second is known by its lines SIDE MHz beside; an event on one of those lines is named, with
the faint line found again off the target, and is set beside the line at 1375 MHz as a hundredth of it, which leaves the
height it has off the target; one 200 Hz away is not named, nor one that starts on the clock's place and does not move
with it; and lines at random alone give no clock. It prints one line of JSON and ends with 0 where all of it holds.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clocks  # noqa: E402

FIRST, LAST, SCANS = 1100.0, 1900.0, 6
CHANNEL = -2.835503418452676e-06  # MHz
WIDTH = 1 << 20
SIDE = 1.3671875  # MHz
CLOCKS = {
    "first": {"step": 12.5, "ppm": [-9.0 - 0.04 * i for i in range(SCANS)]},
    "second": {"step": 62.5, "ppm": [4.0 + 0.05 * i for i in range(SCANS)]},
    "still": {"step": 10.0, "ppm": [0.0] * SCANS},
}


def made(dice, with_clocks=True):
    """Six scans as the products give them, cut into slices of one recording's width."""
    rest = dice.uniform(FIRST, LAST, 30000)
    scans = []
    for i in range(SCANS):
        rows = [np.stack([np.r_[rest, dice.uniform(FIRST, LAST, 30000)], dice.uniform(8, 60, 60000)], 1)]
        if with_clocks:
            first, second, still = (CLOCKS[k] for k in ("first", "second", "still"))
            for m in np.linspace(89, 151, 40).round():
                at = m * first["step"] * (1 + first["ppm"][i] * 1e-6)
                rows.append([[at, 900.0]] + [[at + k * 9 * CHANNEL, 90.0] for k in range(-9, 10) if k])
            for m in range(18, 28):
                high = 30.0 if m != 22 else 500.0 if i % 2 else 2000.0
                rows.append([[m * second["step"] * (1 + second["ppm"][i] * 1e-6), high]])
            for m in range(19, 25):
                for side in (-SIDE, SIDE):
                    high = 5.0 if (m, side) == (22, -SIDE) and i % 2 else 20.0  # one faint in the scans off
                    rows.append([[(m * second["step"] + side) * (1 + second["ppm"][i] * 1e-6), high]])
            for m in np.linspace(111, 189, 30).round():
                rows.append([[m * still["step"], 40.0]])
        scans.append(np.concatenate([np.asarray(r, dtype=np.float64) for r in rows]))
    held, start = [], LAST
    while start > FIRST:
        head = [{"fch1": start, "foff": CHANNEL, "on": i % 2 == 0, "tstart": 57523.8 + i / 300} for i in range(SCANS)]
        tables = {}
        for i, rows in enumerate(scans):
            channel = np.round((rows[:, 0] - start) / CHANNEL).astype(np.int64)
            here = (channel >= 0) & (channel < WIDTH)
            table = np.zeros(int(here.sum()), [("channel", "<u4"), ("value", "<f4"), ("drift", "<f4")])
            table["channel"], table["value"] = channel[here], rows[here, 1]
            tables[f"peaks/{i}/steady"] = table
        held.append(({"heads": head}, tables))
        start += CHANNEL * WIDTH
    return held


def main():
    dice = np.random.default_rng(20261225)
    scans = clocks.lines(made(dice))
    found = clocks.session(scans)
    said = {"found": [[c["step_mhz"], c["ppm"][0], c["multiples"][0], c["beside_mhz"]] for c in found]}
    right = []
    for made_as in CLOCKS.values():
        right.append(sum(c["step_mhz"] == made_as["step"] and max(abs(a - b) for a, b in zip(c["ppm"], made_as["ppm"]))
                         <= 0.005 for c in found) == 1)
    said["three_and_no_more"] = all(right) and len(found) == 3
    second = next((c["beside_mhz"] for c in found if c["step_mhz"] == 62.5), [])
    said["known_by_what_is_beside"] = len(second) == 1 and abs(second[0] - SIDE) < 2e-6
    ppm = CLOCKS["second"]["ppm"]
    line = 22 * 62.5 - SIDE
    on = [line * (1 + ppm[i] * 1e-6) if i % 2 == 0 else None for i in range(SCANS)]
    is_one = clocks.named(on, scans, found)
    said["event"] = is_one
    said["named"] = bool(is_one) and is_one["step_mhz"] == 62.5 and abs(is_one["line_mhz"] - line) < 2e-6
    said["there_off_the_target"] = bool(is_one) and [o for o in is_one["others"][1::2]] == [5.0, 5.0, 5.0]
    most = clocks.strongest(on, found[is_one["number"]], line, scans) if is_one else None
    said["strongest"] = most
    said["a_hundredth_of_the_strongest"] = (bool(most) and most["line_mhz"] == 1375.0
                                            and most["share"] == [0.01, None] * 3 and most["left"] == [None, 5.0] * 3)
    aside = [None if f is None else f + 200e-6 for f in on]
    stays = [None if f is None else on[0] for f in on]
    said["one_beside_is_not"] = clocks.named(aside, scans, found) is None
    said["one_that_stays_is_not"] = clocks.named(stays, scans, found) is None
    said["none_in_lines_at_random"] = clocks.session(clocks.lines(made(dice, with_clocks=False))) == []
    said["passed"] = all(v for k, v in said.items() if k not in ("found", "event", "strongest"))
    print(json.dumps(said))
    return 0 if said["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
