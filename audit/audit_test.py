"""Holds the audit to a real slice: a true product agrees wherever it is looked at, and a false one is caught.

    SECOND_LISTEN_ARCHIVE=<a copy of the archive> python3 audit/audit_test.py

It audits slice 186 of the cadence hip17147-a, the slice with the one event, a curved line at channel 481,944. The
product and the source are read from the folder SECOND_LISTEN_AUDIT_KEPT names (186.product and 186.source), or a
folder of the machine's temporary files; where they are missing, or the product is not this copy's reduction's,
the slice is read once (300 MB, read/source.py) and reduced (reduce/reduce.py, some minutes), and both are kept
there for the next run.

What it holds, and prints as one line of JSON, ending with 0 only where all of it is so:

    draws       16 drawn windows agree.
    event       The window of the event's channel in the first scan agrees, and the product has a peak there.
    edges       Windows with a peak on their first or last eight channels agree, and so do their neighbours: a
                peak belongs to the window its channel is in. A peak taken out at a window's edge is caught by its
                own window and not by the neighbour.
    forged      Copies of the product, each looked at in the window that was changed (--at): one peak's value moved
                by one unit in the last place, one peak taken out, one peak made up. Each is caught, and the first
                difference names the table and the channel. Where the table was capped, the peak taken out is
                made good by one made up in another window, as a forger would, so that the table still holds its
                rows; the copy with a row short is refused outright. Slice 186's tables were not capped, so the
                same is done on slice 108's, which were, where 108.product and 108.source are in the kept folder.
    chance      How often 32 draws catch a product with one window in ten made up: 1 - 0.9^32 = 0.9657, and the
                same counted over 4,000 salts with the audit's own draws, about a tenth of the windows marked by a
                hash, held to the arithmetic for the share that was marked.
    pairs       The product with another slice's source is refused: a copy of the source that says another samples
                hash, one whose first head is another slice's, and slice 168's own source where it is at hand.
    read_by     A source with one chunk's hash changed is refused by `read_by` in read/source.py, at that chunk.
                The audit itself does not read whole chunks, so it is `read_by` that holds a source to its hashes.
    command     The command prints one line and ends with 0 for the true product, 1 for a forged one and 2 for a
                pair that does not hold together.
    salt        Windows drawn with no salt are refused: the maker of a product would know the draws.
    lists       What the judge reads is held with nothing fetched. A copy with the event's hit taken out of
                hits/curved, its row of fresh_plain with it, and one with the hit's value moved by one unit in the
                last place, are refused
                before any byte of the archive is read, since a peak above the threshold with no hit beside it,
                or a hit that says another value than its own peak and run, is no product the reduction makes.
    in_full     The event is checked in full: everything the product keeps about it, in every scan the judge reads
                of it, is recomputed from stamps and agrees. A copy with one value the judge reads moved by one
                unit in the last place, in the plain sums of a later scan on the target, where no peaks table
                and no list of hits says anything, is caught by that check.
    files       A source whose first scan names another recording of the cadence is refused, with nothing fetched:
                each scan's file, size and place are the manifest's.

Where SECOND_LISTEN_ARCHIVE names a copy of the archive, every audit here is told it may read the copy (`mirror`),
since the audit refuses a copy otherwise: a stamp read from a copy is held to its blocks' lengths and to no hash.
A forged product the audit refuses outright, with nothing fetched, counts as caught.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

NETWORK = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audit as audits  # noqa: E402
from audit import packed, reduce, sources  # noqa: E402

CADENCE, SLICE = "hip17147-a", 186
EVENT = (0, 481944)  # the scan and the channel of the slice's one event
KEPT = os.environ.get("SECOND_LISTEN_AUDIT_KEPT") or os.path.join(tempfile.gettempdir(), "second-listen-audit")
SALT = "audit_test"
COPY = bool(os.environ.get("SECOND_LISTEN_ARCHIVE"))  # the audits read a copy of the archive, and say so


def pair():
    """The slice's product and source, from the kept folder or made and kept there."""
    paths = [os.path.join(KEPT, f"{SLICE}.{what}") for what in ("product", "source")]
    if all(os.path.exists(p) for p in paths):
        product, source = (open(p, "rb").read() for p in paths)
        try:
            audits.held_together(product, source)
            return product, source, False
        except audits.Refused:
            pass
    source, xs, heads, samples, _cost = sources.made(CADENCE, SLICE)
    product = packed.pack(*reduce.reduce(xs, heads, {"samples": samples}))
    os.makedirs(KEPT, exist_ok=True)
    for p, data in zip(paths, (product, source)):
        with open(p, "wb") as f:
            f.write(data)
    return product, source, True


