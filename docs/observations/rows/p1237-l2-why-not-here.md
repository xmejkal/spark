# P1237 L2: the one place check, why_not_here, design row 8: rows

Card: [P1237 #1790](https://github.com/xmejkal/spark/issues/1790). The plan's council (the everyday lens, the
architecture lens and the refuter) ran on 2026-11-29; its acted and rejected rows are in the plan's Council section.
This file holds the builder's own acted, raised and rejected rows only, before the PR's review.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | step 6 cannot be built as planned: with `--holes all`, a covered hole's `{"part": ID, "body": true}` makes tests/test_breadboard_kind.py:119 red. That test asserts that the all-holes answer's holes with a `taken_by` equal the default answer's, and the Xiao fixture's body covers holes. The plan does not name a change to that test | builder | raised | not built: `covered` on `PlacedPart`, the scene's body marks, the `--holes` help, layout.md and mutation row 10 wait for the coordinator's call on that assertion. Destination: the coordinator, then a card |
| 2 | `covered_px(part_px, degrees, left, top, holes, mine)` has six parameters, and R3 allows five | the architecture test | acted | the corner is one pair: `covered_px(part_px, degrees, corner, holes, mine)` |
| 3 | the two new breadboard modules must join `TheBreadboardAreaTest.MODULES` (tests/test_architecture.py:417), a closed list the plan does not name | the architecture test | acted | `part_footprint` and `place_rules` were added to the list and its comment, the same kind of change as LIBRARY. No assertion is weaker |
| 4 | p953's row "the rail holes under a body are not covered" cannot keep its meaning in `covered_px`: after the switch, first fit's covered holes come from the footprint's lattice and the cell index, not from `covered_px` with the surface's holes | builder | acted | the row is on placement.py's covered lookup, `hole_at_cell` made `pin_hole_at`, which drops the rail holes under a body and nothing else |
| 5 | FootprintPinsTodayTest measures a board (more than four pins) from its first pin only, the anchor first fit takes; each small part is measured from every pin | builder | acted | a board from every anchor makes about 2.5 billion `hole_at` compares; the hand-made footprint tests cover a second anchor |
| 6 | the hand run of each new mutation row | builder | raised | `--anchors` proves every anchor; the rows run in the next sweep |
| 7 | the first push: ruff found an unused import (`why_not_here` in test_breadboard_layout), and test_self_confirmation refused 24 reads of the new codes' own constants in the new tests | the hook | acted | the import is gone, and the new tests compare with the codes as literals ("left_of_bound", "pin_off_hole" and the rest) |
| 8 | the second push: the committed map.md was stale after the literals fix changed test_breadboard_layout's imports | the hook | acted | `tools/map.py --write` again |
