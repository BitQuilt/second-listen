"""Holds measure/whole.json to itself, to the two measurements made before it, and to what is written from it.

    python3 measure/whole_test.py

    itself     every slice once, its counts the counts of its rows, its deaf slices the ones its own rule makes deaf
    before     measure/band.json and measure/stretch.json, 72 slices between them: the same two products by name, and
               for every planted line the same fate
    written    the table of measure/README.md under "The whole band, slice by slice" gives these counts and no others

Prints one line of JSON and ends with 0 where all of it holds. Nothing is read but the repository.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import band  # noqa: E402
import inject  # noqa: E402
import whole  # noqa: E402

HEADING = "## The whole band, slice by slice"


def kept(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def itself(got):
    per, ladder = got["per_slice"], inject.LADDER
    counts = {}
    for i, (s, d) in enumerate(ladder):
        counts.setdefault(f"{d:g} Hz/s", {})[f"{s:g}"] = sum(p["lines"][i] == "e" for p in per)
    quick = {f"{s:g}": sum(p["fast"][i] == "e" for p in per) for i, s in enumerate(inject.STRENGTHS)}
    sure = [i for i, (s, d) in enumerate(ladder) if s == band.SURE and d <= band.SLOW]
    deaf = [p["slice"] for p in per if not any(p["lines"][i] == "e" for i in sure)]
    return (sorted(p["slice"] for p in per) == list(range(whole.SLICES)) and counts == got["found"]
            and quick == got["fast_found"] and len(deaf) == got["deaf"] and whole.runs(deaf) == got["deaf_runs"]
            and sum(p["events"] + p["fast_events"] for p in per) == got["events"])


def before(got, name):
    """The slices of an earlier measurement whose products or fates are not the ones here."""
    held, rows, wrong = kept(name), {p["slice"]: p for p in got["per_slice"]}, []
    place = {line: i for i, line in enumerate(inject.LADDER)}
    for n, was in held["per_slice"].items():
        now = rows[int(n)]
        if (was["product"], was["fast_product"]) != (now["product"], now["fast_product"]):
            wrong.append(int(n))
    for line in held["planted"]:
        i = place[(line["strength"], line["drift_hz_s"])]
        if rows[line["slice"]]["lines"][i] != whole.FATES[line["fate"]]:
            wrong.append(line["slice"])
    return sorted(set(wrong))


def written(got):
    """The table's counts, row by row, as (search, drift) and what it says of each strength."""
    with open(os.path.join(HERE, "README.md"), encoding="utf-8") as f:
        text = f.read()
    if HEADING not in text:
        return False
    part = text.split(HEADING)[1].split("\n## ")[0]
    said = [[int(x) for x in re.findall(r"\| *(\d+)(?= *\|)", line)] for line in part.splitlines()
            if line.startswith(("| Live", "| Fast"))]
    want = [[row[f"{s:g}"] for s in inject.STRENGTHS] for row in got["found"].values()][:3]
    return said == want + [[got["fast_found"][f"{s:g}"] for s in inject.STRENGTHS]]


def main():
    got = kept("whole.json")
    said = {"test": "measure/whole", "itself": itself(got), "band_differs": before(got, "band.json"),
            "stretch_differs": before(got, "stretch.json"), "written": written(got)}
    said["ok"] = said["itself"] and said["written"] and not said["band_differs"] and not said["stretch_differs"]
    print(json.dumps(said))
    return 0 if said["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
