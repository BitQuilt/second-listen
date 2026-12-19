"""Plants a fixed, seeded ladder of artificial lines in a slice's scans on the target, so a reading can say how
faint a line it would have found there.

    python3 reduce/inject.py <samples hash>     prints the plan for a slice of that name, as one line of JSON

    plan(samples, heads, channels)      the 24 lines of a slice: where each begins, how it drifts, how strong it is
    add(x, lo, head, first, row)        one line added to a window of one scan's raw power
    noise(x, lo, head, first, row)      the noise's standard deviation beside the line, a time sample at a time

The ladder is six strengths by four drifts, STRENGTHS by DRIFTS_HZ_S. The fastest drift, 1.5 Hz/s, is beyond what
the steady search covers today, on purpose: the record then shows the cliff. Everything of a plan comes from
SHA-256 over a fixed tag and the slice's samples hash: the slice is cut into 24 equal parts, the 24 cells of the
ladder are dealt to the parts, each line is placed in the middle four fifths of its part, and each drift's sign is
drawn the same way. So the same slice has the same ladder on any machine, and no two slices have the same one.

A line is one transmitter across the whole cadence. At a time t its place, in channels, is
    row.channel + row.drift x (t - the first on scan's start) / tsamp
so it stands in the later scans on the target where its drift has carried it. A place is a channel's centre where
it is a whole number: channel k holds the places from k - 1/2 to k + 1/2. Within one time sample the line sweeps
from its place at the sample's start to its place at the end, and its power is shared among the channels it crosses
by the time it spends in each.

What `strength` means. A line that stays in one channel for a whole scan sums to `strength`, in units of the noise
of that sum, over the scan's time samples: its power in one time sample is strength / sqrt(samples) times the
noise's standard deviation there. That standard deviation is taken from the window before the line is added: for
each time sample, 1.4826 times the median absolute deviation of the REACH channels either side of the line's place
at the scan's start. The medians are the lower of the two middle values, an exact selection, so the same on every
machine. checks/plant.py means the same by its strength for the peak channel of a line that does not drift, and
its lines are 4 Hz wide, so they carry more power beside the peak: reduce/inject_test.py measures the ratio.

What the model leaves out, so nobody reads more into a number than is there:
    the channel's response between channel centres. A real line midway between two channels loses power to both
    and leaks into others; here every part of the sweep counts in full for the channel it is in.
    any width of the line itself. The line is as narrow as a line can be, and a real one may be wider.
    any change of the line's power, its drift or the telescope's gain through the cadence, and the telescope's
    pointing: the same line is added to each scan on the target, at the height its own noise gives it.
    the noise the line itself would add. The line's power is added and nothing more.
A strength is therefore the most a search can be handed: a real line of the same total power stands no higher.

Only arithmetic that is the same on every machine is used: +, -, x, /, sqrt of a whole number, comparisons,
exact selections and SHA-256. No random generator of numpy's, no exp, sin, cos, pow or log. It needs numpy 2 or
later, where a 32-bit float is not widened by a Python number beside it.
"""
import hashlib
import json
import math
import sys

import numpy as np

if int(np.__version__.split(".")[0]) < 2:
    raise SystemExit("reduce/inject.py needs numpy 2 or later: numpy 1 widens 32-bit floats another way")

TAG = b"second-listen inject 1\n"
STRENGTHS = (6.0, 8.0, 10.0, 14.0, 20.0, 40.0)
DRIFTS_HZ_S = (0.05, 0.2, 0.45, 1.5)  # sizes; the last is beyond what the steady search covers today
LADDER = tuple((s, d) for s in STRENGTHS for d in DRIFTS_HZ_S)  # a cell's id is its place in this list
REACH = 2000  # channels either side of a line's place that its noise is taken over
MAD_TO_SD = 1.4826  # a normal distribution's standard deviation over its median absolute deviation
ROW = np.dtype([("id", "<u2"), ("channel", "<f8"), ("drift", "<f4"), ("strength", "<f4")])


def drawn(samples, what, i):
    """A whole number from 0 to 2^64 - 1 for one question about one slice: SHA-256 over the tag, the slice's samples
    hash, the question and its number."""
    text = TAG + str(samples).encode() + b"\0" + what.encode() + b"\0" + str(int(i)).encode()
    return int.from_bytes(hashlib.sha256(text).digest()[:8], "big")


def share_of_one(samples, what, i):
    """A number from 0 up to and not 1 for one question about one slice: 53 drawn bits over 2^53, exact."""
    return (drawn(samples, what, i) >> 11) / 9007199254740992.0


def first_on(heads):
    """The header of the first scan on the target."""
    return next(h for h in heads if h["on"])


