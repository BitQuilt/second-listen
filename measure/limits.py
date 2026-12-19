"""Turns a strength of reduce/inject.py's ladder into a flux and a transmitter's power, with every assumption said.

    python3 measure/limits.py                the limits for the ladder's six strengths, as JSON
    python3 measure/limits.py 12 25          the limits for the strengths named

The formula is the one the published searches of these recordings use for a narrow line:

    flux = strength x SEFD x sqrt(channel width / (polarisations x seconds))             in W/m2
    power = 4 x pi x distance^2 x flux                                                    in W, radiated all ways

What is assumed, and each is printed with the numbers:
    SEFD             10 Jy, the system equivalent flux density the published searches take for the Green Bank
                     Telescope's L band receiver. Nominal, not calibrated: no recording here was held to a source of
                     known flux, and the receiver's own figure changes across its band and with where it points.
    polarisations    2, summed in the recordings.
    channel width    2.835503418452676 Hz, the first cadence's fine channel as its recordings' headers give it.
    seconds          16 time samples of 17.986224128 s, one scan: 287.78 s. A strength is one scan's sum, and a line
                     must stand in three scans to be an event, so no more time than one scan is counted.
    strength         reduce/inject.py's: what a line that stays in one channel sums to over a scan, in units of that
                     sum's noise, the noise taken as 1.4826 times a median absolute deviation. It is the most a
                     search can be handed. The live steady search reports about 0.71 of it for such a line and less
                     for one that sweeps (reduce/inject_test.py), so a published search's threshold of 10 in its own
                     sums is not a strength of 10 here. Which strengths the live step recovers, and in what, is
                     measure/completeness.py's to say; this file only changes units.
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
this file gives 2.04e12 W, 0.97 of the published number. The formula and the units are therefore theirs; where the
last three hundredths went was not found, and the published number may be rounded from inputs a little different.
"""
import json
import math
import sys

JY = 1e-26  # W/m2/Hz
PARSEC_M = 648000.0 / math.pi * 149597870700.0
SEFD_JY = 10.0  # nominal for the Green Bank Telescope's L band receiver, not calibrated
POLARISATIONS = 2
CHANNEL_HZ = 2.835503418452676
SECONDS = 16 * 17.986224128
PARALLAX_MAS = 38.3253  # HD 22879 = HIP 17147, Gaia EDR3 by way of SIMBAD, 19 December 2026
DISTANCE_PC = 1000.0 / PARALLAX_MAS
STRENGTHS = (6.0, 8.0, 10.0, 14.0, 20.0, 40.0)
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
    return {**p, "this_file_watts": float(f"{ours:.4g}"), "over_published": round(ours / p["watts"], 3),
            "agrees_within_a_twentieth": bool(abs(ours / p["watts"] - 1.0) < 0.05)}


def main(argv):
    strengths = [float(a) for a in argv] or list(STRENGTHS)
    out = {
        "assumed": {"sefd_jy": SEFD_JY, "sefd_is": "nominal, not calibrated", "polarisations": POLARISATIONS,
                    "channel_hz": CHANNEL_HZ, "seconds": round(SECONDS, 3), "seconds_is": "one scan of 16 time samples",
                    "star": "HIP 17147 = HD 22879", "parallax_mas": PARALLAX_MAS,
                    "parallax_from": "Gaia EDR3 (2020yCat.1350....0G) as SIMBAD gave it on 19 December 2026",
                    "distance_pc": round(DISTANCE_PC, 3), "power_is": "radiated equally all ways (EIRP)",
                    "strength_is": "a line in one channel summed over a scan, in units of its noise; the most a "
                                   "search can be handed, and not the height a search reports"},
        "limits": [{"strength": s, "flux_w_m2": float(f"{flux(s):.4g}"), "power_w": float(f"{power(s):.4g}")}
                   for s in strengths],
        "check": check(),
    }
    print(json.dumps(out, indent=1))
    return 0 if out["check"]["agrees_within_a_twentieth"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
