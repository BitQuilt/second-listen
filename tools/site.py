"""Builds what the site serves from the rest of the repository: the code as one archive, the name of its step, the
join page's words and the bands the pages label.

    python3 tools/site.py [--dirty]

It writes, under site/:

    second-listen.tar.gz    what a machine needs to read slices and take closer looks: the README, the join page, the
                            licence, the manifest, and slice/, search/ and look/. The checks a better search is held
                            to, a hundred megabytes of recordings, are in the repository and not here.
    data/step.json          the name of the step this archive holds, each of its files with its size and hash, and the
                            commit the archive was built from
    data/bands.json         look/bands.json, the bands of known transmitters the pages label
    join.template.txt       JOIN.txt, which the site's join route fills with the addresses and with what is open now

The archive is the same bytes whenever it is built from the same files: names in order, no owner, no time. It is
built from a clean tree, so that what the site serves is a commit of the repository; --dirty builds from the tree as
it stands, for trying the site before a commit.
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SITE = os.path.join(ROOT, "site")
sys.path.insert(0, os.path.join(ROOT, "slice"))
import run  # noqa: E402

WHOLE = ("README.md", "JOIN.txt", "LICENSE", "MANIFEST.json")
FOLDERS = ("slice", "search", "look")
KEPT = (".py", ".json")


def names():
    """The files the archive holds, in order."""
    out = [n for n in WHOLE if os.path.exists(os.path.join(ROOT, n))]
    for folder in FOLDERS:
        for name in sorted(os.listdir(os.path.join(ROOT, folder))):
            if name.endswith(KEPT):
                out.append(f"{folder}/{name}")
    return out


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


def main(argv):
    dirty = git("status", "--porcelain", "--", *WHOLE, *FOLDERS)
    if dirty and "--dirty" not in argv:
        raise SystemExit("the tree has changes not committed, so the archive would be no commit's:\n" + dirty)
    files = names()
    os.makedirs(os.path.join(SITE, "data"), exist_ok=True)
    packed = archive(files)
    with open(os.path.join(SITE, "second-listen.tar.gz"), "wb") as f:
        f.write(packed)
    listed = []
    for name in files:
        with open(os.path.join(ROOT, *name.split("/")), "rb") as f:
            data = f.read()
        listed.append({"name": name, "bytes": len(data), "lines": data.count(b"\n"),
                       "sha256": "sha256:" + hashlib.sha256(data).hexdigest()})
    step = {
        "step": run.step(ROOT),
        "step_files": list(run.STEP_FILES),
        "commit": git("rev-parse", "HEAD") + ("+changes" if dirty else ""),
        "archive": {"bytes": len(packed), "sha256": "sha256:" + hashlib.sha256(packed).hexdigest()},
        "files": listed,
    }
    with open(os.path.join(SITE, "data", "step.json"), "w") as f:
        json.dump(step, f, indent=1)
        f.write("\n")
    shutil.copyfile(os.path.join(ROOT, "look", "bands.json"), os.path.join(SITE, "data", "bands.json"))
    shutil.copyfile(os.path.join(ROOT, "JOIN.txt"), os.path.join(SITE, "join.template.txt"))
    python = [f for f in listed if f["name"].endswith(".py")]
    print(f"the archive: {len(files)} files, {len(packed)} bytes, {sum(f['lines'] for f in python)} lines of Python in "
          f"{len(python)} files; the step is {step['step']}, built from {step['commit']}")


if __name__ == "__main__":
    main(sys.argv[1:])
