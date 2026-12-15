"""Scores a list of hits against the list of what was planted in a recording.

    python3 checks/score.py <truth.csv> <hits.csv>

truth.csv has a line for each planted signal: its kind, its strength, its frequency at the recording's first moment
in MHz, its drift there in Hz/s, how fast the drift changes in Hz/s per second, and the seconds between which it is
on. Its track is
    f(t) = f_start + drift * t + accel * t * t / 2, for t from on_from to on_to.
hits.csv has a header line and then a line for each hit: a frequency in MHz, then optionally a drift in Hz/s. Lines
after the first 200 are not read.

A hit is on a track when its frequency is within 10 Hz of the track at some time while the signal is on, or when its
frequency carried along from the recording's first moment at the hit's drift comes within 10 Hz of the track then.
A planted signal is found when a hit is on its track. A hit on no planted signal's track is a false hit.
"""
import csv
import json
import sys

WITHIN_HZ = 10.0
READ = 200
STEP_S = 0.25
MOST_DRIFT = 4.0


def track(row):
    """The signal's track while it is on: (seconds, Hz) pairs."""
    f0 = float(row["f_start_mhz"]) * 1e6
    drift, accel = float(row["drift_hz_s"]), float(row["accel_hz_s2"])
    t, end, out = float(row["on_from_s"]), float(row["on_to_s"]), []
    while t <= end:
        out.append((t, f0 + drift * t + accel * t * t / 2))
        t += STEP_S
    return out


def read_hits(path):
    hits = []
    with open(path, newline="") as f:
        rows = list(csv.reader(f))
    for row in rows[1:READ + 1]:
        try:
            freq = float(row[0]) * 1e6
        except (ValueError, IndexError):
            continue
        try:
            drift = max(-MOST_DRIFT, min(MOST_DRIFT, float(row[1])))
        except (ValueError, IndexError):
            drift = 0.0
        hits.append((freq, drift))
    return hits


def score(truth, hits):
    """How many of the truth's signals the hits found, and how many hits were on no track."""
    tracks = [(row, track(row)) for row in truth]
    found, false_hits = set(), 0
    for freq, drift in hits:
        on_something = False
        for i, (_row, tr) in enumerate(tracks):
            span = MOST_DRIFT * tr[-1][0] + 2 * WITHIN_HZ
            if freq < min(f for _, f in tr) - span or freq > max(f for _, f in tr) + span:
                continue
            if any(abs(freq - f) <= WITHIN_HZ or abs(freq + drift * t - f) <= WITHIN_HZ for t, f in tr):
                on_something = True
                found.add(i)
        if not on_something:
            false_hits += 1
    by = {}
    for i, (row, _tr) in enumerate(tracks):
        got, of = by.get(str(row["snr"]), (0, 0))
        by[str(row["snr"])] = (got + (1 if i in found else 0), of + 1)
    return {"hits read": len(hits), "found": len(found), "planted": len(tracks), "false hits": false_hits,
            "by strength": {k: f"{g} of {o}" for k, (g, o) in by.items()}}


if __name__ == "__main__":
    print(json.dumps(score(list(csv.DictReader(open(sys.argv[1], newline=""))), read_hits(sys.argv[2]))))
