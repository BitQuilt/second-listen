"""Holds what the join page has a machine download to what was checked.

    python3 tools/join_test.py

Every word in braces in JOIN.txt is one site/api/join.js fills. The executable comes from one named release and not from
the latest, with a hash for each platform's file. The archive is written down and hashed before it is unpacked, and is
not piped into tar. The Python packages are the versions the public check installs, in JOIN.txt and in README.md alike.
Prints a line of JSON for each and one for the whole, and ends with 1 where one is not held. It reads the repository's
files and no network, so it does not say that a hash is the release's: GitHub's own record of the release does.
"""
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PLATFORMS = ("quilt-darwin-arm64", "quilt-darwin-x64", "quilt-linux-x64", "quilt-linux-arm64", "quilt-win32-x64.exe")
PACKAGES = ("numpy", "scipy", "h5py", "hdf5plugin")


def read(*name):
    with open(os.path.join(ROOT, *name), encoding="utf-8") as f:
        return f.read()


def pinned(text):
    """Each package's versions as the text pins them."""
    return {p: sorted(set(re.findall(rf"\b{p}==([0-9.]+[0-9])", text))) for p in PACKAGES}


def main():
    failed = []

    def hold(what, held, said=None):
        print(json.dumps({"held": bool(held), "what": what, **({} if held else {"said": said})}))
        if not held:
            failed.append(what)

    join, page, check = read("JOIN.txt"), read("site", "api", "join.js"), read(".github", "workflows", "check.yml")
    cfg = json.loads(read("site", "config.json"))
    asked = set(re.findall(r"\{([A-Z_0-9]+)\}", join))
    filled = set(re.findall(r"^    ([A-Z_0-9]+):", page, re.M))
    hold("every word in braces is filled", asked <= filled, sorted(asked - filled))
    pattern = re.search(r"template\.replace\(/\\\{\((.+?)\)\\\}/g", page)
    hold("the page's own pattern reads each of them",
         pattern and all(re.fullmatch(pattern.group(1), w) for w in asked), pattern and pattern.group(1))
    fixed = re.search(r"/releases/download/v\d+\.\d+\.\d+$", cfg["releases"])
    hold("the release is a fixed one", fixed, cfg["releases"])
    hold("each platform's file has a hash",
         tuple(cfg["quilt"]) == PLATFORMS
         and all(re.fullmatch(r"sha256:[0-9a-f]{64}", h) for h in cfg["quilt"].values())
         and len(set(cfg["quilt"].values())) == len(PLATFORMS), cfg["quilt"])
    hold("the page gives the hashes", {"QUILT", "ARCHIVE_HASH", "COMMIT"} <= asked, sorted(asked))
    hold("nothing downloaded is piped into a program", not re.search(r"curl[^`\n]*\|", join))
    checked = pinned(check)
    hold("the check pins one version of each package", all(len(v) == 1 for v in checked.values()), checked)
    for name in ("JOIN.txt", "README.md"):
        hold(f"{name} names the versions the check runs", pinned(read(name)) == checked, pinned(read(name)))
    print(json.dumps({"passed": not failed, "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
