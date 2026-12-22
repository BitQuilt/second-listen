"""The planted signals of the search check, in the receiver's own noise, and how a search is scored on them.

The noise is checks/quiet.npz: eight stretches of 65,536 channels of a real cadence, each in six scans, where no
pinned search found anything (checks/pack.py). A seed decides everything else, so the same seed makes the same
recordings on any machine.

For the score, the forty-eight stretches are put end to end in a random order, each turned end for end in frequency,
in time, in both or in neither, and rolled round, and that twice over: twelve recordings of 524,288 channels. Lines
are planted at random places no nearer than 1,000 channels to one another, 128 a recording and 1,536 in all. A
strength is a line's signal-to-noise ratio summed along its own track over the samples it is on, before the smearing
of a drifting line across channels is counted. The eight strengths straddle the edge where the pinned searches start
to miss, in equal numbers:
    steady    a line four hertz wide drifting at 0.05 to 0.5 Hz/s either way, on for the whole recording;
    curved    a line whose drift changes by 0.004 to 0.008 Hz/s each second, on for the whole recording;
    blinking  a line at a steady drift, on for three of the sixteen time samples.

Nothing but the line itself says where a line is. The noise is packed in steps of a sixteenth of its scatter, and a
value a line was added to would stand between two steps, so every value is first moved by a random part of a step.

A search gives a height at every channel. Its peaks over all twelve recordings, no two within APART channels, are
taken strongest first. A peak on no planted line's track is a false alarm, and the score is the lines found before the
twentieth. So a search is scored on how well it tells a faint line from noise, and not on where its THRESHOLD stands:
a lower threshold alone gains nothing.

For the slice step, the eight stretches stand as they were recorded, side by side, in the six scans of the cadence,
and 128 lines are planted in the three scans on the target and in none off it, as slice/kept_test.py plants them.
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STRENGTHS = {
    "steady": (5, 5.5, 6, 6.5, 7, 7.5, 8, 9),
    "curved": (7, 8, 8.5, 9, 9.5, 10, 11, 12),
    "blinking": (6, 6.5, 7, 7.5, 8, 8.5, 9, 10),
}
STEP_STRENGTHS = {"steady": (8, 10, 12, 14), "curved": (10, 13, 16, 20), "blinking": (9, 11, 12, 13)}
ROUNDS = 2  # times the whole of the noise is used, arranged afresh each time
SIDE = 8  # stretches to a recording
A_ROUND = 6  # recordings to a round, in which no stretch is used twice
SPACING = 4096  # channels to each planted line, on the whole
GAP = 1000  # channels no two lines are within
APART = 200  # channels no two peaks are within, whatever the search says of its own hits
FALSE_ALARMS = 20  # the false alarm that ends the count
FLOOR = 4.0  # peaks under this height are not looked at: thousands of them are noise
WITHIN_HZ = 10.0  # how near a line's track a peak is to be
SCATTER = 0.1035  # the noise's scatter, as a share of its level
ON = 3  # the time samples a blinking line is on
WIDTH_HZ = 4.0  # a line's full width at half its peak
SUB = 10  # steps a line's sweep through one time sample is averaged over
SKY = -0.1  # Hz/s: what the telescope's own motion gives a line from the sky at these frequencies


class Noise:
    def __init__(self, path=os.path.join(HERE, "quiet.npz")):
        with np.load(path) as z:
            self.heads = json.loads(str(z["heads"]))
            self.kept = {k: z[k] for k in z.files if k != "heads"}
        self.slices = sorted(self.heads, key=int)
        first = self.heads[self.slices[0]][0]
        self.hz, self.tsamp = first["foff"] * 1e6, first["tsamp"]  # the frequency falls from channel to channel

    def level(self, name, rng):
        """A stretch as powers about 1, each value moved by a random part of the step it was packed in."""
        steps = self.kept[name] + rng.random(self.kept[name].shape, dtype=np.float32) - np.float32(0.5)
        return 1 + np.float32(SCATTER) * (steps / 16 - 6)


def draw(out, c0, level, first, last, hz_at, hz, tsamp):
    """Adds a line to a recording: at channel c0 when hz_at is nought, `level` high over samples first to last. Gives
    the lowest and highest channel its middle passes."""
    spread = WIDTH_HZ / (2 * np.sqrt(2 * np.log(2)))
    near = np.arange(-8, 10)
    t = (np.arange(first, last)[:, None] + (np.arange(SUB) + 0.5) / SUB) * tsamp
    places = c0 + hz_at(t) / hz
    for n, row in zip(range(first, last), places):
        for p in row:
            k = int(np.floor(p)) + near
            k = k[(k >= 0) & (k < out.shape[1])]
            out[n, k] += level / SUB * np.exp(-(((k - p) * hz) ** 2) / (2 * spread**2))
    return float(places.min()), float(places.max())


def beside(x, c):
    """The noise's scatter beside a channel."""
    local = x[:, max(0, c - 1000):c + 1000]
    return 1.4826 * float(np.median(np.abs(local - np.median(local))))


def places(rng, channels):
    """Where a recording's lines go: one to each SPACING channels on the whole, at random, no two within GAP."""
    count = channels // SPACING
    return np.sort(rng.integers(0, channels - count * GAP, count)) + np.arange(count) * GAP + GAP // 2


