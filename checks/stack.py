"""Runs a program of the check with numpy and scipy: the machine's own where it has them, else the ones carried in
checks/packages/, each held to its hash and unpacked into a folder that is taken away after.

    python3 checks/stack.py <program> [its arguments]

A runner's machine is x86-64 Linux with Python 3.13 and neither package. Any other machine without them is told what to
install.
"""
import hashlib
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

PACKAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "packages")


def unpacked(into):
    """The packages carried, unpacked into a folder, or why they are not."""
    if (sys.platform, platform.machine(), sys.version_info[:2]) != ("linux", "x86_64", (3, 13)):
        return "this machine has no numpy or scipy: python3 -m pip install numpy scipy"
    for name, sha256 in json.load(open(os.path.join(PACKAGES, "packages.json"))).items():
        path = os.path.join(PACKAGES, name)
        with open(path, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != sha256:
                return f"checks/packages/{name} is not the bytes packages.json names"
        with zipfile.ZipFile(path) as z:
            z.extractall(into)
    return ""


def main(argv):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if all(importlib.util.find_spec(p) for p in ("numpy", "scipy")):
        return subprocess.run([sys.executable, *argv], env=env).returncode
    into = tempfile.mkdtemp(prefix="check-packages-")
    try:
        why = unpacked(into)
        if why:
            print(json.dumps({"passed": False, "why": why}))
            return 2
        return subprocess.run([sys.executable, *argv], env={**env, "PYTHONPATH": into}).returncode
    finally:
        shutil.rmtree(into, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
