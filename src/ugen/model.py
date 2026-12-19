"""Geometry layout, coordinate grid and zoom options."""

import math
from dataclasses import dataclass
from typing import Optional

DEPTH = dict(
    Point=0, MultiPoint=1, LineString=1, MultiLineString=2, Polygon=2, MultiPolygon=3
)
LIMIT = math.degrees(math.atan(math.sinh(math.pi)))


@dataclass(frozen=True)
class Options:
    minzoom: int = 0
    maxzoom: int = 14
    lod_zooms: tuple = ()
    error_px: float = 1.0
    compression: str = ""
    cell_zoom: Optional[int] = None
    grid_bits: Optional[int] = None
    spatial: bool = False
    local_repair: bool = True

    def __post_init__(self):
        if type(self.spatial) is not bool:
            raise ValueError("spatial must be a boolean")
        if type(self.local_repair) is not bool:
            raise ValueError("local_repair must be a boolean")
        if self.cell_zoom is None and type(self.maxzoom) is int:
            default = min(14, self.maxzoom) if self.spatial else 12
            object.__setattr__(self, "cell_zoom", default)
        if any(
            type(z) is not int
            for z in (self.minzoom, self.maxzoom, self.cell_zoom, *self.lod_zooms)
        ):
            raise ValueError("zooms must be integers")
        if not (0 <= self.minzoom <= self.maxzoom <= 22 and 0 <= self.cell_zoom <= 22):
            raise ValueError("zoom outside 0..22 or reversed range")
        if not (0 < self.error_px and math.isfinite(self.error_px)):
            raise ValueError("error_px must be positive and finite")
        if (
            tuple(sorted(set(self.zooms))) != self.zooms
            or self.zooms[0] != self.minzoom
            or self.zooms[-1] != self.maxzoom
        ):
            raise ValueError("LOD steps must increase and include both endpoints")
        self.codecs()

    @property
    def zooms(self):
        return tuple(self.lod_zooms) or tuple(range(self.minzoom, self.maxzoom + 1))

    @property
    def grid(self):
        # Power of two, at least 1/8 target pixel at maximum zoom.
        bits = max(
            self.cell_zoom,
            self.maxzoom + 9 + max(3, math.ceil(-math.log2(self.error_px)) + 3),
        )
        if self.grid_bits is not None:
            if type(self.grid_bits) is not int or self.grid_bits < bits:
                raise ValueError(
                    f"grid_bits must be an integer of at least {bits} for this tolerance"
                )
            bits = self.grid_bits
        if bits > 48:
            raise ValueError("requested precision exceeds the supported grid")
        return 1 << bits

    def codecs(self):
        result = {}
        for rule in filter(None, self.compression.split(",")):
            span, codec = rule.split(":", 1)
            ends = list(map(int, span.split("-")))
            if len(ends) > 2 or not self.minzoom <= ends[0] <= ends[-1] <= self.maxzoom:
                raise ValueError("invalid compression range: " + span)
            if codec != "none" and codec not in {f"zstd:{i}" for i in range(1, 20)}:
                raise ValueError("invalid codec: " + codec)
            for z in range(ends[0], ends[-1] + 1):
                if z in result:
                    raise ValueError("overlapping compression rules")
                result[z] = codec
        return {z: result.get(z, "zstd:3") for z in self.zooms}


def project(coord, grid):
    if len(coord) != 2 or any(type(v) not in (int, float) for v in coord):
        raise ValueError("expected a pair of numeric coordinates")
    lon, lat = coord
    if not (-180 <= lon <= 180 and -LIMIT <= lat <= LIMIT):
        raise ValueError("coordinates outside Web Mercator")
    return (
        round((lon + 180) / 360 * grid),
        round((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * grid),
    )


def unproject(point, grid):
    x, y = point
    return [
        x / grid * 360 - 180,
        math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / grid)))),
    ]


def transform(data, depth, func):
    if depth == 0:
        return func(data)
    if not isinstance(data, (list, tuple)) or not data:
        raise ValueError("empty or malformed geometry")
    return [transform(child, depth - 1, func) for child in data]


def path_depth(kind):
    return DEPTH[kind] if kind.endswith("Point") else DEPTH[kind] - 1
