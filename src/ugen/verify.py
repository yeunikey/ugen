"""Audit all levels and optionally check the reconstructed source vertex sequence."""

import json

from .model import DEPTH, path_depth, project, transform
from .reader import Reader
from .topology import prepare_path


def verify(path, source=None):
    with Reader(path) as reader:
        meta = reader.meta
        stats = []
        for zoom in meta["zooms"]:
            blocks = vertices = 0
            for patch in reader.patches(zoom):
                blocks += 1
                vertices += sum(len(v) for v in patch.arcs.values())
            stats.append(dict(zoom=zoom, new_blocks=blocks, new_vertices=vertices))
        final_zoom = meta["zooms"][-1]
        if list(reader.patches(final_zoom)):
            raise ValueError("resident zoom replay returned geometry")
        final = reader.geojson(final_zoom)["features"]
        if len(final) != meta["features"] or len(reader.vertices) != meta["arcs"]:
            raise ValueError("incomplete archive")
        if source is not None:
            with open(source, encoding="utf8") as file:
                document = json.load(file)
            inputs = (
                document["features"]
                if document.get("type") == "FeatureCollection"
                else [document]
            )
            current = iter(final)
            grid = meta["grid"]
            step = grid >> meta["cell_zoom"]

            def quantize(p):
                return project(p, grid)

            for index, item in enumerate(inputs):
                f = (
                    item
                    if item["type"] == "Feature"
                    else dict(geometry=item, properties={})
                )
                if (
                    f.get("tippecanoe", {}).get("minzoom", meta["zooms"][0])
                    > final_zoom
                ):
                    continue
                actual = next(current, None)
                geometry = f["geometry"]
                kind = geometry["type"]
                expected = transform(geometry["coordinates"], DEPTH[kind], quantize)
                if not kind.endswith("Point"):
                    expected = transform(
                        expected,
                        path_depth(kind),
                        lambda p: prepare_path(p, kind.endswith("Polygon"), grid, step),
                    )
                if (
                    actual is None
                    or actual["id"] != f.get("id", index)
                    or actual["properties"] != f.get("properties")
                    or actual["geometry"]["type"] != kind
                    or transform(
                        actual["geometry"]["coordinates"], DEPTH[kind], quantize
                    )
                    != expected
                ):
                    raise ValueError(f"reconstruction mismatch at feature {index}")
            if next(current, None) is not None:
                raise ValueError("unexpected extra features")
        return dict(
            features=len(final),
            arcs=len(reader.vertices),
            levels=stats,
            replay_blocks=0,
            source_checked=source is not None,
        )
