# Known answers

Two machines' readings of a slice stand beside each other only where the two compute the same numbers. A known
answer is a result given on bytes every copy of this repository holds, written down once and held on every machine
after: a name for every sum the slice step makes there, the names of what the new reading makes of two real windows,
and a real transmitter in a real recording that the searches find. `.github/workflows/check.yml` holds each push and
pull request to them on x86-64 Linux, arm64 Linux, arm64 macOS and x86-64 Windows, under Python 3.11 and 3.13, and
once more with the newest numpy and scipy.

## What each file holds

- `digest.py` runs the slice step's own `searched`, `judged` and `said` over `checks/noise.h5` and the eleven
  windows of `checks/real`, and hashes every sample read and every sum made into one name. With `--check` it compares
  with `digests.json` and names the first table and value that differ, and what it ran on. It refuses numpy before 2.
- `digests.json` is the known names: one for all, one a table, and each array's, so a difference is traced to its
  scan and its search. `python3 known/digest.py --write` writes it.
- `products.json` is what the new reading makes of two windows of `checks/real`, a quiet one (186-473752) and a
  crowded one (108-497664): the reduction's and the judge's names, and for each window its samples, the name and
  size of its packed product and the answer the judge gives. `python3 reading.py --selftest` holds a machine to it
  before any answer, and `python3 reading.py --write-known` writes it.
- `fast.json` is the same for the fast search, written and held beside `products.json`: the fast reduction's and the
  fast judge's names, and for each of the two windows its samples, the name and size of its packed fast product and
  the fast answer. It is a file of its own so that a change to the fast search's own files, which the reduction's
  name does not cover, does not rewrite `products.json`; a change to `reading.py`, which both names cover, rewrites
  both.
- `voyager.h5` is sixteen time samples by 16,384 channels of Breakthrough Listen's test recording of the Voyager 1
  spacecraft, unchanged, with the carrier crossing the middle. It is a recording in Breakthrough Listen's own format,
  so a search runs on it as on any other.
- `make_voyager.py` is how the window was cut, from the recording `checks/MANIFEST.json` names by hash, so anyone can
  cut it again and compare.
- `MANIFEST.json` names the window by the hash of its bytes and of its samples, and says where in the recording it
  is.
- `voyager_test.py` measures the carrier's line with no search, and holds the steady, curved and blinking searches
  to it.
- `all.py` runs every `*_test.py` in `reduce/`, `judge/`, `read/`, `audit/`, `tools/` and `measure/` that does not
  say it needs the network, and says which failed.

## What they are known to be

The names in `products.json` and `fast.json` change whenever the code their names cover changes, and are written
again then; each file says the Python, numpy, scipy and machine it was written with.

The slice step named `sha256:b6228e77f4ca3b0e5f46267bf1bdf6d14de28d229c94d881e23ca83f11083cd2` gives, over the
noise and the eleven windows, 12,779,520 sums from 34,078,720 samples, and their one name is

    sha256:50e62f1971ab1f2f43ec81804e1cf6ee0ff1809b08251b1b8efca9428d07610e

On 19 December 2026 three Pythons on one Mac printed that name: arm64 Python 3.11.2 with numpy 2.4.6 and scipy
1.17.1, the same versions on x86-64 under Rosetta, and arm64 Python 3.14.3 with numpy 2.5.5 and scipy 1.18.1.

In `voyager.h5` the carrier's line, fitted through the brightest channels of the sixteen time samples, is at
8419.297032 MHz when the recording begins and drifts -0.3783 Hz/s. The steady search gives 8419.297030661 MHz and
-0.37654 Hz/s, 1.1 Hz and 0.002 Hz/s from the line, at 1,131.9 times the noise, and the same over the whole
recording. The curved search and the blinking search each have their strongest hit on the line, and the steady
search finds the spacecraft's two sidebands 8,109 channels either side.

## A red job where nothing was changed

Each job computes on its own machine and compares with the names written here. Where the step that compares them
is red on a push that changed no code under `slice/` or `search/`, that machine's numbers are not the numbers of
every other machine, and its readings of the sky would differ from theirs the same way. The cause is almost always
the numerical stack:

- `digest.py --check` names the first value that differs. Where it is a `samples`, the machine read other bytes from
  the file: the file itself, or h5py and hdf5plugin, which unpack it. Where the samples are the same and a sum is
  not, numpy, scipy or the processor computes otherwise.
- The job with the newest numpy and scipy is what a machine that joins today installs. Where it alone is red, a
  release changed the numbers, and the answers made with it are not the answers made before it.
- numpy before 2 is refused outright: it gives other bits for the same recording, by a rule numpy 2 changed.

The names are known for one step. A change to the fetch, the step across the cadence or a search is a new step, and
gives new names on purpose: `python3 slice/run.py --step` prints the new name for `STEP` in the workflow, and
`python3 known/digest.py --write`, on a machine that agreed before the change, writes the new `digests.json`.

## Equal sums, and the order they are listed in

The slice step lists a scan's hits strongest first with numpy's default sort. That sort may put two exactly equal
sums either way round, and it does so differently on different chips. On 19 December 2026 the check on every push ran
on x86-64 machines for the first time: every one of the twelve million sums was the known one, and the one event of
the window `hip17147-a-186-473752.h5` came out at 1371.880180 MHz where arm64 machines place it at 1371.880183, one
channel away, because the curved search's sums come in equal pairs. So `digest.py` names what the step judged with
the lower channel first where two sums are equal, which is the same on every machine, and its `as_run` says where a
machine's own order gives the step another answer. The live step is left as it is. The new reading (`reading.py`)
orders its hits the lower channel first, so two machines of different chips give it the same bytes.
