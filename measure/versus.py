"""The same planted lines, in the same bytes, given to turboSETI and to this repository's reading.

    python3 measure/versus.py plant <folder>           reads the receiver channels of CHANNELS from the archive, some
                                                       5 GB, plants the lines, and writes both programs' input
    python3 measure/versus.py ours <folder>            this repository's reading of each, planted and not
    python3 measure/versus.py theirs <folder> <snr>    turboSETI's, in an environment of its own that has turbo_seti
                                                       2.3.2, blimpy 2.1.4 and numpy under 2
    python3 measure/versus.py flatten <folder>         the same input with each channel's own response divided out, in
                                                       <folder>/flat, for `theirs <folder>/flat 10`
    python3 measure/versus.py count <folder>           holds both to the lines and writes measure/versus.json

turboSETI is Breakthrough Listen's own search program (Enriquez and others 2017), and the published searches of these
recordings used it. It judges a line against the spread of one whole receiver channel, so it is given whole ones: the
recordings hold 308, of 1,033,216 fine channels each, and a slice of ours is no such channel. Both programs are given
the same bytes. This is the rule, written down before either program was run on them; "Added after" was not part of it.

The channels. 12 + 25k for k from 0 to 11, spread evenly over the band, whatever they hold.
The lines. In each, thirty: every pair of STRENGTHS and DRIFTS_HZ_S, dealt to thirty equal parts of the channel by
    the draw of reduce/inject.py and planted with its `add` in the three scans on the target, all at once. A strength is
    in units of the noise beside the line, so it means the same to both.
Theirs. FindDoppler with a largest drift of 4 Hz/s and a threshold of 10, and find_events at its filter 3, on in all
    three scans on the target and in none off it: the settings of Price and others 2020. All else is as released, but
    for one thing in its favour. Its last step lists an event under its hits' numbers and leaves out a number listed
    before, and the numbers begin again in each scan, so with thirty lines at once it would leave some out. `followed`
    below asks its own `follow_event` the same question and lists every event. A second run at a threshold of 5 asks
    what a lower one would give, which no published search of these used.
Ours. reading.py's `made`, as a volunteer's machine runs it: the three searches, the fast search and both judges.
Found. A line is found where an event of the program lies within NEAR hertz of where the line is at some moment of the
    first scan on the target. The rule is the same for both, and the drift an event says is not asked for.
False. Each program is also given the channels with nothing planted, and every event there is counted, and so is every
    event in the planted ones that lies by no line.

What it does not say. The lines are as narrow and as steady as inject.py makes them, which suits both programs. Lines
that curve or blink are not planted: turboSETI is not built for them. One cadence is half an hour at one telescope.
turboSETI has successors, and none of them was run. Both programs were tried on made noise first, to see that each
reads the files it is given and names a strong line's place as `by_line` does, and on none of these channels. In that
one channel of noise ours found 16 of the 30 and theirs 12 at 10; at 5 theirs found none, as its hits on noise in the
scans off the target set every line aside. Nothing was changed for it.

Added after. The first count gave turboSETI 35 of 360 lines and ours 196, and a gap so wide asked for its cause. Its
noise figure is the spread of a whole channel's sums, and a receiver channel's response falls to half at both edges,
so the figure takes in that slope: about four times the noise beside a line in these channels. Breakthrough Listen's
own papers say so (Choza and others 2024, arXiv 2312.03943). So a third run asks what is left of the gap without it:
`flatten` divides each scan by its own response, the median over time and then over each FLAT channels, joined by
straight lines, and turboSETI is run on that at 10. Its response is taken from the scan with nothing planted.
"""
import contextlib
import glob
import io
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CADENCE = "hip17147-a"
WIDTH = 1033216  # fine channels in a receiver channel of these recordings: 318,230,528 over 308
CHANNELS = [12 + 25 * k for k in range(12)]
STRENGTHS = (10.0, 14.0, 20.0, 40.0, 80.0, 160.0)
DRIFTS_HZ_S = (0.1, 0.4, 1.0, 2.0, 3.5)
NEAR = 50.0  # hertz
MAX_DRIFT = 4.0  # Hz/s, turboSETI's
FLAT = 1024  # fine channels in a step of the response


