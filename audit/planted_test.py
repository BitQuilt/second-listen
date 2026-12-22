"""Holds audit/planted.py to a made cadence: true planted lines agree, and lines said to be found that were not are
caught.

    python3 audit/planted_test.py

It needs no network: six recordings are made from the checks' noise, as audit/fast_audit_test.py makes them, and
served on this machine. It prints one line of JSON and ends with 0 where all of this holds:

    honest      All 24 lines of a true product and a true fast product agree, whatever became of each.
    boosted     A maker plants every line half as strong again as the plan says, and so reports more of them found.
                Both judges read the products and both audits of the slice agree with them, since the plan's table is
                true and so is everything the products say of the slice itself. Made again, the lines do not agree.
    moved       One planted peak's value moved by one unit in the last place, and one kept sum, are each caught in
                the line they are of, and the next line agrees.
    lost        A hit of a line taken out, and a hit's mark turned over, are caught.
    fast        The same of the fast product's hits, its marks and its kept sums.
    picked      Lines are picked by the salt: another salt picks others, one with no salt is refused, and a copy of
                the archive is refused unless it is said to be one.
"""
import json
import os
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fast_audit_test as made  # noqa: E402
import planted  # noqa: E402
from planted import Refused, audits, fast_audits, fast_judge, fast_reduce, judges, packed, reduce, sources  # noqa: E402

PORT = 5342
BOOST = 1.5


def boosted(add):
    """reduce/inject.py's `add` with every line stronger than its row says."""
    def stronger(x, lo, head, first, row, sd=None):
        row = row.copy()
        row["strength"] = float(row["strength"]) * BOOST
        add(x, lo, head, first, row, sd)

    return stronger


def nudged(values, k):
    out = np.array(values)
    out[k] = np.nextafter(out[k], out.dtype.type(np.inf))
    return out


