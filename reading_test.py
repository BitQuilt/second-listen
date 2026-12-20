"""Holds the new reading, reading.py, to the live step, to itself and to the schema of the pattern that asks for it.

    python3 reading_test.py              every part; it reads slice 186 of hip17147-a twice, 300 MB each time
    python3 reading_test.py --offline    the parts that read nothing but the repository
    python3 reading_test.py --live <file>   holds slice 186 to a live answer kept in a file, and not to LIVE below

The line below says it needs the network, or a copy of the archive named by SECOND_LISTEN_ARCHIVE.

What it holds:
    the self test passes on this machine;
    the self test fails, with a sentence that names this machine's numerical stack, where one known product's name is
    changed, in known/products.json or in known/fast.json, and with another sentence where a known file was written
    for other code;
    the answer for slice 186 has the live answer's samples, events and counts, LIVE below, made by slice/run.py,
    with nothing crowded and nothing unjudged;
    two runs of slice 186, one by the command with --keep and one by `answer` in this process, print the same bytes
    and keep the same product and the same source;
    the product, the source and the fast product written with --keep unpack, carry the names the answer gives, and
    say the same slice, the fast product naming the product beside it; the fast judge gives the fast fields again;
    the answer is a return the schema of tools/pattern.py's new pattern takes, by the rules of BitQuilt's closed
    schema, written here by hand, and a return with one field changed is one it refuses, a fast field among them;
    one slice has one product: reduce/reduce.py's own command, over the self test's quiet window kept as
    slice/fetch.py keeps a slice, with the heads as read/source.py gives them, the source's other words among them,
    makes the product known/products.json names, which is the one reading.py makes; and the reduction refuses the
    same slice spelled another way: an `on` of 1, a 32-bit tsamp, an extra key in a head or in the meta, a slice
    number in the meta, a samples hash that is not one;
    what cannot be read rightly is refused: packed bytes with a byte after the last table or with the header's
    keys out of order, and by the judge, with its sentence, a product over the limit, a table missing by name, a
    sum that is not a number, and a kept curved hit whose value is not its run's.

It prints one line of JSON and ends with 0 where nothing failed.
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import time

NETWORK = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import pattern  # noqa: E402
import reading  # noqa: E402

CADENCE, SLICE = "hip17147-a", 186
# The live step's answer for the slice, as slice/run.py printed it on 19 December 2026.
LIVE = {"step": "sha256:b6228e77f4ca3b0e5f46267bf1bdf6d14de28d229c94d881e23ca83f11083cd2",
        "samples": "sha256:a3c52aea8ae5147059119b2ef9aa565a5f1fc16d8d1abdf1cc025a4860bb5fd8", "events": 1,
        "frequencies_mhz": [1371.880183], "drifts_hz_s": [0.03], "kinds": ["curved"], "hits": 13, "still": 1,
        "wide": 0, "off_target": 10, "not_again": 1}
SHARED = ("samples", "events", "frequencies_mhz", "drifts_hz_s", "kinds", "hits", "still", "wide", "off_target",
          "not_again")


def field_problems(name, f, v):
    """What is wrong with one value by its field of a closed schema, as BitQuilt's CORE.md section 2 gives them."""
    if "enum" in f:
        return [] if isinstance(v, str) and v in f["enum"] else [f"{name} is not one of its enum"]
    kind = f["type"]
    if kind == "string":
        ok = isinstance(v, str) and f.get("minLength", 0) <= len(v) <= f["maxLength"]
        return [] if ok else [f"{name} is not a string of its length"]
    if kind == "integer":
        return [] if isinstance(v, int) and not isinstance(v, bool) else [f"{name} is not a whole number"]
    if kind == "number":
        ok = isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")
        return [] if ok else [f"{name} is not a number"]
    if kind == "boolean":
        return [] if isinstance(v, bool) else [f"{name} is not true or false"]
    if kind == "array":
        if not isinstance(v, list) or len(v) > f["maxItems"]:
            return [f"{name} is not a list of at most {f['maxItems']}"]
        return [p for i, item in enumerate(v) for p in field_problems(f"{name}[{i}]", f["items"], item)]
    return [f"{name} has a type the closed schema does not know"]