def kept(folder, channel, planted, scan):
    return os.path.join(folder, f"{'planted' if planted else 'plain'}-{channel}-{scan}.h5")


def write(path, x, head):
    """One scan as blimpy reads one."""
    import h5py

    with h5py.File(path, "w") as f:
        f.attrs["CLASS"], f.attrs["VERSION"] = "FILTERBANK", "1.0"
        d = f.create_dataset("data", data=x[:, None, :])
        d.attrs["DIMENSION_LABELS"] = np.array([b"time", b"feed_id", b"frequency"])
        for name in ("fch1", "foff", "tsamp", "tstart"):
            d.attrs[name] = head[name]
        d.attrs["source_name"] = "ON" if head["on"] else "OFF"
        d.attrs["nchans"], d.attrs["nifs"], d.attrs["nbits"] = x.shape[1], 1, 32
        d.attrs["machine_id"], d.attrs["telescope_id"], d.attrs["data_type"] = 20, 6, 1
        d.attrs["src_raj"], d.attrs["src_dej"], d.attrs["az_start"], d.attrs["za_start"] = 0.0, 0.0, 0.0, 0.0


def scans_of(folder, channel, planted, heads):
    import h5py

    out = []
    for i in range(len(heads)):
        with h5py.File(kept(folder, channel, planted, i), "r") as f:
            out.append(f["data"][:, 0, :])
    return out


def drawn_lines(samples, head):
    """The thirty lines of a channel: inject.py's draw over this file's strengths and drifts, as its rows."""
    import inject

    ladder = [(s, d) for s in STRENGTHS for d in DRIFTS_HZ_S]
    cells, part = list(range(len(ladder))), WIDTH / len(ladder)
    for i in range(len(cells) - 1, 0, -1):
        j = inject.drawn(samples, "versus deal", i) % (i + 1)
        cells[i], cells[j] = cells[j], cells[i]
    rows, said = [], []
    for p, cell in enumerate(cells):
        strength, hz_s = ladder[cell]
        sign = 1.0 if inject.drawn(samples, "versus sign", p) & 1 else -1.0
        row = np.zeros((), dtype=inject.ROW)
        row["id"], row["strength"] = cell, strength
        row["channel"] = p * part + part * (0.1 + 0.8 * inject.share_of_one(samples, "versus place", p))
        row["drift"] = np.float32(sign * hz_s * head["tsamp"] / (head["foff"] * 1e6))
        rows.append(row)
        said.append({"strength": strength, "drift_hz_s": hz_s, "sign": sign, "channel": float(row["channel"])})
    return rows, said


def plant(folder):
    import hashlib

    import h5py

    sys.path[:0] = [os.path.join(ROOT, "slice"), os.path.join(ROOT, "reduce")]
    import fetch
    import inject

    cadence = fetch.load_manifest()["cadences"][CADENCE]
    for c in CHANNELS:
        if os.path.exists(os.path.join(folder, f"lines-{c}.json")):
            continue
        xs, heads, h = [], [], hashlib.sha256()
        for s in cadence["scans"]:
            with h5py.File(fetch.Ranged(f"{cadence['archive'].rstrip('/')}/{s['file']}"), "r") as f:
                d = f["data"]
                if d.shape[2] != 308 * WIDTH:
                    raise SystemExit(f"{s['file']} does not hold 308 receiver channels of {WIDTH}")
                x = d[:, 0, c * WIDTH:(c + 1) * WIDTH].astype("<f4")
                heads.append({"fch1": float(d.attrs["fch1"]) + float(d.attrs["foff"]) * c * WIDTH,
                              "foff": float(d.attrs["foff"]), "tsamp": float(d.attrs["tsamp"]),
                              "tstart": float(d.attrs["tstart"]), "on": bool(s["on"])})
            xs.append(x)
            h.update(np.ascontiguousarray(x).tobytes())
        samples = "sha256:" + h.hexdigest()
        first = inject.first_on(heads)
        rows, said = drawn_lines(samples, first)
        for i, (x, head) in enumerate(zip(xs, heads)):
            write(kept(folder, c, False, i), x, head)
            y = x.copy()
            if head["on"]:
                sds = [inject.noise(x, 0, head, first, row) for row in rows]  # each taken before any line is added
                for row, sd in zip(rows, sds):
                    inject.add(y, 0, head, first, row, sd)
            write(kept(folder, c, True, i), y, head)
        with open(os.path.join(folder, f"lines-{c}.json"), "w") as f:
            json.dump({"channel": c, "samples": samples, "heads": heads, "lines": said}, f)
        print(json.dumps({"channel": c, "samples": samples}), flush=True)


