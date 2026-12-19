"""Holds the injector to the same bytes on every machine, and measures what its strength means to the steady search.

    python3 reduce/inject_test.py             the check: one line of JSON, and 0 where everything holds
    python3 reduce/inject_test.py --hashes    the two hashes alone, to pin after a change that is meant to move them

Three things are held.
    The plan. The 24 lines of a slice named by a fixed samples hash, under a real recording's header values, hash
    to PLAN: so the dealing, the places, the signs and the drifts are the same bits wherever this runs.
    An injected window. The three scans on the target of one window of real recordings (checks/real), with the 24
    lines of a plan over the window's 16,384 channels added to each, hash to WINDOW: so the noise taken beside each
    line, each sweep's shares and each sum are the same bits too.
    The strength. A line of strength 20 that does not sweep, added at LINES places of the checks' noise, is found by
    the steady search's `search(whiten(x))` within a channel of its place. Its height there over 20 is printed as
    `steady_over_strength`, and is to lie between LEAST and MOST. It is near 1 / (sqrt(2) x 1.04) = 0.68 and not 1:
    the steady search sums two channels at its slowest drifts, which costs a line in one channel sqrt(2), and its
    whitening counts the noise 1.04 times its standard deviation. Measured, it is 0.71: the search keeps the best
    of its drifts, which adds a little. So a strength is what a search matched to the line would be handed, and
    the steady search's own sum is about seven tenths of it.
Beside it the same is measured for a line of checks/plant.py at the same places and the same strength, which is
4 Hz wide: `plant_over_strength`, and `inject_over_plant`, the ratio of the two. A line of plant.py is given the
same height in its peak channel and carries power in the channels beside it too, so the steady search stands higher
on it. The two are printed to three places: plant.py's line is made with exp, which is not the same in the last
bit on every chip, and nothing here that is hashed uses it.

The check passes under each Python the project is run with only where the two hashes are the pinned ones, so three
runs that pass have made the same bytes.
"""
import hashlib
import json
import os
import platform
import sys

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "search"))
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import inject  # noqa: E402
import plant  # noqa: E402
import steady  # noqa: E402

SAMPLES = "sha256:c46958ead86d3d754e6bcc51cefd9ec3d1be4e41e124e2b0d7b73ea8bdd9cbff"  # slice 1 of the first cadence
REAL = os.path.join(HERE, "..", "checks", "real", "hip17147-a-186-473752.h5")
PLAN = "sha256:ae0c63d8da087bc0f0c0cab62b46e0ebd534e572a2ef97ad3a6fc097754e23f9"
WINDOW = "sha256:ad1b5b6bd09d59e1ec594c23274ff50e672d8f62fdb449e967ae1a4cf46088c2"
STRENGTH, LINES, FROM, WIDTH = 20.0, 16, 500000, 65536
LEAST, MOST = 0.6, 0.76


def real_window():
    """One window of real recordings: its six scans and their headers."""
    with h5py.File(REAL, "r") as h:
        scans = [h[f"scan{i}"][:].astype("<f4") for i in range(6)]
        heads = [{k: (bool(v) if k == "on" else float(v)) for k, v in h[f"scan{i}"].attrs.items()} for i in range(6)]
    return scans, heads


def hashes():
    """The hash of a plan's bytes, and of a real window's three scans on the target with a plan's lines added."""
    scans, heads = real_window()
    rows = inject.plan(SAMPLES, heads, 1 << 20)
    planned = "sha256:" + hashlib.sha256(np.ascontiguousarray(rows).tobytes()).hexdigest()
    first, h = inject.first_on(heads), hashlib.sha256()
    small = inject.plan(SAMPLES, heads, scans[0].shape[1])
    for x, head in zip(scans, heads):
        if head["on"]:
            x = x.copy()
            for row in small:
                inject.add(x, 0, head, first, row)
            h.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
    return planned, "sha256:" + h.hexdigest(), rows


def heights():
    """The steady search's height on a line of strength 20 that does not sweep, at LINES places of the checks' noise:
    the injector's line and plant.py's, each height the mean over the places, less the mean with nothing planted."""
    x, attrs, _root = plant.load(os.path.join(HERE, "..", "checks", "noise.h5"))
    x = x[:, FROM:FROM + WIDTH]
    head = {"on": True, "foff": float(attrs["foff"]), "tsamp": float(attrs["tsamp"]), "tstart": float(attrs["tstart"])}
    places = [2048 + (WIDTH - 4096) // LINES * i for i in range(LINES)]
    ours, theirs = x.copy(), x.astype(np.float64)
    sigma_f = plant.WIDTH_HZ / (2 * np.sqrt(2 * np.log(2)))
    df = abs(head["foff"]) * 1e6
    for c in places:
        row = np.zeros((), dtype=inject.ROW)
        row["channel"], row["drift"], row["strength"] = c, 0.0, STRENGTH
        inject.add(ours, 0, head, head, row)
        local = x[:, max(0, c - 2000):c + 2000]
        level = STRENGTH * 1.4826 * float(np.median(np.abs(local - np.median(local)))) / np.sqrt(x.shape[0])
        k = np.arange(c - 8, c + 10)
        theirs[:, k] += level * np.exp(-(((k - c) * df) ** 2) / (2 * sigma_f**2))
    out, found_at = {}, True
    for name, planted in (("nothing", x), ("inject", ours), ("plant", theirs.astype(np.float32))):
        best, _drift = steady.search(steady.whiten(planted))
        tops = []
        for c in places:
            k = c - 3 + int(np.argmax(best[c - 3:c + 4]))
            tops.append(float(best[k]))
            if name == "inject" and (abs(k - c) > 1 or best[k] < steady.THRESHOLD):
                found_at = False
        out[name] = float(np.mean(tops))
    return out, found_at


def main(argv):
    planned, window, rows = hashes()
    if "--hashes" in argv:
        print(json.dumps({"plan": planned, "window": window}))
        return 0
    cells = sorted(int(r["id"]) for r in rows) == list(range(len(inject.LADDER)))
    part = (1 << 20) / len(rows)
    placed = all(p * part + 0.1 * part <= r["channel"] < p * part + 0.9 * part for p, r in enumerate(rows))
    tops, found_at = heights()
    ratio = tops["inject"] / STRENGTH
    result = {"numpy": np.__version__, "python": sys.version.split()[0], "machine": platform.machine(),
              "plan": planned, "window": window,
              "plan_is_pinned": planned == PLAN, "window_is_pinned": window == WINDOW,
              "every_cell_once": cells, "each_in_its_part": bool(placed), "found_at_its_channel": found_at,
              "steady_over_strength": round(ratio, 3), "plant_over_strength": round(tops["plant"] / STRENGTH, 3),
              "inject_over_plant": round(tops["inject"] / tops["plant"], 3),
              "steady_on_nothing": round(tops["nothing"], 2)}
    result["passed"] = bool(result["plan_is_pinned"] and result["window_is_pinned"] and cells and placed
                            and found_at and LEAST <= ratio <= MOST)
    print(json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
