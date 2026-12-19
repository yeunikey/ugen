import json
from pathlib import Path

import pytest

from ugen import Reader
from ugen.verify import verify

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("name", ["river", "districts"])
def test_source(name):
    assert verify(EXAMPLES / f"{name}.ulod", EXAMPLES / f"{name}.geojson")["source_checked"]


def test_river_trace():
    with Reader(EXAMPLES / "river.ulod") as reader:
        for z, expected in [(6, 6), (9, 13), (12, 78), (6, 0), (12, 0)]:
            assert sum(len(v) for p in reader.patches(z) for v in p.arcs.values()) == expected
            actual = reader.geojson(z)
            expected = json.loads((EXAMPLES / f"river-z{z}.geojson").read_text())
            # Inverse Mercator can differ by a few ulps between math libraries.
            points = actual["features"][0]["geometry"].pop("coordinates")
            reference = expected["features"][0]["geometry"].pop("coordinates")
            assert actual == expected
            assert len(points) == len(reference)
            for point, target in zip(points, reference):
                assert point == pytest.approx(target, abs=1e-12, rel=0)


def test_local_read():
    with Reader(EXAMPLES / "districts.ulod") as reader:
        assert reader.viewport(12, [(2861, 1369, 2861, 1369, -1)]).blocks