def flatten(folder):
    import shutil

    import h5py

    into = os.path.join(folder, "flat")
    os.makedirs(into, exist_ok=True)
    for one in laid(folder):
        c = one["channel"]
        shutil.copy(os.path.join(folder, f"lines-{c}.json"), into)
        for i, head in enumerate(one["heads"]):
            with h5py.File(kept(folder, c, False, i), "r") as f:
                middle = np.median(f["data"][:, 0, :], axis=0)
            steps = WIDTH // FLAT
            level = np.median(middle[:steps * FLAT].reshape(steps, FLAT), axis=1)
            at = np.arange(steps) * FLAT + (FLAT - 1) / 2
            response = np.interp(np.arange(WIDTH), at, level).astype("f4")
            for planted in (False, True):
                with h5py.File(kept(folder, c, planted, i), "r") as f:
                    write(kept(into, c, planted, i), f["data"][:, 0, :] / response, head)


def laid(folder):
    return [json.load(open(os.path.join(folder, f"lines-{c}.json"))) for c in CHANNELS]


def ours(folder):
    import hashlib

    sys.path.insert(0, ROOT)
    import reading

    names = reading.names()
    for one in laid(folder):
        for planted in (False, True):
            out = os.path.join(folder, f"ours-{'planted' if planted else 'plain'}-{one['channel']}.json")
            if os.path.exists(out):
                continue
            xs, h = scans_of(folder, one["channel"], planted, one["heads"]), hashlib.sha256()
            for x in xs:
                h.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
            said = reading.made(xs, one["heads"], "sha256:" + h.hexdigest())[2]
            events = [{"frequency_mhz": f, "drift_hz_s": d, "by": k} for f, d, k in
                      zip(said["frequencies_mhz"], said["drifts_hz_s"], said["kinds"])]
            events += [{"frequency_mhz": f, "drift_hz_s": d, "by": "fast"} for f, d in
                       zip(said["fast_frequencies_mhz"], said["fast_drifts_hz_s"])]
            with open(out, "w") as f:
                json.dump({"names": names, "events": events, "most": reading.MOST_EVENTS}, f)
            print(one["channel"], planted, len(events), flush=True)


def theirs(folder, snr):
    import logging

    from turbo_seti.find_doppler.find_doppler import FindDoppler
    from turbo_seti.find_event.find_event import find_events, follow_event

    def followed(table):
        """The hits of the first scan on the target that are in every other one: find_events' filter 3, before it lists
        them. `table` is its filter 2, the hits on the target that are in no scan off it."""
        ons = [table[table["status"] == f"on_table_{k}"] for k in (1, 2, 3)]
        if any(len(t) == 0 for t in ons):
            return []
        return [hit for _, hit in ons[0].iterrows() if all(follow_event(hit, t) for t in ons[1:])]

    for one in laid(folder):
        for planted in (False, True):
            word = "planted" if planted else "plain"
            out = os.path.join(folder, f"theirs-{snr:g}-{word}-{one['channel']}.json")
            if os.path.exists(out):
                continue
            dats, hits = [], []
            into = os.path.join(folder, f"dat-{snr:g}")
            os.makedirs(into, exist_ok=True)
            with contextlib.redirect_stdout(io.StringIO()):
                for i in range(len(one["heads"])):
                    path = kept(folder, one["channel"], planted, i)
                    FindDoppler(path, max_drift=MAX_DRIFT, snr=snr, out_dir=into, n_coarse_chan=1,
                                log_level_int=logging.WARNING).search()
                    dats.append(os.path.join(into, os.path.basename(path)[:-3] + ".dat"))
                    with open(dats[-1]) as f:
                        hits.append(sum(not line.startswith("#") for line in f))
                ons = [n for n, h in zip(hits, one["heads"]) if h["on"]]
                table = find_events(dats, filter_threshold=2, SNR_cut=snr) if all(ons) else None
                events = [{"frequency_mhz": float(e["Freq"]), "drift_hz_s": float(e["DriftRate"]),
                           "snr": float(e["SNR"])} for e in ([] if table is None else followed(table))]
            with open(out, "w") as f:
                json.dump({"snr": snr, "hits": hits, "events": events}, f)
            print(one["channel"], word, hits, len(events), flush=True)


