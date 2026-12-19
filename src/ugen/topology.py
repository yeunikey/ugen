"""Build shared arcs before choosing the birth zoom of each vertex."""

from collections import defaultdict
from fractions import Fraction
from itertools import groupby

from .model import DEPTH, path_depth, project, transform


def cut_segment(a, b, step):
    # Use an exact parameter so traversing a boundary in reverse gives the same cut.
    cuts = set()
    for start, end in zip(a, b):
        low, high = sorted((start, end))
        for edge in range((low // step + 1) * step, high, step):
            cuts.add(Fraction(edge - start, end - start))
    for t in sorted(cuts):
        yield tuple(round(start + t * (end - start)) for start, end in zip(a, b))


def prepare_path(points, closed, grid, step):
    if closed and points[0] != points[-1]:
        raise ValueError("unclosed polygon ring")
    path = [points[0]]
    for a, b in zip(points, points[1:]):
        if abs(a[0] - b[0]) > grid // 2:
            raise ValueError("antimeridian crossing")
        path.extend(cut_segment(a, b, step))
        path.append(b)
    path = [k for k, _ in groupby(path)]
    if len(set(path)) < (3 if closed else 2):
        raise ValueError("degenerate geometry after quantization")
    return path


def parts(layout):
    if isinstance(layout[0], tuple):
        yield layout
    else:
        for child in layout:
            yield from parts(child)


def coordinates(refs, arcs, births=None, zoom=None):
    points = []
    for ref in refs:
        index = abs(ref) - 1
        path = arcs[index]
        if births is not None:
            path = [p for p, z in zip(path, births[index]) if z <= zoom]
        if ref < 0:
            path = path[::-1]
        points.extend(path[1:] if points else path)
    return points


def birth_levels(path, options, thresholds):
    levels = [options.maxzoom] * len(path)
    levels[0] = levels[-1] = options.minzoom
    # Iterative Douglas-Peucker. Descendants cannot precede their parent.
    stack = [(0, len(path) - 1, options.minzoom)]
    while stack:
        left, right, parent = stack.pop()
        if right <= left + 1 or parent == options.maxzoom:
            continue
        x, y = path[left]
        dx, dy = path[right][0] - x, path[right][1] - y
        length = dx * dx + dy * dy
        best = -1
        for i in range(left + 1, right):
            vx, vy = path[i][0] - x, path[i][1] - y
            t = max(0, min(1, (vx * dx + vy * dy) / length)) if length else 0
            error = (vx - t * dx) ** 2 + (vy - t * dy) ** 2
            if error > best:
                best, pivot = error, i
        z = next(
            (
                z
                for z, tolerance_squared in thresholds
                if z >= parent and best > tolerance_squared
            ),
            options.maxzoom,
        )
        levels[pivot] = z
        stack.extend([(left, pivot, z), (pivot, right, z)])
    return levels


def compile_topology(document, options):
    if not isinstance(document, dict):
        raise ValueError("expected a GeoJSON object")
    if document.get("type") == "FeatureCollection" and not isinstance(
        document.get("features"), list
    ):
        raise ValueError("FeatureCollection requires a features array")
    features = (
        document["features"]
        if document.get("type") == "FeatureCollection"
        else [document]
    )
    grid = options.grid
    step = grid >> options.cell_zoom
    neighbors, anchors, records = defaultdict(set), set(), []
    for fid, item in enumerate(features):
        try:
            feature = (
                item
                if item["type"] == "Feature"
                else {"geometry": item, "properties": {}}
            )
            geom = feature["geometry"]
            kind = geom["type"]
            coords = transform(
                geom["coordinates"], DEPTH[kind], lambda p: project(p, grid)
            )
            point = kind.endswith("Point")
            ring = kind.endswith("Polygon")
            if point:
                layout = transform(coords, path_depth(kind), lambda p: [p])
            else:
                layout = transform(
                    coords,
                    path_depth(kind),
                    lambda p: prepare_path(p, ring, grid, step),
                )
                if ring:
                    from shapely.geometry import shape
                    from shapely.validation import explain_validity

                    polygon = shape(dict(type=kind, coordinates=layout))
                    if not polygon.is_valid:
                        raise ValueError(explain_validity(polygon))
                for path in parts(layout):
                    anchors.update((path[0], path[-1]))
                    if path[0] == path[-1]:
                        # Three stable anchors keep a closed ring refinable.
                        n = len(path) - 1
                        anchors.update((path[n // 3], path[2 * n // 3]))
                    for a, b in zip(path, path[1:]):
                        neighbors[a].add(b)
                        neighbors[b].add(a)
            visibility = feature.get("tippecanoe", {})
            if not isinstance(visibility, dict):
                raise ValueError("tippecanoe options must be an object")
            if feature.get("properties") is not None and not isinstance(
                feature["properties"], dict
            ):
                raise ValueError("properties must be an object or null")
            first = visibility.get("minzoom", options.minzoom)
            if type(first) is not int:
                raise ValueError("feature minzoom must be an integer")
            visible = next((z for z in options.zooms if z >= first), None)
            if visible is not None:
                records.append(
                    [
                        feature.get("id", fid),
                        feature.get("properties"),
                        kind,
                        layout,
                        visible,
                    ]
                )
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            raise ValueError(f"feature {fid}: {exc}") from exc

    anchors.update(
        p
        for p, adj in neighbors.items()
        if len(adj) != 2 or p[0] % step == 0 or p[1] % step == 0
    )
    del neighbors
    arcs, arc_ids = [], {}

    def intern(path):
        key = tuple(path)
        reverse = key[::-1]
        canonical = min(key, reverse)
        if canonical not in arc_ids:
            arc_ids[canonical] = len(arcs) + 1
            arcs.append(canonical)
        return arc_ids[canonical] * (1 if key == canonical else -1)

    def split(path):
        if len(path) == 1:
            return [intern(path)]
        start, refs = 0, []
        for i in range(1, len(path)):
            if path[i] in anchors:
                refs.append(intern(path[start : i + 1]))
                start = i
        return refs

    for record in records:
        record[3] = transform(record[3], path_depth(record[2]), split)
    del arc_ids, anchors
    first_zoom = [options.maxzoom] * len(arcs)
    for _, _, kind, layout, first in records:

        def mark(refs):
            for ref in refs:
                i = abs(ref) - 1
                first_zoom[i] = min(first_zoom[i], first)

        transform(layout, path_depth(kind), mark)
    thresholds = [
        (z, (options.error_px * grid / (512 << z)) ** 2) for z in options.zooms
    ]
    births = [
        [max(z, first) for z in birth_levels(path, options, thresholds)]
        for path, first in zip(arcs, first_zoom)
    ]
    validate = preserve_members if options.spatial else _preserve_valid_polygons
    if options.spatial:
        validate(records, arcs, births, options.zooms, options.local_repair)
    else:
        validate(records, arcs, births, options.zooms)
    return records, arcs, births


def _preserve_valid_polygons(records, arcs, births, zooms):
    polygons = [r for r in records if r[2].endswith("Polygon")]
    if not polygons:
        return
    from shapely.geometry import shape

    # Pin arcs of invalid coarse polygons. Shared arcs affect both consumers;
    # recheck until the topology reaches a fixed point.
    changed = True
    while changed:
        changed = False
        for _, _, kind, layout, first in polygons:
            for z in zooms[:-1]:
                if z < first:
                    continue

                def make_ring(refs):
                    return coordinates(refs, arcs, births, z)

                rings = transform(layout, path_depth(kind), make_ring)
                polys = [rings] if kind == "Polygon" else rings
                if (
                    all(len(r) >= 4 for poly in polys for r in poly)
                    and shape(dict(type=kind, coordinates=rings)).is_valid
                ):
                    continue
                for poly in [layout] if kind == "Polygon" else layout:
                    for refs in poly:
                        for ref in refs:
                            i = abs(ref) - 1
                            if max(births[i]) > z:
                                births[i] = [min(v, z) for v in births[i]]
                                changed = True


def conflicting_members(parts):
    from shapely import STRtree
    from shapely.geometry import MultiPolygon

    invalid = {i for i, part in enumerate(parts) if part is None or not part.is_valid}
    if invalid or len(parts) == 1 or MultiPolygon(parts).is_valid:
        return invalid
    # Valid members may still overlap, nest, or share an edge. Sharing isolated
    # points is permitted. Test candidate pairs using the same GEOS rule.
    tree = STRtree(parts)
    for i, part in enumerate(parts):
        for j in tree.query(part, predicate="intersects"):
            if i < j and not MultiPolygon([part, parts[j]]).is_valid:
                invalid.update((i, int(j)))
    # Some collection-wide constraints may require more than a pair.
    return invalid or set(range(len(parts)))


def conflict_arcs(indices, arcs, births, zoom):
    """Find non-simple arcs and intersections beyond shared endpoints."""
    import shapely
    from shapely.geometry import LineString

    ids = sorted(indices)
    lines = [LineString([p for p, z in zip(arcs[i], births[i]) if z <= zoom])
             for i in ids]
    marked = {ids[i] for i, simple in enumerate(shapely.is_simple(lines)) if not simple}
    tree = shapely.STRtree(lines)
    a, b = tree.query(lines, predicate="intersects")
    pairs = a < b
    a, b = a[pairs], b[pairs]
    # A touch may also be a T junction. Unresolved conflicts are checked
    # again by GEOS on the reconstructed polygon in preserve_members.
    crossing = ~shapely.touches(tree.geometries[a], tree.geometries[b])
    marked.update(ids[i] for i in a[crossing])
    marked.update(ids[i] for i in b[crossing])
    return marked


def preserve_members(records, arcs, births, zooms, local_repair=True):
    from shapely.geometry import Polygon

    layouts = [(layout if kind == "MultiPolygon" else [layout], first)
               for _, _, kind, layout, first in records if kind.endswith("Polygon")]
    for zoom in zooms[:-1]:
        # Another feature can share any repaired arc. Revalidate the entire
        # visible layer at this zoom after each pass with changes.
        while True:
            changed = False
            for members, first in layouts:
                if first > zoom:
                    continue
                shapes = []
                for rings in members:
                    paths = [coordinates(r, arcs, births, zoom) for r in rings]
                    shapes.append(Polygon(paths[0], paths[1:])
                                  if all(len(path) >= 4 for path in paths) else None)
                invalid = conflicting_members(shapes)
                if not invalid:
                    continue
                involved = {abs(ref) - 1 for i in invalid
                            for ring in members[i] for ref in ring}
                pending = {i for i in involved if max(births[i]) > zoom}
                if not pending:
                    raise ValueError("invalid polygon cannot be repaired at full resolution")
                # Recheck all features even if only one shared arc changes.
                # Pin the whole conflicting set only if local repair stalls.
                local = conflict_arcs(involved, arcs, births, zoom) if local_repair else set()
                for arc in (pending & local) or pending:
                    births[arc] = [min(z, zoom) for z in births[arc]]
                    changed = True
            if not changed:
                break