def main():
    t0, said, ok = time.time(), {}, {}
    made.offline_test.PORT = PORT
    folder = tempfile.TemporaryDirectory()
    _noise, scans = made.recordings(folder.name)
    base = f"http://127.0.0.1:{PORT}/good"
    with open(os.path.join(HERE, "..", "MANIFEST.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["archives"] = list(manifest.get("archives") or []) + [f"http://127.0.0.1:{PORT}/"]
    manifest["cadences"] = {"made": {"archive": base, "slices": 1, "scans": scans}}
    server = made.offline_test.serving({"good": folder.name})
    try:
        source, xs, heads, samples, _cost = sources.made("made", 0, manifest)
        product = reduce.product(xs, heads, samples)
        fast_product = fast_reduce.fast_product(xs, heads, samples, packed.name(product))
        add = reduce.inject.add
        reduce.inject.add = fast_reduce.inject.add = boosted(add)
        try:
            false = reduce.product(xs, heads, samples)
            fast_false = fast_reduce.fast_product(xs, heads, samples, packed.name(false))
        finally:
            reduce.inject.add = fast_reduce.inject.add = add
        del xs

        def again(p, f=None, **how):
            try:
                return planted.planted_audit(p, source, f, manifest=manifest, **how)
            except Refused as e:
                return {"refused": str(e)}

        def found(p, f):
            return (sum(line["fate"] == "event" for line in judges.judge(*packed.unpack(p))["planted"]),
                    sum(line["fate"] == "event" for line in fast_judge.fast_judge(*packed.unpack(f))["planted"]))

        def caught(answer, table):
            return answer.get("all_agreed") is False and answer["first_difference"]["table"] == table

        good = again(product, fast_product, lines=24)
        said["honest"] = {"found": found(product, fast_product), "agreed": good.get("agreed"),
                          "refused": good.get("refused"), "first_difference": good.get("first_difference"),
                          "bytes": good.get("bytes"), "requests": good.get("requests"),
                          "seconds": good.get("seconds"), "fates": [[line["strength"], line["drift_hz_s"],
                                                                     line["fate"], line["fast_fate"]]
                                                                    for line in good.get("lines", [])]}
        ok["honest"] = good.get("all_agreed") is True and good["made_again"] == good["planted"] == 24

        slice_agrees = audits.audit(false, source, draws=6, salt="planted_test", manifest=manifest)
        fast_agrees = fast_audits.fast_audit(fast_false, false, source, draws=6, salt="planted_test",
                                             manifest=manifest)
        bad = again(false, fast_false, lines=4, salt="planted_test")
        # The true product with the fast product alone made false, at a line the fast search found.
        renamed = made.put(fast_false, product=packed.name(product))
        g = next(g for g, line in enumerate(fast_judge.fast_judge(*packed.unpack(renamed))["planted"], 1)
                 if line["fate"] == "event")
        fast_bad = again(product, renamed, named=[g])
        said["boosted"] = {"found": found(false, fast_false), "slice_agrees": slice_agrees["all_agreed"],
                           "fast_agrees": fast_agrees["all_agreed"], "lines_agreed": bad.get("agreed"),
                           "first_difference": bad.get("first_difference"), "refused": bad.get("refused")}
        ok["boosted"] = slice_agrees["all_agreed"] and fast_agrees["all_agreed"] and bad.get("agreed") == 0 and \
            caught(fast_bad, "fast_hits") and all(b > a for a, b in zip(found(product, fast_product),
                                                                      found(false, fast_false)))

        header, tables = packed.unpack(product)
        rows = tables["planted_peaks/steady"]
        g = int(rows["group"][0])
        peaks = np.array(rows)
        peaks["value"] = nudged(rows["value"], 0)
        forged = made.put(product, planted_peaks__steady=peaks)
        here, there = again(forged, named=[g]), again(forged, named=[g % 24 + 1])
        ok["moved_peak"] = caught(here, "planted_peaks/steady") and there.get("all_agreed") is True
        runs = tables["runs/plain"]
        r = int(np.flatnonzero(runs["group"] > 0)[0])
        begins = np.cumsum(runs["count"], dtype=np.int64) - runs["count"]
        forged = made.put(product, values__plain=nudged(tables["values/plain"], int(begins[r])))
        ok["moved_sum"] = caught(again(forged, named=[int(runs["group"][r])]), "values/plain")

        hits = tables["hits/steady"]
        r = int(np.flatnonzero(hits["group"] > 0)[0])
        g = int(hits["group"][r])
        ok["lost_hit"] = caught(again(made.put(product, hits__steady=np.delete(hits, r)), named=[g]), "hits/steady")
        r = next(int(r) for r in np.flatnonzero(hits["group"] > 0) if hits["could"][r] and hits["drift"][r])
        g, turned, without = int(hits["group"][r]), np.array(hits), json.loads(json.dumps(header["without_windows"]))
        turned["could"][r] = turned["kept"][r] = 0
        without["planted"]["never_events"] += 1
        answer = again(made.put(product, hits__steady=turned, without_windows=without), named=[g])
        said["lost_mark"] = answer.get("first_difference") or answer.get("refused")
        ok["lost_mark"] = caught(answer, "hits/steady")

        _header, fasts = packed.unpack(fast_product)
        hits = fasts["fast_hits"]
        r = next(int(r) for r in np.flatnonzero(hits["group"] > 0) if hits["kept"][r])
        g = int(hits["group"][r])
        higher, turned = np.array(hits), np.array(hits)
        higher["value"] = nudged(hits["value"], r)
        turned["could"][r] = turned["kept"][r] = 0
        for word, rows in (("fast_value", higher), ("fast_mark", turned)):
            answer = again(product, made.put(fast_product, fast_hits=rows), named=[g])
            said[word] = answer.get("first_difference") or answer.get("refused")
            ok[word] = caught(answer, "fast_hits")
        runs = fasts["fast_runs"]
        r = int(np.flatnonzero(runs["group"] == g)[0])
        begins = np.cumsum(runs["count"], dtype=np.int64) - runs["count"]
        answer = again(product, made.put(fast_product, fast_values=nudged(fasts["fast_values"], int(begins[r]))),
                       named=[g])
        said["fast_sum"] = answer.get("first_difference") or answer.get("refused")
        ok["fast_sum"] = caught(answer, "fast_values")

        names = (packed.name(product), packed.name(source))
        ok["picked"] = planted.picked(names, "a", 4, 24) != planted.picked(names, "b", 4, 24) and \
            sorted(planted.picked(names, "a", 24, 24)) == list(range(1, 25))
        ok["no_salt"] = "no salt" in again(product, lines=4).get("refused", "")
        ok["copy"] = "own archive" in again(product, named=[1], archive=base + "/other").get("refused", "")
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
