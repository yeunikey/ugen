# B. Product backlog

[GitHub Projects board](https://github.com/users/yeunikey/projects/2/views/1) · [Public issue list](https://github.com/yeunikey/ugen/issues)

The order below sets release priorities. The first seven items form the MVP. Hours cover validation on a clean release build, investigating failures and recording evidence. Local prototype results appear in [F](F.md). Each issue stays open until its release evidence is attached.

|Item|Requirement|Work|Priority|Hours|Sprint|
|---|---|---|---|---:|---|
|[B01](https://github.com/yeunikey/ugen/issues/1)|FR-1|Verify regional archive creation|Must|5|1|
|[B02](https://github.com/yeunikey/ugen/issues/2)|FR-2|Check shared polygon arcs|Must|7|1|
|[B03](https://github.com/yeunikey/ugen/issues/3)|FR-3|Validate progressive reads|Must|5|1|
|[B04](https://github.com/yeunikey/ugen/issues/4)|FR-4|Compare zoom snapshots|Must|6|2|
|[B05](https://github.com/yeunikey/ugen/issues/5)|FR-5|Test damaged blocks|Must|4|2|
|[B06](https://github.com/yeunikey/ugen/issues/6)|NFR-1|Measure cache reuse on polygon revisits|Must|6|2|
|[B07](https://github.com/yeunikey/ugen/issues/7)|NFR-2|Check atomic rebuilds|Must|5|1 (1 h), 2 (4 h)|
|[B08](https://github.com/yeunikey/ugen/issues/8)|FR-6|Validate bounding box selection|Should|5|3|
|[B09](https://github.com/yeunikey/ugen/issues/9)|FR-7|Audit source properties|Should|5|3|
|[B10](https://github.com/yeunikey/ugen/issues/10)|FR-8|Check the districts viewport|Could|4|3|

## Public board snapshot, 25 December 2026

The live project may require GitHub access. This snapshot includes all 22 issues. Issues 11–22 document previously implemented features, so they add no hours to the release estimate. Each links to its implementation and test. Checks B01–03 and B06 finished ahead of the baseline plan in [commit e631e31](https://github.com/yeunikey/ugen/commit/e631e31). Their original time allocation is available for regression checks.

|Status|Count|Release work|Existing functionality|
|---|---:|---|---|
|Todo|3|B08, B09, B10|None|
|In Progress|3|B04, B05, B07|None|
|Done|16|B01, B02, B03, B06|12 verified features|

### Completed functionality

- [#11 Preserve multi-geometry types across compression modes](https://github.com/yeunikey/ugen/issues/11)
- [#12 Report the index of an invalid source feature](https://github.com/yeunikey/ugen/issues/12)
- [#13 Reject inconsistent zoom and compression options](https://github.com/yeunikey/ugen/issues/13)
- [#14 Respect a feature’s minimum zoom](https://github.com/yeunikey/ugen/issues/14)
- [#15 Split crossing lines at grid boundaries](https://github.com/yeunikey/ugen/issues/15)
- [#16 Reuse feature pages across repeated spatial queries](https://github.com/yeunikey/ugen/issues/16)
- [#17 Preserve holes and multipolygon fill across cells](https://github.com/yeunikey/ugen/issues/17)
- [#18 Restrict viewport styles to visible features](https://github.com/yeunikey/ugen/issues/18)
- [#19 Skip previously supplied spatial levels](https://github.com/yeunikey/ugen/issues/19)
- [#20 Reject overlapping viewport rectangles](https://github.com/yeunikey/ugen/issues/20)
- [#21 Repair simplified polygon boundaries](https://github.com/yeunikey/ugen/issues/21)
- [#22 Verify the bundled river and districts archives](https://github.com/yeunikey/ugen/issues/22)
