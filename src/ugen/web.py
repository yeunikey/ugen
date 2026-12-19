"""Read one selected archive over loopback, one refinement level at a time."""
import gzip
import json
import io
import re
import struct
import webbrowser

import zstandard
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from pathlib import Path
from urllib.parse import urlsplit

from .codec import unpack
from .reader import Reader
from .viewer import render_page


def resolve_archive(name):
    path = Path(name).expanduser()
    candidates = [path]
    if not path.suffix:
        candidates.append(path.with_suffix(".ulod"))
    if len(path.parts) == 1:
        candidates.append(Path.home()/".local/share/ugen/maps"/candidates[-1].name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(f"archive not found: {name}; pass a path or a registered map name")


def serve(archive, port=0):
    with Reader(archive, check_same_thread=False) as reader:
        _serve_archive(archive, port, reader)


def _serve_archive(archive, port, reader):
    if reader.meta["mode"] != "progressive":
        raise ValueError("expected a progressive uLOD archive")
    levels = set(reader.meta["zooms"])
    spatial = reader.meta["version"] == 2
    features = [] if spatial else [row for _, page in reader.feature_pages() for _, row in page]
    html = render_page(archive, dict(meta=reader.meta, features=features, arcs=None,
                                     name=archive.name)).encode()

    sql_lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/viewport" or not spatial:
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    raise ValueError("invalid viewport request length")
                request = json.loads(self.rfile.read(length))
                if not isinstance(request, dict) or not isinstance(request.get("rects"), list):
                    raise ValueError("expected viewport rectangles")
                if len(request["rects"]) > 256:
                    raise ValueError("too many rectangles in one request")
                with sql_lock:
                    body = reader.viewport(request.get("zoom"), request["rects"]).wire()
            except (ValueError, TypeError, UnicodeError) as exc:
                self.send_error(400, str(exc))
                return
            codings = self.headers.get("Accept-Encoding", "").split(",")
            codings = {c.strip() for c in codings}
            encoding = None
            if "zstd" in codings:
                encoding = "zstd"
                body = zstandard.ZstdCompressor(level=1).compress(body)
            elif "gzip" in codings:
                encoding = "gzip"
                body = gzip.compress(body, compresslevel=1)
            self.respond(body, "application/octet-stream", encoding)

        def do_GET(self):
            route = urlsplit(self.path).path
            if route == "/":
                body, mime = html, "text/html; charset=utf-8"
            else:
                level = re.fullmatch(r"/levels/([0-9]{1,2})", route)
                if not level or int(level[1]) not in levels:
                    self.send_error(404)
                    return
                output = io.BytesIO()
                with sql_lock:
                    rows = reader.db.execute(
                        "SELECT codec,raw_size,crc,data FROM blocks WHERE z=? ORDER BY id",
                        (int(level[1]),)).fetchall()
                for coding, size, crc, data in rows:
                    raw = unpack(data, coding, size, crc)
                    output.write(struct.pack("<I", len(raw)))
                    output.write(raw)
                body, mime = output.getvalue(), "application/octet-stream"
            self.respond(body, mime)

        def respond(self, body, mime, encoding=None):
            self.send_response(200)
            if encoding:
                self.send_header("Content-Encoding", encoding)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"{archive.name} → {url}  (Ctrl+C to close)", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
