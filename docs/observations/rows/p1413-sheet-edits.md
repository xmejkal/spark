# P1413: after a layout edit, `flow.py show` names the rebuild: rows

Card: [P1413 #2028](https://github.com/xmejkal/spark/issues/2028). The plan writer (Opus) wrote the plan and the refuter
(Opus) fixed it. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the new module must be in the architecture test's module list and in `docs/guide/map.md` | refuter | acted | `sheet_reading` is in `TheFlowAreaTest.MODULES`, and `tools/map.py --write` wrote the map |
| 2 | a layout record that cannot be read makes `flow.py show` exit 2 with no `next` | refuter | acted | `TheSheetEditsTest.test_a_layout_record_that_cannot_be_read_...` pins the exit code and the empty `next`; the PR names the change |
| 3 | "this plan changes no fingerprint" is wrong: `PLAN_INPUTS` lists built-from.json | refuter | acted | the PR says that the first rebuild of an unchanged project writes new bytes, so a held `--seen` of show-layout gets a new scene once |
| 4 | an undo back to the drawn edits still names the build in the undo's `next` | refuter | raised | to a comment on the open card for edit-layout's next steps, or one filed line, before the merge |
| 5 | a layout record that cannot be read is written as `layout_edits: null` and is stale after it is moved aside | refuter | acted | `TheSheetEditsTest.test_a_build_that_met_a_broken_record_wrote_null_...` |
| 6 | P1267's `picture_note` stays on file times | plan, open choice 3 | rejected | it also covers the Wokwi editor's moves, which this card does not touch; a comment on P1267 #1826 names `why_edits_not_drawn` for its layout-record half |
