"""A stand-in for Berkeley's archive on this machine, for tests on a network where Berkeley's names do not resolve:
it answers byte-range requests for the archive's recordings by asking Berkeley's server at its address, and keeps
each range it was sent, so that a second reader of the same slice asks Berkeley for nothing.

    python -I proxy.py <port> <cache folder> <upstream base url> <upstream ip> <log file>

GET /berkeley/<file> with a Range header is the one request it takes.
"""
import hashlib
import http.client
import http.server
import json
import os
import socket
import ssl
import sys
import threading
import time
import urllib.parse

import certifi

port, cache, upstream, ip, log = int(sys.argv[1]), sys.argv[2], sys.argv[3].rstrip("/"), sys.argv[4], sys.argv[5]
U = urllib.parse.urlsplit(upstream)
os.makedirs(cache, exist_ok=True)
lock = threading.Lock()
asked = {"upstream_bytes": 0, "upstream_requests": 0, "served_bytes": 0, "from_cache": 0}


def from_upstream(name, start, end):
    ctx = ssl.create_default_context(cafile=certifi.where())
    for attempt in range(5):
        try:
            conn = http.client.HTTPSConnection(ip, 443, timeout=120, context=ctx)
            conn.sock = ctx.wrap_socket(socket.create_connection((ip, 443), 120), server_hostname=U.hostname)
            conn.request("GET", f"{U.path}/{name}", headers={"Host": U.hostname, "Range": f"bytes={start}-{end}"})
            r = conn.getresponse()
            body = r.read()
            conn.close()
            if r.status != 206:
                raise IOError(f"upstream {r.status}")
            return body, r.getheader("Content-Range")
        except (OSError, http.client.HTTPException):
            if attempt == 4:
                raise
            time.sleep(2 + 2 * attempt)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        rng = self.headers.get("Range", "")
        if not path.startswith("/berkeley/") or not rng.startswith("bytes=") or "/" in path[len("/berkeley/"):]:
            body = b"a byte range of /berkeley/<file>\n"
            self.send_response(400)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        name = path[len("/berkeley/"):]
        start, end = (int(v) for v in rng[len("bytes="):].split("-", 1))
        folder = os.path.join(cache, hashlib.sha256(name.encode()).hexdigest()[:16])
        os.makedirs(folder, exist_ok=True)
        kept, meta = os.path.join(folder, f"{start}-{end}"), os.path.join(folder, "size")
        if os.path.exists(kept) and os.path.exists(meta):
            body, size, hit = open(kept, "rb").read(), open(meta).read().strip(), True
        else:
            body, cr = from_upstream(name, start, end)
            size, hit = cr.split("/")[1], False
            with open(kept + ".part", "wb") as f:
                f.write(body)
            os.replace(kept + ".part", kept)
            open(meta, "w").write(size)
        with lock:
            asked["served_bytes"] += len(body)
            if hit:
                asked["from_cache"] += len(body)
            else:
                asked["upstream_bytes"] += len(body)
                asked["upstream_requests"] += 1
            with open(log, "w") as f:
                json.dump(asked, f)
        self.send_response(206)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Range", f"bytes {start}-{start + len(body) - 1}/{size}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
print("standing in for", upstream, "on", port, flush=True)
server.serve_forever()
