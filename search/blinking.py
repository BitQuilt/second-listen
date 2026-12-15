"""Finds narrow lines that are on for only three time samples, in a Breakthrough Listen filterbank recording.

    python3 blinking/search.py <recording.h5> <hits.csv>

The recording is whitened a block at a time, then summed over every three consecutive time samples along every
straight track of a grid of drift rates, after smoothing each time sample by the width a line smears across in it.
Sums that stand well above the noise are hits, and a hit is given at the middle of the three samples it is on.
"""
import csv
import sys

import h5py
import hdf5plugin  # noqa: F401  (registers the bitshuffle filter)
import numpy as np
from scipy.ndimage import uniform_filter1d

WINDOW = 2001  # channels the noise level is taken over
THRESHOLD = 7.0  # a sum's height, in units of its noise, that is a hit
MOST_SHIFT = 4  # channels a track moves from one time sample to the next, at most; 0.5 Hz/s is 3.27
ON = 3  # the time samples a signal is on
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
    """The best sum over three consecutive time samples along a straight track, for each channel the track crosses
    in the middle one."""
    T, N = z.shape
    best = np.full(N, -np.inf, dtype=np.float32)
    acc = np.empty(N, dtype=np.float32)
    for o in sorted(range(-MOST_SHIFT, MOST_SHIFT + 1), key=abs):
        zs = boxcar(z, abs(o) + 2)
        lo, hi = abs(o), N - abs(o)
        for s in range(T - ON + 1):
            acc[:] = -np.inf
            acc[lo:hi] = zs[s, lo - o:hi - o]
            acc[lo:hi] += zs[s + 1, lo:hi]
            acc[lo:hi] += zs[s + 2, lo + o:hi + o]
            np.maximum(best, acc, out=best)
    return best / np.sqrt(ON)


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
    for c in order:
        if all(abs(c - k) > KEEP_APART for k in hits):
            hits.append(int(c))
        if len(hits) >= 100:
            break
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frequency_mhz", "drift_hz_s"])
        for c in hits:
            w.writerow([f"{fch1 + foff * c:.9f}", ""])


if __name__ == "__main__":
    main()