def return_problems(schema, value):
    """What is wrong with a return by a closed schema: every required field there, no other, each of its type."""
    if not isinstance(value, dict):
        return ["a return is an object"]
    out = [f"{k} is missing" for k in schema["required"] if k not in value]
    out += [f"{k} is no field of the schema" for k in value if k not in schema["properties"]]
    for k, f in schema["properties"].items():
        if k in value:
            out += field_problems(k, f, value[k])
    return out


def refusal(known, known_fast=None):
    """The sentence the self test refuses known files with, or None where they pass."""
    try:
        reading.selftest(known, known_fast)
    except reading.Refused as e:
        return str(e)
    return None


def one_slice(hold, said):
    """One slice, one product, and what cannot be read rightly refused: the docstring's last two parts."""
    import numpy as np

    code = reading.loaded()
    reduce, judge, packed = code["reduce"], code["judge"], code["packed"]
    with open(reading.KNOWN, encoding="utf-8") as f:
        want = json.load(f)["windows"][0]
    scans, heads, samples = reading.window(want["file"])
    fuller = [{**h, "source": "HIP17147", "telescope": 6, "ra_deg": 55.09194, "dec_deg": -3.21698} for h in heads]
    with tempfile.TemporaryDirectory() as folder:
        kept, out = os.path.join(folder, "slice.npz"), os.path.join(folder, "slice.product")
        np.savez(kept, **{f"scan{i}": x for i, x in enumerate(scans)}, heads=json.dumps(fuller), name=samples)
        done = subprocess.run([sys.executable, "-I", os.path.join(HERE, "reduce", "reduce.py"), kept, out],
                              capture_output=True, text=True)
        data = open(out, "rb").read() if os.path.exists(out) else b""
    said["one_slice"] = packed.name(data) if data else done.stderr[-300:]
    hold("reduce/reduce.py's command makes the product reading.py makes of the same slice",
         data and packed.name(data) == want["product"] and samples == want["samples"], said["one_slice"])

    def refused(why, heads=heads, meta=None):
        try:
            reduce.reduce(scans, heads, {"samples": samples} if meta is None else meta)
        except ValueError:
            return
        hold("the reduction refuses the same slice spelled another way", False, why)

    first = dict(heads[0])
    refused("on as 1", [{**first, "on": 1}] + heads[1:])
    refused("tsamp as a 32-bit float", [{**first, "tsamp": np.float32(first["tsamp"])}] + heads[1:])
    refused("a head with another key", [{**first, "source": "HIP17147"}] + heads[1:])
    refused("a meta with another key", meta={"samples": samples, "cadence": "hip17147-a"})
    refused("a slice number in the meta", meta={"samples": samples, "slice": "7"})
    refused("a samples hash that is not one", meta={"samples": samples.upper()})

    data = reduce.product(scans, heads, samples)
    header, tables = packed.unpack(data)
    start = len(packed.MAGIC) + 4
    (n,) = struct.unpack("<I", data[len(packed.MAGIC):start])
    text = json.dumps(dict(reversed(json.loads(data[start:start + n]).items())), separators=(",", ":")).encode()
    unsorted = packed.MAGIC + struct.pack("<I", len(text)) + text + data[start + n:]
    for why, wrong in (("a byte after the last table", data + b"\0"), ("the header's keys out of order", unsorted)):
        try:
            packed.unpack(wrong)
            hold("packed bytes that do not pack again the same are refused", False, why)
        except ValueError:
            pass
    curved = np.array(tables["hits/curved"])
    kept_at = np.flatnonzero(curved["kept"] == 1)
    curved["value"][kept_at[:1]] += 1.0
    for why, h, t, size in (
            ("a product over the limit", header, tables, judge.LIMIT + 1),
            ("a table missing by name", header, {k: v for k, v in tables.items() if k != "runs/plain"}, None),
            ("a sum that is not a number", {**header, "not_numbers": 1}, tables, None),
            ("a kept curved hit whose value is not its run's", header, {**tables, "hits/curved": curved}, None)):
        try:
            judge.judge(h, t, size=size)
            hold("the judge refuses what it cannot read rightly", False, why)
        except judge.Refused as e:
            said.setdefault("judge_refuses", []).append(str(e))
    hold("the window holds a kept curved hit to change", len(kept_at) > 0)


