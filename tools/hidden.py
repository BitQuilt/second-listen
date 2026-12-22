"""Makes the owner's hidden tests for the problem of better searches: for each kind, the same check as ./checks/<kind>
from a seed nobody has seen, as a file kept outside the repository, and the list `quilt tests commit` takes.

    python3 tools/hidden.py <folder outside the repository> [--kinds steady,curved,blinking]

Each test is a file the runner lays over the tree at checks/hidden-<kind> once a patch makes the square: it reads its
own seed and is taken out of the tree before the search runs (checks/run_check.py, --kept). The folder gets the files
and tests.json; then `quilt tests commit <problem> <folder>/tests.json` commits to them blind, and
`quilt tests reveal` reveals each once its patch makes the square. The seeds are the test: the folder is never pushed
or published.
"""
import json
import os
import secrets
import sys

KINDS = ("steady", "curved", "blinking")


def main(argv):
    folder = os.path.abspath(argv[0])
    kinds = argv[argv.index("--kinds") + 1].split(",") if "--kinds" in argv else list(KINDS)
    here = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    if os.path.normcase(os.path.join(folder, "")).startswith(os.path.normcase(os.path.join(here, ""))):
        print("the hidden tests are kept outside the repository", file=sys.stderr)
        return 2
    os.makedirs(folder, exist_ok=True)
    tests = {}
    for k in kinds:
        seed = secrets.randbelow(2**48)
        path = os.path.join(folder, f"hidden-{k}")
        with open(path, "w") as f:
            f.write(f"#!/bin/sh\n# The owner's hidden test of the {k} piece: the same check, on lines planted from "
                    f"seed {seed}\nexec python3 \"$(dirname \"$0\")/stack.py\" \"$(dirname \"$0\")/run_check.py\" "
                    f"{k} --kept \"$0\"\n")
        os.chmod(path, 0o755)
        tests[k] = {"file": f"checks/hidden-{k}", "from": path}
    with open(os.path.join(folder, "tests.json"), "w") as f:
        json.dump(tests, f, indent=2)
        f.write("\n")
    print(json.dumps({"tests": os.path.join(folder, "tests.json"), "kinds": kinds}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
