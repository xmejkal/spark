# Batch 3A: a wire with no way (P1513, P1617, P1657)

Cards: [P1513 #2152](https://github.com/xmejkal/spark/issues/2152), [P1617 #2296](https://github.com/xmejkal/spark/issues/2296), [P1657 #2362](https://github.com/xmejkal/spark/issues/2362). 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | show-layout, edit-layout and the App were silent about a jumper the router gives no way | card | acted | `NoWayJumpers` in `breadboard_kind.py` gives one `join_no_way` problem per NO_WAY jumper, read from the scene the picture draws |
| 2 | P1617's 21 holes are refused with `join_no_way` or draw every wire | card, plan check | acted | `AWireWithNoWayRefusesTheMoveTest`, all 21 holes in the story run, about 6 s |
| 3 | the edited part's own joins were tagged `rewired`, so the strip said 2 and the App marked 4 | card | acted | `MovePreview._joins` tags a holes-moved join that is not in `followers()` as the edit's own (`moved`, `put back` on a clear) |
| 4 | three existing edit tests moved a part to a hole that leaves a wire no way (P1482 x2, P1515) | build | acted | the same assertions now use a hole that keeps every wire (20b.f, 22b.j, 29t.e); named in the PR |
| 5 | two story tests of P1598 and P1647 pinned a preview that says "1 is not drawn" for the LED to 18b.f and the button to 16t.e; both moves are now refused | build | raised | rewritten to assert the refusal (`join_no_way`, no preview); the not-drawn tag stays pinned by the unit tests with fake ways; destination: spark-main decides whether those moves should refuse (choice A, severity) |
| 6 | the plan said no golden has a wire with no way; true of goldens, not of dry-run edits | plan | acted | see row 4 and 5 |
| 7 | "P1513 withholds Keep on a fresh plan with a NO_WAY wire" | plan | rejected | dropped because it is not tested here; the docs do not claim it |
| 8 | every NO_WAY of the 21 holes is a wall of bodies | plan check | acted | the test accepts any `join_no_way`; the sentence names no part when no body lies over the row's points |
