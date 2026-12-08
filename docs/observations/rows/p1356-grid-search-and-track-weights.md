# P1356: one GridSearch and the weights as one named Value: rows

Card: [P1356 #1945](https://github.com/xmejkal/spark/issues/1945). The plan writer (Opus) found that the card's code
shipped under P1523 [#2217](https://github.com/xmejkal/spark/pull/2217) and P1559
[#2249](https://github.com/xmejkal/spark/pull/2249), so this PR fixes the docs only. One refuter (Opus) checked the
close and the docs. All rows are from 2026-12-09. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | every Done-when item of P1356 holds on main | plan writer | verified | the refuter checked each item with file:line; `tests.test_wire_routing` ran 85 tests, OK; `--anchors` over the routing tables holds |
| 2 | words.md cites stale line numbers for `TrackGrid.cell` and `TrackWeights.cell` | plan writer | acted | the cell names the file and drops the line numbers, which go stale |
| 3 | words.md places `BreadboardLayout`, `PillLayout`, `PadLabelLayout`, `Jumper` and `TrackWeights` in `spark.layout` | plan writer | acted | the list that held them is gone (row 4); all five are in `spark.breadboard` |
| 4 | the "Only ... are in the code today" list leaves out many built words (`Footprint`, `LabelPlacer`, `LayoutEdits`, `PerfboardSurface`, `Trail` and more) | refuter | acted | the list is replaced by one rule: a row's last cell names its code, and a word not built says "planned" in its row |
| 5 | the layout record row says `LayoutEdits` is planned, and `LayoutEditsStore` does not exist | refuter | acted | the row names the class `LayoutEdits` (`layout/layout_edits.py:158`) |
| 6 | move the ten rule methods of `TrackRouting` into `TrackRules` | plan writer | rejected | dropped because it moves many anchored rows and test calls for no change in behaviour, and P1559's review accepted the adapter |
| 7 | the plan says the p953 tie row was killed by hand | refuter | acted | the plan now says re-anchored, as PR #2249 says |
