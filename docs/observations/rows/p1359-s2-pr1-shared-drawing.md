# P1359 S2 PR 1: the move of shared drawing code: rows

Card: [P1359 #1949](https://github.com/xmejkal/spark/issues/1949). The plan (Opus) is in the store's `plans/p1359-s2-perfboard-placement.md`;
its "Plan council corrections" (spark-main, 2026-12-01) override it. This file holds the acted, raised and rejected findings
of that council for PR 1, the move with no behaviour change. PR 2 (the planner and the placement) is not in this PR.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | one helper for the box of a place, used by `BodyInBounds`, `BodyOnBoard` and `BodiesApart` | council correction 1 | acted | `spacing.BodyBox.of_place(part_px, place, turned_pins=None)`; `BodyInBounds` calls it (covered by the breadboard goldens; the test in `test_breadboard_layout` checks `of_place` alone); PR 2's two rules call it |
| 2 | drop mutation row 4 (`pin_hole_at` already keeps pins off rail holes) | council correction 2 | acted | PR 1 adds no mutation rows (it adds no logic); PR 2's rows leave this one out |
| 3 | `load_part_inputs` keeps the `full_surface` condition, pinned on button-light and button-light-xiao | council correction 3 | acted | `tests/test_planned_layout.py`: the board's record px come in only for a `full_surface` board, and `load_drawing_inputs` still chooses the 63-column or Wokwi's half board |
| 4 | `ThePerfboardAreaTest` docstring names the perfboard's imports | council correction 4 | raised | PR 2: it holds the imports of the planner and P1520; `svg_perfboard` imports `breadboard.svg_part` in this PR, which the test already allows (`breadboard` is an allowed import) |
| 5 | one code word for a body off the board on both kinds; "perfboard" in the step-1 words | council correction 5 | raised | PR 2 (names of the new codes and words) |
| 6 | the planner's search order, `catalog.undrawn` checked first | council correction 6 | raised | PR 2 (the planner) |
| 7 | `test_mcp_server.py:143` builds a perfboard project: reuse it | council correction 7 | raised | PR 2 (the interfaces step) |
| 8 | seven existing mutation rows anchor text that moved (`refused`, the part group's `_turn` and `_fit`, the perfboard's `_element`) | the build | acted | re-anchored to `planned_layout.py`, `svg_part.py` and `svg_perfboard.py`; each row's mutation and test stay the same; `tools/mutate.py --anchors` says "every anchor present, once" |
| 9 | `tests/test_architecture.py` lists the breadboard area's modules | the build | acted | `svg_part` is the one name added to the list (thirty-seven modules); no assertion is weaker |
| 10 | the moves change no byte of a golden, a fixture or a scene | the plan | acted | `git diff origin/main --stat` holds no file of `tests/data`, no `*.scene.json` and no `screens/` file |
| 11 | the evidence of row 1 for `BodyInBounds` is the goldens, as the test checks `of_place` alone | refuter | acted | row 1 says so now |
| 12 | `test_svg_part` asserted only that the rounded `x` is not the raw number | refuter | acted | it asserts the exact rounded value, "1.235" |
| 13 | the `turned_pins=None` branch of `BodyBox.of_place` has no production caller until PR 2 | refuter | raised | fixed by PR 2's use (its two rules call it with no turned pins) |
