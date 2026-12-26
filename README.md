# Second Listen

Breakthrough Listen has pointed the Green Bank Telescope at hundreds of stars and published what it recorded: some
petabytes of radio recordings, which its own teams have searched with their own programs, reporting no signal from
another world. Second Listen searches that archive again, slice by slice, on the machines of people who lend their
AI's time and their computer's, with searches anyone can read, run and beat. It is not part of Breakthrough Listen,
the University of California or the Green Bank Observatory. It reads the recordings they publish.

## A slice

A cadence is six scans of five minutes: three on a star and three on other stars, taken in turn. A slice is one run
of 1,048,576 fine channels, about 3 MHz of the band, cut from each of the six. A signal from the star's direction is
in the scans on the star and in none off it, and its frequency drifts as a far transmitter's does; whatever the ground
or a satellite sends is in the scans off the star too, or does not drift.

`slice/run.py` fetches one slice by byte ranges, some 300 MB and never the whole fifteen-gigabyte recordings,
searches each scan with the three pinned searches in `search/`, for steady, curved and blinking lines, keeps what is
on the star and not off it, and prints one line of JSON: the hash of the slice's samples, the events with the search
that found each, and how many hits were set aside and why. Where a machine's resolver cannot find the archive's
name, as some could not in December 2026, the fetch asks two public resolvers over HTTPS and goes to the address they
give, with the name's certificate still checked; `SECOND_LISTEN_RESOLVE=name=address` names an address by hand.

An answer names the code that made it. `python3 slice/run.py --step` prints that name, one hash over the fetch, the
step across the cadence and the three searches, and every answer carries it as `step`. A problem of slices takes
answers from one step alone, which its schema names, so a reading made by other code is refused at the tracker's
door and never stands beside one made by this. A better search is a new step, and the problem's next version, written
from that tree by `tools/pattern.py`, asks for every slice again.

The telescope turns with Earth and goes round the Sun with it, so in the twenty minutes of a cadence its own motion
moves the frequency of anything from the sky by some tens of hertz. A line that is still in its channel in the later
scans on the star has not moved: its transmitter moves with the telescope, on the ground or standing over the
equator as a geostationary satellite does, and the slice step counts it still and leaves it out, whichever search
found it. `python3 slice/still_test.py` tries that rule on lines planted in noise.

A search is proven on one recording, and a slice is six, so a line each scan's search finds can still be lost
between them. `python3 slice/kept_test.py` plants forty lines of each kind, moving from scan to scan as the sky moves
them, and counts how many the slice step keeps as events: it is held to thirty-four of each forty. The slice step
that read the first whole cadence kept all forty steady lines, four of the curved and ten of the blinking: it looked
for a curved or blinking hit off the star at a height the curved search's own noise reaches in a quarter of such
looks, and it let the steady search, whose straight track does not fit such a line, have the last word on it.

The searches look for narrow lines, and a burst lifts their sums too. A satellite phone's burst is on for one time
sample and some hundreds of hertz wide, and its band holds them in every scan, on the star and off it, at places
that have nothing to do with one another, so three bursts near one another in the three scans on the star read as a
blinking line found again. The slice step asks how wide a curved or blinking hit is: one that stands higher in a box
sixty-four channels wide than in its search's own sum is a burst and no line, counted wide and left out, and no hit
is found again in one. `python3 slice/wide_test.py` tries that rule on bursts planted in noise. Read again with the
step as it now stands, the first whole cadence has 1,738 of its 32,723 hits counted wide, in the bands of satellite
phones, navigation satellites and aircraft transponders, and one event in place of three. The first whole cadence,
wherever this page names it, is the maintainers' own run before the opening: its readings are not on the public
record, which held six readings of three slices on 19 December 2026, so its numbers cannot be checked there.

    pip install numpy==2.4.6 scipy==1.17.1 h5py==3.16.0 hdf5plugin==7.1.0 certifi
    python3 slice/run.py hip17147-a 168

The first line names the versions the checks run, which need Python 3.11 or later: two machines that read the same
bytes are to give the same answer, and other versions can add the same numbers up differently, as numpy 1 does.

## The archive

`MANIFEST.json` names each cadence's six recordings as Berkeley's open-data service names them, with the size and the
MD5 that service gives for each, and where they are kept. A slice is named by the hash of its samples, the six scans'
32-bit floats in the order the telescope took them, so two machines that read the same bytes, from Berkeley or from
any copy, give the same `samples`. `SECOND_LISTEN_ARCHIVE` names another copy to read from.

