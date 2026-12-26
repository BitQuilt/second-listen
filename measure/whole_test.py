"""Holds measure/whole.json to itself, to the two measurements made before it, and to what is written from it.

    python3 measure/whole_test.py

    itself     every slice once, its counts the counts of its rows, its deaf slices the ones its own rule makes deaf,
               and each slice's own word on that the same
    before     measure/band.json and measure/stretch.json, 69 slices between them: the same two products by name, and
               for every planted line of each search the same fate; and the whole band's share inside every interval
               of the sample's
    written    measure/README.md: the table of the sample, the table under "The whole band, slice by slice", its table
               of deaf slices, and the sentences here made from the file, word for word
    page       site/index.html: the numbers its account of the whole band gives

Prints one line of JSON, with what is not written as the file has it, and ends with 0 where all of it holds. Nothing
is read but the repository.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import band  # noqa: E402
import inject  # noqa: E402
import limits  # noqa: E402
import whole  # noqa: E402

SAMPLE, WHOLE = "## Across the whole band", "## The whole band, slice by slice"
WORDS = {5: "Five", 36: "Thirty-six"}  # the counts written out
SLOW = [i for i, (_s, d) in enumerate(inject.LADDER) if d <= band.SLOW]
SURE = [i for i in SLOW if inject.LADDER[i][0] == band.SURE]
HALF = 2 ** 20 * limits.CHANNEL_HZ / 2e6  # MHz, half a slice


def kept(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def text_of(*names):
    with open(os.path.join(ROOT, *names), encoding="utf-8") as f:
        return f.read()


def itself(got):
    per = got["per_slice"]
    counts = {}
    for i, (s, d) in enumerate(inject.LADDER):
        counts.setdefault(f"{d:g} Hz/s", {})[f"{s:g}"] = sum(p["lines"][i] == "e" for p in per)
    quick = {f"{s:g}": sum(p["fast"][i] == "e" for p in per) for i, s in enumerate(inject.STRENGTHS)}
    deaf = [p["slice"] for p in per if not any(p["lines"][i] == "e" for i in SURE)]
    return ([p["slice"] for p in per] == list(range(whole.SLICES)) and counts == got["found"]
            and quick == got["fast_found"] and len(deaf) == got["deaf"] and whole.runs(deaf) == got["deaf_runs"]
            and deaf == [p["slice"] for p in per if p["deaf"]]
            and all(sum(p[k] for p in per) == got[k] for k in ("hits", "fast_unjudged", "fast_alone"))
            and sum(p["events"] + p["fast_events"] for p in per) == got["events"])


def before(got, name):
    """The slices of an earlier measurement whose products or fates are not the ones here."""
    held, rows, wrong = kept(name), {p["slice"]: p for p in got["per_slice"]}, set()
    place = {line: i for i, line in enumerate(inject.LADDER)}
    for n, was in held["per_slice"].items():
        now = rows[int(n)]
        if (was["product"], was["fast_product"], was["deaf"]) != (now["product"], now["fast_product"], now["deaf"]):
            wrong.add(int(n))
    for line in held["planted"]:
        i = place[(line["strength"], line["drift_hz_s"])]
        if rows[line["slice"]]["lines"][i] != whole.FATES[line["fate"]]:
            wrong.add(line["slice"])
    for line in held["fast_planted"]:
        if line["drift_hz_s"] == whole.QUICK:
            i = inject.STRENGTHS.index(line["strength"])
            if rows[line["slice"]]["fast"][i] != whole.FATES[line["fate"]]:
                wrong.add(line["slice"])
    return sorted(wrong)


def borne_out(got):
    """Whether every interval of the sample holds the whole band's share."""
    held, of = kept("band.json"), got["slices"]
    shares = [(held["deaf"]["interval_95"], got["deaf"] / of)]
    for s in inject.STRENGTHS:
        slow = sum(got["found"][f"{d:g} Hz/s"][f"{s:g}"] for d in inject.DRIFTS_HZ_S if d <= band.SLOW)
        shares += [(held["live"]["up to 0.2 Hz/s"][f"{s:g}"]["interval_95"], slow / (2 * of)),
                   (held["live"]["0.45 Hz/s"][f"{s:g}"]["interval_95"], got["found"]["0.45 Hz/s"][f"{s:g}"] / of),
                   (held["fast"]["1.5 Hz/s"][f"{s:g}"]["interval_95"], got["fast_found"][f"{s:g}"] / of)]
    return all(low <= share <= high for (low, high), share in shares)


def table(part, first):
    """The cells of the rows of a part's table that begins with a heading, without the heading."""
    lines = part.splitlines()
    at = next((i for i, line in enumerate(lines) if line.startswith(first)), None)
    rows = []
    for line in lines[at + 2:] if at is not None else []:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


def numbers(cell):
    """`241, 243 to 245` as pairs: [(241, 241), (243, 245)]."""
    return [(int(a), int(b or a)) for a, b in re.findall(r"(\d+)(?: to (\d+))?", cell)]


def edges(per, a, b):
    """Slices a to b in MHz, from the higher end down, as the documents round them."""
    return round(per[a]["mhz"] + HALF), round(per[b]["mhz"] - HALF)


