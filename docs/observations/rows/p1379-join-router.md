# P1379: JumperPlacement becomes the JoinRouter Strategy: rows

Card: [P1379 #1983](https://github.com/xmejkal/spark/issues/1983). The plan was written by the plan writer (Opus) and
revised after the plan council in two rounds (the everyday lens, the refuter and the architecture lens). This file holds
the acted, raised and rejected findings only. 2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the design's line cites (`drawing.py:240-246`, `:243`) are stale | plan check | acted | the class is at `drawing.py` `StepJumperJoinRouter` after P1378 |
| 2 | the card's Done-when said `StepJumperJoinRouter` fills each `Join`'s `ends` (P1355's `Join`) | plan council (lens, refuter) | acted | the planner holds the seated step, so it fills the ends, and a router keeps them. A `Jumper` has a `Join`'s three names and is no `Join` by `isinstance`. The line on #1983 was changed on 2026-11-29, delegated and the PO's to change |
| 3 | the design's rows :180-181 say the router gives `Join`s, made from `Jumper` | plan council (architecture lens) | raised | PR 13, P1383 #1987 (the router gives `Jumper`s until then). The PR body names it under "Waits on the PO" |
| 4 | the setup jumper's one end name, which `edit-layout --join END END` must read | plan council (refuter) | raised | PR 12b, P1237 #1790 PR 5 |
| 5 | a `Jumper`'s holes cannot be set by `_replace(holes=...)`, so the library cannot yet move the holes of a breadboard join | plan council (refuter) | raised | `EditKeepingJoinRouter` (PR 12b) is the first code that must. The fix there is one method on both Values, such as `with_holes(holes)`, which the Decorator calls and the contract test checks for every member. The same row names `reasons`: `sheet.py` reads `jumpers.reasons` from the kept-moves member after the plan, outside `route`'s answer, and a Decorator that wraps the member hides it. There the Decorator forwards `reasons`, or `route` gives its refusals. P1237 #1790 PR 5 |
| 6 | `role`, `pill_words` and `route` leave `Jumper`; the layout then carries P1355's `Join`s and the view reads each join's role and pill words | plan council (refuter) | raised | PR 13, P1383 #1987. Its Done-when gains: "`drawing.Jumper` goes. The layout's joins are P1355's `Join`s, and a moved jumper keeps only its holes. The view reads each join's `role` and `pill_words` by its step (design.md:180)." |
| 7 | `ends` already means holes in `kept_moves.py` and `spacing.py` | plan council (lens) | acted | the planner's local is `end_names`; words.md says that `ends` are names, never holes |
| 8 | no test reached the setup jumper's ends | plan council (lens, refuter) | acted | a planner test on the XIAO steps with a D3 and D4 point, and row N5 |
| 9 | `ends` keep no order to `holes` after a kept jumper runs the other way | plan council (refuter) | acted | the `Join` docstring says it |
| 10 | the shared contract was the breadboard's own | plan council (architecture lens) | acted | the base docstring and the five shared cases keep only what every member keeps; "one per wanted one, in order" is a case of the breadboard's members alone |
| 11 | no member ran the kept branch or the re-claim branch | plan council (architecture lens) | acted | a fourth member, an earlier jumper in free holes that runs the other way |
| 12 | a perfboard member cannot join `MEMBERS` if its fixture is the breadboard's | plan council (architecture lens) | acted | each entry is a pair of factories |
| 13 | the kept-moves member kept an unused `geometry` | plan council (lens, refuter) | acted | dropped in S3; `sheet.py` passes only `earlier` |
| 14 | a test that compares a whole `Jumper` to a literal | plan council (lens) | rejected | none exists; test_breadboard_scene.py compares the same objects |
| 15 | the contract case "groups connected" took one point per wanted join, so two wanted jumpers that end in one row read as a short | PR review (refuter 1) | acted | it asserts only that no `not_joined` appears |
| 16 | no test saw the re-claim branch's holes (mutants X2, X5 survived) | PR review (refuter 2) | acted | a fifth member, wanted 10t.a-20t.b and 20t.a-40t.a with an earlier jumper 20t.a-10t.b; a row for X2 |
| 17 | `each_member` yielded inside `subTest`, so one failing member hid the rest | PR review (refuter 3) | acted | it returns a list; each test wraps its assert in `subTest` |
| 18 | `ends` can hold a rail's name, not an end's | PR review (refuter 4) | acted | "the names of the ends, or the rail" in words.md, `Join` and `join_ends` |
| 19 | row 3 named "the PR body" as its destination | PR review (lens 1) | acted | it names P1383 #1987 |
| 20 | `BREADBOARD_MEMBERS` aliased `MEMBERS` | PR review (lens 2) | acted | `MEMBERS` is built from `BREADBOARD_MEMBERS` |
| 21 | the kind case hardcoded the kinds and cannot fail today | PR review (lens 3) | acted | it uses `KINDS`, and its docstring says it guards a future member |
| 22 | `ConnectedGroups`' docstring named `joins.Join` only | PR review (lens 4) | acted | it says anything with `kind`, `holes` and `ends` |
| 23 | words.md said the router "takes" the holes, the docstrings said "gives" | PR review (lens 5) | acted | "gives" in both |
| 24 | an over-long line in drawing_match.py's docstring | PR review (lens 6) | acted | rewrapped |
| 25 | no row guards `StepJumperJoinRouter.route`'s `return wanted` | PR review (lens 7) | rejected | the plan chose none on purpose: 5 of the 13 golden tests fail on `return []` |
