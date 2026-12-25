# C. Risk register

Yerassyl Unerbek owns all four risks on this individual project and reviews them after each sprint. These are estimates for one release. The internal planning rate is KZT 2,000 per hour, derived here from a hypothetical KZT 20,000 weekly time budget divided by 10 independent study hours (CP 2026 syllabus, independent study schedule). It values lost time only. No wages or purchases are claimed. Probabilities and repair hours are scenario assumptions, ranked by expected cost.

|ID|Cause and consequence|Probability|Impact if realized|Expected loss, KZT|Trigger and response|
|---|---|---:|---|---|---|
|R-1|Mismatched input vertices break a common edge and leave a gap.|30%|High, 10 h × 2,000|0.30 × 20,000 = 6,000|If T02 or T06 loses contact, isolate the seam, align source vertices and rebuild both polygons. Block release until both tests pass.|
|R-2|Reader state resets on zoom and repeats payload.|25%|High, 8 h × 2,000|0.25 × 16,000 = 4,000|If T06 reads any revisit bytes, log block IDs, keep one Reader per archive and rerun with cold controls.|
|R-3|A large initial response outweighs later savings on short visits.|30%|Medium, 5 h × 2,000|0.30 × 10,000 = 3,000|If cumulative bytes exceed MVT at the exit zoom, report that route separately and retain independent tiles for short visits.|
|R-4|Damaged blocks prevent the demo from loading.|10%|Medium, 4 h × 2,000|0.10 × 8,000 = 800|On checksum failure restore a verified copy, run T05 and validate the source again.|

The expected total is KZT 13,800, equivalent to 6.9 hours. If a repair exceeds the remaining buffer, defer B10 and then B09 before reducing core checks.
