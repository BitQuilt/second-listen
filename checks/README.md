# The checks a search is held to

Second Listen's searches are in `search/`: `steady.py`, `curved.py` and `blinking.py`, each finding one kind of
narrow radio line. A better search is a code piece of the problem of better searches: a patch to one of them, run on
signals planted in real noise and held to the search pinned now.

## The recording

The noise comes from a recording Breakthrough Listen publishes, a five-minute Green Bank Telescope observation of
the Voyager 1 spacecraft: 16 time samples by 1,048,576 frequency channels of about 2.79 Hz. `MANIFEST.json` here names
it by the hash of its bytes, and names `noise.h5`, the same noise with nothing the telescope really received left in
it. `python3 checks/make_noise.py <the recording>` makes the noise again from Berkeley's bytes and compares the hashes.
The check runs on no other bytes.

`noise.h5` is in Breakthrough Listen's HDF5 format: the dataset `data` is 16 by 1 by 1,048,576 32-bit floats,
compressed with bitshuffle and LZ4 (in Python, `h5py` with `hdf5plugin` reads it). The header is the attributes of
`data`: `fch1` is the frequency of channel 0 in MHz, `foff` the step from one channel to the next in MHz (negative),
`tsamp` the seconds from one time sample to the next.

## The three kinds

| Kind | The signals |
| --- | --- |
| steady | a narrow line that drifts at a steady rate, up to 0.5 Hz/s either way, on for the whole recording |
| curved | a narrow line whose drift rate changes steadily, so its track is curved |
| blinking | a narrow line at a steady drift that is on for three of the sixteen time samples |

A search runs as

    python3 search/<kind>.py <recording.h5> <hits.csv>

It may use numpy, scipy, h5py and hdf5plugin, and nothing else outside Python's standard library. It has no network
and 150 seconds for one recording. `hits.csv` has a header line, `frequency_mhz,drift_hz_s`, and then a line for each
signal found: its frequency at the recording's first moment and its drift. `score.py` says exactly when a hit is on a
signal's track: within 10 Hz of it.

The slice step calls the three searches itself: `search(whiten(x))` on each scan, with `THRESHOLD` the height of a
hit, `KEEP_APART` the channels between two, `WINDOW` the channels the whitening reads, and for curved `POOL`, the
channels to a pooled bin. A search keeps those names, and the check holds it to them by running the slice step.

## The bar

`./checks/<kind>` plants eighteen faint signals of the kind from its seed and eighteen more from the next, makes a
recording with nothing in it, and runs `search/<kind>.py` and the pinned copy in `pinned/<kind>.py` on all three. It
passes where `search/<kind>.py` finds more of the thirty-six than the pinned copy, with no more false hits than it or
one, whichever is more, and at most one hit on the empty recording. The strengths straddle the edge where the pinned
searches begin to miss (`plant.py`). Measured on 12 December 2026, the pinned searches found 23 of the 36 steady
signals, 15 of the 36 curved and 22 of the 36 blinking. The same day a curved search that found 27, written by an AI
from one line and passed by two runners and the hidden test, was pinned in its place, so the next is held to 27.

Planted signals are not the sky, so the check also runs the slice step itself over eleven windows of real
recordings in `real/`, each 16,384 channels by all six scans, cut by `tools/windows.py` from the first cadence Second
Listen read whole, hip17147-a, and named by hash in `real/MANIFEST.json`. Eight are where the interference is
thickest: the two windows with the most hits in each of four slices among transmitters, near 1922 MHz where
cordless phones send, 1686 MHz where the weather satellites do, 1604 MHz where GLONASS does and 1546 MHz where
Inmarsat does. Three are centred on the three events the slice step found in that cadence, where something came
closest to passing for a signal; over a window alone the pinned searches find one of them again. Two of the three
were lines of a weather satellite's downlink, which keep their frequency from scan to scan, and the slice step has
since counted such a line still, so over the whole of their slices it now finds neither. The slice step is
run once with the candidate in its kind's place and once with the pinned searches, and the candidate passes only
where its slice step reports no more events there: a search that finds more planted signals by letting interference
through as events is held back. The slice step the check runs is the copy in `pinned/cadence.py`; a tree whose own
`slice/cadence.py` is not that copy is refused, since a search patch changes its search alone, and the maintainers
copy `slice/cadence.py` here whenever they change it.

Measured on 12 December 2026, over the eleven windows the pinned searches report one event. A steady search with
its threshold at 6.1 in place of 6.6 found 28 of the 36 steady signals and reported one event there, and passes.
The same search keeping hits 20 channels apart in place of 200 found 28 as well, which the planted signals alone
would pass, and reported two events, so it is held back. A lower threshold alone, tried for each of the three
searches, reported no more events in any trial, since the slice step looks for the same thing in the scans off the
target at a set height under the search's own threshold: a search that lowers its threshold looks harder off the
target too.

To practise on other signals, plant some from any seed and score a search's hits:

    python3 checks/plant.py steady 7 practice.h5 practice-truth.csv
    python3 search/steady.py practice.h5 hits.csv
    python3 checks/score.py practice-truth.csv hits.csv

Everything under `checks/` comes from the clean repository when a runner runs a check, so a patch cannot change the
bar it is held to. The owner keeps a hidden test for each kind, the same check from a seed nobody has seen, run on a
patch once it makes the square. A search that passes both is pinned (`tools/pin.py`): it replaces the one in
`search/` and the copy here, and the next search is held to it.
