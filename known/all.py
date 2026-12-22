"""Runs every test of the reduction, the judgment, the reading of the archive, the audit, the tools and the measures
that needs no network, and says which failed.

    python3 known/all.py           runs each and ends with 0 where none failed
    python3 known/all.py --list    prints the tests it would run and the ones it leaves out, and runs none

The tests are the files matching <folder>/*_test.py for each folder in FOLDERS, in the order of their names.
Each is a program of its own that ends with 0 where it passed, and is run as one, with the Python this was started
with, from the repository's folder and with no arguments. A test that needs the network, or a copy of the archive,
says so by a line of its own, `NETWORK = True`, and is left out here: the check that runs on every push reads
nothing from anywhere but the repository. A test that runs longer than MOST_S seconds is stopped and counted failed.

It prints a line for each test as it ends, with how long it took, then one line of JSON with the names of the ones
that passed, failed and were left out.
"""
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
FOLDERS = ("reduce", "judge", "read", "audit", "tools", "measure", "checks")
MOST_S = 1500  # the longest test took 326 s on a laptop when this was written, and a hosted runner is slower
SAYS_NETWORK = re.compile(r"^NETWORK\s*=\s*True\b")


def needs_network(path):
    """Whether a test says, by a line of its own that starts at the margin, that it needs the network."""
    with open(path, encoding="utf-8") as f:
        return any(SAYS_NETWORK.match(line) for line in f)


def listed():
    """The tests to run and the ones left out, each as its path from the repository's folder with forward slashes."""
    run, left = [], []
    for folder in FOLDERS:
        for path in sorted(glob.glob(os.path.join(ROOT, folder, "*_test.py"))):
            name = folder + "/" + os.path.basename(path)
            (left if needs_network(path) else run).append(name)
    return run, left


def main(argv):
    run, left = listed()
    if argv == ["--list"]:
        print(json.dumps({"run": run, "left_out_for_the_network": left}))
        return 0
    passed, failed = [], []
    for name in run:
        t = time.time()
        try:
            done = subprocess.run([sys.executable, os.path.join(ROOT, *name.split("/"))], cwd=ROOT, timeout=MOST_S,
                                  capture_output=True, text=True, errors="replace")
            code, out = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as e:
            code, out = "stopped", f"stopped after {MOST_S} s\n" + str(e.stdout or "")[-2000:]
        took = round(time.time() - t, 1)
        if code == 0:
            passed.append(name)
            print(f"passed  {name}  {took} s", flush=True)
        else:
            failed.append(name)
            print(f"FAILED  {name}  {took} s  (ended with {code})", flush=True)
            print("\n".join("    " + line for line in out.strip().splitlines()[-40:]), flush=True)
    print(json.dumps({"passed": passed, "failed": failed, "left_out_for_the_network": left}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
