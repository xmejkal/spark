# P1549: the step veil rows

Card: [P1549 #2206](https://github.com/xmejkal/spark/issues/2206). 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's mask and clone for the wire | council | acted | no mask and no clone: a plain rect veil, the step's own part and wire groups raised above it by `appendChild`, and a ring of r 5 at each open hole (the smaller of the council's two ways; `svg_vocabulary.ts` is unchanged). The raise leaves those groups in a new z-order for the rest of the walk |
| 2 | `spotlight` held holes, parts and joins | council | acted | holes and parts only; the step already names its wire |
| 3 | the plan's button-light step 5 `{holes: [14t.a, 45b.f], parts: [], joins: [5]}` | build | acted | the key has no `joins`: `{holes: [14t.a, 45b.f], parts: []}` (`test_each_step_after_the_first_says_what_it_is_about_for_the_veil`) |
| 4 | the plan's `veilMarks(spotlight, holes, viewBox, boxes)` with measured boxes | build | acted | `veilMarks(spotlight, holes, viewBox)`: no box is measured, since the part's group is raised whole |
| 5 | the drawing itself (veil, rings, raised groups) is tested | build | acted | the review (row 12) added bun tests of `drawVeil` on a plain object tree (order, rings, removal); the look itself is proved by the Chrome look check, done by spark-artifact |
| 6 | the perfboard veil | council | raised | a new card (two faces, the trail polyline); `perfboard_kind.py` does not ask for the spotlight |
| 7 | six mutation rows in `tests/mutations/p1549-step-veil.json` | build | acted | anchors proven with `tools/mutate.py --anchors` |
| 8 | the ring colour (teal, as the preview's new place) and 1.5 px were chosen by the builder | build | raised | not on the artboard's list; destination: the look check, a card for each gap |
| 9 | review (refuter and spark-artifact's look check): the raise moved groups for good, so after Back and Next a preview's wires and moved part painted over its marks, and raised wires covered other parts' pads and captions | refuter | acted | `Mounted.order` keeps the svg's children as mount left them. Each `drawVeil` puts them back, then inserts the veil, the raised groups and the rings before the `.preview-marks` group. Test: Next, Back, Next gives the first Next's order |
| 10 | review: on a place step the raised part covered its own rings | refuter | acted | the rings are their own group `step-rings`, inserted after the raised groups; test pins the order |
| 11 | review: the veil covered the whole view box, so the light margin turned grey | refuter | acted | `plateOf` takes the picture's first rect with a rx (the board's plate), the whole view box when there is none; `veilMarks` takes that box, no number in the code |
| 12 | review: council point 6 was not done, spotlight reached Claude | refuter | acted | `_without_spotlight` in `calls._without_svg`; `test_the_steps_spotlight_goes_to_the_app_and_not_to_claude`, a row, and a line in `docs/guide/agents/layout.md`. Two old tests compared Claude's text to the App's whole envelope and now drop `spotlight` on the expected side (`test_claude_gets_the_envelope_without_the_svg_and_the_app_gets_it_whole`, `test_tools_call_edit_layout_dry_run_gives_the_envelope_as_text_and_structured_content`) |
| 13 | review: `drawVeil` had no test | refuter | acted | `step_veil.test.ts`: order after Next, Back, Next, restore on a step with no veil, the old veil removed, the plate, the rings last |
| 14 | the hook refused two rows of other cards (p1302 row 3, p1491 row 8) whose `find` was the lines of `_without_svg` that this review rewrote | hook | acted | re-anchored to the new lines with the same effect (the picture is kept in Claude's text; a preview's scene is returned whole), anchors proven |
| 15 | second look check: on p934-epaper the module hangs below the plate, so a plate-only veil cut it | spark-artifact | acted | the veil rect is the union of the plate and the measured boxes of the parts shown (`unionBox`, `boxOfElement` as the marks use it); tests on a plain tree with a box past the plate edge and with a hidden part |
