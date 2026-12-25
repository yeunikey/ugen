"""Run from the ugen root with Python, pytest, shapely and ugen installed."""
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from ugen import Reader

with TemporaryDirectory() as tmp:
    folder = Path(tmp)
    runpy.run_path("tests/test_pa2.py")["test_revisit"](folder)
    archive = folder / "pair.ulod"
    warm, fresh = [], []
    with Reader(archive) as session:
        for z in (8, 12, 16, 8, 16):
            with Reader(archive) as new:
                for r, values in [(session, warm), (new, fresh)]:
                    values.append(sum(p.payload_bytes for p in r.patches(z)))
                assert session.geojson(z) == new.geojson(z)
    for label, values in (("Single reader", warm), ("Reopened", fresh)):
        print(label, values, sum(values), "geometry bytes")
