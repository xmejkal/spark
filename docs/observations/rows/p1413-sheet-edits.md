# P1413: after a layout edit, `flow.py show` names the rebuild: rows

Card: [P1413 #2028](https://github.com/xmejkal/spark/issues/2028). The plan writer (Opus) wrote the plan and the refuter
(Opus) fixed it. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the new module must be in the architecture test's module list and in `docs/guide/map.md` | refuter | acted | `sheet_reading` is in `TheFlowAreaTest.MODULES`, and `tools/map.py --write` wrote the map |
| 2 | a layout record that cannot be read makes `flow.py show` exit 2 with no `next` | refuter | acted | `TheSheetEditsTest.test_a_layout_record_that_cannot_be_read_...` pins the exit code and the empty `next`. The PR names the change |
| 3 | "this plan changes no fingerprint" is wrong: `PLAN_INPUTS` lists built-from.json | refuter | acted | the PR says that the first rebuild of an unchanged project writes new bytes, so a held `--seen` of show-layout gets a new scene once |
| 4 | an undo back to the drawn edits still names the build in the undo's `next` | refuter | raised | destination: a comment on P1857 #2661 (https://github.com/xmejkal/spark/issues/2661#issuecomment-7614355047), which can read `why_edits_not_drawn` |
| 5 | a layout record that cannot be read is written as `layout_edits: null` and is stale after it is moved aside | refuter | acted | `TheSheetEditsTest.test_a_build_that_met_a_broken_record_wrote_null_...` |
| 6 | P1267's `picture_note` stays on file times | plan, open choice 3 | rejected | dropped because it also covers the Wokwi editor's moves, which this card does not touch. P1267 #1826 is closed, so no comment goes there |
| 7 | the card's MOVE is refused on the `BUILT` xiao fixture ("no room"), so the test builds from `tests/data/breadboard/button-light` | build | acted | the refuter ran the MOVE on the xiao copy and saw the refusal |
| 8 | the new module took `docs/guide/map.md` to 401 of its 400 lines | build | raised | `tools/map.py` drops the blank line after "## Registries", as P1419 did for the area headings. Destination: a comment on P1903 #2728 (https://github.com/xmejkal/spark/issues/2728#issuecomment-7614353600), the spike that splits the files at their limit |
| 9 | P1413's `return [build_step(project)]` made the anchor of `p1034-phase-steps.json` row 7 occur twice | refuter | acted | the row's find holds the line above it, `if fact == flow_codes.NO_SIM_FILES:`. `mutate.py --anchors tests/mutations/*.json` finds every anchor once |
| 10 | the card's test assertion `said["next"][0] == written["next"][1]` holds before the edit too | refuter | rejected | dropped because the `stands_at` assertion beside it proves the step is the breadboard's. Before the edit the same build step comes from the simulate |
| 11 | the two new phase lines name a file and not the layout record, and say no step | lens | rejected | dropped because they keep the form of their neighbour `SHEET_STALE_MESSAGE` ("breadboard.md is from other requirements than requirements.json"). The NOW sentence says the step |
| 12 | `BUILT_FROM_EDITS`, `layout_edits` and `breadboard_edits` name one thing three ways | lens | acted | the `#:` line of `BUILT_FROM_EDITS` names `planned_layout.breadboard_edits`. The key and the function keep their names |
| 13 | the card's test bundles the undo, and its name says "edit_s" | lens | acted | the undo is its own test, `test_an_undo_back_to_the_drawn_edits_makes_the_sheet_current_again`, and the card's test is renamed |
| 14 | the fact "a stale sheet's next is the build" stands in five places | lens | rejected | dropped because each page outside `flow.md` holds one clause for its own reader, and `flow.md` holds the details |
| 15 | `SHEET_STALE_NOW` on the page could say "You changed the layout" | lens | rejected | dropped because the same sentence also covers a sheet from other requirements |
| 16 | `flow.md` names the file and not the layout record, and a keep test name says "gives" | lens | acted | `flow.md` says "the layout record (`.spark/layout-edits.json`)". The test is `test_no_layout_record_records_no_parts` |
| 17 | the new tests read the code's own constants as their expectation (`test_self_confirmation`, the push hook of 2026-12-11) | hook | acted | the tests pin the literal words and the key `"layout_edits"`. `flow_codes.SHEET_STALE_NOW` joins `MAY_READ` with the reason of its neighbours in the button test (P1733) |
