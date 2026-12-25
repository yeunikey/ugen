# H. Requirements traceability

Run each test from the repository root with `python -m pytest -q` followed by the node ID. Several requirements share a test when they check different assertions in one scenario.

|Requirement|Issue|Component in src/ugen|Test|Pytest node ID|
|---|---|---|---|---|
|FR-1|[B01](https://github.com/yeunikey/ugen/issues/1)|`archive.build`|T01|`tests/test_archive.py::test_progressive_roundtrip`|
|FR-2|[B02](https://github.com/yeunikey/ugen/issues/2)|`topology`|T02|`tests/test_archive.py::test_shared_edge_and_late_point`|
|FR-3|[B03](https://github.com/yeunikey/ugen/issues/3)|`Reader.patches`|T03|`tests/test_archive.py::test_progressive_roundtrip`|
|FR-4|[B04](https://github.com/yeunikey/ugen/issues/4)|`Reader.geojson`|T04|`tests/test_examples.py::test_river_trace`|
|FR-5|[B05](https://github.com/yeunikey/ugen/issues/5)|`codec.unpack`|T05|`tests/test_archive.py::test_failed_build_and_crc`|
|NFR-1|[B06](https://github.com/yeunikey/ugen/issues/6)|`Reader.patches`|T06|`tests/test_pa2.py::test_revisit`|
|NFR-2|[B07](https://github.com/yeunikey/ugen/issues/7)|`archive.build`|T07|`tests/test_archive.py::test_failed_build_and_crc`|
|FR-6|[B08](https://github.com/yeunikey/ugen/issues/8)|`Reader.patches`|T08|`tests/test_archive.py::test_selection_and_boundary`|
|FR-7|[B09](https://github.com/yeunikey/ugen/issues/9)|`verify.verify`|T09|`tests/test_archive.py::test_spatial_feature_pages_and_source_audit`|
|FR-8|[B10](https://github.com/yeunikey/ugen/issues/10)|`Reader.viewport`|T10|`tests/test_examples.py::test_local_read`|
