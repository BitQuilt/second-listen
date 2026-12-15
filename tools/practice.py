"""A practice cadence, so the slice step and a closer look can be tried on an event without waiting for a real one:
six scans made from checks/noise.h5, each with its noise arranged afresh, and three signals planted in them.

    python3 tools/practice.py <folder> <archive address>

The three signals:
    far      in the three scans on the target and in none off it, drifting steadily across the whole cadence, as a
             signal from the target's direction does;
    near     in all six scans, as a transmitter on Earth is wherever the telescope points;
    once     in the first scan alone.
So the slice step finds one event, the far signal, and counts the near one as seen off the target and the once one as
not found again. The scans keep the noise recording's channels and time samples, with a header that puts them at
1399.5 MHz and down and five and a half minutes apart; the practice target is PRACTICE. The folder gets the six scans
and practice-manifest.json, which names the cadence practice-a at the archive address the scans are served from, by a
server that answers byte ranges. SECOND_LISTEN_MANIFEST=<that manifest> points the slice step and the tools at it.
"""
import hashlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import plant  # noqa: E402

TOP_MHZ = 1399.5
APART_S = 330.0  # seconds from the start of one scan to the start of the next
START_MJD = 61000.5
ON = (True, False, True, False, True, False)
# Each signal: the channel it starts at in the first scan, its drift in Hz/s, its strength summed along its track in a
# scan, in units of the noise, and the scans it is in.
SIGNALS = {
    "far": {"channel": 300000, "drift": 0.25, "strength": 40, "scans": (0, 2, 4)},
    "near": {"channel": 600000, "drift": -0.15, "strength": 40, "scans": (0, 1, 2, 3, 4, 5)},
    "once": {"channel": 800000, "drift": 0.2, "strength": 40, "scans": (0,)},
}


def plant_track(out, x, f_first_hz, drift, strength, seconds, fch1, foff, tsamp):
    """One signal planted in one scan: its track f_first_hz + drift * t, t counted from the cadence's start."""
    T, N = out.shape
    df = abs(foff) * 1e6
    sigma_f = plant.WIDTH_HZ / (2 * np.sqrt(2 * np.log(2)))
    c = int(round((f_first_hz - fch1 * 1e6) / (foff * 1e6)))
    local = x[:, max(0, c - 2000):c + 2000]
    sigma = 1.4826 * float(np.median(np.abs(local - np.median(local))))
    level = strength * sigma / np.sqrt(T)
    for n in range(T):
        a = f_first_hz + drift * (seconds + n * tsamp)
        b = f_first_hz + drift * (seconds + (n + 1) * tsamp)
        for s in range(plant.SUB):
            p = (a + (b - a) * s / plant.SUB - fch1 * 1e6) / (foff * 1e6)
            k = np.arange(int(np.floor(p)) - 8, int(np.floor(p)) + 10)
            k = k[(k >= 0) & (k < N)]
            out[n, k] += level / plant.SUB * np.exp(-(((k - p) * df) ** 2) / (2 * sigma_f**2))


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main(argv):
    folder, archive = argv[0], argv[1].rstrip("/")
    os.makedirs(folder, exist_ok=True)
    x, attrs, root = plant.load(os.path.join(HERE, "..", "checks", "noise.h5"))
    foff, tsamp = float(attrs["foff"]), float(attrs["tsamp"])
    scans = []
    for i in range(6):
        noise = plant.fresh(x, np.random.default_rng(7000 + i))
        out = noise.astype(np.float64)
        seconds = i * APART_S
        for s in SIGNALS.values():
            if i in s["scans"]:
                f_first = (TOP_MHZ + foff * s["channel"]) * 1e6
                plant_track(out, noise, f_first, s["drift"], s["strength"], seconds, TOP_MHZ, foff, tsamp)
        head = dict(attrs)
        head["fch1"] = TOP_MHZ
        head["tstart"] = START_MJD + seconds / 86400.0
        head["source_name"] = "PRACTICE" if ON[i] else f"PRACTICE_OFF_{i // 2 + 1}"
        name = f"practice-a-{i}.h5"
        path = os.path.join(folder, name)
        plant.save(path, out.astype(np.float32), head, root)
        scans.append({"file": name, "target": head["source_name"], "on": ON[i], "bytes": os.path.getsize(path),
                      "md5": md5_of(path), "mjd": head["tstart"]})
        print(f"{name}: {'on' if ON[i] else 'off'} the target", flush=True)
    manifest = {
        "what": "A practice cadence made by tools/practice.py from checks/noise.h5, with three signals planted in it.",
        "cadences": {
            "practice-a": {
                "target": "PRACTICE",
                "telescope": "none: noise from a Green Bank Telescope recording, with planted signals",
                "archive": archive,
                "slices": 1,
                "date": "a practice day",
                "band_mhz": [round(TOP_MHZ + foff * x.shape[1], 2), TOP_MHZ],
                "scans": scans,
            }
        },
    }
    with open(os.path.join(folder, "practice-manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
