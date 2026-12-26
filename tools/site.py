"""Builds what the site serves from the rest of the repository: the code as one archive, the names of the code in it,
the join page's words, the bands the pages label and what a planted line's strength stands for.

    python3 tools/site.py [--dirty] [--check]

It writes, under site/:

    second-listen.tar.gz    what a machine needs to read slices and take closer looks: the README, the join page, the
                            licence, the manifest, and slice/, search/ and look/; and what the new reading needs
                            beside them: reading.py, the files its reduction and its judge are named by, the files its
                            fast reduction and its fast judge are named by, the file that reads a slice with its
                            source, known/products.json, known/fast.json, and the two windows of checks/real its self
                            test reduces. The two windows are nearly all of the archive's
                            size. The rest of the checks a better search is held to, a hundred megabytes of
                            recordings, are in the repository and not here, and so are the tests, the audit and the
                            measures.
    data/step.json          the name of the step this archive holds, the names of its reduction and its judge and of
                            its fast reduction and its fast judge, each of its files with its size and hash, and the
                            commit the archive was built from
    data/bands.json         look/bands.json, the bands of known transmitters the pages label
    data/limits.json        measure/limits.py's conversion for the planted lines' six strengths: the flux and the
                            transmitter's power each stands for at each star the file knows, with what is assumed
    data/heard.json         measure/whole.json as the page of what the search can hear reads it
    join.template.txt       JOIN.txt, which the site's join route fills with the addresses and with what is open now

The archive is the same bytes whenever it is built from the same files: names in order, no owner, no time. It is
built from a clean tree, so that what the site serves is a commit of the repository; --dirty builds from the tree as
it stands, for trying the site before a commit.

The names of the reductions and the judges are reading.py's own, so this runs in a Python that can make a reading:
numpy 2 or later and scipy. It refuses where known/products.json or known/fast.json was written for another
reduction or judge than the tree holds, since a copy made from such an archive would fail its own self test; with
--dirty it says so and builds all the same.

--check then unpacks the archive it wrote into a folder of its own and runs, in that copy and with this Python,
`reading.py --selftest`, `reading.py --name` and `slice/run.py --step`, and holds what they print to data/step.json.
`files()` gives the archive's list of files without building it.
It prints one line of JSON and ends non-zero where the copy fails. It takes about half a minute.
"""
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SITE = os.path.join(ROOT, "site")
sys.path.insert(0, os.path.join(ROOT, "slice"))
sys.path.insert(0, os.path.join(ROOT, "measure"))
sys.path.insert(0, ROOT)
import limits  # noqa: E402
import reading  # noqa: E402
import run  # noqa: E402

WHOLE = ("README.md", "JOIN.txt", "LICENSE", "MANIFEST.json")
FOLDERS = ("slice", "search", "look")
KEPT = (".py", ".json")
# What the new reading loads that the reduction's and the judge's names do not cover: the command itself and the
# file that reads a slice and makes its source.
READING = ("reading.py", "read/source.py")
JUDGE_FILES = ("judge/judge.py",)  # judge/judge.py names itself by its own bytes
FAST_JUDGE_FILES = ("judge/fast_judge.py",)  # and judge/fast_judge.py by its own
TEXT = (".py", ".json", ".md", ".txt")
# The stars measure/limits.py holds a distance for, by the name a problem's rows give the target.
LIMIT_STARS = {"HIP17147": {"also": "HD 22879", "distance_pc": limits.DISTANCE_PC, "parallax_mas": limits.PARALLAX_MAS}}


def names():
    """The files the archive holds, in order: what it held before the new reading, then what the new reading adds."""
    out = [n for n in WHOLE if os.path.exists(os.path.join(ROOT, n))]
    for folder in FOLDERS:
        for name in sorted(os.listdir(os.path.join(ROOT, folder))):
            if name.endswith(KEPT):
                out.append(f"{folder}/{name}")
    for name in reading_files():
        if name not in out:  # reading.py and read/source.py are both the reading's and in the reduction's name
            out.append(name)
    return out


