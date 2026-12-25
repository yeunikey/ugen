# A. Software requirements specification

The PA1 project, **Progressive Geometry Encoding for Efficient Multiscale Mapping**, asks when reusing boundary vertices reduces transferred bytes. This release tests the underlying mechanism in ugen 0.2.1. The scope is a regional WGS84 dataset, one open Reader and matching vertices along shared polygon edges. A browser benchmark is a separate evaluation.

|User|Goal|Requirements|
|---|---|---|
|Map publisher|Compile and safely replace an archive|FR-1, NFR-2|
|Map publisher|Keep neighboring areas in contact|FR-2|
|Map publisher|Detect data corruption and compare against the source|FR-5, FR-7|
|Map developer|Refine an existing view with new vertices|FR-3, NFR-1|
|Map developer|Export a reproducible view at a requested zoom|FR-4|
|Map developer|Read only the area of interest|FR-6, FR-8|

The library shall meet each condition below. Test fixtures and exact test names appear in [H](H.md). The river tolerance accounts for floating-point variation after inverse projection.

|ID|Type|Priority|Acceptance criterion|Test|
|---|---|---|---|---|
|FR-1|Functional|Must|Build the road fixture and reopen the archive. The feature ID must remain road at z16.|T01|
|FR-2|Functional|Must|Adjacent polygons must reference one common arc in opposite directions and touch at z8, z12 and z16.|T02|
|FR-3|Functional|Must|The road must add 2, 1 and 1 distinct vertices at z8, z12 and z16 without repeating an arc position.|T03|
|FR-4|Functional|Must|At z6, z9 and z12 the river must match the reference coordinates within 1e-12 degrees, including revisits.|T04|
|FR-5|Functional|Must|Changing the first block CRC must raise a checksum error before the reader yields that block.|T05|
|NFR-1|Efficiency|Must|After z16, returning to z8 and z16 in one reader must add zero geometry payload bytes at both stops.|T06|
|NFR-2|Reliability|Must|A self-intersecting replacement must raise ValueError and leave every byte of the previous archive intact.|T07|
|FR-6|Functional|Should|A remote box must return no patches and a box spanning the test line must return at least one.|T08|
|FR-7|Functional|Should|The audit must accept 130 original points and identify feature 0 after its name changes.|T09|
|FR-8|Functional|Could|The bundled districts archive must return at least one block at z12 for cell (2861,1369).|T10|
