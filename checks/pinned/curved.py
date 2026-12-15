"""Finds narrow lines whose drift rate changes steadily, so that their tracks are curved, in a Breakthrough Listen filterbank recording.

    python3 curved/search.py <recording.h5> <hits.csv>

The recording is whitened a block at a time and pooled two channels to one, then summed along every parabolic
track of a grid of drifts and accelerations, after smoothing each time sample by the width a line smears across in
it. Sums that stand well above the noise are hits, and a hit is given where its track is at the middle of the
recording.
"""
import csv
import sys

import h5py
import hdf5plugin  # noqa: F401  (registers the bitshuffle filter)
import numpy as np
from scipy.ndimage import uniform_filter1d

WINDOW = 2001  # channels the noise level is taken over
THRESHOLD = 6.2  # a sum's height, in units of its noise, that is a hit
POOL = 2  # channels to a pooled bin
MOST_ACCEL = 1.0  # channels per time sample per time sample; 0.008 Hz/s/s is 0.95
MOST_DRIFT = 1.5  # channels per time sample at the first moment; 0.2 Hz/s is 1.31
STEP_ACCEL = 0.015
STEP_DRIFT = 0.1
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
    """The best sum along a parabolic track, for each pooled bin the track crosses at the middle of the recording."""
    T, N = z.shape
    n = N // POOL
    zp = (z[:, :n * POOL].reshape(T, n, POOL).sum(axis=2) / np.sqrt(POOL)).astype(np.float32)
    smooth = {w: boxcar(zp, w) for w in range(1, 8)}
    t = np.arange(T) + 0.5
    mid = T / 2
    best = np.full(n, -np.inf, dtype=np.float32)
    acc = np.empty(n, dtype=np.float32)
    for a in np.arange(-MOST_ACCEL, MOST_ACCEL + 1e-9, STEP_ACCEL):
        for d in np.arange(-MOST_DRIFT, MOST_DRIFT + 1e-9, STEP_DRIFT):
            pos = (d * t + a * t * t / 2) - (d * mid + a * mid * mid / 2)
            offs = np.round(pos / POOL).astype(int)
            widths = np.clip(np.round(np.abs(d + a * t) / POOL).astype(int) + 1, 1, 7)
            m = int(np.abs(offs).max())
            acc[:] = -np.inf
            acc[m:n - m] = 0
            for k in range(T):
                acc[m:n - m] += smooth[widths[k]][k, m + offs[k]:n - m + offs[k]]
            np.maximum(best, acc, out=best)
    return best / np.sqrt(T)


def main():
    with h5py.File(sys.argv[1], "r") as h:
        d = h["data"]
        x = d[:, 0, :].astype(np.float32)
        fch1, foff = float(d.attrs["fch1"]), float(d.attrs["foff"])
    z = whiten(x)
    del x
    best = search(z)
    order = np.argsort(-best)
    order = order[best[order] > THRESHOLD][:4000]
    hits = []
    for j in order:
        if all(abs(j - k) * POOL > KEEP_APART for k in hits):
            hits.append(int(j))
        if len(hits) >= 100:
            break
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frequency_mhz", "drift_hz_s"])
        for j in hits:
            w.writerow([f"{fch1 + foff * (j * POOL + (POOL - 1) / 2):.9f}", ""])


if __name__ == "__main__":
    main()
