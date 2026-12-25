# E. Architecture decisions

## ADR-1. Shared arcs for neighboring polygons

FR-2 and FR-4 require a consistent border at every level. Independent rings make each polygon easy to export, but simplifying them independently can move the same edge twice. A common arc with signed references gives both rings the same vertices in reverse order. Use the common arc because T02 checks both the references and actual contact. Building topology consumes memory and requires exactly matching input vertices. Reject or preprocess misaligned source data.

## ADR-2. Progressive geometry in one Reader

FR-3 and NFR-1 require incremental reads. Independent zoom snapshots simplify direct access but repeat coordinates across levels. Patches indexed by first visible zoom preserve previous positions. Keep loaded block IDs and vertex ordinals for the session because T06 requires zero new geometry on revisits. Direct entry at high zoom needs predecessor blocks. Memory grows until the reader closes.

## ADR-3. Publish archives atomically

FR-1, FR-5 and NFR-2 cover the lifecycle of a valid file. In-place replacement minimizes temporary disk use but can expose partial data after a failed build. Build a separate SQLite file and replace the destination after success. T07 checks preservation after an invalid polygon. Reserve space for both files during a rebuild. A CRC detects accidental corruption and provides no proof of authorship.
