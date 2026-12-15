"""Finds narrow lines drifting at a steady rate in a Breakthrough Listen filterbank recording.

    python3 steady/search.py <recording.h5> <hits.csv>

The recording is whitened a block at a time, then summed along every straight track of a grid of drift rates, after
smoothing each time sample by the width a line smears across in it. Sums that stand well above the noise are hits.
"""
import csv
import sys

import h5py
import hdf5plugin  # noqa: F401  (registers the bitshuffle filter)
import numpy as np
from scipy.ndimage import uniform_filter1d

WINDOW = 2001  # channels the noise level is taken over
THRESHOLD = 6.6  # a sum's height, in units of its noise, that is a hit
MOST_DRIFT_CH = 3.7  # channels per time sample; 0.5 Hz/s is 3.27
STEP = 0.07  # channels per time sample between one trial drift and the next
KEEP_APART = 200  # channels between two hits


def whiten(x):
    x = x.astype(np.float64)
    m = uniform_filter1d(x, WINDOW, axis=1)
    sd = np.sqrt(uniform_filter1d((x - m) ** 2, WINDOW, axis=1))
    for _ in range(2):
        r = np.clip(x - m, -3.5 * sd, 3.5 * sd)
        m = m + uniform_filter1d(r, WINDOW, axis=1)
        r = np.clip(x - m, -3.5 * sd, 3.5 * sd)
        sd = np.sqrt(uniform_filter1d(r * r, WINDOW, axis=1)) * 1.04
    return ((x - m) / sd).astype(np.float32)


def boxcar(z, w):
    """Each channel's sum over the w channels centred on it, in units of the noise."""
    if w == 1:
        return z
    return (uniform_filter1d(z, w, axis=1, mode="constant") * (w / np.sqrt(w))).astype(np.float32)


def search(z):
    T, N = z.shape
    drifts = np.arange(-MOST_DRIFT_CH, MOST_DRIFT_CH + 1e-9, STEP)
    drifts = drifts[np.argsort(np.round(np.abs(drifts)), kind="stable")]  # so that each smoothing is made once
    best = np.full(N, -np.inf, dtype=np.float32)
    best_d = np.zeros(N, dtype=np.float32)
    acc = np.empty(N, dtype=np.float32)
    cache = {}
    for d in drifts:
        w = int(round(abs(d))) + 2
        if w not in cache:
            cache.clear()
            cache[w] = boxcar(z, w)
        zs = cache[w]
        offs = [int(round(d * (t + 0.5))) for t in range(T)]
        lo, hi = max(0, -min(offs)), N - max(0, max(offs))
        acc[:] = 0
        for t in range(T):
            acc[lo:hi] += zs[t, lo + offs[t]:hi + offs[t]]
        acc[:lo] = -np.inf
        acc[hi:] = -np.inf
        better = acc > best
        best[better] = acc[better]
        best_d[better] = d
    return best / np.sqrt(T), best_d


def main():
    with h5py.File(sys.argv[1], "r") as h:
        d = h["data"]
        x = d[:, 0, :].astype(np.float32)
        fch1, foff, tsamp = float(d.attrs["fch1"]), float(d.attrs["foff"]), float(d.attrs["tsamp"])
    z = whiten(x)
    del x
    z_best, z_d = search(z)
    order = np.argsort(-z_best)
    order = order[z_best[order] > THRESHOLD][:4000]
    hits = []
    for c in order:
        if all(abs(c - k) > KEEP_APART for k, _ in hits):
            hits.append((int(c), float(z_d[c])))
        if len(hits) >= 100:
            break
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frequency_mhz", "drift_hz_s"])
        for c, d in hits:
            w.writerow([f"{fch1 + foff * c:.9f}", f"{d * foff * 1e6 / tsamp:.5f}"])


if __name__ == "__main__":
    main()
