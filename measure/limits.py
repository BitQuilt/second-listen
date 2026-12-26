"""Turns the strengths the live step recovered in real slices into a flux and a transmitter's power, with every
assumption said.

    python3 measure/limits.py                the strengths measure/completeness.json shows recovered in a slice of
                                             HIP 17147, each with its drifts, its count, its interval and its watts
    python3 measure/limits.py 12 25          the strengths named changed to watts, marked as a change of units alone

What is printed with no strength named. Only real slices are read: the noise there is another receiver's band and
the windows were cut where the interference is thickest, so neither is turned into watts. Each slice is printed by
itself and no two are added. For each slice two rows are looked at for each strength: the drifts up to 0.2 Hz/s
taken together, completeness.json's `slow`, and the drift of 0.45 Hz/s. A row is given watts where the low end of
its exact 95% interval is above SHOWN_ABOVE, a half: the count then shows that more than half of such lines are
recovered in that slice. Every other row is listed under `no_watts_for` with its count and no watts. A strength the
step never recovered is not a limit, and no watts are printed for it. STRENGTHS, the ladder's six, is kept for a
reader that changes the units of a planted line's strength, as tools/site.py does: it says nothing of recovery.

Which way the model moves the number. Every thing it leaves out makes a real line weaker than its strength, so a
real transmitter needs more power than is printed and never less. For the channel's response alone the review of
19 December 2026 worked out 1.1 times on average and up to 1.25 times, for a line between two channels of a fine
channel with no window, the search adding two channels: worked from memory of how the recordings are made, and not
measured here. A line wider than a channel, one that scintillates, a telescope pointed a little off, and a receiver
noisier than the nominal 10 Jy each ask for more again, and none is put in a number here. Nothing that drifts faster
than MOST_DRIFT_CH channels a time sample, about 0.58 Hz/s, is searched by the live step (search/steady.py). The new
reading's fast search reaches about 4.6 Hz/s; its recovery is not in completeness.json, and nothing here reads it.

The formula is the one the published searches of these recordings use for a narrow line:

    flux = strength x SEFD x sqrt(channel width / (polarisations x seconds))             in W/m2
    power = 4 x pi x distance^2 x flux                                                    in W, radiated all ways

What is assumed, and each is printed with the numbers:
    SEFD             10 Jy, the system equivalent flux density the published searches take for the Green Bank
                     Telescope's L band receiver. Nominal, not calibrated: no recording here was held to a source of
                     known flux, and the receiver's own figure changes across its band and with where it points.
    the band         1100 to 1900 MHz, what the receiver is made for, without the 1200 to 1340 MHz a filter in it
                     holds back (Price and others 2020, arXiv 1906.07750; Choza and others 2024, arXiv 2312.03943).
                     The recordings run past both ends. There and in the filter a line of the same strength took a
                     stronger transmitter, by how much no one here has measured, and the 10 Jy does not hold.
    polarisations    2, summed in the recordings.
    channel width    2.835503418452676 Hz, the first cadence's fine channel as its recordings' headers give it.
    seconds          16 time samples of 17.986224128 s, one scan: 287.78 s. A strength is one scan's sum, and a line
                     must stand in three scans to be an event, so no more time than one scan is counted.
    strength         reduce/inject.py's: what a line that stays in one channel sums to over a scan, in units of that
                     sum's noise, the noise taken as 1.4826 times a median absolute deviation. It is the most a
                     search can be handed. The live steady search reports about 0.71 of it for such a line and less
                     for one that sweeps (reduce/inject_test.py), so a published search's threshold of 10 in its own
                     sums is not a strength of 10 here. Which strengths the live step recovers, and in what, is
                     measure/completeness.py's to say, and this file reads it from there.
    the line         as narrow as a channel, with no loss between channel centres and none to the telescope's
                     pointing: a real line loses to each, so a real transmitter needs more power than is printed.
    distance         HIP 17147 is HD 22879. Its parallax is 38.3253 mas with an error of 0.0308, from Gaia EDR3
                     (2020yCat.1350....0G), as the SIMBAD database gave it on 19 December 2026 to a query for
                     HIP 17147 (the basic table's plx_value, asked at simbad.harvard.edu/simbad/sim-tap). The
                     distance used is 1000 / 38.3253 = 26.09 parsecs, with no correction to the parallax.
    power            as if radiated equally in every direction (EIRP). A transmitter aimed here needs less by its
                     own gain.

The check of the arithmetic. Price and others (2020, The Astronomical Journal 159, 86) give 2.1e12 W at 50 parsecs
for a signal-to-noise ratio of 10 at this telescope and band, as this project's notes quote them; the paper was not
read again for this file. With their values in the formula above, 10 Jy, 2 polarisations, 2.7939677 Hz and 300 s,
this file gives 2.04e12 W, 0.97 of the published number. The formula and the units are therefore theirs. The last
three hundredths are the channel's width, by the review of 19 December 2026: a channel of 3 Hz in place of 2.794
gives 2.115e12 W, 1.007 of the published number, and 7.07 Jy Hz, where the review recalls the paper's table giving
7.1. The paper was not read again by the review either, so that the published search took 3 Hz stays unread until
someone opens it. The check is printed both ways.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import exact  # noqa: E402

JY = 1e-26  # W/m2/Hz
PARSEC_M = 648000.0 / math.pi * 149597870700.0
SEFD_JY = 10.0  # nominal for the Green Bank Telescope's L band receiver, not calibrated
MADE_FOR_MHZ = (1100.0, 1900.0)  # what that receiver is made for
FILTERED_MHZ = (1200.0, 1340.0)  # what a filter in it holds back, to keep radars out
POLARISATIONS = 2
CHANNEL_HZ = 2.835503418452676
SECONDS = 16 * 17.986224128
PARALLAX_MAS = 38.3253  # HD 22879 = HIP 17147, Gaia EDR3 by way of SIMBAD, 19 December 2026
DISTANCE_PC = 1000.0 / PARALLAX_MAS
STRENGTHS = (6.0, 8.0, 10.0, 14.0, 20.0, 40.0)  # reduce/inject.py's ladder, for a reader that changes units alone
TSAMP = 17.986224128  # seconds in a time sample of the first cadence
MOST_DRIFT_CH = 3.7  # channels a time sample: search/steady.py's, the fastest drift the steady search covers
SHOWN_ABOVE = 0.5  # a row is given watts where the low end of its interval is above this
SLOW = 0.2  # Hz/s: completeness.json's `slow` takes the drifts up to this together
REACHED = 0.45  # Hz/s: the ladder's fastest drift under what the steady search covers
KEPT = os.path.join(HERE, "completeness.json")
LEAVES_OUT = ("A real transmitter needs more power than is printed, never less: 1.1 to 1.25 times for the channel's "
              "response alone (worked out by the review of 19 December 2026, not measured here), and more again for "
              "a line wider than a channel, one that scintillates, a telescope pointed a little off, or a receiver "
              "noisier than the nominal 10 Jy. Nothing drifting faster than about "
              f"{MOST_DRIFT_CH * CHANNEL_HZ / TSAMP:.2f} Hz/s is searched by the live step.")
PUBLISHED = {"who": "Price et al. 2020, AJ 159, 86, as quoted in this project's notes", "watts": 2.1e12,
             "strength": 10.0, "sefd_jy": 10.0, "polarisations": 2, "channel_hz": 2.7939677238464355,
             "seconds": 300.0, "distance_pc": 50.0}


def flux(strength, sefd_jy=SEFD_JY, polarisations=POLARISATIONS, channel_hz=CHANNEL_HZ, seconds=SECONDS):
    """The flux of a narrow line of a strength, in W/m2."""
    return strength * sefd_jy * JY * math.sqrt(channel_hz / (polarisations * seconds))


def power(strength, distance_pc=DISTANCE_PC, **how):
    """The power a transmitter at a distance radiates, equally all ways, to give a line of a strength, in W."""
    d = distance_pc * PARSEC_M
    return 4.0 * math.pi * d * d * flux(strength, **how)


def check():
    """The formula with the published search's own values, beside the number it published."""
    p = PUBLISHED
    ours = power(p["strength"], p["distance_pc"], sefd_jy=p["sefd_jy"], polarisations=p["polarisations"],
                 channel_hz=p["channel_hz"], seconds=p["seconds"])
    wider = power(p["strength"], p["distance_pc"], sefd_jy=p["sefd_jy"], polarisations=p["polarisations"],
                  channel_hz=3.0, seconds=p["seconds"])
    return {**p, "this_file_watts": float(f"{ours:.4g}"), "over_published": round(ours / p["watts"], 3),
            "agrees_within_a_twentieth": bool(abs(ours / p["watts"] - 1.0) < 0.05),
            "with_a_3_hz_channel": {"this_file_watts": float(f"{wider:.4g}"),
                                    "over_published": round(wider / p["watts"], 3),
                                    "read_again": False,
                                    "note": "the review of 19 December 2026 recalls the paper taking 3 Hz; the paper "
                                            "was not opened again, so this is unread"}}