def reading_files():
    """What the new reading needs beside the live step's files: the command, the files its reductions and its judges
    are named by, the read, the known answers of its self test and the two windows the self test reduces."""
    code = reading.loaded()
    reduce_files = [*code["reduce"].NAME_FILES, *code["fast_reduce"].NAME_FILES]
    reduce_files = [n for i, n in enumerate(reduce_files) if n not in reduce_files[:i]]
    known = [os.path.relpath(path, ROOT).replace(os.sep, "/") for path in (reading.KNOWN, reading.KNOWN_FAST)]
    windows = os.path.relpath(reading.WINDOWS, ROOT).replace(os.sep, "/")
    return [*READING, *reduce_files, *JUDGE_FILES, *FAST_JUDGE_FILES, *known,
            *(f"{windows}/{name}" for name in reading.TESTED)]


def files():
    """The archive's files, in order, as `names` lists them: what a check of the archive's list reads."""
    return names()


def known_for(names_now):
    """What to say where known/products.json or known/fast.json is not this tree's, or None: a copy would fail its own
    self test."""
    for path, fields in ((reading.KNOWN, ("reduce", "judge")), (reading.KNOWN_FAST, ("fast_reduce", "fast_judge"))):
        word = "known/" + os.path.basename(path)
        with open(path, encoding="utf-8") as f:
            known = json.load(f)
        unlike = [k for k in fields if known.get(k) != names_now[k]]
        listed = [w["file"] for w in known.get("windows", [])]
        if unlike:
            return (f"{word} was written for another {' and '.join(unlike)} than this tree holds, so a copy made from "
                    "this archive would fail its own self test: python3 reading.py --write-known writes it again, "
                    "where the Pythons were shown to agree")
        if sorted(listed) != sorted(reading.TESTED):
            return f"{word} names other windows than reading.py's self test reads, so the archive lacks one"
    return None


def limits_page():
    """measure/limits.py's conversion, as the pages read it: for each star it knows, each strength's flux and the
    power a transmitter there radiates, equally all ways, to give a line of that strength."""
    stars = {}
    for target, star in LIMIT_STARS.items():
        stars[target] = {
            "also": star["also"], "parallax_mas": star["parallax_mas"], "distance_pc": round(star["distance_pc"], 2),
            "limits": [{"strength": s, "flux_w_m2": float(f"{limits.flux(s):.4g}"),
                        "power_w": float(f"{limits.power(s, star['distance_pc']):.4g}")} for s in limits.STRENGTHS]}
    return {
        "what": "What a planted line's strength stands for, from measure/limits.py, which says every assumption: "
                "the flux of a narrow line of that strength in one scan, and the power a transmitter at the star "
                "radiates, equally in every direction, to give it.",
        "strengths": list(limits.STRENGTHS),
        "sefd_jy": limits.SEFD_JY,
        "sefd_is": "nominal, not calibrated",
        "polarisations": limits.POLARISATIONS,
        "channel_hz": limits.CHANNEL_HZ,
        "seconds": round(limits.SECONDS, 2),
        "power_is": "radiated equally all ways (EIRP)",
        "stars": stars,
    }