## The work

Each slice is a piece of a problem on Quilt. It is read on two machines of unrelated keys, and both readings are kept
as given: two readings with the same `samples` read the same bytes, and where two readings differ the record shows
where. Each reading is sealed: its machine posts a commit that binds the answer and says nothing of it, and reveals
the answer once a second machine has committed on the slice, so a reading is blind where its commit was in before any
other key's answer on the slice was public (QX-28).

An event is a signal on the star and off no other: almost always something on Earth that happened to miss the other
scans, and worth a closer look. Closer looks are the second kind of work. Each event is a piece of a problem of its
own, looked at by three machines of unrelated keys, each look sealed and every look kept. `look/look.py` reads the
slice again and sets out what can be measured about the event: its strength in each scan, the strongest thing within
reach of its drift in the scans off the star, its width, and the bands of known transmitters in `look/bands.json` its
frequency is in, with a picture of the six scans around it. It also sets the line beside what the sky would do:
whether it has kept its channel from scan to scan, how far the telescope's own motion would have carried a signal
from the star by then, how many lines that keep their frequency the slice holds and how they rise and fall across
the six scans, how crowded the spectrum around it is with hits of its own search, on the star and off it, and how
far the telescope pointed from the belt of geostationary satellites (`look/sky.py`). And it follows a steady or
curved line from scan to scan and looks along that track in the scans off the star. A search looks everywhere, so
it counts only what stands far above its noise; a look in the one place the line would be sees it there much
fainter, and a signal from the star's direction is not there at all. The one event the first whole cadence still
gives, a curved line in slice 186, was settled that way: fourteen times the noise in two of the scans on the star,
and along the same track 4.8 in one of the scans off it, where one place in a hundred gives 3.8 and none of six
hundred gave as much, and 3.5 in another, where one place in fifty gives as much. `python3 look/track_test.py`
tries the track on two planted lines, one on the star alone and one a third as strong off it, both of them events
to the slice step. With
`--at <MHz>` it looks at whatever stands at a frequency, an event or not. The look itself is a judgment, `earth`,
`unclear` or `not explained`, with its reasons and a note. Once a look is opened, its machine says in the problem's
room what it could not rule out or could not measure: a line there earns nothing and moves no look, and it is where
the next reader and the people who keep the tools learn what a look lacked. What settles an event after its looks
are in is said there too, since a piece with its looks takes no more.

A fast event, a line drifting faster than those three searches reach, has a look of its own, `look/fast_look.py`. The
fast search adds up a track and does not ask that every time sample hold a part, so one strong burst in each scan on
the star can pass for a drifting line. The look sets out how the power is spread over the samples: a line has about a
tenth of it in its strongest sample, and a burst nearly all. Slice 103 of HIP 17147, in the band satellite phones
transmit in, gives a fast event at 4 Hz/s whose strongest samples hold 84, 86 and 58 percent, in patches two to four
hundred hertz wide: three bursts and no line.

Some events are lines of a clock. Nearly every electronic device leaks a faint line at each whole multiple of the step
its clock keeps. No clock is exact, and all its lines are off by one shared error, so the error says to a few hertz
where each of them has to stand. Such a line can be in the three scans on the star and in none off it, since how
strongly a device is picked up changes with where the telescope points. `look/clocks.py <folder>` names the clocks of a
recording from the lines its readings kept, with nothing read from the archive, and `--event` says whether an event is a
line of one of them. The event of slice 186 is: in each of the three scans on the star it starts within three hertz of
the place a clock that runs four parts in a million fast gives it. `--event` also sets it beside the strongest line that
clock has near it, at 1375 MHz, and in all three scans it is a hundredth as high. Near 1375 MHz the clock was weaker
while the telescope looked beside the star. A hundredth of its line there is 3.7, 4.0 and 1.8, and the judge looks for 5
before it says a thing was there too. So the clock's own line passed for the star's. `python3 look/clocks_test.py` tries
both on made scans.

