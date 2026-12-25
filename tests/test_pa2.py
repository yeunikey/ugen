"""Replay a shared border with one reader and compare against cold reads."""

from shapely.geometry import shape

from ugen import Options, Reader, build


def test_revisit(tmp_path):
    seam = [[1, 0], [1.0001, 0.5], [1, 1]]
    rings = [[[0, 0], *seam, [0, 1], [0, 0]], [seam[0], [2, 0], [2, 1], *seam[::-1]]]
    source = {
        "type": "FeatureCollection",
        "features": [
            dict(type="Feature", properties={}, geometry=dict(type="Polygon", coordinates=[ring]))
            for ring in rings
        ],
    }
    path = tmp_path / "pair.ulod"
    build(source, path, Options(8, 16, (8, 12, 16), cell_zoom=0))
    payloads = []
    seen = set()
    with Reader(path) as reader:
        for z in (8, 12, 16, 8, 16):
            patches = list(reader.patches(z))
            payloads.append(sum(p.payload_bytes for p in patches))
            for patch in patches:
                for arc, points in patch.arcs.items():
                    for pos, _ in points:
                        assert (arc, pos) not in seen
                        seen.add((arc, pos))
            current = reader.geojson(z)
            with Reader(path) as cold:
                assert current == cold.geojson(z)
            a, b = (shape(f["geometry"]) for f in current["features"])
            assert a.is_valid and b.is_valid and a.touches(b)
            assert a.intersection(b).length > 0.9
            print(f"z{z}  new geometry: {payloads[-1]} B  shared border: OK  cold match: OK")
    assert payloads[0] > 0 and sum(payloads[1:3]) > 0
    assert payloads[3:] == [0, 0]