def either(rng):
    return 1.0 if rng.random() < 0.5 else -1.0


def recordings(noise, kind, seed):
    """The twelve recordings of a kind and a seed, one at a time, each with a row for each of its lines: its
    strength, and the lowest and highest channel a peak on it may stand at."""
    rng = np.random.default_rng(seed)
    names = sorted(noise.kept)
    lines = ROUNDS * len(names) * noise.kept[names[0]].shape[1] // SPACING
    strengths = iter(rng.permutation(np.resize(np.array(STRENGTHS[kind], dtype=float), lines)))
    for _ in range(ROUNDS):
        order = rng.permutation(len(names))
        for a in range(0, len(names), SIDE):
            parts = []
            for j in order[a:a + SIDE]:
                x = noise.level(names[j], rng)
                x = x[:, ::-1] if rng.random() < 0.5 else x
                x = x[::-1] if rng.random() < 0.5 else x
                parts.append(np.roll(x, int(rng.integers(x.shape[1])), axis=1))
            clean = np.concatenate(parts, axis=1)
            out, rows, samples = clean.copy(), [], clean.shape[0]
            for c0 in places(rng, clean.shape[1]):
                bend, first, last = 0.0, 0, samples
                if kind == "curved":
                    drift, bend = either(rng) * rng.uniform(0.0, 0.2), either(rng) * rng.uniform(0.004, 0.008)
                else:
                    drift = either(rng) * rng.uniform(0.05, 0.5)
                if kind == "blinking":
                    first = int(rng.integers(1, samples - ON))
                    last = first + ON
                strength = float(next(strengths))
                level = strength * beside(clean, c0) / np.sqrt(last - first)
                lo, hi = draw(out, c0, level, first, last, lambda t: drift * t + bend * t * t / 2, noise.hz,
                              noise.tsamp)
                near = WITHIN_HZ / abs(noise.hz)
                rows.append((strength, lo - near, hi + near))
            yield out.astype(np.float32), rows


def peaks(best, rows, most=600):
    """A recording's peaks, strongest first, no two within APART: each one's height, and the line it is on or -1."""
    ends = np.array([hi for _strength, _lo, hi in rows])
    order = np.nonzero(best > FLOOR)[0]
    order = order[np.argsort(-best[order], kind="stable")]
    taken = np.zeros(len(best), dtype=bool)
    out = []
    for c in order:
        if taken[c]:
            continue
        taken[max(0, c - APART):c + APART + 1] = True
        line = int(np.searchsorted(ends, c))
        out.append((float(best[c]), line if line < len(rows) and rows[line][1] <= c else -1))
        if len(out) >= most:
            break
    return out


def score(lists):
    """The lines found before the last false alarm counted, as (recording, line) pairs, and the height that ended the
    count."""
    found, false_alarms, height = set(), 0, FLOOR
    for height, r, line in sorted(((h, r, line) for r, ps in enumerate(lists) for h, line in ps), reverse=True):
        if line >= 0:
            found.add((r, line))
            continue
        false_alarms += 1
        if false_alarms == FALSE_ALARMS:
            return found, height
    return found, FLOOR


def cadence(noise, kind, seed):
    """Six scans of the eight stretches side by side as recorded, with the kind's 128 lines in the three on the target;
    their heads; and the frequency in MHz each line has when the cadence begins."""
    rng = np.random.default_rng(seed)
    heads = [dict(h) for h in noise.heads[noise.slices[0]]]
    scans = [np.concatenate([noise.level(f"{n}-{i}", rng) for n in noise.slices], axis=1) for i in range(len(heads))]
    lines = places(rng, scans[0].shape[1])
    strengths = rng.permutation(np.resize(np.array(STEP_STRENGTHS[kind], dtype=float), len(lines)))
    at = []
    for q, c0 in enumerate(lines):
        at.append(heads[0]["fch1"] + heads[0]["foff"] * c0)
        carried = either(rng) * rng.uniform(0.05, 0.4) if kind == "steady" else SKY
        drift, bend = (0.1, -0.006) if kind == "curved" else (carried, 0.0)
        for x, h in zip(scans, heads):
            if not h["on"]:
                continue
            since = (h["tstart"] - heads[0]["tstart"]) * 86400.0
            first, last = 0, x.shape[0]
            if kind == "blinking":
                first = int(rng.integers(1, x.shape[0] - ON))
                last = first + ON
            level = strengths[q] * beside(x, c0) / np.sqrt(last - first)
            draw(x, c0, level, first, last, lambda t: carried * since + drift * t + bend * t * t / 2, noise.hz,
                 noise.tsamp)
    return scans, heads, at


def windows(path=os.path.join(HERE, "windows.npz")):
    """The windows of real recordings where the interference is thickest: for each, its six scans and their heads."""
    with np.load(path) as z:
        for name, heads in json.loads(str(z["heads"])).items():
            scans = []
            for i in range(len(heads)):
                low, middle, high = z[f"{name}-{i}"].astype("<u4")
                scans.append(((low | middle << 8 | high << 16) << 8).view("<f4"))
            yield scans, heads
