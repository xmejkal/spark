# P1464: each pin carries the step that puts it in: rows

Card: [P1464 #2090](https://github.com/xmejkal/spark/issues/2090), under the viewers release
[P1438 #2060](https://github.com/xmejkal/spark/issues/2060). The plan had one lens (Sonnet) and the refuter (Opus), on
2026-11-30. This file holds the acted, raised and rejected findings of that check and of the build.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | (L1) step 1's body is `if seated.act != PLACE and find_part_put_in(seated): return seated.subject.pin`, then `return None` | lens | acted | `drawing.find_pin_put_in`; `StepHoles.of` reads it |
| 2 | (R5) the docstring names `end_pin`, which maps an end to its pin | refuter | acted | in the docstring of `find_pin_put_in` |
| 3 | (L3) `partsAt` reads the pins | lens | acted | a part shows when its step and each pin's step are at most n; a part with no pins shows by its own step. The part's own step stays in the rule, so the existing walk test of a part with no step still holds |
| 4 | (L4) the walk test of step 4 is rewritten | lens | acted | `walk.test.ts`: "step 4 shows three parts and no wire: R1 waits for its second leg" (old: all four parts at step 4) |
| 5 | (L5) rows 1 and 3 name the test that fails | lens | acted | in `tests/mutations/p1464-pin-steps.json` |
| 6 | (L6) a row for the schema | lens | acted | row 6: `step` out of the pin's `required`, caught by `test_screens_contract` |
| 7 | (L7) the `data-pin` line beside `partId` | lens | acted | `docs/guide/patterns-and-names.md` |
| 8 | (L8) `show` computes the shown set once | lens | acted | `isShown` takes the set `show` made |
| 9 | (R1) the third reviewed hash is `test_breadboard_scene.py:163` | refuter | acted | the three hashes changed, with the reason in each comment |
| 10 | (R4) more doc lines name the keys | refuter | acted | `flow.md` "four keys", the comments in `part_pictures.py`, `svg_diagram.py` and `player.ts` |
| 11 | (R6) the card's test holds wake-button too | refuter | acted | `test_wake_button_s_resistor_carries_pin_1_at_step_6_and_pin_2_at_step_4` |
| 12 | (R2) rows 6 and 7 (`.ts` rows) | refuter | acted | dropped: a change to `player.ts` fails `TheAppBundleIsCurrentTest` by the bundle hash, so a `.ts` row cannot fail for the right reason; the bun tests pin the viewer |
| 13 | (R3) no test covers `viewer.ts` `show()`, so the DOM half of choice A rests on the Chrome look | refuter | acted | fixed in this PR by the walk.test.ts show() case; closes P1476 #2105 |
| 14 | (L2) one function gives the part and the pin | lens | rejected | `find_part_put_in` has its own callers and a P1237 row anchors on it; two small functions with one job each repeat nothing |
| 15 | (L9) rename `isShown` | lens | rejected | a boolean predicate named `is...` is the usual TypeScript name, and the names table has no rule against it |
| 16 | `test_show_layout.TheSceneEditsTest` expected a pin as `{pin, hole}`, and the plan did not name it | build (the hook) | acted | the assertion now expects the pin with its `step` (the part's own, which is a PLACE step); no assertion weaker |
| 17 | (refuter 3) the schema refuses a pin with no `step` | refuter (review) | acted | `test_show_layout.TheSceneEditsTest.test_the_schema_refuses_a_pin_with_no_step`, with the Python validator `schema_errors` |
| 18 | (lens 7) one pass over the steps for both maps | lens (review) | rejected | dropped because the code is correct |
| 19 | (lens 8) long doc lines | lens (review) | rejected | dropped because the lines read fine |
| 20 | (refuter 7) a `shownAt(scene, n)` that returns a check | refuter (review) | rejected | dropped because `isShown` has one caller and its lazy set removes the cost |
| 21 | (refuter 1, lens) the Chrome look, the hash comments, the literal step 2, the `partsAt` comment, the lazy set, the docstring wording | review | acted | fixed in the review commit |
