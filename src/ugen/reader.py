"""Read-only archive access and stateful, idempotent CPU refinement."""

import json
import sqlite3
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path

import zstandard as zstd

from . import codec
from .model import path_depth, project, transform, unproject


@dataclass
class Patch:
    block_id: int
    zoom: int
    arcs: dict
    payload_bytes: int


class Reader(AbstractContextManager):
    def __init__(self, path, *, check_same_thread=True):
        self.path = Path(path)
        self.db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=check_same_thread)
        try:
            self.meta = {
                k: json.loads(v)
                for k, v in self.db.execute("SELECT key,value FROM metadata")
            }
            if self.meta["version"] not in (1, 2):
                raise ValueError("unsupported uLOD version")
        except BaseException:
            self.db.close()
            raise
        self.loaded = set()
        self.vertices = {}  # arc -> ordinal -> (birth zoom, quantized coordinate)
        self.features = None
        self._pages = {}

    def __exit__(self, *exc):
        self.db.close()

    def viewport(self, zoom, rectangles):
        """Fetch layouts and new vertices for disjoint XYZ cell ranges in v2."""
        from .spatial import read_viewport
        if self.meta["version"] != 2:
            raise ValueError("viewport reading requires a v2 archive")
        if type(zoom) is not int or zoom not in self.meta["zooms"]:
            raise ValueError("invalid viewport zoom")
        limit = 1 << self.meta["cell_zoom"]
        accepted = []
        for box in rectangles:
            if (not isinstance(box, (list, tuple)) or len(box) != 5
                    or not all(type(v) is int for v in box)):
                raise ValueError("invalid viewport rectangle")
            left, top, right, bottom, known = box
            if (not 0 <= left <= right <= limit or not 0 <= top <= bottom <= limit
                    or (known != -1 and known not in self.meta["zooms"])):
                raise ValueError("viewport outside archive grid or unknown LOD")
            if any(left <= r and right >= l and top <= b and bottom >= t
                   for l, t, r, b, _ in accepted):
                raise ValueError("viewport rectangles must be disjoint")
            accepted.append(box)
        return read_viewport(self.db, zoom, accepted)

    def patches(self, zoom, bbox=None):
        """Load missing blocks. Optional WGS84 bbox selects intersecting cells."""
        if self.meta["mode"] != "progressive":
            raise ValueError("expected a progressive archive")
        where = "z <= ?"
        params = [zoom]
        if bbox is not None:
            west, south, east, north = bbox
            if west > east or south > north:
                raise ValueError("invalid bbox")
            grid = self.meta["grid"]
            step = grid >> self.meta["cell_zoom"]
            left, top = project([west, north], grid)
            right, bottom = project([east, south], grid)
            where += " AND x BETWEEN ? AND ? AND y BETWEEN ? AND ?"
            params.extend(
                [(left - 1) // step, right // step, (top - 1) // step, bottom // step]
            )
        for block, z, parent in self.db.execute(
            "SELECT id,z,parent FROM blocks WHERE " + where + " ORDER BY z,id", params
        ):
            if block in self.loaded:
                continue
            if parent is not None and parent not in self.loaded:
                raise ValueError("missing block dependency")
            coding, size, crc, blob = self.db.execute(
                "SELECT codec,raw_size,crc,data FROM blocks WHERE id=?", (block,)
            ).fetchone()
            changes = dict(codec.decode(codec.unpack(blob, coding, size, crc)))
            for arc, points in changes.items():
                previous = self.vertices.get(arc, {})
                if any(i in previous for i, _ in points):
                    raise ValueError("repeated vertex ordinal across LODs")
            for arc, points in changes.items():
                self.vertices.setdefault(arc, {}).update((i, (z, p)) for i, p in points)
            self.loaded.add(block)
            yield Patch(block, z, changes, len(blob))

    def feature_pages(self, bbox=None):
        """Yield newly resident (page ID, [(input ordinal, feature record)]) pairs."""
        query = "SELECT page FROM features"
        params = []
        if bbox is not None:
            west, south, east, north = bbox
            if west > east or south > north:
                raise ValueError("invalid bbox")
            left, top = project([west, north], self.meta["grid"])
            right, bottom = project([east, south], self.meta["grid"])
            query += " WHERE minx<=? AND maxx>=? AND miny<=? AND maxy>=?"
            params = [right, left, bottom, top]
        for (page,) in self.db.execute(query, params):
            if page not in self._pages:
                (blob,) = self.db.execute(
                    "SELECT data FROM features WHERE page=?", (page,)
                ).fetchone()
                self._pages[page] = json.loads(zstd.ZstdDecompressor().decompress(blob))
                yield page, self._pages[page]

    def geojson(self, zoom):
        """Materialize a full snapshot; patches() is the incremental API."""
        for _ in self.patches(zoom):
            pass
        if zoom < self.meta["zooms"][0]:
            return {"type": "FeatureCollection", "features": []}
        if self.features is None:
            for _ in self.feature_pages():
                pass
            rows = sorted(row for page in self._pages.values() for row in page)
            self.features = [feature for _, feature in rows]
        out = []
        for fid, props, kind, layout, first in self.features:
            if zoom < first:
                continue

            def path(refs):
                visible = []
                for ref in refs:
                    vertices = self.vertices[abs(ref)]
                    ordered = [
                        vertices[i][1]
                        for i in sorted(vertices, reverse=ref < 0)
                        if vertices[i][0] <= zoom
                    ]
                    visible.extend(ordered[1:] if visible else ordered)
                coords = [unproject(p, self.meta["grid"]) for p in visible]
                return coords[0] if kind.endswith("Point") else coords

            out.append(
                dict(
                    type="Feature",
                    id=fid,
                    properties=props,
                    geometry=dict(
                        type=kind, coordinates=transform(layout, path_depth(kind), path)
                    ),
                )
            )
        return dict(type="FeatureCollection", features=out)

    def inspect(self):
        rows = self.db.execute(
            "SELECT z,count(*),sum(vertices),sum(raw_size),sum(length(data)) "
            "FROM blocks GROUP BY z ORDER BY z"
        )
        try:
            index_bytes = self.db.execute(
                "SELECT sum(pgsize) FROM dbstat WHERE name IN "
                "(SELECT name FROM sqlite_master WHERE type='index')"
            ).fetchone()[0]
        except sqlite3.OperationalError:
            index_bytes = None  # Optional SQLite dbstat extension.
        return dict(
            self.meta,
            file_bytes=self.path.stat().st_size,
            index_bytes=index_bytes,
            levels=[
                dict(
                    zip(
                        ("zoom", "blocks", "vertices", "raw_bytes", "compressed_bytes"),
                        r,
                    )
                )
                for r in rows
            ],
        )
