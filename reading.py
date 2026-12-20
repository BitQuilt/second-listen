"""The new reading of a slice as one command: read once, reduced once to a small product, judged from the product.

    python3 reading.py <cadence> <slice number> [--keep <folder>]   reads the slice, reduces it, judges it, and prints
                                                                    the answer as one line of JSON
    python3 reading.py --name          the names of the code that makes an answer: the reduction's and the judge's
    python3 reading.py --selftest      shows that this machine's numbers are every other machine's, in one line of JSON
    python3 reading.py --write-known   writes known/products.json from this machine, for the self test to hold to

    answer(cadence, number, manifest=None, say=None) -> (ret, took, kept), for the loop

The live step, slice/run.py, searches a slice and judges it in one go, so a better judge reads 300 MB again. Here the
slice is read with read/source.py, which makes its source in the same pass: exactly which bytes of the archive it was
read from. It is reduced with reduce/reduce.py to a product of at most a megabyte, and judge/judge.py judges the
product alone. The answer names both blobs, so a later judge is run over the products already kept and reads no slice.

The answer's fields, each a string, a whole number or a list, but for the two lists said below:
    reduce, judge     the names of the code that made the answer. The reduction's covers this file too, which makes
                      the fields below of what the judge says, and read/source.py and slice/fetch.py, which read the
                      slice and make its samples and its source: every file whose change can change a field or a
                      kept blob, but the judge, whose name is its own file's (reduce/reduce.py says why)
    samples           the hash of the slice's samples, as slice/run.py gives it
    source, product   the names of the two blobs kept beside the answer: the packed source and the packed product
    events, frequencies_mhz, drifts_hz_s, kinds
                      the events as the live answer gives them. The frequencies and the drifts are the judge's own
                      decimals, rounded to a hertz and to a hundredth of a hertz a second: they are the two lists that
                      are not whole numbers, kept so that the live answer's fields stay as they are.
    hits, still, wide, off_target, not_again
                      the live answer's counts
    crowded, unjudged what a slice too full for a megabyte leaves unsaid. The reduction asks of every hit, over the
                      whole scans, whether it can be an event at all, and the hits that could be keep what the judge
                      reads first. crowded counts the places left without that can never be events: each is one of
                      still, wide and off_target, the product does not say which, so those three counts are the live
                      answer's less their share of crowded. unjudged counts the places that could have been events
                      and that the product kept nothing to judge by: where it is 0, the events are all of the live
                      answer's events, and where it is not, there may be more. Both are counted in hits and under no
                      other count. They are the judge's counts of places, not the product's header's
                      `without_windows`, which counts hits
    planted           how many lines the reduction planted, reduce/inject.py's ladder
    planted_found     for each of the ladder's strengths, weakest first, how many of its planted lines came back as
                      events
    planted_faint, planted_still, planted_wide, planted_off_target, planted_not_again, planted_crowded,
    planted_unjudged  the planted lines that did not come back, counted by what became of them: crowded where the
                      line can never be an event and the product does not say which way, unjudged where it could
                      have been one and the product cannot say, so a full band says how much of its own completeness
                      it knows
What else the judge says, each event's strength and each planted line's own fate, is left to the product.

Before any answer is made, the machine shows that its numbers are every other machine's. The self test reduces and
judges two windows of real recordings kept in checks/real, a quiet one and a crowded one, as slices of 16,384 channels,
and holds each packed product's name and each answer to known/products.json. A machine that differs is told that its
numerical stack is not the others', and makes no answer. `answer` runs the self test once a process. The names of the
code are taken when it is loaded and again before each answer, and a copy changed in between is refused.

`--keep` writes the product as <its hash>.product and the source as <its hash>.source: the names without `sha256:`,
since a colon is no part of a file's name on Windows.

The product is made by reduce/reduce.py's `product`, as its own command makes one: of the slice's scans, the five
values of each head the judge reads and the samples hash, and nothing else. So the same slice has the same product
here and there. The judge is handed the product's size, and a product it refuses is no answer: Refused, with the
judge's sentence.
"""
import hashlib
import json
import os
import platform
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWN = os.path.join(HERE, "known", "products.json")
WINDOWS = os.path.join(HERE, "checks", "real")
# The self test's two windows: the quiet one holds slice 186's one event, the crowded one is a navigation satellite's.
TESTED = ("hip17147-a-186-473752.h5", "hip17147-a-108-497664.h5")
MOST_EVENTS = 50  # as slice/run.py: the strongest events an answer lists
# The planted lines' fates as the judge says them, and the field each is counted under.
FATES = {"faint": "planted_faint", "still": "planted_still", "wide": "planted_wide",
         "off_target_too": "planted_off_target", "not_again": "planted_not_again", "crowded": "planted_crowded",
         "unjudged": "planted_unjudged"}
LOADED = None
TESTED_HERE = None


class Refused(Exception):
    """No answer is made: the sentence says why."""