def watts(strength):
    """A strength's flux and power, to four figures."""
    return {"flux_w_m2": float(f"{flux(strength):.4g}"), "power_w": float(f"{power(strength):.4g}")}


def slow(kept, name):
    """A slice's cells with the drifts up to SLOW taken together, as measure/completeness.py's `slow_of` makes them:
    from the file's own `slow` where it keeps one, else from its table, which is what `slow` is made of."""
    if name in kept.get("slow", {}):
        return kept["slow"][name]
    rows = kept["tables"][name]
    out = []
    for strength in sorted({r["strength"] for r in rows}):
        cells = [r for r in rows if r["strength"] == strength and r["drift_hz_s"] <= SLOW]
        out.append({"strength": strength, "drifts_up_to_hz_s": SLOW, "planted": sum(r["planted"] for r in cells),
                    "recovered": sum(r["recovered"] for r in cells)})
    return out


def recovered(kept):
    """The rows of each real slice in measure/completeness.json: those shown recovered, with watts, and the rest with
    none. A slice is read by itself, and the noise and the windows are not read at all."""
    shown, rest = [], []
    for name, s in kept["sets"].items():
        if s["group"] != "slices":
            continue
        rows = [{**r, "drifts_hz_s": f"up to {SLOW}"} for r in slow(kept, name)]
        rows += [{**r, "drifts_hz_s": f"{REACHED}"} for r in kept["tables"][name] if r["drift_hz_s"] == REACHED]
        for r in sorted(rows, key=lambda r: (r["drifts_hz_s"], r["strength"])):
            row = {"slice": name, "rounds": s["rounds"], "strength": r["strength"], "drifts_hz_s": r["drifts_hz_s"],
                   "recovered": r["recovered"], "planted": r["planted"],
                   "interval_95": exact.interval(r["recovered"], r["planted"])}
            if row["planted"] and row["interval_95"][0] > SHOWN_ABOVE:
                shown.append({**row, **watts(r["strength"])})
            else:
                rest.append(row)
    return shown, rest


