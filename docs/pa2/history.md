# PA2 development evidence

This record covers main through [5ce796f](https://github.com/yeunikey/ugen/commit/5ce796f). Times use Astana local time (UTC+5). The seven calendar dates ending on the 25 December 2026 deadline contain commits on **two days**. The repository shows no commits from 20 through 24 December. The existing prototype predates the PA2 documents.

## Changes and automated checks

|December 2026|Commit|Evidence|GitHub Actions|
|---|---|---|---|
|19, 18:04|[ee5c50a](https://github.com/yeunikey/ugen/commit/ee5c50a)|Packaged ugen 0.2.1, sample archives and the original test suite.|[Failed](https://github.com/yeunikey/ugen/actions/runs/50491058117)|
|19, 18:07|[e8df616](https://github.com/yeunikey/ugen/commit/e8df616)|Configured Python 3.9 and 3.12 jobs on Ubuntu 22.04.|[Failed](https://github.com/yeunikey/ugen/actions/runs/50491095039)|
|19, 18:08|[09f00f1](https://github.com/yeunikey/ugen/commit/09f00f1)|Allowed inverse Mercator rounding in the river snapshot test.|[Passed](https://github.com/yeunikey/ugen/actions/runs/50491178121)|
|25, 12:26|[96018be](https://github.com/yeunikey/ugen/commit/96018be)|Added components A–I and the shared-border replay with local test logs.|[Passed](https://github.com/yeunikey/ugen/actions/runs/51747330865)|
|25, 12:27|[e631e31](https://github.com/yeunikey/ugen/commit/e631e31)|Checked direct zoom jumps and blocked geometry payload reads on revisits. Closed [#1](https://github.com/yeunikey/ugen/issues/1), [#2](https://github.com/yeunikey/ugen/issues/2), [#3](https://github.com/yeunikey/ugen/issues/3) and [#6](https://github.com/yeunikey/ugen/issues/6).|[Passed](https://github.com/yeunikey/ugen/actions/runs/51747413589)|
|25, 12:33|[5ce796f](https://github.com/yeunikey/ugen/commit/5ce796f)|Documented [board status](B.md) and separated 12 previously implemented features from the ten planned checks.|[Passed](https://github.com/yeunikey/ugen/actions/runs/51748259292)|

## Assignment checkpoints

The day numbers refer to Table 3 of the assignment specification. The last column gives the actual evidence date.

|Day|Expected work|Repository evidence|
|---|---|---|
|1|Draft requirements|No separate draft commit.|
|2|Final requirements and prioritized backlog|25 Dec — [requirements](A.md) and [backlog](B.md).|
|3|Risks and first design decision|25 Dec — [risk register](C.md) and [ADR-1](E.md).|
|4|Diagrams and remaining decisions|25 Dec — [architecture](D.md) and [ADR-2 and ADR-3](E.md).|
|5|Running proof of concept|25 Dec — [polygon replay](../../tests/test_pa2.py) using the library from 19 Dec.|
|6|Tests, effort, sprints and traceability|25 Dec — [25 passing cases](suite.txt), [plan](G.md) and [test mapping](H.md).|
|7|Standards, AI disclosure and submission|25 Dec — [standards and AI statement](I.md). Supervisor confirmation remains pending. LMS submission is separate.|

To reproduce the history, run `git log --reverse --format="%h %cI %s" 5ce796f`. The [experiment guide](F.md) includes the test commands and pass criteria.
