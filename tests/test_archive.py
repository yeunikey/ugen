import sqlite3

import pytest
from shapely.geometry import shape
from ugen.codec import decode
from ugen.model import DEPTH, project, transform

from ugen import Options, Reader, build

ROAD = [[71.1, 51.1], [71.105, 51.1006], [71.1125, 51.10032], [71.12, 51.1]]
ZOOMS = Options(8, 16, (8, 12, 16), cell_zoom=0)


def feature(kind, coords, **kwargs):
    return dict(
        type="Feature",
        geometry=dict(type=kind, coordinates=coords),
        properties={"name": "Астана"},
        **kwargs,
    )


def test_progressive_roundtrip(tmp_path):
    dest = tmp_path / "region.ulod"
    build(feature("LineString", ROAD, id="road"), dest, ZOOMS)
    with Reader(dest) as r:
        counts = []
        seen = set()
        for z in ZOOMS.zooms:
            added = [
                (arc, i)
                for p in r.patches(z)
                for arc, points in p.arcs.items()
                for i, _ in points
            ]
            assert not seen.intersection(added)
            seen.update(added)
            counts.append(len(added))
        assert counts == [2, 1, 1]
        assert list(r.patches(8)) == list(r.patches(16)) == []
        last = r.geojson(16)
        assert last["features"][0]["id"] == "road"
        assert len(r.geojson(8)["features"][0]["geometry"]["coordinates"]) == 2
        coords = last["features"][0]["geometry"]["coordinates"]
        assert [project(p, ZOOMS.grid) for p in coords] == [
            project(p, ZOOMS.grid) for p in ROAD
        ]
    with Reader(dest) as fresh:
        assert fresh.geojson(16) == last
        # A direct jump must preserve detail even after a coarse export.
        assert len(fresh.geojson(8)["features"][0]["geometry"]["coordinates"]) == 2
        assert fresh.geojson(16) == last
        assert list(fresh.patches(12)) == []


@pytest.mark.parametrize(
    "kind,coords",
    [
        ("Point", ROAD[0]),
        ("MultiPoint", ROAD),
        ("MultiLineString", [ROAD, ROAD[::-1]]),
        (
            "Polygon",
            [
                [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]],
                [[0.1, 0.1], [0.1, 0.2], [0.2, 0.2], [0.2, 0.1], [0.1, 0.1]],
            ],
        ),
        (
            "MultiPolygon",
            [[[[1, 1], [2, 1], [2, 2], [1, 1]]], [[[3, 3], [4, 3], [3, 4], [3, 3]]]],
        ),
    ],
)
def test_shapes_and_codecs(tmp_path, kind, coords):
    outputs = []
    for rule in ("8-11:zstd:19,12-16:none", "8-16:none"):
        options = Options(8, 16, (8, 12, 16), cell_zoom=0, compression=rule)
        p = tmp_path / "test.ulod"
        build(feature(kind, coords), p, options)
        with Reader(p) as r:
            for z in options.zooms:
                assert shape(r.geojson(z)["features"][0]["geometry"]).is_valid
            outputs.append(r.geojson(16))
    assert outputs[0] == outputs[1]
    result = outputs[0]["features"][0]
    assert result["properties"] == {"name": "Астана"}

    def quantize(p):
        return project(p, options.grid)

    assert transform(coords, DEPTH[kind], quantize) == transform(
        result["geometry"]["coordinates"], DEPTH[kind], quantize
    )


def test_shared_edge_and_late_point(tmp_path):
    seam = [[1, 0], [1.01, 0.5], [1, 1]]
    a = [[0, 0], *seam, [0, 1], [0, 0]]
    b = [seam[0], [2, 0], [2, 1], *seam[::-1]]
    source = {
        "type": "FeatureCollection",
        "features": [
            feature("Polygon", [a]),
            feature("Polygon", [b]),
            feature("Point", [4, 4], tippecanoe={"minzoom": 12}),
        ],
    }
    p = tmp_path / "shared.ulod"
    build(source, p, ZOOMS)
    with Reader(p) as r:
        for z in ZOOMS.zooms:
            output = r.geojson(z)["features"]
            assert len(output) == (2 if z < 12 else 3)
            left, right = (shape(f["geometry"]) for f in output[:2])
            assert left.touches(right) and left.intersection(right).length > 0.9
        left, right = r.features[:2]
        assert set(left[3][0]) & {-k for k in right[3][0]}


def test_selection_and_boundary(tmp_path):
    p = tmp_path / "cross.ulod"
    build(feature("LineString", [[-2, 2], [2, 2]]), p, Options(8, 14, cell_zoom=7))
    with Reader(p) as r:
        assert not list(r.patches(14, bbox=[70, 50, 71, 51]))
        assert list(r.patches(14, bbox=[-0.01, 1.9, 0.01, 2.1]))
        path = r.geojson(14)["features"][0]["geometry"]["coordinates"]
        assert any(x == 0 for x, _ in path)


def test_failed_build_and_crc(tmp_path):
    p = tmp_path / "a.ulod"
    build(feature("LineString", ROAD), p, ZOOMS)
    original = p.read_bytes()
    with pytest.raises(ValueError, match="feature 0"):
        build(feature("Polygon", [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]), p)
    assert p.read_bytes() == original
    with sqlite3.connect(p) as db:
        db.execute("UPDATE blocks SET crc=crc+1 WHERE id=1")
    with Reader(p) as r, pytest.raises(ValueError, match="checksum"):
        list(r.patches(16))
    with pytest.raises(ValueError):
        list(decode(bytes([1, 1, 128])))


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(lod_zooms=(8, 8, 14)),
        dict(compression="8-10:none,10-14:zstd:2"),
        dict(minzoom=17),
        dict(error_px=0),
        dict(compression="8-14:zip"),
    ],
)
def test_invalid_options(kwargs):
    with pytest.raises(ValueError):
        Options(**kwargs)


def test_spatial_feature_pages_and_source_audit(tmp_path):
    import json

    from ugen.verify import verify

    fs = [feature("Point", [70 + i / 500, 51], id="repeated") for i in range(130)]
    fs.reverse()
    source = tmp_path / "points.geojson"
    source.write_text(json.dumps({"type": "FeatureCollection", "features": fs}))
    dest = tmp_path / "points.ulod"
    build(source, dest, Options(10, 10))
    with Reader(dest) as r:
        assert list(r.feature_pages([0, 0, 1, 1])) == []
        assert list(r.feature_pages([70, 50.99, 70.001, 51.01]))
        assert list(r.feature_pages([70, 50.99, 70.001, 51.01])) == []
        assert len(r.geojson(10)["features"]) == 130
    assert verify(dest, source)["source_checked"]
    fs[0]["properties"]["name"] = "changed"
    source.write_text(json.dumps({"type": "FeatureCollection", "features": fs}))
    with pytest.raises(ValueError, match="feature 0"):
        verify(dest, source)


def test_bad_feature_number_is_reported(tmp_path):
    with pytest.raises(ValueError, match="feature 1"):
        build(
            {
                "type": "FeatureCollection",
                "features": [feature("Point", [0, 0]), feature("Point", [180, 90])],
            },
            tmp_path / "bad.ulod",
        )
