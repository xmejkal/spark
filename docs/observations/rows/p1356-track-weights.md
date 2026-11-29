# P1356: the router's weights as one named Value (TrackWeights): rows

Card: [P1356 #1945](https://github.com/xmejkal/spark/issues/1945), PR 1. The plan council's choices (Q1 to Q5) were
delegated and are the PO's to change. This file holds the acted, raised and rejected findings only.

Measured on main d5751684 and on the branch, equal: expanded walk-c6 133191, button-light-xiao 20111, button-light 12497,
epaper 241253, wake-button 412; `cut_short` 0 everywhere; the 9 golden breadboards byte for byte. The two one-weight
tests measured on the branch: `band=1` on button-light takes 14635 states and dashes wire 5 (6 bends); `leg_clearance_px=8`
takes 12562 and leaves wire 8 with no way.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the weights are class attributes and `TRIES` is built at class time | card, design | acted | `TrackWeights`, `tries()` |
| 2 | `is_beside_an_end` reads `TrackRouting.END_CLEARANCE_PX` | design | acted | the `clearance` argument |
| 3 | `expanded` is pinned on one fixture only, and only as at most 300000 | design :295 | acted | exact per fixture, with the wake-button |
| 4 | the design said p953's 10 rows, and the code moved 6 rows in 4 tables | plan | acted | p1350 0 and 1, p1351 2, p953-router 0 and 5, p1353 0 |
| 5 | `DASHED_NOTE` says the default's most bends, also for a routing with other weights | plan | raised | P1194 #1740, the card of the setting that passes weights (or a new card) |
| 6 | `TrackJumperRouter` passes no weights | plan | raised | P1194 #1740 |
| 7 | no test guarded `leg_clearance_px` or `band`: two planted reads passed all 41 tests | council, refuter 1 | acted | the band and leg tests, rows 6 and 7 |
| 8 | two lines still named `END_CLEARANCE_PX` | council, lens 1 | acted | `test_wire_routing.py`, `test_self_confirmation.py` |
| 9 | `budget_states` | council, lens 4 | rejected | dropped because the design's `find(rules, budget)` and words.md say budget. The docstring says states |
| 10 | a test per default | design :467 | acted | the one `_asdict` pin covers all 11 defaults: any changed default changes its literal |
| 11 | the design's E pointers (design.md:292, :524) still cite `BUDGET` and the class lines | plan Q3 | rejected | dropped because they record the before-state of a dated design, as P1351's row 9 accepted. A5 in risks-and-tests.md now says `TrackWeights.budget` |
| 12 | the rows 6 and 7 were planted by hand once: each makes its test fail | builder | acted | `touches_a_body(cell, 2.5)` fails the leg test, `count >= 4` fails the band test |
