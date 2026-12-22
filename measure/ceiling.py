"""How many of the search check's planted lines a perfect filter finds: the room there is above the pinned searches.

    python3 measure/ceiling.py

The check (checks/run_check.py) plants lines in noise and counts the ones a search finds before its twentieth false
alarm. Here each line is summed along its own track and shape as checks/quiet.py drew it, the sum that stands highest
over noise like this, and counted where it stands above HEIGHTS. A search that has to try every track meets as much
noise as the searches those heights are of, so it reaches its twentieth false alarm at about the same height. The
recordings are the check's own, from the seeds ./checks/<kind> uses, whitened as the pinned search whitens them.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "checks"))
import luck  # noqa: E402
import quiet  # noqa: E402

SEEDS = {"steady": 211, "curved": 311, "blinking": 411}
HEIGHTS = {"steady": 5.08, "curved": 5.58, "blinking": 5.65}  # where the best search tried had its 20th false alarm


def main():
    drawn, shapes = quiet.draw, []

    def draw(out, c0, level, first, last, hz_at, hz, tsamp):
        """checks/quiet.py's `draw`, keeping beside it the line's own shape, as a filter of unit length."""
        ends = np.abs(hz_at(np.linspace(0, out.shape[0] * tsamp, 65)) / hz)
        reach = int(ends.max()) + 20
        a, b = max(0, c0 - reach), min(out.shape[1], c0 + reach)
        shape = np.zeros((out.shape[0], b - a))
        drawn(shape, c0 - a, 1.0, first, last, hz_at, hz, tsamp)
        shapes.append((a, b, shape / np.sqrt((shape**2).sum())))
        return drawn(out, c0, level, first, last, hz_at, hz, tsamp)

    quiet.draw, noise = draw, quiet.Noise()
    for kind, seed in SEEDS.items():
        with open(os.path.join(HERE, "..", "checks", "pinned", f"{kind}.py"), encoding="utf-8") as f:
            search = luck.search_of(f.read())
        sums = []
        for x, _rows in quiet.recordings(noise, kind, seed):
            z = search.whiten(x)
            sums += [float((z[:, a:b] * shape).sum()) for a, b, shape in shapes]
            shapes.clear()
        print(json.dumps({"kind": kind, "planted": len(sums), "above": HEIGHTS[kind],
                          "a perfect filter finds": sum(v > HEIGHTS[kind] for v in sums)}), flush=True)


if __name__ == "__main__":
    main()
