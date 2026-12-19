"""Cell-local feature membership for incremental viewport drawing.

For an even-odd polygon, a curve contributes a vertical curtain down to the
cell bottom. Below that row only the parity of its two endpoint x coordinates
matters. Cell cuts are fixed anchors, so one set of entry intervals serves
every LOD, including empty cells completely inside a polygon or a hole.
"""
from collections import defaultdict
from dataclasses import dataclass
import json
import struct

import zstandard

from . import codec
from .model import path_depth
from .archive import compact, _refs


def _blob(value):
    return codec.pack(compact(value).encode(), "zstd:3")


def write_index(db, records, arcs, cells, step):
    db.executescript("""
        CREATE TABLE local_styles (fid INTEGER PRIMARY KEY, data BLOB NOT NULL);
        CREATE TABLE local_cells (x INTEGER, y INTEGER, last_y INTEGER, data BLOB NOT NULL,
                                  PRIMARY KEY(x,y)) WITHOUT ROWID;
    """)
    owners = {arc: xy for xy, ids in cells.items() for arc in ids}
    columns = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    is_polygon = set()
    inline = {}
    for fid, (source_id, properties, kind, layout, first) in enumerate(records):
        style = [source_id, properties, kind, first]
        touched = set()
        if kind.endswith("Polygon"):
            is_polygon.add(fid)
        for ref in _refs(layout, path_depth(kind)):
            x, y = owners[abs(ref)]
            columns[x][y][fid].append(abs(ref))
            touched.add((x,y))
        # Short features share their cell's compression context. Large objects
        # use a separate row fetched once for the entire viewport.
        if len(touched) <= 2:
            inline[fid] = style
        else:
            db.execute("INSERT INTO local_styles VALUES (?,?)", (fid, _blob(style)))

    for x, rows in columns.items():
        entry = {}
        previous_y = None

        def store(low, high, members):
            data = [[fid, members.get(fid, []), sorted(entry.get(fid, ()))]
                    for fid in sorted(members.keys() | entry.keys())]
            for feature in data:
                if feature[0] in inline:
                    feature.append(inline[feature[0]])
            db.execute("INSERT INTO local_cells VALUES (?,?,?,?)", (x, low, high, _blob(data)))

        for y, members in sorted(rows.items()):
            if entry and previous_y is not None and y > previous_y + 1:
                store(previous_y + 1, y - 1, {})
            store(y, y, members)
            for fid in members.keys() & is_polygon:
                edges = entry.setdefault(fid, set())
                for arc in members[fid]:
                    line = arcs[arc - 1]
                    edges.symmetric_difference_update([line[0][0] - x * step])
                    edges.symmetric_difference_update([line[-1][0] - x * step])
                if not edges:
                    del entry[fid]
            previous_y = y
        if entry:
            raise ValueError("polygon parity did not close within the column")


@dataclass
class Viewport:
    cells: list
    styles: dict
    blocks: list
    stored_bytes: int

    def wire(self):
        header = compact([self.cells, self.styles]).encode()
        chunks = [struct.pack("<I", len(header)), header]
        for z, raw in self.blocks:
            chunks.extend((struct.pack("<BI", z, len(raw)), raw))
        return b"".join(chunks)


def read_viewport(db, zoom, rectangles):
    """Read disjoint inclusive cell rectangles (left,top,right,bottom,known_zoom)."""
    cells = {}
    styles = {}
    blocks = []
    stored = 0
    decoder = zstandard.ZstdDecompressor()
    for left, top, right, bottom, known in rectangles:
        if known >= zoom:
            continue
        if known < 0:
            for x, y, end, data in db.execute(
                "SELECT x,y,last_y,data FROM local_cells WHERE x BETWEEN ? AND ? "
                "AND y<=? AND last_y>=?", (left, right, bottom, top)
            ):
                if (x,y) not in cells:
                    rows = json.loads(decoder.decompress(data))
                    cells[x,y] = [x,y,end,rows]
                    for member in rows:
                        if len(member) == 4:
                            styles[member[0]] = member.pop()
                        else:
                            styles.setdefault(member[0], None)
                    stored += len(data)
        for z, coding, size, crc, blob in db.execute(
            "SELECT z,codec,raw_size,crc,data FROM blocks WHERE x BETWEEN ? AND ? "
            "AND y BETWEEN ? AND ? AND z>? AND z<=?", (left,right,top,bottom,known,zoom)
        ):
            blocks.append((z, codec.unpack(blob, coding, size, crc)))
            stored += len(blob)
    ids = [fid for fid, value in styles.items() if value is None]
    for offset in range(0, len(ids), 500):
        batch = ids[offset:offset+500]
        query = "SELECT fid,data FROM local_styles WHERE fid IN (" + ",".join("?" for _ in batch) + ")"
        for fid, data in db.execute(query, batch):
            styles[fid] = json.loads(decoder.decompress(data))
            stored += len(data)
    return Viewport(list(cells.values()), styles, blocks, stored)
