# Batch 3A: a wire with no way (P1513, P1617, P1657)

Cards: [P1513 #2152](https://github.com/xmejkal/spark/issues/2152), [P1617 #2296](https://github.com/xmejkal/spark/issues/2296), [P1657 #2362](https://github.com/xmejkal/spark/issues/2362). 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | show-layout, edit-layout and the App were silent about a jumper the router gives no way | card | acted | `NoWayJumpers` in `breadboard_kind.py` gives one `join_no_way` problem per NO_WAY jumper, read from the scene the picture draws |
| 2 | P1617's 21 holes are refused with `join_no_way` or draw every wire | card, plan check | acted | `AJumperWithNoWayRefusesTheMoveTest`, all 21 holes in the story run, about 6 s |
| 3 | the edited part's own joins were tagged `rewired`, so the strip said 2 and the App marked 4 | card | acted | `MovePreview._joins` tags a holes-moved join that is not in `followers()` as the edit's own (`moved`, `put back` on a clear) |
| 4 | three existing edit tests moved a part to a hole that leaves a wire no way (P1482 x2, P1515) | build | acted | the same assertions now use a hole that keeps every wire (20b.f, 22b.j, 29t.e); named in the PR |
| 5 | two story tests of P1598 and P1647 pinned a preview that says "1 is not drawn" for the LED to 18b.f and the button to 16t.e; both moves are now refused | build | raised | rewritten to assert the refusal (`join_no_way`, no preview); the not-drawn tag stays pinned by the unit tests with fake ways; destination: spark-main decides whether those moves should refuse (choice A, severity) |
| 6 | the plan said no golden has a wire with no way; true of goldens, not of dry-run edits | plan | acted | see row 4 and 5 |
| 7 | "P1513 withholds Keep on a fresh plan with a NO_WAY wire" | plan | rejected | dropped because it is not tested here; the docs do not claim it |
| 8 | every NO_WAY of the 21 holes is a wall of bodies | plan check | acted | the test accepts any `join_no_way`; the sentence names the parts across the way between the ends and none when there is none |
| 9 | the refuter: the e-paper's body lies across the way to the rail and no part was named (D/C at 20b.j, step 10) | refuter | acted | the parts are those whose body meets the box the two ends span; test on the e-paper |
| 10 | the refuter: findings builds the scene (show-layout 0.23 s to 1.2 s, an edit dry run 0.67 s to 1.6 s on walk-c6) | refuter | raised | the time is the router's own (0.95 s of 0.98 s), so no cheaper source of the fact exists; with `--svg` the scene is shared and the time is unchanged (1.17 s to 1.22 s); destination: spark-main, to choose between this cost and an unchecked refusal |
| 11 | the refuter: Keep is offered while an old undrawn jumper stays, and `--clear` never checks `join_no_way` | refuter | raised | not in this PR; destination: a card the refuter files |
| 12 | the lens: words in plain terms, the template in `breadboard_codes.py`, the ends in the sentence, one fix, a help line with the next step | lens | acted | `join_no_way_words`; the table cell and the paragraph below say the fix once |
| 13 | spark-main: get the no-way fact without building the scene (second ask) | spark-main | acted | profile on walk-c6: 15 grid searches, 324,000 expansions, 0.95 s of the 0.98 s is the router, the fact has no cheaper source; `why_not_standing` now asks the plan before for its problems only when the plan after has one, so a move that adds none routes one plan; with `--svg` the scene is shared (cached per plan); the remaining cost of a plain `show-layout` stays, destination: spark-main (a router speed-up card, or accept) |
