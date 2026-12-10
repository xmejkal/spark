# P1823: the home's Parts station opens the needs screen: rows

Card: [P1823 #2599](https://github.com/xmejkal/spark/issues/2599). The plan writer (Opus), a Sonnet lens and an Opus
refuter checked the plan before the build. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | Parts only: `NeedsView` cannot change needs, so two stations would open one page; the Needs station goes to P1831 #2616 | refuter | acted | `guide.with_steps` gives the step to the Parts station only; mutation row 2 |
| 2 | `NEEDS_STEP_WHY` is "Show each need with the parts that fit it and the part picked. It only reads." | lens | acted | `offer_steps.NEEDS_STEP_WHY` |
| 3 | the `with_steps` parameter is `parts_step`, because `guide.py` already has `open_needs` | lens | acted | `with_steps(stations, wiring, parts_step=None)`: a default, so the two P1770 tests that call it with two arguments stay as written |
| 4 | a broken needs file answers `could-not-run` with no fix (the plan's C6 was wrong) | lens | acted | `docs/guide/agents/flow.md` says `could-not-run` |
| 5 | the bun pin lists a `needs` tool | lens | acted | `screens/tests/flow_view.test.ts` asserts the fixture's tools hold `needs` (it already did) |
| 6 | on a fresh project the click shows "No needs yet", which is true | lens | acted | said in the PR body |
| 7 | the helper `stations_said` in `tests/test_flow.py` gives the Parts station the needs step: a spec change of an expected value, not of an assertion's meaning | plan, step 1.4 | acted | `stations_said`, `needs_step_shown`; the three whole-guide tests take it with no edit of their own; the "every other station has null" assertion leaves out `parts` |
| 8 | the op `needs` had no `OP_SCRIPTS` row, and no caller had needed one; the new Parts step would have got no copy line (`needs.py` is not a file) | build | acted | `OP_SCRIPTS["needs"] = "parts.py"` in `core/renderers.py`; mutation row 5; found by `test_every_op_a_flow_step_names_has_its_script` |
| 9 | P1795 also touches `guide.py`, `flow.md` and `test_flow.py` in other places | plan council | acted | main merged twice (P1795, then P1808) before the push; the merges were clean |
| 10 | row 8 overstated the old fault | branch refuter and lens | acted | row 8 says the step would have got no copy line |
| 11 | `flow.md` said the Perfboard station has no link on this page, and later in the same paragraph that it is a button | branch lens | acted | it says no link in `page.html`, and a button on `--web` |
| 12 | `parts_step` is named for its station and its sibling `wiring` carries no `_step` | branch lens | rejected | not a blocker; the docstring of `with_steps` names both, and a rename would touch the P1770 tests for style only |
| 13 | nothing on a station button says which screen it opens | branch lens | raised | a comment on P1831 #2616 |
| 14 | at 900 px the head before P1808 ran the Parts box into "Parts list" | Chrome look | acted | main with P1808 merged; the second look checks 900 px |
| 15 | after Enter on a station, the focus drops to the page body, and the opened screen has no heading | Chrome look | raised | a comment on P1718 #2449 |

## Mutation rows

`tests/mutations/p1823-parts-station-step.json`: five rows, none critical. Each was run by hand and killed.

## What was not run

- No Chrome check of the `--web` page, no `mutate.py --copy`, no full suite.
