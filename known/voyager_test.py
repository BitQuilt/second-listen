"""Holds the three searches to finding a real transmitter in a real recording: the Voyager 1 spacecraft's carrier.

    python3 known/voyager_test.py

known/voyager.h5 is a window of the five-minute Green Bank Telescope recording of Voyager 1 that Breakthrough Listen
publishes as a test file, sixteen time samples by 16,384 channels with nothing changed (known/make_voyager.py cuts
it, and known/MANIFEST.json names it by hash). The carrier is the brightest thing in it, and it drifts because the
spacecraft and the telescope move against each other.

Where the carrier is, is measured here with no search: in each time sample the brightest channel of the window, the
centre of the power in the seven channels round it, and the straight line that fits those sixteen centres best. The
searches are then held to that line and to the figures they are known to give:
    steady    its strongest hit, `search(whiten(x))` as the slice step calls it, is within 10 Hz of the line at the
              recording's first moment and within one step of its own grid of drifts of the line's drift; and it is
              the channel, the frequency and the drift written below, to the last figure the search writes;
    curved    its strongest hit is on the line, as checks/score.py says on: within 10 Hz of it at some moment;
    blinking  the same;
    the two sidebands, the lines the spacecraft's telemetry puts either side of the carrier, are steady hits too,
              the same distance either side and at the carrier's drift;
    the search run as a runner runs it, `python3 search/steady.py known/voyager.h5 hits.csv`, writes the carrier on
              the first line of its hits;
    and where site/data/voyager.json is beside this copy, the figures the site states are the ones found here.
It prints one line of JSON and ends with 0 where all of that holds.

Measured on 19 December 2026: the line fitted through the sixteen centres is at 8419.297032 MHz at the first moment
and drifts -0.3783 Hz/s, and the steady search gives 8419.297031 MHz and -0.3765 Hz/s, 1.1 Hz and 0.002 Hz/s from
it. Over the whole recording the steady search gives the same channel, drift and height to the bit, the window
being wide enough that nothing outside it reaches the carrier's whitening.
"""
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "search"))
sys.path.insert(0, os.path.join(ROOT, "checks"))
import h5py  # noqa: E402
import hdf5plugin  # noqa: E402,F401  (registers the bitshuffle filter)
import numpy as np  # noqa: E402

import blinking  # noqa: E402
import curved  # noqa: E402
import score  # noqa: E402
import steady  # noqa: E402

# What the steady search is known to give for the carrier, as search/steady.py writes a hit.
CHANNEL = 8192
FREQUENCY_MHZ = "8419.297030661"
DRIFT_HZ_S = "-0.37654"
HEIGHT = 1131.9  # in units of the noise, to a tenth
SIDEBANDS = 8109  # channels either side of the carrier, about 22.66 kHz


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return "sha256:" + h.hexdigest()


def line_of(x):
    """The carrier's track measured with no search: the channel it is at when the recording begins and the channels
    it moves in a time sample, from the least-squares line through the centre of power of each time sample's
    brightest seven channels, taken at the middle of the sample."""
    centres = []
    for row in x.astype(np.float64):
        k = int(np.argmax(row))
        a, b = max(0, k - 3), min(len(row), k + 4)
        power = row[a:b] - float(np.median(row))
        centres.append(float((np.arange(a, b) * power).sum() / power.sum()))
    times = [t + 0.5 for t in range(len(centres))]
    mt, mc = sum(times) / len(times), sum(centres) / len(centres)
    slope = sum((t - mt) * (c - mc) for t, c in zip(times, centres)) / sum((t - mt) ** 2 for t in times)
    return mc - slope * mt, slope


def strongest(best, least, apart, most=5):
    """The channels where a search's best sum stands above its threshold, strongest first, no two within `apart`."""
    kept = []
    for c in np.argsort(-best)[:4000]:
        if best[c] <= least or len(kept) >= most:
            break
        if all(abs(int(c) - k) > apart for k in kept):
            kept.append(int(c))
    return kept


