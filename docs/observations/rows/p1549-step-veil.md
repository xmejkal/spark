# P1549: the step veil rows

Card: [P1549 #2206](https://github.com/xmejkal/spark/issues/2206). 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's mask and clone for the wire | council | acted | no mask and no clone: a plain rect veil, the step's own part and wire groups raised above it by `appendChild`, and a ring of r 5 at each open hole (the smaller of the council's two ways; `svg_vocabulary.ts` is unchanged). The raise leaves those groups in a new z-order for the rest of the walk |
| 2 | `spotlight` held holes, parts and joins | council | acted | holes and parts only; the step already names its wire |
| 3 | the plan's button-light step 5 `{holes: [14t.a, 45b.f], parts: [], joins: [5]}` | build | acted | the key has no `joins`: `{holes: [14t.a, 45b.f], parts: []}` (`test_each_step_after_the_first_says_what_it_is_about_for_the_veil`) |
| 4 | the plan's `veilMarks(spotlight, holes, viewBox, boxes)` with measured boxes | build | acted | `veilMarks(spotlight, holes, viewBox)`: no box is measured, since the part's group is raised whole |
| 5 | the drawing itself (veil, rings, raised groups) is tested | build | raised | bun has no DOM here, so only `veilAt` and `veilMarks` are pinned; the drawing is proved by the Chrome look check, destination: spark-artifact (not done by this builder) |
| 6 | the perfboard veil | council | raised | a new card (two faces, the trail polyline); `perfboard_kind.py` does not ask for the spotlight |
| 7 | six mutation rows in `tests/mutations/p1549-step-veil.json` | build | acted | anchors proven with `tools/mutate.py --anchors` |
| 8 | the ring colour (teal, as the preview's new place) and 1.5 px were chosen by the builder | build | raised | not on the artboard's list; destination: the look check, a card for each gap |