def main(argv):
    t0, failed, said = time.time(), [], {}

    def hold(what, ok, detail=None):
        if not ok:
            failed.append({"what": what, "detail": detail})

    names, here = reading.names(), reading.stack()
    schema = pattern.reading_schema(names)

    # The self test, and what it says where a known name is not this machine's.
    try:
        passed = reading.selftest()
        said["selftest_s"] = passed["seconds"]
        reading.TESTED_HERE = passed  # `answer` below does not run it a second time
    except reading.Refused as e:
        hold("the self test passes", False, str(e))
    with open(reading.KNOWN, encoding="utf-8") as f:
        known = json.load(f)
    changed = json.loads(json.dumps(known))
    name = changed["windows"][0]["product"]
    changed["windows"][0]["product"] = name[:-1] + ("0" if name[-1] != "0" else "1")
    why = refusal(changed)
    said["refused_with"] = why
    hold("a changed known name is refused with a sentence that names the stack",
         why is not None and "numerical stack is not the others'" in why and here["numpy"] in why
         and here["python"] in why and here["scipy"] in why and here["machine"] in why, why)
    other = {**known, "reduce": "sha256:" + "0" * 64}
    why = refusal(other)
    hold("a known file written for other code is refused, and not as a numerical stack",
         why is not None and "another reduction or judge" in why and "numerical stack" not in why, why)
    with open(reading.KNOWN_FAST, encoding="utf-8") as f:
        known_fast = json.load(f)
    changed = json.loads(json.dumps(known_fast))
    name = changed["windows"][1]["fast_product"]
    changed["windows"][1]["fast_product"] = name[:-1] + ("0" if name[-1] != "0" else "1")
    why = refusal(known, changed)
    said["fast_refused_with"] = why
    hold("a changed known fast product's name is refused with a sentence that names the stack and the fast file",
         why is not None and "numerical stack is not the others'" in why and "known/fast.json" in why
         and here["numpy"] in why, why)
    why = refusal(known, {**known_fast, "fast_judge": "sha256:" + "0" * 64})
    hold("a known fast file written for another fast judge is refused, and not as a numerical stack",
         why is not None and "known/fast.json was written for another" in why and "numerical stack" not in why, why)

    # The schema takes what a window's answer would be as a return, and refuses it with one field changed.
    like = {**names, "samples": known["windows"][0]["samples"], "source": "sha256:" + "0" * 64,
            "product": known["windows"][0]["product"], "fast_product": known_fast["windows"][0]["fast_product"],
            **known["windows"][0]["answer"], **known_fast["windows"][0]["answer"]}
    hold("the schema takes a window's answer", not return_problems(schema, like), return_problems(schema, like))
    for wrong in ({**like, "reduce": "sha256:" + "0" * 64}, {**like, "judge": "sha256:" + "0" * 64},
                  {**like, "fast_reduce": "sha256:" + "0" * 64}, {**like, "fast_judge": "sha256:" + "0" * 64},
                  {k: v for k, v in like.items() if k != "fast_product"}, {**like, "fast_events": [1]},
                  {**like, "fast_also": ["steady,curved,blinking,steady"]}, {**like, "fast_planted_found": [0] * 7},
                  {**like, "hits": 1.5}, {**like, "step": LIVE["step"]}, {**like, "planted_found": [0] * 7},
                  {k: v for k, v in like.items() if k != "crowded"}, {**like, "product": "sha256:00"},
                  {k: v for k, v in like.items() if k != "unjudged"}, {**like, "planted_unjudged": "0"}):
        hold("the schema refuses a return with one field changed", return_problems(schema, wrong), wrong)

    one_slice(hold, said)

    if "--offline" not in argv:
        live = LIVE
        if "--live" in argv:
            with open(argv[argv.index("--live") + 1], encoding="utf-8") as f:
                live = json.load(f)
        sys.path.insert(0, os.path.join(HERE, "slice"))
        import run

        hold("the live answer held to is the live step's of this tree", live["step"] == run.step(),
             [live["step"], run.step()])

        # One run by the command, with --keep, and one by `answer` in this process.
        with tempfile.TemporaryDirectory() as folder:
            t1 = time.time()
            command = [sys.executable, "-I", os.path.join(HERE, "reading.py"), CADENCE, str(SLICE), "--keep", folder]
            done = subprocess.run(command, cwd=HERE, capture_output=True, text=True)
            said["command_s"] = round(time.time() - t1, 1)
            hold("the command ends with 0 and prints one line", done.returncode == 0
                 and done.stdout.count("\n") == 1, done.stderr[-2000:])
            printed = json.loads(done.stdout) if done.returncode == 0 else {}
            ret, took, kept = reading.answer(CADENCE, SLICE)
            said["took"] = took
            again = json.dumps(ret, separators=(",", ":")) + "\n"
            hold("two runs print the same bytes", done.stdout == again, [done.stdout, again])
            hold("the answer has the live answer's samples, events and counts",
                 all(ret.get(k) == live[k] for k in SHARED),
                 {k: [ret.get(k), live[k]] for k in SHARED if ret.get(k) != live[k]})
            hold("nothing of the slice was left crowded or unjudged", ret["crowded"] == 0 and ret["unjudged"] == 0,
                 [ret["crowded"], ret["unjudged"]])
            hold("the schema takes the answer", not return_problems(schema, ret), return_problems(schema, ret))
            hold("the answer names the code of this tree", {k: ret[k] for k in names} == names)
            hold("every planted line has a fate", ret["planted"] == sum(ret["planted_found"]) + sum(
                ret[k] for k in reading.FATES.values()), ret)
            code = reading.loaded()
            for what in reading.BLOBS:
                path = os.path.join(folder, printed.get(what, ":").split(":")[1] + "." + what)
                data = open(path, "rb").read() if os.path.exists(path) else b""
                hold(f"the {what} kept by the command carries the name the answer gives",
                     data and code["packed"].name(data) == ret[what], path)
                hold(f"the two runs keep the same {what}", data == kept[what], [len(data), len(kept[what])])
                said[f"{what}_bytes"] = len(kept[what])
            header, tables = code["packed"].unpack(kept["product"])
            hold("the product says its samples and its reduction, and the source the slice they are",
                 header["meta"] == {"samples": ret["samples"]} and header["reduction"] == ret["reduce"]
                 and len(kept["product"]) <= header["limit"] and len(tables["planted"]) == ret["planted"],
                 header["meta"])
            judged = code["judge"].judge(header, tables)
            hold("the judge gives the answer again from the product kept",
                 reading.said(judged) == {k: ret[k] for k in reading.said(judged)})
            fast_header, fast_tables = code["packed"].unpack(kept["fast_product"])
            again = reading.fast_said(code["fast_judge"].fast_judge(fast_header, fast_tables), judged,
                                      next(h for h in fast_header["heads"] if h["on"]))
            hold("the fast judge gives the fast fields again from the fast product kept, which names the product",
                 again == {k: ret[k] for k in again} and fast_header["product"] == ret["product"]
                 and fast_header["meta"] == {"samples": ret["samples"]}
                 and fast_header["reduction"] == ret["fast_reduce"], fast_header["product"])
            header, _tables = code["source"].opened(kept["source"])
            hold("the source says its slice and its samples",
                 (header["cadence"], header["slice"], header["samples"]) == (CADENCE, SLICE, ret["samples"]),
                 [header["cadence"], header["slice"], header["samples"]])
            said["answer"] = ret

    print(json.dumps({"passed": not failed, "failed": failed, **said, **names, **here,
                      "offline": "--offline" in argv, "seconds": round(time.time() - t0, 1)}))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
