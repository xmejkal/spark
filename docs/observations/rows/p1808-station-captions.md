# P1808: the station line's captions at small widths: rows

Card: [P1808 #2579](https://github.com/xmejkal/spark/issues/2579). The plan was written by the plan writer and checked by the refuter; the
refuter's findings and the delegated choices are parts of the plan. This file holds the acted, raised and rejected findings only,
then each changed test expectation.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the home's station button is wider than its cell (`#journey button` beats `all:unset`) | plan refuter | acted | `#journey .stations .station-step { padding: 0 4px; box-sizing: border-box; }`; `shell.test.ts` checks both values; mutation rows 5 and 6 |
| 2 | the golden `flow-ok-page.txt` is written by `SPARK_ACCEPT=flow`, and only `before-script.html` is edited by hand | plan refuter | acted | both diffs are the one style line |
| 3 | above 600 px the line is two rows of six (option A), on the published page too | plan refuter | acted | one `@media (width > 600px)` line in `stations.css`; `test_above_a_phone_the_line_wraps_into_two_rows_of_six`; mutation rows 1 to 4 |
| 4 | the wide published page becomes two rows, not one | plan refuter | raised | the PR body says it, for the PO |
| 5 | P1807's comment and the README said P1808 adds named values; it adds none | delegated choice C4 | acted | `viewer.css:2` and `screens/README.md` now say P1810 only |
| 6 | the comment in `flow_page.py` and section 9 of `artifact-how-to.md` named one row | plan | acted | both say two rows of six above a phone's width |
| 7 | the Chrome look at 900 px and 601 px was not run by the builder | build | raised | the lane runs it; its frames are the evidence for P1805 [#2575](https://github.com/xmejkal/spark/issues/2575) (C5, "Closes #2575") |

## Changed test expectations

None. Two tests are new: `test_above_a_phone_the_line_wraps_into_two_rows_of_six` (`tests/test_flow_page.py`) and the P1808 test in `screens/tests/shell.test.ts`.
