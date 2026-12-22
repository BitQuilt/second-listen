"""Holds the fast product's audit to six recordings made here, with no archive: a true one agrees, a false one is
caught.

    python3 audit/fast_audit_test.py

It writes six recordings of the checks' noise as a cadence keeps them, each five minutes after the one before, with
two fast lines planted at 1.5 Hz/s: one in the three scans on the target alone, which is an event, and one in all
six, which is not. It serves them by byte ranges from this machine, on port 5341, reduces them once, and holds:

    honest      windows drawn by a salt agree, and so do windows named at both ends of the slice and on each line; the
                event is checked in full, and so is the hit left without its windows; and a draw with no salt is
                refused
    erased      the event's hit marked as one that could never be an event and kept no windows: the fast judge reads
                it, reports no event and says nothing is wrong, and the audit with no window drawn finds it
    invented    a fast product reduced from scans whose off-target ones lack the second line, beside the honest
                product and source: the judge reports two events, and the audit finds the false one where it reads the
                scans off the target
    moved, out, made up
                one peak's value moved by one unit in the last place, one peak taken out and one made up, each found
                in its own window and not in another
    gone        the event's hit and its peak taken out together: nothing in the blob shows it, and the window that
                held it does
    refused     with nothing fetched: the event's hit taken out and its peak left; a value kept beside a hit changed
                at a peak; a hit at a drift no level searches; `beyond` counted where the list is not full; the fast
                product of another product; and a copy of the archive read as if it were the cadence's own

It prints one line of JSON and ends with 0 where all of it holds.
"""
import json
import os
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.pop("SECOND_LISTEN_ARCHIVE", None)
for folder in ("checks", "read"):
    sys.path.insert(0, os.path.join(HERE, "..", folder))
sys.path.insert(0, HERE)
import fast_audit as audits  # noqa: E402
import inject  # noqa: E402
import offline_test  # noqa: E402
import plant  # noqa: E402
from fast_audit import WINDOW, Refused, fast, judges, packed, reduce, sources  # noqa: E402

PORT = 5341
APART_S = 300.0  # from one scan's start to the next's
EVENT, BOTH = 300000.0, 700000.0  # where the two lines are at the first scan's start
STRENGTH, HZ_S = 60.0, 1.5


def row_at(channel, head):
    """A line of the test's own: 1.5 Hz/s upward in frequency, far above the threshold."""
    row = np.zeros((), dtype=inject.ROW)
    row["channel"], row["strength"] = channel, STRENGTH
    row["drift"] = np.float32(HZ_S * head["tsamp"] / (head["foff"] * 1e6))
    return row


def recordings(folder):
    """Six recordings of the noise with the two lines, and the scans as a manifest lists them."""
    x, attrs, root = plant.load(offline_test.NOISE)
    heads = [{**{k: float(attrs[k]) for k in ("fch1", "foff", "tsamp")}, "on": on,
              "tstart": float(attrs["tstart"]) + i * APART_S / 86400.0} for i, on in enumerate(offline_test.ON)]
    scans = []
    for i, head in enumerate(heads):
        y = x.copy()
        for channel in (EVENT, BOTH) if head["on"] else (BOTH,):
            inject.add(y, 0, head, heads[0], row_at(channel, head))
        name = os.path.join(folder, f"scan{i}.h5")
        plant.save(name, y, {**attrs, "tstart": np.float64(head["tstart"])}, root)
        scans.append({"file": f"scan{i}.h5", "on": head["on"], "bytes": os.path.getsize(name)})
    return x, scans


def put(data, **changed):
    """A copy of a fast product with tables, or its header's values, put in others' places."""
    header, tables = packed.unpack(data)
    tables = {k: np.array(v) for k, v in tables.items()}
    for key, value in changed.items():
        key = key.replace("__", "/")
        if key in tables:
            tables[key] = np.ascontiguousarray(value, dtype=tables[key].dtype)
        else:
            header[key] = value
    return packed.pack(header, tables)


