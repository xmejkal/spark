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
| 8 | the op `needs` ran no script: `script_of("needs")` was `needs.py`, so the step's CLI command would have been wrong | build | acted | `OP_SCRIPTS["needs"] = "parts.py"` in `core/renderers.py`; mutation row 5; found by `test_every_op_a_flow_step_names_has_its_script` |
| 9 | P1795 also touches `guide.py`, `flow.md` and `test_flow.py` in other places | plan council | raised | merge main before the push (the caller's) |

## Mutation rows

`tests/mutations/p1823-parts-station-step.json`: five rows, none critical. Each was run by hand and killed.

## What was not run

- No Chrome check of the `--web` page, no `mutate.py --copy`, no full suite.
