"""A file server on this machine that answers byte ranges, as Berkeley's archive does, for a practice cadence.

    python3 harness/ranges.py <port> <folder>

It serves the files directly in the folder, on 127.0.0.1 alone: a GET with `Range: bytes=a-b` gets 206 and those
bytes with their Content-Range, and any other GET the whole file.
"""
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FOLDER = os.path.abspath(sys.argv[2])
RANGE = re.compile(r"bytes=(\d+)-(\d*)$")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.path.split("?")[0].lstrip("/")
        path = os.path.join(FOLDER, name)
        if "/" in name or not name or not os.path.isfile(path):
            self.send_response(404)
            self.end_headers()
            return
        size = os.path.getsize(path)
        m = RANGE.match(self.headers.get("Range", ""))
        start, end = (0, size - 1) if not m else (int(m.group(1)), min(size - 1, int(m.group(2) or size - 1)))
        if start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        self.send_response(206 if m else 200)
        self.send_header("Content-Length", str(end - start + 1))
        if m:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left:
                block = f.read(min(left, 1 << 20))
                if not block:
                    break
                self.wfile.write(block)
                left -= len(block)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
