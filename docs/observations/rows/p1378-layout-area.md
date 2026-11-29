# P1378: the layout area is born: rows

Card: [P1378 #1979](https://github.com/xmejkal/spark/issues/1979). The plan was written by the plan writer (Opus) and
revised after the plan council (the everyday lens and the refuter). This file holds the acted, raised and rejected
findings only. 2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the design's PR 4 row said six catch sites, and there are seven | plan check | acted | design.md:468 says seven |
| 2 | sheet.py's catch sites are :309 and :331, not :308 and :330 | plan check | acted | sheet.py:309 and :331 in the PR's text |
| 3 | words.md:69 said the mm come in PR 4, but they come in PR 8 | plan check | acted | words.md, the surface row |
| 4 | the P691 guard missed `LayoutError(` calls | plan check | acted | tests/test_part_shape.py, the guard names both classes |
| 5 | `measure.imports_of` gives no area name for two import forms, so the core test did not see them | plan check | acted | `spark_areas_imported` in tests/test_architecture.py, an extra beyond PR 4's row, named in the PR |
| 6 | `cell` has three meanings: `Hole.cell`, `TrackGrid.cell` and `TrackWeights.cell` | plan council (lens, refuter) | acted | words.md, the `cell` row |
| 7 | "the library holds px and breadboard words until PR 8" | plan council | rejected | the split is done now: `BreadboardSurface` and `BreadboardHoleLedger` stay in drawing.py |
| 8 | the critical tier is full (50 of 50), so the identity row has no tier | plan council (refuter) | acted | tests/mutations/p1378-layout-area.json has no tier on any row |
| 9 | `LEAF_NAMES` must list the new leaf, or every planted tree fails U1 | plan council (refuter) | acted | tests/planted_tree.py |
| 10 | row p802 #0 anchors on a run of the leaf list | plan council (refuter) | acted | re-anchored |
| 11 | the AGENTS.md line is forced by `test_agents_md_names_the_areas_that_the_code_has` | plan council | acted | one line in the code-structure paragraph |
| 12 | row 5's near set holds test_layout_surface, which does not catch it | plan council | acted | the row's name says the whole suite decides |
| 13 | R3 at cli.py:184 alone | plan council (lens) | rejected | seven lines of core/cli.py print a class name, so R3 stays unchecked and the PR names it |
| 14 | the new area has no golden net, so the push's quick run failed `test_every_area_of_the_tree_has_a_golden_net_that_exists`; the plan said no `GOLDEN_NET_ELSEWHERE` entry was needed | the hook | acted | `tools/story_tests.py`: `"layout": "breadboard"` |
| 15 | test_wire_routing.py:363 is now :434 | plan council (refuter) | acted | step 2 renamed `drawing.Surface` there at :434 |
| 16 | the split departs from the literal text of design.md:324 | plan council (lens) | acted | design.md:324 says what moved and what stays, and the PR says so |
| 17 | a `hole.cell` read in a renderer could be taken for the grid's cell | plan council (lens) | acted | grep: no module of the breadboard area reads `hole.cell` (re-run by the final lens) |
| 18 | R3: a refusal that escapes all seven catches now prints `LayoutError` at cli.py:184 | final refuter | verified | checked: only the catch-all shows it, and no test or doc pins the old name |
| 19 | words.md:67 still said `LayoutError` is planned, and :62 lacked `LayoutError` and `HoleLedger` | final lens, refuter | acted | words.md |
| 20 | the docstring of `spark_areas_imported` named the wrong two forms | final lens, refuter | acted | "the first and the third", tests/test_architecture.py |
| 21 | `cell` reads like `Hole.column` and the breadboard's row | final lens, refuter | acted | words.md, the `cell` row's "It is not" |
| 22 | `top` in `BreadboardSurface.__init__` is rebound a few lines later | final lens | acted | the first is `least_y`, and mutation row 4 is re-anchored |
| 23 | design.md:324 said PR 4 moved `Surface` and `HoleLedger` only, but `Hole` moved too | final lens, refuter | acted | design.md |
| 24 | the `by_gap` assertion compared a cell with itself | final lens, refuter | acted | the literal (0, 11) |
| 25 | the core test no longer flagged a top-level `import flow` | final lens, refuter | acted | the helper's result is joined with `measure.imports_of` |
