# How faint a line the slice step finds, as measured on 19 and 20 December 2026

Lines are planted in a slice's own scans by `reduce/inject.py`: 24 a slice, six strengths (6, 8, 10, 14, 20, 40) by
four drifts (0.05, 0.2, 0.45 and 1.5 Hz/s). A strength is a line in one channel summed over a scan, in units of the
noise there. Every count below carries its exact 95% interval (`measure/exact.py`). Three kinds of data are kept
apart and never added: the checks' noise, the eleven windows of real recordings in `checks/real`, and the real
slices, each by itself, or slices of one kind taken together where it says so.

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

At 1.5 Hz/s nothing is recovered at any strength in any data: the steady search stops at about 0.58 Hz/s. The new
reading's fast search reaches 1.5 Hz/s, and "What may be said" below gives how strong a line it needs there.
Strengths 6 and 8 are never recovered. In the eight windows densest with interference, 1 line of 384 is recovered,
strength 40 among them: there a slice's "nothing found" says nothing of the sky.

The checks' noise is an 8.4 GHz recording of Voyager 1 with the spacecraft taken out, not this receiver's band. A
strength is good to about 1% in quiet data and to about 12% in the interference windows, where the noise beside a
line is not flat.

## What a strength stands for

`python3 measure/limits.py` gives watts only where, in a real slice, the low end of the exact 95% interval of the
share recovered is above one half. Strength 14, drifts up to 0.2 Hz/s, is shown so in 8 of the 10 quiet slices
measured (168 to 176 and 186); 171 and 174, at 5 of 6, get no watts for it. It stands for a transmitter of 8.0e11
W radiating equally every way at HIP 17147 (26.09 pc, Gaia's parallax), with the telescope's sensitivity taken as a
nominal 10 Jy. That is a floor for an ideal line: a real one needs 1.1 to 1.25 times as much for the channel's
response alone, and more for a line wider than a channel, one that scintillates, or a pointing a little off. The
formula, with Price et al. 2020's own values, gives 0.972 of the 2.1e12 W they publish for strength 10 at 50 pc, and
1.007 with a 3 Hz channel (the review recalls the paper taking 3 Hz; it was not opened again).

## In the new reading

Each reading of the new kind (`reading.py`) judges its own 24 planted lines through the whole judge, and keeps how
many came back. On the three real slices read on 19 December 2026, with the reduction merged that night
(`python3 judge/equal_test.py --slice ...`; the run's output was not kept):

| Slice | Hits | Events | Planted lines found | Crowded |
| --- | --- | --- | --- | --- |
| 186 | 13 | 1 | 8 of 24 | 0 |
| 168 | 20 | 0 | 9 of 24 | 0 |
| 108 | 530 | 0 | 2 of 24 | 130 places, every one marked as never an event |

Since then the product keeps each search's sums exactly as the search makes them, the blinking search's at 64 bits,
and slice 108's product holds fewer windows. A run of `judge/equal_test.py` on 20 December 2026, whose output was not
kept, found 235 places crowded, every one marked as never an event, none unjudged, and its events still the live
step's.

## Summing a line across the three scans

`judge/across.py` sums a line's track over the three scans on the target from the product's peaks alone, and
`measure/across.py` scores it on the same planted lines. Its first run, on two quiet slices (168 and 186) with six
lines a strength, at the height 8.0 put half recovery at strength 7.3 against 12.7 for the live rule, a ratio of 1.73
with an interval of about 0.9 to 2.6 (`measure/across.json`, `uncut.whole`). The rule was chosen after its background
was seen, and at that height it passes candidates the live rule does not. Over the three slices together, with
slice 108 at the depth its product keeps, no height gives a usable background. The gain is not resolved. What would
resolve it is in `measure/across.py`: a rule and a height fixed beforehand, on slices other than the ones scored, and
at least 30 lines a strength.

## The rule tested on slices it was not chosen on

`measure/across-rule.json` fixes the rule before it is scored: judge/across.py's `candidates` with a peak in all
three scans on the target, at J = 8.5, the height the swapped labels left empty in slices 186 and 168. It names the
slices it is scored on, eight quiet slices of 1400 to 1424 MHz (169 to 176), the lines (the ladder's drifts up to
0.45 Hz/s, three a strength a slice, judged from the product alone), how the gain and the background are measured,
and what counts as a gain: the low end of the ratio's 95% interval above 1, and at most one candidate with the
labels swapped over the eight slices. It was committed and pushed as 736f902 on branch round-2, at 04:25 UTC on 20
December 2026, before any of the eight slices was judged by it.

`python3 measure/across.py --rule measure/across-rule.json <folder>` scores it from the products alone, made by
`python3 reduce/reduce.py <slice.npz> <folder>/product-<n>.bin`, and wrote `measure/across-169-176.json` on 20
December 2026, with the rule file's hash and each product's name. The reduction has changed since: its name covers
`reading.py`, which the fast search changed, so making these products again today gives other names. The tables the
cross-scan judge reads come from code that has not changed since, so the judged counts would be the same; this was
not run again. With 24 lines a strength:

| Strength | 6 | 8 | 10 | 14 | 20 | 40 |
| --- | --- | --- | --- | --- | --- | --- |
| Found by the rule | 1/24 | 13/24 | 18/24 | 24/24 | 24/24 | 24/24 |
| Found by the live rule | 0/24 | 0/24 | 6/24 | 16/24 | 24/24 | 23/24 |

Half recovery falls at strength 7.8 for the rule and 12.4 for the live rule, a ratio of 1.58 with a 95% interval of
1.20 to 1.98. Taken line by line, the rule finds every line the live rule finds, and 35 more. But with the scans on
and off the target swapped it gives 6 candidates over the eight slices, where the criterion allows one, and 5 under
the real labels, where the live rule reports no event. By the criterion fixed beforehand, no gain is shown. The rule
sees fainter lines, and at this height it also passes what is not there: the next rule needs a stronger veto or a
higher height, fixed beforehand and tested on slices it was not chosen on.

## The rule with busy places left out, tested on eight more slices

The first rule's false candidates stand in crowds. At 1401.856, 1404.786, 1419.434 and 1422.364 MHz every scan holds
ten to thirty separate peaks within 1,000 channels, on the star and off it, where a quiet place holds about two: what
something of ours a few hundred hertz wide gives. The veto along one track misses them. So `judge/across.py` can leave
out a busy place, one whose three scans off the target hold more peaks there than their tables' mean by three times
its square root (`not_busy`).

`measure/across-rule-2.json` fixes that rule, at the first one's height and with the first one's criterion. It was
committed and pushed as 0fe52d2 on branch quiet-place at 13:07 UTC on 22 December 2026, before any of the eight slices
it names, 160 to 167, 1427 to 1450 MHz, was read for it. The slices were read after, their products made by
`reading.py`, and `python3 measure/across.py --rule measure/across-rule-2.json <folder>` wrote
`measure/across-160-167.json`. With 24 lines a strength:

| Strength | 6 | 8 | 10 | 14 | 20 | 40 |
| --- | --- | --- | --- | --- | --- | --- |
| Found by the rule | 0/24 | 7/24 | 16/24 | 22/24 | 24/24 | 24/24 |
| Found by the live rule | 0/24 | 0/24 | 2/24 | 13/24 | 24/24 | 24/24 |

Half recovery falls at strength 9.1 for the rule and 13.6 for the live rule, a ratio of 1.50 with a 95% interval of
1.21 to 1.88. With the scans on and off the target swapped it gives 3 candidates, where the criterion allows one. **By
the criterion fixed beforehand, no gain is shown**, the second time.

What the veto did carry to slices it was not chosen on, from the same products judged with `not_busy` false, which the
rule file did not ask for: 3 swapped candidates where there were 10, 1 under the real labels where there were 6, and 20
over the 160 slides where there were 64, for one planted line of the 94 lost.

The three left are not crowds. Each is one line in the scans off the star, faint or absent in the others: 1446.591 MHz,
which stands at 10.9 in one scan, and 1433.486 and 1441.486 MHz, 8.000 MHz apart and drifting alike, which may be one
transmitter. A transmitter that is on for three scans of six is what the order of the scans is there to catch, and by
chance it will now and then fall on the star. The one candidate under the real labels, 1442.528 MHz at 8.67, is in
slice 162, which holds 301 hits and gave 18 of the 20 candidates of the slides, so chance gives such a one there about
once a run. It is not called a find.

So a fainter rule finds fainter lines and brings candidates with it, about one to every three slices with the labels
swapped, and no veto over the peaks tried so far takes them to nothing. What is left to try is not a third veto chosen
on these slices. It is to take such candidates as what they are, places that want a closer look, and to measure how many
of them a closer look settles.

## What the live step recovered in the nine quiet slices

`python3 measure/completeness.py --summary` gives each of the nine quiet slices of 1400 to 1427 MHz, 168 to 176, three
rounds of the ladder each, and `measure/completeness.json` keeps every line. They are slices of one kind, all in the
band kept quiet for the hydrogen line, and are taken together here:

| Drift | Strength 8 | Strength 10 | Strength 14 | Strength 20 | Strength 40 |
| --- | --- | --- | --- | --- | --- |
| up to 0.2 Hz/s | 0/54 (0.00-0.07) | 9/54 (0.08-0.29) | 52/54 (0.87-1.00) | 53/54 (0.90-1.00) | 52/54 (0.87-1.00) |
| 0.45 Hz/s | 0/27 (0.00-0.13) | 0/27 (0.00-0.13) | 0/27 (0.00-0.13) | 26/27 (0.81-1.00) | 26/27 (0.81-1.00) |
| 1.5 Hz/s | 0/27 (0.00-0.13) | 0/27 (0.00-0.13) | 0/27 (0.00-0.13) | 0/27 (0.00-0.13) | 0/27 (0.00-0.13) |

Strength 6 was never recovered. Slice by slice, strength 14 up to 0.2 Hz/s ran from 5 of 6 to 6 of 6, and strength
10 from 0 of 6 to 2 of 6. A quiet band is the best case: the interference windows above show how far it falls.

## Across the whole band

The quiet band is the best case, and most slices are not in it. On 22 December 2026 the new reading was made of
forty-eight of the 303 slices, in three sets: number 12 and every 25th after it; then the twelve midway between those;
then the twenty-four between all of these, numbers 6 and 18 and every 25th after each. The second and third sets were
added to narrow the intervals, whatever the ones before them said, and the third's rule was pushed to the repository
before any of its slices was read. They run from 1925 down to 1054 MHz. Slices 162 and 175 had been read before for
another test. `python3 measure/band.py <folder>` judges their products and writes `measure/band.json`, with every
line's fate:

| Search, drift | Strength 10 | Strength 14 | Strength 20 | Strength 40 |
| --- | --- | --- | --- | --- |
| Live, up to 0.2 Hz/s | 20/96 (0.13-0.30) | 80/96 (0.74-0.90) | 85/96 (0.80-0.94) | 86/96 (0.82-0.95) |
| Live, 0.45 Hz/s | 0/48 (0.00-0.07) | 4/48 (0.02-0.20) | 39/48 (0.67-0.91) | 41/48 (0.72-0.94) |
| Fast, 1.5 Hz/s | 0/48 (0.00-0.07) | 0/48 (0.00-0.07) | 1/48 (0.00-0.11) | 40/48 (0.70-0.93) |

Strengths 6 and 8 were never recovered. A slice is called deaf here where neither of its two lines of strength 40 up
to 0.2 Hz/s came back. Four of the forty-eight were. Slice 125, near 1553 MHz, gave back 4 of its 24 lines and neither
of those two. Slices 243, 250 and 256, neighbours in this sample, near 1202, 1182 and 1164 MHz, gave back none. So
about 1 slice in 12 of the band is deaf, with an interval of 2 to 20 in 100. Each of the four holds some 450 hits,
nearly all in crowded places, and each lies in or beside a band satellites send in: mobile satellites' downlink for
the first, and satellite navigation for the other three (`look/bands.json`), which also lie among the aircraft
beacons. That is where they lie and not a proof of what fills them. Slice 118, near 1574 MHz, is not deaf by the rule
and nearly is: it gave back 2 of its 24. A reading says which kind of slice it is, since it counts its own planted
lines. No event was found in any of the forty-eight.

The three neighbours lie in one stretch, so every slice from 238 to 261 was then read, 1217 down to 1149 MHz, to see
where it begins and ends (`python3 measure/band.py <folder> --slices=238-261 --out=measure/stretch.json`). Thirteen of
the twenty-four are deaf: 241, 243, 244, 245, 247 and every slice from 250 to 257, so from about 1210 to 1159 MHz, with
242, 246, 248 and 249 hearing between them. The three slices above the stretch and the four below it hear.
Satellite navigation sends from 1164 to 1214 MHz (`look/bands.json`): eleven of the thirteen lie inside that, 256
across its lower edge, and 257 just below it. These slices were chosen after the sample had shown the stretch, so they
say where it runs and add nothing to the share of the band above. No event was found in them.

## The whole band, slice by slice

By 26 December 2026 the maintainers' machine had made the new reading of all 303 slices, so the band is counted and not
sampled. The readings are not on the public record. `python3 measure/whole.py <folder>` judges their products and writes
`measure/whole.json`, with what became of every line in every slice. A slice holds one line of each strength at each
drift, so each number here is out of 303:

| Search, drift | 6 | 8 | 10 | 14 | 20 | 40 |
| --- | --- | --- | --- | --- | --- | --- |
| Live, 0.05 Hz/s | 0 | 0 | 82 | 265 | 269 | 269 |
| Live, 0.2 Hz/s | 0 | 0 | 5 | 223 | 266 | 267 |
| Live, 0.45 Hz/s | 0 | 0 | 0 | 24 | 257 | 266 |
| Fast, 1.5 Hz/s | 0 | 0 | 0 | 0 | 3 | 251 |

These are counts of one ladder, planted once, in one recording of one star, and have no interval. They bear the sample
of forty-eight out: every interval of its table holds the whole band's share. Up to 0.2 Hz/s 488 of 606 lines of
strength 14 came back, 81 in 100, where the sample gave 74 to 90.

Twenty-three slices are deaf, 1 in 13, where the sample gave 1 in 12:

| Slices | MHz | Who transmits there |
| --- | --- | --- |
| 1 | 1923 to 1920 | cordless phones |
| 80 | 1688 to 1685 | weather satellites |
| 108, 109 | 1605 to 1599 | GPS and GLONASS |
| 117 | 1578 to 1575 | GPS |
| 125, 127, 134 | 1555 to 1552, 1549 to 1546, 1528 to 1525 | mobile satellites |
| 208, 209 | 1308 to 1302 | air route radars |
| 241, 243 to 245, 247, 250 to 257 | 1210 to 1159 | satellite navigation, among aircraft beacons |

Each lies in a band our own transmitters use (`look/bands.json`). That is where they lie and not a proof of what fills
them. The page `/heard` of the site draws all of this from the same file.

The readings hold 32,719 hits of the live searches, and two events: the live step's in slice 186 and the fast search's
in slice 103. Neither is a star's. The first is a line of an electronic clock, and the second three bursts in the
satellite phones' band, as the two closer looks say (`README.md`). `measure/whole_test.py` holds this table to the file,
and the file to the two samples before it.

## Beside Breakthrough Listen's own program

turboSETI is the program Breakthrough Listen's published searches of these recordings used. On 22 December 2026 it and
the new reading were given the same planted lines in the same bytes: thirty lines, six strengths by five drifts, in
each of twelve whole receiver channels spread evenly over the band. The rule was pushed to the repository before either
program was run on them (3c37faa). turboSETI 2.3.2 ran as released, with drifts to 4 Hz/s and a threshold of 10, the
settings of Price and others 2020. `measure/versus.py` says the rest, and `measure/versus.json` has every line:

| Of 360 lines | Found | Events with nothing planted |
| --- | --- | --- |
| The new reading | 196 | 0 |
| turboSETI at 10, as published searches ran it | 35 | 0 |
| turboSETI at 5 | 62 | 0 |
| turboSETI at 10, the channel's response divided out first | 150 | 0 |

The last row was added after the first count, to find the cause of so wide a gap. A receiver channel's response falls
to half at both its edges, and turboSETI takes its noise from the spread of the whole channel, so that slope counts as
noise: about four times what stands beside a line here. Breakthrough Listen's own papers describe this (Choza and others
2024, arXiv 2312.03943). Divide the response out first and most of the gap goes. What is left, by drift, twelve lines
to a cell, strengths 14, 20, 40, 80 and 160:

| Drift | The new reading | turboSETI at 10, response divided out |
| --- | --- | --- |
| 0.1 Hz/s | 10, 10, 12, 11, 12 | 12, 10, 12, 11, 12 |
| 0.4 Hz/s | 3, 10, 11, 12, 12 | 0, 3, 11, 11, 12 |
| 1 Hz/s | 0, 1, 9, 11, 12 | 0, 0, 2, 11, 12 |
| 2 Hz/s | 0, 0, 10, 12, 11 | 0, 0, 0, 9, 9 |
| 3.5 Hz/s | 0, 0, 4, 11, 12 | 0, 0, 0, 0, 12 |

At the slowest drift turboSETI is then as good or a little better: it found 7 lines the new reading did not, 4 of them
there, and the only line of strength 10 that either found. The faster a line drifts, the more it is smeared across
channels, and there the new reading keeps more: it found 53 that turboSETI did not. The new reading also gave two events
that lie by no line: both belong to one planted line, half a kilohertz and a kilohertz and a half from where it began.

## What may be said

In nine quiet real slices of 1400 to 1427 MHz the live step recovers 52 of 54 planted lines of strength 14 drifting up
to 0.2 Hz/s (87 to 100% at 95%), 9 of 54 of strength 10, and none of strength 8; at 0.45 Hz/s it needs strength 20 (26
of 27). Nothing drifting faster than about 0.58 Hz/s is searched by the live step. The new reading's fast search reaches
about 4.6 Hz/s, but needs a strong line: at 1.5 Hz/s, in noise, half of such lines come back in one scan at strength
23.7, and the cadence test kept 30 of 30 at 35.5, 1.5 times that (`reduce/FAST-DESIGN.md`,
`harness/fast-prototype/cadence-1.5.json`). Over the whole of that recording, 303 slices, 488 of 606 lines of strength
14 up to 0.2 Hz/s come back, and 251 of 303 of strength 40 at 1.5 Hz/s from the fast search. Twenty-three of the 303 are
deaf. Of 360 lines planted across the band, the new reading found 196 and turboSETI, as the published searches ran it,
35, or 150 once the channel's response is divided out first. In the windows where
interference is thickest the live step recovers almost nothing, and a reading there is no limit. For HIP 17147, strength
14 stands for about 8e11 W under a nominal 10 Jy, as a floor for an ideal line.

## What must not be said

- That Second Listen finds signals down to a signal-to-noise of 10, or matches the published search's 2.1e12 W.
- That a transmitter of a given power at HIP 17147 would have been found: the watts are a floor for an ideal, steady,
  on-axis line under an uncalibrated sensitivity, in one slice.
- That the search covers the drift rates the published searches cover.
- That it finds five times what Breakthrough Listen's program does, without saying that one step before that program
  closes most of the gap, and that at slow drifts it is then as good or better. Nor that the published searches missed
  anything: the lines were planted by us, in one half hour's recording, and turboSETI's successors were not run.
- That the fast search finds lines as faint as the steady search does, or that it sets a limit in real data: at
  1.5 Hz/s half of such lines come back in noise at strength 23.7, the cadence test was run only at 35.5, 1.5 times
  that, and across the real band only strengths 20 and 40 bracket it: 3 of 303 and 251 of 303.
- That summing across the scans finds fainter lines: two rules fixed beforehand each found more planted lines, and
  also 6 and 3 candidates with the labels swapped where one was allowed, so by their own criterion no gain is shown.
- That the step recovers all lines of strength 14 in real data: it is 52 of 54 in nine quiet slices, and 12 of 44 at
  strength 40 in the interference windows.