def heard_page():
    """measure/whole.json as the page of what the search can hear reads it. For each slice: its middle frequency and,
    for each drift, which strengths came back, faintest first, a 1 for each that did. Then the counts, and the deaf
    slices: how many, what became of their strongest slow lines, how many of them and of the rest touch a band of
    transmitters, and their runs, neighbours in the list together where they touch the same bands. A drift of the fast
    search is its own. `receiver` says where the telescope hears less than it is made to, and how many slices lie
    there by their middles."""
    with open(os.path.join(ROOT, "measure", "whole.json")) as f:
        whole = json.load(f)
    with open(os.path.join(ROOT, "look", "bands.json")) as f:
        bands = [b for b in json.load(f)["bands"] if b["kind"] == "transmitters"]
    strengths, drifts, per = whole["strengths"], whole["drifts_hz_s"], whole["per_slice"]
    width = 2 ** 20 * limits.CHANNEL_HZ / 1e6
    quick = drifts.index(1.5)

    def back(p, k):
        """What came back at drift k, faintest first: the ladder goes strength by strength, each drift in turn."""
        return "".join("1" if x == "e" else "0" for x in (p["fast"] if k == quick else p["lines"][k::len(drifts)]))

    def touched(a, b):
        """The transmitters whose bands slices a to b touch. The aircraft's name in the list goes on to say where
        its transponders are, which is not here."""
        high, low = per[a]["mhz"] + width / 2, per[b]["mhz"] - width / 2
        return [x["name"].split(", with transponders")[0] for x in bands
                if x["low_mhz"] < high and x["high_mhz"] > low]

    rows = []
    for a, b in whole["deaf_runs"]:
        run_of = {"from": a, "to": b, "high_mhz": round(per[a]["mhz"] + width / 2),
                  "low_mhz": round(per[b]["mhz"] - width / 2)}
        if rows and rows[-1]["bands"] == touched(a, b):
            rows[-1]["runs"].append(run_of)
        else:
            rows.append({"runs": [run_of], "bands": touched(a, b)})
    made, held = limits.MADE_FOR_MHZ, limits.FILTERED_MHZ
    less = sum(not made[0] <= p["mhz"] <= made[1] or held[0] <= p["mhz"] <= held[1] for p in per)
    slow = [i for i in range(len(strengths) * len(drifts)) if drifts[i % len(drifts)] <= 0.2]
    star = LIMIT_STARS["HIP17147"]
    return {
        "what": "What came back of the lines planted in every slice of hip17147-a, from measure/whole.json.",
        "strengths": strengths, "drifts_hz_s": drifts, "slice_mhz": round(width, 4),
        "found": [[whole["fast_found"][f"{s:g}"] if k == quick else whole["found"][f"{d:g} Hz/s"][f"{s:g}"]
                   for s in strengths] for k, d in enumerate(drifts)],
        "deaf": {
            "slices": whole["deaf"], "lost": whole["deaf_lost"], "rows": rows,
            "weaker": sum(p["deaf"] and any(p["lines"][i] == "e" for i in slow) for p in per),
            "touch": [sum(p["deaf"] and bool(touched(p["slice"], p["slice"])) for p in per),
                      sum(not p["deaf"] and bool(touched(p["slice"], p["slice"])) for p in per)],
        },
        "receiver": {"made_for_mhz": made, "filtered_mhz": held, "slices": less},
        "distance_ly": round(star["distance_pc"] * 3.26156),
        "watts": {"strength": 14, "watts": float(f"{limits.power(14.0, star['distance_pc']):.2g}")},
        "slices": [[p["mhz"], [back(p, k) for k in range(len(drifts))]] for p in per],
    }


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, check=True).stdout.strip()


