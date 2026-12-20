"""The new reading of a slice as one command: read once, reduced once to a small product, judged from the product.

    python3 reading.py <cadence> <slice number> [--keep <folder>]   reads the slice, reduces it, judges it, and prints
                                                                    the answer as one line of JSON
    python3 reading.py --name          the names of the code that makes an answer: the reduction's and the judge's,
                                       the fast reduction's and the fast judge's
    python3 reading.py --selftest      shows that this machine's numbers are every other machine's, in one line of JSON
    python3 reading.py --write-known   writes known/products.json and known/fast.json from this machine, for the self
                                       test to hold to

    answer(cadence, number, manifest=None, say=None) -> (ret, took, kept), for the loop

The live step, slice/run.py, searches a slice and judges it in one go, so a better judge reads 300 MB again. Here the
slice is read with read/source.py, which makes its source in the same pass: exactly which bytes of the archive it was
read from. It is reduced with reduce/reduce.py to a product of at most a megabyte, and judge/judge.py judges the
product alone. The answer names the blobs, so a later judge is run over the products already kept and reads no slice.

The answer's fields, each a string, a whole number or a list, but for the lists of frequencies and drifts said below:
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

Beside the three searches, the fast search (reduce/fast.py) looks for narrow lines drifting from about 0.57 to 4.6
Hz/s either way, faster than the three reach: the steady search stops at about 0.58 Hz/s. The fast search reaches
3.625 to 29 channels a time sample, so its reach in hertz a second is a recording's own: these L-band recordings'
channels are 2.8355 Hz wide and their time samples 17.986 s long. reduce/fast_reduce.py keeps its sums in a third
blob, the fast product, at most 200,000 bytes, and judge/fast_judge.py judges it alone, so the three's product, its
answer and `events` are what they would be without it. The answer gains, each a string, a whole number or a list:
    fast_reduce, fast_judge   the names of the code that made the fast answer. The fast reduction's covers this
                      file, read/source.py and slice/fetch.py, as the reduction's does
    fast_product      the name of the fast product blob, kept beside the product and the source
    fast_events, fast_frequencies_mhz, fast_drifts_hz_s
                      the fast events, the strongest MOST_EVENTS, lowest frequency first: each one's frequency, the
                      middle of its level's channel in the first scan on the target, to a hertz, and its drift to a
                      hundredth of a hertz a second
    fast_also         for each fast event, the kinds of the three searches' events within ALSO channels of it, in the
                      order steady, curved, blinking, joined by commas, or "": a strong line near 0.57 Hz/s, where
                      the two reaches meet, is found by both
    fast_hits, fast_off_target, fast_not_again, fast_unjudged
                      the fast judge's counts of the slice's own fast hits
    fast_planted_found
                      for the ladder's lines at 1.5 Hz/s, one at each strength, weakest first, 1 where it came back as
                      a fast event and 0 where it did not
    fast_planted_faint, fast_planted_off_target, fast_planted_not_again, fast_planted_unjudged
                      those of them that did not, by what became of them

Before any answer is made, the machine shows that its numbers are every other machine's. The self test reduces and
judges two windows of real recordings kept in checks/real, a quiet one and a crowded one, as slices of 16,384 channels,
and holds each packed product's name and each answer to known/products.json, and each fast product's name and each
fast answer to known/fast.json. A machine that differs is told that its
numerical stack is not the others', and makes no answer. `answer` runs the self test once a process. The names of the
code are taken when it is loaded and again before each answer, and a copy changed in between is refused.

`--keep` writes the product as <its hash>.product, the source as <its hash>.source and the fast product as <its
hash>.fast_product: the names without `sha256:`, since a colon is no part of a file's name on Windows.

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
KNOWN_FAST = os.path.join(HERE, "known", "fast.json")
WINDOWS = os.path.join(HERE, "checks", "real")
# The self test's two windows: the quiet one holds slice 186's one event, the crowded one is a navigation satellite's.
TESTED = ("hip17147-a-186-473752.h5", "hip17147-a-108-497664.h5")
MOST_EVENTS = 50  # as slice/run.py: the strongest events an answer lists
# The planted lines' fates as the judge says them, and the field each is counted under.
FATES = {"faint": "planted_faint", "still": "planted_still", "wide": "planted_wide",
         "off_target_too": "planted_off_target", "not_again": "planted_not_again", "crowded": "planted_crowded",
         "unjudged": "planted_unjudged"}
FAST_FATES = {"faint": "fast_planted_faint", "off_target_too": "fast_planted_off_target",
              "not_again": "fast_planted_not_again", "unjudged": "fast_planted_unjudged"}
FAST_PLANTED_HZ_S = 1.5  # the ladder's drift the fast search is scored on: beyond the three, within its own reach
ALSO = 200  # channels between a fast event and an event of the three that `fast_also` names
BLOBS = ("product", "source", "fast_product")
NAMES = ("reduce", "judge", "fast_reduce", "fast_judge")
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
        import fast_judge
        import fast_reduce
        import inject
        import judge
        import packed
        import reduce
        import source

        if reduce.inject is None or fast_reduce.inject is None:
            raise Refused("reduce/inject.py did not load, so a product would hold no planted lines")
        LOADED = {"reduce": reduce, "judge": judge, "packed": packed, "source": source, "inject": inject,
                  "fast_reduce": fast_reduce, "fast_judge": fast_judge, "names": named(reduce, judge, fast_reduce,
                                                                                        fast_judge)}
    return LOADED


def named(reduce, judge, fast_reduce, fast_judge):
    """The four names of the code, in the order an answer gives them."""
    return {"reduce": reduce.named(), "judge": judge.named(), "fast_reduce": fast_reduce.named(),
            "fast_judge": fast_judge.named()}


def names():
    """The names of the code that makes an answer, as it was loaded: {"reduce": ..., "judge": ..., "fast_reduce": ...,
    "fast_judge": ...}."""
    return dict(loaded()["names"])


def unchanged():
    """Refuses where the code's files are not the ones that were loaded: an answer names the code that ran."""
    code = loaded()
    if named(code["reduce"], code["judge"], code["fast_reduce"], code["fast_judge"]) != code["names"]:
        raise Refused("the files of the reductions or the judges changed after they were loaded; run it again")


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


