# The fast search: a design for the new reading

This is the design of a fourth search for the new reading, for narrow lines drifting from about 0.57 to 4.6 Hz/s
either way in these L-band recordings, where the steady search stops at 3.7 channels a time sample (about 0.58 Hz/s).
It was written before the code, from a prototype and its measurements, which are kept in `harness/fast-prototype/`:
`fast.py` is the search there, `fast_judge.py` the judge across the scans, and the `*_test.py` scripts beside them
made the numbers below unless a line says otherwise. It has since been built as `reduce/fast.py`,
`reduce/fast_reduce.py` and `judge/fast_judge.py`. Where the built code differs from what was designed, this file
says so. The live step's six files are as they were. The three searches' events and counts are what they would be
without the fast search, but not the product's name: the reduction's name covers `reading.py`, which the fast search
changed, and a product's header carries that name.

## 1. The search, exactly

A scan is whitened by `search/steady.py`'s `whiten`, the same whitening the three searches share, so a reduction that
has made it already makes no other. The whitened scan, time samples by channels, is then summed into three levels.

    level 2   every two neighbouring channels added: z[:, 0::2] + z[:, 1::2]
    level 4   every two neighbouring channels of level 2 added the same way
    level 8   every two neighbouring channels of level 4 added the same way

Each sum is one float32 addition of two float32 numbers, so every level is the same tree of additions, bit for bit,
on every machine. A scan's channels are a multiple of 8: a slice's 1,048,576 and a window's 16,384 both are.

On each level the steady search's own sum is run, with its drifts in whole sixteenths of the level's channel a time
sample, from LOW = 29 to HIGH = 58 either way (1.8125 to 3.625 of the level's channels a time sample):

    grid      every whole j with 29 <= |j| <= 58, tried in the order of (width(j), j): narrower boxcars first, then
              the lower j, so that each boxcar is made once
    width(j)  (|j| + 8) // 16 + PAD, PAD = 1: the channels the track crosses in a time sample rounded half up, and one
    offset    the track's place at the middle of time sample t: (j (2t + 1) + 16) // 32, integer division, so a half
              is rounded up and no float decides it
    boxcar    scipy's uniform_filter1d(level, width, axis=1, mode="constant"), as the steady search makes its own
    sum       acc[lo:hi] += boxcar[t, lo + offset(t):hi + offset(t)] for t = 0 to 15, in float32, in that order, with
              lo and hi the steady search's own; then acc *= float32(sqrt(width) / sqrt(k T)), one number made with
              Python's correctly rounded sqrt and division, so the sum is in units of its noise; -inf outside lo, hi
    best      acc where acc > best, strictly, so of equal sums the first in the grid's order is kept, with its j

The three levels are then laid on the fine channels: a level's channel c holds fine channels c k to c k + k - 1, and
each fine channel takes the level's value where it is strictly higher than what it holds, levels taken 2, 4, 8, so of
equal sums the lower level is kept. What the search gives, at each fine channel:

    best      float32, the highest sum, in units of the noise
    drift16   int32, the drift in sixteenths of a FINE channel a time sample: j times k, a whole number, signed as the
              steady search's drift is (channels, not hertz)
    level     uint8, 2, 4 or 8

So a drift is never a float until it is said in Hz/s, and nothing that decides a value is exp, log, pow, an FFT, a
random draw or an unstable sort. Hits are `peaks(best, THRESHOLD, KEEP_APART, MOST)` with
`np.argsort(-best, kind="stable")`: of equal sums the lower channel first, which, since a level's k fine channels hold
one value, is the first fine channel of the level's channel. At most MOST = 4,000 hits are listed. As first built,
`reduce/fast.py` also took only the 20,000 strongest channels above 6.4 before keeping hits apart. That cut is taken
out: every channel above 6.4 is asked, and the hits past the 4,000 are counted in the fast product's header as
`beyond`, which the fast judge counts as hits and as `fast_unjudged`.

Coverage, in fine channels a time sample: level 2 from 3.625 to 7.25, level 4 from 7.25 to 14.5, level 8 from 14.5
to 29, each level's grid 1/16 of its channel apart, so a track drifts at most half a level's channel from the true
one over the sixteen samples. In Hz/s, 29 fine channels a time sample is 4.44 Hz/s with the checks' noise header
(2.794 Hz, 18.254 s) and 4.57 Hz/s with the L-band recordings' (2.836 Hz, 17.986 s); 3.625 is 0.555 and 0.571 Hz/s.
The steady search's grid ends at 3.65 (arange(-3.7, 3.7, 0.07)), so the two meet with no gap.

Constants, as `fast.py` has them:

    LEVELS = (2, 4, 8); LOW, HIGH = 29, 58; PAD = 1; THRESHOLD = 6.4; KEEP_APART = 200; MOST = 4000

## 2. What was measured

Every number here was printed by a script in `harness/fast-prototype/`, run with the arm64 Python 3.11, numpy 2.4.6,
scipy 1.17.1, unless a line says otherwise. Lines were planted with `reduce/inject.py`'s `add()` (an ideal line, its
strength the sum one channel would hold over the scan), at a sign that alternates, twenty a scan, each in a fresh
arrangement of `checks/noise.h5` by `checks/plant.py`'s `fresh()`.

