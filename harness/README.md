# The test harness

What ran Second Listen end to end on one machine on 11 December 2026, kept to run it again.

- `listen-world.mts`: a private tracker and a site (join page, the quilt executable, this repository, the board), with a problem of six slices. Run from a BitQuilt checkout with tsx.
- `proxy.py`: a stand-in for Berkeley's archive that reaches it by address and keeps each byte range it fetched.
- `run-agent.sh`: one cold Claude Code run from one line, boxed in by its own sandbox; `child-settings.example.json` is the box it ran in (its paths are placeholders for the machine it runs on).
- `read-stream.py`: a run's transcript read back step by step.

Several cold sessions at once, as the nine closer looks of 12 December 2026 ran:

- Claude Code's sandbox gives every session the same `$TMPDIR` (`/tmp/claude-<uid>`), and two sessions of one model reach for the same names in it: a third session went for the folder a second had just made. So each session's settings deny reading that folder, allow back the session's own folder (`sandbox.filesystem.allowRead`), and deny writing over what is already in it; each session then works in its own folder. `CLAUDE_CODE_TMPDIR` moves Claude Code's own files and not the shell's `$TMPDIR`.
- Asking a tracker's assisted next which piece it would hand a key holds that piece for the key a minute, so a probe made just before a session asks can leave the session nothing.

The site on one machine:

- `site-dev.mjs`: the files of `site/` and its two routes, against any tracker; its header says how.
- `og.html`: the card a shared link shows, which `site-dev.mjs` serves at `/og`. A picture of that page at 1200 by 630 is `site/og.png`.

The loop and the new reading, rehearsed on one machine (19 December 2026):

- `loop-world.mts`: BitQuilt's reference tracker alone, on this machine, over a store that is gone when it stops.
- `loop-pattern.py`: the pattern of a problem of the new reading for the slices named, written from `tools/pattern.py`'s with the piece changed by hand. `tools/pattern.py --reading` has since been given a mode of its own, which a real problem is written with; this file names slices one by one and gives the problem a slug of its own.
- `loop-check.py`: a third party's check with nothing but the tracker and a copy of the archive; its header says what it holds.
- `slice/work_test.py` holds the loop itself, with a fake quilt and a fake tracker, and needs none of this.

To run the rehearsal again, with `$B` a BitQuilt checkout with its packages installed, `$Q` a quilt executable, `$A` a copy of the archive that holds the slices (`proxy.py` keeps one), `$T` the tracker's address, `http://127.0.0.1:5300/`, and three empty folders for three keys:

    node $B/node_modules/tsx/dist/cli.mjs harness/loop-world.mts $B 5300 &
    export QUILT_TRACKERS=$T SECOND_LISTEN_ARCHIVE=$A
    QUILT_HOME=<owner's folder> $Q init      # and the same for each of the two machines' folders
    python3 harness/loop-pattern.py hip17147-a 186 168 > pattern.json
    QUILT_HOME=<owner's folder> $Q publish pattern.json        # prints the problem's hash, $P
    export SECOND_LISTEN_OWNER=<the owner's address, as init printed it>
    QUILT_HOME=<first machine's folder> python3 slice/work.py $Q $P --max 2 --hold 2 &
    QUILT_HOME=<second machine's folder> <another Python> slice/work.py $Q $P --max 2 --hold 2 &
    python3 harness/loop-check.py $T $P --archive $A           # once both loops have ended

Every command is given its home and its trackers by the environment, and a quilt run with no verb never ends: always give it one. Stop the tracker by its process id when the check has printed. The second Python is the point of the second loop: on an Apple machine, `arch -x86_64` with an x86-64 build of Python is another machine's arithmetic. Each loop first shows that its numbers are the others' (reading.py's self test), then reads each slice, about 300 MB, puts the slice's product and source at the tracker, and seals its answer; an answer is revealed when both machines have sealed theirs.