def fast_said(fast, judged, head):
    """The fields an answer keeps of what the fast judge says of a fast product, with the three's events beside it:
    `judged` is what the judge says of the product, and `head` the head of the first scan on the target."""
    near = ALSO * abs(head["foff"])
    evs = sorted(sorted(fast["events"], key=lambda e: -e["strength"][0])[:MOST_EVENTS],
                 key=lambda e: e["frequency_mhz"])
    kinds = ("steady", "curved", "blinking")
    also = [",".join(k for k in kinds if any(o["kind"] == k and abs(o["frequency_mhz"] - e["frequency_mhz"]) <= near
                                             for o in judged["events"])) for e in evs]
    strengths = [float(s) for s in loaded()["inject"].STRENGTHS]
    found = [0] * len(strengths)
    fates = {field: 0 for field in FAST_FATES.values()}
    for p in fast["planted"]:
        if abs(abs(p["drift_hz_s"]) - FAST_PLANTED_HZ_S) > 0.01:
            continue
        if p["fate"] == "event":
            found[strengths.index(float(p["strength"]))] += 1
        else:
            fates[FAST_FATES[p["fate"]]] += 1
    counts = fast["counts"]
    return {
        "fast_events": len(evs),
        "fast_frequencies_mhz": [e["frequency_mhz"] for e in evs],
        "fast_drifts_hz_s": [e["drift_hz_s"] for e in evs],
        "fast_also": also,
        "fast_hits": int(counts["hits"]),
        "fast_off_target": int(counts["off_target_too"]),
        "fast_not_again": int(counts["not_again"]),
        "fast_unjudged": int(counts["unjudged"]),
        "fast_planted_found": found,
        **fates,
    }


