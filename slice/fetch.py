"""Fetches one slice of a cadence from the archive that keeps it: for each of the cadence's six scans, the sixteen
time samples of one run of 1,048,576 fine channels, read by byte ranges so that the whole recording, some fifteen
gigabytes a scan, is never fetched.

    python3 slice/fetch.py <cadence> <slice number> <out.npz>

The cadences and where their recordings are kept are in MANIFEST.json. A slice's samples are hashed as 32-bit floats,
little-endian, scan after scan in the order the telescope took them, and that hash is the slice's name: two machines
that fetched the same slice have the same hash, whatever copy of the archive they read.

The archive's name is looked up as the machine looks any name up. Where the machine's resolver does not find it, as
some did not in December 2026, two public resolvers are asked over HTTPS, and the connection goes to the address
they give with the name still sent and its certificate still checked. SECOND_LISTEN_RESOLVE=name=address names an
address by hand. Each request says who asks: the header names Second Listen and the site the manifest gives.
"""
import hashlib
import http.client
import io
import json
import os
import socket
import ssl
import sys
import time
import urllib.parse

import h5py
import hdf5plugin  # noqa: F401  (registers the bitshuffle filter the recordings are compressed with)
import numpy as np

FINE = 1 << 20  # fine channels in a slice: one chunk of a recording, for each time sample
SMALL = 1 << 16
HERE = os.path.dirname(os.path.abspath(__file__))


def pinned():
    """Names to addresses from SECOND_LISTEN_RESOLVE, `name=address` separated by commas, for a machine whose resolver
    cannot find the archive's name: the connection goes to the address and still asks for the name and checks the
    name's certificate."""
    out = {}
    for pair in os.environ.get("SECOND_LISTEN_RESOLVE", "").split(","):
        if "=" in pair:
            name, ip = pair.split("=", 1)
            out[name.strip()] = ip.strip()
    return out


def trusted():
    """The certificates a connection is checked against: certifi's where it is installed, else the machine's own."""
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


# The public resolvers asked over HTTPS where the machine's own finds nothing: each answers JSON with the addresses.
RESOLVERS = ("https://dns.google/resolve?name={name}&type=A", "https://cloudflare-dns.com/dns-query?name={name}&type=A")
FOUND = {}


def elsewhere(host, port):
    """An address for a name the machine's own resolver does not find, from a public resolver, or None where the
    machine finds it itself or nobody does. A name is asked once a run."""
    if host in FOUND:
        return FOUND[host]
    FOUND[host] = None
    try:
        socket.getaddrinfo(host, port)
        return None
    except socket.gaierror:
        pass
    import urllib.request

    for resolver in RESOLVERS:
        try:
            req = urllib.request.Request(resolver.format(name=host), headers={"accept": "application/dns-json"})
            with urllib.request.urlopen(req, timeout=20, context=trusted()) as r:
                answers = json.loads(r.read().decode()).get("Answer") or []
            ips = [a["data"] for a in answers if a.get("type") == 1]
            if ips:
                FOUND[host] = ips[0]
                break
        except (OSError, ValueError, KeyError):
            continue
    return FOUND[host]


def asks_as():
    """What each request says of who asks: Second Listen, and the site its manifest names where it names one."""
    try:
        site = load_manifest().get("site")
    except (OSError, ValueError):
        site = None
    return f"second-listen (+{site})" if site else "second-listen"