def by_line(event, line, head):
    """Whether an event lies within NEAR hertz of the line's track through the first scan on the target."""
    at = head["fch1"] * 1e6 + head["foff"] * 1e6 * line["channel"]
    end = at + line["sign"] * line["drift_hz_s"] * head["tsamp"] * 16
    f = event["frequency_mhz"] * 1e6
    return min(at, end) - NEAR <= f <= max(at, end) + NEAR


def count(folder):
    sys.path.insert(0, os.path.join(ROOT, "measure"))
    import exact

    runs = {"ours": "ours"}
    runs.update({f"theirs at {p}": f"theirs-{p}" for p in sorted({
        os.path.basename(g).split("-")[1] for g in glob.glob(os.path.join(folder, "theirs-*-plain-*.json"))},
        key=float, reverse=True)})
    if glob.glob(os.path.join(folder, "flat", "theirs-10-plain-*.json")):
        runs["theirs at 10, the response divided out first"] = os.path.join("flat", "theirs-10")
    out = {"what": "second-listen versus, the same planted lines given to turboSETI and to the reading",
           "cadence": CADENCE, "channels": CHANNELS, "near_hz": NEAR, "turbo_seti": "2.3.2", "runs": {}, "lines": []}
    every = laid(folder)
    for one in every:
        for line in one["lines"]:
            out["lines"].append(dict(line, receiver_channel=one["channel"], found={}))
    for word, name in runs.items():
        k, plain, stray, per = 0, 0, 0, {}
        for one in every:
            first = next(h for h in one["heads"] if h["on"])
            got = json.load(open(os.path.join(folder, f"{name}-planted-{one['channel']}.json")))
            none = json.load(open(os.path.join(folder, f"{name}-plain-{one['channel']}.json")))
            mine = out["lines"][k:k + len(one["lines"])]
            k += len(one["lines"])
            for line in mine:
                line["found"][word] = any(by_line(e, line, first) for e in got["events"])
            strays = [e for e in got["events"] if not any(by_line(e, line, first) for line in mine)]
            plain, stray = plain + len(none["events"]), stray + len(strays)
            per[str(one["channel"])] = {"found": sum(line["found"][word] for line in mine), "plain": none["events"],
                                        "by_no_line": strays}
            out["names" if word == "ours" else "_"] = got.get("names")
        table = {}
        for d in DRIFTS_HZ_S:
            table[f"{d:g} Hz/s"] = row = {}
            for s in STRENGTHS:
                hit = [x["found"][word] for x in out["lines"] if x["strength"] == s and x["drift_hz_s"] == d]
                row[f"{s:g}"] = {"found": sum(hit), "of": len(hit), "interval_95": exact.interval(sum(hit), len(hit))}
        out["runs"][word] = {"found": sum(x["found"][word] for x in out["lines"]), "of": len(out["lines"]),
                             "events_with_nothing_planted": plain, "events_by_no_line": stray, "table": table,
                             "per_channel": per}
    out.pop("_", None)
    with open(os.path.join(ROOT, "measure", "versus.json"), "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    for word, run in out["runs"].items():
        print(word, run["found"], "of", run["of"], "plain", run["events_with_nothing_planted"], "by no line",
              run["events_by_no_line"])
        for d, row in run["table"].items():
            print("  ", d, {s: c["found"] for s, c in row.items()})


if __name__ == "__main__":
    verbs = {"plant": plant, "ours": ours, "flatten": flatten, "count": count}
    if len(sys.argv) == 3 and sys.argv[1] in verbs:
        verbs[sys.argv[1]](sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "theirs":
        theirs(sys.argv[2], float(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
