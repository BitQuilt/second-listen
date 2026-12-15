"""Finds cadences in Breakthrough Listen's open archive and writes them into MANIFEST.json.

    python3 tools/cadences.py <target> [<target> ...]

For each target, Berkeley's open-data service lists its fine-resolution Green Bank recordings; the scans of one session
on the target, three of them, are a cadence's scans on the star, and the scans between and after them in that
session's folder are the scans off it. A cadence is written only where it is six scans in turn, on and off, each listed
by the service with its size and MD5. A cadence is named by the target in lower case and a letter, in the order the
sessions were recorded.

Each scan's target is looked up in the SIMBAD database for its place, `ra_deg` and `dec_deg` at J2000, which a
closer look reads. The service's own `decl` is not used: it is made from the recordings' headers, and those of 2016
give a declination south of the equator with the sign on its degrees alone, so that 3 degrees 13 minutes south reads
as 3.46 south. A target SIMBAD does not know is written with no place.

SECOND_LISTEN_RESOLVE says where a host is reached where its name does not resolve, as `host=ip,host=ip`.
"""
import http.client
import json
import os
import re
import ssl
import string
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "..", "MANIFEST.json")
SERVICE = "http://seti.berkeley.edu/opendata/api/query-files"
RESOLVE = dict(p.split("=", 1) for p in os.environ.get("SECOND_LISTEN_RESOLVE", "").split(",") if "=" in p)
SCAN = re.compile(r"guppi_(\d+)_(\d+)_(.+)_(\d{4})\.gpuspec\.0000\.h5$")
SIMBAD = ("https://simbad.cds.unistra.fr/simbad/sim-id", "https://simbad.harvard.edu/simbad/sim-id")
PLACE = re.compile(r"^Coordinates\(ICRS,ep=J2000,eq=2000\): (\d+) (\d+) ([\d.]+)\s+([+-])(\d+) (\d+) ([\d.]+)", re.M)
PLACES = {}


def get(url, follow=3):
    u = urllib.parse.urlsplit(url)
    host = RESOLVE.get(u.hostname, u.hostname)
    if u.scheme == "https":
        try:
            import certifi

            ctx = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            ctx = ssl.create_default_context()
        import socket

        conn = http.client.HTTPSConnection(u.hostname, 443, timeout=60, context=ctx)
        conn.sock = ctx.wrap_socket(socket.create_connection((host, 443), 60), server_hostname=u.hostname)
    else:
        conn = http.client.HTTPConnection(host, 80, timeout=60)
    conn.request("GET", u.path + ("?" + u.query if u.query else ""), headers={"Host": u.hostname})
    r = conn.getresponse()
    body = r.read()
    if r.status in (301, 302) and follow:
        return get(urllib.parse.urljoin(url, r.getheader("Location")), follow - 1)
    if r.status != 200:
        raise IOError(f"{url}: {r.status}")
    return body.decode("utf-8", "replace")


def place(target):
    """A target's place from the SIMBAD database, right ascension and declination in degrees at J2000, or None where
    SIMBAD does not answer or does not know the name: the name as the archive writes it, with a space put between
    its letters and its digits."""
    if target not in PLACES:
        PLACES[target] = None
        ident = re.sub(r"^([A-Za-z]+)(\d)", r"\1 \2", target)
        for base in SIMBAD:
            try:
                text = get(base + "?" + urllib.parse.urlencode({"Ident": ident, "output.format": "ASCII"}))
            except (OSError, http.client.HTTPException):
                continue
            m = PLACE.search(text)
            if m:
                h, mi, sec, sign, d, dm, ds = m.groups()
                dec = (int(d) + int(dm) / 60 + float(ds) / 3600) * (-1 if sign == "-" else 1)
                PLACES[target] = (round((int(h) + int(mi) / 60 + float(sec) / 3600) * 15, 5), round(dec, 5))
                break
    return PLACES[target]


def listed(target):
    q = urllib.parse.urlencode({"target": target, "telescopes": "gbt", "file-types": "HDF5", "grades": "fine", "limit": 500})
    return json.loads(get(f"{SERVICE}?{q}")).get("data") or []


def cadences(target):
    """The target's cadences: each six scans in turn, on and off, as the manifest keeps them."""
    on = [r for r in listed(target) if SCAN.search(r["url"])]
    by_folder = {}
    for r in on:
        by_folder.setdefault(r["url"].rsplit("/", 1)[0], []).append(r)
    out = []
    for folder, rows in sorted(by_folder.items(), key=lambda kv: min(r["mjd"] for r in kv[1])):
        rows.sort(key=lambda r: int(SCAN.search(r["url"]).group(4)))
        if len(rows) < 3:
            continue
        names = re.findall(r'href="([^"]+\.gpuspec\.0000\.h5)"', get(folder + "/"))
        scans = {int(SCAN.search(n).group(4)): n for n in names if SCAN.search(n)}
        for i in range(0, len(rows) - 2, 3):
            first = int(SCAN.search(rows[i]["url"]).group(4))
            numbers = [first + k for k in range(6)]
            if any(n not in scans for n in numbers):
                continue
            files = [scans[n] for n in numbers]
            targets = [SCAN.search(f).group(3) for f in files]
            if [t == target for t in targets] != [True, False, True, False, True, False]:
                continue
            entry = []
            for f, t in zip(files, targets):
                row = next((r for r in (rows if t == target else listed(t)) if r["url"].endswith("/" + f)), None)
                if row is None:
                    break
                entry.append({"file": f, "target": t, "on": t == target, "bytes": row["size"], "md5": row["md5sum"],
                              "mjd": row["mjd"]})
                where = place(t)
                if where:
                    entry[-1]["ra_deg"], entry[-1]["dec_deg"] = where
            if len(entry) == 6:
                out.append({"target": target, "telescope": "Green Bank Telescope", "archive": folder,
                            "listed_by": SERVICE, "center_freq_mhz": rows[i]["center_freq"], "scans": entry})
    return out


if __name__ == "__main__":
    m = json.load(open(MANIFEST))
    for target in sys.argv[1:]:
        found = cadences(target)
        for j, c in enumerate(found):
            name = f"{target.lower()}-{string.ascii_lowercase[j]}"
            if name not in m["cadences"]:
                m["cadences"][name] = c
            print(f"{name}: {c['center_freq_mhz']} MHz, scans {[s['file'].split('_')[-1].split('.')[0] for s in c['scans']]}")
        if not found:
            print(f"{target}: no cadence of six scans in turn")
    json.dump(m, open(MANIFEST, "w"), indent=2)
    open(MANIFEST, "a").write("\n")
