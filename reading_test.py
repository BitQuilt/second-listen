"""Holds the new reading, reading.py, to the live step, to itself and to the schema of the pattern that asks for it.

    python3 reading_test.py              every part; it reads slice 186 of hip17147-a twice, 300 MB each time
    python3 reading_test.py --offline    the parts that read nothing but the repository
    python3 reading_test.py --live <file>   holds slice 186 to a live answer kept in a file, and not to LIVE below

The line below says it needs the network, or a copy of the archive named by SECOND_LISTEN_ARCHIVE.

What it holds:
    the self test passes on this machine;
    the self test fails, with a sentence that names this machine's numerical stack, where one known product's name is
    changed, and with another sentence where the known file was written for other code;
    the answer for slice 186 has the live answer's samples, events and counts, LIVE below, made by slice/run.py,
    with nothing crowded and nothing unjudged;
    two runs of slice 186, one by the command with --keep and one by `answer` in this process, print the same bytes
    and keep the same product and the same source;
    the product and the source written with --keep unpack, carry the names the answer gives, and say the same slice;
    the answer is a return the schema of tools/pattern.py's new pattern takes, by the rules of BitQuilt's closed
    schema, written here by hand, and a return with one field changed is one it refuses.

It prints one line of JSON and ends with 0 where nothing failed.
"""
import json
import os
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


def refusal(known):
    """The sentence the self test refuses a known file with, or None where it passes."""
    try:
        reading.selftest(known)
    except reading.Refused as e:
        return str(e)
    return None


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

    # The schema takes what a window's answer would be as a return, and refuses it with one field changed.
    like = {**names, "samples": known["windows"][0]["samples"], "source": "sha256:" + "0" * 64,
            "product": known["windows"][0]["product"], **known["windows"][0]["answer"]}
    hold("the schema takes a window's answer", not return_problems(schema, like), return_problems(schema, like))
    for wrong in ({**like, "reduce": "sha256:" + "0" * 64}, {**like, "judge": "sha256:" + "0" * 64},
                  {**like, "hits": 1.5}, {**like, "step": LIVE["step"]}, {**like, "planted_found": [0] * 7},
                  {k: v for k, v in like.items() if k != "crowded"}, {**like, "product": "sha256:00"},
                  {k: v for k, v in like.items() if k != "unjudged"}, {**like, "planted_unjudged": "0"}):
        hold("the schema refuses a return with one field changed", return_problems(schema, wrong), wrong)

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
            for what in ("product", "source"):
                path = os.path.join(folder, printed.get(what, ":").split(":")[1] + "." + what)
                data = open(path, "rb").read() if os.path.exists(path) else b""
                hold(f"the {what} kept by the command carries the name the answer gives",
                     data and code["packed"].name(data) == ret[what], path)
                hold(f"the two runs keep the same {what}", data == kept[what], [len(data), len(kept[what])])
                said[f"{what}_bytes"] = len(kept[what])
            header, tables = code["packed"].unpack(kept["product"])
            hold("the product says its slice, its samples, its source and its reduction",
                 header["meta"] == {"cadence": CADENCE, "slice": SLICE, "samples": ret["samples"],
                                    "source": ret["source"]} and header["reduction"] == ret["reduce"]
                 and len(kept["product"]) <= header["limit"] and len(tables["planted"]) == ret["planted"],
                 header["meta"])
            hold("the judge gives the answer again from the product kept",
                 reading.said(code["judge"].judge(header, tables)) == {k: ret[k] for k in reading.said(
                     code["judge"].judge(header, tables))})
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