def made(scans, heads, samples):
    """A slice's packed product and its fast product, and what the two judges say of those bytes, as (product, fast
    product, the fields of the answer): Refused where a judge refuses them or the fast product cannot be made."""
    import numpy as np

    code = loaded()
    # Each scan is whitened once, by the steady search's whiten, which the three searches and the fast search share:
    # the same z is handed to both reductions, so each makes the bytes it would make whitening the scan itself.
    xs = [np.asarray(x, dtype=np.float32) for x in scans]
    z = [code["reduce"].steady.whiten(x) for x in xs]
    found = [code["reduce"].searched(x, zi) for x, zi in zip(xs, z)]
    data = code["reduce"].product(scans, heads, samples, found)
    del found
    try:
        judged = code["judge"].judge(*code["packed"].unpack(data), size=len(data))
    except ValueError as e:  # the judge's Refused, and bytes packed.unpack refuses
        raise Refused(f"the judge gives no answer for this product: {e}")
    try:
        fast = code["fast_reduce"].fast_product(scans, heads, samples, code["packed"].name(data), z)
    except ValueError as e:
        raise Refused(f"the fast search makes no fast product of this slice: {e}")
    try:
        header, tables = code["packed"].unpack(fast)
        fast_judged = code["fast_judge"].fast_judge(header, tables, size=len(fast))
    except ValueError as e:
        raise Refused(f"the fast judge gives no answer for this fast product: {e}")
    head = next(h for h in header["heads"] if h["on"])
    return data, fast, {**said(judged), **fast_said(fast_judged, judged, head)}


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
    """What this machine makes of one window, as two records: its samples, its product's name and size and its
    answer, as known/products.json keeps them; and its samples, its fast product's name and size and its fast
    answer, as known/fast.json keeps them."""
    scans, heads, samples = window(name)
    data, fast, answer = made(scans, heads, samples)
    name_of = loaded()["packed"].name
    three = {k: v for k, v in answer.items() if not k.startswith("fast_")}
    return ({"file": name, "samples": samples, "product": name_of(data), "bytes": len(data), "answer": three},
            {"file": name, "samples": samples, "fast_product": name_of(fast), "bytes": len(fast),
             "answer": {k: v for k, v in answer.items() if k not in three}})


def selftest(known=None, known_fast=None):
    """Holds this machine to known/products.json and known/fast.json, or to `known` and `known_fast` where they are
    handed in: {"passed": True, ...} where each window's product and fast product have the known names and its
    answers are the known answers, else Refused with the sentence."""
    t0 = time.time()
    code, here = loaded(), stack()
    files = {}
    for path, given in ((KNOWN, known), (KNOWN_FAST, known_fast)):
        word = "known/" + os.path.basename(path)
        if given is None:
            if not os.path.exists(path):
                raise Refused(f"this copy holds no {word}, so the self test has nothing to hold to")
            with open(path, encoding="utf-8") as f:
                given = json.load(f)
        files[word] = given
    known, known_fast = files["known/products.json"], files["known/fast.json"]
    for word, fields in (("known/products.json", ("reduce", "judge")), ("known/fast.json",
                                                                         ("fast_reduce", "fast_judge"))):
        if any(files[word].get(k) != code["names"][k] for k in fields):
            raise Refused(f"{word} was written for another reduction or judge than this copy holds, so the self test "
                          "has nothing to hold this code to: this copy's files are not a release's")
    if [w["file"] for w in known["windows"]] != [w["file"] for w in known_fast["windows"]]:
        raise Refused("known/products.json and known/fast.json name other windows")
    for want, want_fast in zip(known["windows"], known_fast["windows"]):
        got, got_fast = tested(want["file"])
        if got["samples"] != want["samples"] or got["samples"] != want_fast["samples"]:
            raise Refused(f"checks/real/{want['file']} is not the recording known/products.json names: its samples "
                          f"are {got['samples']} and not {want['samples']}")
        for word, key, mine, theirs in (("known/products.json", "product", got, want),
                                        ("known/fast.json", "fast_product", got_fast, want_fast)):
            unlike = [k for k in (key, "bytes", "answer") if mine[k] != theirs[k]]
            if unlike:
                raise Refused(
                    f"this machine's numerical stack is not the others': Python {here['python']}, numpy "
                    f"{here['numpy']} and scipy {here['scipy']} on {here['system']} {here['machine']} reduce "
                    f"{want['file']} to the {key.replace('_', ' ')} {mine[key]}, and every machine {word} was written "
                    f"from reduces it to {theirs[key]} (what differs: {', '.join(unlike)}). No answer is made here, "
                    "since it would stand beside no other machine's.")
    return {"passed": True, "windows": [w["file"] for w in known["windows"]], **code["names"], **here,
            "seconds": round(time.time() - t0, 1)}