def sentences(got):
    """What the document and the front page say of the count, each made from the file."""
    per, of = got["per_slice"], got["slices"]
    back = sum(p["lines"][i] == "e" for p in per for i in SLOW if inject.LADDER[i][0] == 14.0)
    deaf, lost = [p for p in per if p["deaf"]], got["deaf_lost"]
    weaker = sum(any(p["lines"][i] == "e" for i in SLOW) for p in deaf)
    nothing = sum("e" not in p["lines"] + p["fast"] and not p["fast_alone"] for p in deaf)
    with open(os.path.join(ROOT, "look", "bands.json"), encoding="utf-8") as f:
        bands = [(b["low_mhz"], b["high_mhz"]) for b in json.load(f)["bands"] if b["kind"] == "transmitters"]
    touch = {p["slice"] for p in per if any(a < p["mhz"] + HALF and b > p["mhz"] - HALF for a, b in bands)}
    (low, high), (stop, go) = limits.MADE_FOR_MHZ, limits.FILTERED_MHZ
    less = sum(not low <= p["mhz"] <= high or stop <= p["mhz"] <= go for p in per)
    full = sorted(((p["fast_unjudged"], p["slice"]) for p in per if p["fast_unjudged"]), reverse=True)
    rest = full[4:]
    document = [
        f"Up to 0.2 Hz/s {back} of {2 * of} lines of strength 14 came back, {100 * back / (2 * of):.0f} in 100",
        f"In {got['ended']} slices at least one search's list ended early, and {got['not_followed']} lines that came",
        f"gave back {got['fast_alone']} lines at 0.45 Hz/s that the three others did not",
        f"{WORDS[got['deaf']]} of the slices are deaf, 1 in {of / got['deaf']:.0f},",
        f"In them {2 * got['deaf']} lines of strength 40 up to 0.2 Hz/s were lost. {lost['crowded']} were found and",
        f"{lost['not_followed']} came back from their own piece",
        f"{lost['faint']} were too faint to be a hit. In {weaker} of the {got['deaf']} a weaker slow line came back, "
        f"and {nothing} gave back nothing to any search",
        f"All {got['deaf']} touch a band" if all(p["slice"] in touch for p in deaf) else "not every deaf slice does",
        f"So do {len(touch) - got['deaf']} of the {of - got['deaf']} that hear",
        f"{less} slices have their middle in the filter or past those ends",
        f"The readings hold {got['hits']:,} hits of the live searches, and two events",
        f"{got['fast_unjudged']:,} of its hits are unjudged",
        f"{full[0][0]:,} are in slice {full[0][1]}, " + ", ".join(f"{k} in {n}" for k, n in full[1:4])
        + f", and {sum(k for k, _n in rest)} in "]
    page = [f"gave back {back} of the {2 * of}", f"In {got['deaf']} of the slices neither of the two strongest",
            f"In {less} the telescope itself hears less"]
    may = [f"{back} of {2 * of} lines of strength 14 up to 0.2 Hz/s come back",
           f"{got['fast_found']['40']} of {of} of strength 40 at 1.5 Hz/s",
           f"{WORDS[got['deaf']]} of the {of} are deaf", f"in {less} slices a filter"]
    return document, page, may


def written(got):
    """What the document and the page say that the files do not, or do not say that they do."""
    text, per, wrong = text_of("measure", "README.md"), got["per_slice"], []
    part = text.split(WHOLE)[1].split("\n## ")[0]
    said = [[int(x) for x in row[1:]] for row in table(part, "| Search, drift |")]
    want = [[row[f"{s:g}"] for s in inject.STRENGTHS] for row in got["found"].values()][:3]
    if said != want + [[got["fast_found"][f"{s:g}"] for s in inject.STRENGTHS]]:
        wrong.append("the table of counts")
    rows = table(part, "| Slices | MHz |")
    slices = [pair for row in rows for pair in numbers(row[0])]
    if whole.runs(sorted(n for a, b in slices for n in range(a, b + 1))) != got["deaf_runs"]:
        wrong.append("the table of deaf slices")
    for row in rows:  # each run with its own edges, or a row's runs as one stretch from the first to the last
        runs = numbers(row[0])
        ends = [edges(per, a, b) for a, b in whole.runs([n for a, b in runs for n in range(a, b + 1)])]
        if numbers(row[1]) not in (ends, [(ends[0][0], ends[-1][1])]):
            wrong.append(f"the edges of {row[0]}: {ends}")
    held = kept("band.json")
    first = text.split(SAMPLE)[1].split("\n## ")[0]
    for row, name, search in zip(table(first, "| Search, drift |"), ("up to 0.2 Hz/s", "0.45 Hz/s", "1.5 Hz/s"),
                                 ("live", "live", "fast")):
        cells = [held[search][name][f"{s:g}"] for s in inject.STRENGTHS[2:]]
        if row[1:] != ["{}/{} ({:.2f}-{:.2f})".format(c["found"], c["of"], *c["interval_95"]) for c in cells]:
            wrong.append(f"the sample's row {row[0]}")
    document, page, may = sentences(got)
    plain = " ".join(part.split())
    wrong += [f"README: {x}" for x in document if x not in plain]
    plain = " ".join(text.split("## What may be said")[1].split())
    wrong += [f"README, what may be said: {x}" for x in may if x not in plain]
    plain = " ".join(re.sub(r"<[^>]*>", "", text_of("site", "index.html")).split())
    return wrong + [f"front page: {x}" for x in page if x not in plain]


def main():
    got = kept("whole.json")
    said = {"test": "measure/whole", "itself": itself(got), "band_differs": before(got, "band.json"),
            "stretch_differs": before(got, "stretch.json"), "borne_out": borne_out(got), "not_as_written": written(got)}
    said["ok"] = (said["itself"] and said["borne_out"]
                  and not (said["band_differs"] or said["stretch_differs"] or said["not_as_written"]))
    print(json.dumps(said))
    return 0 if said["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
