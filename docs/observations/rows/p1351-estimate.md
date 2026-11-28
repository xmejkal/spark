# P1351: the router's estimate never counts more than the rest of the way can cost: rows

Card: [P1351 #1938](https://github.com/xmejkal/spark/issues/1938). The plan council's choices (Q1 to Q4) were delegated
and are the PO's to change. This file holds the acted, raised and rejected findings only.

Measured in S1 on main 05787303 (the fix is `>= 0` twice in `TrackRouting._estimate`, `BUDGET` 80000), with the same
fixtures as `tests.test_wire_routing` and the wake-button:
- expanded, main to fix: walk-c6 164447 to 133191; button-light-xiao 22151 to 20111; button-light 14306 to 12497;
  epaper 197275 to 241253; wake-button 1436 to 412. `cut_short` is 0 everywhere, and 1 for the e-paper at `BUDGET` 60000.
- the wires that move: walk 3, 5, 6, 7, 10, 11, 12, 13; button-light 5; e-paper 3, 4, 5, 6, 7, 8, 11, 12; wake-button 3, 4;
  the XIAO none.
- 45 searches, each run on main's own state with both estimates: none found another cost.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `_estimate` counts 3 bends for a run across on the goal's column, where 1 is enough | card | acted | `>= 0`, the literal test, the consistency test and row 1 |
| 2 | `_estimate` counts 2 bends (8) at the goal, where the rest costs 0 | plan | acted | `>= 0`, the goal case of both tests and row 2 |
| 3 | With the fix, the e-paper's wire 5 takes 73108 states with no way, past `BUDGET` 60000 | plan, S1 | acted | `BUDGET` 80000 and row 3 |
| 4 | Six wires cost more after the fix, through the wire order: the walk's 11, 12 and 13, the e-paper's 4, 8 and 11. No search on the same state costs more | plan, S1 | raised | [P1374 #1971](https://github.com/xmejkal/spark/issues/1971), the wire order (walk 11: 460.8 to 1132.8 px) |
| 5 | The tests read the private `_estimate`, `_moves` and `_of` | plan | raised | P1356 #1945's PR 2 lifts them into `SearchRules`, and the tests follow there |
| 6 | The design's "budget 60000 states" goes stale | plan | acted | design.md:292 names 80000 (P1351), and A5 in risks-and-tests.md:30 names the default |
| 7 | Two pins were missing: the walk's note in `test_breadboard_svg.py:920` and the button-light picture's hash at `:273` | plan council, refuter | acted | both changed in S3, the hash after the Chrome look |
| 8 | The golden check proves only that the goldens match the router | plan council, lens | acted | a blocking Chrome look before any golden or hash changes. `SPARK_ACCEPT` unused |
| 9 | `council/architecture.md:73` holds the old budget | plan council, lens | rejected | dropped because it is a dated council record |
| 10 | The card's value line ("no route costs more than before") cannot hold per wire | plan council, lens and refuter | acted | amended (Q3). The choice was delegated, and it is the PO's to change |
| 11 | The Chrome look (spark-main, 2026-11-29) of the walk, the e-paper, the FireBeetle button-light and the record board's picture: every wire stays straight on the tracks with right angles, none over a body or a hole, no caption on a wire, no pill on another pill | S3 look | verified | the walk's wire 11 goes round the module beside wire 7, clear of it; the e-paper's caption sits above the module under dashed wire 6; the button-light's wire 5 is one track lower with no crossing. The goldens and `:273`'s hash were written after it |
| 12 | Two more pins held the walk's note "wires 6, 7, 10 and 11 ...": `tests/test_breadboard_scene.py` `test_the_rough_view_gets_the_pad_states_the_pad_labels_and_the_note_from_the_scene` and `test_the_scene_holds_its_parts_and_its_wires_in_layout_order` | S3 run | acted | both read "wires 7, 10 and 11 ..." now, the same note as `test_breadboard_svg.py:920`, approved by spark-main |
| 13 | The plan counted 74 (c6), 102 (module) and 4 (firebeetle) changed elements, and S3 counts 37, 51 and 2 | S3 run | rejected | dropped because the count is a means, not a pin: both splits show only elements of the moved wires, the notes, the height and the caption, and the goldens are checked by the tests and by the Chrome look. The two counts were not reconciled
