# Sample maps

Both datasets are synthetic. Their coordinates illustrate the format and have no geographic authority.

| Map | Input | SQLite archive | What to inspect |
| --- | --- | --- | --- |
| Willow | [LineString](river.geojson) | [river.ulod](river.ulod) | One arc refined at three levels |
| West and East | [Two polygons](districts.geojson) | [districts.ulod](districts.ulod) | Shared boundary and local polygon fills |

## Reproduce the samples

Run from the repository root after [installation](../README.md#try-a-map). These commands rebuild the example files in place.

```sh
ugen build examples/river.geojson -o examples/river.ulod --minzoom 6 --maxzoom 12 --lod-zooms 6,9,12 --cell-zoom 6
ugen build examples/districts.geojson -o examples/districts.ulod --spatial --minzoom 6 --maxzoom 12
for z in 6 9 12; do
  ugen export examples/river.ulod --zoom "$z" > "examples/river-z$z.geojson"
done
python docs/diagram.py
python examples/refine.py
python -m pytest -q tests/test_examples.py
```

## Read one cell

The districts archive uses a z12 XYZ grid. Each rectangle contains inclusive left, top, right and bottom cell indices followed by the level already held by the client. Use -1 for a cold request.

```python
from ugen import Reader

with Reader("examples/districts.ulod") as reader:
    for target, known in [(6, -1), (12, 6), (12, 12)]:
        packet = reader.viewport(target, [(2861, 1369, 2861, 1369, known)])
        print(target, len(packet.blocks), packet.stored_bytes)
```

Keep previous blocks on the client. The last request has no new geometry blocks. For a working renderer, see [spatial.js](../src/ugen/view_assets/spatial.js).