def main():
    t0, said = time.time(), {}
    offline_test.PORT = PORT
    folder = tempfile.TemporaryDirectory()
    noise, scans = recordings(folder.name)
    base = f"http://127.0.0.1:{PORT}/good"
    with open(os.path.join(HERE, "..", "MANIFEST.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["archives"] = list(manifest.get("archives") or []) + [f"http://127.0.0.1:{PORT}/"]
    manifest["cadences"] = {"made": {"archive": base, "slices": 1, "scans": scans}}
    server = offline_test.serving({"good": folder.name})
    try:
        source, xs, heads, samples, _cost = sources.made("made", 0, manifest)
        product = audits.audits.reduce.product(xs, heads, samples)
        name = packed.name(product)
        honest = reduce.fast_product(xs, heads, samples, name)
        falser = reduce.fast_product([x if h["on"] else noise for x, h in zip(xs, heads)], heads, samples, name)
        del xs, noise
        header, tables = packed.unpack(honest)
        hits, peaks = tables["fast_hits"], tables["fast_peaks/0"]
        mine = np.flatnonzero(hits["group"] == 0)

        def near(place):
            return int(next(r for r in mine if abs(int(hits["channel"][r]) - place) < 400))

        event, both = near(EVENT), near(BOTH)
        at_event, at_both = int(hits["channel"][event]), int(hits["channel"][both])

        def audited(data, **how):
            try:
                return audits.fast_audit(data, product, source, manifest=manifest, **{"draws": 0, **how})
            except Refused as e:
                return {"refused": str(e)}

        def finds(answer, table, scan=None, channel=None):
            d = answer.get("first_difference") or {}
            return answer.get("all_agreed") is False and d.get("table") == table and \
                scan in (None, d.get("scan")) and channel in (None, d.get("channel"))

        # A true fast product.
        judged = judges.fast_judge(header, tables)
        places = [(0, 0), (5, header["channels"] - 1), (0, at_event), (2, at_event), (0, at_both), (1, at_both)]
        good = audited(honest, draws=4, salt="fast_audit_test", at=places)
        said["honest"] = {
            "events": len(judged["events"]), "hits": len(mine), "bytes": len(honest),
            "draws": good.get("draws"), "agreed": good.get("agreed"),
            "checked": [[h["asked_by"], h["channel"], h["scans"], h["agreed"]] for h in good.get("hits", [])],
            "refused": good.get("refused"), "first_difference": good.get("first_difference"),
            "fetched": good.get("bytes"), "seconds": good.get("seconds")}
        ok = {"honest": good.get("all_agreed") is True and good["agreed"] == good["draws"] == 10
              and len(judged["events"]) == 1 and good["hits_checked"] == len(mine) == 2
              and hits["could"][event] == 1 and hits["could"][both] == 0,
              "no_salt": "no salt" in audited(honest, draws=1).get("refused", "")}

        # The event marked as never one, as a maker who wants a quiet slice would write it.
        rows = np.array(hits)
        rows["could"][event] = rows["kept"][event] = 0
        runs = tables["fast_runs"]
        erased = put(honest, fast_hits=rows)
        quiet = judges.fast_judge(*packed.unpack(erased), size=len(erased))
        answer = audited(erased)
        said["erased"] = {"judged": quiet["counts"], "events": len(quiet["events"]),
                          "found": answer.get("first_difference"), "refused": answer.get("refused")}
        ok["erased"] = not quiet["events"] and quiet["counts"]["unjudged"] == 0 and \
            finds(answer, "fast_hits", 0, at_event) and answer["first_difference"]["archive"] == {"could": True}

        # A fast product that says the second line is an event too.
        two = judges.fast_judge(*packed.unpack(falser), size=len(falser))
        answer = audited(falser)
        difference = answer.get("first_difference") or {}
        said["invented"] = {"events": len(two["events"]), "found": difference, "refused": answer.get("refused")}
        ok["invented"] = len(two["events"]) == 2 and answer.get("all_agreed") is False and \
            answer["hits_agreed"] == 1 and difference.get("scan") in (1, 3, 5)

        # One peak of a scan, far from both lines, moved, taken out and made up.
        far = tables["fast_peaks/3"]
        k = next(k for k in range(len(far)) if min(abs(int(far["channel"][k]) - p) for p in (EVENT, BOTH)) > 50000)
        c = int(far["channel"][k])
        elsewhere = (3, (c // WINDOW + 9) % (header["channels"] // WINDOW) * WINDOW)
        moved = np.array(far)
        moved["value"][k] = np.nextafter(moved["value"][k], np.float32(np.inf))
        extra = np.insert(far, k + 1, far[k])
        extra["channel"][k + 1] = c + 40 if (c + 40) // WINDOW == c // WINDOW else c - 40
        extra = extra[np.argsort(extra["channel"], kind="stable")]
        for word, table, where in (("moved", moved, c), ("out", np.delete(far, k), c), ("made_up", extra, None)):
            forged = put(honest, fast_peaks__3=table)
            here, there = audited(forged, at=[(3, c)]), audited(forged, at=[elsewhere])
            said[word] = here.get("first_difference") or here
            ok[word] = finds(here, "fast_peaks/3", 3, where) and there.get("all_agreed") is True
        ok["moved"] = ok["moved"] and said["moved"]["one_unit_in_the_last_place"] is True

        # The event taken out whole, its hit and its peaks near it.
        cleared = peaks[np.abs(peaks["channel"].astype(np.int64) - at_event) > fast.KEEP_APART]
        gone = put(erased, fast_hits=np.delete(rows, event), fast_peaks__0=cleared)
        blind, seen = audited(gone), audited(gone, at=[(0, at_event)])
        said["gone"] = seen.get("first_difference") or seen
        ok["gone"] = blind.get("all_agreed") is True and finds(seen, "fast_peaks/0", 0)

        # What is refused with nothing fetched.
        wrong = np.array(hits)
        wrong["drift16"][event] += 1
        runs_of = np.flatnonzero((runs["group"] == 0) & (runs["scan"] == 2))
        later = tables["fast_peaks/2"]
        begins = np.cumsum(runs["count"], dtype=np.int64) - runs["count"]
        at_peak = next(int(begins[r]) + int(p) - int(runs["start"][r]) for r in runs_of for p in later["channel"]
                       if runs["start"][r] <= p < int(runs["start"][r]) + int(runs["count"][r]))
        values = np.array(tables["fast_values"])
        values[at_peak] += np.float32(1.0)
        refusals = {
            "hit_out": (put(erased, fast_hits=np.delete(rows, event)), {}, "holds no hit within"),
            "value": (put(honest, fast_values=values), {}, "say two things"),
            "drift": (put(honest, fast_hits=wrong), {}, "does not search"),
            "beyond": (put(honest, beyond=3), {}, "beyond its list"),
            "another": (put(honest, product="sha256:" + "0" * 64), {}, "names the product"),
            "copy": (honest, {"archive": base + "/other"}, "own archive")}
        said["refused"] = {}
        for word, (data, how, why) in refusals.items():
            answer = audited(data, **how)
            said["refused"][word] = str(answer.get("refused", "not refused"))[:110]
            ok[word] = why in answer.get("refused", "")
    finally:
        server.shutdown()
        server.server_close()
        folder.cleanup()
    passed = all(ok.values())
    print(json.dumps({"passed": passed, "failed": sorted(k for k, v in ok.items() if not v),
                      "seconds": round(time.time() - t0, 1), **said}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
