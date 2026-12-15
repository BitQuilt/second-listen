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
