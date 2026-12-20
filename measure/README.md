# How faint a line the slice step finds, as measured on 19 December 2026

Lines are planted in a slice's own scans by `reduce/inject.py`: 24 a slice, six strengths (6, 8, 10, 14, 20, 40) by
four drifts (0.05, 0.2, 0.45 and 1.5 Hz/s). A strength is a line in one channel summed over a scan, in units of the
noise there. Every count below carries its exact 95% interval (`measure/exact.py`). Three kinds of data are kept
apart and never added: the checks' noise, the eleven windows of real recordings in `checks/real`, and each real slice
by itself.

## What the live step recovers

`python3 measure/completeness.py --summary` prints the tables; `measure/completeness.json` keeps every line's fate.
The checks' noise had ten rounds of planted lines, each window sixteen, slice 186 three.

| Data | Drifts | Strength 10 | Strength 14 | Strength 20 | Strength 40 |
| --- | --- | --- | --- | --- | --- |
| Checks' noise | up to 0.2 Hz/s | 5/20 (0.09-0.49) | 20/20 (0.83-1.00) | 20/20 (0.83-1.00) | 20/20 (0.83-1.00) |
| Checks' noise | 0.45 Hz/s | 0/10 (0.00-0.31) | 0/10 (0.00-0.31) | 10/10 (0.69-1.00) | 10/10 (0.69-1.00) |
| Real slice 186, 3 rounds | up to 0.2 Hz/s | 0/6 (0.00-0.46) | 6/6 (0.54-1.00) | 6/6 (0.54-1.00) | 6/6 (0.54-1.00) |
| Real slice 186 | 0.45 Hz/s | 0/3 (0.00-0.71) | 0/3 (0.00-0.71) | 3/3 (0.29-1.00) | 3/3 (0.29-1.00) |
| Eleven real windows | up to 0.2 Hz/s | 0/43 (0.00-0.08) | 7/43 (0.07-0.31) | 10/43 (0.12-0.39) | 12/44 (0.15-0.43) |

At 1.5 Hz/s nothing is recovered at any strength in any data: the steady search stops at about 0.58 Hz/s. Strengths
6 and 8 are never recovered. In the eight windows densest with interference, 1 line of 384 is recovered, strength 40
among them: there a slice's "nothing found" says nothing of the sky.

The checks' noise is an 8.4 GHz recording of Voyager 1 with the spacecraft taken out, not this receiver's band. A
strength is good to about 1% in quiet data and to about 12% in the interference windows, where the noise beside a
line is not flat.

## What a strength stands for

`python3 measure/limits.py` gives watts only where a real slice shows more than half the lines of a strength
recovered: strength 14, drifts up to 0.2 Hz/s, in slice 186 alone, is a transmitter of 8.0e11 W radiating equally
every way at HIP 17147 (26.09 pc, Gaia's parallax), with the telescope's sensitivity taken as a nominal 10 Jy. That
is a floor for an ideal line: a real one needs 1.1 to 1.25 times as much for the channel's response alone, and more
for a line wider than a channel, one that scintillates, or a pointing a little off. The formula, with Price et al.
2020's own values, gives 0.972 of the 2.1e12 W they publish for strength 10 at 50 pc, and 1.007 with a 3 Hz channel
(the review recalls the paper taking 3 Hz; it was not opened again).

## In the new reading

Each reading of the new kind (`reading.py`) judges its own 24 planted lines through the whole judge, and keeps how
many came back. On the three real slices read tonight, `python3 judge/equal_test.py --slice ...`:

| Slice | Hits | Events | Planted lines found | Crowded |
| --- | --- | --- | --- | --- |
| 186 | 13 | 1 | 8 of 24 | 0 |
| 168 | 20 | 0 | 9 of 24 | 0 |
| 108 | 530 | 0 | 2 of 24 | 130 hits, every one marked as never an event |

## Summing a line across the three scans

`judge/across.py` sums a line's track over the three scans on the target from the product's peaks alone, and
`measure/across.py` scores it on the same planted lines. Its first run, on two quiet slices with six lines a strength,
put half recovery at strength 8.0 against 12.7 for the live rule. The interval of that ratio is about 0.8 to 2.6, the
rule was chosen after its background was seen, and at that height it passes candidates the live rule does not. Over
the three slices together, with slice 108 at the depth its product keeps, no height gives a usable background. The
gain is not resolved. What would resolve it is in `measure/across.py`: a rule and a height fixed beforehand, on
slices other than the ones scored, and at least 30 lines a strength.

## What may be said

The live step recovers every planted line of strength 14 drifting up to 0.2 Hz/s in one quiet real slice (6 of 6,
at least 54% at 95%), and none of strength 10 (0 of 6). In clean noise its edge lies between strength 10 and 14 up to
0.2 Hz/s, and between 14 and 20 at 0.45 Hz/s. Nothing drifting faster than about 0.58 Hz/s is searched. In bands full
of interference it recovers almost nothing, and a reading there is no limit. For HIP 17147, strength 14 stands for
about 8e11 W under a nominal 10 Jy, as a floor for an ideal line.

## What must not be said

- That Second Listen finds signals down to a signal-to-noise of 10, or matches the published search's 2.1e12 W.
- That a transmitter of a given power at HIP 17147 would have been found: the watts are a floor for an ideal, steady,
  on-axis line under an uncalibrated sensitivity, in one slice.
- That the search covers the drift rates the published searches cover.
- That summing across the scans finds lines 1.58 times fainter, or any number of times fainter.
- That the step recovers all lines of strength 14 in real data: it is 6 of 6 in one quiet slice, and 12 of 44 at
  strength 40 in the interference windows.
