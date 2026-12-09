# P1700 PR 1: the build reports a BEGIN per stage: rows

Card: [P1700 #2424](https://github.com/xmejkal/spark/issues/2424). The plan writer (Opus) wrote the plan, and the refuter
(Opus) checked it. The everyday lens (Sonnet), the architecture lens (Opus) and the refuter (Opus) read the build. This file
holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the ok-build test must use a case that reaches simulation, not `a_build()`'s defaults, which stop at `build` | plan refuter (must-fix 1) | acted | step 1's codes test uses a case that reaches simulation; mutation row 2 goes red on it |
| 2 | the fake build service keeps `report`, and the callable's signature does not change | plan refuter (must-fix 2) | acted | step 2: `FakeBuildService.build(inputs, report=None)` keeps `self.report` |
| 3 | the new blank-line rule drops the blank line between two deploy headings when the plan has no notes | everyday lens | rejected | the refuter fed BEGINs through the real chain `StageTrackingReporter(WhyLineReporter(...))` (`deploy_image.py:163`): a `why:` line follows every deploy BEGIN, and the output is byte-identical on the branch and on main |
| 4 | mutation row 5 is caught only as a TypeError from a None `fake.report` | everyday lens, refuter | acted | `assertIsNotNone(fake.report)` before the call |
| 5 | `patterns-and-names.md` still says `DeployStage(name, summary)` | refuter | acted | now `DeployStage(name, summary, endings, begins)` |
| 6 | in `scripts.md` the new heading sentences split "the project with `--keep`" from "There it replaces `dist/`" | refuter | acted | the two sentences moved to the end of the bullet |
| 7 | the `begins` filter in `TextViewReporter` will be needed again by PR 2's "not tried" rows | architecture lens | raised | to P1700 #2424 for PR 2: one function beside `Operation.stages` that both read |
