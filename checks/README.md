# The checks a search is held to

Second Listen's searches are in `search/`: `steady.py`, `curved.py` and `blinking.py`, each finding one kind of
narrow radio line. A better search is a code piece of the problem of better searches: a patch to one of them, scored
on faint lines planted in this receiver's own noise and held to the search pinned now.

    ./checks/steady                          the check of the steady piece, from the seed anyone can read
    python3 checks/run_check.py steady 7     the same check from another seed, for practice

Either prints one line of JSON, with why where a search does not pass, and ends with 0 where it does. It takes about
two minutes on a laptop and five or six on a runner's machine.

## The recordings

| File | What it is |
| --- | --- |
| `quiet.npz` | eight stretches of 65,536 channels in all six scans of the cadence hip17147-a, 1402 to 1424 MHz, where none of the pinned searches found anything |
| `windows.npz` | the eleven windows of `real/`, cut from the same cadence where the interference is thickest and around the events the slice step found |

`MANIFEST.json` names both by the hash of their bytes, and the check runs on no others. `pack.py` makes them, the
first from eight slices as `slice/fetch.py` keeps them. Both are Breakthrough Listen's recordings, made by the Green
Bank Telescope: sixteen time samples of eighteen seconds, in channels of about 2.8 Hz.

`noise.h5`, `plant.py` and `score.py` are the first check's, of 12 December 2026, and the tests of the slice step and
of the reduction still use them. That noise is a recording of Voyager 1 at 8.4 GHz with the spacecraft taken out, by
`make_noise.py`: another receiver's noise, a third rougher than the noise a slice has.

## The three kinds

| Kind | The lines |
| --- | --- |
| steady | a line four hertz wide drifting at a steady rate, 0.05 to 0.5 Hz/s either way, on for the whole recording |
| curved | the same, its drift changing by 0.004 to 0.008 Hz/s each second, so its track is curved |
| blinking | a line at a steady drift that is on for three of the sixteen time samples |

The slice step calls the three searches itself, and so does the check: `search(whiten(x))` on each scan, with
`THRESHOLD` the height of a hit, `KEEP_APART` the channels between two, `WINDOW` the channels the whitening reads, and
for curved `POOL`, the channels to a pooled bin. A search keeps those names. It may use numpy and scipy and nothing
else outside Python's standard library.

## The bar

A candidate passes where all four hold. `run_check.py` keeps the numbers.

1. **It finds more.** 1,536 lines are planted, at strengths that straddle the edge where the pinned searches begin to
   miss (`quiet.py`). Each search's peaks are taken strongest first, and the lines found before its twentieth false
   alarm are its score. The candidate needs 77 more than the pinned search, a twentieth of all the lines.
2. **It stays quiet.** At its own `THRESHOLD`, which the slice step uses, it raises no more false alarms on those
   recordings than the pinned search or three, whichever is more.
3. **The slice step keeps what it kept.** 128 lines are planted across the quiet cadence, in the scans on the target
   and in none off it, and the slice step run with the candidate keeps as many as with the pinned search, less six,
   and reports no more events where nothing was planted.
4. **Interference does not pass.** Over the eleven windows of `windows.npz` the slice step with the candidate reports
   no more events than with the pinned search. Planted lines are not the sky, and a search that finds more of them by
   letting interference through is held back here.

The slice step the check runs is the copy in `pinned/cadence.py`. A tree whose own `slice/cadence.py` is not that copy
is refused, since a search patch changes its search alone, and the maintainers copy `slice/cadence.py` here whenever
they change it.

What the pinned searches do from the seeds anyone can read, on 21 December 2026:

| Kind | Found, of 1,536 | Kept by the slice step, of 128 |
| --- | --- | --- |
| steady | 783 | 94 |
| curved | 769 | 86 |
| blinking | 916 | 95 |

## What luck can do

The first check planted 36 lines and passed any search that found one more, so a search no better than the pinned one
could pass by trying often enough, and one that only lowered its threshold did pass. `measure/luck.py` asks the same
of this one: it moves one number of a pinned search a little, which improves next to nothing, and scores it as a
candidate over many seeds.

| Kind | Seeds | Change | Mean gain | Scatter from seed to seed |
| --- | --- | --- | --- | --- |
| steady | 12 | `WINDOW = 1601` | +6.9 | 7.5 |
| steady | 12 | `WINDOW = 2601` | +9.3 | 8.1 |
| steady | 12 | `STEP = 0.09` | -3.1 | 17.9 |
| steady | 12 | `STEP = 0.055` | +15.7 | 21.9 |
| steady | 12 | `THRESHOLD = 5.9` | +0.0 | 0.0 |
| curved | 8 | `WINDOW = 1601` | -8.8 | 12.2 |
| curved | 8 | `WINDOW = 2601` | -1.2 | 11.1 |
| curved | 8 | `STEP_ACCEL = 0.02` | +5.5 | 7.8 |
| curved | 8 | `STEP_DRIFT = 0.13` | -3.5 | 16.2 |
| blinking | 12 | `WINDOW = 1601` | +14.5 | 6.6 |
| blinking | 12 | `WINDOW = 2601` | -6.1 | 5.4 |
| blinking | 12 | `-4 * sd, 4` | -0.2 | 1.2 |

The largest gain of any change on any seed was 55 for steady, 16 for curved, 26 for blinking.

A lower `THRESHOLD` alone gains nothing at all, since the score does not look at it. The 77 lines needed are more
than any of these gained. They are not out of luck's reach for ever: a finer steady grid (`STEP = 0.055`) does find a
few more, and its gain would pass 77 on something like one seed in four hundred. The first seed is open to all, so a
patient maker can try many searches on it until one passes. The hidden test is what stops that: it asks for the same
margin again, once, from a seed nobody has seen.

## What room there is

The bar can be passed, and not many times. The maintainers wrote a better search of each kind to try the check with,
and over six seeds each they gained 203 to 253 lines (steady), 151 to 211 (curved) and 196 to 216 (blinking): a real
improvement passes on every seed. They are not in this repository.

`measure/ceiling.py` says how far a search could go. It sums each planted line along its own track and shape, which no
search is told, and counts the ones that stand above the height those searches reach their twentieth false alarm at:
1,004 of the 1,536 steady lines, 958 of the curved and 1,124 of the blinking. A search takes the best of many
sums near a line, so it can find a few more than that. The pinned searches find 783, 769 and 916.

## The fence

The noise a check plants its lines in is in this folder, and a program that read it could take it away and be left
with the lines. So a search runs in a process of its own (`child.py`) that may open no file, start no program and reach
no network, is given each stretch of noise once, and is never told where a line is. A runner also takes everything
under `checks/` from the clean repository, so a patch cannot change the bar it is held to. The fence stops what a
search would do by the plain ways, and code written to get past it may, so the owner reads a patch before its search is
pinned.

`run_check_test.py` holds all of this on every push.

## Where it runs

A runner's machine has Python and two CPUs, no numpy and no network. `packages/` carries numpy and scipy as the Python
Package Index serves them, and `stack.py` unpacks them where a machine has neither. Any other machine uses its own. The
same seed gave the same score, line for line, on a Mac and on a runner's machine.

The owner keeps a hidden test for each kind, the same check from a seed nobody has seen (`tools/hidden.py`), run on a
patch once it makes the square. A search that passes both is pinned (`tools/pin.py`): it replaces the one in `search/`
and the copy here, and the next search is held to it.
