# P1696: Keep refuses a preview whose record changed, and shows the new one: rows

Card: [P1696 #2420](https://github.com/xmejkal/spark/issues/2420). The plan writer (Opus) wrote the plan, the architecture lens
(A) and the refuter (R) checked it, and spark-main answered its two open choices. This file holds those findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | requirements reads the drawer, so its fingerprint must cover `store:drawer` | A1 | acted | `WriteRequirements.previewed_from` holds it; `test_requirements_is_refused_when_the_drawer_changed_after_the_preview`; mutation row "requirements ignores the drawer" |
| 2 | finish the refactor in layout: one guard, one `--seen` Argument | A2 | acted | `refusal_if_stale` and `SEEN_ARGUMENT` are gone; edit-layout, undo and redo call `stale_refusal` and `ANSWER_ARGUMENTS["seen"]`. Two tests of `test_edit_layout.py` (the guard's) call `stale_refusal` in place of `refusal_if_stale`, each with the same four assertions |
| 3 | the fingerprint hashes the call's values too | A3 | acted | `inputs_fingerprint(project, inputs, intent)`; `test_the_values_of_the_call_are_in_the_fingerprint` |
| 4 | no second keep path on the page | A4 | acted | `ToolScreen.keep()` calls `keepValues({}, fingerprint)` and passes it as `extra` |
| 5 | `STALE_CODES` holds `changed_since_preview` alone | A5 | acted | edit-layout's Keep stays in `app_draw.ts`; a test (`test_the_page_s_stale_codes_are_the_code_of_python`) keeps the list in step |
| 6 | drawer-set joins in its own step, with a project's parts and a `project` of None | A6, R2 | acted | step 6: `DrawerSetKeepTest`, an MCP test, mutation rows; the sentence is the PO's of 2026-12-09 |
| 7 | the guard lives in `spark/records`, not in `core/result.py` | A7 | acted | `check_record.stale_refusal` beside `inputs_fingerprint`; it takes its words as one tuple (headline, sentence, fix) because rule R3 allows five parameters |
| 8 | needs-set's due stamp (`.spark/project.json`) is an input | A8 | acted | `SetNeeds.previewed_from`; `test_a_changed_project_file_refuses_the_write` |
| 9 | the guard runs only on a write; a dry run with a stale `seen` still previews; `seen` never enters `this.values` | R1 | acted | `_stale` skips a dry run; `test_a_dry_run_with_a_stale_seen_still_previews`; a bun test checks the preview's own values hold no `seen` |
| 10 | `parts-describe-ok.txt` does not change | R3 | verified | `tests.test_golden_records` is green and no golden changed |
| 11 | a Finder visit (`.DS_Store`) must not refuse a Keep | R4 | acted | `inputs_fingerprint` leaves out a file named by a dot; tests for needs-set and drawer-set |
| 12 | a write's `data.fingerprint` is null, as the plan says, because `test_needs` pins a requirements write's data keys to its `--describe` keys | plan, build | acted | one assertion of `test_a_pick_answers_with_the_project_what_it_picked_what_it_reserved_and_that_it_was_written` gains `"fingerprint": None` (old: the data without the key; new: the same data and that key; nothing weaker) |
| 13 | the scan of `test_json_contracts` names `Finding.of(code=…)` in `check_record.py`, a parameter | build | acted | one entry in `FORWARDED_CODES` (`check_record.py`, `stale_refusal`, `code`), as `could_not_run`'s is; each caller passes a Code of its own table |
| 14 | the PO's three sentences and drawer-set's | PO, 2026-12-09 "Keep them" | verified | `STALE_SENTENCE` with the subjects "The needs", "The needs or your drawer", "requirements.json, its picks or your drawer", "Your drawer"; each pinned by a test |
| 15 | the page's fix ("The new preview is below. Press Keep to write it.") and the headline, which repeats the sentence, are the plan's, not new words | plan | acted | `PAGE_FIX`, put on the page through `on_page`; an MCP test pins `fix` on `--web` and the chat's fix on stdio |
| 16 | the plan's tests for the Python steps went in a new file, `tests/test_stale_preview.py`, not in the 4,000-line `test_parts.py` | build | acted | the plan's named modules still run in the story run |
| 17 | the rows of p1577, p1629, p1662 and p1688 pointed at the moved guard and the old `keep()` | plan | acted | re-anchored in place; `--anchors` is clean on all four tables |
| 18 | two of the 23 rows escaped at first: a dry run over a finding with a fingerprint, and an unreadable input giving `""` | mutation proof | acted | `test_a_dry_run_over_a_finding_gives_a_null_fingerprint` and an empty `--seen` in the unreadable-record test; all 23 are caught by hand |
| 19 | the Chrome look of `--web` against the approved board (needs-set, pick, requirements, drawer-set) | plan step 4 | raised | to the lane session and spark-artifact, before the PR leaves draft; a gap gets a card. The builder had no browser |
| 20 | `drawer-set --project` reads the project's `boards/` too, not only its `parts/` (`drawer.py:171`) | build | raised | a card if the PO wants it: A6 names `parts` alone, so the fingerprint covers `parts/` |
| 21 | the fingerprint does not cover a part record that changed through a layer of records between a requirements preview and its Keep | plan risks | raised | dropped because the plan accepts it: a look shows whether it matters, then `previewed_from` gets the layer |
| 22 | the drawer's whole folder is hashed: another project's count change refuses a pick that still fits | plan risks | closed | safe, and costs one more Keep |