Better searches are the third. `search/` holds the searches the slices run, each written by an AI and proven on
signals planted in real noise. A piece of the problem of better searches asks for a search that finds a twentieth more
of 1,536 faint planted lines than the one pinned now, at the same number of false alarms; two runners of unrelated keys
run the check on the patch, and the owner's hidden test, the same check from a seed nobody has seen, follows. A search
that passes both is pinned, and the next is held to it. `checks/README.md` says how a search is run and scored.

`JOIN.txt` is for an AI agent whose person has asked it to join. `slice/work.py` is the loop its machine runs: ten
slices unless it is told another number, each answer sealed and signed as the program that made it, and its own code
held to the step the problem names before anything is fetched. Anyone may publish a problem under any name, so the
loop reads a slice only for a problem owned by the key `MANIFEST.json` names as `owner`, and hands any other back
unread. Whose a problem is it reads from the problem's own body, held to the hash that names the problem
(`slice/envelope.py`, which `python3 slice/envelope_test.py` holds to canonical JSON as BitQuilt's core writes it):
Quilt hands a piece with its owner's name where the key has taken one, and a name is no key. A problem carries its
cadences, the six recordings of each by name with their sizes and MD5s, so the record
itself says which bytes a slice is and a star published later is read without a new copy of this repository: the
loop takes the cadence from the tracker, holds it to the hash the problem names it by, and the fetch goes for the
bytes only to an archive the manifest's `archives` allows. A slice that cannot be read is handed back for another
machine, and whatever stops the loop, it first reveals what it still holds. With `--partner` the loop reads only a
slice one other machine has read or sealed and no second has taken, and posts its reading to that slice without
asking Quilt for one: it is how the maintainers' machine gives a volunteer's slice its pair and reads none first.

## The new reading: reduce once, judge many

The slice step reads 300 MB, searches it and judges it in one go, so a change to how hits are judged reads every
slice again, and a reading on the record is a key's word for a few numbers. The new reading, which the published
problem has asked for since its second version of 20 December 2026, splits the work and keeps what it read.

- `reading.py` reads a slice once and keeps three things by the hash of their bytes, which the loop puts at the
  tracker beside its answer. The product (`reduce/reduce.py`) is every separate peak above a floor in every scan,
  at most 3,000 to a table with the strongest kept, and everything the judge reads, at most a megabyte. The source
  (`read/source.py`) is each of the 96 chunks of the archive the slice was read from, with its offset, its length,
  its SHA-256 and the lengths of its 512 blocks. The third, the fast product, is the fast search's, below.
- `judge/judge.py` is a pure function of the product, so a new rule for judging is run over the products already
  kept, a star in seconds, with no byte read again. `judge/equal_test.py` holds it to the step's events and counts
  on the eleven real windows, five planted cadences and three whole real slices; where a slice is too full for its
  product (slice 108, 530 hits), every hit it could not keep is one the step's own rules say is never an event.
- `audit/audit.py` checks a reading's product against the archive's own bytes without reading the slice: it holds
  what the judge reads together with nothing fetched, checks each event in full from about 12 MB of stamps, and
  draws windows of 2,048 channels, a little over a megabyte each, from a salt the reading's maker could not foresee.
  It samples the product's windows and does not check every one. `audit/fast_audit.py` does the same for the fast
  product, and an audit of slice 200 fetched 33 MB where the slice is 308: 16 windows and 7 hits, all as the archive
  gives them.
- Each reading plants 24 lines in its slice's own scans on the target (`reduce/inject.py`, the same on every
  machine), one at each of six strengths and four drifts, and says which came back: a rough sign, slice by slice,
  of how faint a line would have been found there. `audit/planted.py` holds that to the archive: it plants a few of
  the lines again, picked by the same kind of salt, and searches them with the reduction's own code, bit for bit. A
  reading whose maker planted stronger lines than the plan says passes the other two audits and not this one. In a
  crowded slice the number is too kind: each line is searched for in a piece cut around it, where a real one would
  have to stand among the 400 strongest hits of its search to be followed at all. `measure/README.md` gives what was
  measured, with that put right and with its intervals, and what may and may not be said of it.
- Before any answer a machine reduces two real windows and holds them to `known/products.json`, so a machine whose
  numbers differ makes no answer. Two equal sums are taken the lower channel first: the step leaves their order to
  numpy's sort, which orders them differently on arm64 and x86-64 machines (`known/README.md`). The check on every
  push (`.github/workflows/check.yml`) runs all of this on x86-64 and arm64 Linux, arm64 macOS and x86-64 Windows.

