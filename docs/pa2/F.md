# F. Proof of concept

Can one Reader refine a shared boundary and revisit both extremes without reading extra geometry or changing either polygon?

From the repository root, follow the [setup instructions](../../README.md#development), then run

```sh
python -m pytest -qs tests/test_pa2.py
python -m pytest -q
```

[The experiment](../../tests/test_pa2.py) builds two synthetic polygons with a slight bend in the common edge. It compares each warm snapshot with a fresh Reader at the same zoom. Both polygons must be valid and touch over more than 0.9 degrees of boundary in the planar test coordinates. Every arc position must be new. The base and at least one refinement must carry data. Each revisit must yield zero bytes.

|Zoom|8|12|16|8 again|16 again|
|---|---:|---:|---:|---:|---:|
|New geometry payload (bytes)|69|0|21|0|0|
|Identical to fresh read|Yes|Yes|Yes|Yes|Yes|

**Pass, 25 December 2026.** The five stops consumed 90 bytes of new geometry. The bend first needed additional detail at z16. The byte sizes may vary by compression version. [Replay output](replay.txt) and [full suite](suite.txt) record 25 passing cases including T06.

Keep ADR-2 and scope the cache to one open archive. If a future run fails, fall back to cold snapshots while isolating the invalidation error. These numbers exclude indexes, feature pages, transport and rendering. They cannot establish a network saving relative to MVT.

## Release checks for B01, B02, B03 and B06

A clean Python 3.9 environment installed the wheel with `python -m pip install '.[test]'`. The direct road jump retained its ID and fine coordinates after a coarse export. The polygon pair used one oppositely signed shared arc. On revisits the test now denies SQLite reads of blocks.data, so a hidden payload read would fail even if the API yielded no patch. All three focused test functions passed, followed by 25 passing cases in the full suite.

## Five-stop comparison for the PA2 review

From the repository root, run `python docs/pa2/compare.py` after the development setup. The [comparison script](compare.py) first runs T06 and then measures the same archive twice at every stop. The session reader stays open. The control opens a separate reader for each stop. The script checks that each pair of exports matches.

|Reader lifetime|z8|z12|z16|z8 again|z16 again|Total geometry bytes|
|---|---:|---:|---:|---:|---:|---:|
|One reader per stop|69|69|90|69|90|387|
|One reader per session|69|0|21|0|0|90|

The [recorded run](comparison.txt) used 297 fewer geometry bytes with a persistent reader. This comparison isolates the effect of reader lifetime on a synthetic polygon pair. Both paths use the same uLOD archive. Neither measures browser traffic or compares formats.
