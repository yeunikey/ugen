"""Trace the actual geometry blocks read during a short zoom sequence."""
from pathlib import Path

from ugen import Reader

with Reader(Path(__file__).with_name("river.ulod")) as reader:
    print("zoom  blocks  new vertices  visible vertices")
    for zoom in (6, 9, 12, 6, 12):
        blocks = list(reader.patches(zoom))
        added = sum(len(points) for block in blocks for points in block.arcs.values())
        line = reader.geojson(zoom)["features"][0]["geometry"]["coordinates"]
        print(f"{zoom:4}  {len(blocks):6}  {added:12}  {len(line):16}")