Recovery, `recover_test.py` then `summary.py 6.4`: lines a cell found (a fast sum above 6.4 within 60 channels of the
line's place at the scan's start), of 20.

    strength        8   11   14   18   22   27   33   40   50   60   75   half recovery
    0.6 Hz/s        0    1    5   17   20   20   20   20   20   20   20   15.7
    1.0 Hz/s        0    0    2   10   18   20   20   20   20   20   20   18.0
    1.5 Hz/s        0    0    1    0    6   18   20   20   20   20   20   23.7
    2.0 Hz/s        0    0    0    0    2   11   20   20   20   20   20   26.4
    3.0 Hz/s        0    0    0    0    1    2    8   18   20   20   20   34.4
    4.0 Hz/s        0    0    0    0    1    0    6   11   19   20   20   38.6

The steady search at 0.2 Hz/s on the same footing (above its 6.6): strengths 4 to 12 gave 0, 0, 0, 0, 0, 2, 5 and 12
of 20, half recovery 11.4. The steady search itself at 1.0 Hz/s found 1 line in 220, at 0.6 Hz/s about as many as
the fast search (13 of 20 at 18, the fast search 17). A line smeared evenly over |d| channels sums at best to
strength / sqrt(|d|), so a threshold of 6.4 asks at least 12.7, 16.4, 20.0, 23.1, 28.3 and 32.7 at the six drifts:
the fast search's half recovery is 1.10 to 1.24 times that bound at the six drifts. This loss of a line's sum as it
smears is the product's, 2.8 Hz by 18 s, and no search of it escapes it: a line at 4 Hz/s needs 3.4 times the
strength of one at 0.2 Hz/s.

The drift it gives, of the lines found: off the planted drift by at most 4.2 sixteenths of the level's channel
(95 in 100 within 1.8), never the wrong sign. The place it gives, the first fine channel of its level's channel: within
-15 to +18 fine channels of the line's place at the scan's start.

False hits with nothing planted, `noise_test.py` and `noise_more.py`: in 45 arrangements of the noise, each 1,048,576
channels, the highest fast sum anywhere was 5.77, the median scan's highest 5.27, and no separate peak stood above
5.8; three stood above 5.6. So at 6.4 there were 0 false hits in 45 arrangements. An arrangement (`checks/plant.py`'s
`fresh()`) rolls only the middle seven tenths of each time sample and leaves the rest as it was, so the 45 hold about
32 scans' worth of fresh noise, not 45. Inferred and not measured: the tops fall off as a normal tail does, about a
factor e for each 0.18 above 5.27, which puts one false hit at 6.4 in about 500 scans of this noise. A fast
event asks the hit again above 6.4 in two later scans within a window, so in noise a false fast event is rarer still.
Real data is not this noise. Windows 80-617472 and 80-705536 of the real recordings, in no crowded band, gave 8 and 9
fast hits in 16,384 channels, which at that rate would be some 500 in a slice; the rules across the scans turned all
of them away (3 and 2 off_target_too, 5 and 7 not_again), as they did every fast hit of the real recordings below.

