from collections import defaultdict

import pytest
from shapely.geometry import Point, shape
from ugen import Options, Reader, build
from ugen.codec import decode
from ugen.model import DEPTH, project, transform, unproject


def test_viewport_lod_polygon_parity_and_local_styles(tmp_path):
    opts = Options(2, 6, cell_zoom=3, grid_bits=30, spatial=True)
    step = opts.grid // 8

    def position(x, y):
        return unproject((x*step, y*step), opts.grid)

    def ring(corners):
        return [position(*p) for p in [*corners, corners[0]]]

    shell = ring([(1.3,1.3),(3.4,1.2),(4.7,1.35),(4.7,6.7),(1.3,6.7)])
    hole = ring([(2.2,2.3),(2.2,5.7),(3.6,5.7),(3.6,2.3)])
    remote = ring([(6.1,1.2),(6.5,1.2),(6.3,1.7)])
    features = [
        dict(type="Feature",id="same",properties={"role":"park"},geometry=dict(
            type="MultiPolygon",coordinates=[[shell,hole],[remote]])),
        dict(type="Feature",id="same",properties={"role":"station"},
             tippecanoe={"minzoom":5},geometry=dict(type="Point",coordinates=position(6.5,6.5))),
    ]
    path = tmp_path / "area.ulod"
    build(dict(type="FeatureCollection",features=features),path,opts)
    with Reader(path) as r:
        for zoom in (2,4,6):
            geometry = r.geojson(zoom)["features"][0]["geometry"]
            projected = transform(geometry["coordinates"], DEPTH[geometry["type"]],
                                  lambda p: project(p, opts.grid))
            full = shape(dict(geometry, coordinates=projected))
            for cy in range(1,7):
                for cx in range(1,7):
                    packet = r.viewport(zoom, [[cx,cy,cx,cy,-1]])
                    arcs = defaultdict(list)
                    for _,raw in packet.blocks:
                        for arc, new_points in decode(raw):
                            arcs[arc].extend(new_points)
                    for dx,dy in ((.17,.39),(.61,.83)):
                        px,py=(cx+dx)*step,(cy+dy)*step
                        inside=False
                        for _,_,_,members in packet.cells:
                            for fid,refs,spans in members:
                                if fid != 0:
                                    continue
                                inside ^= sum(edge <= dx*step for edge in spans)%2 == 1
                                for ref in refs:
                                    points=[p for _,p in sorted(arcs[ref])]
                                    for (x,y),(u,v) in zip(points,points[1:]):
                                        if (x<=px<u or u<=px<x) and y+(px-x)*(v-y)/(u-x)<py:
                                            inside = not inside
                        assert inside == full.contains(Point(px, py))
        assert r.viewport(6, [[2,4,2,4,-1]]).styles.keys() == {0}
        updates = r.viewport(6, [[1,1,7,7,2]])
        assert not updates.cells and not updates.styles
        assert all(z>2 for z,_ in updates.blocks)
        assert r.viewport(6, [[1,1,7,7,6]]).stored_bytes == 0
        with pytest.raises(ValueError, match="disjoint"):
            r.viewport(6, [[1,1,2,2,-1],[2,2,3,3,-1]])


@pytest.mark.parametrize('local, nested', [(True, False), (False, False), (True, True)])
def test_repair_crossing_or_displaced_hole(local, nested):
    """Only the bottom chord crosses. A displaced hole needs the fallback."""
    from ugen.topology import preserve_members, coordinates
    from shapely.geometry import Polygon

    arcs = [
        [(0,0), (5,-6), (10,0)], [(10,0), (10,10)],
        [(10,10), (5,11), (0,10)], [(0,10), (0,0)],
    ]
    y = -3 if nested else -1
    corners = [(4,y), (6,y), (6,y+2), (4,y+2), (4,y)]
    arcs.extend([[a,b] for a,b in zip(corners,corners[1:])])
    layout = [[1,2,3,4], [5,6,7,8]]
    records = [[1, {}, 'Polygon', layout, 8]]
    births = [[8,14,8] if len(arc)==3 else [8,8] for arc in arcs]
    preserve_members(records, arcs, births, [8,14], local)
    assert births[0][1] == 8
    assert births[2][1] == (14 if local and not nested else 8)
    for level in (8,14):
        shell, hole = [coordinates(r, arcs, births, level) for r in layout]
        assert Polygon(shell, [hole]).is_valid