class Pinned(http.client.HTTPSConnection):
    """An HTTPS connection to a given address for a name, with the name sent and its certificate checked."""

    def __init__(self, host, ip, port, **kw):
        super().__init__(host, port, **kw)
        self.ip = ip

    def connect(self):
        sock = socket.create_connection((self.ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class Ranged(io.RawIOBase):
    """A read-only file over HTTP range requests: large reads asked for exactly, small ones in kept blocks."""

    def __init__(self, url):
        self.u = urllib.parse.urlsplit(url)
        self.pos = 0
        self.blocks = {}
        self.fetched = 0
        self.requests = 0
        self.conn = None
        self.agent = asks_as()
        self.size = int(self._get(0, 0)[1].split("/")[1])

    def _connect(self):
        port = self.u.port or (443 if self.u.scheme == "https" else 80)
        ip = pinned().get(self.u.hostname) or elsewhere(self.u.hostname, port)
        if self.u.scheme == "https":
            ctx = trusted()
            if ip:
                return Pinned(self.u.hostname, ip, self.u.port or 443, timeout=90, context=ctx)
            return http.client.HTTPSConnection(self.u.hostname, self.u.port or 443, timeout=90, context=ctx)
        return http.client.HTTPConnection(ip or self.u.hostname, self.u.port or 80, timeout=90)

    def _get(self, start, end):
        for attempt in range(5):
            try:
                if self.conn is None:
                    self.conn = self._connect()
                asked = {"Range": f"bytes={start}-{end}", "User-Agent": self.agent}
                self.conn.request("GET", self.u.path, headers=asked)
                r = self.conn.getresponse()
                body = r.read()
                if r.status != 206:
                    raise IOError(f"the archive answered {r.status}, not a byte range")
                self.requests += 1
                self.fetched += len(body)
                return body, r.getheader("Content-Range")
            except (OSError, http.client.HTTPException):
                self.conn = None
                if attempt == 4:
                    raise
                time.sleep(2 + 2 * attempt)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        if n >= 4 * SMALL:
            b[:n] = self._get(self.pos, self.pos + n - 1)[0]
        else:
            out, pos = bytearray(), self.pos
            while len(out) < n:
                k = pos // SMALL
                if k not in self.blocks:
                    self.blocks[k] = self._get(k * SMALL, min((k + 1) * SMALL, self.size) - 1)[0]
                o = pos - k * SMALL
                out += self.blocks[k][o:o + n - len(out)]
                pos = self.pos + len(out)
            b[:n] = out
        self.pos += n
        return n


def scan(url, number):
    """One scan's slice: its samples, the header values a search reads, with the telescope and where the header says
    it pointed where the header gives them, and what the read cost."""
    f = Ranged(url)
    with h5py.File(f, "r") as h:
        d = h["data"]
        if (number + 1) * FINE > d.shape[2]:
            raise SystemExit(f"slice {number} is past the end of {url}")
        x = d[:, 0, number * FINE:(number + 1) * FINE].astype("<f4")
        a = d.attrs
        head = {"fch1": float(a["fch1"]) + float(a["foff"]) * number * FINE, "foff": float(a["foff"]),
                "tsamp": float(a["tsamp"]), "tstart": float(a["tstart"]), "source": str(a["source_name"])}
        if "telescope_id" in a:
            head["telescope"] = int(a["telescope_id"])
        if "src_raj" in a and "src_dej" in a:
            head["header_ra_deg"], head["header_dec_deg"] = float(a["src_raj"]) * 15.0, float(a["src_dej"])
    return x, head, {"requests": f.requests, "bytes": f.fetched}


def load_manifest():
    """The cadences: MANIFEST.json, or the file SECOND_LISTEN_MANIFEST names, as a practice cadence's is."""
    return json.load(open(os.environ.get("SECOND_LISTEN_MANIFEST") or os.path.join(HERE, "..", "MANIFEST.json")))


def allowed(archive, manifest):
    """Whether a recording may be read from an archive: one of the places the manifest lists, where it lists any. A
    problem names its cadence's recordings itself, so this is what keeps a slice from being read anywhere a problem
    says. SECOND_LISTEN_ARCHIVE, another copy the machine's own person named, is not held to it."""
    listed = manifest.get("archives")
    return not listed or any(archive.startswith(a) for a in listed)


def fetch(cadence, number, manifest=None):
    """The six scans of a slice in the order they were taken, their headers, the slice's hash and its cost. A scan's
    header takes the manifest's place for its target, `ra_deg` and `dec_deg`, where the manifest gives one."""
    manifest = manifest or load_manifest()
    c = manifest["cadences"][cadence]
    if "SECOND_LISTEN_ARCHIVE" not in os.environ and not allowed(c["archive"], manifest):
        raise SystemExit(f"the cadence {cadence} is kept at {c['archive']}, which is no archive this copy reads from")
    base = os.environ.get("SECOND_LISTEN_ARCHIVE", c["archive"]).rstrip("/")
    xs, heads, cost, h = [], [], {"requests": 0, "bytes": 0}, hashlib.sha256()
    for s in c["scans"]:
        x, head, one = scan(f"{base}/{s['file']}", number)
        head["on"] = s["on"]
        if "ra_deg" in s and "dec_deg" in s:
            head["ra_deg"], head["dec_deg"] = float(s["ra_deg"]), float(s["dec_deg"])
        xs.append(x)
        heads.append(head)
        h.update(np.ascontiguousarray(x, dtype="<f4").tobytes())
        cost = {k: cost[k] + one[k] for k in cost}
    return xs, heads, "sha256:" + h.hexdigest(), cost


if __name__ == "__main__":
    cadence, number, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    t0 = time.time()
    xs, heads, name, cost = fetch(cadence, number)
    np.savez(out, **{f"scan{i}": x for i, x in enumerate(xs)}, heads=json.dumps(heads), name=name)
    print(json.dumps({"cadence": cadence, "slice": number, "samples": name, "megabytes": round(cost["bytes"] / 1e6, 1),
                      "requests": cost["requests"], "seconds": round(time.time() - t0)}))