def archive(files):
    """The archive's bytes: each file under second-listen/, with no owner and no time."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in files:
            with open(os.path.join(ROOT, *name.split("/")), "rb") as f:
                data = f.read()
            info = tarfile.TarInfo(f"second-listen/{name}")
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            tar.addfile(info, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0, filename="") as z:
        z.write(raw.getvalue())
    return out.getvalue()


def check(packed, step):
    """A copy unpacked from the archive, held to what data/step.json says of it: its self test passes and its three
    names are the ones said. One line of JSON, and 0 where it holds."""
    out = {"archive_bytes": len(packed), "files": len(step["files"])}
    with tempfile.TemporaryDirectory() as folder:
        # Each file is written by its own name from the list, so nothing in the archive chooses where it lands.
        with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as tar:
            for f in step["files"]:
                path = os.path.join(folder, "second-listen", *f["name"].split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as to:
                    to.write(tar.extractfile("second-listen/" + f["name"]).read())
        copy = os.path.join(folder, "second-listen")

        def ran(*args):
            r = subprocess.run([sys.executable, "-I", *args], cwd=copy, capture_output=True, text=True)
            return r.returncode, r.stdout.strip(), r.stderr.strip()[-300:]

        code, said, err = ran("reading.py", "--selftest")
        out["selftest"] = json.loads(said) if said.startswith("{") else {"passed": False, "why": err}
        code, said, err = ran("reading.py", "--name")
        out["names"] = json.loads(said) if code == 0 and said.startswith("{") else {"why": err}
        code, said, err = ran("slice/run.py", "--step")
        out["step"] = said if code == 0 else err
    out["passed"] = bool(out["selftest"].get("passed") is True and out["step"] == step["step"]
                         and out["names"] == {k: step[k] for k in reading.NAMES})
    print(json.dumps(out))
    return 0 if out["passed"] else 1


def main(argv):
    code = reading.loaded()
    with_names = reading.names()
    if list(limits.STRENGTHS) != [float(s) for s in code["inject"].STRENGTHS]:
        raise SystemExit("measure/limits.py's strengths are not reduce/inject.py's ladder, so the page would name "
                         "strengths no line was planted at")
    files = names()
    tracked = [*WHOLE, *FOLDERS, *reading_files(), "measure/limits.py", "measure/whole.json"]
    dirty = git("status", "--porcelain", "--", *tracked)
    if dirty and "--dirty" not in argv:
        raise SystemExit("the tree has changes not committed, so the archive would be no commit's:\n" + dirty)
    stale = known_for(with_names)
    if stale and "--dirty" not in argv:
        raise SystemExit(stale)
    if stale:
        sys.stderr.write(stale + "\n")
    os.makedirs(os.path.join(SITE, "data"), exist_ok=True)
    packed = archive(files)
    with open(os.path.join(SITE, "second-listen.tar.gz"), "wb") as f:
        f.write(packed)
    listed = []
    for name in files:
        with open(os.path.join(ROOT, *name.split("/")), "rb") as f:
            data = f.read()
        listed.append({"name": name, "bytes": len(data), "lines": data.count(b"\n") if name.endswith(TEXT) else 0,
                       "sha256": "sha256:" + hashlib.sha256(data).hexdigest()})
    step = {
        "step": run.step(ROOT),
        "step_files": list(run.STEP_FILES),
        "reduce": with_names["reduce"],
        "reduce_files": list(code["reduce"].NAME_FILES),
        "judge": with_names["judge"],
        "judge_files": list(JUDGE_FILES),
        "fast_reduce": with_names["fast_reduce"],
        "fast_reduce_files": list(code["fast_reduce"].NAME_FILES),
        "fast_judge": with_names["fast_judge"],
        "fast_judge_files": list(FAST_JUDGE_FILES),
        "selftest": {"known": os.path.relpath(reading.KNOWN, ROOT).replace(os.sep, "/"),
                     "known_fast": os.path.relpath(reading.KNOWN_FAST, ROOT).replace(os.sep, "/"),
                     "windows": [f for f in files if f.startswith("checks/real/")]},
        "commit": git("rev-parse", "HEAD") + ("+changes" if dirty else ""),
        "archive": {"bytes": len(packed), "sha256": "sha256:" + hashlib.sha256(packed).hexdigest()},
        "files": listed,
    }
    with open(os.path.join(SITE, "data", "step.json"), "w") as f:
        json.dump(step, f, indent=1)
        f.write("\n")
    shutil.copyfile(os.path.join(ROOT, "look", "bands.json"), os.path.join(SITE, "data", "bands.json"))
    shutil.copyfile(os.path.join(ROOT, "JOIN.txt"), os.path.join(SITE, "join.template.txt"))
    with open(os.path.join(SITE, "data", "limits.json"), "w") as f:
        json.dump(limits_page(), f, indent=1)
        f.write("\n")
    with open(os.path.join(SITE, "data", "heard.json"), "w") as f:
        json.dump(heard_page(), f, separators=(",", ":"))
        f.write("\n")
    python = [f for f in listed if f["name"].endswith(".py")]
    windows = sum(f["bytes"] for f in listed if f["name"].startswith("checks/real/"))
    say = sys.stderr.write if "--check" in argv else sys.stdout.write
    say(f"the archive: {len(files)} files, {len(packed)} bytes, {windows} of them the self test's windows before "
        f"packing, {sum(f['lines'] for f in python)} lines of Python in {len(python)} files; the step is "
        f"{step['step']}, the reduction {step['reduce']}, the judge {step['judge']}, the fast reduction "
        f"{step['fast_reduce']}, the fast judge {step['fast_judge']}, built from {step['commit']}\n")
    return check(packed, step) if "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
