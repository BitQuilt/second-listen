"""Holds the pattern of better searches (tools/searches.py) and the owner's hidden tests (tools/hidden.py) to the check.

    python3 tools/searches_test.py

Each piece names a check that is in the repository and a program, and the image that has the Python the check's own
packages are for. Its brief says the numbers checks/run_check.py holds a search to, and carries no markup, which a
tracker's door refuses. A hidden test runs the same check, from a seed the check reads out of it.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "checks"))
import run_check  # noqa: E402


def main():
    failed = []

    def hold(what, ok):
        print(json.dumps({"held": bool(ok), "what": what}))
        if not ok:
            failed.append(what)

    done = subprocess.run([sys.executable, os.path.join(HERE, "searches.py"), "https://example.org/repository", "c0"],
                          capture_output=True, text=True, check=True)
    pieces = json.loads(done.stdout)["pieces"]
    carried = json.load(open(os.path.join(ROOT, "checks", "packages", "packages.json")))
    for kind in run_check.KINDS:
        piece, brief = pieces[kind], pieces[kind]["brief"]
        file = piece["check"]["file"]
        hold(f"{kind}: its check is in the repository", os.path.exists(os.path.join(ROOT, *file.split("/"))))
        hold(f"{kind}: its image has the Python the packages are for", piece["check"]["image"] == "python3.13"
             and all("-cp313-" in name for name in carried))
        hold(f"{kind}: its brief says the bar", f"at least {run_check.MARGIN} lines more" in brief
             and f"less {run_check.SLACK}," in brief and f"has {run_check.SECONDS} seconds" in brief)
        hold(f"{kind}: its brief carries no markup", not re.search(r"[<>`*\[\]]|https?:", brief))
        hold(f"{kind}: its brief leaves nothing unsaid", set(re.findall(r"\{([^}]*)\}", brief)) == {
            "rec.name", "rec.keeper", "rec.sha256"})
    inside = subprocess.run([sys.executable, os.path.join(HERE, "hidden.py"), os.path.join(ROOT, "hidden")],
                            capture_output=True)
    hold("a hidden test is not made inside the repository",
         inside.returncode == 2 and not os.path.exists(os.path.join(ROOT, "hidden")))
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([sys.executable, os.path.join(HERE, "hidden.py"), folder], capture_output=True, check=True)
        tests, seeds = json.load(open(os.path.join(folder, "tests.json"))), set()
        for kind in run_check.KINDS:
            text = open(tests[kind]["from"]).read()
            seeds.add(re.search(r"\bseed (\d+)", text).group(1))
            hold(f"{kind}: its hidden test runs the same check", tests[kind]["file"] == f"checks/hidden-{kind}"
                 and f'stack.py" "$(dirname "$0")/run_check.py" {kind} --kept "$0"' in text)
        hold("each hidden test has a seed of its own", len(seeds) == len(run_check.KINDS))
    print(json.dumps({"passed": not failed, "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