def stack():
    """What this machine computes with."""
    import numpy
    import scipy

    return {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__,
            "machine": platform.machine(), "system": platform.system()}


def loaded():
    """The code that makes an answer, loaded once, with the names it had when it was loaded."""
    global LOADED
    if LOADED is None:
        import numpy

        if int(numpy.__version__.split(".")[0]) < 2:
            raise Refused(f"a reading needs numpy 2 or later, and this is numpy {numpy.__version__}: numpy 1 widens "
                          "32-bit floats another way, so its numbers are not the other machines'")
        for folder in ("slice", "search", "reduce", "judge", "read"):
            sys.path.insert(0, os.path.join(HERE, folder))
        import inject
        import judge
        import packed
        import reduce
        import source

        if reduce.inject is None:
            raise Refused("reduce/inject.py did not load, so a product would hold no planted lines")
        LOADED = {"reduce": reduce, "judge": judge, "packed": packed, "source": source, "inject": inject,
                  "names": {"reduce": reduce.named(), "judge": judge.named()}}
    return LOADED


def names():
    """The names of the code that makes an answer, as it was loaded: {"reduce": ..., "judge": ...}."""
    return dict(loaded()["names"])


def unchanged():
    """Refuses where the code's files are not the ones that were loaded: an answer names the code that ran."""
    code = loaded()
    if {"reduce": code["reduce"].named(), "judge": code["judge"].named()} != code["names"]:
        raise Refused("the files of the reduction or the judge changed after they were loaded; run it again")


def said(judged):
    """The fields an answer keeps of what the judge says of a product."""
    strengths = [float(s) for s in loaded()["inject"].STRENGTHS]
    evs = sorted(sorted(judged["events"], key=lambda e: -e["strength"][0])[:MOST_EVENTS],
                 key=lambda e: e["frequency_mhz"])
    counts, planted = judged["counts"], judged["planted"]
    found = [0] * len(strengths)
    fates = {field: 0 for field in FATES.values()}
    for p in planted:
        if p["fate"] == "event":
            found[strengths.index(float(p["strength"]))] += 1
        else:
            fates[FATES[p["fate"]]] += 1
    return {
        "events": len(evs),
        "frequencies_mhz": [e["frequency_mhz"] for e in evs],
        "drifts_hz_s": [e["drift_hz_s"] for e in evs],
        "kinds": [e["kind"] for e in evs],
        "hits": int(counts["hits"]),
        "still": int(counts["still"]),
        "wide": int(counts["wide"]),
        "off_target": int(counts["off_target_too"]),
        "not_again": int(counts["not_again"]),
        "crowded": int(counts["crowded"]),
        "unjudged": int(counts["unjudged"]),
        "planted": len(planted),
        "planted_found": found,
        **fates,
    }


def made(scans, heads, samples):
    """A slice's packed product and what the judge says of those bytes: Refused where the judge refuses them."""
    code = loaded()
    data = code["reduce"].product(scans, heads, samples)
    try:
        return data, said(code["judge"].judge(*code["packed"].unpack(data), size=len(data)))
    except ValueError as e:  # the judge's Refused, and bytes packed.unpack refuses
        raise Refused(f"the judge gives no answer for this product: {e}")


def window(name):
    """One of the windows of real recordings: its six scans as 32-bit floats, their heads and its samples hash, made
    as slice/fetch.py makes a slice's."""
    import h5py
    import numpy as np

    path = os.path.join(WINDOWS, name)
    if not os.path.exists(path):
        raise Refused(f"the self test reads checks/real/{name}, which this copy does not hold, so it cannot show that "
                      "this machine's numbers are the others'")
    with h5py.File(path, "r") as h:
        scans = [h[f"scan{i}"][:].astype(np.float32) for i in range(6)]
        heads = [{k: (bool(v) if k == "on" else float(v)) for k, v in h[f"scan{i}"].attrs.items()} for i in range(6)]
    samples = hashlib.sha256()
    for x in scans:
        samples.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
    return scans, heads, "sha256:" + samples.hexdigest()


def tested(name):
    """What this machine makes of one window: its samples, its product's name and size, and its answer."""
    scans, heads, samples = window(name)
    data, answer = made(scans, heads, samples)
    return {"file": name, "samples": samples, "product": loaded()["packed"].name(data), "bytes": len(data),
            "answer": answer}


