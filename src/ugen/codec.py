"""Binary block of arc IDs, original vertex ordinals and coordinate deltas."""

from functools import lru_cache
from zlib import crc32

import zstandard as zstd


def put(buf, n):
    while n >= 128:
        buf.append((n & 127) | 128)
        n >>= 7
    buf.append(n)


def ints(data):
    value = shift = 0
    for b in data:
        value |= (b & 127) << shift
        if b < 128:
            yield value
            value = shift = 0
        else:
            shift += 7
            if shift >= 63:
                raise ValueError("oversized varint")
    if shift:
        raise ValueError("truncated varint")


def zigzag(n):
    return 2 * n if n >= 0 else -2 * n - 1


def encode(groups):
    data = bytearray()
    previous = 0
    for arc, vertices in groups:
        put(data, arc - previous)
        put(data, len(vertices))
        previous = arc
        index = x = y = 0
        for i, (px, py) in vertices:
            put(data, i - index)
            put(data, zigzag(px - x))
            put(data, zigzag(py - y))
            index, x, y = i, px, py
    return bytes(data)


def decode(raw):
    stream = ints(raw)
    arc = 0
    try:
        for delta in stream:
            if not delta:
                raise ValueError("duplicate arc")
            arc += delta
            count = next(stream)
            if count < 1:
                raise ValueError("empty arc update")
            index = x = y = 0
            points = []
            for j in range(count):
                di, dx, dy = next(stream), next(stream), next(stream)
                if j and not di:
                    raise ValueError("duplicate ordinal")
                index += di
                x += (dx >> 1) ^ -(dx & 1)
                y += (dy >> 1) ^ -(dy & 1)
                points.append((index, (x, y)))
            yield arc, points
    except StopIteration:
        raise ValueError("truncated arc block") from None


@lru_cache(maxsize=19)
def compressor(level):
    return zstd.ZstdCompressor(level=level)


def pack(raw, codec):
    return (
        raw if codec == "none" else compressor(int(codec.split(":")[1])).compress(raw)
    )


def unpack(data, codec, size, crc):
    if codec == "none":
        raw = data
    elif codec.startswith("zstd:"):
        raw = zstd.ZstdDecompressor().decompress(data, max_output_size=size)
    else:
        raise ValueError("unknown block codec")
    if len(raw) != size or crc32(raw) != crc:
        raise ValueError("invalid block length or checksum")
    return raw
