# P1700 PR 2: the build page ticks each stage live: rows

Card: [P1700 #2424](https://github.com/xmejkal/spark/issues/2424). The plan writer (Opus) wrote the plan, and the refuter
(Opus) checked it before the build. This file holds the plan council's findings and what the build did with them. The lane's
review rows are added by the lane.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a build that ends could-not-run reaches the view as `answer: null`, and the strip was added only when it had chips, so the final poll drew into a strip that is not on the page | plan refuter (must-fix 1) | acted | `build_view.ts` adds the strip while the final poll is pending (`finalPending`); a bun test of a could-not-run end whose final poll draws `schematic could-not-run`; mutation row 16 of the P1690 table re-anchored |
| 2 | a refused call never reaches a BEGIN, so it is never held, and its final poll gets the previous build's ended rows | plan refuter (must-fix 2) | acted | `WebPolicy.hold_unless_running` in `web_result_of`'s `finally`: a refused call is held over an ended build and never over a running one; two tests in `LiveProgressTest`; mutation row 13 |
| 3 | step 4's `reporter` parameter moves the anchors of `p1491-edit-layout-preview.json` (and, found at the build, `p1687-web-viewer.json`) | plan refuter (must-fix 3) | acted | both re-anchored; `tools/mutate.py --anchors tests/mutations/*.json`: every anchor present, once |
| 4 | no lock is needed: only the worker thread writes | plan refuter (should-fix) | acted | `StageProgressReporter` holds one immutable `(begun, ended, envelope)` tuple and rebinds it on each change; no thread test |
| 5 | names: `snapshot()`, `on_first_begin`, and `WebPolicy._hold` defined | plan refuter (should-fix) | acted | as named in `stage_progress.py` and `calls.py` |
| 6 | `STAGES_META` belongs in the key-sync test with a TS constant | plan refuter (should-fix) | acted | `test_mcp_server` key test reads `STAGES_META` from `yes_card.ts` |
| 7 | extra rows keep the answer's order, not "after the 7" | plan refuter (should-fix) | acted | `progress_rows` walks `stages` in order; `test_a_note_stays_where_the_answer_has_it` |
| 8 | the deploy's `StageTrackingReporter` is a near twin of the new Decorator | plan refuter (should-fix) | raised | to a prune card the lane files (fold the deploy's last-BEGIN keeper into `StageProgressReporter`; touches `test_deploy_service.py:955` and `p476-deploy-why.json`) |
| 9 | on p934 the simulation chip reads `running` for about 5 s in the keep tail, though that stage ended at its guard | plan refuter (note 9) | raised | for the PO in the PR summary; the smallest change is a later card: `BuildBoard.run` reports a WAIT before `keep_all` |
| 10 | the status word is `not tried` with a space, the class `nt` | the board (ViewerWebBuildLiveP1700Proposed) | acted | `stageClass("not tried")` is `nt`, `stageClass("running")` is `working`; `.chip.nt` in `viewer.css` |
| 11 | the `begins` filter in `TextViewReporter` is needed again by the live rows | PR 1 row 7 (architecture lens) | closed | `names_that_begin` beside `Operation.stages`, read by the text view and by `progress_rows`; PR 1's mutation row re-anchored to `operation.py` |
| 12 | an answer to a poll of an earlier build must never draw in the next one | build (found while writing the viewer tests) | acted | `BuildView.generation`; a bun test and mutation row 18 |
| 13 | a failed last poll with no answer rows leaves an empty strip box on the page | build | raised | left as is: it holds no chip and shows no error word; the lane may drop the strip when the poll fails and the answer has no rows |