def write_known():
    """known/products.json and known/fast.json from this machine: run it only where the three Pythons were shown to
    agree."""
    code = loaded()
    both = [tested(name) for name in TESTED]
    known = {
        "what": "What every machine makes of two windows of real recordings in checks/real: the name and size of "
                "each packed product and the answer the judge gives, which reading.py's self test holds a machine to "
                "before it makes an answer.",
        "reduce": code["names"]["reduce"],
        "judge": code["names"]["judge"],
        "written_with": stack(),
        "windows": [three for three, _fast in both],
    }
    known_fast = {
        "what": "What every machine makes of the same two windows by the fast search: the name and size of each "
                "packed fast product and the fast answer the fast judge gives, which reading.py's self test holds a "
                "machine to beside known/products.json.",
        "fast_reduce": code["names"]["fast_reduce"],
        "fast_judge": code["names"]["fast_judge"],
        "written_with": stack(),
        "windows": [fast for _three, fast in both],
    }
    for path, what in ((KNOWN, known), (KNOWN_FAST, known_fast)):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(what, f, indent=1)
            f.write("\n")
    return known, known_fast


def answer(cadence, number, manifest=None, say=None):
    """The answer for one slice, what it took, and the three blobs kept beside it: (ret, took, kept), with kept
    {"product": bytes, "source": bytes, "fast_product": bytes}. The cadence is read from the manifest handed in, as
    the loop hands the one a problem carries, or from MANIFEST.json. `say` is told of the self test, before it
    begins and after, of the read and of the reduction. Refused, with its sentence, where the machine fails the self
    test or the code changed under it."""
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
    product, fast, fields = made(xs, heads, samples)
    del xs
    unchanged()
    name_of = code["packed"].name
    ret = {**code["names"], "samples": samples, "source": name_of(source), "product": name_of(product),
           "fast_product": name_of(fast), **fields}
    took = {"megabytes": round(cost["bytes"] / 1e6, 1), "fetch_s": round(t1 - t0), "search_s": round(time.time() - t1)}
    return ret, took, {"product": product, "source": source, "fast_product": fast}


def keep(folder, ret, kept):
    """Writes the three blobs under their names, and gives the three paths."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for what in BLOBS:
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
            known, known_fast = write_known()
            print(json.dumps({"written": ["known/products.json", "known/fast.json"],
                              "windows": [w["product"] for w in known["windows"]],
                              "fast": [w["fast_product"] for w in known_fast["windows"]], **known["written_with"]}))
            return 0
        folder = argv[argv.index("--keep") + 1] if "--keep" in argv else None
        rest = [a for i, a in enumerate(argv) if a != "--keep" and (i == 0 or argv[i - 1] != "--keep")]
        if len(rest) != 2 or rest[0].startswith("--"):
            raise SystemExit(__doc__)
        ret, took, kept = answer(rest[0], int(rest[1]), say=lambda line: sys.stderr.write(line + "\n"))
        if folder:
            keep(folder, ret, kept)
        sys.stderr.write(f"read {took['megabytes']} MB in {took['fetch_s']} s, reduced and judged in "
                         f"{took['search_s']} s, {ret['events']} events and {ret['fast_events']} fast events, a "
                         f"product of {len(kept['product'])} bytes, a source of {len(kept['source'])} and a fast "
                         f"product of {len(kept['fast_product'])}\n")
        print(json.dumps(ret, separators=(",", ":")))
        return 0
    except Refused as e:
        sys.stderr.write(str(e) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