def changed(product, name, rows):
    """A copy of a product with one table put in another's place."""
    header, tables = packed.unpack(product)
    tables = dict(tables)
    tables[name] = np.ascontiguousarray(rows, dtype=reduce.PEAK)
    return packed.pack(header, tables)


def made_up(rows, lo, hi, value):
    """A table with a row made up at the first channel from lo to hi that is far from every row."""
    taken = rows["channel"].astype(np.int64)
    for c in range(lo + 64, hi - 64):
        if not len(taken) or np.abs(taken - c).min() > 3 * reduce.PEAK_APART:
            new = np.zeros(1, dtype=reduce.PEAK)
            new["channel"], new["value"], new["drift"] = c, value, 0.0
            out = np.concatenate([rows, new])
            return out[np.argsort(out["channel"], kind="stable")], c
    raise SystemExit("no room for a made-up peak in the window")


def taken_out(rows, k, capped, n):
    """A table without row k. Where the table was capped, a row is made up in a window far from row k's, so the
    table still holds as many rows as its header says."""
    out = np.delete(rows, k)
    if capped:
        away = (int(rows["channel"][k]) // audits.WINDOW + 100) % (n // audits.WINDOW)
        out, _c = made_up(out, away * audits.WINDOW, (away + 1) * audits.WINDOW, float(rows["value"].max()))
    return out


def audited(product, source, **how):
    """An audit's answer, or what it refused the pair with: a forged product may be refused with nothing fetched."""
    try:
        return audits.audit(product, source, mirror=COPY, **how)
    except audits.Refused as e:
        return {"refused": str(e)}


def caught(said, table, channel):
    """Whether an audit refused a product outright, or its answer says a difference at this table and channel."""
    if "refused" in said:
        return True
    d = said["first_difference"]
    return said["agreed"] == 0 and d is not None and d["table"] == table and d["channel"] == channel


def what_it_said(said):
    """The first difference an audit found, or what it refused the product with."""
    return said.get("first_difference") if "refused" not in said else {"refused": said["refused"]}


def refused_whole(product, source):
    """What a pair is refused with, with nothing fetched, or None where it holds together."""
    try:
        audits.held_together(product, source)
    except audits.Refused as e:
        return str(e)
    return None


def value_moved(product, what, scan, channel):
    """A copy of a product with one value the judge reads, of `what` in a scan at a channel, moved by one unit in
    the last place: what a forger who left the peaks tables and the lists of hits alone would change. None where
    the product keeps no value there."""
    header, tables = packed.unpack(product)
    runs, values = tables[f"runs/{what}"], tables[f"values/{what}"].copy()
    at = 0
    for r in runs:
        if r["group"] == 0 and r["scan"] == scan and r["start"] <= channel < r["start"] + r["count"]:
            k = at + channel - int(r["start"])
            values[k] = np.nextafter(values[k], values.dtype.type(np.inf), dtype=values.dtype)
            return packed.pack(header, {**tables, f"values/{what}": values})
        at += int(r["count"])
    return None


def edge_rows(tables, most=3):
    """Peaks on the first or last eight channels of a window, a few, the ones nearest an edge first."""
    found = []
    for name in sorted(k for k in tables if k.startswith("peaks/")):
        c = tables[name]["channel"].astype(np.int64)
        depth = np.minimum(c % audits.WINDOW, audits.WINDOW - 1 - c % audits.WINDOW)
        for k in np.flatnonzero((depth < reduce.PEAK_APART) & (c >= audits.WINDOW) & (c < c.max() - audits.WINDOW)):
            found.append((int(depth[k]), name, int(k), int(c[k])))
    found.sort()
    return found[:most]


def chance(tries=4000, draws=32, share=10):
    """How often `draws` draws catch a product with one window in `share` made up: counted with this file's own
    draws over `tries` salts, the made-up windows marked by a hash."""
    scans, windows = 6, 512
    marked = {(s, w) for s in range(scans) for w in range(windows)
              if hashlib.sha256(f"made up {s} {w}".encode()).digest()[0] * share < 256}
    hit = sum(any(audits.drawn("a product", "a source", f"salt {t}", k, scans, windows) in marked
                  for k in range(draws)) for t in range(tries))
    marked_share = len(marked) / (scans * windows)
    return {"by_arithmetic": round(1 - (1 - 1 / share) ** draws, 6), "counted": round(hit / tries, 4),
            "tries": tries, "windows_marked": len(marked), "of": scans * windows,
            "by_arithmetic_for_the_share_marked": round(1 - (1 - marked_share) ** draws, 6)}


def refused(product, source):
    """Whether the audit refuses a pair, and what it says."""
    try:
        audits.audit(product, source, draws=1, salt=SALT, mirror=COPY)
    except audits.Refused as e:
        return str(e)
    return None


def forgeries(product, source, scan, lo):
    """Three forged copies of a product for each search, each looked at where it was changed, in the window that
    begins at channel lo of a scan: what each audit said, and whether all were caught."""
    header, tables = packed.unpack(product)
    forged, all_caught = {}, True
    for kind in reduce.KINDS:
        name = f"peaks/{scan}/{kind}"
        rows, capped = tables[name], header["peaks"]["capped"][scan][kind]
        inside = np.flatnonzero((rows["channel"] >= lo) & (rows["channel"] < lo + audits.WINDOW))
        if not len(inside):
            continue
        k = int(inside[np.argmax(rows["value"][inside])])
        c = int(rows["channel"][k])
        moved = rows.copy()
        moved["value"][k] = np.nextafter(moved["value"][k], np.float32(np.inf), dtype=np.float32)
        a = audited(changed(product, name, moved), source, at=[(scan, c)])
        b = audited(changed(product, name, taken_out(rows, k, capped, header["channels"])), source, at=[(scan, c)])
        more, invented = made_up(rows, lo, lo + audits.WINDOW, float(rows["value"][k]))
        more = np.delete(more, np.argmin(more["value"])) if capped else more  # a capped table keeps its count
        d = audited(changed(product, name, more), source, at=[(scan, invented)])
        row_short = refused(changed(product, name, np.delete(rows, k)), source) if capped else None
        forged[kind] = {"channel": c, "capped": bool(capped),
                        "one_unit_in_the_last_place": {"caught": caught(a, name, c), "said": what_it_said(a)},
                        "taken_out": {"caught": caught(b, name, c), "said": what_it_said(b)},
                        "made_up": {"channel": invented, "caught": caught(d, name, invented), "said": what_it_said(d)}}
        if capped:
            forged[kind]["a_row_short_is_refused"] = row_short is not None
        all_caught = all_caught and caught(a, name, c) and caught(b, name, c) and caught(d, name, invented) and (
            not capped or row_short is not None)
    return forged, bool(forged) and all_caught


def main():
    product, source, made = pair()
    header, tables = packed.unpack(product)
    said, out, ok = {}, {"made_here": made, "product": packed.name(product), "source": packed.name(source),
                         "product_bytes": len(product), "source_bytes": len(source)}, {}

    # 16 drawn windows.
    said = audits.audit(product, source, draws=16, salt=SALT, mirror=COPY)
    ok["draws"] = said["agreed"] == said["draws"] == 16
    out["draws"] = {k: said[k] for k in ("draws", "agreed", "fetched_windows", "requests", "bytes", "seconds")}
    out["a_draw"] = {"bytes": said["bytes"] // said["fetched_windows"],
                     "seconds": round(said["seconds"] / said["fetched_windows"], 2)}

    # The event's window.
    said = audits.audit(product, source, at=[EVENT], mirror=COPY)
    lo = EVENT[1] // audits.WINDOW * audits.WINDOW
    near = {}
    for kind in reduce.KINDS:
        rows = tables[f"peaks/{EVENT[0]}/{kind}"]
        rows = rows[np.abs(rows["channel"].astype(np.int64) - EVENT[1]) <= 2 * reduce.PEAK_APART]
        near[kind] = [[int(r["channel"]), float(r["value"])] for r in rows]
    ok["event"] = said["agreed"] == 1 and any(near.values())
    out["event"] = {"window": [EVENT[0], lo], "agreed": said["agreed"], "peaks_at_the_event": near,
                    "bytes": said["bytes"], "seconds": said["seconds"]}
    ok["in_full"] = said["hits_checked"] >= 1 and said["hits_agreed"] == said["hits_checked"]
    out["in_full"] = {"hits_checked": said["hits_checked"], "hits_agreed": said["hits_agreed"],
                      "requests": said["requests"], "bytes": said["bytes"], "seconds": said["seconds"]}

    # Peaks at a window's edge.
    edges, all_agree = [], True
    for depth, name, k, c in edge_rows(tables):
        scan = int(name.split("/")[1])
        beside = c - audits.WINDOW if c % audits.WINDOW < reduce.PEAK_APART else c + audits.WINDOW
        both = audits.audit(product, source, at=[(scan, c), (scan, beside)], mirror=COPY)
        all_agree = all_agree and both["agreed"] == 2
        edges.append({"table": name, "channel": c, "from_the_edge": depth, "agreed": both["agreed"]})
    depth, name, k, c = edge_rows(tables, 1)[0]
    scan, kind = int(name.split("/")[1]), name.split("/")[2]
    beside = c - audits.WINDOW if c % audits.WINDOW < reduce.PEAK_APART else c + audits.WINDOW
    short = changed(product, name, taken_out(tables[name], k, header["peaks"]["capped"][scan][kind],
                                             header["channels"]))
    own = audited(short, source, at=[(scan, c)])
    other = audited(short, source, at=[(scan, beside)])
    # A product refused outright is refused whichever window is asked for; else the neighbour passes it.
    ok["edges"] = bool(edges) and all_agree and caught(own, name, c) and ("refused" in other or other["agreed"] == 1)
    out["edges"] = {"looked_at": edges, "taken_out_at_an_edge": {"table": name, "channel": c,
                    "caught_by_its_window": caught(own, name, c), "refused_outright": "refused" in own,
                    "passed_by_the_neighbour": "refused" not in other and other["agreed"] == 1}}

    # Forged copies, each looked at where it was changed: the strongest peak of the event's window in the first scan.
    out["forged"], ok["forged"] = forgeries(product, source, EVENT[0], lo)
    other_pair = [os.path.join(KEPT, f"108.{what}") for what in ("product", "source")]
    if all(os.path.exists(p) for p in other_pair):  # slice 108's tables were capped: the same on a capped table
        capped_product, capped_source = (open(p, "rb").read() for p in other_pair)
        try:
            audits.held_together(capped_product, capped_source)
            out["forged_capped_108"], ok["forged_capped_108"] = forgeries(capped_product, capped_source, 1,
                                                                          300 * audits.WINDOW)
        except audits.Refused:
            out["forged_capped_108"] = None

    # How often 32 draws catch one window in ten made up.
    out["chance"] = chance()
    ok["chance"] = abs(out["chance"]["counted"] - out["chance"]["by_arithmetic_for_the_share_marked"]) < 0.01

    # The product with another slice's source.
    said_source, chunks = packed.unpack(source)
    other = packed.pack({**said_source, "slice": SLICE + 1, "samples": "sha256:" + "0" * 64}, dict(chunks))
    scans = json.loads(json.dumps(said_source["scans"]))
    scans[0]["head"]["fch1"] += said_source["channels"] * scans[0]["head"]["foff"]
    shifted = packed.pack({**said_source, "scans": scans}, dict(chunks))
    pairs = {"another_samples_hash": refused(product, other), "another_slices_head": refused(product, shifted)}
    real = os.path.join(KEPT, "168.source")
    if os.path.exists(real):
        pairs["slice_168s_source"] = refused(product, open(real, "rb").read())
    ok["pairs"] = all(v is not None for v in pairs.values())
    out["pairs"] = pairs

    # Windows drawn with no salt.
    try:
        audits.audit(product, source, draws=4, mirror=COPY)
        out["salt"] = None
    except audits.Refused as e:
        out["salt"] = str(e)
    ok["salt"] = out["salt"] is not None and "salt" in out["salt"]

    # What the judge reads, held with nothing fetched: the event's hit taken out, and its value moved.
    hits = tables["hits/curved"]
    k = np.flatnonzero((hits["group"] == 0) & (hits["channel"] == EVENT[1]))
    nudged = hits.copy()
    nudged["value"][k] = np.nextafter(nudged["value"][k], np.float32(np.inf), dtype=np.float32)
    # The hit is taken out with its row of fresh_plain, as a careful forger would: the peak beside it says enough.
    cut = {**tables, "hits/curved": np.delete(hits, k),
           "fresh_plain/curved": np.delete(tables["fresh_plain/curved"], k, axis=0)}
    lists = {"hit_taken_out": refused_whole(packed.pack(header, cut), source) if len(k) else None,
             "hit_value_moved": refused_whole(packed.pack(header, {**tables, "hits/curved": nudged}),
                                              source) if len(k) else None}
    ok["lists"] = len(k) == 1 and all(v is not None for v in lists.values()) and "no hit within" in lists[
        "hit_taken_out"]
    out["lists"] = lists

    # One value the judge reads moved where no peak and no hit says anything: the plain sums of a later scan.
    later = [i for i, h in enumerate(header["heads"]) if h["on"]][1]
    moved = value_moved(product, "plain", later, EVENT[1])
    said = audited(moved, source, at=[EVENT]) if moved else {"refused": "the product keeps no plain sum there"}
    ok["in_full"] = ok["in_full"] and moved is not None and "refused" not in said and (
        said["hits_agreed"] < said["hits_checked"])
    out["in_full"]["a_plain_sum_moved"] = {"scan": later, "channel": EVENT[1], "refused": said.get("refused"),
                                           "hits_checked": said.get("hits_checked"),
                                           "hits_agreed": said.get("hits_agreed"),
                                           "first_difference": said.get("first_difference")}

    # A source whose first scan names another recording of the cadence.
    renamed_scans = json.loads(json.dumps(said_source["scans"]))
    renamed_scans[0]["file"] = said_source["scans"][1]["file"]
    out["files"] = refused_whole(product, packed.pack({**said_source, "scans": renamed_scans}, dict(chunks)))
    ok["files"] = out["files"] is not None and "file" in out["files"]

    # A source with one chunk's hash changed, read by read_by.
    rows = chunks["scan0/chunks"].copy()
    rows["hash"][0] = np.frombuffer(hashlib.sha256(b"not the chunk").digest(), dtype="V32")[0]
    bad = packed.pack(said_source, {**chunks, "scan0/chunks": rows})
    try:
        sources.read_by(bad)
        out["read_by"] = None
    except sources.Refused as e:
        out["read_by"] = str(e)
    ok["read_by"] = out["read_by"] is not None and "chunk 0 of scan 0" in out["read_by"]

    # The command, on the true product, a forged one and a pair that does not hold together.
    os.makedirs(KEPT, exist_ok=True)
    name = f"peaks/{EVENT[0]}/steady"
    more, invented = made_up(tables[name], lo, lo + audits.WINDOW, 5.5)  # above the floor, under a hit's height
    if header["peaks"]["capped"][EVENT[0]]["steady"]:
        more = np.delete(more, np.argmin(more["value"]))
    files = {"true": product, "forged": changed(product, name, more), "other": other}
    for key, data in files.items():
        with open(os.path.join(KEPT, f"test-{key}"), "wb") as f:
            f.write(data)
    with open(os.path.join(KEPT, "test-source"), "wb") as f:
        f.write(source)

    def run(first, second, channel):
        done = subprocess.run([sys.executable, os.path.join(HERE, "audit.py"), os.path.join(KEPT, first),
                               os.path.join(KEPT, second), "--at", f"{EVENT[0]},{channel}"]
                              + (["--mirror"] if COPY else []), capture_output=True, text=True)
        lines = done.stdout.strip().splitlines()
        return done.returncode, len(lines), json.loads(lines[0]) if len(lines) == 1 else None

    runs = [run("test-true", "test-source", EVENT[1]), run("test-forged", "test-source", invented),
            run("test-true", "test-other", EVENT[1])]
    ok["command"] = [r[0] for r in runs] == [0, 1, 2] and all(r[1] == 1 for r in runs) and "refused" in runs[2][2]
    out["command"] = {"ends_with": [r[0] for r in runs], "lines": [r[1] for r in runs]}
    for key in ("true", "forged", "other", "source"):
        os.remove(os.path.join(KEPT, f"test-{key}"))

    passed = all(ok.values())
    print(json.dumps({"passed": passed, "held": ok, **out}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