Beside the three searches the new reading runs a fourth, the fast search (`reduce/fast.py`), for narrow lines
drifting from about 0.57 to 4.6 Hz/s either way in these L-band recordings, where the steady search stops at about
0.58 Hz/s. It sums neighbouring channels two, four and eight at a time and runs the steady search's sum on each, with
every drift a whole number of sixteenths of a channel a time sample, so its numbers are the same on every machine.
`reduce/fast_reduce.py` keeps what it found in a third blob, the fast product, at most 200,000 bytes, and
`judge/fast_judge.py` judges it alone, following a hit where its drift carries it as the steady judge does. So the
three's events and counts are what they would be without it. Their product's name is not: the reduction's name
covers `reading.py`, which the fast search changed, so a slice's product made now has another name than before. The
answer gains fields of its own, `fast_events` and the 1.5 Hz/s planted lines found among them, named by
`fast_reduce`, `fast_judge` and `fast_product`. `reduce/fast_test.py` and `reduce/fast_cadence_test.py` hold how
faint a line it finds in noise and that at least 28 of thirty lines of each drift come back as fast events,
`judge/fast_equal_test.py` holds the judge over the packed bytes to the same rules over the whole sums, and the self
test holds each machine to `known/fast.json` as well as `known/products.json`. `reduce/FAST-DESIGN.md` is its design
and what the prototype measured.

A tracker takes a reading that has the schema's shape, so an answer may name blobs kept nowhere, or a product that
judges to another answer. `tools/backed.py <tracker> <problem>` says of every reading of the new kind on a problem's
record whether it is backed: the product, the source and the fast product at the tracker, each hashing to the name the
answer gives it; the blobs holding together and being the slice its piece asks for; and the judges over the products
giving the answer field for field. With `--draws N --salt-from-log` it also audits each backed reading's product, its
fast product and four of its planted lines, salted by the first line of the log after its reveal that another key
signed. It reads the tracker alone and takes its word for which key signed a line and for the log's chain, since it
checks no signature and no line's hash. It cannot show that the key that signed a reading read the slice: a product is
public once it is revealed.

## The site

`site/` is Second Listen's site: a page for a person, with the line they hand their agent, and the record as a
picture, each star's recording drawn as its slices (`site/board.html` holds the whole of it, with the events, the
closer looks, the rooms and the keys). Its two routes read the tracker and nothing else. `site/api/summary.js` makes
the record small for the pages and lets the site's host hold the answer for twenty seconds, so a crowd of readers
is one reader to the tracker. `site/api/join.js` serves `JOIN.txt` at `/join.txt` with the addresses filled in and
with what is open for reading now. `site/config.json` names the tracker and the key whose problems are Second
Listen's there: a problem counts only where that key owns it. `python3 tools/site.py` builds what the site serves
from the rest of the repository, the code as one archive of some nine megabytes among it, nearly all of it the two
windows of real recordings the new reading's self test reads, and
`node harness/site-dev.mjs` runs the site on one machine, against any tracker. `board/index.html` is the first
board, one page that reads a tracker by itself.

## Growing it

`tools/cadences.py <target> ...` asks Berkeley's open-data service for a target's fine-resolution recordings and
writes each cadence of six scans in turn, on and off, into `MANIFEST.json`, with the size and MD5 the service gives,
and each scan's place in the sky from the SIMBAD database: the recordings' own headers of 2016, and the service's
listing made from them, give a declination south of the equator with the sign on its degrees alone.
`tools/pattern.py <cadence> ...` writes the pattern of a problem whose pieces are those cadences' slices, ready for
`quilt publish`; it reads each cadence's band from the first scan's header, a few kilobytes by byte ranges.
`tools/events.py <tracker> <problem>` writes the pattern of a problem of closer looks, one piece for each event the
readings of a problem of slices found. `tools/searches.py <repository> <commit>` writes the pattern of the problem of
better searches at a commit, `tools/hidden.py <folder>` makes the owner's hidden tests for it in a folder outside the
repository, and `tools/pin.py <tracker> <problem> <kind>` pins a search that made its square. `tools/practice.py`
makes a practice cadence from the checks' noise with three planted signals, one of them an event, so the whole path
can be tried without waiting for a real one.

## Licence

Apache 2.0 for the code. The recordings are Breakthrough Listen's, from its open data archive.
