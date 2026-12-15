"""Plants artificial narrowband signals of known strength in the noise recording, and writes the recording and the
list of what was planted. The strengths straddle the edge where the pinned searches in checks/pinned/ start to miss,
so a search that does better finds more of them.

    python3 checks/plant.py <steady|curved|blinking|empty> <seed> <recording.h5> <truth.csv>

Three kinds, eighteen signals a recording:
    steady    a narrow line that drifts at a steady rate, up to 0.5 Hz/s either way, on for the whole recording;
    curved    a narrow line whose drift rate changes steadily through the recording, so its track is curved;
    blinking  a narrow line at a steady drift that is on for three of the sixteen time samples.
A signal's strength is its signal-to-noise ratio summed along its own track over the samples it is on, before the
smearing of a drifting line across channels is counted: level = strength * sigma / sqrt(samples on), where sigma is
the noise beside it. Each recording is made from checks/noise.h5 with every time sample's middle seven tenths of
the band rolled round by an offset of its own, so the noise of one seed is not the noise of another, track for
track. The same seed makes the same recording on any machine.
"""
import csv
import sys

import h5py
import hdf5plugin
import numpy as np

# Measured on 12 December 2026 with the pinned searches: steady began to miss below 12, curved below 18 and blinking
# below 12, so each kind's eighteen signals run from a little above that edge to well below it.
STRENGTHS = {
    "steady": [14, 12, 10, 9, 8, 7] * 3,
    "curved": [22, 18, 15, 13, 11, 9] * 3,
    "blinking": [16, 13, 11, 10, 9, 8] * 3,
    "empty": [],
}
ON = 3  # the time samples a blinking signal is on
WIDTH_HZ = 4.0  # a line's full width at half its peak
SUB = 10  # steps a line's sweep through one time sample is averaged over
FIELDS = ["kind", "snr", "f_start_mhz", "drift_hz_s", "accel_hz_s2", "on_from_s", "on_to_s"]


def load(path):
    """The samples as 16 by 1,048,576 32-bit floats, and the header's values."""
    with h5py.File(path, "r") as h:
        d = h["data"]
        return d[:, 0, :].astype(np.float32), dict(d.attrs.items()), dict(h.attrs.items())


def save(path, x, attrs, root):
    with h5py.File(path, "w") as h:
        for k, v in root.items():
            h.attrs[k] = v
        d = h.create_dataset("data", data=x[:, None, :], chunks=(1, 1, 16384), **hdf5plugin.Bitshuffle(nelems=0, cname="lz4"))
        for k, v in attrs.items():
            d.attrs[k] = v


def fresh(x, rng):
    """The noise in a fresh arrangement: each time sample's middle seven tenths rolled round by its own offset."""
    x = x.copy()
    n = x.shape[1]
    lo, hi = int(0.15 * n), int(0.85 * n)
    for t in range(x.shape[0]):
        x[t, lo:hi] = np.roll(x[t, lo:hi], int(rng.integers(20000, hi - lo - 20000)))
    return x


def plant(x, kind, rng, fch1, foff, tsamp):
    """The recording with the kind's signals planted, and a row for each: its track and the samples it is on."""
    T, N = x.shape
    df = abs(foff) * 1e6
    sigma_f = WIDTH_HZ / (2 * np.sqrt(2 * np.log(2)))
    out = x.astype(np.float64)
    rows, taken = [], []
    strengths = STRENGTHS[kind]
    for i in rng.permutation(len(strengths)):
        snr = strengths[i]
        while True:
            c0 = int(rng.integers(int(0.12 * N), int(0.88 * N)))
            if all(abs(c0 - t) > 4000 for t in taken):
                break
        taken.append(c0)
        sign = 1.0 if rng.random() < 0.5 else -1.0
        accel, first, last = 0.0, 0, T
        if kind == "steady":
            drift = sign * float(rng.uniform(0.05, 0.5))
        elif kind == "curved":
            drift = sign * float(rng.uniform(0.0, 0.2))
            accel = (1.0 if rng.random() < 0.5 else -1.0) * float(rng.uniform(0.004, 0.008))
        else:
            drift = sign * float(rng.uniform(0.05, 0.5))
            first = int(rng.integers(1, T - ON))
            last = first + ON
        local = x[:, max(0, c0 - 2000):c0 + 2000]
        sigma = 1.4826 * float(np.median(np.abs(local - np.median(local))))
        level = snr * sigma / np.sqrt(last - first)
        f0 = fch1 * 1e6 + foff * 1e6 * c0  # Hz at the recording's first moment

        def track(t):
            return f0 + drift * t + accel * t * t / 2

        for n in range(first, last):
            a, b = track(n * tsamp), track((n + 1) * tsamp)
            for s in range(SUB):
                p = (a + (b - a) * s / SUB - fch1 * 1e6) / (foff * 1e6)  # the line's place, in channels
                k = np.arange(int(np.floor(p)) - 8, int(np.floor(p)) + 10)
                k = k[(k >= 0) & (k < N)]
                out[n, k] += level / SUB * np.exp(-(((k - p) * df) ** 2) / (2 * sigma_f**2))
        rows.append({"kind": kind, "snr": snr, "f_start_mhz": f"{f0 / 1e6:.9f}", "drift_hz_s": f"{drift:.6f}",
                     "accel_hz_s2": f"{accel:.6f}", "on_from_s": f"{first * tsamp:.3f}", "on_to_s": f"{last * tsamp:.3f}"})
    return out.astype(np.float32), rows


def make(noise_path, kind, seed):
    """The recording of a kind and a seed, its rows, and the header to save it under."""
    x, attrs, root = load(noise_path)
    rng = np.random.default_rng(seed)
    planted, rows = plant(fresh(x, rng), kind, rng, float(attrs["fch1"]), float(attrs["foff"]), float(attrs["tsamp"]))
    return planted, rows, attrs, root


def write_truth(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    import os

    kind, seed, rec, truth = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    planted, rows, attrs, root = make(os.path.join(os.path.dirname(os.path.abspath(__file__)), "noise.h5"), kind, seed)
    save(rec, planted, attrs, root)
    write_truth(truth, rows)
    print(f"{rec}: {len(rows)} {kind} signals planted from seed {seed}")
