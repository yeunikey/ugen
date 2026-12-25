# D. Architecture

## System context
![C4 context](context.png)

## Runtime containers
![C4 containers](container.png)

The top row represents processes. The second row shows library calls within those processes. The SQLite archive persists after the publisher exits. Orange marks the stateful reader under test. The optional audit uses verify.verify against the same archive. Reader.viewport handles the separate spatial layout.

## Progressive read
![UML sequence](sequence.png)

The middle fetch repeats for each requested zoom. Reader.patches queries eligible IDs even on a cache hit. It skips already loaded blobs and checks new ones with codec.unpack. Reader.geojson filters vertices by first visible zoom.

## Logical model
![UML model](model.png)

Signed arc references encode direction. The pair (arc ID, ordinal) identifies a vertex. The archive groups vertex changes into encoded blocks. Arcs and vertices are logical entities inside the payload, not separate SQL tables.
