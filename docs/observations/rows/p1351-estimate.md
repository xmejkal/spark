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
| 11 | The Chrome look (spark-main, 2026-11-29) of the walk, the e-paper, the FireBeetle button-light and the record board's picture: every wire stays straight on the tracks with right angles, none over a body or a hole, no caption on a wire, no pill on another pill | S3 look | verified | the walk's wire 11 goes round the module beside wire 7, clear of it; the e-paper's caption sits above the module under dashed wire 6; the button-light's wire 5 is two tracks lower (y 94.2 to 113.4) with no crossing. The goldens and `:273`'s hash were written after it |
| 12 | Two more pins held the walk's note "wires 6, 7, 10 and 11 ...": `tests/test_breadboard_scene.py` `test_the_rough_view_gets_the_pad_states_the_pad_labels_and_the_note_from_the_scene` and `test_the_scene_holds_its_parts_and_its_wires_in_layout_order` | S3 run | acted | both read "wires 7, 10 and 11 ..." now, the same note as `test_breadboard_svg.py:920`, approved by spark-main |
| 13 | The plan counted 74 (c6), 102 (module) and 4 (firebeetle) changed elements, and S3 counts 37, 51 and 2 | S3 run, final lens and refuter | acted | the plan's counts are old and new elements together (`diff` lines), and halved they are S3's. The goldens also move pill 9 (c6 and module) and pill 10 (module), whose wires' paths do not move, and drop pill 3's `rotate(-90)` (module). All come from `PillLayout.place` (`wire_pills.py:64-69`), which places pills in step order, each clear of every wire and every earlier pill: in c6 pill 6 left y 334.2 so pill 9 slides nearer its middle; in the module wires 11 and 12 cross pill 9's old place, wire 4's new run leaves 57.4 px, less than pill 10's 59.61, so pill 10 sits beside its wire, and wire 3's first piece is 14.4 px so pill 3 sits beside it and is not turned |
| 14 | The consistency literal for a non-tie (plan council 4): a tie-break of fewer bends first within equal f moves nothing, the losses come from the wire order | plan council, refuter 4 and lens 3 | acted | no tie-break change; the wire order is [P1374 #1971](https://github.com/xmejkal/spark/issues/1971) |
| 15 | The tests read private names (plan council 5) | plan council | raised | see row 5: P1356 #1945's PR 2 |
| 16 | Three rows with `--anchors` only (plan council 8): row 3 is fragile | plan council, lens 5 | acted | no change; risk 3 of the plan names it. `--anchors`: 60 mutations in 7 tables, every anchor present, once |
| 17 | The new scene hash `f024c994` was not checked by the refuter (plan council 9) | plan council, refuter | acted | fixed: `f024c994...` is pinned at `tests/test_breadboard_scene.py:164` and the test is green |
| 18 | Final lens 1: row 13 was wrong twice (the counts, and "only elements of the moved wires") | final lens | acted | row 13 rewritten |
| 19 | Final lens 2: the PR body says six wires change; 8 move in the walk, 8 in the e-paper and 1 in the button-light, and six cost more. The screenshots plan S3 promised are missing | final lens, final refuter 5 | acted | the PR body is fixed by spark-main, who holds the Chrome look |
| 20 | Final lens 4 and 8, refuter 6: A5 cites `wire_routing.py:207` for `BUDGET`, and `design.md:292` cites `:210-220` | final lens | acted | A5 cites `:224`; design.md:292 cites `:210-224` |
| 21 | Final lens 5: the `_estimate` docstring left out running along the goal's column away from the goal (2 bends) | final lens | acted | the docstring names it |
| 22 | Final lens 6: row 13 had no closing `|` | final lens | acted | row 13 closes |
| 23 | Final lens 7, refuter 7: new comments over 120 characters (`test_wire_routing.py` about :219 and :225) | final lens | acted | rewrapped. Seven older lines over 120 stay: nothing enforces the limit, dropped because they are not this PR's |
| 24 | Final refuter 4: "one track lower" is wrong; wire 5 moves from y 94.2 to 113.4, two tracks | final refuter | acted | row 11, the `:273` comment and the look page say two tracks |
| 25 | Final refuter 3: pill 3 touches its own wire's white edge at the bend (74, 171) by 0.8 px in c6 and the module, because `_clear` never checks a pill against its own wire; it was so before this PR | final refuter | raised | [P1375 #1974](https://github.com/xmejkal/spark/issues/1974) |
| 26 | Final refuter 1 and 2: the new tests are red on main (81 failures, 13, 13, 17 and 8) and the moved pills come from the code | final refuter | verified | no change |