Seconds: 0.50 to 0.56 a scan of 1,048,576 channels for the fast search, against 0.90 to 0.94 for the steady search
on the same whitened scan (`noise_test.py`); 7.6 to 10.6 s for the six scans of a whole slice with the whitening
(`slice_test.py`, the machine shared).

End to end, `cadence_test.py 1.5`: six scans of the noise as `slice/kept_test.py` makes them (200,000 channels, 330 s
apart), thirty lines a drift in the three scans on the target and none off it, each carried by its own drift from
scan to scan, at 1.5 times its drift's half-recovery strength, judged by `fast_judge.py`. Kept as fast events: 30 of
30 at 1.0, 1.5, 2.0 and 4.0 Hz/s, and 29 of 30 at 3.0 Hz/s, the one lost seen off the target where only noise stood
(the off-target window there is 931 channels; in the noise the top of a 1,000-channel window passes 4.84 one time in
a hundred). With nothing planted: no fast hit and no fast event.

The eleven real windows, `real_test.py` (`real-windows.json`): no fast event in any. Fast hits in the first scan on
the target: 0 in three windows, 8, 8, 9 and 25 in four, and 47, 47, 62 and 63 in the four crowded windows of two bands
(slice 108's, a navigation satellite's, and slice 127's), every one of the crowded ones off_target_too. In the window
of the GOES weather satellite's lines (84) the 25 hits were 2 off_target_too and 23 not_again. Whole slices,
`slice_test.py` (`real-and-slices.json`): 186 has 22 fast hits, all off_target_too and no fast event; crowded 108 has
564, of which the first 400 (a cap the prototype took from the live judge's MOST) were all off_target_too. Slice 169
was measured the same way in a scratch run that was not kept.

The same machine, three Pythons: the fast search's three arrays at every channel of all six scans of the eleven
windows hash to sha256:3280b18491e5169fc3a63faed9934cd3746ed2e233e42eeab6581fda90f4cdac under arm64 Python 3.11 with
numpy 2.4.6 and scipy 1.17.1, under the same on x86-64 through Rosetta, and under arm64 Python 3.14 with numpy 2.5.5
and scipy 1.18.1. Rosetta is not a real x86-64 chip; the check on every push is where a real one runs it.

## 3. Its place in the new reading: a blob of its own

The product is at its limit where the band is full: 997,940 bytes for window hip17147-a-1-126976 and 996,521 for
slice 108, against LIMIT = 1,000,000, as measured in a scratch run of the build's gate that was not kept. Any table
added to it takes room from the three searches' windows in such a slice, so its `crowded` and `unjudged` counts would
move. So the fast search keeps a second product, the fast product, packed by `reduce/packed.py` and kept beside the
product under the name of its own bytes, at most FAST_LIMIT = 200,000 bytes. The three searches' tables, the judge
and what it says of them are then untouched, and the judge's equality with the live step for the three is what it
was. The product's name is not untouched: the reduction's name covers `reading.py`, which gained the fast fields, so
the product's header, and with it the product's name and `known/products.json`, moved when the fast search was built.

The files, as built:

    reduce/fast.py          the search of section 1 (the prototype's fast.py, its __main__ dropped)
    reduce/fast_reduce.py   fast_reduce(scans, heads, meta, product, z=None) -> (header, tables): the fast product,
                            where product is the name of the three searches' product of the same slice
    judge/fast_judge.py     fast_judge(header, tables, size=None) -> the fast answer, a pure function of the fast
                            product, where size is the packed fast product's length in bytes
    reduce/fast_test.py, reduce/fast_cadence_test.py, judge/fast_equal_test.py   section 7

`fast_reduce` takes the whitened scans where the reduction has made them (`searched` whitens once with steady's
`whiten`; it should hand `z` on, or `fast_reduce` whitens again, which costs about a second a scan). Its name is one
hash over eight files, as `reduce.named` makes one: reduce/packed.py, reduce/fast.py, reduce/fast_reduce.py,
reduce/inject.py, search/steady.py, reading.py, read/source.py and slice/fetch.py (`NAME_FILES` in
`reduce/fast_reduce.py`).

The fast product's header:

    what              "second-listen fast product 1"
    reduction         its name, as above
    product           the name of the three searches' product of the same slice, so the two are one reading
    meta, heads, channels, limit (FAST_LIMIT)
    search            {"levels": [2, 4, 8], "low": 29, "high": 58, "pad": 1, "threshold": 6.4, "keep_apart": 200,
                       "most": 4000}
    judged_with       {"faint": 4.8, "near": 24, "share": 0.25, "agree": 10}
    peaks             {"floor": 5.0, "apart": 8, "most": 1000, "held": [floor that holds, a scan], "capped": [...]}
    floor             4.8: the height above which a channel's fast sum is kept in a window a hit reads
    not_numbers       how many values of the whitened scans and planted windows are not finite numbers; the judge
                      refuses a fast product where it is not 0
    beyond            how many of the slice's hits are past `most` and have no row; the judge counts each unjudged
    without_windows   {"slice": {"never_events": n, "could_be_events": n}, "planted": {...}}, as the product's
    planted           {"lines": 24, "half": 8192, "guard": 6400, "near": 100, "by": "reduce/inject.py"}

Its tables, each little-endian with no padding:

    fast_peaks/<scan>   every separate peak of `best` above 5.0, by reduce.py's `separate` (PEAK_APART 8), at most
                        1,000 a scan, the strongest kept, the lower channel first among equals:
                        channel <u4, value <f4, drift16 <i2, level u1 (11 bytes). For the judges to come.
    fast_hits           peaks(best of the first scan on the target, 6.4, 200, most=4000), in that order:
                        group <u2, channel <u4, value <f4, drift16 <i2, level u1, kept u1, could u1 (15 bytes).
                        group 0 is the slice, g the g-th planted line, as in the product.
    fast_cover, fast_runs, fast_values, fast_drifts, fast_levels
                        the windows of section 4 that the judge reads, for the hits that keep them: the product's
                        COVER and RUN rows (11 bytes each), and for each channel of a run above the floor 4.8 its
                        value <f4, drift16 <i2 and level u1 (7 bytes)
    fast_planted        the 24 rows of inject.plan, as the product's `planted`
    fast_windows        each planted line's window core in each scan on the target, as the product's `windows`

Why rows above 4.8 are enough: the judge holds the top of a window off the target against FAINT = 4.8 and the top of
a window on it against STRONG = 6.4, and reads a drift only at a top above 6.4. A channel at or under 4.8 is read as
-inf; the top is then unchanged wherever the answer is yes, and np.argmax, which takes the first of equal values,
finds the same channel, since every channel holding the top value is above the floor and kept.

`could`: a fast hit cannot be an event where a scan off the target holds a fast sum above 4.8 in its window
(section 4). That word is final and the judge's first, so the reduction marks it over the whole scans and such a hit
keeps no window. Hits keep their windows in this order: could before never, the slice's before the planted lines',
the strongest first; where FAST_LIMIT is reached, as reduce.py does, the rest are without, and the judge counts a
could-be hit without windows `fast_unjudged`.

Bytes, from the row sizes above over the sums of real scans (`real_test.py`; estimated by row before the code was
written, with no planted lines' windows):

    quiet slice 186          7,161: 621 peak rows, 22 hits, none that could be an event
    crowded slice 108        72,000 with the hits cut at 400; with `most` 4,000 its 564 hits make about 74,500,
                             of which 66,000 are the six scans' 1,000 peak rows; none could be an event
    window 84 (GOES lines)   14,038 for 16,384 channels: 25 hits, 23 that could be events, 9,440 bytes of windows
    the crowded windows      20,538 to 41,546 for 16,384 channels, almost all peak rows, no hit that could be one

The packed fast products, as built, with the ladder's planted windows in them (`judge/fast_equal_test.py`, run on 20
December 2026): 19,586 bytes for window 84, 24,791 to 45,908 for the four crowded windows, and 5,139 to 11,132 for
the other six windows.

At most a could-be hit reads two windows on the target of up to 1,455 channels each (at 29 channels a time sample,
97 samples on); its windows off the target hold no run, since a sum above 4.8 there would have made it a never.
A band of more such hits than fit is what FAST_LIMIT's cut is for.

## 4. How a fast hit is judged across the scans

`fast_judge.py`'s `fast_fate`, which is the steady judge's `steady_fate` with the fast search's sums, place and
drift. For a hit at fine channel c of the first scan on the target, with level k = level[c], start = c - c % k and
d = drift16[c] / 16 fine channels a time sample:

    steps(i)  (tstart_i - tstart_first) x 86400 / tsamp_first, as the steady judge has it
    p(i)      int(round(start + (k - 1) / 2 + d x steps(i))): the middle of the hit's level channel, carried
    w(i)      int(24 + 0.25 x |d| x |steps(i)|): the steady judge's NEAR and its quarter of the drift
    window    max(0, p - w) to min(n, max(0, p + w + 1)); every product of floats in these lines is one Python
              operation at a time, as the steady judge's are
    off       off_target_too where any scan off the target holds a fast sum above FAINT = 4.8 in its window
    again     for each later scan on the target in order: the first channel j of the highest fast sum in its window;
              not_again unless that sum is above STRONG = 6.4 and |drift16[j] - drift16[c]| <= AGREE x k, AGREE = 10
              (the drift measured off by at most 4.2 sixteenths a level channel, so two scans' estimates within 8.4)
    event     otherwise, with its strength in the first scan and each later one

A fast hit drifts at least 3.625 channels a time sample, so none is still and the steady judge's still rule has no
part here. A window off the target 931 channels wide is seen by noise alone a little more often than the steady
judge's: at 4.8 the noise's 1,000-channel tops pass it one time in a hundred, the steady judge's SEEN rule, and the
cadence test lost 1 line in 150 that way. 5.0 would lose fewer to noise and see less of a faint line off the target;
it was not measured.

The fast judge reads only the fast product. It never reads a hit of the three, and the three's judge never reads a
fast hit: the three's events and counts are the live step's as they are today.

## 5. What the answer gains, beside the three and never among them

`reading.py`'s answer keeps every field it has, and gains these, each a string, a whole number or a list:

    fast_reduce, fast_judge   the names of the code that made the fast answer
    fast_product              the name of the fast product blob, kept at the tracker beside the product and source
    fast_events               how many fast events
    fast_frequencies_mhz, fast_drifts_hz_s
                              each fast event's frequency, the middle of its level's channel in the first scan on the
                              target, to a hertz, and its drift to a hundredth of a Hz/s, lowest frequency first
    fast_also                 for each fast event, the kinds of the three's events within 200 channels of it, joined
                              by commas, or "": a strong line drifting near 0.58 Hz/s is found by both (the slices'
                              ladder lines at 0.45 Hz/s and strength 40 came back as fast events too)
    fast_hits, fast_off_target, fast_not_again, fast_unjudged
                              the fast judge's counts
    fast_planted_found        for the ladder's 1.5 Hz/s lines, one a strength, weakest first, how many came back as
                              fast events (each 0 or 1)
    fast_planted_faint, fast_planted_off_target, fast_planted_not_again, fast_planted_unjudged
                              the ladder's 1.5 Hz/s lines that did not, by what became of them

`events` stays the three's alone. A slice's line `said` in the live answer's form is unchanged; a fast event is said
by its own fields and by its blob.

## 6. The ladder's 1.5 Hz/s lines, scored by it

`reduce/inject.py` plants one line at each of its six strengths (6, 8, 10, 14, 20, 40) at 1.5 Hz/s in every slice,
and today none comes back. The fast product plants all 24 of the same plan in windows of its own: each window as the
product's, lo cut down to a multiple of 8 and hi so that hi - lo is one (the three's windows are cut to 2, and are
left as they are), the line added with `inject.add`, the window whitened and fast-searched, and its core, GUARD in
from each edge, taken as the scan's own sums there. Its fast hits are those of the first scan's core within 100
channels of the line's place, judged with the windows on the target and the slice's own sums off it. Its fate: faint
where it has no fast hit, an event where any of its hits is one, else unjudged where any of its hits is, else the fate
of its first.

Measured on three whole slices by `slice_test.py`, in a scratch run whose output was not kept (`real-and-slices.json`
holds the slices' hits and not these fates), the 1.5 Hz/s lines from 6 to 40: slice 186 faint, faint, faint,
off_target_too (an interferer's sum of 29.9 stood within 100 channels), faint, event; slice 169 faint four times,
then not_again (its sum 7.5 in the first scan), event; slice 108 faint five times, then off_target_too, its sum 9.9
in the first scan seen off the target in a crowded band. In the noise half of such lines come back at 23.7, so of the
ladder's strengths only 40 is in the fast search's reach at 1.5 Hz/s, 20 sometimes (6 of 20 at 22 in the noise),
14 seldom (1 of 20) and 6, 8 and 10 never. The
ladder could add a strength between 20 and 40 at 1.5 Hz/s to say more; that is the owner's decision, and changes
`reduce/inject.py`, so the product's name.

## 7. The tests that hold it

Each a plain script that prints one line of JSON and exits non-zero on failure; none needs the archive or a tracker.
The design asked for these, and they were built as listed, but where a line says otherwise.

    reduce/fast_test.py         plants twenty lines a cell at 1.5 and 4.0 Hz/s, strengths 22, 27, 33, 40 and 50, in
                                the arrangements of the checks' noise the prototype used for the same cells, and holds
                                recovery at or above the table of section 2 less one line a cell; runs ten
                                arrangements with nothing planted and holds no peak above 6.4; and holds the grid:
                                offsets are integers from integers, every width as written, the levels 2, 4, 8 made
                                by pairwise addition alone
    reduce/fast_cadence_test.py the end-to-end cadence of section 2 at 1.5 times half recovery, held to 28 of each 30
                                and no event with nothing planted
    judge/fast_equal_test.py    `fast_judge(*unpack(pack(*fast_reduce(...))))` against `fast_judged` over the whole
                                sums, on the eleven windows, the cadences above and each whole slice named: the same
                                fast events and counts, and fast_unjudged 0
    known/                      the fast product's names for the self test's two windows, in a file of their own
                                (known/fast.json), so known/products.json is not rewritten; reading.py's self test
                                holds both, and the check on every push runs it on x86-64 and arm64 Linux, arm64 macOS
                                and x86-64 Windows
    a tripwire                  in reduce/fast_test.py: reduce.py's NAME_FILES name no file of the fast search and
                                reduce.py imports none. It does not hold the product of each window unchanged, and
                                that product's name did change, through reading.py (section 3)

## 8. What this does not settle

When this was written, `fast_reduce` and `fast_judge` over packed bytes were not yet written. They are now, and
`judge/fast_equal_test.py` holds them to the prototype's rules over the whole sums; section 3 gives the packed sizes.
FAINT 5.0 and PAD 2 were not measured. Lines were planted in noise at 8.4 GHz and in three real slices' windows, never
across a range of real L-band interference, so how much of a real band the fast search can see through is only what
the eleven windows and three slices show. Nothing was run under numpy 1, which the code refuses. The prototype's
x86-64 run was Rosetta; since then the check on every push runs `reading.py`'s self test, which holds a machine to
`known/fast.json`, on real x86-64 Linux and Windows machines as well as arm64 ones. The fast search's peaks of every
scan (`fast_peaks`) are kept for judges to come, as the three's are, and no judge reads them.