def main(argv):
    assumed = {"sefd_jy": SEFD_JY, "sefd_is": "nominal, not calibrated", "polarisations": POLARISATIONS,
               "channel_hz": CHANNEL_HZ, "seconds": round(SECONDS, 3), "seconds_is": "one scan of 16 time samples",
               "star": "HIP 17147 = HD 22879", "parallax_mas": PARALLAX_MAS,
               "parallax_from": "Gaia EDR3 (2020yCat.1350....0G) as SIMBAD gave it on 19 December 2026",
               "distance_pc": round(DISTANCE_PC, 3), "power_is": "radiated equally all ways (EIRP)",
               "strength_is": "a line in one channel summed over a scan, in units of its noise; the most a "
                              "search can be handed, and not the height a search reports"}
    out = {"assumed": assumed, "leaves_out": LEAVES_OUT}
    if argv:
        out["units_alone"] = ("a change of units for the strengths named: nothing here says the step recovers a "
                              "line of any of them")
        out["limits"] = [{"strength": float(a), **watts(float(a))} for a in argv]
    else:
        with open(KEPT) as f:
            kept = json.load(f)
        shown, rest = recovered(kept)
        out["from"] = "measure/completeness.json, its real slices alone, each by itself"
        out["shown_where"] = (f"the low end of the exact 95% interval of the share recovered is above {SHOWN_ABOVE}: "
                              "the interval is the count's alone, and the slice is one place in one band")
        out["strength_is_good_to"] = kept.get("strength_is_good_to")
        out["recovered"] = shown
        out["no_watts_for"] = rest
    out["check"] = check()
    print(json.dumps(out, indent=1))
    return 0 if out["check"]["agrees_within_a_twentieth"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
