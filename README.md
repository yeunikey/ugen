![ugen • One river, refined from 6 to 19 to 97 vertices](docs/river.svg)

# ugen

**Compile regional GeoJSON into a single progressive vector map.** A uLOD archive stores a coarse shape and the vertices needed to refine it at higher zooms. Read it from Python, explore it in a browser or export a level back to GeoJSON.

[Русское руководство](docs/README.ru.md) · [Sample archives](examples/) · [Release notes](CHANGELOG.md) · [Python 3.9+](pyproject.toml)

## Try a map

From the repository root, run the following commands on macOS or Linux. On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python examples/refine.py
ugen inspect --web examples/districts.ulod
```

The viewer opens on localhost. Pan across the shared boundary and zoom in. The spatial reader requests data for the visible cells. Press Ctrl+C in the terminal to stop the server. Use the blank background to stay offline. Optional basemaps request tiles from external providers.

## How uLOD works

The diagram above shows three exports of the same synthetic river at a fixed scale. Gold dots mark vertices retained from the previous level. Green dots mark newly decoded vertices.

| Requested zoom | New geometry blocks | Added vertices | Visible vertices | Export |
| --- | ---: | ---: | ---: | --- |
| 6 | 1 | 6 | 6 | [Base](examples/river-z6.geojson) |
| 9 | 1 | 13 | 19 | [Bends](examples/river-z9.geojson) |
| 12 | 1 | 78 | 97 | [Full detail](examples/river-z12.geojson) |
| 6 again | 0 | 0 | 6 | Cached |
| 12 again | 0 | 0 | 97 | Cached |

Each vertex has a position in its arc and a first visible zoom. If a coarse arc contains positions `0, 4, 7`, a patch containing `2, 6` gives `0, 2, 4, 6, 7`. On zoom-out, the reader filters by visibility and keeps the decoded blocks until it closes. The counts above come from [this script](examples/refine.py) using a single reader.

## Build your own archive

```sh
ugen build examples/river.geojson -o demo.ulod --minzoom 6 --maxzoom 12 --lod-zooms 6,9,12 --cell-zoom 6
ugen inspect demo.ulod
ugen verify demo.ulod --source examples/river.geojson
ugen export demo.ulod --zoom 9 > bends.geojson
ugen view demo.ulod -o demo.html --no-open
```

Open `demo.html` for a self-contained preview with every level embedded. The CLI uses SQLite for storage and Zstandard by default for geometry blocks. Choose an archive layout based on how you plan to read it.

| Layout | Build flag | Read path |
| --- | --- | --- |
| v1 · Progressive | Default | Load arc patches across the region or filter by bounding box. |
| v2 · Spatial | `--spatial` | Request visible grid cells with polygon fill information and per-window refinement. |

## Python

```python
from ugen import Reader

with Reader("examples/river.ulod") as reader:
    for zoom in (6, 9, 12, 6, 12):
        patches = list(reader.patches(zoom))
        print(zoom, sum(p.payload_bytes for p in patches))
    snapshot = reader.geojson(9)
```

The byte count covers newly read geometry payloads. Metadata, indexes and feature pages take additional space. See the [spatial example](examples/README.md) for window coordinates and cache handling.

## Data limits

Use regional WGS84 GeoJSON with 2D points, lines, polygons or their multi-geometries. The compiler holds the input and topology in memory. Validate polygons before compiling and split antimeridian crossings. Shared boundaries need matching input vertices.

The finest level reconstructs the quantized geometry after adjacent duplicate removal and grid splits. These steps can change coordinate values and vertex counts. The simplification target defaults to one pixel on a 512 px tile. Polygon validity checks can retain extra vertices.

## Development

```sh
python -m pip install -e '.[test]'
python -m pytest -q
```

To replay the shared polygon boundary and compare session reads with fresh reads, run `python docs/pa2/compare.py` from this directory. See the [experiment notes](docs/pa2/F.md) for the pass conditions and measurement scope.

Start with [topology](src/ugen/topology.py), [block encoding](src/ugen/codec.py) and the [reader](src/ugen/reader.py). The bundled viewer includes [Leaflet under BSD-2-Clause](src/ugen/view_assets/LICENSE).