def main():
    with open(os.path.join(HERE, "MANIFEST.json"), encoding="utf-8") as f:
        manifest = json.load(f)["window"]
    path = os.path.join(HERE, "voyager.h5")
    with h5py.File(path, "r") as h:
        d = h["data"]
        x = d[:, 0, :].astype(np.float32)
        fch1, foff, tsamp = float(d.attrs["fch1"]), float(d.attrs["foff"]), float(d.attrs["tsamp"])
    T = x.shape[0]
    held = {"the file is the one the manifest names": sha256_of(path) == manifest["sha256"],
            "its samples are the ones the manifest names":
                "sha256:" + hashlib.sha256(np.ascontiguousarray(x, dtype="<f4").tobytes()).hexdigest()
                == manifest["samples_sha256"]}

    # The carrier's line, with no search, as checks/score.py reads a planted signal's.
    channel0, per_sample = line_of(x)
    line_mhz, line_drift = fch1 + foff * channel0, per_sample * foff * 1e6 / tsamp
    truth = [{"kind": "steady", "snr": "carrier", "f_start_mhz": line_mhz, "drift_hz_s": line_drift,
              "accel_hz_s2": 0.0, "on_from_s": 0.0, "on_to_s": T * tsamp}]

    def on_the_line(mhz, drift_hz_s=0.0):
        return score.score(truth, [(mhz * 1e6, drift_hz_s)])["found"] == 1

    # Steady: the strongest hit, its place when the recording begins and its drift.
    best, drift = steady.search(steady.whiten(x))
    hits = strongest(best, steady.THRESHOLD, steady.KEEP_APART)
    c = hits[0] if hits else -1
    found_mhz = fch1 + foff * c
    found_drift = float(drift[c]) * foff * 1e6 / tsamp
    one_step = steady.STEP * abs(foff) * 1e6 / tsamp
    held["steady: within 10 Hz of the line when the recording begins"] = abs(found_mhz - line_mhz) * 1e6 <= 10.0
    held["steady: within one step of its drifts of the line's drift"] = abs(found_drift - line_drift) <= one_step
    held["steady: the known channel, frequency and drift"] = (
        c == CHANNEL and f"{found_mhz:.9f}" == FREQUENCY_MHZ and f"{found_drift:.5f}" == DRIFT_HZ_S)
    held["steady: the known height"] = abs(float(best[c]) - HEIGHT) <= 0.1
    sides = sorted(hits[1:3])
    held["steady: the two sidebands, the same distance either side at the carrier's drift"] = (
        sides == [CHANNEL - SIDEBANDS, CHANNEL + SIDEBANDS] and all(float(drift[s]) == float(drift[c]) for s in sides))

    # Curved gives a hit where its track is at the middle of the recording, blinking at the middle of the three time
    # samples it sums, and neither gives a drift: each is on the line where it is within 10 Hz of it at some moment.
    pooled = curved.search(curved.whiten(x))
    j = int(np.argmax(pooled))
    curved_mhz = fch1 + foff * (j * curved.POOL + (curved.POOL - 1) / 2)
    held["curved: its strongest hit is on the line"] = bool(pooled[j] > curved.THRESHOLD) and on_the_line(curved_mhz)
    blink = blinking.search(blinking.whiten(x))
    k = int(np.argmax(blink))
    blinking_mhz = fch1 + foff * k
    held["blinking: its strongest hit is on the line"] = (
        bool(blink[k] > blinking.THRESHOLD) and on_the_line(blinking_mhz))

    # The search as a runner runs it, on the window as a recording.
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "hits.csv")
        ran = subprocess.run([sys.executable, os.path.join(ROOT, "search", "steady.py"), path, out],
                             capture_output=True, text=True)
        rows = []
        if ran.returncode == 0 and os.path.exists(out):
            with open(out, newline="") as f:
                rows = list(csv.reader(f))
    held["steady as a runner runs it: the carrier is its first hit"] = rows[1:2] == [[FREQUENCY_MHZ, DRIFT_HZ_S]]

    site = os.path.join(ROOT, "site", "data", "voyager.json")
    if os.path.exists(site):
        with open(site, encoding="utf-8") as f:
            stated = json.load(f).get("found", {})
        held["the site's figures are the ones found here"] = (
            f'{stated.get("frequency_mhz", 0):.9f}' == FREQUENCY_MHZ
            and f'{stated.get("drift_hz_s", 0):.5f}' == DRIFT_HZ_S)

    passed = all(held.values())
    print(json.dumps({
        "passed": passed,
        "not_held": [name for name, ok in held.items() if not ok],
        "line": {"frequency_mhz": round(line_mhz, 9), "drift_hz_s": round(line_drift, 5)},
        "steady": {"channel": c, "frequency_mhz": f"{found_mhz:.9f}", "drift_hz_s": f"{found_drift:.5f}",
                   "height": round(float(best[c]), 1), "hz_from_the_line": round(abs(found_mhz - line_mhz) * 1e6, 2),
                   "sidebands_mhz": [f"{fch1 + foff * s:.9f}" for s in sides]},
        "curved": {"frequency_mhz": f"{curved_mhz:.9f}", "height": round(float(pooled[j]), 1)},
        "blinking": {"frequency_mhz": f"{blinking_mhz:.9f}", "height": round(float(blink[k]), 1)},
        "held": len(held),
    }))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
