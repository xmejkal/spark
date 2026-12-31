# P2037 PR 7a-1: the record and its rule: rows

Card: [P2037 #2894](https://github.com/xmejkal/spark/issues/2894). The plan is `plans/p2037-pr7-breadboard-shape.md` of the store, sections 2, 6 and 8.
These rows are what the build found where the plan was wrong or silent. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "The rule list at `:570` gains `relief_problems`" | the plan, section 6 | acted | `part_records.RULES` (line numbers moved); one import and one name. `sourcing` already imports `breadboard` modules, and `breadboard_relief` imports only `spark.records.provenance`, so no cycle |
| 2 | "`tests/test_architecture.py`: if the breadboard area has a module list, it gains `breadboard_relief`" (plan: not checked) | the plan | acted | `TheBreadboardAreaTest.MODULES` is that list, and its count word is now "thirty-nine" |
| 3 | `KEY_FACTS` is named in the module's list | the plan | acted, not built | nothing in 7a-1 reads the keys, so the constant would be dead code. It comes with PR 7c, whose rule reads it (row 27) |
| 4 | the plan's table lists the funnel before the hole depth; the sentence says "hole depth and funnel" | the plan, sections 1 and 2 | acted | the record holds the facts in the caption's order (channel width, depth, mouth, hole mouth, inside, corner, depth, funnel) so `not_verified` needs no sort; the words are "corners" and "funnel", as the sentence says them |
| 5 | `relief_problems` "names each missing fact" | the plan | acted | one sentence that lists every missing name, not one sentence for each |
| 6 | the plan's rule does not say what a record with no `physical.thickness_mm` does | the build | acted | with relief facts and no thickness (or a body that is no number) the rule refuses: a depth cannot be checked against nothing. The corner and the funnel may be 0 (square corners, no funnel); the other sizes are above 0 |
| 7 | the rows 1 to 6 of the plan's section 8 | the plan | acted | `tests/mutations/p2037-pr7a1-relief-record.json`; each mutant, planted by hand on the module with `tests.test_breadboard_relief` alone, turned it red; `--anchors` says every anchor is present once. The proving run of the rows belongs to the sweep |
| 8 | not run: no other test module, no full run, no `check_commit` FAST_TESTS | the brief | raised | the session runs the rest before the push (`test_architecture`, `test_check_docs`, the part library's record checks, the map and design-basis goldens, `test_self_confirmation`) |
| 9 | lens SHOULD: "measured" is the person's calipers (plan section 12), so a scaled size is "scaled off the drawing" | lens | acted | `words.md`, `never-assume.md`, `breadboard_relief.py` and the record's source and note strings say "scaled off the drawing" |
| 10 | refuter SHOULD: a hole mouth must be narrower than the holes' pitch, or the wells overlap | refuter | acted | `relief_problems` refuses a mouth of 2.54 or more. The record holds no pitch fact, so `HOLE_PITCH_MM = 2.54` is a literal with a one-line comment. A test (2.6 and 2.54 refused, 2.1 passes) and row 7 |
| 11 | lens SHOULD: rows for the uncovered branches | lens | acted | rows 8 to 13 (channel width against body height, funnel against depth, the corner's upper bound, `_size`'s bool test and `isfinite`, the missing-thickness refusal); each planted by hand, and `tests.test_breadboard_relief` went red; `--anchors` is clean |
| 12 | lens SHOULD: tests for a missing `body_mm`, a non-numeric width, and the refusal's sentence | lens | acted | one test with three cases, asserting the sentence |
| 13 | lens NIT: one order for `RELIEF_FACTS` and the Value's fields | lens | acted | the fields follow the record's order |
| 14 | lens NIT: the tests' temp folders leak when a test fails | lens | acted | `scratch(test)` removes each with `addCleanup` |
| 15 | refuter NIT: "one with only some is refused" in `patterns-and-names.md` | refuter | acted | worded so, and the page keeps its line count |
| 16 | refuter NIT: zero-size tests for the channel mouth and the hole inside | refuter | acted | added to the zero-size test |
| 17 | lens NIT: a cited fact with no `cites` | lens | rejected | dropped because it is not this rule's job: the plan's refusals do not list it, and `provenance`'s own checks own a fact's kind |
| 18 | lens NIT and refuter NIT: the other words rows, and the `data/breadboards.json` `//records` clause | lens, refuter | rejected | dropped because they belong to 7a-2 and 7c, which read the relief |
| 19 | two generated outputs move with the record: 11 screen fixtures (only `data.fingerprint`) and the golden `parts-index-passages-ok-dry-run.txt` (334 to 342 passages, the 8 new relief facts) | the push's quick checks and story run | acted | regenerated on purpose (`python3 tests/test_screens_contract.py --write`, `SPARK_ACCEPT=parts`), each compared: no other key or line moved |
| 20 | main now has six modules with borders, and parts and facts may not import a wiring board: the import of row 1 breaks them | the join with main, 2026-12-31 | acted | `breadboard_relief.py` moved from `scripts/spark/breadboard/` to `scripts/spark/sourcing/`, with its tests, its mutation rows and the map; `test_architecture` is green, and red with the module in its old place |
| 21 | refuter MUST: a whole number that no float holds (10 to the 400) crashes the load of a project's copy with `OverflowError` (the P434 trap) | refuter, 2026-12-31 | acted | `_size` compares with `math.inf`, and the corner's bound doubles the radius and divides nothing; a test and row 14 |
| 22 | refuter SHOULD: a channel mouth wider than the board passes | refuter, 2026-12-31 | acted | the mouth is held to the body's height, and so is the width, because the mouth is never narrower; a test and row 8 |
| 23 | refuter NIT: a height that is no number has no test | refuter, 2026-12-31 | acted | one more case in the last test, and row 15 |
| 24 | refuter: a mouth of 6 mm passes and would cut into the rows of holes beside the channel | refuter, 2026-12-31 | raised | for 7a-2, which draws the channel and knows where the rows are |