def selftest(known=None):
    """Holds this machine to known/products.json, or to `known` where one is handed in: {"passed": True, ...} where
    each window's product has the known name and its answer is the known answer, else Refused with the sentence."""
    t0 = time.time()
    code, here = loaded(), stack()
    if known is None:
        if not os.path.exists(KNOWN):
            raise Refused("this copy holds no known/products.json, so the self test has nothing to hold to")
        with open(KNOWN, encoding="utf-8") as f:
            known = json.load(f)
    if {k: known.get(k) for k in ("reduce", "judge")} != code["names"]:
        raise Refused("known/products.json was written for another reduction or judge than this copy holds, so the "
                      "self test has nothing to hold this code to: this copy's files are not a release's")
    for want in known["windows"]:
        got = tested(want["file"])
        if got["samples"] != want["samples"]:
            raise Refused(f"checks/real/{want['file']} is not the recording known/products.json names: its samples "
                          f"are {got['samples']} and not {want['samples']}")
        unlike = [k for k in ("product", "bytes", "answer") if got[k] != want[k]]
        if unlike:
            raise Refused(
                f"this machine's numerical stack is not the others': Python {here['python']}, numpy {here['numpy']} "
                f"and scipy {here['scipy']} on {here['system']} {here['machine']} reduce {want['file']} to "
                f"{got['product']}, and every machine known/products.json was written from reduces it to "
                f"{want['product']} (what differs: {', '.join(unlike)}). No answer is made here, since it would "
                "stand beside no other machine's.")
    return {"passed": True, "windows": [w["file"] for w in known["windows"]], **code["names"], **here,
            "seconds": round(time.time() - t0, 1)}


def write_known():
    """known/products.json from this machine: run it only where the three Pythons were shown to agree."""
    code = loaded()
    known = {
        "what": "What every machine makes of two windows of real recordings in checks/real: the name and size of "
                "each packed product and the answer the judge gives, which reading.py's self test holds a machine to "
                "before it makes an answer.",
        **code["names"],
        "written_with": stack(),
        "windows": [tested(name) for name in TESTED],
    }
    with open(KNOWN, "w", encoding="utf-8", newline="\n") as f:
        json.dump(known, f, indent=1)
        f.write("\n")
    return known


def answer(cadence, number, manifest=None, say=None):
    """The answer for one slice, what it took, and the two blobs kept beside it: (ret, took, kept), with kept
    {"product": bytes, "source": bytes}. The cadence is read from the manifest handed in, as the loop hands the one a
    problem carries, or from MANIFEST.json. `say` is told of the self test, before it begins and after, of the read
    and of the reduction. Refused, with its sentence, where the machine fails the self test or the code changed
    under it."""
    global TESTED_HERE
    code = loaded()
    if TESTED_HERE is None:
        if say:
            say("checking that this machine's numbers are the others' before the first slice: the self test reduces "
                "two kept windows, about half a minute")
        TESTED_HERE = selftest()
        if say:
            say(f"this machine's numbers are the others': the self test took {round(TESTED_HERE['seconds'])} s")
    unchanged()
    t0 = time.time()
    source, xs, heads, samples, cost = code["source"].made(cadence, number, manifest)
    t1 = time.time()
    if say:
        say(f"slice {number} of {cadence}: {round(cost['bytes'] / 1e6, 1)} MB read in {round(t1 - t0)} s, reducing")
    product, kept = made(xs, heads, samples)
    del xs
    unchanged()
    ret = {**code["names"], "samples": samples, "source": code["packed"].name(source),
           "product": code["packed"].name(product), **kept}
    took = {"megabytes": round(cost["bytes"] / 1e6, 1), "fetch_s": round(t1 - t0), "search_s": round(time.time() - t1)}
    return ret, took, {"product": product, "source": source}


def keep(folder, ret, kept):
    """Writes the two blobs under their names, and gives the two paths."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for what in ("product", "source"):
        paths.append(os.path.join(folder, ret[what].split(":")[1] + "." + what))
        with open(paths[-1], "wb") as f:
            f.write(kept[what])
    return paths


def main(argv):
    try:
        if argv == ["--name"]:
            print(json.dumps(names(), separators=(",", ":")))
            return 0
        if argv == ["--selftest"]:
            t0 = time.time()
            try:
                print(json.dumps(selftest()))
                return 0
            except Refused as e:
                print(json.dumps({"passed": False, "why": str(e), **stack(), "seconds": round(time.time() - t0, 1)}))
                return 1
        if argv == ["--write-known"]:
            known = write_known()
            print(json.dumps({"written": "known/products.json", "windows": [w["product"] for w in known["windows"]],
                              **known["written_with"]}))
            return 0
        folder = argv[argv.index("--keep") + 1] if "--keep" in argv else None
        rest = [a for i, a in enumerate(argv) if a != "--keep" and (i == 0 or argv[i - 1] != "--keep")]
        if len(rest) != 2 or rest[0].startswith("--"):
            raise SystemExit(__doc__)
        ret, took, kept = answer(rest[0], int(rest[1]), say=lambda line: sys.stderr.write(line + "\n"))
        if folder:
            keep(folder, ret, kept)
        sys.stderr.write(f"read {took['megabytes']} MB in {took['fetch_s']} s, reduced and judged in "
                         f"{took['search_s']} s, {ret['events']} events, a product of {len(kept['product'])} bytes "
                         f"and a source of {len(kept['source'])}\n")
        print(json.dumps(ret, separators=(",", ":")))
        return 0
    except Refused as e:
        sys.stderr.write(str(e) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
