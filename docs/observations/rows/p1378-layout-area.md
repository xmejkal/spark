# P1378: the layout area is born: rows

Card: [P1378 #1979](https://github.com/xmejkal/spark/issues/1979). The plan was written by the plan writer (Opus) and
revised after the plan council (the everyday lens and the refuter). This file holds the acted, raised and rejected
findings only. 2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the design's PR 4 row said six catch sites, and there are seven | plan check | acted | design.md:468 says seven |
| 2 | sheet.py's catch sites are :309 and :331, not :308 and :330 | plan check | acted | in the PR's text |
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
