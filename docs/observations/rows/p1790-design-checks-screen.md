# P1790: the design checks screen and "Check the design" on the home: rows

Card: [P1790 #2555](https://github.com/xmejkal/spark/issues/2555). The plan was written by the plan writer (Opus) and checked by the refuter; the
board's words (spark-artifact, approved by the PO on 2026-12-09) and the refuter's six findings are parts of the plan. This file holds the acted,
raised and rejected findings only, then each changed test expectation and each golden that changed.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a fix line can name a CLI command (`rules_check.py:211-213`), so the page must not show `fixes` as they are | plan refuter | acted | `fixes_on_page` per result: the fix itself when it names no script and no flag, else the row of its rule in `FIX_ON_PAGE` (the floating input's), else null; the view draws a "Fix:" line only from it. Mutation row 5 |
| 2 | `findings_of` has three Findings, and `NOTHING_ASKED` has none of the page's pair | plan refuter | acted | `page_findings` gives each of the three its `on_page` pair; `FindingsTest` runs the real `findings_of` for all three |
| 3 | the label change touches the page's rows only; the chat's `PIN_NAMES_NOW` and `REWIRE_NOW` stay | plan refuter | acted | `NOW_ON_PAGE`'s two values, `IMAGE_OLDER_NOW`'s and `FREE_PATH_ON_PAGE` say "Check the firmware" and the design; `STEP_LABEL["check-firmware"]` is "Check the firmware"; `tests/test_mcp_server.py` pins the new label |
| 4 | the screen's firmware button must come from the flow's step, and show after a refusal too | plan refuter | acted | `CheckDesign.run` puts `check_step` in `next`; the server adds its label and `pressable`; Python's `firmware_button_on_page` ("Check the firmware anyway") exists only after a problem; `CheckView` draws the step before "again" (all fine) or after it (a problem) |
| 5 | `show_flow.py`'s `--help` says the next step is check-firmware | plan refuter | acted | the help names check-design first (P1790); `CheckDesign.DETAILS` names `fixes`, the `_on_page` keys and the next step |
| 6 | the plan's line numbers moved (`data_keys` at `check_design.py:124`) | plan refuter | acted | the builder read the code, not the numbers |
| 7 | "Run the checks again" (and the firmware's "Check again") showed the last answer again, with no yes card: `HeldCall` comes back to a landed answer while the stage is `yes` | build | acted | found while testing the design screen's "again" press; a pre-existing bug of P1691. The press clears `held.landed` first; `check_view.test.ts` "Check again reaches the yes card" pins it for the firmware too. The Chrome look should still try it |
| 8 | `counts_on_page` and `firmware_button_on_page` are keys of some answers only, but `data_keys` is tested to equal the answer's keys | build | acted | `data_keys` holds `verdict_on_page` (always there); the two optional ones are named in `DETAILS` and `json.md` |
| 9 | the map's page has a budget of 400 lines, and a new module is one more row | build | acted | the page words are in `check_design.py` and the plan's module `design_page_words.py` is gone: no new module, no new map row |
| 10 | the plan's mutation row 1 names PhysicsCheck's `fixes`, but the one test that proves a fix kept is the buildability's | build | acted | row 1 names BuildCheck's. No test builds a physics problem with a fix in the golden net: the physics `fixes` has no row (mutation row 10 gives it one) |
| 11 | when the simulate has no sim files the home's first step is the build, but the NOW sentence says "Press Check the design below" | plan (its edge) | raised | P1795 [#2563](https://github.com/xmejkal/spark/issues/2563) writes the NOW line again, as the plan said |
| 12 | six older mutation rows lost their anchor (the `check.py` returns, `check_view.ts`'s block line, `guide.py`'s page line) | build | acted | each row's `find` (and its `replace`) follows the moved code with the same defect: p143-severity, p1691-firmware-web, p1733-page-words, sprint-3-p11, sprint-5-p8, sprint-8-p57; `--anchors` says every anchor is there once |
| 13 | an `ok` check that left an item unchecked showed a grey question mark and its unmeasured lines were not listed, so the counts line named lines nobody could see | lens 1+2 | acted | `kind_of` is blind only for could-not-run; an `ok` or `problems` check keeps its mark and lists its `unmeasured` lines; the counts line counts the lines listed (`unmeasured_on_page`), and a test pins the mixed case and the equality. Mutation row 11 |
| 14 | one check with two problems says "1 check found a problem" and "Read the problems below" | lens 3 | rejected | the board does not say; the plural follows what is listed (the problems), the verdict what is counted (the checks) |
| 15 | the firmware step's `why` began "The design checks are done", also on a refusal | lens 4, refuter R3 | acted | `FIRMWARE_STEP_WHY` is neutral: "Claude can run the free checks of the firmware next ..."; a test says it holds no "design" |
| 16 | `says_of` had a KeyError for an input with no row in `SKIPPED_ON_PAGE` | lens 5 | acted | `.get` with "<input> is not given yet."; a test |
| 17 | `test_json_contracts` pinned only the keys that every answer has | lens 6 | acted | one test: `counts_on_page` and `firmware_button_on_page` are in the answer exactly when they apply |
| 18 | `scripts/check_firmware.py`'s docstring still said "Run the free checks" | lens | acted | "Check the firmware, for free, and print ..." |
| 19 | the three fixtures held a path of the builder's own worktree in `next[*].line`, a machine path, and read null in an archive copy | refuter R1 (blocker) | acted | `fixture_text` drops `line` of each step; the fixtures were written again; a grep of the diff for the worktree, the development folder and the home variable finds none |
| 20 | `DETAILS` said "the answer's next step is check-firmware", but check_all's `--json` and text show no next | refuter R2 | acted | "the MCP and page answer's next step" |
| 21 | Again then Cancel lost the last answer (the same on the firmware screen) | refuter R4, Chrome look L5 | acted | `CheckView` keeps the answer that "again" set aside, and Cancel brings it back; a test on the design screen. Mutation row 13 |
| 22 | the same "again" bug in `image_view.ts:88` | refuter R4 | raised | P1828 [#2609](https://github.com/xmejkal/spark/issues/2609) |
| 23 | PhysicsCheck's `fixes` had no test | refuter R5 | acted | `FixesStayWithTheirProblemsTest` runs the physics check on a finding with a fix. Mutation row 10 |
| 24 | a sentence above the box repeated the verdict ("... found 1 problem. Read what the page says under it ...") | Chrome look L2 | acted | it is the Finding's page sentence; the check-design screen does not draw findings when it has rows, the chat keeps them. Mutation row 14 |
| 25 | the verdict text and row marks touched the box's left border | Chrome look L3 | acted | `.check-blocks.design` has padding 8px 12px |
| 26 | the dark verdict box | Chrome look L3 | raised | a comment on P1807 [#2578](https://github.com/xmejkal/spark/issues/2578) |
| 27 | a problem line showed the rule id "[floating-input]" | Chrome look L4 | acted | `problems_on_page` leaves the id out, the view draws it. Mutation row 12 |
| 28 | the golden `check-all-problems-floating-input.json` holds `problems_on_page` | build | acted | written again with SPARK_ACCEPT=check-all, read in git diff: three lines |
| 29 | after a good run "Run the checks again" was the green button, and the board makes "Check the firmware" green | Chrome look L1 and re-look | acted | `CheckView`: with no "anyway" word the next step gets `check-run` and "again" gets `check-next`; after a problem it stays the other way round. Two class assertions in `design_check_view.test.ts`, failing first |
| 30 | the hook: `test_design_basis` found `docs/guide/design-basis.json` stale (the new `verdict_on_page` key) | hook, first push | acted | `tools/design_basis.py --write`, one key and one line |
| 31 | the hook: `test_no_magic_strings` found `fix_on_page` deciding on the literal `" --"` | hook, first push | acted | the two marks are the named constant `COMMAND_MARKS`. Mutation row 4 re-anchored and caught by hand |
| 32 | the hook: `test_observation_rows` read the table of changed expectations as a row numbered "test" | hook, first push | acted | that table is a list now |
| 33 | the hook: `test_suite_temp` found `test_design_page_words.py` without `suite_temp` first | hook, first push | acted | it imports `suite_temp` first, as the other modules do |

## Changed test expectations

- `tests/test_flow.py` `a_checked`: also saves a current check-design record, because the tests of the firmware, image and look steps are about those steps; the design step now comes before them while no check-design record is current.
- `tests/test_flow.py` the scenario and kept-build tests that read `next`: `check-design` first in the list, because the home's first step in a simulate with no check-design record is the design check (the answer 3 of the PO).
- `tests/test_flow.py` `test_no_next_only_op_is_one_the_page_runs`: `check-design` is one of the ops, for the same reason.
- `tests/test_flow.py` the simulate with no sim files: `design_checks_on_page` is `DESIGN_NOW_PRESS`, because the simulate's NOW names the button (row 11).
- `tests/test_flow.py` `FlowFollowUp` test: `check-design` first, for the same reason.
- `tests/test_mcp_server.py`: the label of `check-firmware` is "Check the firmware", from the PO's answer 3 and the board's words.
- `tests/test_json_contracts.py`: check_all's keys hold `verdict_on_page`, for P1790's page line.
- `tests/golden-checks/check-all-problems-floating-input.json`: the new keys only (see below), for P1790.

## Goldens that changed

- `tests/golden-checks/check-all-problems-floating-input.json`: `what_on_page` on each result, `says_on_page` on the skipped one, `fixes` (the rules,
  buildability and physics results), `fixes_on_page` on the rules result, and at the top `verdict_on_page`, `counts_on_page` and
  `firmware_button_on_page`. Nothing else.
- `tests/golden-design/check-spine-ok-keep.txt`: one `next:` line, the design step first (`check_all.py --project ...`). Nothing else.
- `screens/tests/fixtures/web-tools.json` (written by `tests/test_screens_contract.py --write`): the label of `check-firmware` ("Check the firmware"), and
  the label and the summary of `check-design`. Nothing else.
- `screens/tests/fixtures/p1790/*.json` are new, written by `tests/test_design_page_words.py --write`.
