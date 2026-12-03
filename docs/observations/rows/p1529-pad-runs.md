# P1529: the perfboard steps name pads as runs: rows

Card: [P1529 #2175](https://github.com/xmejkal/spark/issues/2175). The plan council was a lens (Sonnet) and the refuter
(Opus), and the PO chose the run form for P1538. This file holds the acted, raised and rejected findings only. 2026-12-03.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a run shorter than the shortest counts as its pads | plan lens L-1 | acted | `fewest_runs(items, cell_of, shortest)` weighs a short run as its items; `NamePadsTest` and `FewestRunsTest` have a two-pad run beside a single pad |
| 2 | the breadboard's rail holes have no cell, a string row and column 0 | plan lens L-2 | acted | `test_a_row_may_be_a_string_along_a_row_and_a_rail_hole_never_joins`; the finder adds only on the axis it runs along |
| 3 | step 3 is dropped if a golden or a word changes | plan lens L-3 | acted | `test_breadboard_layout.py` and `test_breadboard.py` pass with no change; `StepHoles._span` uses `find_runs` |
| 4 | `name_pads` serves the module's place step after P1538 #2193 | plan lens L-4 | raised | a note on card #2193 (P1538 calls `name_pads` for a module's pins) |
| 5 | `test_perfboard_planner.py` `startswith` check names the spec change | plan lens L-5 | acted | the assertion now says the board's whole step: "Put board on the perfboard, its pins on pads a1 to n1 and a10 to r10." |
| 6 | the words row says a run is not an execution | plan lens L-6 | acted | `words.md` row "run (of holes)" |
| 7 | `SHORTEST_RUN` beside `name_pads`, not among the words | plan lens L-7 | acted | it is in `perfboard_codes.py` with the other perfboard words and `fewest_runs` takes it as an argument |
| 8 | a mutant that sorts row first, steps named one-based | plan lens L-8 | acted | the row "the runs sort by row first down the columns" in `tests/mutations/p1529-pad-runs.json` |
| 9 | the direction with fewer pieces, not the longer run; an L-shaped part's mixed directions | refuter R-3 | raised | the first part is in the code; mixing directions per piece is card P1543 |
| 10 | a tie goes to fewer runs, then columns; `{a1, a2, c1, c2, e5}` pinned | refuter R-4 | acted | `test_a_tie_in_pieces_goes_to_the_direction_with_fewer_runs` (it reads along the rows, 3 runs against 5) |
| 11 | an empty set gives "" | refuter R-5 | acted | `NamePadsTest` and `test_no_items_give_no_runs` |
| 12 | one run reads "pads a1 to a3" | refuter R-6 | acted | `test_a_part_of_one_run_says_pads_for_the_run` and the "pad by pieces" mutant |
| 13 | the MCP README's fixture size is stale | refuter R-7 | acted | `servers/mcp/README.md` now says 153,051 bytes, the fixture's size after the rewrite |
| 14 | the breadboard's `_span` moves onto the shared finder | delegated choice 1 | acted | step 3, byte-equal words |
| 15 | the run form is the canvas's "in pads" | the PO's choice R for P1538 | acted | `PART_STEP` is "its pins on %s." and the word "pads" comes from `name_pads` |
| 16 | the plan's step 1 test said a tie of the 2 x 2 block goes down; the Council changed the tie to fewer runs first | plan Council | acted | the square of four tests down, since both directions give two runs |
| 17 | the App bundle needs no rebuild | refuter | acted | `screens/app/viewer.html` is unchanged; the look (the look folder, outside the repository) shows the new words in the real App with a stand-in host |
| 18 | two old mutation rows lost their anchors (the push hook refused them) | the hook | acted | P945's "a range spans columns that are not neighbours" moved to `hole_runs.py` (`last_column < column`); P1359's "pads by column first" row is removed because the place step has no fixed sort of its own now: its order is the finder's, and the new row "the runs sort by row first down the columns" holds that |
| 19 | the breadboard mutant set the direction to the string "down", which crashed the sort | review lens | acted | the row now takes every hole as one row (`0), ACROSS)`), which runs and is caught by `test_a_range_covers_only_neighbouring_columns` by hand; DOWN through its own name would crash on letter rows, so the docstring now says "DOWN needs integer rows" |
| 20 | a test name claimed more than it checks (and then to the columns) | review lens | acted | renamed `test_a_tie_in_pieces_goes_to_the_direction_with_fewer_runs` |