def line(cell, channel, sign, head):
    """One row: a cell of the ladder at a place, in channels, at the first moment of the first scan on the target,
    with its drift's sign in Hz/s. The drift is kept in channels a time sample, signed, from the head's foff and
    tsamp: a line that climbs in frequency goes down the channels where foff is negative."""
    strength, hz_s = LADDER[cell]
    row = np.zeros((), dtype=ROW)
    row["id"], row["channel"], row["strength"] = cell, channel, strength
    row["drift"] = np.float32(sign * hz_s * float(head["tsamp"]) / (float(head["foff"]) * 1e6))
    return row


def plan(samples, heads, channels):
    """The 24 lines of a slice, lowest channel first: `samples` is the slice's samples hash, `heads` its scans'
    headers and `channels` how many channels it holds."""
    cells = list(range(len(LADDER)))
    for i in range(len(cells) - 1, 0, -1):  # the cells dealt to the parts: a shuffle from the last place down
        j = drawn(samples, "deal", i) % (i + 1)
        cells[i], cells[j] = cells[j], cells[i]
    head, part = first_on(heads), float(channels) / len(LADDER)
    rows = np.zeros(len(LADDER), dtype=ROW)
    for p, cell in enumerate(cells):
        channel = p * part + part * (0.1 + 0.8 * share_of_one(samples, "place", p))
        sign = 1.0 if drawn(samples, "sign", p) & 1 else -1.0
        rows[p] = line(cell, channel, sign, head)
    return rows


def steps_to(head, first):
    """Time samples from the first scan on the target's start to this scan's start."""
    return (float(head["tstart"]) - float(first["tstart"])) * 86400.0 / float(first["tsamp"])


def place(row, head, first, sample):
    """The line's place, in channels, at the start of a time sample of a scan; `sample` may be a fraction."""
    return float(row["channel"]) + float(row["drift"]) * (steps_to(head, first) + sample)


def lower_median(v):
    """The lower of the two middle values, or the middle one: an exact selection."""
    k = (len(v) - 1) // 2
    return float(np.partition(v, k)[k])


def noise(x, lo, head, first, row):
    """The noise's standard deviation beside a line in a window of one scan, for each time sample, as 64-bit
    floats: 1.4826 times the median absolute deviation of the channels within REACH of the line's place at the
    scan's start. `x` is the window's raw power and `lo` its first channel. Where the window holds 2 x REACH
    channels about the line the answer does not depend on how the window was cut; where it holds none, zeros."""
    centre = math.floor(place(row, head, first, 0) + 0.5)
    a, b = max(0, centre - REACH - lo), min(x.shape[1], centre + REACH - lo)
    out = np.zeros(x.shape[0], dtype=np.float64)
    if b - a < 2:
        return out
    for n in range(x.shape[0]):
        v = x[n, a:b].astype(np.float64)
        out[n] = MAD_TO_SD * lower_median(np.abs(v - lower_median(v)))
    return out


def add(x, lo, head, first, row, sd=None):
    """Adds one line to `x`, a window of one scan's raw power as 32-bit floats, time samples by channels, whose
    first channel is `lo`. `head` is the scan's header, `first` the header of the first scan on the target and `row`
    a row of a plan. `sd` is the noise beside the line where the caller has taken it already, with noise(), which
    it must have done before anything was added. The part of a line outside the window is left out."""
    sd = noise(x, lo, head, first, row) if sd is None else sd
    samples, width = x.shape
    level = float(row["strength"]) / math.sqrt(samples)
    for n in range(samples):
        a, b = place(row, head, first, n), place(row, head, first, n + 1)
        low, high = min(a, b), max(a, b)
        k = np.arange(math.floor(low + 0.5), math.floor(high + 0.5) + 1, dtype=np.int64)
        if high > low:
            share = (np.minimum(high, k + 0.5) - np.maximum(low, k - 0.5)) / (high - low)
        else:
            share = np.ones(1, dtype=np.float64)
        inside = (k >= lo) & (k < lo + width)
        j = k[inside] - lo
        x[n, j] = (x[n, j].astype(np.float64) + level * sd[n] * share[inside]).astype(np.float32)


def said(rows, head):
    """A plan as JSON keeps it: each line's cell, channel, drift in Hz/s and strength."""
    hz = float(head["foff"]) * 1e6 / float(head["tsamp"])
    return [{"id": int(r["id"]), "channel": float(r["channel"]), "drift_hz_s": round(float(r["drift"]) * hz, 4),
             "strength": float(r["strength"])} for r in rows]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    # The headers' values a plan reads, as the first cadence's recordings give them.
    heads = [{"on": True, "foff": -2.835503418452676e-06, "tsamp": 17.986224128, "tstart": 57523.80299768518}]
    print(json.dumps({"samples": sys.argv[1], "channels": 1 << 20, "plan": said(plan(sys.argv[1], heads, 1 << 20),
                                                                                heads[0])}))
