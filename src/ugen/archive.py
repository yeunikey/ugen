"""Atomic SQLite writer. All geometry in a page shares a spatial cell."""

import json
import os
import sqlite3
import tempfile
from collections import defaultdict
from pathlib import Path
from zlib import crc32

from . import codec
from .model import Options, path_depth, unproject

SCHEMA = """
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE features (
 page INTEGER PRIMARY KEY, minx INTEGER, miny INTEGER, maxx INTEGER, maxy INTEGER, data BLOB NOT NULL
);
CREATE TABLE blocks (
 id INTEGER PRIMARY KEY, x INTEGER, y INTEGER, page INTEGER, z INTEGER,
 parent INTEGER REFERENCES blocks(id), codec TEXT, vertices INTEGER, raw_size INTEGER,
 crc INTEGER, data BLOB NOT NULL, UNIQUE(x,y,page,z)
);
CREATE INDEX levels ON blocks(z,x,y);
"""


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _refs(layout, depth):
    if depth:
        for part in layout:
            yield from _refs(part, depth - 1)
    else:
        yield from layout


def _spatial_key(bounds, grid):
    # Interleave 16 bits per axis for compact, spatially coherent property pages.
    x = min(65535, (bounds[0] + bounds[2]) * 32768 // grid)
    y = min(65535, (bounds[1] + bounds[3]) * 32768 // grid)
    key = 0
    for bit in range(16):
        key |= ((x >> bit) & 1) << (2 * bit)
        key |= ((y >> bit) & 1) << (2 * bit + 1)
    return key


def _feature_pages(records, bounds, grid):
    # Sort small feature pages by location. The original row number restores
    # input order for export, even when source feature IDs are duplicated.
    items = []
    for ordinal, record in enumerate(records):
        rectangles = [
            bounds[abs(ref) - 1] for ref in _refs(record[3], path_depth(record[2]))
        ]
        box = _union(rectangles)
        items.append((box, ordinal, record))
    items.sort(key=lambda item: _spatial_key(item[0], grid))
    for i in range(0, len(items), 64):
        page = items[i : i + 64]
        bbox = _union([row[0] for row in page])
        raw = compact([[ordinal, record] for _, ordinal, record in page]).encode()
        yield (i // 64, *bbox, codec.pack(raw, "zstd:3"))


def _union(bounds):
    return (
        min(b[0] for b in bounds),
        min(b[1] for b in bounds),
        max(b[2] for b in bounds),
        max(b[3] for b in bounds),
    )


def build(source, output, options=None):
    """Generate a single uLOD archive from a GeoJSON dict or path."""
    return _build(source, output, options or Options(), snapshots=False)


def _build(source, output, options, snapshots):
    from .topology import compile_topology

    output = Path(output)
    if isinstance(source, (str, os.PathLike)):
        if output.resolve() == Path(source).resolve():
            raise ValueError("input and output must differ")
        with open(source, encoding="utf8") as f:
            source = json.load(f)
    records, arcs, births = compile_topology(source, options)
    del source
    step = options.grid >> options.cell_zoom
    cells = defaultdict(list)
    bounds = []
    for arc, points in enumerate(arcs, 1):
        # Split points lie exactly on cell edges. Use the path bounds midpoint
        # (its endpoints alone can both lie on the same edge).
        xs, ys = zip(*points)
        bounds.append((min(xs), min(ys), max(xs), max(ys)))
        cells[
            ((min(xs) + max(xs)) // (2 * step), (min(ys) + max(ys)) // (2 * step))
        ].append(arc)
    codecs = options.codecs()
    fd, tmp = tempfile.mkstemp(dir=output.parent, prefix="." + output.name + "-")
    os.close(fd)
    try:
        db = sqlite3.connect(tmp)
        try:
            db.execute("PRAGMA page_size=1024")
            db.executescript(SCHEMA)
            meta = dict(
                version=2 if options.spatial else 1,
                grid=options.grid,
                cell_zoom=options.cell_zoom,
                projection="EPSG:3857",
                zooms=options.zooms,
                features=len(records),
                arcs=len(arcs),
                mode="snapshots" if snapshots else "progressive",
                error_px=options.error_px,
                codecs=codecs,
            )
            if options.spatial:
                from .spatial import write_index
                write_index(db, records, arcs, cells, step)
                meta["contours"] = sorted({r[1]["ContourMin"] for r in records
                                           if r[1] and type(r[1].get("ContourMin")) in (int, float)})
                meta["osm"] = any(r[1] and "osm_id" in r[1] for r in records)
            if bounds:
                left, top, right, bottom = _union(bounds)
                west, south = unproject((left, bottom), options.grid)
                east, north = unproject((right, top), options.grid)
                meta["bbox"] = [west, south, east, north]
            meta["features_by_zoom"] = {
                z: sum(r[4] == z for r in records) for z in options.zooms
            }
            db.executemany(
                "INSERT INTO metadata VALUES (?,?)",
                [(k, compact(v)) for k, v in meta.items()],
            )
            db.executemany(
                "INSERT INTO features VALUES (?,?,?,?,?,?)",
                _feature_pages(records, bounds, options.grid),
            )
            for (x, y), ids in sorted(cells.items()):
                for page in range(0, len(ids), 256):
                    groups = defaultdict(list)
                    for arc in ids[page : page + 256]:
                        levels = births[arc - 1]
                        at = defaultdict(list)
                        for i, (p, z) in enumerate(zip(arcs[arc - 1], levels)):
                            at[z].append((i, p))
                        for z, vertices in at.items():
                            groups[z].append((arc, vertices))
                    parent = None
                    for z in options.zooms:
                        groups_z = groups[z]
                        if snapshots:
                            groups_z = []
                            for arc in ids[page : page + 256]:
                                visible = [
                                    (i, p)
                                    for i, p in enumerate(arcs[arc - 1])
                                    if births[arc - 1][i] <= z
                                ]
                                if visible:
                                    groups_z.append((arc, visible))
                        if not groups_z:
                            continue
                        raw = codec.encode(groups_z)
                        row = (
                            x,
                            y,
                            page // 256,
                            z,
                            parent,
                            codecs[z],
                            sum(len(v) for _, v in groups_z),
                            len(raw),
                            crc32(raw),
                            codec.pack(raw, codecs[z]),
                        )
                        cur = db.execute(
                            "INSERT INTO blocks VALUES(NULL,?,?,?,?,?,?,?,?,?,?)", row
                        )
                        if not snapshots:
                            parent = cur.lastrowid
            db.commit()
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("SQLite integrity check failed")
        finally:
            db.close()
        os.replace(tmp, output)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
