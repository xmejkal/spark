# P1257: the goal under the title and a sentence to copy at Needs: rows

Card: [P1257 #1816](https://github.com/xmejkal/spark/issues/1816), trimmed on 2026-12-10 to the `--web` page. The plan
(`p1257-goal-and-sentence.md`, read on `550a9f0dc`) and its refuter's fixes were built on `b07b34a9e`.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's lines moved: `reading_of` is at `show_flow.py` L229 (as the lane's graphify said), `needs_step` and `with_steps` now hold P1831's Firmware step (`guide.py` `with_steps(stations, wiring, parts_step, firmware_step)`), the Parts step test is at `tests/test_flow.py` ~L1214, the `--needs` note's two tests are `test_needs.py` L172 and `test_mcp_server.py` ~L2427 (the plan said L2390) | plan | acted | each was re-read in the code before the edit |
| 2 | refuter 2: `tests/mutations/p1060-flow-reading.json` row 3 anchored on `PublishedPageStore(project).read(), steps)`, which `goal_of(project)` last breaks | refuter | acted | the row's `find` and `replace` lose the closing parenthesis; `mutate.py --anchors` proves it |
| 3 | refuter 1: the tell stands only where the brief has a goal, because the `--web` gate (P1842) is not on main yet and the new words promise a line | refuter | acted | `ListNeeds` sends `tell` only with no needs and a goal; with no goal the note keeps the old words (`NO_NEEDS_ON_PAGE`), so `test_needs.py` L172 and `test_mcp_server.py` L2427 keep their assertions |
| 4 | refuter 3: the `test_mcp_server` needs-note test (L2424) runs an empty folder `--web` refuses | refuter | acted | said in the commit; the new P1257 test there uses a brief-only folder, which P1842 opens |
| 5 | refuter 4: the Needs station had no button, so the person would not find the sentence | refuter | acted | `guide.with_steps` gives the Needs station the Parts station's needs step; the label "Show the needs" is the step's own (`page_words.STEP_LABEL`); `stations_said` and the "every other station has null" assertion in `test_flow.py` take `needs` in: a spec change of expected values, not of an assertion's meaning |
| 6 | `data.goal` is masked as a path is | plan, unchecked | verified | `test_the_goal_is_masked_as_a_path_is_P1257` |
| 7 | the home draws the goal as `p.home-goal` right after the `h2` with no label and no new CSS | plan, open choice 2 | acted | `flow_view.ts`; the plan's recommendation |
| 8 | the Idea station's clipped `your goal is “…”` still says the goal a second time | plan, open choice 4 | rejected | dropped because the station line is the published page's markup, which this release does not change |
| 9 | whether a pasted "Write the needs of this project from my goal." starts the needs step in Claude Code | plan, unchecked | raised | a comment on P1257 #1816 (the walk of the release tries it) |
| 10 | `--web` could not open a brief-only project before P1842 | refuter 1 | verified | P1842 (#2655, 8f1c7ebcb) was on main at the last fetch and is merged here; `test_a_brief_only_folder_gives_the_goal_and_the_tell_through_the_server_P1257` runs on a brief-only folder; the Needs-station step on it is the new `test_flow` assertion |
| 11 | refuter: the docs said only Parts holds the needs step | refuter | acted | "Needs and Parts" in `flow.md`, the `ShowFlow` docstring, `guide.station_steps`, `offer_steps.py` and the `stations_said` docstring |
| 12 | `tell` already means two other things (`words.md`) | lens | acted | renamed to `paste_line` (data), `pasteLine` (TypeScript) and `WRITE_NEEDS_LINE`; a row in `words.md`; the mutation rows follow |
| 13 | `json.md` did not say what `paste_line` holds | lens | acted | one sentence: a string or null, null with needs or with no goal |
| 14 | `goal_of` reads the brief a second time | lens | acted | the idea reading holds the goal only inside its sentence, so there is none to take; a one-line comment says why the second read stays |
| 15 | one bun test pinned two cases; the new `assertIsNone(goal)` in the old `test_mcp_server` test repeated the brief-only test | lens | acted | two bun tests; the assertion is dropped |
| 16 | the line block had no gap before Copy and no align with the note above | Chrome look | acted | `.paste-line` in `viewer.css`, 40px in as the note's list is; the bundle is rebuilt |
| 17 | Copy gives no sign that it copied | Chrome look | raised | a comment on P1758 #2497 |
| 18 | the note says "from your goal" where the brief holds no goal | Chrome look | raised | a comment on P1758 #2497 |
| 19 | the stdio note keeps the chat words, and the page's line is absent there | lens | raised | a comment on P1758 #2497 |

## Mutation rows

`tests/mutations/p1257-goal-and-sentence.json`: ten rows, no tier key, and the P1060 row 3 re-anchored.

## What was not run

See the build report: no full suite, no hook, no Chrome look, no `mutate.py --copy`.
