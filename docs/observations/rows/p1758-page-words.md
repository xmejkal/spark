# P1758: the page's words on the free path, PR 1: rows

Card: [P1758 #2497](https://github.com/xmejkal/spark/issues/2497). The plan (`p1758-page-words.md`) with its scope decision, lens fixes and
refuter's fixes, built on `95ff40ef9` (origin/main). PR 1 holds steps 1, 3, 4, 5, 6, 7, step 2's rows except the look row, and B4's tick. B5 is PR 2.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan said grep found the old closing line and the old needs note "only in rows files and mutation rows, not in tests" | plan | acted | wrong: `test_needs.py` (the `--needs` note), `test_mcp_server.py` (the empty project's web note) and `test_flow.py` (`TheDeployNowTest`, the closing line) pin the old words, and `stations_said`, `NO_PERFBOARD` and one perfboard test pin `note_says_on_page` as the chat's caption. Their expected words change by design, never weaker: the new needs note, the new closing line, `BUILD_FIRST_ON_PAGE` |
| 2 | `look_view.test.ts` pinned the generic card's "Yes, run it" in its `look` helper | plan, step 3 | acted | the helper presses the look's own green "Look at the board" now; the test of `yes-card` (one card) stays as it was, because the look wraps its press in a `yes-card` group |
| 3 | the design area may not import the flow area, so `NO_NEEDS_ON_PAGE` cannot reuse `IDEA_NOW`'s page words by an import (lens fix 3) | lens | acted | the words are written out, and `test_the_needs_note_with_no_goal_starts_with_the_homes_words_P1758` pins the first sentences to `page_words.NOW_ON_PAGE[IDEA_NOW]` |
| 4 | the refuter's rule 2: a sentence that asks for a press names no Claude; a separate sentence may | refuter | acted | `test_a_sentence_that_asks_for_a_press_names_no_claude_P1758` splits every page sentence and checks it; the rule is in the docstring of `page_words.py` |
| 5 | `SCENARIO_FIRST_NOW` loses its first sentence "No scenario is written yet." when the first step has a row | plan, step 2 | raised | P1854 #2657 (v0.11): the scenario-first home keeps the plan's one row for both sentences; the paid simulation is not on the free path |
| 6 | the plan's `look` row of `NEXT_FREE_STEP_ON_PAGE` | refuter 3 | raised | PR 2 of P1758, with B5's look record: the look comes first after it passes, so a row for it would never move the NOW |
| 7 | B4's tick: `FirmwareReader` returns `ok` when `checks_reading.is_current_ok(check)` (refuter 4) | scope decision | verified | `TheFirmwareTickTest` (red first: `None != 'ok'`); `flow.md` and `firmware-codes.md` say it. The builder's report quotes the runs of `test_flow` and `test_checks_reading`; `test_flow_page` and `test_mcp_server` were not run here (the hook runs them) |
| 8 | the Copy line in the generic tool screen (`tool_screen.ts`) was a second copy of `copyLine` | review of the callers | acted | it calls `copyLine` now, so it too says "Copied." (one place for one job) |
| 9 | a bun test that replaced `setTimeout` for the Copy moment hung every later test of the process | own build | acted | the test restores `setTimeout` and `navigator` in `afterEach` |
| 10 | a test double of the clipboard returns no promise (3 older tests) | own build | acted | `copyLine` wraps the write in `Promise.resolve`; the older tests are unchanged |
| 11 | the image screen's chips and rows had no style | plan, step 7 | acted | `.image-rows`, `.image-chips`, a flush `ul.steps` and a green `.image-next` in `viewer.css`; the Chrome look is not run here |
| 12 | `CheckView` words: `data-check-working` and `data-design-working` carry no promise of seconds (lens fix 2) | lens | acted | "Checking the firmware…" and "Checking the design…" |
| 13 | the P1852 test that no yes card shows while the look runs counted the old "Yes, run it", so the new press would never trip it | own build | acted | its filter is the look's own green "Look at the board" now; the old P1852 mutation row is re-anchored on the look's own press and is caught. The P1691 (Copy) and P1770 (Wiring caption) rows are re-anchored too |
| 14 | the mutation rows run by hand | plan | verified | `tools/mutate.py --anchors tests/mutations/p1758-page-words.json`, quoted in the fix round's report; the full proof (`--copy`) was not run here |
| 15 | B5 (the look record, the home line after a look with no board, the look row's words and the port field) | scope decision | raised | PR 2 of P1758 |
| 16 | items 2, 3 and 4 of P1854 #2657 (tick, home line, port field) | scope decision | raised | spark-main removes the tick (item 2) from P1854 now; items 3 and 4 go with PR 2 |
| 17 | R1 (lens, should-fix): with a current firmware check of `problems` the home said "Next, check the firmware", for a check that already ran | review | acted | `next_free_step_says` keeps the whole free path then; red first in `test_a_current_firmware_check_with_problems_keeps_the_free_path_words_P1758_R1`, with its mutation row |
| 18 | L4 (should-fix): `ImageView` found `paintScreen`'s list by the class name "steps" | review | acted | `paintScreen` takes the step list's class as an optional argument |
| 19 | L5 (should-fix): `yesWords` in `tool_screen.ts` made an import cycle with `yes_card.ts` | review | acted | `yesWords` moved into `yes_card.ts` and `wordOf` into `view_parts.ts`; no old form is left |
| 20 | L6 and R3 (nit): Copy had no word when `data-copied` is missing, two timers on a double click, no catch for a throw at once | review | acted | fallback "Copied.", one timer cleared before a new one, try/catch; red first in `view_parts.test.ts` (two tests); the mutation rows are re-anchored |
| 21 | R2 (nit): `.image-next` painted the Copy button green too | review | acted | the rule reads `li > button:first-child`, the step button only |
| 22 | L1, L2, L3, L8 (nits): the docstring's third form, a literal for `IDEA_NOW`, a duplicate assertion, "deployed" and "the image" words | review | acted | fixed; the closing line says "put on the board", the image's first mention says "(the file you flash)" |
| 23 | LOOK1: the look's yes "Look at the board" was dark, because `.yes-card button:first-of-type:not(:last-of-type)` beat `.image-run` | spark-artifact's Chrome look, 2026-12-10 | acted | `:not(.image-run)` in both rules of `viewer.css` |
| 24 | LOOK2: the image screen's file chips were indented 40 px, with their text at the top of the pill | Chrome look, 2026-12-10 | acted | `.image-chips { padding-left: 0 }` and `.image-chips .chip { align-items: center }` |
| 25 | LOOK3: after Make the image two green buttons showed ("Look at the board" and "Make it again") | Chrome look, 2026-12-10 | acted | "Make it again" has the class `image-again`, which has no green rule, as the check screens keep "again" plain |

## Callers of what changed (grep on `95ff40ef9`, and the lane's Graphify)

- `show_flow.with_command`: `show_flow.reading_of` only (Graphify, L244). Its tests are `test_flow.ThePageWordsTest` and `TheStationWordsTest`. `test_deploy_service` is not a caller (a grep hit on `service_with_command`).
- `guide.with_steps` and `guide.perfboard_station`: `guide.station_steps` (`guide.py:417`).
- `phase_readers.FirmwareReader.read`: `phase_readers.READERS` (`:600`); its test is `test_checks_reading`.
- `page_words.NO_OPEN_PHASE_ON_PAGE`: `guide.no_open_phase_page`. `list_needs.NO_NEEDS_ON_PAGE`: `ListNeeds.build_answer`.
- `outcomeLine`: `paintScreen`. `copyLine`: `lineCard`, `needs_view.ts`, and now `paintScreen`'s step line. `yesButtons` (new): `ImageView`, `CheckView`, `LookView`.

## Mutation rows

`tests/mutations/p1758-page-words.json`: eleven rows, no tier key.

## What was not run

No hook (nothing is pushed), no Chrome look, no `mutate.py --copy` full proof; see the report.
